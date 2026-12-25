"""Behavior tests for the module budget of the fresh-import gate.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra.validate import FlextInfraValidateFreshImport
from tests import c, config, m, p, t, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow

_BUDGET = config.Infra.codegen.fresh_import_max_modules
_OVER = f"modules of flext_heavy; the budget is fewer than {_BUDGET}"


def _write_facades(package: Path, *, opened: str = "", effect: str = "pass") -> None:
    """Write a lazy package of facade letters where opening one has an effect."""
    owners = {
        letter: names[0] for letter, names in c.Infra.FRESH_IMPORT_LETTER_OWNERS.items()
    }
    for letter, owner in owners.items():
        (package / f"{owner}.py").write_text(
            f"class Facade:\n    pass\n\n\n{letter} = Facade\n",
            encoding=c.DEFAULT_ENCODING,
        )
    (package / c.Infra.INIT_PY).write_text(
        "from importlib import import_module\n"
        f"_owners = {owners!r}\n"
        "__all__ = tuple(_owners)\n"
        "def __getattr__(name):\n"
        f"    if name == {opened!r}:\n"
        f"        {effect}\n"
        "    if name not in _owners:\n"
        "        raise AttributeError(name)\n"
        "    return getattr(import_module(f'{__name__}.{_owners[name]}'), name)\n",
        encoding=c.DEFAULT_ENCODING,
    )


def _weight(library: str, modules: int) -> str:
    """Render source that loads a number of modules of one library.

    Returns:
        The module source.

    """
    return (
        "import sys\n"
        "from types import ModuleType\n"
        f"for index in range({modules}):\n"
        f"    name = f'{library}.part{{index}}'\n"
        "    sys.modules[name] = ModuleType(name)\n"
    )


def _declare(repository_root: Path, table: str, value: str) -> None:
    """Declare one entry point in the package manifest."""
    manifest = repository_root / c.PYPROJECT_FILENAME
    manifest.write_text(
        manifest.read_text(encoding=c.DEFAULT_ENCODING)
        + f'\n[project.{table}]\ndemo = "{value}"\n',
        encoding=c.DEFAULT_ENCODING,
    )


def _report(repository_root: Path, runtime_root: Path) -> p.Infra.ValidationReport:
    """Run the public gate over one repository.

    Returns:
        The gate report.

    """
    return tm.ok(
        FlextInfraValidateFreshImport(
            repository_root=repository_root, runtime_root=runtime_root
        ).build_report(repository_roots=(repository_root,)),
    )


class TestsFlextInfraFreshImportBudget:
    """Verify what each letter and entry may load on first use."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("letter", "loaded", "reason"),
        [
            ("c", ("pydantic", 1), ""),
            ("u", ("pydantic", 1), "first access loaded ['pydantic']"),
            ("s", ("_pytest", 1), "first access loaded ['_pytest']"),
        ],
    )
    def test_a_library_a_letter_never_loads_fails_it(
        tmp_path: Path,
        suite_runtime_root: Path,
        letter: str,
        loaded: tuple[str, int],
        reason: str,
    ) -> None:
        """An import that looks light still fails when first use is forbidden."""
        repository_root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        _write_facades(package, opened=letter, effect="from . import heavy")
        (package / "heavy.py").write_text(_weight(*loaded), encoding=c.DEFAULT_ENCODING)

        report = _report(repository_root, suite_runtime_root)

        tm.that(report.passed, eq=not reason, msg=str(report.violations))
        if reason:
            tm.that(report.violations[0], has=f"{package.name}:{letter}")
            tm.that(report.violations[0], has=reason)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("declared", "library", "reason"),
        [
            (("scripts", "{package}.console:main"), "flext_heavy", ""),
            (("scripts", "{package}:main"), "flext_heavy", ""),
            (("gui-scripts", "{package}.console:main"), "flext_heavy", ""),
            (("entry-points.demo", "{package}.console:main"), "flext_heavy", ""),
            (("scripts", "{package}.console:main"), "_pytest", "loaded ['_pytest']"),
            (("entry-points.pytest11", "{package}.console"), "_pytest", ""),
            (("scripts", "not-a-module:main"), "flext_heavy", "demo=not-a-module"),
        ],
        ids=["module", "root", "gui", "group", "runner", "plugin", "malformed"],
    )
    def test_the_weight_an_entry_loads_is_graded(
        tmp_path: Path,
        suite_runtime_root: Path,
        capsys: t.Tests.CaptureFixture[str],
        declared: tuple[str, str],
        library: str,
        reason: str,
    ) -> None:
        """An entry counts its module and its object, and is named when invalid."""
        repository_root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        _write_facades(
            package, opened="main", effect="from .console import main; return main"
        )
        modules = 1 if library == "_pytest" else _BUDGET
        (package / "console.py").write_text(
            f"{_weight(library, modules)}def main():\n    return 0\n",
            encoding=c.DEFAULT_ENCODING,
        )
        table, value = declared
        _declare(repository_root, table, value.format(package=package.name))

        report = _report(repository_root, suite_runtime_root)

        tm.that(report.passed, eq=not reason, msg=str(report.violations))
        if reason:
            tm.that(report.violations[0], has=reason)
        elif library == "flext_heavy":
            tm.that(capsys.readouterr().out, has=f"loaded {_BUDGET} {_OVER}")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("library", "modules", "warned"),
        [
            ("flext_heavy", _BUDGET, True),
            ("flext_heavy", _BUDGET - 1, False),
            ("heavylib", _BUDGET, False),
        ],
        ids=["budget", "one-fewer", "third-party"],
    )
    def test_a_flext_library_over_the_budget_is_a_warning(
        tmp_path: Path,
        suite_runtime_root: Path,
        capsys: t.Tests.CaptureFixture[str],
        library: str,
        modules: int,
        *,
        warned: bool,
    ) -> None:
        """Each FLEXT library has its own budget, and an excess never fails."""
        repository_root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        _write_facades(package, opened="u", effect="from . import heavy")
        (package / "heavy.py").write_text(
            _weight(library, modules), encoding=c.DEFAULT_ENCODING
        )

        report = _report(repository_root, suite_runtime_root)

        tm.that(report.passed, eq=True, msg=str(report.violations))
        warning = f"WARNING: {package.name}:u: loaded {modules} {_OVER}"
        tm.that(warning in capsys.readouterr().out, eq=warned)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("effect", "accepted"),
        [
            ("return type('Deferred', (), {})()", False),
            ("return type('Deferred', (), {})", False),
            ("from ._lazy import u; return u", False),
            ("from .models import m; return m", False),
            ("from .utilities import u; return u", True),
        ],
        ids=["instance", "undeclared", "forwarder", "other-letter", "facade"],
    )
    def test_a_letter_is_the_class_its_facade_module_binds(
        tmp_path: Path, suite_runtime_root: Path, effect: str, *, accepted: bool
    ) -> None:
        """An object that stands for the facade is refused under any name."""
        repository_root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        _write_facades(package, opened="u", effect=effect)
        (package / "_lazy.py").write_text(
            "class Forward(type):\n"
            "    def __getattr__(cls, name):\n"
            "        from .utilities import u as facade\n"
            "        return getattr(facade, name)\n\n\n"
            "class Deferred(metaclass=Forward):\n"
            "    pass\n\n\n"
            "u = Deferred\n",
            encoding=c.DEFAULT_ENCODING,
        )

        report = _report(repository_root, suite_runtime_root)

        tm.that(report.passed, eq=accepted, msg=str(report.violations))
        if not accepted:
            tm.that(report.violations[0], has="not to the class that u names")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("part", "letter", "accepted"),
        [
            ("_utilities/early.py", "u", True),
            ("_models/early.py", "u", True),
            ("_utilities/_early/part.py", "u", False),
            ("_result/_early/part.py", "r", False),
            ("_utilities/_early/part.py", "s", False),
        ],
    )
    def test_opening_a_letter_loads_no_private_subfolder(
        tmp_path: Path,
        suite_runtime_root: Path,
        part: str,
        letter: str,
        *,
        accepted: bool,
    ) -> None:
        """A direct part loads with its letter; what it delegates to does not."""
        repository_root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        module = part.removesuffix(".py").replace("/", ".")
        _write_facades(package, opened=letter, effect=f"import {package.name}.{module}")
        target = package / part
        target.parent.mkdir(parents=True, exist_ok=True)
        for folder in {package / Path(part).parts[0], target.parent}:
            (folder / c.Infra.INIT_PY).write_text("", encoding=c.DEFAULT_ENCODING)
        target.write_text("class Early:\n    pass\n", encoding=c.DEFAULT_ENCODING)

        report = _report(repository_root, suite_runtime_root)

        tm.that(report.passed, eq=accepted, msg=str(report.violations))
        if not accepted:
            tm.that(
                report.violations[0],
                has=(
                    f"{letter}: first access loaded 1 modules of private "
                    f"subfolders, first ['{package.name}.{module}']"
                ),
            )

    @staticmethod
    def test_a_letter_the_package_omits_is_not_graded(
        tmp_path: Path, suite_runtime_root: Path
    ) -> None:
        """The weight of the package import is never charged to a missing letter."""
        repository_root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        (package / c.Infra.INIT_PY).write_text(
            f"{_weight('pydantic', 1)}__all__ = ()\n", encoding=c.DEFAULT_ENCODING
        )

        report = _report(repository_root, suite_runtime_root)

        tm.that(report.passed, eq=True, msg=str(report.violations))

    @staticmethod
    def test_the_budget_never_rises_above_the_decided_ceiling() -> None:
        """A raised budget is refused where it is declared."""
        declared = config.Infra.codegen
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            m.ValidationError, match="fresh_import_max_modules"
        ):
            type(declared).model_validate({
                **declared.model_dump(),
                "fresh_import_max_modules": c.Infra.FRESH_IMPORT_CEILING_MODULES + 1,
            })


__all__: list[str] = ["TestsFlextInfraFreshImportBudget"]
