"""Accessor-rename phase of the codemod fixed-point loop.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from flext_infra import c, m, p, r, u
from flext_infra.codemod import FlextInfraCodemodSemanticApply
from flext_infra.refactor import FlextInfraRefactorAccessor
from flext_infra.refactor._accessor import FlextInfraRefactorAccessorOrigin
from flext_infra.transformers._semantic import FlextInfraTransformersSemanticPublication


class FlextInfraCodemodLoopPhaseAccessorRename(
    FlextInfraRefactorAccessor,
):
    """Accessor callback: origin-owned rename catalog repairs in the loop.

    Reuses the accessor migration's origin-aware rewrite, so a homonym the
    catalog does not own is never renamed inside the loop either.
    """

    name: str = "accessor-rename"

    def apply(
        self,
        root: Path,
        preflight: p.Infra.ModScanReport,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
    ) -> p.Result[bool]:
        """Apply the rename catalog over the governed files of the repository.

        Returns:
            The resulting ``p.Result[bool]`` — ``True`` marks changed sources.

        """
        sources = FlextInfraCodemodSemanticApply.source_inventory(
            root, preflight, source_project=rope_workspace.rope_project
        )
        planned = self.plan(root, preflight, rope_workspace, sources=sources)
        if planned.failure:
            return r[bool].from_failure(planned)
        return u.Infra.publish_codegen_plans(root, planned.value).map(bool)

    def plan_edits(
        self,
        root: Path,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
    ) -> tuple[p.Infra.SemanticMigrationEdit, ...]:
        """Plan origin-owned accessors within the authenticated working view.

        Returns:
            The planned migration edits.

        """
        with u.Infra.workspace_planned_source_view(
            rope_workspace.rope_project, sources
        ) as snapshot:
            resolver = FlextInfraRefactorAccessorOrigin(snapshot)
            edits: list[p.Infra.SemanticMigrationEdit] = []
            for py_file, source in sources.items():
                if not py_file.is_relative_to(root) or py_file.suffix not in {
                    c.Infra.EXT_PYTHON,
                    c.Infra.EXT_PYTHON_STUB,
                }:
                    continue
                updated_source, rewrite_changes = self._apply_automated_rewrites(
                    snapshot,
                    py_file,
                    source,
                    resolver=resolver,
                )
                if not any(change.automated for change in rewrite_changes):
                    continue
                edits.append(
                    m.Infra.SemanticMigrationEdit(
                        file_path=py_file,
                        original_source=source,
                        updated_source=updated_source,
                        changes=tuple(
                            change.reason
                            for change in rewrite_changes
                            if change.automated
                        ),
                    ),
                )
            return tuple(edits)

    def plan(
        self,
        root: Path,
        preflight: p.Infra.ModScanReport,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        *,
        sources: Mapping[Path, str],
    ) -> p.Result[tuple[p.Infra.CodegenFilePlan, ...]]:
        """Plan accessor effects as final file plans.

        Returns:
            The accessor file plans, or the first destination read failure.

        """
        del preflight
        return FlextInfraTransformersSemanticPublication.edit_file_plans(
            root, self.plan_edits(root, rope_workspace, sources), owner=self.name
        )


__all__: list[str] = ["FlextInfraCodemodLoopPhaseAccessorRename"]
