"""Tests for the fixer pipeline's import-cycle proof and import rebinding.

Validates that the auto-fix pass proves the post-fix tree cycle-free through
the existing codemod project-facts detector, and that the public relocation
cascade preserves the declaring package when rebinding a deep import.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path

import flext_infra
from flext_infra import infra
from flext_infra.codegen import FlextInfraCodegenFixer
from tests import m, p, tm, u


def _write_import_fixture(
    path: Path, package_name: str, partner: str | None = None
) -> None:
    """Write a lint-clean Python module with an optional real runtime import."""
    notice = u.Infra.copyright_notice(path.parent, module=path)
    source = f'"""Runtime import graph fixture.\n\n{notice}\n"""\n'
    if partner is not None:
        source += (
            f"\nfrom {package_name} import {partner}\n\n\n"
            "def partner_name() -> str:\n"
            '    """Return the name of the imported module."""\n'
            f"    return {partner}.__name__\n"
        )
    path.write_text(source, encoding="utf-8")


def _reports_import_cycle(result: p.Infra.AutoFixResult) -> bool:
    """Return whether one auto-fix result reports an IMPORT-CYCLE skip."""
    return any(
        violation.rule == "IMPORT-CYCLE" for violation in result.violations_skipped
    )


def _fix_workspace(
    *,
    tmp_path: Path,
    project: Path,
    package_name: str,
    session_runtime: p.Tests.SessionRuntime,
) -> Sequence[p.Infra.AutoFixResult]:
    """Provision one codegen checkout and return the fixer's workspace results.

    Returns:
        The resulting ``Sequence[p.Infra.AutoFixResult]``.

    """
    u.Tests.declare_workspace_projects(tmp_path, (project.name,))
    u.Tests.seed_workspace_root(tmp_path)
    tm.ok(
        u.Tests.create_python_environment(
            project,
            dependency_projects=u.Tests.python_dependency_projects(
                project, session_runtime=session_runtime
            ),
            session_runtime=session_runtime,
        ),
    )
    u.Tests.provision_checkout(project)
    return FlextInfraCodegenFixer(repository_root=tmp_path).fix_workspace(
        projects=[
            u.Tests.create_project_info(
                project,
                name=project.name,
                package_name=package_name,
            ),
        ],
    )


class TestsFlextInfraCodegenFixerCycleProof:
    """Behavior contract for the fixer's cycle proof and import rebinding."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_missing_repository_propagates_discovery_failure(tmp_path: Path) -> None:
        """A missing repository cannot produce a successful empty fix report."""
        missing = tmp_path / "missing"
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            RuntimeError, match=str(missing)
        ):
            FlextInfraCodegenFixer(repository_root=missing).fix_workspace()

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_auto_fix_flags_modules_in_a_runtime_cycle(
        tmp_path: Path, session_runtime: p.Tests.SessionRuntime
    ) -> None:
        """Two modules importing each other are both flagged as cycle members."""
        project, package = u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name="cycle-proj",
            package_name="cycle_pkg",
        )
        for current, partner in (("alpha", "beta"), ("beta", "alpha")):
            _write_import_fixture(package / f"{current}.py", package.name, partner)
        results = _fix_workspace(
            tmp_path=tmp_path,
            project=project,
            package_name="cycle_pkg",
            session_runtime=session_runtime,
        )
        flagged = {
            violation.module
            for result in results
            for violation in result.violations_skipped
            if violation.rule == "IMPORT-CYCLE"
        }
        tm.that(flagged, has="cycle_pkg.alpha")
        tm.that(flagged, has="cycle_pkg.beta")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_auto_fix_passes_an_acyclic_tree(
        tmp_path: Path, session_runtime: p.Tests.SessionRuntime
    ) -> None:
        """A tree without cycles records no IMPORT-CYCLE violation."""
        project, package = u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name="clean-proj",
            package_name="clean_pkg",
        )
        _write_import_fixture(package / "alpha.py", package.name, "beta")
        _write_import_fixture(package / "beta.py", package.name)
        results = _fix_workspace(
            tmp_path=tmp_path,
            project=project,
            package_name="clean_pkg",
            session_runtime=session_runtime,
        )
        tm.that([result for result in results if _reports_import_cycle(result)], eq=[])

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_package_root_import_binds_own_package_symbol_to_own_package(
        tmp_path: Path,
    ) -> None:
        """A deep own-package import rebinds to the own package root."""
        project = u.Tests.create_codegen_project(
            tmp_path=tmp_path,
            name="bind-proj",
            pkg_name="bind_pkg",
            files={
                "__init__.py": "u = __name__\n",
                "models.py": "u = __name__\n",
                "consumer.py": (
                    "from bind_pkg.models import u\nassert u == __package__\n"
                ),
            },
        )
        path = project / "src" / "bind_pkg" / "consumer.py"
        original = path.read_text(encoding="utf-8")
        with infra.rope_workspace(project) as rope:
            edits = tm.ok(
                u.Infra.plan_package_root_import(
                    rope,
                    path,
                    source_module="bind_pkg.models",
                    aliases=("u",),
                )
            )
        tm.that(len(edits), eq=1)
        tm.that(path.read_text(encoding="utf-8"), eq=original)
        path.write_text(edits[0].updated_source, encoding="utf-8")
        output = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-I",
                    "-c",
                    (
                        "import sys; sys.path.insert(0, sys.argv[1]); import "
                        "bind_pkg.consumer"
                    ),
                    str(project / "src"),
                ),
                m.Cli.RunRequest(check=False),
            )
        )
        tm.that(u.Cli.process_succeeded(output.outcome), eq=True, msg=output.stderr)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_package_root_import_preserves_foreign_package_identity(
        tmp_path: Path,
    ) -> None:
        """A foreign-package finding stays residue instead of being rebound.

        Binding it into the foreign top-level package is exactly the defect
        that rewrote ``from flext_infra import u`` to ``from flext_cli import u``
        in own-package files, so the consumer keeps its exact source binding.

        """
        source = "from flext_cli.utilities import u\n"
        project = u.Tests.create_codegen_project(
            tmp_path=tmp_path,
            name="foreign-proj",
            pkg_name="foreign_pkg",
            files={"consumer.py": source},
        )
        path = project / "src" / "foreign_pkg" / "consumer.py"
        original = path.read_text(encoding="utf-8")
        with infra.rope_workspace(project) as rope:
            edits = tm.ok(
                u.Infra.plan_package_root_import(
                    rope,
                    path,
                    source_module="flext_cli.utilities",
                    aliases=("u",),
                )
            )
        tm.that(edits, empty=True)
        tm.that(path.read_text(encoding="utf-8"), eq=original)
