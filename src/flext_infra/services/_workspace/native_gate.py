"""Run an admitted native gate.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from flext_infra import c, m, p, r, u


class FlextInfraWorkspaceNativeGate:
    """Run an admitted native gate."""

    @staticmethod
    def native_gate(params: p.Infra.NativeGateRequest) -> p.Cli.ErasedCommandResult:
        """Run the native gate under the existing admission and supervisor.

        Returns:
            The native result, preserving its exit outcome.

        """
        budget = m.Infra.RouteBudgetSpec(
            budget_seconds=params.budget_seconds,
            grace_seconds=min(
                c.Infra.TIMEOUT_KILL_AFTER_SECONDS, params.budget_seconds // 2
            ),
        )
        with u.Infra.gate_admitted(
            c.Infra.VERB_NATIVE_GATE, params.repository_root, budget
        ):
            result = u.Cli.run(
                params.argv,
                m.Cli.RunRequest(
                    check=False,
                    cwd=params.repository_root,
                    output=c.Cli.ProcessOutputMode.INHERIT,
                ),
            )
        if result.failure:
            return r[int].from_failure(result)
        return u.Infra.process_exit_result(result.value.outcome)


__all__: list[str] = ["FlextInfraWorkspaceNativeGate"]
