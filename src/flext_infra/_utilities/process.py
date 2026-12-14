"""Canonical process-exit classification utilities.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_cli import u

import flext_infra

if TYPE_CHECKING:
    from collections.abc import Sequence


class FlextInfraUtilitiesProcess:
    """Normalize external process exits without discarding their status."""

    @staticmethod
    def tool_outcome(
        outcome: flext_infra.p.Cli.ProcessOutcome,
        *,
        findings: int,
        findings_exit_codes: tuple[int, ...],
    ) -> flext_infra.c.Infra.ToolOutcome:
        """Classify one completed tool run as clean, findings or error.

        A tool completes cleanly with a success status and nothing reported,
        and completes with findings when it reports what it found under a
        success status or under a findings status it declares. Any other
        status, a timeout, a signal, or a findings status without a reported
        finding is an error.

        Returns:
            The outcome the run ended with.

        """
        if outcome.timed_out or outcome.forwarded_signal is not None:
            return flext_infra.c.Infra.ToolOutcome.ERROR
        status = outcome.raw_return_code
        if status == flext_infra.c.Cli.EXIT_CODE_SUCCESS:
            return (
                flext_infra.c.Infra.ToolOutcome.FINDINGS
                if findings
                else flext_infra.c.Infra.ToolOutcome.CLEAN
            )
        if status in findings_exit_codes and findings:
            return flext_infra.c.Infra.ToolOutcome.FINDINGS
        return flext_infra.c.Infra.ToolOutcome.ERROR

    @staticmethod
    def native_probe(
        cmd: Sequence[str],
        request: flext_infra.p.Cli.RunRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Cli.CommandOutput]:
        """Run one native probe whose child status alone decides success.

        A child that exits zero without a timeout or forwarded signal
        succeeds; whatever it wrote on stderr is a diagnostic without
        functional impact and is reported once at WARNING (ADR-001). Any
        other completion fails with the child's stderr, or its stdout when
        stderr is empty.

        Returns:
            The successful command output, or the child's failure.

        """
        run = u.Cli.run(cmd, request)
        if run.failure:
            return run
        output = run.value
        if not u.Cli.process_succeeded(output.outcome):
            return flext_infra.r[flext_infra.p.Cli.CommandOutput].fail(
                output.stderr or output.stdout
            )
        if output.stderr.strip():
            u.warning(
                "native probe reported diagnostics",
                command=" ".join(cmd),
                stderr=output.stderr.strip(),
            )
        return run


__all__: list[str] = ["FlextInfraUtilitiesProcess"]
