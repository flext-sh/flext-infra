"""Original gate evidence admission owned by the signed gate attestation.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_cli import u

import flext_infra
from flext_infra._utilities._git import FlextInfraUtilitiesGitRepo

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from flext_infra import p


class FlextInfraUtilitiesGitAttestationEvidence(FlextInfraUtilitiesGitRepo):
    """Admit original receipts and producer reports before a gate is attested."""

    @classmethod
    def _original_report_outcome(
        cls,
        repo_root: Path,
        evidence: p.Infra.GateExecutionFacts,
    ) -> p.Result[flext_infra.c.Infra.ToolOutcome]:
        """Derive completeness from original typed producer reports.

        Returns:
            The resulting ``p.Result[c.Infra.ToolOutcome]``.

        """
        result_type = flext_infra.r[flext_infra.c.Infra.ToolOutcome]
        try:
            return cls._producer_report_outcome(repo_root, evidence)
        except ValueError as exc:
            return result_type.fail(str(exc), exception=exc)

    @classmethod
    def _producer_report_outcome(
        cls,
        repo_root: Path,
        evidence: p.Infra.GateExecutionFacts,
    ) -> p.Result[flext_infra.c.Infra.ToolOutcome]:
        """Dispatch original evidence to its declared producer contract.

        Returns:
            The producer classification or its first admission failure.

        """
        result_type = flext_infra.r[flext_infra.c.Infra.ToolOutcome]
        if evidence.gate == flext_infra.c.Infra.VERB_CHECK:
            return cls._original_check_outcome(repo_root, evidence)
        if evidence.gate == flext_infra.c.Infra.VERB_TEST:
            return cls._original_test_outcome(repo_root, evidence)
        return result_type.fail(
            f"original report admission is not wired for stage: {evidence.gate}",
        )

    @classmethod
    def _original_check_outcome(
        cls,
        repo_root: Path,
        evidence: p.Infra.GateExecutionFacts,
    ) -> p.Result[flext_infra.c.Infra.ToolOutcome]:
        result_type = flext_infra.r[flext_infra.c.Infra.ToolOutcome]
        if (
            not evidence.intent.requested_gates
            or evidence.intent.test_selection is not None
        ):
            return result_type.fail("checker proof has unrelated producer intent")
        source = cls._report_contract_bytes(
            repo_root,
            evidence.reports,
            flext_infra.c.Infra.GateEvidenceReportKind.CHECK_SARIF,
        )
        if source.failure:
            return result_type.from_failure(source)
        report = flext_infra.m.Infra.SarifReport.model_validate_json(source.value)
        if (
            report.properties is None
            or report.properties.phase != evidence.intent.phase
            or tuple(report.properties.requested_gates)
            != evidence.intent.requested_gates
        ):
            return result_type.fail(
                "checker report differs from original phase or requested gates"
            )
        return cls._check_report_outcome(report)

    @classmethod
    def _original_test_outcome(
        cls,
        repo_root: Path,
        evidence: p.Infra.GateExecutionFacts,
    ) -> p.Result[flext_infra.c.Infra.ToolOutcome]:
        result_type = flext_infra.r[flext_infra.c.Infra.ToolOutcome]
        selection = evidence.intent.test_selection
        if selection is None or evidence.intent.requested_gates:
            return result_type.fail("test proof has unrelated producer intent")
        source = cls._report_contract_bytes(
            repo_root,
            evidence.reports,
            flext_infra.c.Infra.GateEvidenceReportKind.PYTEST_CONTEXT,
        )
        if source.failure:
            return result_type.from_failure(source)
        context = flext_infra.m.Infra.PytestRunContext.model_validate_json(source.value)
        if context.execution_mode != selection.execution_mode:
            return result_type.fail("test report differs from original operation")
        return cls._pytest_report_outcome(
            repo_root,
            evidence.reports,
            evidence.process,
        )

    @staticmethod
    def _check_report_outcome(
        report: p.Infra.SarifReport,
    ) -> p.Result[flext_infra.c.Infra.ToolOutcome]:
        summary = report.properties
        if summary is None or not summary.targets or not summary.results:
            return flext_infra.r[flext_infra.c.Infra.ToolOutcome].fail(
                "check report has no completed target inventory"
            )
        if not summary.complete:
            return flext_infra.r[flext_infra.c.Infra.ToolOutcome].fail(
                "check report target accounting is incomplete"
            )
        executions = tuple(
            execution
            for result in summary.results
            for execution in result.gates.values()
        )
        if any(
            execution.outcome == flext_infra.c.Infra.ToolOutcome.ERROR
            or any(
                issue.code == flext_infra.c.Infra.ToolOutcome.ERROR
                for issue in execution.issues
            )
            for execution in executions
        ):
            return flext_infra.r[flext_infra.c.Infra.ToolOutcome].fail(
                "check report contains an operational failure"
            )
        return flext_infra.r[flext_infra.c.Infra.ToolOutcome].ok(
            flext_infra.c.Infra.ToolOutcome.FINDINGS
            if any(
                execution.outcome == flext_infra.c.Infra.ToolOutcome.FINDINGS
                or execution.issues
                for execution in executions
            )
            else flext_infra.c.Infra.ToolOutcome.CLEAN,
        )

    @classmethod
    def _pytest_report_outcome(
        cls,
        repo_root: Path,
        reports: Sequence[p.Infra.GateReportEvidence],
        expected_process: p.Cli.ProcessOutcome,
    ) -> p.Result[flext_infra.c.Infra.ToolOutcome]:
        result_type = flext_infra.r[flext_infra.c.Infra.ToolOutcome]
        process_source = cls._report_contract_bytes(
            repo_root,
            reports,
            flext_infra.c.Infra.GateEvidenceReportKind.PYTEST_PROCESS,
        )
        accounting_source = cls._report_contract_bytes(
            repo_root,
            reports,
            flext_infra.c.Infra.GateEvidenceReportKind.PYTEST_ACCOUNTING,
        )
        diagnostics_source = cls._report_contract_bytes(
            repo_root,
            reports,
            flext_infra.c.Infra.GateEvidenceReportKind.PYTEST_DIAGNOSTICS,
        )
        for source in (process_source, accounting_source, diagnostics_source):
            if source.failure:
                return result_type.from_failure(source)
        process = flext_infra.m.Cli.ProcessOutcome.model_validate_json(
            process_source.value
        )
        accounting = flext_infra.m.Infra.TestmonRunAccounting.model_validate_json(
            accounting_source.value
        )
        diagnostics = flext_infra.m.Infra.PytestDiagnostics.model_validate_json(
            diagnostics_source.value
        )
        process_valid = (
            process == expected_process
            and not process.timed_out
            and process.forwarded_signal is None
            and process.raw_return_code in {0, 1}
        )
        accounting_valid = (
            accounting.inventory_count is not None
            and bool(accounting.executed_count)
            and accounting.executed_count == accounting.reported_count
            and accounting.executed_count + accounting.deselected_count
            == accounting.inventory_count
        )
        diagnostics_valid = (
            len(diagnostics.reported_node_ids) == accounting.reported_count
            and not diagnostics.error_count
            and not diagnostics.collection_failed_count
            and not diagnostics.collection_skipped_count
            and diagnostics.skipped_count <= len(diagnostics.connectivity_skip_cases)
        )
        if not (process_valid and accounting_valid and diagnostics_valid):
            return result_type.fail(
                "test reports contain incomplete or operational execution"
            )
        return result_type.ok(
            flext_infra.c.Infra.ToolOutcome.FINDINGS
            if diagnostics.failed_count
            or diagnostics.warning_count
            or diagnostics.skipped_count
            else flext_infra.c.Infra.ToolOutcome.CLEAN,
        )

    @classmethod
    def _report_contract_bytes(
        cls,
        repo_root: Path,
        reports: Sequence[p.Infra.GateReportEvidence],
        kind: flext_infra.c.Infra.GateEvidenceReportKind,
    ) -> p.Result[bytes]:
        selected = tuple(report for report in reports if report.kind == kind)
        if len(selected) != 1:
            return flext_infra.r[bytes].fail(f"one original {kind} report is required")
        return cls._report_bytes(repo_root, selected[0])

    @staticmethod
    def _report_bytes(
        repo_root: Path,
        report: p.Infra.GateReportEvidence,
    ) -> p.Result[bytes]:
        original = u.Cli.atomic_read_binary_file_state(
            repo_root / report.path, required=True
        )
        if original.failure:
            return flext_infra.r[bytes].from_failure(original)
        content = original.value.content
        if content is None:
            return flext_infra.r[bytes].fail(
                f"required report has no captured bytes: {report.path}"
            )
        if f"sha256:{u.Cli.sha256_bytes(content)}" != report.digest:
            return flext_infra.r[bytes].fail(
                f"original report digest does not match: {report.path}"
            )
        return flext_infra.r[bytes].ok(content)


__all__: list[str] = ["FlextInfraUtilitiesGitAttestationEvidence"]
