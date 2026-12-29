"""Durable diagnostics and execution accounting for pytest.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
import sys
import time
from collections.abc import MutableSequence, Sequence
from pathlib import Path
from typing import TYPE_CHECKING

from flext_infra import c, m, r, u
from flext_infra.validate import FlextInfraPytestDiagExtractor
from flext_infra.validate._pytest_runner import FlextInfraPytestRunnerBase

if TYPE_CHECKING:
    from flext_infra import p


class FlextInfraPytestRunnerReports(FlextInfraPytestRunnerBase):
    """Validate and persist pytest evidence."""

    def _publish_fixture_reports(
        self,
        report_dir: Path,
        expected: p.Cli.AtomicPhysicalTreeEntry,
        phase: str,
        event_name: str,
    ) -> None:
        """Publish authenticated reports from a reaped fixture process.

        Raises:
            ValueError: If the mounted directory no longer has its original identity.

        """
        source = expected.path
        actual = u.Cli.atomic_inventory_physical_directory(source).unwrap().root
        if (
            actual.device != expected.device
            or actual.inode != expected.inode
            or actual.mount_id != expected.mount_id
            or actual.uid != expected.uid
            or actual.mode & 0o022
        ):
            msg = f"isolated pytest report directory changed identity: {source}"
            raise ValueError(msg)
        warnings = Path(event_name).with_suffix(c.Infra.PYTEST_WARNING_EVENTS_SUFFIX)
        names = (event_name, warnings.name)
        if phase == "suite":
            names = (*names, "junit.xml", "testmon-inventory.json")
            if self.profile_enabled:
                policy = self.pytest_policy()
                self._publish_fixture_profiles(
                    actual, report_dir, policy.profile_process_directory
                )
                names = (*names, policy.profile_suite_filename)
        else:
            stem = event_name.removesuffix(".events.jsonl")
            names = (*names, f"{stem}.json")
            if self.profile_enabled or self.collection_command_prefix:
                names = (*names, f"{stem}.pstats")
        for name in names:
            self._publish_fixture_report(actual, report_dir / name)

    @classmethod
    def _publish_fixture_profiles(
        cls, source: p.Cli.AtomicPhysicalTreeEntry, destination: Path, dirname: str
    ) -> None:
        relative = Path(dirname)
        parent = cls._fixture_profile_directory(source, relative)
        if parent is None:
            return
        target = destination / relative
        u.Cli.ensure_dir(target).unwrap()
        for profile in sorted(parent.path.glob("*.pstats")):
            cls._publish_fixture_report(parent, target / profile.name)

    @staticmethod
    def _fixture_profile_directory(
        root: p.Cli.AtomicPhysicalTreeEntry,
        relative: Path,
    ) -> p.Cli.AtomicPhysicalTreeEntry | None:
        """Resolve the declared profile directory under the authenticated phase root.

        Returns:
            Its physical identity, or None when the child produced no profiles.

        Raises:
            ValueError: If the relative path or one parent identity is invalid.

        """
        if relative.is_absolute() or ".." in relative.parts:
            msg = "isolated pytest profile directory must stay within its report phase"
            raise ValueError(msg)
        current = root
        for part in relative.parts:
            path = current.path / part
            if not path.exists() and not path.is_symlink():
                return None
            child = u.Cli.atomic_inventory_physical_directory(path).unwrap().root
            if (
                child.parent_device != current.device
                or child.parent_inode != current.inode
                or child.parent_mount_id != current.mount_id
                or child.mount_id != current.mount_id
            ):
                msg = f"isolated pytest profile directory changed parent: {path}"
                raise ValueError(msg)
            current = child
        return current

    @staticmethod
    def _publish_fixture_report(
        parent: p.Cli.AtomicPhysicalTreeEntry, destination: Path
    ) -> None:
        captured = u.Cli.atomic_read_binary_file_state(
            parent.path / destination.name, owner_uid=os.getuid()
        ).unwrap()
        if captured.content is None:
            return
        if (
            captured.parent_device != parent.device
            or captured.parent_inode != parent.inode
        ):
            msg = f"isolated pytest report changed parent: {captured.path}"
            raise ValueError(msg)
        before = u.Cli.atomic_read_binary_file_state(
            destination, owner_uid=os.getuid()
        ).unwrap()
        if before.content is not None:
            msg = f"isolated pytest report already published: {destination}"
            raise ValueError(msg)
        u.Cli.atomic_write_binary_file_guarded(
            before, captured.content, permission_mode=0o600
        ).unwrap()

    @staticmethod
    def _reconcile_markdown(
        report_dir: Path,
        diagnostics: p.Infra.PytestDiagnostics,
        *,
        cache_hit: bool,
    ) -> bool:
        """Reconcile the existing collection manifest with real phase evidence.

        Returns:
            The resulting ``bool``.

        """
        plan = m.Infra.PytestSelectionPlan.model_validate_json(
            (report_dir / "selection-plan.json").read_text(encoding="utf-8"),
        )
        if plan.owns_no_tests:
            return True
        manifest = m.Infra.PytestCollectionManifest.model_validate_json(
            plan.manifest_path.read_text(encoding="utf-8"),
        )
        selected = tuple(
            item
            for item in manifest.markdown_collected
            if item.node_id in manifest.node_ids
        )
        deselected = tuple(
            item
            for item in manifest.markdown_collected
            if item.node_id not in manifest.node_ids
        )
        violations: MutableSequence[str] = []
        if not cache_hit and set(diagnostics.reported_node_ids) != set(
            manifest.node_ids,
        ):
            violations.append("selected node IDs differ from executed node IDs")
        if cache_hit and (
            diagnostics.reported_node_ids or diagnostics.markdown_attempts
        ):
            violations.append("incremental cache hit contains execution evidence")
        if not cache_hit and set(diagnostics.markdown_items) != set(selected):
            violations.append(
                "selected Markdown definitions differ from executed origins",
            )
        violations.extend(
            ("duplicate Markdown executed origin",)
            if len(set(diagnostics.markdown_items)) != len(diagnostics.markdown_items)
            else (),
        )
        proofs = {proof.node_id: proof for proof in diagnostics.markdown_attempts}
        if len(proofs) != len(diagnostics.markdown_attempts):
            violations.append("duplicate Markdown attempt proof")
        if not cache_hit and set(proofs) != {item.node_id for item in selected}:
            violations.append("missing or unexpected Markdown attempt proof")
        expected_phases = {"setup", "call", "teardown"}
        for item in selected:
            phases = tuple(
                phase
                for phase in diagnostics.phase_outcomes
                if phase.node_id == item.node_id
            )
            if not cache_hit and (
                {phase.phase for phase in phases} != expected_phases
                or len(phases) != len(expected_phases)
                or any(phase.outcome != "passed" for phase in phases)
            ):
                violations.append(f"Markdown lifecycle did not pass: {item.node_id}")
            proof = proofs.get(item.node_id)
            if proof is not None and (
                proof.attempts != 1 or proof.first_exception_type is not None
            ):
                violations.append(
                    f"Markdown first-attempt execution failed: {item.node_id}",
                )
        receipt = m.Infra.PytestMarkdownReconciliation.model_validate({
            "eligible": (manifest.markdown_eligible),
            "selected": (selected),
            "deselected": (deselected),
            "diagnostics": (diagnostics),
            "cache_hit": (cache_hit),
            "violations": (tuple(violations)),
        })
        u.Cli.atomic_write_text_file(
            report_dir / "markdown-reconciliation.json",
            receipt.model_dump_json(indent=2) + "\n",
        ).unwrap()
        return not violations

    @staticmethod
    def _write_run_context(report_dir: Path, context: p.Infra.PytestRunContext) -> None:
        """Name the mode and database before any subprocess can fail."""
        u.Cli.atomic_write_text_file(
            report_dir / "run-context.json",
            context.model_dump_json(indent=2) + "\n",
        ).unwrap()
        latest = report_dir.parent / "latest.txt"
        # The pointer lock guards one atomic write shared by concurrent runs of
        # this checkout. Diagnostic publication may consume the termination
        # grace up to the hard deadline, so a pointer held past the hard
        # deadline expires with the pointer lock named.
        with u.Cli.file_changes_lock(
            latest.with_name(f"{latest.name}.lock"),
        ).acquire(
            timeout=None
            if context.deadline_monotonic is None
            else max(0.0, context.deadline_monotonic - time.monotonic())
        ):
            u.Cli.atomic_write_text_file(latest, f"{report_dir.name}\n").unwrap()

    @staticmethod
    def _bind_child_profile(report_dir: Path, profile: Path) -> None:
        """Bind one reaped child's native profile to this run by digest.

        A checkpoint from an interrupted child is diagnostic evidence; binding
        it never changes the separately recorded native process outcome.
        """
        context = m.Infra.PytestRunContext.model_validate_json(
            (report_dir / "run-context.json").read_text(encoding="utf-8"),
        )
        receipt = context.model_copy(
            update={"profile_sha256": u.Cli.sha256_bytes(profile.read_bytes())},
        )
        u.Cli.atomic_write_text_file(
            profile.with_suffix(".pstats.json"),
            receipt.model_dump_json(indent=2) + "\n",
        ).unwrap()

    @staticmethod
    def _failure_detail(message: str, pytest_log: Path) -> str:
        """Attach the bounded log tail to an artifact failure.

        Returns:
            The resulting ``str``.

        """
        tail = "\n".join(pytest_log.read_text(encoding="utf-8").splitlines()[-40:])
        return f"{message}\n--- pytest.log (tail) ---\n{tail}" if tail else message

    def _accounting(
        self,
        junit: Path,
        log: Path,
        *,
        cache_restored: bool,
        reported_count: int,
    ) -> p.Result[p.Infra.TestmonRunAccounting]:
        """Parse typed executed/deselected accounting from durable artifacts.

        Returns:
            The resulting ``p.Result[p.Infra.TestmonRunAccounting]``.

        Raises:
            FileNotFoundError: If ``not junit.exists()``.
            RuntimeError: Always; or if testmon accounting requires the durable
                selection plan; or if testmon selected node IDs outside the complete
                collection inventory.
            ValueError: If JUnit must be a regular file; or if ``junit.stat().st_size ==
                0``; or if ``root is None``.

        """
        if not junit.exists():
            raise FileNotFoundError(junit)
        if not junit.is_file():
            msg = f"JUnit must be a regular file: {junit}"
            raise ValueError(msg)
        if junit.stat().st_size == 0:
            msg = self._failure_detail(f"empty JUnit: {junit}", log)
            raise ValueError(msg)
        root = u.Infra.junit_report_root(junit)
        if root is None:
            msg = self._failure_detail(f"JUnit has no document root: {junit}", log)
            raise ValueError(msg)
        executed = sum(1 for _ in root.iter("testcase"))
        context = m.Infra.PytestRunContext.model_validate_json(
            (log.parent / "run-context.json").read_text(encoding="utf-8"),
        )
        deselected = 0
        inventory_count = None
        owns_no_tests = False
        selection_plan: p.Infra.PytestSelectionPlan | None = None
        # Incremental and full operations both publish their observed inventory.
        # Only incremental execution owns a selection database.
        if context.testmon_db is not None or (
            context.execution_mode == c.Infra.PytestExecutionMode.FULL
        ):
            selection_plan = m.Infra.PytestSelectionPlan.model_validate_json(
                (log.parent / "selection-plan.json").read_text(encoding="utf-8"),
            )
            owns_no_tests = selection_plan.owns_no_tests
        if owns_no_tests and selection_plan is not None:
            # The declared empty suite produces no manifest artifacts: zero
            # execution with typed accounting IS the receipt.
            accounting = m.Infra.TestmonRunAccounting(
                executed_count=executed,
                reported_count=reported_count,
                deselected_count=0,
                inventory_count=0,
                cache_restored=cache_restored,
                owns_no_tests=True,
            )
            return r.ok(accounting)
        deselected, inventory_count = self._selected_inventory(
            log,
            context,
            selection_plan,
        )
        accounting = m.Infra.TestmonRunAccounting(
            executed_count=executed,
            reported_count=reported_count,
            deselected_count=deselected,
            inventory_count=inventory_count,
            cache_restored=cache_restored,
            owns_no_tests=owns_no_tests,
        )
        if executed:
            return r.ok(accounting)
        if cache_restored and deselected:
            return r.ok(accounting)
        msg = self._failure_detail("pytest executed zero tests", log)
        raise RuntimeError(msg)

    @staticmethod
    def _selected_inventory(
        log: Path,
        context: p.Infra.PytestRunContext,
        selection_plan: p.Infra.PytestSelectionPlan | None,
    ) -> tuple[int, int | None]:
        """Reconcile the executed selection against the collection inventory.

        Returns:
            The resulting ``(deselected, inventory_count)`` pair; the inventory
            count stays unset for the separate coverage measurement operation.

        Raises:
            RuntimeError: If testmon accounting requires the durable selection
                plan; or if testmon selected node IDs outside the complete
                collection inventory.

        """
        if context.execution_mode == c.Infra.PytestExecutionMode.COVERAGE:
            return (0, None)
        if selection_plan is None:
            msg = (
                "testmon accounting requires the durable selection plan: "
                f"{log.parent / 'selection-plan.json'}"
            )
            raise RuntimeError(msg)
        selected = m.Infra.PytestCollectionManifest.model_validate_json(
            selection_plan.manifest_path.read_text(encoding="utf-8"),
        )
        # An incremental selection manifest carries the complete inventory it
        # selected from; every other manifest is its own complete collection.
        inventory = selected.inventory_node_ids or selected.node_ids
        if not set(selected.node_ids).issubset(inventory):
            msg = "testmon selected node IDs outside the complete collection inventory"
            raise RuntimeError(msg)
        inventory_count = len(inventory)
        # Deselection follows the centrally enforced manifest. An empty
        # incremental suite selection deselects the complete inventory; declared
        # file and full requests execute their complete in-scope inventory.
        return (inventory_count - len(selected.node_ids), inventory_count)

    def _diagnostics(
        self,
        report_dir: Path,
        *,
        interrupted: bool,
    ) -> p.Result[p.Infra.PytestDiagnostics]:
        """Extract diagnostics through the canonical typed service.

        Args:
            report_dir: The report directory of the run.
            interrupted: Whether the suite ended before its natural end.

        Returns:
            The resulting ``p.Result[p.Infra.PytestDiagnostics]``.

        """
        extractor = FlextInfraPytestDiagExtractor(
            repository_root=self.repository_root,
            junit=report_dir / "junit.xml",
            log_path=report_dir / "pytest.log",
            report_log=report_dir / "events.jsonl",
        )
        return extractor.extract(
            extractor.junit,
            extractor.log_path,
            report_log=extractor.report_log,
            interrupted=interrupted,
        )

    @staticmethod
    def _read_collection_diagnostics(
        report_log: Path,
    ) -> p.Infra.PytestDiagnostics:
        """Read and retain the collection's native typed evidence.

        Returns:
            Observed collection outcomes and warning events for this child.

        """
        diagnostics = FlextInfraPytestDiagExtractor.extract_report_log(
            report_log,
            interrupted=False,
        ).unwrap()
        receipt = report_log.with_suffix(".diagnostics.json")
        u.Cli.atomic_write_text_file(
            receipt,
            diagnostics.model_dump_json(indent=2) + "\n",
        ).unwrap()
        return diagnostics

    @classmethod
    def _collection_diagnostics(cls, report_log: Path) -> None:
        """Require complete collection evidence before accepting a selection.

        Raises:
            RuntimeError: If pytest collection contains blocking findings.

        """
        diagnostics = cls._read_collection_diagnostics(report_log)
        receipt = report_log.with_suffix(".diagnostics.json")
        if any((
            diagnostics.collection_failed_count,
            diagnostics.collection_skipped_count,
            diagnostics.warning_count,
        )):
            # The category is the cause: name the warning lines so the log
            # shows which owned warning blocked collection, not only the path.
            findings = "; ".join(diagnostics.warning_lines) or "collection findings"
            msg = f"pytest collection contains blocking findings: {receipt}: {findings}"
            raise RuntimeError(msg)

    def _write_collection_failure(
        self,
        report_dir: Path,
        *,
        phase: str,
        report_log: Path,
        raw_log: Path,
        outcome: p.Cli.ProcessOutcome,
    ) -> None:
        """Retain failed collection or incomplete suite evidence without a plan.

        A suite process may have reported tests before its inventory was lost;
        an absent inventory cannot turn that observation into zero execution.
        """
        required_reports = (
            report_log,
            report_log.with_suffix(c.Infra.PYTEST_WARNING_EVENTS_SUFFIX),
        )
        interrupted = (
            outcome.timed_out
            or outcome.forwarded_signal is not None
            or outcome.raw_return_code < 0
        )
        diagnostics: p.Infra.PytestDiagnostics | None = None
        if interrupted:
            diagnostic_summary = "diagnostics=incomplete\n"
        else:
            missing_reports = tuple(
                path
                for path in required_reports
                if not path.exists() and not path.is_symlink()
            )
            if missing_reports:
                diagnostic_summary = "diagnostics=not_produced\n" + "".join(
                    f"missing_report={path}\n" for path in missing_reports
                )
            else:
                diagnostics = self._read_collection_diagnostics(report_log)
                self._write_diagnostics(
                    report_dir,
                    diagnostics,
                    phases=((phase, diagnostics),),
                )
                diagnostic_summary = (
                    f"collection_errors={diagnostics.collection_failed_count}\n"
                    f"collection_skips={diagnostics.collection_skipped_count}\n"
                    f"warnings={diagnostics.warning_count}\n"
                )
        reported = (
            len(diagnostics.reported_node_ids) if diagnostics is not None else "unknown"
        )
        execution_summary = (
            f"suite=incomplete\nexecuted=unknown\nreported={reported}\n"
            if phase == "suite"
            else "suite=not_executed\nexecuted=0\n"
        )
        status = (
            "interrupted"
            if interrupted
            else "incomplete"
            if phase == "suite"
            else "collection_failed"
        )
        summary = (
            f"outcome={status}\n"
            f"phase={phase}\n"
            f"{execution_summary}"
            f"inventory_complete={'unknown' if interrupted else 'false'}\n"
            f"{diagnostic_summary}"
            f"exit={outcome.raw_return_code}\n"
            f"timed_out={outcome.timed_out}\n"
            f"forwarded_signal={outcome.forwarded_signal}\n"
            f"raw_log={raw_log}\n"
        )
        u.Cli.atomic_write_text_file(report_dir / "summary.txt", summary).unwrap()
        sys.stderr.write(
            f"Pytest {phase}: outcome={status}; reports={report_dir}; log={raw_log}\n",
        )

    def _phase_diagnostics(
        self,
        report_dir: Path,
        *,
        context: p.Infra.PytestRunContext,
        suite: p.Infra.PytestDiagnostics,
    ) -> tuple[tuple[str, p.Infra.PytestDiagnostics], ...]:
        """Read each subprocess receipt once in execution order.

        FULL and qualified fixture collection belong to the suite process.
        Other incremental requests retain their separate collection phase.

        Returns:
            The resulting ``tuple[tuple[str, m.Infra.PytestDiagnostics], ...],``.

        """
        if context.execution_mode == c.Infra.PytestExecutionMode.FULL or (
            self._native_fixture_dispatch and context.execution_mode.is_incremental
        ):
            return (("suite", suite),)
        phases: MutableSequence[tuple[str, p.Infra.PytestDiagnostics]] = []
        if context.testmon_db is not None:
            selection_plan = m.Infra.PytestSelectionPlan.model_validate_json(
                (report_dir / "selection-plan.json").read_text(encoding="utf-8"),
            )
            if selection_plan.owns_no_tests:
                # The declared empty suite ran no collection subprocess, so no
                # per-phase receipt exists: only the suite diagnostics.
                return (("suite", suite),)
            # A phase receipt exists only for a subprocess that ran, and
            # ``inventory_collected`` is that contract. ``whole_target`` alone
            # cannot imply one: the cold-cache selection-only plan also
            # returns whole_target=True (its single selection collection spans
            # the whole target) without ever running an inventory subprocess,
            # and demanding the inventory receipt then crashed the report
            # phase of every fresh-environment CI run after an all-green
            # suite.
            names = (
                ("inventory",)
                # A whole-target run (the declared selection) collects its
                # inventory directly and never runs a separate selection
                # collection, so only the inventory receipt exists.
                if bool(self.target_selection) and selection_plan.inventory_collected
                else (
                    ("selection",)
                    if context.execution_mode.is_incremental
                    else ("inventory",)
                )
            )
            for phase in names:
                receipt = report_dir / f"testmon-{phase}.events.diagnostics.json"
                phases.append((
                    phase,
                    m.Infra.PytestDiagnostics.model_validate_json(
                        receipt.read_text(encoding="utf-8"),
                    ),
                ))
        return (*phases, ("suite", suite))

    def _validate_coverage(self, report_dir: Path) -> p.Result[bool]:
        """Require a non-empty coverage report; the percentage is never a gate.

        Returns:
            The resulting ``p.Result[bool]``.

        Raises:
            FileNotFoundError: If ``not coverage.exists()``.
            ValueError: If coverage artifact must be a regular file; or if
                ``coverage.stat().st_size == 0``.

        """
        coverage = report_dir / "coverage.xml"
        if not coverage.exists():
            raise FileNotFoundError(coverage)
        if not coverage.is_file():
            msg = f"coverage artifact must be a regular file: {coverage}"
            raise ValueError(msg)
        if coverage.stat().st_size == 0:
            msg = self._failure_detail(
                f"empty coverage artifact: {coverage}",
                report_dir / "pytest.log",
            )
            raise ValueError(msg)
        return r.ok(value=True)

    @staticmethod
    def _write_diagnostics(
        report_dir: Path,
        diagnostics: p.Infra.PytestDiagnostics,
        *,
        phases: tuple[tuple[str, p.Infra.PytestDiagnostics], ...],
    ) -> None:
        """Persist each typed diagnostics channel."""
        u.Cli.atomic_write_text_file(
            report_dir / "diagnostics.json",
            diagnostics.model_dump_json(indent=2) + "\n",
        ).unwrap()
        outputs: tuple[tuple[str, Sequence[str], str], ...] = (
            ("failed-tests.txt", diagnostics.failed_cases, "\n\n"),
            ("errors.txt", diagnostics.error_traces, "\n\n"),
            (
                "warnings.txt",
                tuple(
                    f"{phase}: {line}"
                    for phase, item in phases
                    for line in item.warning_lines
                ),
                "\n",
            ),
            ("skipped-tests.txt", diagnostics.skip_cases, "\n"),
            ("slowest-tests.txt", diagnostics.slow_entries, "\n"),
        )
        for filename, values, separator in outputs:
            body = separator.join(values) + ("\n" if values else "")
            u.Cli.atomic_write_text_file(report_dir / filename, body).unwrap()


__all__: list[str] = ["FlextInfraPytestRunnerReports"]
