"""Verify dependency provenance through the native installed environment.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from pathlib import Path

import flext_infra
from flext_infra.workspace import FlextInfraRuntimeDependencyCollector
from tests import c, m, p, t, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraRuntimeDependencyCollector:
    """Installed vendor metadata must not compete with its owning distribution."""

    @staticmethod
    def _declare_runtime_overlay(root: Path, requirements: t.StrTuple) -> Path:
        """Write the complete project policy through the existing YAML owner.

        Returns:
            The case-local declaration whose captured bytes govern retention.

        """
        path = root / c.CONFIG_DIR_NAME / c.Infra.CODEGEN_CONFIG_FILENAME
        path.parent.mkdir(exist_ok=True)
        tm.ok(
            u.Cli.yaml_dump(
                path,
                {
                    "Infra": {
                        "codegen": {
                            "repository": {
                                "project": {
                                    **u.Tests.project_spec(root.name).model_dump(
                                        mode="json"
                                    ),
                                    "runtime_dependency_overlay": list(requirements),
                                },
                            },
                        },
                    },
                },
            ),
        )
        return path

    @staticmethod
    def _declare_dynamic_dependency(root: Path) -> str:
        """Keep a real library dependency whose only import is deferred.

        Returns:
            The authored requirement, including its extras and active marker.

        """
        requirement = "Requests[socks]>=2; python_version > '0'"
        path = root / c.PYPROJECT_FILENAME
        payload = u.Tests.toml_payload(path.read_text(encoding="utf-8"))
        project = u.Tests.toml_mapping(payload["project"])
        tm.ok(
            u.Cli.toml_write_mapping(
                path,
                {
                    **payload,
                    "project": {
                        **project,
                        "dependencies": [
                            *(
                                item
                                for item in u.Tests.toml_strings(
                                    project["dependencies"]
                                )
                                if u.Infra.requirement_identity(item) != "requests"
                            ),
                            requirement,
                        ],
                    },
                },
            ),
        )
        package = root / c.Infra.DEFAULT_SRC_DIR / u.Infra.project_package_name(root)
        (package / c.Infra.INIT_PY).write_text(
            "\n".join(
                f"import {module}"
                for module in ("flext_core", *c.Tests.CONSUMER_MODULES)
                if module not in {"requests", "pytz"}
            )
            + "\nfrom importlib import import_module\n\n\n"
            "def dependency_name() -> str:\n"
            "    return import_module('requests').__name__\n",
            encoding="utf-8",
        )
        return requirement

    @staticmethod
    def _native_dependency_scan(root: Path, report: Path) -> p.Infra.DeptryScan:
        """Capture the leased consumer's real installed deptry report.

        Returns:
            Native findings bound to the physical consumer interpreter and files.

        """
        return tm.ok(
            u.Infra.capture_deptry_scan(
                root,
                u.Infra.runtime_python(root).parent,
                config_path=root / c.PYPROJECT_FILENAME,
                json_output_path=report,
            ),
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("overlay", "retained"),
        [
            (("Requests[socks]>=2; python_version > '0'",), True),
            (("Requests[socks]>=2; python_version < '0'",), False),
            ((), False),
        ],
    )
    def test_active_declared_overlay_retains_dynamic_runtime_dependency(
        duplicate_project: Path,
        tmp_path: Path,
        overlay: t.StrTuple,
        *,
        retained: bool,
    ) -> None:
        """Only active policy explains the real scanner's unused library finding."""
        root = duplicate_project
        authored = (
            TestsFlextInfraRuntimeDependencyCollector._declare_dynamic_dependency(root)
        )
        declaration = (
            TestsFlextInfraRuntimeDependencyCollector._declare_runtime_overlay(
                root, overlay
            )
        )
        scan = TestsFlextInfraRuntimeDependencyCollector._native_dependency_scan(
            root, tmp_path / "deptry.json"
        )
        unused = {
            u.Infra.distribution_identity(item.module)
            for item in scan.report.root
            if item.error.code == c.Infra.DEPTRY_UNUSED_DEPENDENCY_CODE
        }
        tm.that(unused, has="requests")
        tm.that(unused, has="pytz")
        inputs = tm.ok(
            FlextInfraRuntimeDependencyCollector(
                python=u.Infra.runtime_python(root), development_only=()
            )(root, scan)
        )
        tm.that(
            inputs.declared_runtime_requirements,
            eq=("requests",) if retained else (),
        )
        tm.that("requests" in inputs.invoked_executables, eq=False)
        tm.that("requests" in inputs.loaded_plugins, eq=False)
        tm.that(
            tuple(
                state.content for state in inputs.inputs if state.path == declaration
            ),
            eq=(declaration.read_bytes(),),
        )
        plan = tm.ok(u.Infra.runtime_dependency_plan(scan, inputs))
        tm.that(authored in plan.dependencies, eq=retained)
        tm.that(
            any(
                u.Infra.requirement_identity(item) == "pytz"
                for item in plan.dependencies
            ),
            eq=False,
        )
        tm.that(plan.unresolved_modules, eq=())
        lock_before = inputs.lock.path.read_bytes()
        tm.ok(u.Infra.publish_runtime_dependency_plan(plan))
        published = u.Tests.toml_strings_at(
            (root / c.PYPROJECT_FILENAME).read_text(encoding="utf-8"),
            "project",
            "dependencies",
        )
        tm.that(authored in published, eq=retained)
        tm.that(
            any(u.Infra.requirement_identity(item) == "pytz" for item in published),
            eq=False,
        )
        tm.that(inputs.lock.path.read_bytes(), eq=lock_before)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_changed_runtime_overlay_rejects_stale_dependency_removal(
        duplicate_project: Path,
        tmp_path: Path,
    ) -> None:
        """A newer declaration cannot authorize removal planned from older policy."""
        root = duplicate_project
        authored = (
            TestsFlextInfraRuntimeDependencyCollector._declare_dynamic_dependency(root)
        )
        declaration = (
            TestsFlextInfraRuntimeDependencyCollector._declare_runtime_overlay(root, ())
        )
        scan = TestsFlextInfraRuntimeDependencyCollector._native_dependency_scan(
            root, tmp_path / "deptry.json"
        )
        inputs = tm.ok(
            FlextInfraRuntimeDependencyCollector(
                python=u.Infra.runtime_python(root), development_only=()
            )(root, scan)
        )
        plan = tm.ok(u.Infra.runtime_dependency_plan(scan, inputs))
        tm.that(authored in plan.dependencies, eq=False)
        tm.that(plan.unresolved_modules, eq=())
        before = scan.settings.path.read_bytes()
        lock_before = inputs.lock.path.read_bytes()
        TestsFlextInfraRuntimeDependencyCollector._declare_runtime_overlay(
            root, (authored,)
        )

        with flext_infra.FlextInfraTestRunner.nodes.raises(
            RuntimeError, match="atomic source changed"
        ) as rejected:
            u.Infra.publish_runtime_dependency_plan(plan)

        tm.that(str(rejected.value), has=str(declaration))
        tm.that(scan.settings.path.read_bytes(), eq=before)
        tm.that(inputs.lock.path.read_bytes(), eq=lock_before)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_invalid_runtime_overlay_preserves_native_failure(
        duplicate_project: Path,
        tmp_path: Path,
    ) -> None:
        """A partial ProjectSpec fails admission without weakening its schema."""
        root = duplicate_project
        TestsFlextInfraRuntimeDependencyCollector._declare_dynamic_dependency(root)
        declaration = (
            TestsFlextInfraRuntimeDependencyCollector._declare_runtime_overlay(root, ())
        )
        scan = TestsFlextInfraRuntimeDependencyCollector._native_dependency_scan(
            root, tmp_path / "deptry.json"
        )
        before = scan.settings.path.read_bytes()
        lock_before = (root / c.Infra.UV_LOCK_FILENAME).read_bytes()
        python = u.Infra.runtime_python(root)
        tm.ok(
            u.Cli.yaml_dump(
                declaration,
                {
                    "Infra": {
                        "codegen": {
                            "repository": {
                                "project": {"runtime_dependency_overlay": ["requests"]},
                            },
                        },
                    },
                },
            ),
        )

        rejected = FlextInfraRuntimeDependencyCollector(
            python=python, development_only=()
        )(root, scan)

        tm.fail(rejected, has="class_stem")
        tm.that(rejected.exception, none=False)
        tm.that(scan.settings.path.read_bytes(), eq=before)
        tm.that((root / c.Infra.UV_LOCK_FILENAME).read_bytes(), eq=lock_before)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_runtime_overlay_does_not_supply_an_undeclared_import(
        duplicate_project: Path,
        tmp_path: Path,
    ) -> None:
        """Explicit retention never invents an installed and locked import supplier."""
        root = duplicate_project
        TestsFlextInfraRuntimeDependencyCollector._declare_dynamic_dependency(root)
        TestsFlextInfraRuntimeDependencyCollector._declare_runtime_overlay(
            root, ("overlay_missing_dependency",)
        )
        package = root / c.Infra.DEFAULT_SRC_DIR / u.Infra.project_package_name(root)
        (package / "missing_dependency.py").write_text(
            "import overlay_missing_dependency\n", encoding="utf-8"
        )
        scan = TestsFlextInfraRuntimeDependencyCollector._native_dependency_scan(
            root, tmp_path / "deptry.json"
        )
        inputs = tm.ok(
            FlextInfraRuntimeDependencyCollector(
                python=u.Infra.runtime_python(root), development_only=()
            )(root, scan)
        )
        tm.that(
            inputs.declared_runtime_requirements, eq=("overlay-missing-dependency",)
        )
        plan = tm.ok(u.Infra.runtime_dependency_plan(scan, inputs))
        tm.that(plan.unresolved_modules, has="overlay_missing_dependency")
        before = scan.settings.path.read_bytes()
        lock_before = inputs.lock.path.read_bytes()

        tm.fail(
            u.Infra.publish_runtime_dependency_plan(plan),
            has="runtime import requires one authored, installed, locked supplier",
        )

        tm.that(scan.settings.path.read_bytes(), eq=before)
        tm.that(inputs.lock.path.read_bytes(), eq=lock_before)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_collect_native_dependency_suppliers(tmp_path: Path) -> None:
        """The public collector accepts the current real wheel inventories."""
        root = tm.ok(
            u.Infra.git_repository_root(
                m.Infra.GitRepoRequest(repo_root=Path(__file__).parent),
            ),
        ).repository_root
        scan = tm.ok(
            u.Infra.capture_deptry_scan(
                root,
                Path(sys.executable).parent,
                config_path=root / c.PYPROJECT_FILENAME,
                json_output_path=tmp_path / "deptry.json",
            ),
        )
        tm.ok(
            FlextInfraRuntimeDependencyCollector(
                python=Path(sys.executable),
                development_only=(),
            )(root, scan),
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_console_script_reference_is_usage_evidence(tmp_path: Path) -> None:
        """A Make recipe running a script elects its distribution.

        A script name that is only a prefix of the invoked one (``ansible`` in
        ``ansible-galaxy``) elects nothing, and removing the recipe removes it.
        """
        root = tmp_path / "consumer"
        root.mkdir()
        u.Tests.initialize_git_repo(root)
        (root / "custom.mk").write_text(
            "galaxy:\n\t$(VIRTUAL_ENV)/bin/ansible-galaxy install -r req.yml\n",
            encoding="utf-8",
        )
        distributions = {
            "ansible-core": ("ansible-galaxy", "ansible-playbook"),
            "other": ("ansible",),
        }
        tm.that(
            tm.ok(
                FlextInfraRuntimeDependencyCollector.invoked_console_scripts(
                    root, distributions
                )
            ),
            eq=("ansible-core",),
        )
        (root / "custom.mk").write_text("galaxy:\n\t@true\n", encoding="utf-8")
        tm.that(
            tm.ok(
                FlextInfraRuntimeDependencyCollector.invoked_console_scripts(
                    root, distributions
                )
            ),
            eq=(),
        )
