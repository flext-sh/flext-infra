"""Tests for the shared child-process outcome mapping.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from tests import c, m, tm, u


class TestsFlextInfraProcessExitResult:
    """A child that timed out or was signalled fails, never reads as success."""

    @staticmethod
    def test_clean_exit_succeeds() -> None:
        """A zero status without timeout or signal is success."""
        outcome = m.Cli.ProcessOutcome(
            raw_return_code=0, timed_out=False, forwarded_signal=None
        )
        tm.that(tm.ok(u.Infra.process_exit_result(outcome)), eq=0)

    @staticmethod
    def test_timeout_fails_with_the_timeout_status_even_at_zero() -> None:
        """A converge that exceeds its budget fails the route with the timeout."""
        outcome = m.Cli.ProcessOutcome(
            raw_return_code=0, timed_out=True, forwarded_signal=None
        )
        failed = u.Infra.process_exit_result(outcome)
        tm.fail(failed.success)
        tm.that(failed.error_code, eq=c.Infra.PROCESS_EXIT_ERROR_CODE)
        exit_data = m.Infra.ProcessExit.model_validate(failed.error_data)
        tm.that(exit_data.exit_code, eq=c.Infra.PROCESS_TIMEOUT_EXIT_CODE)
        tm.that(exit_data.classification, eq="timeout")

    @staticmethod
    def test_signal_and_plain_failure_keep_their_status() -> None:
        """A negative status maps to the signal offset; a positive one is kept."""
        signalled = u.Infra.process_exit_result(
            m.Cli.ProcessOutcome(
                raw_return_code=-9, timed_out=False, forwarded_signal=None
            )
        )
        signal_data = m.Infra.ProcessExit.model_validate(signalled.error_data)
        tm.that(signal_data.exit_code, eq=c.Infra.PROCESS_SIGNAL_EXIT_OFFSET + 9)
        tm.that(signal_data.classification, eq="signal")
        plain = u.Infra.process_exit_result(
            m.Cli.ProcessOutcome(
                raw_return_code=3, timed_out=False, forwarded_signal=None
            )
        )
        plain_data = m.Infra.ProcessExit.model_validate(plain.error_data)
        tm.that(plain_data.exit_code, eq=3)
        tm.that(plain_data.classification, eq="failure")

    @staticmethod
    def test_forwarded_signal_fails_even_at_zero() -> None:
        """A signal forwarded to a child that then exits zero is still a failure."""
        forwarded = u.Infra.process_exit_result(
            m.Cli.ProcessOutcome(raw_return_code=0, timed_out=False, forwarded_signal=2)
        )
        tm.that(forwarded.failure, eq=True)
        data = m.Infra.ProcessExit.model_validate(forwarded.error_data)
        tm.that(data.exit_code, eq=c.Infra.PROCESS_SIGNAL_EXIT_OFFSET + 2)
        tm.that(data.classification, eq="signal")
