"""Staged previews and validation reports for protected edit workflows.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import operator
from collections.abc import Mapping, MutableMapping, Sequence
from pathlib import Path

from flext_infra import c, p, t
from flext_infra._utilities import FlextInfraUtilitiesProtectedEditLinting


class FlextInfraUtilitiesProtectedEditPreview(FlextInfraUtilitiesProtectedEditLinting):
    """Validate staged source candidates without modifying live destinations."""

    @staticmethod
    def _normalized_source_updates(
        updates: Mapping[Path, str],
    ) -> MutableMapping[Path, str]:
        """Return one update map keyed by resolved path in deterministic order.

        Returns:
            One update map keyed by resolved path in deterministic order.

        """
        return {
            path.resolve(): content
            for path, content in sorted(updates.items(), key=operator.itemgetter(0))
        }

    @staticmethod
    def _preview_write_baselines(
        updates: Mapping[Path, str],
        workspace: Path,
        gates: Sequence[str] | None = None,
    ) -> tuple[
        MutableMapping[Path, str | None],
        MutableMapping[Path, t.Infra.LintSnapshot[p.Infra.LintGateResult]],
    ]:
        """Preview write baselines.

        Returns:
            The resulting ``tuple[MutableMapping[Path, str | None],
                MutableMapping[Path, t.Infra.LintSnapshot]]``.

        """
        before_sources: MutableMapping[Path, str | None] = {}
        before_lints: MutableMapping[
            Path, t.Infra.LintSnapshot[p.Infra.LintGateResult]
        ] = {}
        existing_paths: list[Path] = []
        for path in updates:
            if path.exists():
                before_sources[path] = path.read_text(encoding=c.DEFAULT_ENCODING)
                existing_paths.append(path)
                continue
            before_sources[path] = None
        if existing_paths:
            before_lints.update(
                FlextInfraUtilitiesProtectedEditPreview.lint_snapshots(
                    tuple(existing_paths),
                    workspace,
                    gates=gates,
                ),
            )
        for path in updates:
            if before_sources[path] is not None:
                continue
            before_lints[path] = {}
        return before_sources, before_lints

    @staticmethod
    def _validation_failure_report_lines(
        path: Path,
        workspace: Path,
        before_source: str,
        new_errors: t.Infra.LintSnapshot[Sequence[str]],
        *,
        execution_errors: Sequence[str] = (),
    ) -> list[str]:
        """Describe the actual source delta and its validation failures.

        Returns:
            The resulting ``list[str]``.

        """
        rel = FlextInfraUtilitiesProtectedEditPreview._relative_path(path, workspace)
        modified = path.read_text(encoding=c.DEFAULT_ENCODING)
        diff = FlextInfraUtilitiesProtectedEditPreview.unified_diff_lines(
            before_source,
            modified,
            fromfile=f"a/{rel}",
            tofile=f"b/{rel}",
            max_lines=c.Infra.EDIT_DIFF_PREVIEW_MAX_LINES,
        )
        report_lines = [f"  VALIDATION FAILED {rel}:"]
        report_lines.extend(
            f"    lint execution failure: {error}" for error in execution_errors
        )
        report_lines.extend(f"    {line.rstrip()}" for line in diff)
        for tool, messages in new_errors.items():
            report_lines.extend((
                f"    NEW {tool} errors:",
                *(f"      {message}" for message in messages),
            ))
        return report_lines

    @staticmethod
    def _preview_write_reports(
        candidates: Mapping[Path, Path],
        before_sources: Mapping[Path, str | None],
        before_lints: Mapping[Path, t.Infra.LintSnapshot[p.Infra.LintGateResult]],
        workspace: Path,
        gates: Sequence[str] | None = None,
    ) -> t.Infra.EditResult:
        """Preview write reports.

        Returns:
            The resulting ``t.Infra.EditResult``.

        """
        reports: list[str] = []
        failed = False
        after_lints = FlextInfraUtilitiesProtectedEditPreview.lint_snapshots(
            tuple(candidates.values()),
            workspace,
            gates=gates,
        )
        for path, candidate in candidates.items():
            new_errors = FlextInfraUtilitiesProtectedEditPreview.lint_new_errors(
                before_lints[path],
                after_lints[candidate],
            )
            execution_errors = tuple(
                error
                for snapshot in (before_lints[path], after_lints[candidate])
                for error in (
                    FlextInfraUtilitiesProtectedEditPreview.lint_execution_errors(
                        snapshot
                    )
                )
            )
            if not new_errors and not execution_errors:
                continue
            failed = True
            reports.extend(
                FlextInfraUtilitiesProtectedEditPreview._validation_failure_report_lines(
                    candidate,
                    workspace,
                    before_sources[path] or "",
                    new_errors,
                    execution_errors=execution_errors,
                ),
            )
        return (not failed, reports)

    @staticmethod
    def preview_source_writes(
        updates: Mapping[Path, str],
        *,
        workspace: Path,
        source_preview: p.Infra.SourcePreview,
        gates: Sequence[str] | None = None,
    ) -> t.Infra.EditResult:
        """Validate a journal-owned source view without writing live destinations.

        The workspace's physical runtime imports the candidate before gate checks.

        Returns:
            The resulting ``t.Infra.EditResult``.

        """
        if not updates:
            return (True, [])

        normalized_updates = (
            FlextInfraUtilitiesProtectedEditPreview._normalized_source_updates(updates)
        )
        before_sources, before_lints = (
            FlextInfraUtilitiesProtectedEditPreview._preview_write_baselines(
                normalized_updates,
                workspace,
                gates=gates,
            )
        )

        def validate(
            _view_root: Path,
            candidates: Mapping[Path, Path],
        ) -> t.Infra.EditResult:
            """Run the real configured validators against the staged candidate.

            Args:
                _view_root: The root directory of the staged source view.
                candidates: A mapping from original file paths to their staged
                counterparts.

            Returns:
                A result indicating whether the staged changes pass validation and any
                associated reports.

            """
            del _view_root
            return FlextInfraUtilitiesProtectedEditPreview._preview_write_reports(
                candidates,
                before_sources,
                before_lints,
                workspace,
                gates=gates,
            )

        return source_preview.preview_sources(
            workspace,
            normalized_updates,
            validate,
        ).unwrap()


__all__: list[str] = ["FlextInfraUtilitiesProtectedEditPreview"]
