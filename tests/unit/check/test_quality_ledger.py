"""Prove the quality metrics ledger derives one compact row per invocation.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import json
from pathlib import Path

from tests import c, m, tm, u


class TestsFlextInfraQualityLedger:
    """Exercise the ledger through the public utilities owner."""

    @staticmethod
    def _summary(duration: float = 0.5) -> m.Infra.CheckReportSummary:
        """One real summary: a passing lint and a failing tests gate.

        Args:
            duration: The lint gate's recorded duration in seconds.

        Returns:
            The published check summary to derive metrics from.

        """
        return m.Infra.CheckReportSummary.model_validate({
            "phase": c.Infra.CheckPhase.COMPLETE,
            "requested_gates": ("lint", "tests"),
            "targets": (),
            "results": (
                m.Infra.ProjectResult(
                    project="flext-infra",
                    gates={
                        "lint": m.Infra.GateExecution(
                            result=m.Infra.GateResult(
                                project="flext-infra",
                                gate="lint",
                                passed=True,
                                duration=duration,
                            ),
                            outcome=c.Infra.ToolOutcome.CLEAN,
                        ),
                        "tests": m.Infra.GateExecution(
                            result=m.Infra.GateResult(
                                project="flext-infra",
                                gate="tests",
                                passed=False,
                                duration=1.25,
                            ),
                            outcome=c.Infra.ToolOutcome.FINDINGS,
                        ),
                    },
                ),
            ),
            "selected_files": (),
        })

    @staticmethod
    def test_the_ledger_appends_one_derived_row_per_invocation(
        tmp_path: Path,
    ) -> None:
        """Each record appends one compact row with per-gate aggregates."""
        u.Tests.initialize_git_repo(tmp_path)
        (tmp_path / "config").mkdir()
        (tmp_path / "config" / "codegen.yaml").write_text(
            "Infra:\n  codegen:\n    make:\n"
            "      quality_ledger_path: .reports/quality/ledger.jsonl\n",
            encoding=c.DEFAULT_ENCODING,
        )
        summary = TestsFlextInfraQualityLedger._summary()
        ledger = tmp_path / ".reports" / "quality" / "ledger.jsonl"
        tm.that(tm.ok(u.Infra.quality_ledger_record(tmp_path, summary)), eq=ledger)
        tm.that(tm.ok(u.Infra.quality_ledger_record(tmp_path, summary)), eq=ledger)
        rows = [
            json.loads(line)
            for line in ledger.read_text(encoding=c.DEFAULT_ENCODING).splitlines()
        ]
        tm.that(len(rows), eq=2)
        tm.that(rows[0]["projects"], eq=1)
        tm.that(rows[0]["phase"], eq="complete")
        tm.that(
            [
                (row["gate"], row["passed"], row["findings"], row["duration_ms"])
                for row in rows[0]["gates"]
            ],
            eq=[("lint", True, 0, 500), ("tests", False, 0, 1250)],
        )

    @staticmethod
    def test_the_trend_compares_the_latest_row_with_the_previous_one(
        tmp_path: Path,
    ) -> None:
        """The trend reports each gate's last metric and its delta."""
        u.Tests.initialize_git_repo(tmp_path)
        (tmp_path / "config").mkdir()
        (tmp_path / "config" / "codegen.yaml").write_text(
            "Infra:\n  codegen:\n    make:\n"
            "      quality_ledger_path: .reports/quality/ledger.jsonl\n",
            encoding=c.DEFAULT_ENCODING,
        )
        tm.ok(
            u.Infra.quality_ledger_record(
                tmp_path, TestsFlextInfraQualityLedger._summary(duration=0.5)
            )
        )
        tm.ok(
            u.Infra.quality_ledger_record(
                tmp_path, TestsFlextInfraQualityLedger._summary(duration=2.0)
            )
        )
        trends = tm.ok(u.Infra.quality_ledger_trend(tmp_path))
        tm.that([trend.gate for trend in trends], eq=["lint", "tests"])
        tm.that(trends[0].latest.duration_ms, eq=2000)
        previous = trends[0].previous
        tm.that(previous is not None and previous.duration_ms, eq=500)
        tm.that(trends[0].finding_delta, eq=0)
