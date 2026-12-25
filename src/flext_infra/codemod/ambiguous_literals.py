"""Warnings and report of the literals a mod run kept for manual treatment.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from pathlib import Path

from flext_infra import c, m, p, r, t, u


class FlextInfraCodemodAmbiguousLiterals:
    """Collect the literals of one mod run and publish them when it ends."""

    def __init__(self, root: Path, progress: p.Infra.ModProgress) -> None:
        """Bind the repository that owns the report and the progress transport."""
        self._root = root
        self._progress = progress
        self._literals: tuple[p.Infra.AmbiguousLiteral, ...] | None = None

    def run(
        self,
        rope: p.Infra.RopeWorkspaceDsl,
        operation: Callable[[], p.Result[t.Cli.ResultValue]],
    ) -> p.Result[t.Cli.ResultValue]:
        """Run one mod operation, then warn about each literal it kept.

        Returns:
            The operation's result, or the report failure of a successful one.

        """
        rope.ambiguous_literal_recorder = self._record
        result = operation()
        reported = self._report()
        if reported.failure and result.failure:
            self._progress.emit(f"WARNING mod: report not written: {reported.error}")
        elif reported.failure:
            return r[t.Cli.ResultValue].from_failure(reported)
        return result

    def _record(self, literals: Sequence[p.Infra.AmbiguousLiteral], /) -> None:
        """Keep only what the latest literal phase left ambiguous."""
        self._literals = tuple(
            sorted(literals, key=lambda kept: (str(kept.path), kept.line))
        )

    def _report(self) -> p.Result[bool]:
        """Warn about each kept literal and replace the previous report.

        A run whose literal phase never started inspected nothing, so it leaves
        the previous report in place.

        Returns:
            Whether a report was written, or the write failure.

        """
        if self._literals is None:
            return r[bool].ok(value=False)
        report = c.Infra.AMBIGUOUS_LITERALS_REPORT_RELATIVE_PATH
        if self._literals:
            details = "".join(
                f"\nWARNING {kept.path}:{kept.line}: {kept.literal} may be "
                f"{' or '.join(kept.candidates)}"
                for kept in self._literals
            )
            self._progress.emit(
                f"WARNING mod: {len(self._literals)} literal(s) equal several "
                "constants and were kept; treat them by hand "
                f"(report: {report}){details}"
            )
        return u.Cli.json_write(
            self._root / report,
            m.Infra.AmbiguousLiteralReport.model_validate({
                "literals": tuple(kept.model_dump() for kept in self._literals)
            }).model_dump(mode="json"),
        )


__all__: list[str] = ["FlextInfraCodemodAmbiguousLiterals"]
