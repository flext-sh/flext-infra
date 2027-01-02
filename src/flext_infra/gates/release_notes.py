"""Gate refusing a lane that brings no release note.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import ClassVar, override

from flext_infra import c, config, p, u
from flext_infra.gates import FlextInfraGates


class FlextInfraGatesReleaseNotes(FlextInfraGates):
    """Compare the lane with the integration branch for a new note, offline."""

    gate_id: ClassVar[str] = c.Infra.RELEASE_NOTES_GATE
    gate_name: ClassVar[str] = c.Infra.SARIF_TOOL_INFO[gate_id][0]

    @override
    def selected_for(self, project_dir: Path, ctx: p.Infra.GateContext) -> bool:
        """Only a project that keeps release notes is held to them.

        Returns:
            Whether the project declares its notes configuration.

        """
        del ctx
        return (project_dir / c.Infra.RELEASE_NOTES_CONFIG).is_file()

    @override
    def _get_check_dirs(
        self, project_dir: Path, ctx: p.Infra.GateContext
    ) -> Sequence[str]:
        """The whole lane is compared; there are no file arguments.

        Returns:
            The project directory.

        """
        del ctx
        return (str(project_dir),)

    @override
    def _build_check_command(
        self, project_dir: Path, ctx: p.Infra.GateContext, check_dirs: Sequence[str]
    ) -> Sequence[str]:
        """Ask towncrier whether the commits or the index add a note.

        Returns:
            The check against the published integration branch.

        """
        del ctx, check_dirs
        branch = u.Infra.resolve_integration_branch(
            project_dir,
            policy_branch=config.Infra.codegen.branch_policy.integration_branch,
        ).unwrap()
        return self._python_module_command(
            "towncrier",
            "check",
            "--staged",
            "--compare-with",
            f"{c.Infra.GIT_ORIGIN}/{branch}",
        )

    @override
    def _parse_check_output(
        self, result: p.Cli.CommandOutput, project_dir: Path, ctx: p.Infra.GateContext
    ) -> tuple[bool, Sequence[p.Infra.Issue]]:
        """Name the command that writes the missing note beside the refusal.

        Returns:
            The native verdict, with one issue for a refusal.

        """
        del ctx
        if u.Cli.process_succeeded(result.outcome):
            return True, ()
        return False, (
            self._command_error_issue(
                result,
                self.gate_id,
                str(project_dir),
                hint=c.Infra.RELEASE_NOTES_HINT,
            ),
        )


__all__: list[str] = ["FlextInfraGatesReleaseNotes"]
