"""Tests for FlextInfraValidateFreshImport.

Guard 7: fresh-process import smoke test — imports each advertised package
in a subprocess and fails when any raises ImportError. Catches cycles
lazy-loading would mask.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import shutil
from importlib.util import find_spec
from pathlib import Path

import flext_infra
from flext_infra.validate import FlextInfraValidateFreshImport
from tests import c, m, p, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraFreshImport:
    """Fresh-process import smoke test suite."""

    @flext_infra.FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def v() -> FlextInfraValidateFreshImport:
        """Shared validator instance.

        Returns:
            The resulting ``FlextInfraValidateFreshImport``.

        """
        return FlextInfraValidateFreshImport()

    @staticmethod
    def test_probes_run_in_the_declared_target_environment(
        tmp_path: Path,
    ) -> None:
        """The declared target interpreter runs the probes, not the tool's.

        The tool's environment imports every distribution the probe needs; the
        declared target's fresh stdlib environment has none of them, so the
        probe must fail there on the first one its prelude imports.
        """
        # The target is a real checkout: its own Git root owns the runtime.
        u.Tests.initialize_git_repo(tmp_path)
        u.Tests.provision_runtime_environment(tmp_path)
        validator = FlextInfraValidateFreshImport(
            repository_root=tmp_path,
            runtime_root=tmp_path,
        )
        report = tm.ok(validator.build_report(packages=("flext_core",)))
        tm.fail(report.passed)
        tm.that(report.violations[0], has="No module named 'pydantic'")

    @staticmethod
    def test_declared_target_without_interpreter_fails_loudly(
        tmp_path: Path,
    ) -> None:
        """A declared target lacking its interpreter fails, never falls back.

        The runtime proves the environment is physical before probing its
        interpreter, so the case declares a physical environment without one.
        """
        u.Tests.initialize_git_repo(tmp_path)
        u.Infra.runtime_environment_dir(tmp_path, runtime_root=tmp_path).mkdir()
        validator = FlextInfraValidateFreshImport(
            repository_root=tmp_path,
            runtime_root=tmp_path,
        )
        result = validator.build_report(packages=("sys",))
        tm.fail(result, has="fresh-import target interpreter is missing")

    @staticmethod
    def test_every_published_module_of_this_checkout_imports() -> None:
        """A real package passes the acceptance a rename campaign runs."""
        root = Path(__file__).resolve().parents[3]
        validator = FlextInfraValidateFreshImport(repository_root=root)
        layouts = (tm.not_none(u.Infra.layout(root)),)
        tm.ok(validator.import_modules(layouts, layouts))

    @staticmethod
    def test_empty_package_list_passes(v: FlextInfraValidateFreshImport) -> None:
        """Test empty package list passes."""
        report: p.Infra.ValidationReport = tm.ok(v.build_report(packages=()))
        tm.that(report, is_=m.Infra.ValidationReport)
        tm.ok(report.passed)
        tm.that(report.violations, length=0)

    @staticmethod
    def test_stdlib_package_passes(v: FlextInfraValidateFreshImport) -> None:
        """Test stdlib package passes."""
        report: p.Infra.ValidationReport = tm.ok(v.build_report(packages=("sys",)))
        tm.ok(report.passed)
        tm.that(report.violations, length=0)

    @staticmethod
    def test_nonexistent_package_fails(v: FlextInfraValidateFreshImport) -> None:
        """Test nonexistent package fails."""
        report: p.Infra.ValidationReport = tm.ok(
            v.build_report(packages=("nonexistent_pkg_xyz_abc_123",)),
        )
        tm.fail(report.passed)
        tm.that(report.violations, length=1)
        tm.that(report.violations[0], has="nonexistent_pkg_xyz_abc_123")

    @staticmethod
    def test_mixed_good_and_bad_reports_only_bad(
        v: FlextInfraValidateFreshImport,
    ) -> None:
        """Test mixed good and bad reports only bad."""
        report: p.Infra.ValidationReport = tm.ok(
            v.build_report(packages=("sys", "nonexistent_xyz_qqq", "os")),
        )
        tm.fail(report.passed)
        tm.that(report.violations, length=1)
        tm.that(report.violations[0], has="nonexistent_xyz_qqq")

    @staticmethod
    def test_stops_at_first_causal_failure(
        v: FlextInfraValidateFreshImport,
    ) -> None:
        """Test stops at first causal failure."""
        report: p.Infra.ValidationReport = tm.ok(
            v.build_report(packages=("nonexistent_a_qqq", "nonexistent_b_qqq")),
        )
        tm.that(report.violations, length=1)
        tm.that(report.violations[0], has="nonexistent_a_qqq")
        tm.that(report.violations[0], lacks="nonexistent_b_qqq")
        tm.that(report.summary, has="failed")

    @staticmethod
    def test_passing_summary_is_human_readable(
        v: FlextInfraValidateFreshImport,
    ) -> None:
        """Test passing summary is human readable."""
        report: p.Infra.ValidationReport = tm.ok(v.build_report(packages=("sys", "os")))
        tm.that(report.summary, has="import")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("declared", "body", "passed"),
        [
            ("", "VALUE = 1\n", True),
            (
                "Infra:\n  codegen:\n    fresh_import_timeout_seconds: 1\n",
                "import time\ntime.sleep(3)\n",
                False,
            ),
        ],
    )
    def test_workspace_src_package_honours_its_declared_deadline(
        tmp_path: Path,
        suite_runtime_root: Path,
        declared: str,
        body: str,
        *,
        passed: bool,
    ) -> None:
        """A checkout's src package imports within its own declared deadline."""
        # The deadline is the checkout's own policy, read from its Git root.
        u.Tests.initialize_git_repo(tmp_path)
        package_root = tmp_path / "src" / "demo_external"
        package_root.mkdir(parents=True)
        package_root.joinpath("__init__.py").write_text(body, encoding="utf-8")
        if declared:
            (tmp_path / "config").mkdir()
            (tmp_path / "config" / "codegen.yaml").write_text(
                declared, encoding="utf-8"
            )
        validator = FlextInfraValidateFreshImport(
            repository_root=tmp_path,
            runtime_root=suite_runtime_root,
        )
        report: p.Infra.ValidationReport = tm.ok(
            validator.build_report(packages=("demo_external",)),
        )
        tm.that(report.passed, eq=passed, msg=str(report.violations))
        if not passed:
            tm.that(report.violations[0], has='"timed_out":true')

    @staticmethod
    def test_a_module_that_exits_on_import_fails(
        tmp_path: Path, suite_runtime_root: Path
    ) -> None:
        """A clean exit during an import is not an accepted import."""
        u.Tests.initialize_git_repo(tmp_path)
        package_root = tmp_path / "src" / "demo_external"
        package_root.mkdir(parents=True)
        package_root.joinpath("__init__.py").write_text(
            "raise SystemExit(0)\n", encoding="utf-8"
        )
        validator = FlextInfraValidateFreshImport(
            repository_root=tmp_path, runtime_root=suite_runtime_root
        )
        layouts = (tm.not_none(u.Infra.layout(tmp_path)),)
        tm.fail(
            validator.import_modules(layouts, layouts),
            has="demo_external exits on import",
        )

    @staticmethod
    def test_packages_sharing_a_process_keep_their_own_origin(
        tmp_path: Path, suite_runtime_root: Path
    ) -> None:
        """One import cannot make another candidate resolve to a foreign copy."""
        for name in ("first", "second"):
            package_root = tmp_path / name / "src" / f"demo_{name}"
            package_root.mkdir(parents=True)
            package_root.joinpath("__init__.py").write_text("", encoding="utf-8")
            u.Tests.initialize_git_repo(tmp_path / name)
        layouts = tuple(
            tm.not_none(u.Infra.layout(tmp_path / name)) for name in ("first", "second")
        )
        validator = FlextInfraValidateFreshImport(
            repository_root=tmp_path / "first", runtime_root=suite_runtime_root
        )
        tm.ok(validator.import_modules(layouts, layouts))
        foreign = tmp_path / "foreign" / "demo_second"
        foreign.mkdir(parents=True)
        foreign.joinpath("__init__.py").write_text("", encoding="utf-8")
        layouts[0].package_dir.joinpath("__init__.py").write_text(
            f"import sys\nsys.path.insert(0, {str(foreign.parent)!r})\n",
            encoding="utf-8",
        )
        tm.fail(validator.import_modules(layouts, layouts), has="demo_second: origin")

    @staticmethod
    def test_flext_core_imports_cleanly(v: FlextInfraValidateFreshImport) -> None:
        """Core's lazy initializer passes its own pre-discovery snapshot.

        The probe's check owners import Core's letters, which binds names on
        ``flext_core``; the snapshot is taken before they load, so only Core's
        own import is graded.
        """
        report: p.Infra.ValidationReport = tm.ok(
            v.build_report(packages=("flext_core",)),
        )
        tm.that(report.passed, eq=True, msg=report.summary)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "case", ["missing-map", "mapped", "shadow", "extra"]
    )
    def test_bootstrap_does_not_hide_eager_exports(
        tmp_path: Path, suite_runtime_root: Path, case: str
    ) -> None:
        """Only the original installer outside a declared lazy map is bootstrap.

        The check's own owners load Core's letters after the snapshot, so each
        case is the installed Core with one violation added to its initializer.
        """
        root = c.Infra.LAZY_BOOTSTRAP_ROOT_PACKAGE
        helper = c.Infra.LAZY_BOOTSTRAP_HELPERS[0]
        owner = c.Infra.LAZY_BOOTSTRAP_MODULE
        installed = tm.not_none(tm.not_none(find_spec(root)).origin)
        package = tmp_path / c.Infra.DEFAULT_SRC_DIR / root
        shutil.copytree(Path(installed).parent, package)
        violation = {
            "missing-map": "del _LAZY_IMPORTS\n",
            "mapped": f"_LAZY_IMPORTS[{helper!r}] = {owner!r}\n",
            "shadow": f"def {helper}(): pass\n",
            "extra": "value = 17\n__all__ += ('value',)\n",
        }[case]
        with (package / c.Infra.INIT_PY).open(
            "a", encoding=c.DEFAULT_ENCODING
        ) as initializer:
            initializer.write(violation)
        u.Tests.initialize_git_repo(tmp_path)
        report = tm.ok(
            FlextInfraValidateFreshImport(
                repository_root=tmp_path, runtime_root=suite_runtime_root
            ).build_report(packages=(root,))
        )
        tm.fail(report.passed)
        blocked = "value" if case == "extra" else helper
        tm.that(report.violations[0], has=f"pre-discovery bound [{blocked!r}]")

    @staticmethod
    def test_flext_infra_imports_cleanly(
        v: FlextInfraValidateFreshImport,
    ) -> None:
        """Test flext infra imports cleanly."""
        report: p.Infra.ValidationReport = tm.ok(
            v.build_report(packages=("flext_infra",)),
        )
        tm.that(report.passed, eq=True, msg=report.summary)
