"""Behavior tests for the module budget of the fresh-import gate.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from tests import (
    FlextInfraGatesFreshImport,
    FlextInfraTestRunner,
    FlextInfraValidateFreshImport,
    c,
    config,
    m,
    p,
    tm,
    u,
)

pytestmark = FlextInfraTestRunner.nodes.mark.slow

_BUDGET = config.Infra.codegen.fresh_import_max_modules
_HEAVIEST = "too many modules of one library: flext_heavy "
_NESTED = "first access loaded nested parts"
_FORBIDDEN = "first access loaded ['"
_REPORTED = (_HEAVIEST, _NESTED)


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


def _allow(repository_root: Path, surface: str) -> None:
    """Declare one authorized budget exception in the project config."""
    declared = repository_root / "config" / "codegen.yaml"
    declared.parent.mkdir(exist_ok=True)
    authored = (
        declared.read_text(encoding=c.DEFAULT_ENCODING)
        if declared.is_file()
        else "Infra:\n  codegen:\n"
    )
    declared.write_text(
        authored.replace(
            "  codegen:\n",
            "  codegen:\n"
            "    fresh_import_budget_exceptions:\n"
            f"      - surface: '{surface}'\n"
            "        library: flext_heavy\n"
            f"        max_modules: {_BUDGET + 20}\n"
            "        authorization: '2026-12-24: \"allowed for this test\"'\n",
            1,
        ),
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


def _expect(
    report: p.Infra.ValidationReport,
    reason: str,
    subject: str = "",
    *,
    pending: bool = False,
) -> None:
    """Require the finding where its kind is published, or no finding at all.

    A pending refusal is only reported until the library chain is converted.
    """
    refused = bool(reason) and reason not in _REPORTED and not pending
    tm.that(report.passed, eq=not refused, msg=str(report.violations))
    if not reason:
        tm.that(report.summary, has="0 budget warning(s)")
        return
    finding = report.violations[0] if refused else report.summary
    tm.that(finding, has=subject)
    tm.that(finding, has=reason)


class TestsFlextInfraFreshImportBudget:
    """Verify what each letter and entry may load on first use."""

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("letter", "loaded", "reason"),
        [
            ("u", ("flext_heavy", _BUDGET), _HEAVIEST),
            ("s", ("flext_heavy", _BUDGET), _HEAVIEST),
            ("m", ("flext_heavy", _BUDGET), _HEAVIEST),
            ("m", ("pydantic", _BUDGET), ""),
            ("c", ("anylib", _BUDGET), ""),
            ("u", ("pydantic", 1), _FORBIDDEN),
            ("u", ("_pytest", 1), _FORBIDDEN),
            ("s", ("_pytest", 1), _FORBIDDEN),
            ("t", ("_pytest", 1), _FORBIDDEN),
        ],
    )
    def test_the_weight_a_letter_loads_is_graded(
        tmp_path: Path,
        suite_runtime_root: Path,
        letter: str,
        loaded: tuple[str, int],
        reason: str,
    ) -> None:
        """Excess weight is reported and a forbidden library refuses its letter."""
        repository_root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        _write_facades(package, opened=letter, effect="from . import heavy")
        (package / "heavy.py").write_text(_weight(*loaded), encoding=c.DEFAULT_ENCODING)

        report = _report(repository_root, suite_runtime_root)

        _expect(report, reason, f"{package.name}:{letter}", pending=letter in "us")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("letter", "library", "reason"),
        [
            ("t", "heavydoc", _FORBIDDEN),
            ("t", "otherdoc", ""),
            ("u", "pydantic", _FORBIDDEN),
        ],
        ids=["declared", "undeclared", "declared-pending"],
    )
    def test_a_project_keeps_its_heavy_libraries_out_of_every_letter(
        tmp_path: Path,
        suite_runtime_root: Path,
        letter: str,
        library: str,
        reason: str,
    ) -> None:
        """A letter fails when it loads a library that its project declared."""
        repository_root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        _write_facades(package, opened=letter, effect="from . import heavy")
        (package / "heavy.py").write_text(
            _weight(library, 1), encoding=c.DEFAULT_ENCODING
        )
        declared = repository_root / "config" / "codegen.yaml"
        declared.parent.mkdir(exist_ok=True)
        declared.write_text(
            "Infra:\n  codegen:\n"
            "    fresh_import_letter_forbidden: [heavydoc, pydantic]\n",
            encoding=c.DEFAULT_ENCODING,
        )

        report = _report(repository_root, suite_runtime_root)

        _expect(report, reason, f"{package.name}:{letter}")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("declared", "library", "reason"),
        [
            (("scripts", "{package}.console:main"), "flext_heavy", _HEAVIEST),
            (("scripts", "{package}:main"), "flext_heavy", _HEAVIEST),
            (("gui-scripts", "{package}.console:main"), "flext_heavy", _HEAVIEST),
            (("entry-points.demo", "{package}.console:main"), "flext_heavy", _HEAVIEST),
            (("scripts", "{package}.console:main"), "_pytest", _FORBIDDEN),
            (("entry-points.pytest11", "{package}.console"), "_pytest", ""),
            (("scripts", "not-a-module:main"), "flext_heavy", "demo=not-a-module"),
        ],
        ids=["module", "root", "gui", "group", "runner", "plugin", "malformed"],
    )
    def test_the_weight_an_entry_loads_is_graded(
        tmp_path: Path,
        suite_runtime_root: Path,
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

        _expect(report, reason, pending=library == "_pytest")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("modules", "accepted"), [(_BUDGET, False), (_BUDGET - 1, True)]
    )
    def test_the_budget_itself_is_reported_and_one_module_fewer_is_not(
        tmp_path: Path, suite_runtime_root: Path, modules: int, *, accepted: bool
    ) -> None:
        """The budget is an exclusive bound for each library."""
        repository_root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        _write_facades(package, opened="u", effect="from . import heavy")
        (package / "heavy.py").write_text(
            _weight("flext_heavy", modules), encoding=c.DEFAULT_ENCODING
        )

        report = _report(repository_root, suite_runtime_root)

        _expect(report, "" if accepted else _HEAVIEST)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("letter", "effect", "accepted"),
        [
            ("u", "return type('Deferred', (), {})()", False),
            ("u", "return type('Deferred', (), {})", False),
            ("u", "from ._lazy import u; return u", False),
            ("u", "from .models import m; return m", False),
            ("d", "return type('Deferred', (), {})", False),
            ("d", "from ._decorators.part import Part; return Part", False),
            ("u", "from .utilities import u; return u", True),
        ],
        ids=[
            "instance",
            "undeclared",
            "forwarder",
            "other-letter",
            "undeclared-d",
            "part-of-d",
            "facade",
        ],
    )
    def test_a_letter_is_the_class_its_facade_module_binds(
        tmp_path: Path,
        suite_runtime_root: Path,
        letter: str,
        effect: str,
        *,
        accepted: bool,
    ) -> None:
        """An object that stands for the facade is refused under any name."""
        repository_root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        _write_facades(package, opened=letter, effect=effect)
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
        part = package / "_decorators" / "part.py"
        part.parent.mkdir()
        part.write_text("class Part:\n    pass\n", encoding=c.DEFAULT_ENCODING)

        report = _report(repository_root, suite_runtime_root)

        _expect(
            report,
            "" if accepted else f"not to the class that {letter} names",
            pending="_decorators" in effect,
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("part", "letter"),
        [
            ("_utilities/_early/part.py", "u"),
            ("_models/_early/part.py", "u"),
            ("_result/_early/part.py", "r"),
            ("_utilities/_early/__init__.py", "s"),
            ("_utilities/early/part.py", "u"),
        ],
    )
    def test_opening_a_letter_reports_a_nested_part(
        tmp_path: Path, suite_runtime_root: Path, part: str, letter: str
    ) -> None:
        """A package below a family stays closed until its first use."""
        repository_root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        module = part.partition(".")[0].removesuffix("/__init__").replace("/", ".")
        _write_facades(package, opened=letter, effect=f"import {package.name}.{module}")
        target = package / part
        target.parent.mkdir(parents=True, exist_ok=True)
        (package / Path(part).parts[0] / c.Infra.INIT_PY).write_text(
            "", encoding=c.DEFAULT_ENCODING
        )
        target.write_text("class Early:\n    pass\n", encoding=c.DEFAULT_ENCODING)

        report = _report(repository_root, suite_runtime_root)

        _expect(report, _NESTED, f"{letter}: {_NESTED} ['{package.name}.{module}']")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("surface", "modules", "limit"),
        [
            ("{package}:u", _BUDGET, None),
            ("{package}:u", _BUDGET + 20, _BUDGET + 20),
            ("{package}:s", _BUDGET, _BUDGET),
        ],
        ids=["declared", "above-declared", "other-surface"],
    )
    def test_an_authorized_exception_covers_its_own_surface_only(
        tmp_path: Path,
        suite_runtime_root: Path,
        surface: str,
        modules: int,
        limit: int | None,
    ) -> None:
        """The declared surface has its own limit, and a finding names it."""
        repository_root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        _write_facades(package, opened="u", effect="from . import heavy")
        (package / "heavy.py").write_text(
            _weight("flext_heavy", modules), encoding=c.DEFAULT_ENCODING
        )
        _allow(repository_root, surface.format(package=package.name))

        report = _report(repository_root, suite_runtime_root)

        if limit is None:
            _expect(report, "")
            return
        _expect(report, _HEAVIEST, f"flext_heavy {modules} (fewer than {limit})")

    @staticmethod
    def test_a_member_declares_the_exception_for_its_own_surface(
        tmp_path: Path, suite_runtime_root: Path
    ) -> None:
        """The policy of each validated repository covers what that one opens."""
        root, _ = u.Tests.create_lazy_init_workspace(tmp_path)
        member, package = u.Tests.create_lazy_init_workspace(
            tmp_path, project_name="flext-member", package_name="flext_member"
        )
        _write_facades(package, opened="u", effect="from . import heavy")
        (package / "heavy.py").write_text(
            _weight("flext_heavy", _BUDGET), encoding=c.DEFAULT_ENCODING
        )
        _allow(member, f"{package.name}:u")

        report = tm.ok(
            FlextInfraValidateFreshImport(
                repository_root=root, runtime_root=suite_runtime_root
            ).build_report(repository_roots=(root, member))
        )

        _expect(report, "")

    @staticmethod
    def test_an_exception_of_a_repository_not_validated_is_not_judged(
        tmp_path: Path, suite_runtime_root: Path
    ) -> None:
        """A run over one member leaves the root's own exception alone."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        member, _ = u.Tests.create_lazy_init_workspace(
            tmp_path, project_name="flext-member", package_name="flext_member"
        )
        _allow(root, f"{package.name}:u")

        report = tm.ok(
            FlextInfraValidateFreshImport(
                repository_root=root, runtime_root=suite_runtime_root
            ).build_report(repository_roots=(member,))
        )

        _expect(report, "")

    @staticmethod
    def test_a_subpackage_counts_the_modules_of_its_own_library(
        tmp_path: Path, suite_runtime_root: Path
    ) -> None:
        """A library without the FLEXT prefix is measured below its root too."""
        repository_root, package = u.Tests.create_lazy_init_workspace(
            tmp_path, package_name="plain_library"
        )
        part = package / "part"
        part.mkdir()
        for index in range(_BUDGET):
            (part / f"piece{index}.py").touch()
        (part / c.Infra.INIT_PY).write_text(
            "from importlib import import_module\n"
            f"for index in range({_BUDGET}):\n"
            "    import_module(f'{__name__}.piece{index}')\n",
            encoding=c.DEFAULT_ENCODING,
        )

        report = tm.ok(
            FlextInfraValidateFreshImport(
                repository_root=repository_root, runtime_root=suite_runtime_root
            ).build_report(
                packages=(f"{package.name}.part",),
                repository_roots=(repository_root,),
            )
        )

        tm.that(report.passed, eq=True, msg=str(report.violations))
        tm.that(report.summary, has=f"modules of {package.name}")

    @staticmethod
    def test_an_exception_for_an_unknown_surface_is_refused(
        tmp_path: Path, suite_runtime_root: Path
    ) -> None:
        """A misspelled surface fails instead of raising no budget at all."""
        repository_root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        _write_facades(package)
        _allow(repository_root, f"{package.name}:utilities")

        report = _report(repository_root, suite_runtime_root)

        tm.that(report.passed, eq=False)
        tm.that(report.violations[0], has=f"names {package.name}:utilities")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize("broken", [False, True])
    def test_the_gate_receipt_keeps_the_warnings(
        tmp_path: Path, suite_runtime_root: Path, *, broken: bool
    ) -> None:
        """Warnings reach the gate output, also when another probe refuses."""
        repository_root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        _write_facades(package, opened="u", effect="from . import heavy")
        (package / "heavy.py").write_text(
            # The unfinished line must not hide the finding that follows it.
            _weight("flext_heavy", _BUDGET) + "print('loading', end='')\n",
            encoding=c.DEFAULT_ENCODING,
        )
        if broken:
            _declare(repository_root, "scripts", f"{package.name}.absent:main")

        execution = FlextInfraGatesFreshImport(repository_root=repository_root).check(
            repository_root,
            m.Infra.GateContext(
                repository_root=repository_root,
                reports_dir=repository_root / ".reports",
                runtime_root=suite_runtime_root,
            ),
        )

        tm.that(execution.result.passed, eq=not broken, msg=execution.raw_output)
        tm.that(execution.raw_output, has=_HEAVIEST)

    @staticmethod
    def test_an_exception_without_the_operator_authorization_is_refused() -> None:
        """An exception names its decision and raises the budget, or is invalid."""
        valid = {
            "surface": "flext_demo:u",
            "library": "flext_demo",
            "max_modules": _BUDGET + 1,
            "authorization": '2026-12-24: "allowed"',
        }
        spec = m.Infra.FreshImportBudgetExceptionSpec
        tm.that(spec.model_validate(valid).max_modules, eq=_BUDGET + 1)
        for refused in (
            {"authorization": ""},
            {"authorization": "allowed"},
            {"authorization": "2026-12-24: allowed"},
            {"authorization": '2026-13-24: "allowed"'},
            {"library": "pydantic"},
            {"max_modules": _BUDGET},
        ):
            with FlextInfraTestRunner.nodes.raises(m.ValidationError):
                spec.model_validate({**valid, **refused})

    @staticmethod
    def test_a_letter_may_load_the_direct_parts_it_inherits(
        tmp_path: Path, suite_runtime_root: Path
    ) -> None:
        """Native inheritance loads the family parts together with the facade."""
        repository_root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        _write_facades(
            package, opened="u", effect=f"import {package.name}._utilities.early"
        )
        family = package / "_utilities"
        family.mkdir()
        (family / c.Infra.INIT_PY).write_text("", encoding=c.DEFAULT_ENCODING)
        (family / "early.py").write_text(
            "class Early:\n    pass\n", encoding=c.DEFAULT_ENCODING
        )

        report = _report(repository_root, suite_runtime_root)

        _expect(report, "")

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

        _expect(report, "")

    @staticmethod
    def test_the_budget_never_rises_above_the_decided_ceiling() -> None:
        """A raised budget is refused where it is declared."""
        declared = config.Infra.codegen
        with FlextInfraTestRunner.nodes.raises(
            m.ValidationError, match="fresh_import_max_modules"
        ):
            type(declared).model_validate({
                **declared.model_dump(),
                "fresh_import_max_modules": c.Infra.FRESH_IMPORT_CEILING_MODULES + 1,
            })


__all__: list[str] = ["TestsFlextInfraFreshImportBudget"]
