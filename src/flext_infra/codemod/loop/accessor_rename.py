"""Accessor-rename phase of the codemod fixed-point loop.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from flext_infra import c, m, p, r, u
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
        rope_workspace: p.Infra.RopeWorkspaceDsl,
    ) -> p.Result[bool]:
        """Apply the rename catalog over the captured sources of the planning view.

        Returns:
            The resulting ``p.Result[bool]`` — ``True`` marks changed sources.

        """
        sources = {
            path: captured.text
            for path, captured in u.Infra.workspace_sources(
                rope_workspace.snapshot
            ).items()
        }
        planned = self.plan(root, rope_workspace, sources=sources)
        if planned.failure:
            return r[bool].from_failure(planned)
        return u.Infra.publish_codegen_plans(root, planned.value).map(bool)

    def plan_edits(
        self,
        root: Path,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
    ) -> p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Plan origin-owned accessors within the authenticated working view.

        Returns:
            The planned migration edits, or every name collision of the view.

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
            return resolver.require_free_names().map(lambda _: tuple(edits))

    def plan(
        self,
        root: Path,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        *,
        sources: Mapping[Path, str],
    ) -> p.Result[tuple[p.Infra.CodegenFilePlan, ...]]:
        """Plan accessor effects as final file plans.

        Returns:
            The accessor file plans, the name collisions, or the first
            destination read failure.

        """
        return self.plan_edits(root, rope_workspace, sources).flat_map(
            lambda edits: FlextInfraTransformersSemanticPublication.edit_file_plans(
                root, edits, owner=self.name
            )
        )


__all__: list[str] = ["FlextInfraCodemodLoopPhaseAccessorRename"]
