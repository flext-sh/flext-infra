"""The environment-sync remedy and package scope, proven without provisioning.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from flext_infra.gates import FlextInfraGatesRuntimeIntegrity
from tests import c, m, tm

_NATIVE = "error: The environment is outdated"
_REMEDY = "make setup"


class TestsFlextInfraRuntimeIntegrityEnvironmentSyncUnit:
    """The remedy names ``make setup`` only for the native outdated exit."""

    @c.Tests.MARK.parametrize(
        ("return_code", "timed_out", "signal", "remedied"),
        [
            (1, False, None, True),
            (2, False, None, False),
            (1, True, None, False),
            (1, False, 15, False),
        ],
    )
    @staticmethod
    def test_the_remedy_follows_the_native_outdated_exit_only(
        tmp_path: Path,
        return_code: int,
        *,
        timed_out: bool,
        signal: int | None,
        remedied: bool,
    ) -> None:
        """Exit 1 gets the remedy; other exits, timeouts and signals keep native."""
        native = m.Cli.CommandOutput(
            outcome=m.Cli.ProcessOutcome(
                raw_return_code=return_code,
                timed_out=timed_out,
                forwarded_signal=signal,
            ),
            stderr=_NATIVE,
        )
        gate = FlextInfraGatesRuntimeIntegrity(repository_root=tmp_path)
        message = gate._native_issue(  # ruff: ignore[private-member-access]
            native, c.Infra.ENVIRONMENT_SYNC, tmp_path
        ).message
        # An interrupted child reports its cause; a finished one its stderr.
        tm.that(
            message,
            has=(
                f"timed_out={timed_out}; forwarded_signal={signal}"
                if timed_out or signal is not None
                else _NATIVE
            ),
        )
        tm.that(_REMEDY in message, eq=remedied)

    @c.Tests.MARK.parametrize("workspace", [True, False])
    @staticmethod
    def test_all_packages_follows_the_workspace_profile(
        tmp_path: Path, *, workspace: bool
    ) -> None:
        """A ``.gitmodules`` root syncs members, so the proof adds them too."""
        if workspace:
            (tmp_path / c.Infra.GITMODULES).write_text("", encoding="utf-8")
        command = FlextInfraGatesRuntimeIntegrity.environment_sync_command(
            Path("uv"), Path("python"), tmp_path
        )
        tm.that("--all-packages" in command, eq=workspace)
