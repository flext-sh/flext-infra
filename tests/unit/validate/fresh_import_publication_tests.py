"""Behavior tests for fresh-import verification of published layouts.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Sequence
from importlib.util import cache_from_source
from os import getpid
from pathlib import Path

import flext_infra
from flext_infra.validate import FlextInfraValidateFreshImport
from tests import c, m, p, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


def _write_lazy_package(
    package: Path,
    bindings: Sequence[tuple[str, int]],
) -> Path:
    """Write a package whose initializer binds no export before first access.

    Returns:
        The written initializer path.

    """
    exports = tuple(name for name, _ in bindings)
    (package / "values.py").write_text(
        "".join(f"{name} = {value}\n" for name, value in bindings),
        encoding=c.DEFAULT_ENCODING,
    )
    initializer = package / c.Infra.INIT_PY
    initializer.write_text(
        f"__all__ = {exports!r}\n"
        "def __getattr__(name):\n"
        "    if name in __all__:\n"
        "        from . import values\n"
        "        return getattr(values, name)\n"
        "    raise AttributeError(name)\n",
        encoding=c.DEFAULT_ENCODING,
    )
    return initializer


def _probe_publication(
    package: Path,
    *,
    init_path: Path,
    current_pkg: str | None = None,
    surface: str | None = None,
    exports: Sequence[str] = (),
) -> p.Infra.LazyInitPlan:
    """Compose one generated-`__init__` publication probe.

    Returns:
        The resulting ``m.Infra.LazyInitPlan``.

    """
    return m.Infra.LazyInitPlan(
        context=m.Infra.LazyInitPackageContext(
            pkg_dir=package,
            init_path=init_path,
            current_pkg=current_pkg or package.name,
            surface=surface or package.name,
            importable=True,
            generated_init=True,
        ),
        action=c.Infra.LazyInitAction.WRITE,
        exports=tuple(exports),
        lazy_map={},
    )


def _probe_report(
    tmp_path: Path,
    *,
    packages: Sequence[str] = (),
    publications: Sequence[p.Infra.LazyInitPlan] = (),
    repository_roots: Sequence[Path] = (),
    runtime_root: Path,
) -> p.Infra.ValidationReport:
    """Build one fresh-import report over the probe checkout.

    Returns:
        The resulting validated ``m.Infra.ValidationReport``.

    """
    # Git owns the source inventory: the probe checkout is committed first.
    u.Tests.initialize_git_repo(tmp_path)
    return tm.ok(
        FlextInfraValidateFreshImport(
            repository_root=tmp_path,
            runtime_root=runtime_root,
        ).build_report(
            packages=packages,
            publications=publications,
            repository_roots=repository_roots,
        ),
    )


class TestsFlextInfraFreshImportPublication:
    """Prove fresh-import verification against the real publication contract."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "declaration", ["nonpackage", "package", "undeclared", "invalid"]
    )
    def test_absent_layout_requires_explicit_valid_nonpackage_metadata(
        tmp_path: Path,
        suite_runtime_root: Path,
        declaration: str,
    ) -> None:
        """Only a validated native opt-out removes the package import target."""
        version = "42" if declaration == "invalid" else '"1.0"'
        manifest = '[project]\nname = "import-scope-probe"\n' + f"version = {version}\n"
        if declaration != "undeclared":
            participation = "true" if declaration == "package" else "false"
            manifest += f"[tool.uv]\npackage = {participation}\n"
        (tmp_path / c.PYPROJECT_FILENAME).write_text(
            manifest, encoding=c.DEFAULT_ENCODING
        )
        outcome = FlextInfraValidateFreshImport(
            repository_root=tmp_path,
            runtime_root=suite_runtime_root,
        ).build_report(repository_roots=(tmp_path,))
        if declaration == "nonpackage":
            tm.that(tm.ok(outcome).passed, eq=True)
        else:
            tm.fail(outcome)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("linked", [False, True])
    def test_namespace_requires_a_physical_directory_chain(
        tmp_path: Path, suite_runtime_root: Path, *, linked: bool
    ) -> None:
        """Real namespace imports reject symlinked physical ancestry."""
        source = tmp_path / c.Infra.DEFAULT_SRC_DIR
        source.mkdir()
        package = source / "flext_namespace_probe"
        if linked:
            target = tmp_path / "physical"
            target.mkdir()
            package.symlink_to(target, target_is_directory=True)
        else:
            package.mkdir()
        (tmp_path / c.PYPROJECT_FILENAME).write_text(
            '[project]\nname = "flext-namespace-probe"\nversion = "1.0"\n'
            "[tool.hatch.build.targets.wheel]\n"
            f'packages = ["src/{package.name}"]\n',
            encoding=c.DEFAULT_ENCODING,
        )
        u.Tests.initialize_git_repo(tmp_path)
        tm.not_none(u.Infra.layout(tmp_path))
        report = _probe_report(
            tmp_path,
            packages=(package.name,),
            repository_roots=(tmp_path,),
            runtime_root=suite_runtime_root,
        )
        tm.that(report.passed, eq=not linked, msg=str(report.violations))
        if linked:
            tm.that(report.violations[0], has="physical directory chain")
            tm.that(report.violations[0], has="Traceback")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("content", "missing_export"),
        [
            ("", False),
            ("__all__ = ()\n", False),
            ("__all__ = ('missing_export',)\n", True),
        ],
    )
    def test_preserved_initializer_uses_real_publication_contract(
        tmp_path: Path,
        suite_runtime_root: Path,
        content: str,
        *,
        missing_export: bool,
    ) -> None:
        """A preserved package is imported and its live exports must resolve."""
        repository_root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        initializer = package / c.Infra.INIT_PY
        initializer.write_text(content, encoding=c.DEFAULT_ENCODING)
        before = initializer.read_bytes()
        analysis = tm.ok(u.Tests.create_lazy_init_service(repository_root).plan_files())
        tm.that(
            any(
                file.path == initializer and u.Infra.codegen_file_requires_effect(file)
                for file in analysis
            ),
            eq=False,
        )

        report = tm.ok(
            FlextInfraValidateFreshImport(
                repository_root=repository_root,
                runtime_root=suite_runtime_root,
            ).build_report(
                repository_roots=(repository_root,),
            ),
        )

        tm.that(report.passed, eq=not missing_export, msg=str(report.violations))
        tm.that(initializer.read_bytes(), eq=before)
        if missing_export:
            tm.that(report.violations[0], has="missing_export")
            tm.that(report.violations[0], has="Traceback")
        else:
            tm.that(report.violations, length=0)

    @staticmethod
    def test_layout_without_a_plan_verifies_its_on_disk_contract(
        tmp_path: Path,
        suite_runtime_root: Path,
    ) -> None:
        """A layout no publication claims is verified from its live exports.

        A workspace-root generation transaction indexes only its own packages,
        so a declared member repository arrives with no lazy-init plan. The
        verifier must import that checkout and resolve its declared ``__all__``
        instead of rejecting it for the missing plan.
        """
        repository_root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        _write_lazy_package(package, (("value", 17),))

        report = tm.ok(
            FlextInfraValidateFreshImport(
                repository_root=repository_root,
                runtime_root=suite_runtime_root,
            ).build_report(
                publications=(),
                repository_roots=(repository_root,),
            ),
        )

        tm.that(report.passed, eq=True, msg=str(report.violations))

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("eager", [False, True])
    def test_eager_binding_fails_while_the_generated_lazy_initializer_passes(
        tmp_path: Path,
        suite_runtime_root: Path,
        *,
        eager: bool,
    ) -> None:
        """Only the probed package's own import is graded for pre-discovery.

        The generated lazy initializer binds nothing on import and passes; an
        initializer that binds a declared export at import still fails, even
        though the probe's own check owners load after the snapshot.
        """
        repository_root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        (package / "values.py").write_text(
            "value = 17\n__all__ = ('value',)\n",
            encoding=c.DEFAULT_ENCODING,
        )
        tm.that(u.Tests.run_lazy_init(repository_root), eq=0)
        if eager:
            (package / c.Infra.INIT_PY).write_text(
                "from .values import value\n__all__ = ('value',)\n",
                encoding=c.DEFAULT_ENCODING,
            )

        report = tm.ok(
            FlextInfraValidateFreshImport(
                repository_root=repository_root,
                runtime_root=suite_runtime_root,
            ).build_report(repository_roots=(repository_root,)),
        )

        tm.that(report.passed, eq=not eager, msg=str(report.violations))
        if eager:
            tm.that(report.violations[0], has="pre-discovery bound ['value']")

    @staticmethod
    def test_layout_import_caches_bytecode_and_reruns_the_initializer(
        tmp_path: Path,
        suite_runtime_root: Path,
    ) -> None:
        """A warm cache keeps native process isolation and the original failure."""
        repository_root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        initializer = package / c.Infra.INIT_PY
        source = (
            "from os import getpid\n"
            "from pathlib import Path\n"
            "from sys import dont_write_bytecode\n\n"
            f"if getpid() == {getpid()}:\n"
            "    raise RuntimeError('fresh import reused the caller process')\n"
            "if dont_write_bytecode:\n"
            "    raise RuntimeError('fresh import disabled bytecode')\n"
            "if Path(__file__).with_suffix('.failure').is_file():\n"
            "    raise RuntimeError('original fresh-import fixture failure')\n\n"
            "__all__ = ()\n"
        )
        expected_source = source.encode(c.DEFAULT_ENCODING)
        initializer.write_bytes(expected_source)
        cache = Path(cache_from_source(str(initializer)))
        validator = FlextInfraValidateFreshImport(
            repository_root=repository_root,
            runtime_root=suite_runtime_root,
        )

        tm.that(cache.exists(), eq=False)
        report = tm.ok(
            validator.build_report(
                publications=(),
                repository_roots=(repository_root,),
            ),
        )
        tm.that(report.passed, eq=True, msg=str(report.violations))
        tm.that(cache.is_file(), eq=True)
        tm.that(initializer.read_bytes(), eq=expected_source)

        initializer.with_suffix(".failure").touch()
        report = tm.ok(
            validator.build_report(
                publications=(),
                repository_roots=(repository_root,),
            ),
        )
        tm.fail(report.passed)
        tm.that(report.violations[0], has="Traceback")
        tm.that(
            report.violations[0],
            has="RuntimeError: original fresh-import fixture failure",
        )
        tm.that(initializer.read_bytes(), eq=expected_source)

    @staticmethod
    def test_layout_without_a_plan_still_fails_on_a_broken_disk_contract(
        tmp_path: Path,
        suite_runtime_root: Path,
    ) -> None:
        """A live package whose declared export cannot resolve still fails."""
        repository_root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        (package / c.Infra.INIT_PY).write_text(
            "__all__ = ('missing_export',)\n",
            encoding=c.DEFAULT_ENCODING,
        )

        report = tm.ok(
            FlextInfraValidateFreshImport(
                repository_root=repository_root,
                runtime_root=suite_runtime_root,
            ).build_report(
                publications=(),
                repository_roots=(repository_root,),
            ),
        )

        tm.fail(report.passed)
        tm.that(report.violations[0], has="missing_export")
        tm.that(report.violations[0], has="Traceback")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "script_group", ["scripts", "gui-scripts"]
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "target_exists", [False, True]
    )
    def test_declared_script_failure_blocks_publication(
        tmp_path: Path,
        suite_runtime_root: Path,
        script_group: str,
        *,
        target_exists: bool,
    ) -> None:
        """A missing declared module or callable fails with its original traceback."""
        package = tmp_path / c.Infra.DEFAULT_SRC_DIR / "flext_probe_script"
        package.mkdir(parents=True)
        initializer = package / c.Infra.INIT_PY
        initializer.write_text("__all__ = ()\n", encoding=c.DEFAULT_ENCODING)
        if target_exists:
            (package / "cli.py").write_text(
                "VALUE = 1\n",
                encoding=c.DEFAULT_ENCODING,
            )
        (tmp_path / c.PYPROJECT_FILENAME).write_text(
            '[project]\nname = "flext-probe-script"\nversion = "1.0"\n\n'
            f'[project.{script_group}]\nprobe = "{package.name}.cli:main"\n',
            encoding="utf-8",
        )
        publication = _probe_publication(package, init_path=initializer)
        report = _probe_report(
            tmp_path,
            runtime_root=suite_runtime_root,
            publications=(publication,),
            repository_roots=(tmp_path,),
        )
        tm.fail(report.passed)
        tm.that(report.violations, length=1)
        tm.that(report.violations[0], has="scripts/probe=")
        tm.that(report.violations[0], has="Traceback")
        tm.that(
            report.violations[0],
            has="has no attribute 'main'" if target_exists else "ModuleNotFoundError",
        )

    @staticmethod
    def test_declared_script_contract_violation_stays_blocking(
        tmp_path: Path,
        suite_runtime_root: Path,
    ) -> None:
        """A missing export surfacing through a loadable script fails the report."""
        package = tmp_path / c.Infra.DEFAULT_SRC_DIR / "flext_probe_script"
        package.mkdir(parents=True)
        initializer = package / c.Infra.INIT_PY
        initializer.write_text("__all__ = ()\n", encoding=c.DEFAULT_ENCODING)
        (package / "cli.py").write_text(
            "from flext_probe_script import gone\n",
            encoding=c.DEFAULT_ENCODING,
        )
        (tmp_path / c.PYPROJECT_FILENAME).write_text(
            '[project]\nname = "flext-probe-script"\nversion = "1.0"\n\n'
            f'[project.scripts]\nprobe = "{package.name}.cli:main"\n',
            encoding="utf-8",
        )
        publication = _probe_publication(package, init_path=initializer)
        report = _probe_report(
            tmp_path,
            runtime_root=suite_runtime_root,
            publications=(publication,),
            repository_roots=(tmp_path,),
        )
        tm.fail(report.passed)
        tm.that(report.violations[0], has="ImportError")

    @staticmethod
    def test_advertised_lazy_export_must_resolve(
        tmp_path: Path, suite_runtime_root: Path
    ) -> None:
        """Test advertised lazy export must resolve."""
        package = tmp_path / c.Infra.DEFAULT_SRC_DIR / "flext_import_probe"
        package.mkdir(parents=True)
        (package / c.Infra.INIT_PY).write_text(
            "__all__ = ('missing_export',)\n",
            encoding=c.DEFAULT_ENCODING,
        )
        report = _probe_report(
            tmp_path,
            packages=(package.name,),
            runtime_root=suite_runtime_root,
        )
        tm.fail(report.passed)
        tm.that(report.violations[0], has="missing_export")
        tm.that(report.violations[0], has="Traceback")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "dependency_present", [False, True]
    )
    def test_declared_consumer_catches_exports_omitted_from_plan(
        tmp_path: Path,
        suite_runtime_root: Path,
        *,
        dependency_present: bool,
    ) -> None:
        """Test declared consumer catches exports omitted from plan."""
        package = tmp_path / c.Infra.DEFAULT_SRC_DIR / "flext_import_probe"
        package.mkdir(parents=True)
        initializer = package / c.Infra.INIT_PY
        initializer.write_text(
            "__all__ = ()\n" + ("required = 17\n" if dependency_present else ""),
            encoding=c.DEFAULT_ENCODING,
        )
        (package / "consumer.py").write_text(
            f"from {package.name} import required\n"
            "def main():\n    raise RuntimeError('entrypoint must not execute')\n",
            encoding=c.DEFAULT_ENCODING,
        )
        (tmp_path / c.PYPROJECT_FILENAME).write_text(
            '[project]\nname = "flext-import-probe"\nversion = "1.0"\n'
            f'[project.scripts]\nprobe = "{package.name}.consumer:main"\n',
            encoding=c.DEFAULT_ENCODING,
        )
        publication = _probe_publication(package, init_path=initializer)
        report = _probe_report(
            tmp_path,
            runtime_root=suite_runtime_root,
            publications=(publication,),
            repository_roots=(tmp_path,),
        )
        tm.that(report.passed, eq=dependency_present, msg=str(report.violations))
        if not dependency_present:
            tm.that(report.violations[0], has="required")
            tm.that(report.violations[0], has="consumer.py")
            tm.that(report.violations[0], has="Traceback")

    @staticmethod
    def test_probe_larger_than_one_process_argument_still_runs(
        tmp_path: Path,
        suite_runtime_root: Path,
    ) -> None:
        """Test probe larger than one process argument still runs."""
        package = tmp_path / c.Infra.DEFAULT_SRC_DIR / "flext_import_probe"
        package.mkdir(parents=True)
        exports = tuple(f"export_{index:05d}_published_name" for index in range(6000))
        initializer = _write_lazy_package(
            package,
            tuple((name, index) for index, name in enumerate(exports)),
        )
        (tmp_path / c.PYPROJECT_FILENAME).write_text(
            '[project]\nname = "flext-import-probe"\nversion = "1.0"\n',
            encoding=c.DEFAULT_ENCODING,
        )
        publication = _probe_publication(
            package,
            init_path=initializer,
            exports=exports,
        )
        report = _probe_report(
            tmp_path,
            runtime_root=suite_runtime_root,
            publications=(publication,),
            repository_roots=(tmp_path,),
        )
        tm.that(report.passed, eq=True, msg=str(report.violations))

    @staticmethod
    def test_rejects_owned_module_imported_from_another_directory(
        tmp_path: Path,
        suite_runtime_root: Path,
    ) -> None:
        """Test rejects owned module imported from another directory."""
        package = tmp_path / c.Infra.DEFAULT_SRC_DIR / "flext_import_probe"
        package.mkdir(parents=True)
        foreign = tmp_path / "foreign"
        foreign.mkdir()
        (foreign / "dependency.py").write_text(
            "value = 17\n",
            encoding=c.DEFAULT_ENCODING,
        )
        initializer = package / c.Infra.INIT_PY
        initializer.write_text(
            f"__path__ = [{str(foreign)!r}]\n"
            "from .dependency import value\n__all__ = ('value',)\n",
            encoding=c.DEFAULT_ENCODING,
        )
        (tmp_path / c.PYPROJECT_FILENAME).write_text(
            '[project]\nname = "flext-import-probe"\nversion = "1.0"\n',
            encoding=c.DEFAULT_ENCODING,
        )
        publication = _probe_publication(
            package,
            init_path=initializer,
            exports=("value",),
        )
        report = _probe_report(
            tmp_path,
            runtime_root=suite_runtime_root,
            publications=(publication,),
            repository_roots=(tmp_path,),
        )
        tm.fail(report.passed)
        tm.that(report.violations[0], has="ImportError")
        tm.that(report.violations[0], has=f"{package.name}.dependency")
        tm.that(report.violations[0], has=str(package))
        tm.that(report.violations[0], has=str(foreign))

    @staticmethod
    def test_foreign_origin_is_reported_before_phantom_export(
        tmp_path: Path,
        suite_runtime_root: Path,
    ) -> None:
        """A module loaded from outside this checkout names the origin first.

        The origin gate runs between the import and the name resolution, so
        stale-checkout contamination fails with the foreign path instead of a
        phantom-attribute error raised while resolving an unserved name.
        """
        package = tmp_path / c.Infra.DEFAULT_SRC_DIR / "flext_import_probe"
        package.mkdir(parents=True)
        foreign = tmp_path / "foreign"
        foreign.mkdir()
        (foreign / "dependency.py").write_text(
            "value = 17\n",
            encoding=c.DEFAULT_ENCODING,
        )
        initializer = package / c.Infra.INIT_PY
        initializer.write_text(
            f"__path__ = [{str(foreign)!r}]\n"
            "from .dependency import value\n"
            "__all__ = ('value', 'phantom_export')\n",
            encoding=c.DEFAULT_ENCODING,
        )
        (tmp_path / c.PYPROJECT_FILENAME).write_text(
            '[project]\nname = "flext-import-probe"\nversion = "1.0"\n',
            encoding=c.DEFAULT_ENCODING,
        )
        publication = _probe_publication(
            package,
            init_path=initializer,
            exports=("value",),
        )
        u.Tests.initialize_git_repo(tmp_path)
        report = tm.ok(
            FlextInfraValidateFreshImport(
                repository_root=tmp_path,
                runtime_root=suite_runtime_root,
            ).build_report(
                packages=(package.name,),
                publications=(publication,),
                repository_roots=(tmp_path,),
            ),
        )
        tm.fail(report.passed)
        tm.that(report.violations[0], has="ImportError")
        tm.that(report.violations[0], has=f"{package.name}.dependency")
        tm.that(report.violations[0], has=str(package))
        tm.that(report.violations[0], has=str(foreign))
        tm.that(report.violations[0], lacks="has no attribute")

    @staticmethod
    def test_origin_gate_keeps_the_probed_module_for_export_resolution(
        tmp_path: Path,
        suite_runtime_root: Path,
    ) -> None:
        """Exports resolve against the published package, not the last loaded module.

        The subpackage plan runs first, so the root package is already cached
        when its own plan imports it and ``sys.modules`` ends with the
        subpackage. The origin gate walks every loaded module between import
        and resolution; it must never rebind the probed package.
        """
        package = tmp_path / c.Infra.DEFAULT_SRC_DIR / "flext_import_probe"
        subpackage = package / "sub"
        subpackage.mkdir(parents=True)
        _write_lazy_package(package, (("value", 17),))
        _write_lazy_package(subpackage, (("leaf", 1),))
        (tmp_path / c.PYPROJECT_FILENAME).write_text(
            '[project]\nname = "flext-import-probe"\nversion = "1.0"\n',
            encoding=c.DEFAULT_ENCODING,
        )
        publications = tuple(
            _probe_publication(
                pkg_dir,
                init_path=pkg_dir / c.Infra.INIT_PY,
                current_pkg=current_pkg,
                surface=package.name,
                exports=exports,
            )
            for pkg_dir, current_pkg, exports in (
                (subpackage, f"{package.name}.sub", ("leaf",)),
                (package, package.name, ("value",)),
            )
        )
        report = _probe_report(
            tmp_path,
            runtime_root=suite_runtime_root,
            publications=publications,
            repository_roots=(tmp_path,),
        )
        tm.that(report.passed, eq=True, msg=str(report.violations))
