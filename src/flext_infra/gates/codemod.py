"""Codemod enforcement quality gate.

Runs the same ``refactor mod --check`` route ``make mod`` rewrites from
(ADR-028 Decision 18): every source an unpublished Rope candidate would write
is a blocking finding, beside the project's runtime import cycles and every
import outside the canonical lazy form (Decision 10).

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import time
from collections.abc import Sequence
from pathlib import Path
from typing import ClassVar, override

from flext_infra import c, m, p, u
from flext_infra.gates import FlextInfraGates


class FlextInfraGatesCodemod(FlextInfraGates):
    """Report pending Rope publications for the selected repository."""

    gate_id: ClassVar[str] = "codemod"
    gate_name: ClassVar[str] = "Codemod Enforcement"
    can_fix: ClassVar[bool] = False
    check_timeout: ClassVar[int] = c.Infra.TIMEOUT_LONG
    tool_name: ClassVar[str] = c.Infra.SARIF_TOOL_INFO["codemod"][0]
    tool_url: ClassVar[str] = c.Infra.SARIF_TOOL_INFO["codemod"][1]

    @override
    def check(
        self,
        project_dir: Path,
        ctx: p.Infra.GateContext,
    ) -> p.Infra.GateExecution:
        """Run the codemod check over the whole repository.

        Returns:
            The resulting ``m.Infra.GateExecution``.

        """
        return self._execute_check_command(project_dir, ctx, (), time.monotonic())

    @override
    def check_files(
        self,
        files: Sequence[Path],
        project_dir: Path,
        ctx: p.Infra.GateContext,
    ) -> p.Infra.GateExecution:
        """Judge the import form of the selected sources.

        A Rope candidate and an import cycle span modules: the check of the
        whole repository owns them. The form of an import is decided by the
        module that writes it.

        Returns:
            The resulting ``m.Infra.GateExecution``.

        Raises:
            FileNotFoundError: If a requested file does not exist.

        """
        if not files:
            return self.check(project_dir, ctx)
        for path in files:
            if not path.is_file():
                raise FileNotFoundError(path)
        started = time.monotonic()
        issues = u.Infra.codemod_import_form_issues(project_dir, files)
        return self._build_gate_execution(
            m.Infra.GateExecutionParams.model_validate({
                "project_dir": project_dir,
                "verdict": not issues,
                "issues": issues,
                "raw_output": "\n".join(issue.formatted for issue in issues),
                "started": started,
            }),
            ctx,
        )

    @override
    def _build_check_command(
        self,
        project_dir: Path,
        ctx: p.Infra.GateContext,
        check_dirs: Sequence[str],
    ) -> Sequence[str]:
        """Build the public ``refactor mod --check`` invocation.

        Returns:
            The resulting ``Sequence[str]``.

        """
        del ctx, check_dirs
        return self._python_module_command(
            "flext_infra",
            "refactor",
            "mod",
            "--check",
            "--repository-root",
            str(project_dir),
        )

    @override
    def _parse_check_output(
        self,
        result: p.Cli.CommandOutput,
        project_dir: Path,
        ctx: p.Infra.GateContext,
    ) -> tuple[bool, Sequence[p.Infra.Issue]]:
        """Report each pending publication, import cycle and forbidden import.

        Returns:
            Whether the check passed, and its issues.

        Raises:
            RuntimeError: If the check failed without naming a pending source.

        """
        del ctx
        prefix = c.Infra.CODEMOD_PENDING_PUBLICATION_PREFIX
        pending = tuple(
            m.Infra.Issue(
                file=line.removeprefix(prefix).strip(),
                line=1,
                column=1,
                code=c.Infra.CODEMOD_PENDING_PUBLICATION_CODE,
                message="refactor mod would rewrite this source",
                severity=str(c.Infra.GateSeverity.ERROR.value),
            )
            for line in result.stdout.splitlines()
            if line.startswith(prefix)
        )
        if not (pending or u.Cli.process_succeeded(result.outcome)):
            raise RuntimeError(result.stderr or result.stdout)
        issues = (
            *pending,
            *u.Infra.codemod_import_cycle_issues(project_dir),
            *u.Infra.codemod_import_form_issues(project_dir),
        )
        return (not issues, issues)


__all__: list[str] = ["FlextInfraGatesCodemod"]
