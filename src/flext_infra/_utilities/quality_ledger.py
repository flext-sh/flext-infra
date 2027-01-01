"""Quality metrics trend ledger derived from the published check summary.

One compact JSON row is appended per checker invocation. Every field comes
from that invocation's own ``CheckReportSummary``, so the ledger measures
recorded outcomes: it never re-runs a gate, reads no tool directly and
invents no threshold.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from flext_infra import c, m, p, r
from flext_infra._utilities import FlextInfraUtilitiesProjectManagedArtifacts


class FlextInfraUtilitiesQualityLedger:
    """Append one derived quality-metric row per checker invocation."""

    @classmethod
    def quality_ledger_record(
        cls,
        root: Path,
        summary: p.Infra.CheckReportSummary,
    ) -> p.Result[Path]:
        """Append this invocation's gate metrics to the declared trend ledger.

        Returns:
            The ledger path, or the first read or write failure.

        """
        inputs = FlextInfraUtilitiesProjectManagedArtifacts.load_codegen_inputs(root)
        if inputs.failure:
            return r[Path].from_failure(inputs)
        ledger = root / inputs.value.spec.make.quality_ledger_path
        try:
            entry = m.Infra.QualityLedgerEntry.model_validate({
                "recorded_at": datetime.now(UTC),
                "root": str(root.resolve()),
                "phase": summary.phase,
                "projects": len(summary.results),
                "gates": tuple(
                    {
                        "gate": gate,
                        "passed": passed,
                        "findings": findings,
                        "duration_ms": duration_ms,
                    }
                    for gate, (passed, findings, duration_ms) in sorted(
                        cls._gate_totals(summary).items()
                    )
                ),
            })
            ledger.parent.mkdir(parents=True, exist_ok=True)
            with ledger.open("a", encoding=c.DEFAULT_ENCODING) as stream:
                stream.write(f"{entry.model_dump_json()}\n")
        except (OSError, ValueError) as failure:
            return r[Path].fail(
                f"quality ledger write failed: {ledger}", exception=failure
            )
        return r[Path].ok(ledger)

    @classmethod
    def quality_ledger_trend(
        cls, root: Path
    ) -> p.Result[tuple[m.Infra.QualityGateTrend, ...]]:
        """Report each gate's latest metric against the one recorded before it.

        Returns:
            One trend per gate ordered by gate name, empty without a ledger,
            or the first read or parse failure.

        """
        inputs = FlextInfraUtilitiesProjectManagedArtifacts.load_codegen_inputs(root)
        if inputs.failure:
            return r[tuple[m.Infra.QualityGateTrend, ...]].from_failure(inputs)
        ledger = root / inputs.value.spec.make.quality_ledger_path
        if not ledger.is_file():
            return r[tuple[m.Infra.QualityGateTrend, ...]].ok(())
        try:
            entries = tuple(
                m.Infra.QualityLedgerEntry.model_validate_json(line)
                for line in ledger.read_text(encoding=c.DEFAULT_ENCODING).splitlines()
                if line.strip()
            )
        except (OSError, ValueError) as failure:
            return r[tuple[m.Infra.QualityGateTrend, ...]].fail(
                f"quality ledger unreadable: {ledger}", exception=failure
            )
        history: dict[str, list[m.Infra.QualityGateMetric]] = {}
        for entry in entries:
            for metric in entry.gates:
                history.setdefault(metric.gate, []).append(metric)
        return r[tuple[m.Infra.QualityGateTrend, ...]].ok(
            tuple(
                m.Infra.QualityGateTrend(
                    gate=gate,
                    latest=metrics[-1],
                    previous=metrics[-2] if len(metrics) > 1 else None,
                )
                for gate, metrics in sorted(history.items())
            )
        )

    @staticmethod
    def _gate_totals(
        summary: p.Infra.CheckReportSummary,
    ) -> dict[str, tuple[bool, int, int]]:
        """Aggregate each gate across every project the invocation reached.

        Returns:
            Gate name to (all passed, summed findings, summed milliseconds).

        """
        totals: dict[str, tuple[bool, int, int]] = {}
        for project in summary.results:
            for name, execution in project.gates.items():
                passed, findings, duration_ms = totals.get(name, (True, 0, 0))
                totals[name] = (
                    passed and execution.result.passed,
                    findings + execution.finding_count,
                    duration_ms + round(execution.result.duration * 1000),
                )
        return totals


__all__: list[str] = ["FlextInfraUtilitiesQualityLedger"]
