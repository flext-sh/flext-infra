"""Shared utilities family and plan runners for the domain-module contracts.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from tests import (
    FlextInfraCodegenLazyInit,
    FlextInfraCodemodLoopPhaseDomainModules,
    FlextInfraRopeWorkspace,
    c,
    p,
    tm,
    u,
)


class TestsFlextInfraDomainModulesSupport:
    """Write a utilities family and plan the domain layout over it."""

    PREFIX = "FlextSampleUtilities"
    READER = f"{PREFIX}DocxReader"

    @staticmethod
    def _project(tmp_path: Path) -> tuple[Path, Path]:
        """Materialize a utilities family whose domain has no facade.

        Returns:
            The repository root and its package directory.

        """
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path, project_name="flext-sample", package_name="flext_sample"
        )
        family = package / "_utilities"
        sources = {
            family / c.Infra.INIT_PY: '"""Utility family."""\n',
            family / "docx_reader.py": (
                '"""Reader."""\n\n'
                "class FlextSampleUtilitiesDocxReader:\n"
                "    @staticmethod\n"
                "    def docx_read() -> str:\n"
                "        return 'read'\n\n"
                "__all__ = ['FlextSampleUtilitiesDocxReader']\n"
            ),
            family / "docx_reader_tables.py": (
                '"""Tables."""\n\n'
                "class FlextSampleUtilitiesDocxReaderTables:\n"
                "    @staticmethod\n"
                "    def docx_tables() -> str:\n"
                "        return 'tables'\n\n"
                "__all__ = ['FlextSampleUtilitiesDocxReaderTables']\n"
            ),
            family / "docx_writer.py": (
                '"""Writer."""\n\n'
                "class FlextSampleUtilitiesDocxWriter:\n"
                "    @staticmethod\n"
                "    def docx_write() -> str:\n"
                "        return 'write'\n\n"
                "__all__ = ['FlextSampleUtilitiesDocxWriter']\n"
            ),
            package / "utilities.py": (
                '"""Utilities."""\n\n'
                "from flext_sample._utilities.docx_reader import (\n"
                "    FlextSampleUtilitiesDocxReader,\n)\n"
                "from flext_sample._utilities.docx_reader_tables import (\n"
                "    FlextSampleUtilitiesDocxReaderTables,\n)\n"
                "from flext_sample._utilities.docx_writer import (\n"
                "    FlextSampleUtilitiesDocxWriter,\n)\n\n\n"
                "class FlextSampleUtilities(\n"
                "    FlextSampleUtilitiesDocxReaderTables,\n"
                "    FlextSampleUtilitiesDocxReader,\n"
                "    FlextSampleUtilitiesDocxWriter,\n"
                "):\n"
                '    """Utilities facade."""\n\n\n'
                "u = FlextSampleUtilities\n\n"
                "__all__ = ['FlextSampleUtilities', 'u']\n"
            ),
        }
        for path, source in sources.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(source, encoding=c.DEFAULT_ENCODING)
        tm.that(u.Tests.run_lazy_init(root), eq=0)
        return root, package

    @staticmethod
    def _plan(root: Path) -> tuple[p.Infra.CodegenFilePlan, ...]:
        """Plan the domain layout through the public workspace session.

        Returns:
            The planned effects, without publishing them.

        """
        with FlextInfraRopeWorkspace.open_workspace(root) as workspace:
            return tuple(
                plan
                for plan in workspace.domain_module_projection(
                    declared_files=(),
                    initializer=FlextInfraCodegenLazyInit.plan_candidate,
                ).files
                if u.Infra.codegen_file_requires_effect(plan)
            )

    @staticmethod
    def _planned(root: Path) -> p.Result[tuple[p.Infra.CodegenFilePlan, ...]]:
        """Run the callback over the current sources.

        Returns:
            The planned effects, or the sites only their owner can settle.

        """
        with FlextInfraRopeWorkspace.open_workspace(root) as workspace:
            return FlextInfraCodemodLoopPhaseDomainModules.plan(
                root,
                workspace,
                sources={
                    path: source.text
                    for path, source in u.Infra.workspace_sources(
                        workspace.snapshot
                    ).items()
                },
            )

    @classmethod
    def _family(cls, tmp_path: Path, *parts: tuple[str, str, str]) -> tuple[Path, Path]:
        """Materialize a utilities family of ``(module, class suffix, base suffix)``.

        Every class owns one operation named after its module, and the family
        facade composes them all.

        Returns:
            The repository root and the family directory.

        """
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path, project_name="flext-sample", package_name="flext_sample"
        )
        family = package / "_utilities"
        family.mkdir()
        (family / c.Infra.INIT_PY).write_text(
            '"""Utility family."""\n', encoding=c.DEFAULT_ENCODING
        )
        owners = {suffix: module for module, suffix, _base in parts}
        for module, suffix, base in parts:
            header = (
                f"from flext_sample._utilities.{owners[base]} import "
                f"{cls.PREFIX}{base}\n\n\n"
                if base
                else ""
            )
            (family / f"{module}.py").write_text(
                f'"""Own {module}."""\n\n'
                f"from __future__ import annotations\n\n{header}"
                f"class {cls.PREFIX}{suffix}"
                f"{f'({cls.PREFIX}{base})' if base else ''}:\n"
                "    @staticmethod\n"
                f"    def {module}() -> str:\n"
                f"        return '{module}'\n\n\n"
                f"__all__ = ['{cls.PREFIX}{suffix}']\n",
                encoding=c.DEFAULT_ENCODING,
            )
        inherited = {base for _module, _suffix, base in parts}
        composed = [part for part in parts if part[1] not in inherited]
        (package / "utilities.py").write_text(
            '"""Utilities."""\n\n'
            + "".join(
                f"from flext_sample._utilities.{module} import {cls.PREFIX}{suffix}\n"
                for module, suffix, _base in composed
            )
            + f"\n\nclass {cls.PREFIX}(\n"
            + "".join(f"    {cls.PREFIX}{part[1]},\n" for part in composed)
            + '):\n    """Utilities facade."""\n\n\n'
            f"u = {cls.PREFIX}\n\n__all__ = ['{cls.PREFIX}', 'u']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        tm.that(u.Tests.run_lazy_init(root), eq=0)
        return root, family

    @classmethod
    def _also_inherits(cls, module: Path, base: str, added: str) -> None:
        """Give one module of the family a second base, in alphabetical order."""
        bases = ", ".join(f"{cls.PREFIX}{name}" for name in sorted((base, added)))
        module.write_text(
            module
            .read_text(encoding=c.DEFAULT_ENCODING)
            .replace(
                f"import {cls.PREFIX}{base}\n",
                f"import {cls.PREFIX}{base}\n"
                f"from flext_sample._utilities import {cls.PREFIX}{added}\n",
            )
            .replace(f"({cls.PREFIX}{base})", f"({bases})"),
            encoding=c.DEFAULT_ENCODING,
        )

    @staticmethod
    def _operations(family: Path, *names: str) -> tuple[str, ...]:
        """Call the public operations in a fresh interpreter.

        Returns:
            What each operation answers.

        """
        return tuple(
            u.Tests.run_lazy_init_probe(
                "from flext_sample import u\n"
                + "".join(f"print(u.{name}())\n" for name in names),
                python_paths=(str(family.parent.parent),),
            )
        )


__all__: list[str] = ["TestsFlextInfraDomainModulesSupport"]
