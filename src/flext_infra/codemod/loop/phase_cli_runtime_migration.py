"""CLI runtime migration phase of the codemod fixed-point loop.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from flext_infra import c, p, r, u
from flext_infra.transformers._semantic import FlextInfraTransformersSemanticPublication


class FlextInfraCodemodLoopPhaseCliRuntimeMigration:
    """CLI callback: retired runtime calls migrate to the typed request API.

    The enabled rewrite shapes are declared Rope contract rules whose ids
    start with ``c.Infra.CLI_RUNTIME_MIGRATION_RULE_PREFIX``. One shape is
    enabled at a time and proven by its own redirect test before the next is
    declared, so the phase never applies the whole migration as one batch.
    """

    name: str = "cli-runtime-migration"

    def apply(
        self,
        root: Path,
        preflight: p.Infra.ModScanReport,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
    ) -> p.Result[bool]:
        """Apply the enabled migration shapes over the planning view's sources.

        Returns:
            Whether the phase changed any source.

        """
        sources = {
            path: captured.text
            for path, captured in u.Infra.workspace_sources(
                rope_workspace.snapshot
            ).items()
        }
        planned = self.plan(root, preflight, rope_workspace, sources=sources)
        if planned.failure:
            return r[bool].from_failure(planned)
        return u.Infra.publish_codegen_plans(root, planned.value).map(bool)

    def plan(
        self,
        root: Path,
        preflight: p.Infra.ModScanReport,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        *,
        sources: Mapping[Path, str],
    ) -> p.Result[tuple[p.Infra.CodegenFilePlan, ...]]:
        """Plan the enabled migration shapes as final file plans.

        Returns:
            The file plans, or the first planning failure.

        """
        del preflight
        edits = self.plan_edits(root, rope_workspace, sources)
        if edits.failure:
            return r[tuple[p.Infra.CodegenFilePlan, ...]].from_failure(edits)
        return FlextInfraTransformersSemanticPublication.edit_file_plans(
            root, edits.value, owner=self.name
        )

    @staticmethod
    def plan_edits(
        root: Path,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
    ) -> p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Plan every enabled shape over the authenticated phase sources.

        ``plan_contract_rules`` binds the supplied sources to the native view
        before selecting, so a re-plan over applied edits reads those edits.

        Returns:
            The planned migration edits, or the first planning failure.

        """
        rules = tuple(
            rule
            for rule in u.Infra.declared_contract_rules(root)
            if rule.id.startswith(c.Infra.CLI_RUNTIME_MIGRATION_RULE_PREFIX)
        )
        if not rules:
            return r[tuple[p.Infra.SemanticMigrationEdit, ...]].ok(())
        return u.Infra.plan_contract_rules(rope_workspace, sources, rules)


__all__: list[str] = ["FlextInfraCodemodLoopPhaseCliRuntimeMigration"]
