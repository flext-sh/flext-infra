"""Runtime integrity check in the existing gate engine.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import time
from collections.abc import Sequence
from pathlib import Path
from typing import ClassVar, override

from flext_infra import c, m, p, u
from flext_infra.gates import FlextInfraGates
from flext_infra.workspace import FlextInfraWorkspaceDetector


class FlextInfraGatesRuntimeIntegrity(FlextInfraGates):
    """Retain each existing runtime owner's native process exactly once."""

    gate_id: ClassVar[str] = c.Infra.RUNTIME_INTEGRITY
    gate_name: ClassVar[str] = "Runtime Integrity"

    def native_execution(
        self,
        name: str,
        command: Sequence[str],
        project_dir: Path,
        ctx: p.Infra.GateContext,
    ) -> p.Infra.GateExecution:
        """Run one native owner and retain its unmodified causal outcome.

        Returns:
            The native execution result.

        """
        started = time.monotonic()
        native = self._run(command, project_dir, ctx)
        passed = u.Cli.process_succeeded(native.outcome)
        issues = (
            ()
            if passed
            else (self._command_error_issue(native, name, str(project_dir)),)
        )
        component_ctx = ctx.model_copy(update={"reports_dir": ctx.reports_dir / name})
        return self._build_gate_execution(
            m.Infra.GateExecutionParams.model_validate({
                "project_dir": project_dir,
                "verdict": passed,
                "issues": tuple(issues),
                "raw_output": self._raw_output(native),
                "started": started,
            }),
            component_ctx,
        ).model_copy(
            update={
                "process": m.Cli.ProcessOutcome.model_validate(
                    native.outcome, from_attributes=True
                ),
                "outcome": (
                    c.Infra.ToolOutcome.CLEAN if passed else c.Infra.ToolOutcome.ERROR
                ),
            }
        )

    @override
    def check(
        self, project_dir: Path, ctx: p.Infra.GateContext
    ) -> p.Infra.GateExecution:
        """Execute the original owners through this check invocation.

        Returns:
            The combined execution of the original owners.

        """
        started = time.monotonic()
        runtime_root = (
            FlextInfraWorkspaceDetector
            .runtime_election(project_dir)
            .unwrap()
            .runtime_root
            if ctx.runtime_root is None
            else ctx.runtime_root
        )
        python = u.Infra.runtime_python(project_dir, runtime_root=runtime_root)
        uv = u.Infra.managed_mise_binary("uv", runtime_root).unwrap()
        infra = (str(python), "-m", "flext_infra")
        commands: tuple[tuple[str, Sequence[str]], ...] = (
            (
                "pip-check",
                (str(uv), "pip", "check", "--python", str(python)),
            ),
            (
                "lock-integrity",
                (
                    *infra,
                    "deps",
                    "verify-locks",
                    "--repository-root",
                    str(project_dir if ctx.runtime_root is None else runtime_root),
                ),
            ),
            (
                c.Infra.LOCK_FRESHNESS,
                (
                    *infra,
                    "workspace",
                    "verify-lock",
                    "--repository-root",
                    str(runtime_root),
                ),
            ),
            (
                "environment-provenance",
                (
                    *infra,
                    "workspace",
                    "verify-environment",
                    "--repository-root",
                    str(runtime_root),
                ),
            ),
            (
                "mise-proof",
                (
                    *infra,
                    "codegen",
                    "mise-proof",
                    "--repository-root",
                    str(runtime_root),
                    "--uv-executable",
                    str(uv),
                ),
            ),
        )
        components: dict[str, p.Infra.GateExecution] = {}
        for name, command in commands:
            execution = self.native_execution(name, command, project_dir, ctx)
            components[name] = execution
            if execution.interrupted or (ctx.fail_fast and not execution.result.passed):
                break
        issues = tuple(
            issue for execution in components.values() for issue in execution.issues
        )
        return self._build_gate_execution(
            m.Infra.GateExecutionParams.model_validate({
                "project_dir": (project_dir),
                "verdict": (
                    len(components) == len(commands)
                    and all(
                        execution.result.passed for execution in components.values()
                    )
                ),
                "issues": (tuple(issues)),
                "raw_output": (
                    "\n".join(
                        f"{name}: {execution.raw_receipt}"
                        for name, execution in components.items()
                    )
                ),
                "started": (started),
            }),
            ctx,
        ).model_copy(
            update={
                "components": components,
                "requested_components": tuple(name for name, _ in commands),
                "outcome": (
                    c.Infra.ToolOutcome.CLEAN
                    if len(components) == len(commands)
                    and all(item.result.passed for item in components.values())
                    else c.Infra.ToolOutcome.ERROR
                ),
            }
        )


__all__: list[str] = ["FlextInfraGatesRuntimeIntegrity"]
