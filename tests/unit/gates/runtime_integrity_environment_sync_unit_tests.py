"""The environment-sync remedy and package scope, proven without provisioning.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import ClassVar, override

from flext_infra import r, u as infra_u
from flext_infra.gates import FlextInfraGatesRuntimeIntegrity
from tests import c, m, p, t, tm, u

_NATIVE = "error: The environment is outdated"
_REMEDY = "make setup"
_MANAGED = '[submodule "member"]\n\tpath = member\n\turl = https://example.org/m.git\n'
_UNMANAGED = (
    '[submodule "peer"]\n\tpath = peer\n\turl = https://example.org/p.git\n'
    "\tflext-managed = false\n"
)


class _FakeRunner(infra_u.Cli):
    """The runner reports one declared child outcome instead of spawning it."""

    outcome: ClassVar[m.Cli.ProcessOutcome] = m.Cli.ProcessOutcome(
        raw_return_code=0, timed_out=False, forwarded_signal=None
    )

    @classmethod
    @override
    def run_raw(
        cls,
        cmd: Sequence[str],
        cwd: t.Cli.TextPath | None = None,
        timeout: int | None = None,
        *,
        options: p.Cli.ProcessOptions | None = None,
        capture: bool = True,
        env: Mapping[str, str] | None = None,
        remove_env_keys: Sequence[str] | None = None,
    ) -> p.Result[p.Cli.CommandOutput]:
        return r[p.Cli.CommandOutput].ok(
            m.Cli.CommandOutput(outcome=cls.outcome, stderr=_NATIVE)
        )


class TestsFlextInfraRuntimeIntegrityEnvironmentSyncUnit:
    """The remedy names ``make setup`` only for the native outdated exit."""

    @staticmethod
    @c.Tests.MARK.parametrize(
        ("return_code", "timed_out", "signal", "remedied"),
        [
            (1, False, None, True),
            (2, False, None, False),
            (1, True, None, False),
            (1, False, 15, False),
        ],
    )
    def test_the_remedy_follows_the_native_outdated_exit_only(
        tmp_path: Path,
        return_code: int,
        *,
        timed_out: bool,
        signal: int | None,
        remedied: bool,
    ) -> None:
        """Exit 1 gets the remedy; other exits, timeouts and signals keep native."""

        class _Runner(_FakeRunner):
            outcome = m.Cli.ProcessOutcome(
                raw_return_code=return_code,
                timed_out=timed_out,
                forwarded_signal=signal,
            )

        execution = FlextInfraGatesRuntimeIntegrity(
            tmp_path, runner=_Runner
        ).native_execution(
            c.Infra.ENVIRONMENT_SYNC,
            ("uv", "sync"),
            tmp_path,
            u.Tests.gate_context(tmp_path),
        )
        tm.fail(execution.result.passed)
        message = execution.issues[0].message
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

    @staticmethod
    @c.Tests.MARK.parametrize(
        ("gitmodules", "all_packages"),
        [
            (None, False),
            (_MANAGED, True),
            (_UNMANAGED, False),
            (_MANAGED + _UNMANAGED, True),
        ],
    )
    def test_all_packages_follows_the_governed_members(
        tmp_path: Path, gitmodules: str | None, *, all_packages: bool
    ) -> None:
        """Only governed members make the workspace profile that syncs them."""
        if gitmodules is not None:
            (tmp_path / c.Infra.GITMODULES).write_text(gitmodules, encoding="utf-8")
        command = tm.ok(
            FlextInfraGatesRuntimeIntegrity.environment_sync_command(
                Path("uv"), Path("python"), tmp_path
            )
        )
        tm.that("--all-packages" in command, eq=all_packages)

    @staticmethod
    def test_a_malformed_gitmodules_fails_with_its_cause(tmp_path: Path) -> None:
        """An invalid workspace contract is a failed result naming the cause."""
        (tmp_path / c.Infra.GITMODULES).write_text(
            '[submodule "broken"]\n\turl = x\n', encoding="utf-8"
        )
        failed = FlextInfraGatesRuntimeIntegrity.environment_sync_command(
            Path("uv"), Path("python"), tmp_path
        )
        tm.fail(failed.success)
        tm.that(failed.error or "", has="submodule")
