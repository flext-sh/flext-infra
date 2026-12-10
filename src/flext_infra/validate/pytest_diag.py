"""Pytest diagnostics extraction service.

Extracts strict pytest diagnostics from JUnit XML and structured report-log outputs,
producing structured failure/error/warning/skip/slow-test reports.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from collections.abc import MutableSequence
from pathlib import Path
from typing import Annotated, override

from flext_infra import c, m, p, r, s, u
from flext_infra.validate import FlextInfraValidatePytest


class FlextInfraPytestDiagExtractor(
    FlextInfraValidatePytest,
    s[bool],
):
    """Extracts pytest diagnostics from the runner's required report artifacts.

    Parses required JUnit XML for structured failure/error/skip/timing data
    and the explicit report-log for every warning occurrence.
    The human-readable pytest log remains required diagnostic evidence.
    """

    junit: Annotated[Path, m.Field(description="JUnit XML path")]
    log_path: Annotated[Path, m.Field(description="Pytest log path")]
    report_log: Annotated[Path, m.Field(description="Pytest report-log JSONL path")]
    failed: Annotated[
        Path | None,
        m.Field(description="Path to write failed cases"),
    ] = None
    errors: Annotated[
        Path | None,
        m.Field(description="Path to write error traces"),
    ] = None
    warnings: Annotated[Path | None, m.Field(description="Path to write warnings")] = (
        None
    )
    slowest: Annotated[
        Path | None,
        m.Field(description="Path to write slowest entries"),
    ] = None
    skips: Annotated[
        Path | None,
        m.Field(description="Path to write skipped cases"),
    ] = None

    @classmethod
    def _extract_report_events(
        cls,
        report_log: Path,
        diag: p.Infra.DiagResult,
        *,
        interrupted: bool,
    ) -> p.Infra.DiagResult:
        """Read real test attempts and every warning independently of terminal text.

        Every reported node must show one setup and one teardown phase, plus a
        call phase whenever setup passed. A native failed worker-crash report
        explains missing phases only for that node; repeated phases still fail.
        An interrupted suite can report a passed setup and a call before
        teardown. Retain that in-flight item's observed phases. JUnit counts
        completed cases, so accounting can publish the incomplete execution.

        Args:
            report_log: The structured report-log path.
            diag: The accumulating diagnostics result.
            interrupted: Whether the suite process ended before its natural end.

        Returns:
            The updated diagnostics result.

        Raises:
            ValueError: If pytest report log contains no events; or if incomplete
                pytest lifecycle outside an interrupted tail.

        """
        lines = report_log.read_text(encoding=c.DEFAULT_ENCODING).splitlines()
        if not lines:
            msg = f"pytest report log contains no events: {report_log}"
            raise ValueError(msg)
        warnings: MutableSequence[p.Infra.PytestReportEvent] = []
        status: int | None = None
        for line in lines:
            event = m.Infra.PytestReportEvent.model_validate_json(line)
            if event.report_type == "WarningMessage":
                warnings.append(event)
            elif event.report_type == "SessionFinish":
                status = event.exitstatus
            else:
                diag = cls._record_case_event(event, diag)
        identities = [
            m.Infra.PytestWarningEvent.model_validate_json(line)
            for line in report_log
            .with_suffix(c.Infra.PYTEST_WARNING_EVENTS_SUFFIX)
            .read_text(encoding=c.DEFAULT_ENCODING)
            .splitlines()
        ]
        for event, identity in zip(warnings, identities, strict=True):
            cls._record_warning(event, identity, diag)
        stopped = status is None or status == c.Infra.PytestExitCode.INTERRUPTED
        for nodeid, phases in diag.reported_phases.items():
            if phases.get("???") == "failed" or (
                stopped and dict(phases) == {"setup": "passed"}
            ):
                continue
            if (
                interrupted
                and phases.get("setup") == "passed"
                and phases.keys() <= {"setup", "call"}
            ):
                continue
            if (
                "setup" not in phases
                or "teardown" not in phases
                or (phases["setup"] == "passed" and "call" not in phases)
            ):
                msg = f"incomplete pytest lifecycle: {nodeid}: {dict(phases)}"
                raise ValueError(msg)
        return diag

    @staticmethod
    def _record_case_event(
        event: p.Infra.PytestReportEvent,
        diag: p.Infra.DiagResult,
    ) -> p.Infra.DiagResult:
        if event.nodeid is None:
            return diag
        if event.report_type == "TestReport":
            if event.when is None or event.outcome is None:
                msg = f"TestReport without runtest phase or outcome: {event.nodeid}"
                raise ValueError(msg)
            phases = diag.reported_phases.setdefault(event.nodeid, {})
            if event.when in phases:
                msg = f"duplicate pytest phase: {event.nodeid} {event.when}"
                raise ValueError(msg)
            phases[event.when] = event.outcome
            if event.when == "call":
                diag = FlextInfraPytestDiagExtractor._record_markdown_properties(
                    event, diag
                )
            return diag
        if event.report_type == "CollectReport":
            if event.outcome == "failed":
                diag.collection_failed_cases.append(event.nodeid)
            elif event.outcome == "skipped":
                diag.collection_skip_cases.append(event.nodeid)
        return diag

    @staticmethod
    def _record_markdown_properties(
        event: p.Infra.PytestReportEvent,
        diag: p.Infra.DiagResult,
    ) -> p.Infra.DiagResult:
        """Validate public properties once at their typed ingress boundary.

        Returns:
            The updated diagnostics result.

        Raises:
            TypeError: If Markdown evidence does not contain typed JSON text.
            ValueError: If Markdown origin differs from reported node; or if
                Markdown attempt proof differs from reported node.

        """
        for name, value in event.user_properties:
            if name not in {"flext_markdown_origin", "flext_markdown_attempt"}:
                continue
            if not isinstance(value, str):
                msg = "Markdown evidence must contain typed JSON text"
                raise TypeError(msg)
            if name == "flext_markdown_origin":
                item = m.Infra.PytestMarkdownItem.model_validate_json(value)
                if item.node_id != event.nodeid:
                    msg = "Markdown origin differs from reported node"
                    raise ValueError(msg)
                diag = diag.model_copy(
                    update={"markdown_items": [*diag.markdown_items, item]},
                )
            else:
                proof = m.Infra.PytestMarkdownAttempt.model_validate_json(value)
                if proof.node_id != event.nodeid:
                    msg = "Markdown attempt proof differs from reported node"
                    raise ValueError(msg)
                diag = diag.model_copy(
                    update={"markdown_attempts": [*diag.markdown_attempts, proof]},
                )
        return diag

    @staticmethod
    def _record_warning(
        event: p.Infra.PytestReportEvent,
        identity: p.Infra.PytestWarningEvent,
        diag: p.Infra.DiagResult,
    ) -> None:
        if (event.category, event.filename, event.lineno, event.message) != (
            identity.category,
            identity.filename,
            identity.lineno,
            identity.message,
        ):
            msg = "WarningMessage differs from its recorded runtime identity"
            raise ValueError(msg)
        warning = (
            f"{identity.filename}:{identity.lineno}: "
            f"{identity.category_module}.{identity.category_qualname}: "
            f"{identity.message}"
        )
        diag.warning_lines.append(warning)

    def extract(
        self,
        junit_path: Path,
        log_path: Path,
        *,
        report_log: Path,
        interrupted: bool,
    ) -> p.Result[p.Infra.PytestDiagnostics]:
        """Extract diagnostics from JUnit XML, pytest log and explicit report-log.

        Args:
            junit_path: Path to JUnit XML result file.
            log_path: Path to raw pytest log output.
            report_log: Path to the structured pytest report-log.
            interrupted: Whether the suite ended before its natural end.

        Returns:
            r with diagnostics dict containing counts and entries.

        """
        log_path.read_text(encoding=c.DEFAULT_ENCODING)
        diag = m.Infra.DiagResult()
        self._parse_xml(junit_path, diag)
        diag = self._extract_report_events(
            report_log,
            diag,
            interrupted=interrupted,
        )
        return r[p.Infra.PytestDiagnostics].ok(self._diagnostics_model(diag))

    @classmethod
    def extract_report_log(
        cls,
        report_log: Path,
        *,
        interrupted: bool,
    ) -> p.Result[p.Infra.PytestDiagnostics]:
        """Read native event evidence without manufacturing JUnit test outcomes.

        Failed calls and failed setup, teardown or worker-crash phases retain
        their actual node identities. Collection without TestReports remains
        zero execution; original traceback bytes stay in the raw log. An
        interrupted suite retains its reported phases before teardown.

        Args:
            report_log: The structured report-log path.
            interrupted: Whether the suite ended before its natural end.

        Returns:
            The resulting ``p.Result[p.Infra.PytestDiagnostics]``.

        """
        diag = m.Infra.DiagResult()
        diag = cls._extract_report_events(
            report_log,
            diag,
            interrupted=interrupted,
        )
        for node_id, phases in diag.reported_phases.items():
            if phases.get("call") == "failed":
                diag.failed_cases.append(node_id)
            if any(
                phases.get(phase) == "failed" for phase in ("setup", "teardown", "???")
            ):
                diag.error_cases.append(node_id)
        return r.ok(cls._diagnostics_model(diag))

    @staticmethod
    def _diagnostics_model(diag: p.Infra.DiagResult) -> p.Infra.PytestDiagnostics:
        """Convert mutable extraction state to the canonical diagnostics model.

        Returns:
            The resulting ``m.Infra.PytestDiagnostics``.

        """
        return m.Infra.PytestDiagnostics.model_validate({
            "failed_count": len(diag.failed_cases),
            "error_count": len(diag.error_cases),
            "warning_count": len(diag.warning_lines),
            "skipped_count": len(diag.skip_cases),
            "connectivity_skip_cases": tuple(diag.connectivity_skip_cases),
            "collection_failed_count": len(diag.collection_failed_cases),
            "collection_skipped_count": len(diag.collection_skip_cases),
            "collection_failed_cases": tuple(diag.collection_failed_cases),
            "collection_skip_cases": tuple(diag.collection_skip_cases),
            "reported_node_ids": tuple(sorted(diag.reported_phases)),
            "phase_outcomes": tuple(
                m.Infra.PytestPhaseOutcome.model_validate({
                    "node_id": node_id,
                    "phase": phase,
                    "outcome": outcome,
                })
                for node_id, phases in sorted(diag.reported_phases.items())
                for phase, outcome in phases.items()
            ),
            "markdown_attempts": tuple(diag.markdown_attempts),
            "markdown_items": tuple(diag.markdown_items),
            "failed_cases": diag.failed_cases,
            "error_traces": diag.error_traces,
            "warning_lines": diag.warning_lines,
            "skip_cases": diag.skip_cases,
            "slow_entries": diag.slow_entries,
        })

    @override
    def execute(self) -> p.Result[bool]:
        """Execute the pytest diagnostics CLI flow.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        diagnostics = self.extract(
            self.junit,
            self.log_path,
            report_log=self.report_log,
            interrupted=False,
        ).unwrap()
        for output_path, attr_name, separator in [
            (self.failed, "failed_cases", "\n\n"),
            (self.errors, "error_traces", "\n\n"),
            (self.warnings, "warning_lines", "\n"),
            (self.slowest, "slow_entries", "\n"),
            (self.skips, "skip_cases", "\n"),
        ]:
            if output_path is None:
                continue
            items = getattr(diagnostics, attr_name)
            u.Cli.atomic_write_text_file(
                output_path,
                separator.join(items) + "\n",
            ).unwrap()
        sys.stdout.write(
            f"failed_count={diagnostics.failed_count}\n"
            f"error_count={diagnostics.error_count}\n"
            f"warning_count={diagnostics.warning_count}\n"
            f"skipped_count={diagnostics.skipped_count}\n",
        )
        return r[bool].ok(value=True)


__all__: list[str] = ["FlextInfraPytestDiagExtractor"]
