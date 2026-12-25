"""Public codemod gate evidence against the real ``refactor mod --check`` route.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from tests import (
    FlextInfraGatesCodemod,
    FlextInfraTestRunner,
    FlextInfraWorkspaceChecker,
    c,
    tm,
    u,
)


@FlextInfraTestRunner.nodes.mark.slow
@FlextInfraTestRunner.nodes.mark.usefixtures("isolated_gate_admission")
class TestsFlextInfraCodemodGate:
    """Exercise the gate with a provisioned checkout per case."""

    _RULE_ID = "gate-demo"

    @classmethod
    def _pending_source(cls, project: Path, header: str = "") -> Path:
        u.Tests.declare_repr_contract(project, cls._RULE_ID)
        source = project / "sample.py"
        tm.ok(u.Cli.atomic_write_text_file(source, f"{header}VALUE = repr(1)\n"))
        return source

    @FlextInfraTestRunner.nodes.mark.slow
    def test_pending_contract_rewrite_blocks_the_gate(
        self,
        mod_workspace: Path,
    ) -> None:
        """A source a contract would rewrite blocks the gate and stays unchanged."""
        project = mod_workspace
        source = self._pending_source(project)
        before = source.read_text(encoding="utf-8")

        execution = u.Tests.run_gate_check(FlextInfraGatesCodemod, project, project)

        tm.fail(execution.result.passed)
        pending = tuple(
            issue
            for issue in execution.issues
            if issue.code == c.Infra.CODEMOD_PENDING_PUBLICATION_CODE
        )
        tm.that(len(pending), eq=1, msg=execution.raw_output)
        tm.ok(pending[0].file.endswith("sample.py"))
        tm.that(
            tuple(execution.result.errors),
            eq=tuple(issue.formatted for issue in execution.issues),
        )
        tm.that(source.read_text(encoding="utf-8"), eq=before)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_clean_project_has_no_findings(
        self,
        mod_workspace: Path,
    ) -> None:
        """A project no contract would rewrite passes the gate."""
        project = mod_workspace
        u.Tests.declare_repr_contract(project, self._RULE_ID)
        tm.ok(u.Cli.atomic_write_text_file(project / "sample.py", ""))

        execution = u.Tests.run_gate_check(FlextInfraGatesCodemod, project, project)

        tm.that(execution.result.passed, eq=True, msg=execution.raw_output)
        tm.that(execution.issues, empty=True)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_missing_requested_file_cannot_be_deselected(
        mod_workspace: Path,
    ) -> None:
        """A requested file that does not exist fails before any check."""
        project = mod_workspace
        missing = project / "missing.py"
        gate = FlextInfraGatesCodemod(project)
        context = u.Tests.gate_context(project)

        with FlextInfraTestRunner.nodes.raises(FileNotFoundError):
            gate.check_files((missing,), project, context)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_failed_prerequisite_ends_check_before_later_phases(
        self,
        mod_workspace: Path,
    ) -> None:
        """A prerequisite finding ends the verb; later gates are not executed."""
        project = mod_workspace
        self._pending_source(project, "import os\n")
        u.Tests.initialize_git_repo(project.parent)

        results = tm.ok(
            FlextInfraWorkspaceChecker(repository_root=project.parent).run_projects(
                [project.name],
                ["lint", "codemod"],
                u.Tests.gate_context(project.parent, project.parent / "reports"),
            ),
        )

        tm.fail(results[0].passed)
        tm.that(set(results[0].gates), eq={"lint"})

    @FlextInfraTestRunner.nodes.mark.slow
    def test_invalid_contract_overlay_escapes_the_gate(
        self,
        mod_workspace: Path,
    ) -> None:
        """A check that fails without a pending source is a native failure."""
        project = mod_workspace
        u.Tests.declare_repr_contract(project, self._RULE_ID)
        (project / c.Infra.CODEMOD_ROPE_CONTRACTS_RELPATH).write_text(
            "rules:\n  - id: broken\n", encoding="utf-8"
        )
        gate = FlextInfraGatesCodemod(project)

        with FlextInfraTestRunner.nodes.raises(RuntimeError):
            gate.check(project, u.Tests.gate_context(project))
