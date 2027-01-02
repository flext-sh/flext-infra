"""Shared lazy-package project fixtures for the import-law engine contracts.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING

from tests import c, tm, u

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraRefactorImportNormalizationSupport:
    """Build real lazy-package projects and normalize sources through the engine."""

    @staticmethod
    def _lazy_init(
        package_dir: Path, exports: Mapping[str, str], *, typed: bool = False
    ) -> None:
        """Write one generated-shape lazy ``__init__`` publishing ``exports``.

        ``typed`` adds the ``TYPE_CHECKING`` block the generator writes, through
        which native inference reads the exports of a top-level package.
        """
        package_dir.mkdir(parents=True, exist_ok=True)
        entries = "".join(
            f"    {name!r}: {module!r},\n" for name, module in exports.items()
        )
        declared = "".join(
            f"    from {package_dir.name}{module} import {name}\n"
            for name, module in exports.items()
        )
        (package_dir / "__init__.py").write_text(
            f"{c.Infra.AUTOGEN_HEADER}\n"
            "from types import MappingProxyType\n"
            + ("from typing import TYPE_CHECKING\n" if typed else "")
            + "\n"
            "from flext_core.lazy import install_lazy_exports\n"
            "\n"
            + (f"if TYPE_CHECKING:\n{declared}\n" if typed else "")
            + f"__all__= {tuple(exports)!r}\n"
            "\n"
            "install_lazy_exports(\n"
            "    __name__,\n"
            "    globals(),\n"
            "    MappingProxyType({\n"
            f"{entries}"
            "    }),\n"
            ")\n",
            encoding="utf-8",
        )

    @classmethod
    def _project(cls, tmp_path: Path) -> tuple[Path, Path]:
        """Materialize ``demo_pkg`` with a lazy root and lazy family inits.

        Returns:
            The project root and the package directory.

        """
        project = tmp_path / "project"
        project.mkdir(parents=True, exist_ok=True)
        # Python source discovery is scoped to a Git checkout (3a7d175738).
        u.Tests.initialize_git_repo(project)
        package: Path = u.Tests.src_package(
            project,
            "demo_pkg",
            pyproject=(
                "[project]\nname='demo'\nversion='1.0.0'\n"
                "license = 'MIT'\nauthors = [{name = 'FLEXT'}]\n"
            ),
        )
        families = u.Infra.facade_families()
        cls._lazy_init(
            package,
            {
                **{
                    letter: f".{families[letter].module}"
                    for letter in ("c", "t", "m", "u")
                },
                "r": "flext_core",
                "DemoApi": ".api",
            },
        )
        cls._lazy_init(package / "_utilities", {"DemoHelper": ".helper"})
        cls._lazy_init(package / "_models", {"DemoRecord": ".record"})
        cls._lazy_init(package / "services", {"DemoRunner": ".runner"})
        for letter, family in families.items():
            (package / f"{family.module}.py").write_text(
                f"from flext_cli import {letter}\n__all__ = ['{letter}']\n",
                encoding="utf-8",
            )
        return project, package

    @staticmethod
    def _normalize(project: Path, file_path: Path, source: str) -> str:
        """Normalize one module and require a rewrite.

        Returns:
            The rewritten source.

        """
        normalized = tm.ok(
            u.Infra.normalize_import_source(
                project_root=project,
                file_path=file_path,
                source=source,
            ),
        )
        tm.that(normalized, ne=source)
        return normalized

    @classmethod
    def _inherited_project(
        cls, tmp_path: Path, *, override_member: bool = False
    ) -> tuple[Path, Path]:
        """Build real upstream and consumer facades with inherited members.

        Returns:
            The project root and consumer package directory.

        """
        project, package = cls._project(tmp_path)
        families = u.Infra.facade_families()
        upstream = package.parent / "upstream_pkg"
        cls._lazy_init(
            upstream,
            {letter: f".{families[letter].module}" for letter in ("c", "m", "u")},
        )
        for letter in ("c", "m", "u"):
            module = families[letter].module
            (upstream / f"{module}.py").write_text(
                f"class {letter}:\n"
                "    @staticmethod\n"
                "    def render(value: str) -> str:\n"
                "        return value\n"
                f"__all__ = [{letter!r}]\n",
                encoding=c.DEFAULT_ENCODING,
            )
            replacement = (
                "    @staticmethod\n"
                "    def render(value: str) -> str:\n"
                "        return value.upper()\n"
                if override_member and letter == "m"
                else "    pass\n"
            )
            (package / f"{module}.py").write_text(
                f"from upstream_pkg import {letter} as upstream_{letter}\n"
                f"class {letter}(upstream_{letter}):\n"
                f"{replacement}"
                f"__all__ = [{letter!r}]\n",
                encoding=c.DEFAULT_ENCODING,
            )
        return project, package

    @classmethod
    def _election_project(
        cls,
        tmp_path: Path,
        letter: str,
        parents: tuple[str, ...],
        primary: str = "",
        severity: str = "error",
    ) -> tuple[Path, Path]:
        """Build a library graph and a consumer facade composing ``parents``.

        ``deep_pkg`` extends ``mid_pkg``, which extends ``base_pkg``;
        ``solo_pkg`` extends ``base_pkg`` directly. The consumer reaches its
        parents through an own intermediate base. An empty ``severity`` leaves
        the project without a declaration of its own.

        Returns:
            The project root and the consumer package directory.

        """
        project, package = cls._project(tmp_path)
        module = u.Infra.facade_families()[letter].module
        graph = {
            "base_pkg": ((), "Result"),
            "mid_pkg": (("base_pkg",), "Extra"),
            "deep_pkg": (("mid_pkg",), "Deep"),
            "solo_pkg": (("base_pkg",), "Solo"),
        }
        for provider, (bases, member) in graph.items():
            facade = f"Facade_{provider}"
            cls._lazy_init(
                package.parent / provider,
                {facade: f".{module}", letter: f".{module}"},
                typed=True,
            )
            (package.parent / provider / f"{module}.py").write_text(
                "".join(f"from {base} import Facade_{base}\n" for base in bases)
                + f"class {facade}({', '.join(f'Facade_{base}' for base in bases)}):\n"
                f"    class {member}:\n        name: str\n"
                f"{letter} = {facade}\n"
                f"__all__: list[str] = [{facade!r}, {letter!r}]\n",
                encoding=c.DEFAULT_ENCODING,
            )
        composed = ", ".join(f"Facade_{parent}" for parent in parents)
        (package / f"{module}.py").write_text(
            "".join(f"from {parent} import Facade_{parent}\n" for parent in parents)
            + f"class DemoBase({composed}):\n"
            "    pass\n"
            "class DemoFacade(DemoBase):\n    pass\n"
            f"{letter} = DemoFacade\n"
            f"__all__: list[str] = ['DemoFacade', {letter!r}]\n",
            encoding=c.DEFAULT_ENCODING,
        )
        cls._lazy_init(package, {letter: f".{module}"}, typed=True)
        declared = {"primary-upstream": primary, "letter-severity": severity}
        if law := "".join(
            f"      {key}: {value}\n" for key, value in declared.items() if value
        ):
            tooling = project / c.Infra.PROJECT_TOOLING_PATH
            tooling.parent.mkdir(exist_ok=True)
            tooling.write_text(
                f"Infra:\n  tooling:\n    import-law:\n{law}",
                encoding=c.DEFAULT_ENCODING,
            )
        return project, package


__all__: list[str] = ["TestsFlextInfraRefactorImportNormalizationSupport"]
