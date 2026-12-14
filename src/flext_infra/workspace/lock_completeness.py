"""Verify native lock consistency through the declared uv runtime.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra import c, m, p, r, u
from flext_infra.workspace import FlextInfraWorkspaceDetector


class FlextInfraWorkspaceLockCompleteness:
    """Delegate manifest freshness and graph completeness to native uv."""

    @classmethod
    def execute_request(cls, request: p.Infra.WorkspaceRequest) -> p.Result[int]:
        """Verify the native project elected for the supplied checkout.

        Returns:
            Zero after native validation, or its original execution failure.

        """
        return cls.verify_lock(request.repository_root)

    @staticmethod
    def verify_lock(repository_root: Path) -> p.Result[int]:
        """Check the lock without resolution, installation or lock mutation.

        A stale lock (native ``uv lock --check`` exit 1) fails naming
        ``make upg``, the only verb that changes requirements and locks; any
        other native failure keeps its original classification. The check keeps
        network access: a lock uv must re-resolve needs metadata a cold cache
        lacks, which offline would misreport as stale.

        Returns:
            Zero after native validation, or its original execution failure.

        """
        context = FlextInfraWorkspaceDetector.resolution_context(repository_root)
        if context.failure:
            return r[int].from_failure(context)
        selected = context.value
        executable = u.Infra.managed_mise_binary(c.Infra.UV, selected.runtime_root)
        if executable.failure:
            return r[int].from_failure(executable)
        checked = u.Cli.run(
            (
                str(executable.value),
                "lock",
                "--check",
                "--project",
                str(selected.runtime_root),
                "--python",
                str(
                    u.Infra.runtime_python(
                        selected.project_root, runtime_root=selected.runtime_root
                    )
                ),
                "--no-python-downloads",
            ),
            m.Cli.RunRequest(
                check=False,
                cwd=selected.runtime_root,
                env={"MISE_AUTO_INSTALL": c.ParserBooleanToken.ZERO},
                remove_env_keys=(
                    flext_infra.config
                ).Infra.codegen.make.native_environment_unset,
                timeout=c.Infra.TIMEOUT_LONG,
            ),
        )
        if checked.failure:
            return r[int].from_failure(checked)
        native = checked.value
        outcome = native.outcome
        diagnostic = native.stderr.strip() or native.stdout.strip()
        if (
            outcome.raw_return_code == c.Infra.ENVIRONMENT_STALE_EXIT_CODE
            and not outcome.timed_out
            and outcome.forwarded_signal is None
        ):
            return r[int].fail(
                f"{c.Infra.LOCK_STALE_REMEDY} {selected.lock_path}: {diagnostic}"
            )
        return (
            u.Infra
            .process_exit_result(outcome)
            .map(lambda _: 0)
            .map_error(lambda error: f"{error}: {diagnostic}")
        )


__all__: tuple[str, ...] = ("FlextInfraWorkspaceLockCompleteness",)
