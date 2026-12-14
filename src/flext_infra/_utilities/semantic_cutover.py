"""Semantic ``make mod`` cutover planning, composed from private domain partials.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_infra._utilities import _semantic_cutover
from flext_infra._utilities._semantic_cutover import (
    FlextInfraUtilitiesSemanticContracts,
    FlextInfraUtilitiesSemanticCutoverExternalModelOwner,
    FlextInfraUtilitiesSemanticDeclarationRelocation,
    FlextInfraUtilitiesSemanticConstantConsumers,
    FlextInfraUtilitiesSemanticTestHelpers,
    FlextInfraUtilitiesSemanticFamilyFlatten,
    FlextInfraUtilitiesSemanticCutoverNestingModuleAliases,
    FlextInfraUtilitiesSemanticCutoverNestingOwner,
    FlextInfraUtilitiesSemanticCutoverTestNamespaceImports,
    FlextInfraUtilitiesSemanticCutoverTestAssertions,
    FlextInfraUtilitiesSemanticComposition,
    FlextInfraUtilitiesSemanticCutoverModelFields,
    FlextInfraUtilitiesSemanticCutoverDynamicEnvironment,
    FlextInfraUtilitiesSemanticCutoverModuleLayout,
    FlextInfraUtilitiesSemanticCutoverEdits,
    FlextInfraUtilitiesSemanticCutoverClassScope,
    FlextInfraUtilitiesSemanticCutoverFacadeOwners,
)

if TYPE_CHECKING:
    import ast
    from collections.abc import Mapping, Sequence
    from pathlib import Path

    from flext_infra import c, p, t


class FlextInfraUtilitiesSemanticCutover(
    FlextInfraUtilitiesSemanticContracts,
    FlextInfraUtilitiesSemanticCutoverExternalModelOwner,
    FlextInfraUtilitiesSemanticDeclarationRelocation,
    FlextInfraUtilitiesSemanticConstantConsumers,
    FlextInfraUtilitiesSemanticTestHelpers,
    FlextInfraUtilitiesSemanticFamilyFlatten,
    FlextInfraUtilitiesSemanticCutoverNestingModuleAliases,
    FlextInfraUtilitiesSemanticCutoverNestingOwner,
    FlextInfraUtilitiesSemanticCutoverTestNamespaceImports,
    FlextInfraUtilitiesSemanticCutoverTestAssertions,
    FlextInfraUtilitiesSemanticComposition,
    FlextInfraUtilitiesSemanticCutoverModelFields,
    FlextInfraUtilitiesSemanticCutoverDynamicEnvironment,
    FlextInfraUtilitiesSemanticCutoverModuleLayout,
    FlextInfraUtilitiesSemanticCutoverEdits,
    FlextInfraUtilitiesSemanticCutoverClassScope,
    FlextInfraUtilitiesSemanticCutoverFacadeOwners,
):
    """Expose semantic operations without loading concrete syntax transformers."""

    @staticmethod
    def plan_semantic_cutover(
        phase: c.Infra.SemanticCutoverPhase,
        *,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
        findings: Sequence[p.Infra.ModOccurrence] = (),
        import_normalizer: p.Infra.SourceImportNormalizer | None = None,
    ) -> p.ResultView[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Plan one phase without effects at its declared result boundary."""
        adapter = _semantic_cutover.FlextInfraUtilitiesSemanticCutoverBase
        return adapter.plan_semantic_cutover(phase, rope_workspace=rope_workspace, sources=sources, findings=findings, import_normalizer=import_normalizer)

    @staticmethod
    def plan_dynamic_environment_cutover(
        *,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
        findings: Sequence[p.Infra.ModOccurrence],
        dependency_codegen: Mapping[Path, p.Infra.CodegenInputs],
    ) -> p.ResultView[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Plan the dynamic-environment phase over explicitly projected policy."""
        adapter = _semantic_cutover.FlextInfraUtilitiesSemanticCutoverBase
        return adapter.plan_dynamic_environment_cutover(rope_workspace=rope_workspace, sources=sources, findings=findings, dependency_codegen=dependency_codegen)

    @staticmethod
    def plan_singleton_model_nesting(
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
        codegen: p.Infra.CodegenConfigSpec,
        *,
        model_root: Path | None = None,
    ) -> p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Plan only singleton model moves using the bound candidate project."""
        adapter = _semantic_cutover.FlextInfraUtilitiesSemanticCutoverBase
        return adapter.plan_singleton_model_nesting(rope_workspace, sources, codegen, model_root=model_root)

    @staticmethod
    def rewrite_private_imports(
        file_path: Path,
        source: str,
        *,
        file_specs: Sequence[t.Infra.PrivateImportSpec],
        direct_specs: Mapping[str, tuple[str, str]],
        facades: Mapping[str, tuple[tuple[ast.Module, str, str, str], ...]],
    ) -> t.Infra.TransformResult:
        """Rewrite one module's private imports and prove zero residue."""
        adapter = _semantic_cutover.FlextInfraUtilitiesSemanticCutoverBase
        return adapter.rewrite_private_imports(file_path, source, file_specs=file_specs, direct_specs=direct_specs, facades=facades)

    @staticmethod
    def relocate_declared_exports(
        source: str,
        exports: Mapping[str, tuple[str, str]],
    ) -> str:
        """Keep lexical scopes and ``as`` aliases while selecting public owners."""
        adapter = _semantic_cutover.FlextInfraUtilitiesSemanticCutoverBase
        return adapter.relocate_declared_exports(source, exports)

    @staticmethod
    def behavior_source_modules(
        sources: Mapping[Path, str],
    ) -> Mapping[str, tuple[str, bool]]:
        """Index the repository sources plus the contextual declared modules."""
        adapter = _semantic_cutover.FlextInfraUtilitiesSemanticCutoverBase
        return adapter.behavior_source_modules(sources)

    @staticmethod
    def behavior_utility_owners(
        modules: Mapping[str, tuple[str, bool]],
        utility_directory: str,
    ) -> tuple[
        Mapping[tuple[str, str], Sequence[tuple[str, str]]],
        frozenset[tuple[str, str, str, str]],
    ]:
        """Index exported utility methods and their contextual dispatch needs."""
        adapter = _semantic_cutover.FlextInfraUtilitiesSemanticCutoverBase
        return adapter.behavior_utility_owners(modules, utility_directory)

    @staticmethod
    def rewrite_behavior_consumer(
        request: p.Infra.SemanticBehaviorRewriteRequest,
        *,
        native_project: p.Infra.RopeProject,
        source_project: p.Infra.RopeProject,
    ) -> t.Infra.TransformResult:
        """Rebind proven imported behavior and compose its semantic import edits."""
        adapter = _semantic_cutover.FlextInfraUtilitiesSemanticCutoverBase
        return adapter.rewrite_behavior_consumer(request, native_project=native_project, source_project=source_project)

    @staticmethod
    def facade_import_base_edits(
        root: Path,
        sources: Mapping[Path, str],
        selected: Sequence[Path],
        *,
        source_project: p.Infra.RopeProject | None = None,
    ) -> p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Project selected facade headers from their declared parent classes."""
        adapter = _semantic_cutover.FlextInfraUtilitiesSemanticCutoverBase
        return adapter.facade_import_base_edits(root, sources, selected, source_project=source_project)


__all__: list[str] = ["FlextInfraUtilitiesSemanticCutover"]
