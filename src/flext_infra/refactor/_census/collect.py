"""Census per-module inventory + workspace-report assembly — extracted concern.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import MutableMapping, MutableSequence, MutableSet
from pathlib import Path

from flext_infra import c, m, p, u
from flext_infra.refactor._census import (
    FlextInfraRefactorCensusProject,
    FlextInfraRefactorCensusRemoval,
)


class FlextInfraRefactorCensusCollect(
    FlextInfraRefactorCensusRemoval,
    FlextInfraRefactorCensusProject,
):
    """Inventory one module and assemble the WorkspaceReport."""

    @staticmethod
    def project_name_for_module(
        module: p.Infra.RopeModuleIndexEntry,
        convention: p.Infra.RopeModuleConvention,
    ) -> str:
        """Resolve the project owning an inventoried module.

        Returns:
            The convention's project name or the module's project-root name.

        """
        layout = convention.project_layout
        if layout is not None:
            return layout.project_name
        if module.project_root is not None:
            return module.project_root.name
        return ""

    @staticmethod
    def generated_module(rope: p.Infra.RopeWorkspaceDsl, file_path: Path) -> bool:
        """Return whether the workspace view holds a generated module there.

        A generated initializer is a projection of its source owner: the
        generator's fixed point verifies it, so the census owns authored
        declarations only and never classifies its runtime lazy map. The
        view is the candidate, so an initializer a phase planned counts too.

        Returns:
            Whether the module's current bytes carry the generator marker.

        """
        resource = rope.resource(file_path)
        return resource is not None and resource.read().startswith(
            c.Infra.AUTOGEN_MARKER
        )

    def _scan_module(
        self,
        rope: p.Infra.RopeWorkspaceDsl,
        module: p.Infra.RopeModuleIndexEntry,
        scan_config: p.Infra.ScanConfig,
        *,
        project_objects: MutableMapping[str, MutableSequence[p.Infra.Object]],
        report_projects: MutableSet[str],
    ) -> None:
        """Inventory one module, accumulating its selected objects per project.

        A Rope failure on a module escapes with its cause: a census that skips
        the modules it could not read reports a partial workspace as whole.
        """
        convention = rope.convention(module.file_path)
        project = self.project_name_for_module(module, convention)
        if not project:
            return
        if self.generated_module(rope, module.file_path):
            return
        report_projects.add(project)
        objects = tuple(
            item
            for item in rope.objects(
                module.file_path,
                include_local_scopes=scan_config.include_local_scopes,
                include_references=scan_config.include_object_references,
            )
            if self._include_object(
                item,
                selected_families=scan_config.selected_families,
                selected_kinds=scan_config.selected_kinds,
            )
        )
        if objects:
            project_objects.setdefault(project, []).extend(objects)

    def _assemble_report(
        self,
        rope: p.Infra.RopeWorkspaceDsl,
        *,
        source_preview: p.Infra.SourcePreview,
        findings: p.Infra.ScanFindings,
        scan_config: p.Infra.ScanConfig,
        census_kinds: frozenset[str] | None = None,
    ) -> p.Infra.WorkspaceReport:
        """Aggregate per-project inventories into the workspace census report.

        In dry-run the removal candidates are previewed through the gates and
        only the ones that pass stay candidates.

        Returns:
            The resulting ``m.Infra.WorkspaceReport``.

        """
        duplicates = self.duplicate_groups(tuple(findings.project_objects.values()))
        duplicate_keys = frozenset(
            self._object_key(item)
            for group in duplicates
            if not group.semantic_candidate
            for item in group.definitions[1:]
        )
        project_reports = tuple(
            self._project_report(
                project,
                findings=findings,
                duplicate_keys=duplicate_keys,
                scan_config=scan_config,
                source_project=rope.rope_project,
            )
            for project in sorted(
                findings.report_projects | set(findings.project_objects),
            )
        )
        if self.effective_dry_run:
            project_reports = self._validated_project_reports(
                rope, project_reports, source_preview=source_preview
            )
        sources = {
            Path(resource.real_path): resource.read()
            for resource in rope.rope_project.get_python_files()
        }
        objects = tuple(
            item for entries in findings.project_objects.values() for item in entries
        )
        alias_rows, duplicate_rows, shortest_rows = self.extermination_rows(
            sources=sources,
            objects=objects,
            duplicates=duplicates,
            census_kinds=census_kinds,
            workspace=rope,
        )
        pydantic_census = (
            u.Infra.pydantic_census(
                rope,
                sources=sources,
                duplicates=duplicates,
            )
            if census_kinds is None
            or not census_kinds.isdisjoint(c.Infra.CENSUS_PYDANTIC_SELECTORS)
            else m.Infra.PydanticCensus()
        )
        fixable_rows = tuple(
            row for row in (*alias_rows, *duplicate_rows, *shortest_rows) if row.fixable
        )
        fix_plan = m.Infra.CensusFixPlan.model_validate({
            "alias": (tuple(row for row in alias_rows if row.fixable)),
            "duplicate": (tuple(row for row in duplicate_rows if row.fixable)),
            "shortest_form": (tuple(row for row in shortest_rows if row.fixable)),
            "commands": (
                tuple(sorted({self.cure_command(row.cure) for row in fixable_rows}))
            ),
            "expected_rescan": (len(fixable_rows)),
        })
        return m.Infra.WorkspaceReport(
            protocol_placement=u.Infra.protocol_contract_census(
                rope,
                sources=sources,
                objects=objects,
            ),
            projects=project_reports,
            total_objects=sum(report.objects_total for report in project_reports),
            total_violations=sum(report.violations_total for report in project_reports),
            duplicates=duplicates,
            unused_count=sum(report.unused_count for report in project_reports),
            removal_candidate_count=sum(
                report.removal_candidate_count for report in project_reports
            ),
            removal_candidates=tuple(
                candidate
                for report in project_reports
                for candidate in report.removal_candidates
            ),
            alias_census=alias_rows,
            duplicate_census=duplicate_rows,
            shortest_form_census=shortest_rows,
            pydantic_census=pydantic_census,
            census_fix_plan=fix_plan,
        )


__all__: list[str] = ["FlextInfraRefactorCensusCollect"]
