"""Automated namespace enforcement orchestration.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING

from flext_cli import cli

from flext_infra import c, m, p, r, u
from flext_infra.codemod import FlextInfraModGateEngine
from flext_infra.codemod.loop import FlextInfraCodemodLoopPhaseImportNormalization
from flext_infra.refactor import (
    FlextInfraNamespaceRelocationCascade,
    FlextInfraRefactorNamespace,
)

if TYPE_CHECKING:
    from pathlib import Path

    from flext_infra import t


class FlextInfraNamespaceEnforcer(
    FlextInfraRefactorNamespace,
):
    """Orchestrate namespace enforcement across a workspace."""

    def __init__(self, *, repository_root: Path) -> None:
        """Initialize with the repository root path."""
        super().__init__()
        self._repository_root = repository_root.resolve()
        self._rope_project: t.Infra.RopeProject = u.Infra.init_rope_project(
            self._repository_root,
        )

    def enforce(
        self,
        *,
        apply: bool = False,
        project_names: Sequence[str] | None = None,
        module: str | None = None,
        gates: Sequence[str] | None = None,
    ) -> p.Infra.WorkspaceEnforcementReport:
        """Run namespace enforcement across projects in the workspace.

        Args:
            apply: If True, auto-fix detected violations.
            project_names: If provided, only enforce these projects.
            module: If provided, normalize and relocate only this dotted module.
            gates: If provided, only run these enforcement gates.

        Returns:
            The resulting ``m.Infra.WorkspaceEnforcementReport``.

        Raises:
            ValueError: If namespace scope requires one owned module.

        """
        project_roots = self._resolve_project_roots(project_names=project_names)
        if not project_roots:
            return m.Infra.WorkspaceEnforcementReport(
                workspace=str(self._repository_root),
            )
        cascade = FlextInfraNamespaceRelocationCascade()
        files_by_project = {
            root: cascade.scoped_py_files(root) for root in project_roots
        }
        if module is not None:
            files_by_project = {
                root: tuple(
                    path
                    for path in paths
                    if u.Infra.module_name_for_file(path, project_root=root) == module
                )
                for root, paths in files_by_project.items()
            }
            if sum(len(paths) for paths in files_by_project.values()) != 1:
                msg = f"namespace scope requires one owned module: {module}"
                raise ValueError(msg)
            files_by_project = {
                root: paths for root, paths in files_by_project.items() if paths
            }
        scoped = frozenset(
            path for paths in files_by_project.values() for path in paths
        )
        # Each repository is planned and scanned on its own (ADR-028 D17);
        # both observations bracket every repair, cross-project rewires included.
        source_files = tuple(sorted(scoped)) if module is not None else None
        before_plans = {root: self._plan(root) for root in files_by_project}
        before = {
            root: self._scan_scope(root, plan, source_files, scoped)
            for root, plan in before_plans.items()
        }
        if apply:
            for project_root, py_files in files_by_project.items():
                if module is not None:
                    FlextInfraCodemodLoopPhaseImportNormalization.apply_files(
                        project_root, py_files
                    )
                if not py_files:
                    continue
                current = (
                    before[project_root]
                    if module is None
                    else self._scan_relocations(project_root, py_files)
                )
                if current is None:
                    continue
                cascade.run(
                    project_root=project_root,
                    rope_project=self._rope_project,
                    findings=cascade.findings_from_report(
                        project_root, py_files, current.entries, scan_root=project_root
                    ),
                    py_files=py_files,
                    gates=gates,
                )
        after_plans = (
            {root: self._plan(root) for root in files_by_project}
            if apply
            else before_plans
        )
        after = (
            {
                root: self._scan_scope(root, plan, source_files, scoped)
                for root, plan in after_plans.items()
            }
            if apply
            else before
        )
        projects: list[p.Infra.ProjectEnforcementReport] = []
        for root, py_files in files_by_project.items():
            rule_ids = sorted({
                rule.id
                for plan in (before_plans[root], after_plans[root])
                for rule in plan.rules
            })
            deltas = u.Infra.rule_deltas(
                before[root],
                after[root],
                options=m.Infra.RuleDeltaOptions(
                    inventory=tuple((root.name, rule_id) for rule_id in rule_ids),
                ),
            )
            projects.append(
                self._enforce_project(
                    project_root=root,
                    py_files=py_files,
                    before=before[root],
                    after=after[root],
                    rule_deltas=tuple(
                        row for row in deltas if row.repository == root.name
                    ),
                )
            )
        return m.Infra.WorkspaceEnforcementReport.model_validate({
            "workspace": str(self._repository_root),
            "projects": tuple(projects),
        })

    @staticmethod
    def _plan(root: Path) -> p.Infra.CodemodRulePlan:
        """Compose one repository's own executable rule plan.

        Returns:
            The repository's rule plan.

        """
        with u.Infra.codemod_workspace_snapshot(root) as snapshot:
            return u.Infra.codemod_rule_plan(snapshot).unwrap()

    @staticmethod
    def _scan_relocations(
        root: Path, files: Sequence[Path]
    ) -> p.Infra.ModScanReport | None:
        """Read fresh relocation findings when the initial report cannot be reused.

        Returns:
            The scan report, or none when no relocation rules apply.

        """
        rule_ids = tuple(FlextInfraNamespaceRelocationCascade.relocation_by_rule(root))
        return (
            FlextInfraModGateEngine.scan(
                root, fix=False, selection=rule_ids, source_files=files
            ).unwrap()
            if rule_ids
            else None
        )

    @staticmethod
    def _scan_scope(
        root: Path,
        plan: p.Infra.CodemodRulePlan,
        source_files: Sequence[Path] | None,
        scoped: frozenset[Path],
    ) -> p.Infra.ModScanReport:
        """Scan the plan's repository and keep findings on the selected sources.

        Returns:
            The filtered report with its original native evidence.

        """
        report = FlextInfraModGateEngine.scan(
            root, fix=False, selection=plan, source_files=source_files
        ).unwrap()
        return report.model_copy(
            update={
                "entries": tuple(
                    entry
                    for entry in report.entries
                    if (root / entry.file).resolve() in scoped
                ),
            }
        )

    def _resolve_project_roots(
        self,
        *,
        project_names: Sequence[str] | None = None,
    ) -> Sequence[Path]:
        """Resolve the selected namespace-enabled roots through the topology owner.

        ``.`` names this repository itself; an unknown name is a caller error
        and escapes loud instead of silently enforcing nothing.

        Returns:
            The resulting ``Sequence[Path]``.

        Raises:
            ValueError: If ``resolved.failure``.

        """
        resolved = u.Infra.resolve_projects(self._repository_root, project_names or ())
        if resolved.failure:
            raise ValueError(resolved.error or "project resolution failed")
        return [
            project.path
            for project in resolved.value
            if u.Infra.namespace_enabled(project.path)
        ]

    @staticmethod
    def render_text(report: p.Infra.WorkspaceEnforcementReport) -> str:
        """Render a workspace enforcement report as plain text.

        Returns:
            The resulting ``str``.

        """
        projects = report.projects
        rows = tuple(row for project in projects for row in project.rule_deltas)
        lines = [
            "Namespace Enforcement Report",
            f"Workspace: {report.workspace}",
            f"Projects: {len(report.projects)}",
            f"Violations: {'YES' if report.has_violations else 'NO'}",
            (
                f"Catalog findings: "
                f"{sum(row.before for row in rows)}"
                " -> "
                f"{sum(row.after for row in rows)}"
            ),
            (f"Introduced occurrences: {sum(row.introduced for row in rows)}"),
            (
                f"Relocation findings: "
                f"{sum(project.relocation_findings for project in projects)}"
            ),
            (
                "Relocations resolved/persisted/introduced: "
                f"{sum(project.relocation_resolved for project in projects)}/"
                f"{sum(project.relocation_persisted for project in projects)}/"
                f"{sum(project.relocation_introduced for project in projects)}"
            ),
            (
                "Relocation files scanned: "
                f"{sum(project.files_scanned for project in projects)}"
            ),
        ]
        for project in projects:
            lines.extend(
                f"{project.project} {row.rule_id}: {row.before} -> {row.after} "
                f"resolved={row.resolved} persisted={row.persisted} "
                f"introduced={row.introduced}"
                for row in project.rule_deltas
                if row.before or row.after
            )
        return "\n".join(lines)

    @classmethod
    def execute_command(
        cls,
        params: p.Infra.RefactorNamespaceEnforceInput,
    ) -> p.Result[p.Infra.WorkspaceEnforcementReport]:
        """Execute namespace enforcement directly from the canonical payload.

        Returns:
            The resulting ``p.Result[p.Infra.WorkspaceEnforcementReport]``.

        """
        enforcer = cls(repository_root=params.repository_root)
        report = enforcer.enforce(
            apply=params.apply,
            project_names=u.Infra.normalize_sequence_values(params.projects),
            module=params.module,
            gates=params.gates,
        )
        cli.display_text(cls.render_text(report))
        published = u.Infra.publish_refactor_report_evidence(
            params.repository_root,
            report,
            relative_path=c.Infra.NAMESPACE_ENFORCE_REPORT_RELATIVE_PATH,
        )
        if published.failure:
            return r[p.Infra.WorkspaceEnforcementReport].from_failure(published)
        has_violations: bool = report.has_violations
        if has_violations:
            return r[p.Infra.WorkspaceEnforcementReport].fail(
                "Namespace violations found",
            )
        return r[p.Infra.WorkspaceEnforcementReport].ok(report)


__all__: list[str] = ["FlextInfraNamespaceEnforcer"]
