"""Census removal of unreferenced objects: dry-run preview and apply.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, MutableMapping, Sequence
from pathlib import Path

from flext_infra import FlextInfraProjectSelectionServiceBase, c, m, p, r, u
from flext_infra.codegen import FlextInfraCodegenLazyInit, FlextInfraStagedPackage
from flext_infra.gates import FlextInfraGatesRuffFormat, FlextInfraGatesRuffLint


class FlextInfraRefactorCensusRemoval(
    FlextInfraProjectSelectionServiceBase[p.Infra.WorkspaceReport],
):
    """Preview and apply the inventory's removal candidates through gates.

    Removal of unreferenced objects is the census's own effect: it acts on
    what the workspace object inventory proved unused, which no code-shape
    rule can see.
    """

    @property
    def dry_run_gate_names(self) -> Sequence[str]:
        """Per-candidate lint and Pyrefly gates.

        Transitive checkers consume regenerated exports, so candidate previews
        validate the modified file before the publication normalizes exports.
        """
        return (c.Infra.LINT, c.Infra.PYREFLY)

    def _validated_project_reports(
        self,
        rope: p.Infra.RopeWorkspaceDsl,
        project_reports: tuple[p.Infra.ProjectReport, ...],
        *,
        source_preview: p.Infra.SourcePreview,
    ) -> tuple[p.Infra.ProjectReport, ...]:
        """Keep only removal candidates that pass the configured dry-run gates.

        A gate rejection is reported as a ``preview_rejected`` finding of the
        project; with ``fail_fast`` it stops the census instead.

        Returns:
            The resulting ``tuple[p.Infra.ProjectReport, ...],``.

        Raises:
            RuntimeError: If removal preview rejected.

        """
        validated_reports: list[p.Infra.ProjectReport] = []
        # Previews validate staged bytes, so the live source cache remains valid.
        source_cache: MutableMapping[Path, str] = {}
        for report in project_reports:
            if not report.removal_candidates:
                validated_reports.append(report)
                continue
            validated_candidates: list[p.Infra.RemovalCandidate] = []
            validated_violations = list(report.violations)
            for candidate in report.removal_candidates:
                preview_result = u.Infra.preview_simple_removal_candidate(
                    rope,
                    self.root,
                    candidate,
                    options=m.Infra.RemovalPreviewOptions(
                        gates=self.dry_run_gate_names,
                        source_cache=source_cache,
                    ),
                    source_preview=source_preview,
                )
                if preview_result.failure:
                    msg = (
                        f"removal preview rejected {candidate.file_path}:"
                        f"{candidate.line} {candidate.object_name}: "
                        f"{preview_result.error}"
                    )
                    if self.fail_fast:
                        raise RuntimeError(msg)
                    validated_violations.append(
                        m.Infra.Violation(
                            project=report.project,
                            object_name=candidate.object_name,
                            object_kind=candidate.object_kind,
                            kind="preview_rejected",
                            file_path=candidate.file_path,
                            line=candidate.line,
                            description=msg,
                        ),
                    )
                    continue
                if preview_result.unwrap():
                    validated_candidates.append(candidate)
            validated_reports.append(
                report.model_copy(
                    update={
                        "violations": tuple(validated_violations),
                        "violations_total": len(validated_violations),
                        "removal_candidate_count": len(validated_candidates),
                        "removal_candidates": tuple(validated_candidates),
                    },
                ),
            )
        return tuple(validated_reports)

    def _apply_removal_candidates(
        self,
        rope: p.Infra.RopeWorkspaceDsl,
        report: p.Infra.WorkspaceReport,
    ) -> bool:
        """Remove every candidate through its gates; a failed removal escapes.

        Returns whether any file changed. The touched files are normalized and
        the lazy initializers are re-planned before the Rope session reloads.

        Returns:
            The resulting ``bool``.

        Raises:
            RuntimeError: If removal apply failed for.

        """
        touched_paths: set[Path] = set()
        for candidate in report.removal_candidates:
            apply_result = u.Infra.apply_simple_removal_candidate(
                rope,
                self.root,
                candidate,
                gates=self.dry_run_gate_names,
            )
            if apply_result.failure:
                msg = (
                    f"removal apply failed for {candidate.file_path}:"
                    f"{candidate.line} {candidate.object_name}: {apply_result.error}"
                )
                raise RuntimeError(msg)
            if apply_result.unwrap():
                touched_paths.add(Path(candidate.file_path).resolve())
                touched_paths.update(
                    Path(site.file_path).resolve()
                    for site in candidate.script_reference_sites
                )
        if not touched_paths:
            return False
        self.normalize_touched_files(touched_paths, self.root)
        FlextInfraCodegenLazyInit(repository_root=self.root).plan_files().unwrap()
        rope.reload()
        return True

    @classmethod
    def normalize_touched_files(
        cls,
        paths: Iterable[Path],
        repository_root: Path,
    ) -> None:
        """Prepare touched sources with their complete destination repair policy.

        Raises:
            RuntimeError: If a Ruff subprocess rejects the touched files.

        """
        states = tuple(
            u.Cli.atomic_read_binary_file_state(path.resolve(), required=True).unwrap()
            for path in sorted(set(paths))
            if path.is_file()
        )
        if not states:
            return
        sources = {
            state.path: state.content.decode(c.DEFAULT_ENCODING)
            for state in states
            if state.content is not None
        }
        prepared = cls.normalize_sources(repository_root, sources).unwrap()
        originals = {state.path: state for state in states}
        for path, content in prepared.items():
            if content is None:
                msg = f"touched source preparation retired a file: {path}"
                raise RuntimeError(msg)
            if content != sources[path]:
                u.Cli.atomic_write_text_file_guarded(originals[path], content).unwrap()

    @classmethod
    def normalize_sources(
        cls,
        repository_root: Path,
        updates: Mapping[Path, str | None],
    ) -> p.Result[Mapping[Path, str | None]]:
        """Prepare composed sources through the destination's native repair gates.

        Returns:
            Prepared updates keyed by live destination, or the first failure.

        """
        return FlextInfraStagedPackage.plan_sources(repository_root, updates).flat_map(
            lambda plan: FlextInfraStagedPackage.prepare_sources(
                plan, cls._repair_staged_sources
            )
        )

    @classmethod
    def _repair_staged_sources(
        cls,
        root: Path,
        candidates: Mapping[Path, Path],
    ) -> p.Result[bool]:
        """Delegate every repair phase to the native gates, never copy recipes.

        Returns:
            Acceptance only when lint and format both confirm the prepared bytes.

        """
        grouped: MutableMapping[Path, list[Path]] = {}
        for path in candidates.values():
            project = u.Infra.project_root(path) or root
            grouped.setdefault(project, []).append(path)
        for project, paths in grouped.items():
            context = m.Infra.GateContext(
                repository_root=root,
                reports_dir=root,
                apply_fixes=True,
                selected_files=tuple(paths),
            )
            lint = FlextInfraGatesRuffLint(root).fix(project, context)
            if lint.outcome is c.Infra.ToolOutcome.ERROR:
                return r[bool].fail(lint.raw_output or "configured lint repair failed")
            formatted = FlextInfraGatesRuffFormat(root).fix(project, context)
            if not formatted.result.passed:
                return r[bool].fail(
                    formatted.raw_output or "configured format repair failed"
                )
            checked = FlextInfraGatesRuffLint(root).check_files(paths, project, context)
            if not checked.result.passed:
                return r[bool].fail(
                    checked.raw_output or "prepared source is not lint clean"
                )
        return r[bool].ok(value=True)


__all__: list[str] = ["FlextInfraRefactorCensusRemoval"]
