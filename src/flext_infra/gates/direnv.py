"""FLEXT direnv environment contract gate.

Two fail-closed stages per checked workspace: the static environment-file
contracts (see ``flext_infra.workspace.environment_contracts``) followed by a
real ``direnv exec`` activation smoke. A workspace without ``.envrc`` skips.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import time
from collections.abc import Sequence
from typing import TYPE_CHECKING, ClassVar, override

from flext_infra import c, m, p, u
from flext_infra.gates import FlextInfraGates
from flext_infra.workspace import FlextInfraWorkspaceEnvironmentContracts

if TYPE_CHECKING:
    from pathlib import Path


class FlextInfraGatesDirenv(FlextInfraGates):
    """Enforce direnv file contracts, then prove real activation."""

    gate_id: ClassVar[str] = "direnv"
    gate_name: ClassVar[str] = "DIRENV ENVIRONMENT CONTRACT"
    can_fix: ClassVar[bool] = False

    @staticmethod
    def _contract_boundary() -> type[p.Infra.WorkspaceEnvironmentContracts]:
        """Return the contract owner typed at its published ``p.Infra`` boundary.

        Returns:
            The contract owner typed at its published ``p.Infra`` boundary.

        """
        return FlextInfraWorkspaceEnvironmentContracts

    @staticmethod
    def _contract_issue(
        file: str,
        violation: p.Infra.EnvironmentContractViolation,
    ) -> p.Infra.Issue:
        """Render one typed contract violation as a gate issue.

        Returns:
            The resulting ``m.Infra.Issue``.

        """
        return m.Infra.Issue(
            file=file,
            line=violation.line,
            column=0,
            code="DIRENV_CONTRACT",
            message=f"line {violation.line}: {violation.message}",
            severity="ERROR",
        )

    @override
    def check(
        self,
        project_dir: Path,
        ctx: p.Infra.GateContext,
    ) -> p.Infra.GateExecution:
        """Run the static contracts, then the activation smoke.

        Returns:
            The resulting ``m.Infra.GateExecution``.

        """
        started = time.monotonic()
        envrc = project_dir / c.Infra.ENVRC_FILENAME
        if not envrc.is_file():
            return self._skip_result(project_dir, ctx, started)
        content = u.Cli.files_read_text(envrc)
        if content.failure:
            issue = m.Infra.Issue(
                file=c.Infra.ENVRC_FILENAME,
                line=0,
                column=0,
                code="DIRENV_READ",
                message=content.error or f"cannot read {envrc}",
                severity="ERROR",
            )
            return self._build_gate_execution(
                m.Infra.GateExecutionParams.model_validate({
                    "project_dir": project_dir,
                    "verdict": False,
                    "issues": (issue,),
                    "raw_output": issue.message,
                    "started": started,
                }),
                ctx,
            )
        violations = self._contract_boundary().envrc_contract_violations(
            content.value,
            root=project_dir,
        )
        issues = tuple(
            FlextInfraGatesDirenv._contract_issue(c.Infra.ENVRC_FILENAME, violation)
            for violation in violations
        )
        local = project_dir / c.Infra.ENVRC_LOCAL_RELPATH
        if local.is_file():
            local_read = u.Cli.files_read_text(local)
            if local_read.failure:
                issues = (
                    *issues,
                    m.Infra.Issue(
                        file=c.Infra.ENVRC_LOCAL_RELPATH,
                        line=0,
                        column=0,
                        code="DIRENV_READ",
                        message=local_read.error or f"cannot read {local}",
                        severity="ERROR",
                    ),
                )
            else:
                issues = (
                    *issues,
                    *(
                        FlextInfraGatesDirenv._contract_issue(
                            c.Infra.ENVRC_LOCAL_RELPATH,
                            violation,
                        )
                        for violation in (
                            self._contract_boundary().envrc_local_contract_violations(
                                local_read.value,
                            )
                        )
                    ),
                )
        if issues:
            return self._build_gate_execution(
                m.Infra.GateExecutionParams.model_validate({
                    "project_dir": project_dir,
                    "verdict": False,
                    "issues": tuple(issues),
                    "raw_output": "\n".join(issue.message for issue in issues),
                    "started": started,
                }),
                ctx,
            )
        return super().check(project_dir, ctx)

    @override
    def _get_check_dirs(
        self,
        project_dir: Path,
        ctx: p.Infra.GateContext,
    ) -> Sequence[str]:
        """One marker dir drives the base flow; the smoke targets the root.

        Returns:
            The resulting ``Sequence[str]``.

        """
        del ctx
        return (
            (str(project_dir),)
            if (project_dir / c.Infra.ENVRC_FILENAME).exists()
            else ()
        )

    @override
    def _build_check_command(
        self,
        project_dir: Path,
        ctx: p.Infra.GateContext,
        check_dirs: Sequence[str],
    ) -> Sequence[str]:
        """Activate the workspace environment for one no-op command.

        Returns:
            The resulting ``Sequence[str]``.

        """
        _ = ctx, check_dirs
        return (c.Infra.CLI_DIRENV, "exec", str(project_dir), c.ParserBooleanToken.TRUE)

    @override
    def _parse_check_output(
        self,
        result: p.Cli.CommandOutput,
        project_dir: Path,
        ctx: p.Infra.GateContext,
    ) -> tuple[bool, Sequence[p.Infra.Issue]]:
        """Pass only on a zero-exit activation; fail with one actionable line.

        Returns:
            The resulting ``tuple[bool, Sequence[p.Infra.Issue]]``.

        """
        _ = ctx
        if u.Cli.process_succeeded(result.outcome):
            return True, ()
        lines = [
            line.strip()
            for line in (result.stderr.strip() or result.stdout.strip()).splitlines()
            if c.Infra.DIRENV_EXIT_STATUS_LINE not in line
        ]
        cause = lines[-1] if lines else "no diagnostic output"
        detail = f"direnv exec {project_dir} true failed: {cause}"
        return (
            False,
            (
                m.Infra.Issue(
                    file=c.Infra.ENVRC_FILENAME,
                    line=0,
                    column=0,
                    code="DIRENV_ACTIVATE",
                    message=detail,
                    severity="ERROR",
                ),
            ),
        )


__all__: tuple[str, ...] = ("FlextInfraGatesDirenv",)
