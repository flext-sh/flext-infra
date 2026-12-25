"""Semantic ``make mod`` cutover planning, composed from private domain partials.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import ast
    from collections.abc import (
        Callable,
        Iterator,
        Mapping,
        MutableMapping,
        MutableSequence,
        Sequence,
    )
    from contextlib import AbstractContextManager
    from pathlib import Path

    from flext_infra import c, p, t


class _FlextInfraUtilitiesDeclarationPayload:
    """Calls to ``FlextInfraUtilitiesDeclarationPayload``."""

    @staticmethod
    def class_ancestry(
        value: p.Infra.RopePyObject,
    ) -> Sequence[p.Infra.RopePyObject]:
        """Retain native C3 order, witnesses and the first hierarchy exception.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesDeclarationPayload,
        )

        part = FlextInfraUtilitiesDeclarationPayload
        return part.class_ancestry(value)

    @staticmethod
    def declaration_names(
        project: p.Infra.RopeProject,
        path: Path,
        name: str,
        *,
        offset: int | None = None,
    ) -> tuple[str, ...]:
        """Discover module and nested class paths from the native scope graph.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesDeclarationPayload,
        )

        part = FlextInfraUtilitiesDeclarationPayload
        return part.declaration_names(project, path, name, offset=offset)

    @staticmethod
    def direct_bases(
        value: p.Infra.RopePyObject,
    ) -> Sequence[p.Infra.RopePyObject]:
        """Retain the direct superclass objects elected by the native SDK.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesDeclarationPayload,
        )

        part = FlextInfraUtilitiesDeclarationPayload
        return part.direct_bases(value)

    @staticmethod
    def identity_name(
        project: p.Infra.RopeProject,
        identity: str,
    ) -> p.Infra.RopePyName:
        """Resolve one qualified ``module.attribute`` identity in the graph.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesDeclarationPayload,
        )

        part = FlextInfraUtilitiesDeclarationPayload
        return part.identity_name(project, identity)

    @staticmethod
    def model_ancestry_declaration(
        project: p.Infra.RopeProject,
        path: Path,
        qualified_name: str,
    ) -> p.Infra.RopePyName | None:
        """Identify a class whose native ancestry reaches the model base.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesDeclarationPayload,
        )

        part = FlextInfraUtilitiesDeclarationPayload
        return part.model_ancestry_declaration(project, path, qualified_name)

    @staticmethod
    def payload_body(
        project: p.Infra.RopeProject,
        path: Path,
        qualified_name: str,
    ) -> p.Infra.RopePyName | None:
        """Admit a class whose body declares only data, ancestry aside.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesDeclarationPayload,
        )

        part = FlextInfraUtilitiesDeclarationPayload
        return part.payload_body(project, path, qualified_name)

    @staticmethod
    def payload_declaration(
        project: p.Infra.RopeProject,
        path: Path,
        qualified_name: str,
    ) -> p.Infra.RopePyName | None:
        """Resolve a data declaration, including fields inherited from a preset.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesDeclarationPayload,
        )

        part = FlextInfraUtilitiesDeclarationPayload
        return part.payload_declaration(project, path, qualified_name)

    @staticmethod
    def protocol_declaration(
        project: p.Infra.RopeProject,
        path: Path,
        qualified_name: str,
    ) -> p.Infra.RopePyName | None:
        """Identify a declared protocol rather than a concrete implementation.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesDeclarationPayload,
        )

        part = FlextInfraUtilitiesDeclarationPayload
        return part.protocol_declaration(project, path, qualified_name)

    @staticmethod
    def utility_behavior_provider(
        project: p.Infra.RopeProject, owner: p.Infra.RopePyObject
    ) -> bool:
        """Prove stateless utility behavior without reclassifying class entities.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesDeclarationPayload,
        )

        part = FlextInfraUtilitiesDeclarationPayload
        return part.utility_behavior_provider(project, owner)

    @staticmethod
    def utility_namespace_declaration(
        project: p.Infra.RopeProject, owner: p.Infra.RopeSourceClass
    ) -> bool:
        """Validate native utility storage for rendering and semantic migration.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesDeclarationPayload,
        )

        part = FlextInfraUtilitiesDeclarationPayload
        return part.utility_namespace_declaration(project, owner)


class _FlextInfraUtilitiesSemanticBaseAddition:
    """Calls to ``FlextInfraUtilitiesSemanticBaseAddition``."""

    @staticmethod
    def class_base_addition(
        lines: Sequence[str],
        declaration: ast.ClassDef,
        additions: Sequence[str],
    ) -> p.Infra.SourceRewrite:
        """Plan appending composed bases to one class declaration header.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesSemanticBaseAddition,
        )

        part = FlextInfraUtilitiesSemanticBaseAddition
        return part.class_base_addition(lines, declaration, additions)


class _FlextInfraUtilitiesSemanticComposition:
    """Calls to ``FlextInfraUtilitiesSemanticComposition``."""

    @staticmethod
    def plan_facade_composition(
        workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
    ) -> p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Plan authored MRO dispatch, utility alias retirement and every consumer.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesSemanticComposition,
        )

        part = FlextInfraUtilitiesSemanticComposition
        return part.plan_facade_composition(workspace, sources)


class _FlextInfraUtilitiesSemanticConstantSources:
    """Calls to ``FlextInfraUtilitiesSemanticConstantSources``."""

    @staticmethod
    def literal_pattern_context() -> AbstractContextManager[None]:
        """Elect literal constant patterns once per immutable census pass.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesSemanticConstantSources,
        )

        part = FlextInfraUtilitiesSemanticConstantSources
        return part.literal_pattern_context()


class _FlextInfraUtilitiesSemanticContracts:
    """Calls to ``FlextInfraUtilitiesSemanticContracts``."""

    @staticmethod
    def declared_contract_catalog(
        catalogue: Path,
        owner_root: Path | None,
    ) -> tuple[p.Infra.RopeContractRules, p.Cli.AtomicFileState]:
        """Decode one catalogue and admit only rules owned by its project.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesSemanticContracts,
        )

        part = FlextInfraUtilitiesSemanticContracts
        return part.declared_contract_catalog(catalogue, owner_root)

    @staticmethod
    def declared_contract_rules(
        repository_root: t.Infra.RopeSourcePath,
        *,
        signature_additions: MutableSequence[p.Infra.RopeSignatureAddition]
        | None = None,
        method_transfers: MutableSequence[p.Infra.RopeMethodTransfer] | None = None,
        signature_removals: MutableSequence[p.Infra.RopeSignatureRemoval] | None = None,
        catalogue_inputs: MutableSequence[p.Cli.AtomicFileState] | None = None,
    ) -> Sequence[p.Infra.RopeContractRule]:
        """Load universal and elected repo rules with unique IDs and known families.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesSemanticContracts,
        )

        part = FlextInfraUtilitiesSemanticContracts
        return part.declared_contract_rules(
            repository_root,
            signature_additions=signature_additions,
            method_transfers=method_transfers,
            signature_removals=signature_removals,
            catalogue_inputs=catalogue_inputs,
        )

    @staticmethod
    def plan_contract_rules(
        workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[t.Infra.RopeSourcePath, str],
        rules: Sequence[p.Infra.RopeContractRule],
        *,
        options: p.Infra.ContractAdmissionOptions | None = None,
    ) -> p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Plan native changes for the selected contract rules.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesSemanticContracts,
        )

        part = FlextInfraUtilitiesSemanticContracts
        return part.plan_contract_rules(workspace, sources, rules, options=options)


class _FlextInfraUtilitiesSemanticCutoverBase:
    """Calls to ``FlextInfraUtilitiesSemanticCutoverBase``."""

    @staticmethod
    def plan_semantic_cutover(
        phase: c.Infra.SemanticCutoverPhase,
        *,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
        import_normalizer: p.Infra.SourceImportNormalizer | None = None,
    ) -> p.ResultView[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Plan one phase without effects at its declared result boundary.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesSemanticCutoverBase,
        )

        part = FlextInfraUtilitiesSemanticCutoverBase
        return part.plan_semantic_cutover(
            phase,
            rope_workspace=rope_workspace,
            sources=sources,
            import_normalizer=import_normalizer,
        )


class _FlextInfraUtilitiesSemanticCutoverClassScope:
    """Calls to ``FlextInfraUtilitiesSemanticCutoverClassScope``."""

    @staticmethod
    def definition_time_name_errors(source: str) -> tuple[str, ...]:
        """Return class-suite loads that raise NameError while the module imports.

        The part documents the rest.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesSemanticCutoverClassScope,
        )

        part = FlextInfraUtilitiesSemanticCutoverClassScope
        return part.definition_time_name_errors(source)

    @staticmethod
    def evaluated_parts(
        node: ast.AST,
    ) -> tuple[tuple[tuple[ast.AST, ...], frozenset[str]], ...]:
        """Return the children a suite evaluates now, each with names it binds.

        The part documents the rest.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesSemanticCutoverClassScope,
        )

        part = FlextInfraUtilitiesSemanticCutoverClassScope
        return part.evaluated_parts(node)


class _FlextInfraUtilitiesSemanticCutoverFacadeBaseCst:
    """Calls to ``FlextInfraUtilitiesSemanticCutoverFacadeBaseCst``."""

    @staticmethod
    def facade_import_base_edits(
        root: Path,
        sources: Mapping[Path, str],
        selected: Sequence[Path],
        *,
        source_project: p.Infra.RopeProject | None = None,
    ) -> p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Project selected facade headers from their declared parent classes.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesSemanticCutoverFacadeBaseCst,
        )

        part = FlextInfraUtilitiesSemanticCutoverFacadeBaseCst
        return part.facade_import_base_edits(
            root, sources, selected, source_project=source_project
        )


class _FlextInfraUtilitiesSemanticCutoverFacadeBases:
    """Calls to ``FlextInfraUtilitiesSemanticCutoverFacadeBases``."""

    @staticmethod
    def behavior_source_modules(
        sources: Mapping[Path, str],
    ) -> Mapping[str, tuple[str, bool]]:
        """Index the repository sources plus the contextual declared modules.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesSemanticCutoverFacadeBases,
        )

        part = FlextInfraUtilitiesSemanticCutoverFacadeBases
        return part.behavior_source_modules(sources)

    @staticmethod
    def behavior_utility_owners(
        modules: Mapping[str, tuple[str, bool]],
        utility_directory: str,
    ) -> tuple[
        Mapping[tuple[str, str], Sequence[tuple[str, str]]],
        frozenset[tuple[str, str, str, str]],
    ]:
        """Index exported utility methods and their contextual dispatch needs.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesSemanticCutoverFacadeBases,
        )

        part = FlextInfraUtilitiesSemanticCutoverFacadeBases
        return part.behavior_utility_owners(modules, utility_directory)

    @staticmethod
    def rewrite_behavior_consumer(
        request: p.Infra.SemanticBehaviorRewriteRequest,
        *,
        native_project: p.Infra.RopeProject,
        source_project: p.Infra.RopeProject,
    ) -> t.Infra.TransformResult:
        """Rebind proven imported behavior and compose its semantic import edits.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesSemanticCutoverFacadeBases,
        )

        part = FlextInfraUtilitiesSemanticCutoverFacadeBases
        return part.rewrite_behavior_consumer(
            request, native_project=native_project, source_project=source_project
        )


class _FlextInfraUtilitiesSemanticCutoverFacadeOwners:
    """Calls to ``FlextInfraUtilitiesSemanticCutoverFacadeOwners``."""

    @staticmethod
    def facade_classes(
        package: str,
        *,
        source_root: Path,
    ) -> Mapping[str, str]:
        """Map every letter ``package`` publishes to its declared facade class.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesSemanticCutoverFacadeOwners,
        )

        part = FlextInfraUtilitiesSemanticCutoverFacadeOwners
        return part.facade_classes(package, source_root=source_root)


class _FlextInfraUtilitiesSemanticCutoverNesting:
    """Calls to ``FlextInfraUtilitiesSemanticCutoverNesting``."""

    @staticmethod
    def class_rename_sources(
        project: p.Infra.RopeProject,
        path: Path,
        rename: tuple[ast.ClassDef, str],
        scope: Mapping[Path, str],
    ) -> Mapping[Path, str]:
        """Rename one class with its references, quoted types and export literals.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesSemanticCutoverNesting,
        )

        part = FlextInfraUtilitiesSemanticCutoverNesting
        return part.class_rename_sources(project, path, rename, scope)

    @staticmethod
    def plan_singleton_model_nesting(
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
        codegen: p.Infra.CodegenConfigSpec,
        *,
        model_root: Path | None = None,
    ) -> p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Plan only singleton model moves using the bound candidate project.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesSemanticCutoverNesting,
        )

        part = FlextInfraUtilitiesSemanticCutoverNesting
        return part.plan_singleton_model_nesting(
            rope_workspace, sources, codegen, model_root=model_root
        )


class _FlextInfraUtilitiesSemanticCutoverOwnMro:
    """Calls to ``FlextInfraUtilitiesSemanticCutoverOwnMro``."""

    @staticmethod
    def rewrite_own_family_members(
        native: tuple[p.Infra.RopeProject, Path, str],
        routes: Mapping[t.StrTuple, tuple[str, str, str]],
        imports: Mapping[str, str],
        *,
        local_module: str,
        upstream: Mapping[str, str],
    ) -> str:
        """Plan member and import changes without moving an import's suite.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesSemanticCutoverOwnMro,
        )

        part = FlextInfraUtilitiesSemanticCutoverOwnMro
        return part.rewrite_own_family_members(
            native, routes, imports, local_module=local_module, upstream=upstream
        )

    @staticmethod
    def rewrite_own_method_mro_calls(
        source: str,
        *,
        source_project: p.Infra.RopeProject,
        file_path: Path,
    ) -> tuple[str, tuple[str, ...]]:
        """Bind source-proven own helpers through their enclosing receiver.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesSemanticCutoverOwnMro,
        )

        part = FlextInfraUtilitiesSemanticCutoverOwnMro
        return part.rewrite_own_method_mro_calls(
            source, source_project=source_project, file_path=file_path
        )


class _FlextInfraUtilitiesSemanticDeclarationRelocation:
    """Calls to ``FlextInfraUtilitiesSemanticDeclarationRelocation``."""

    @staticmethod
    def contract_rule_root(
        repository_root: t.Infra.RopeSourcePath,
        rule: p.Infra.RopeContractRule,
        *,
        source_project: p.Infra.RopeProject,
    ) -> t.Infra.RopeSourcePath:
        """Bind retirement to the project owning the rule's declaring catalogue.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesSemanticDeclarationRelocation,
        )

        part = FlextInfraUtilitiesSemanticDeclarationRelocation
        return part.contract_rule_root(
            repository_root, rule, source_project=source_project
        )

    @staticmethod
    def declaration_relocation_findings(
        workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
    ) -> tuple[p.Infra.DeclarationRelocationFinding, ...]:
        """Return one finding per payload declaration whose owner is unresolved.

        The part documents the rest.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesSemanticDeclarationRelocation,
        )

        part = FlextInfraUtilitiesSemanticDeclarationRelocation
        return part.declaration_relocation_findings(workspace, sources)

    @staticmethod
    def native_import_infos(
        project: p.Infra.RopeProject,
        module: p.Infra.RopePyModule,
    ) -> tuple[p.Infra.RopeImportInfo, ...]:
        """Read native import records, including native guarded source regions.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesSemanticDeclarationRelocation,
        )

        part = FlextInfraUtilitiesSemanticDeclarationRelocation
        return part.native_import_infos(project, module)

    @staticmethod
    def preflight_semantic_import_graph(
        workspace: p.Infra.RopeWorkspaceDsl,
        original: Mapping[Path, str],
        proposed: Mapping[Path, str],
        *,
        moves: Mapping[Path, Path] | None = None,
    ) -> None:
        """Expose the existing graph guard for a composed semantic candidate."""
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesSemanticDeclarationRelocation,
        )

        part = FlextInfraUtilitiesSemanticDeclarationRelocation
        part.preflight_semantic_import_graph(workspace, original, proposed, moves=moves)

    @staticmethod
    def remove_orphaned_imports(
        project: p.Infra.RopeProject,
        resource: p.Infra.RopeResource,
        original: str,
        proposed: str,
    ) -> str:
        """Remove only native imports whose last proven use this cutover removed.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesSemanticDeclarationRelocation,
        )

        part = FlextInfraUtilitiesSemanticDeclarationRelocation
        return part.remove_orphaned_imports(project, resource, original, proposed)


class _FlextInfraUtilitiesSemanticDeclarationRetirement:
    """Calls to ``FlextInfraUtilitiesSemanticDeclarationRetirement``."""

    @staticmethod
    def contract_assignment(
        binding: p.Infra.RopePyName,
    ) -> (
        tuple[
            p.Infra.RopeSourceModule,
            p.Infra.RopeScope,
            p.Infra.RopeSourceAssignmentLayout,
        ]
        | None
    ):
        """Locate one original alias or direct assignment through native metadata.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesSemanticDeclarationRetirement,
        )

        part = FlextInfraUtilitiesSemanticDeclarationRetirement
        return part.contract_assignment(binding)

    @staticmethod
    def contract_transfer_binding(
        project: p.Infra.RopeProject,
        identity: tuple[str, str],
        owned_modules: Mapping[str, t.Infra.RopeSourcePath],
    ) -> p.Infra.RopePyName | None:
        """Resolve only an original owned resource, never an installed SDK fallback.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesSemanticDeclarationRetirement,
        )

        part = FlextInfraUtilitiesSemanticDeclarationRetirement
        return part.contract_transfer_binding(project, identity, owned_modules)

    @staticmethod
    def contract_transfer_module(
        binding: p.Infra.RopePyName,
    ) -> p.Infra.RopeSourceModule:
        """Retain native source ownership without inferring a lazy alias value.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesSemanticDeclarationRetirement,
        )

        part = FlextInfraUtilitiesSemanticDeclarationRetirement
        return part.contract_transfer_module(binding)

    @staticmethod
    def retire_contract_owners(
        workspace: p.Infra.RopeWorkspaceDsl,
        proposed: MutableMapping[t.Infra.RopeSourcePath, str],
        rules: Sequence[p.Infra.RopeContractRule],
        owned_modules: Mapping[str, t.Infra.RopeSourcePath],
    ) -> tuple[t.Infra.RopeImplementationPaths, t.Infra.RopeImplementationPaths]:
        """Retire elected declarations only after native receiver completeness.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesSemanticDeclarationRetirement,
        )

        part = FlextInfraUtilitiesSemanticDeclarationRetirement
        return part.retire_contract_owners(workspace, proposed, rules, owned_modules)


class _FlextInfraUtilitiesSemanticDelegations:
    """Calls to ``FlextInfraUtilitiesSemanticDelegations``."""

    @staticmethod
    def materialize_delegations(
        project: p.Infra.RopeProject,
        sources: Mapping[Path, str],
        editable: tuple[Path, ...],
        rule_id: str,
    ) -> list[p.Infra.RopeChangeContents]:
        """Discover assignments by native factory identity, never a class-name map.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesSemanticDelegations,
        )

        part = FlextInfraUtilitiesSemanticDelegations
        return part.materialize_delegations(project, sources, editable, rule_id)


class _FlextInfraUtilitiesSemanticFamilyTypeReferences:
    """Calls to ``FlextInfraUtilitiesSemanticFamilyTypeReferences``."""

    @staticmethod
    def annotation_regions(
        source: str,
        module: p.Infra.RopePyModule,
    ) -> tuple[tuple[int, int, int | None], ...]:
        """Return annotation coordinates from native match and declaration regions.

        The part documents the rest.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesSemanticFamilyTypeReferences,
        )

        part = FlextInfraUtilitiesSemanticFamilyTypeReferences
        return part.annotation_regions(source, module)

    @staticmethod
    def expression_payload_ranges(
        source: str,
        project: p.Infra.RopeProject,
        scope: p.Infra.RopeScope,
        *,
        module: p.Infra.RopePyModule | None = None,
    ) -> frozenset[tuple[int, int]]:
        """Protect payloads by native binding and word regions in their own scope.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesSemanticFamilyTypeReferences,
        )

        part = FlextInfraUtilitiesSemanticFamilyTypeReferences
        return part.expression_payload_ranges(source, project, scope, module=module)

    @staticmethod
    def expression_segments(
        source: str,
        begin: int,
        end: int,
        separators: str,
    ) -> tuple[tuple[int, int], ...]:
        """Split a native region using Rope-owned literal and delimiter ranges.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesSemanticFamilyTypeReferences,
        )

        part = FlextInfraUtilitiesSemanticFamilyTypeReferences
        return part.expression_segments(source, begin, end, separators)

    @staticmethod
    def quoted_type_regions(
        source: str,
        project: p.Infra.RopeProject,
        module: p.Infra.RopePyModule,
    ) -> tuple[tuple[int, int, str, p.Infra.RopeScope], ...]:
        """Return only string constants occupying native annotation type positions."""
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesSemanticFamilyTypeReferences,
        )

        part = FlextInfraUtilitiesSemanticFamilyTypeReferences
        return part.quoted_type_regions(source, project, module)

    @staticmethod
    def reference_regions(
        source: str,
    ) -> tuple[tuple[int, int], ...]:
        """Return maximal identifier primaries through native Rope word boundaries.

        The part documents the rest.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesSemanticFamilyTypeReferences,
        )

        part = FlextInfraUtilitiesSemanticFamilyTypeReferences
        return part.reference_regions(source)

    @staticmethod
    def rewrite_type_source(
        source: str,
        project: p.Infra.RopeProject,
        scope: p.Infra.RopeScope,
        replacement: Callable[[p.Infra.RopeScope, str], str | None],
    ) -> str:
        """Rewrite bound type references once, preserving metadata and literal data.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesSemanticFamilyTypeReferences,
        )

        part = FlextInfraUtilitiesSemanticFamilyTypeReferences
        return part.rewrite_type_source(source, project, scope, replacement)

    @staticmethod
    def scoped_quoted_type_references(
        source: str,
        project: p.Infra.RopeProject,
        module: p.Infra.RopePyModule,
    ) -> Iterator[tuple[str, p.Infra.RopeScope, int]]:
        """Read native type primaries in quoted annotations, with original scope.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesSemanticFamilyTypeReferences,
        )

        part = FlextInfraUtilitiesSemanticFamilyTypeReferences
        return part.scoped_quoted_type_references(source, project, module)

    @staticmethod
    def string_constant(literal: str) -> str | None:
        """Decode one literal through CPython compilation without executing code.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesSemanticFamilyTypeReferences,
        )

        part = FlextInfraUtilitiesSemanticFamilyTypeReferences
        return part.string_constant(literal)


class _FlextInfraUtilitiesSemanticModelAliases:
    """Calls to ``FlextInfraUtilitiesSemanticModelAliases``."""

    @staticmethod
    def plan_model_aliases(
        workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
    ) -> p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Plan native consumer/import changes; generated exports remain owner-written.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesSemanticModelAliases,
        )

        part = FlextInfraUtilitiesSemanticModelAliases
        return part.plan_model_aliases(workspace, sources)


class _FlextInfraUtilitiesSemanticModelEnvelopes:
    """Calls to ``FlextInfraUtilitiesSemanticModelEnvelopes``."""

    @staticmethod
    def model_argument_diagnostic(
        issue: p.Infra.Issue,
    ) -> tuple[str, str, str, str] | None:
        """Read only Pyrefly's exact native argument diagnostic shape.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesSemanticContracts,
        )

        part = FlextInfraUtilitiesSemanticContracts
        return part.model_argument_diagnostic(issue)

    @staticmethod
    def model_envelope_changes(
        project: p.Infra.RopeProject,
        rules: p.Infra.RopeContractRule,
        resources: Sequence[p.Infra.RopeResource],
        issues: Sequence[p.Infra.Issue],
        routes: Mapping[str, str],
    ) -> list[p.Infra.RopeChangeContents]:
        """Delegate admitted keyword shapes to native Rope in reverse source order.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesSemanticContracts,
        )

        part = FlextInfraUtilitiesSemanticContracts
        return part.model_envelope_changes(project, rules, resources, issues, routes)


class _FlextInfraUtilitiesSemanticModelFieldContracts:
    """Calls to ``FlextInfraUtilitiesSemanticModelFieldContracts``."""

    @staticmethod
    def plan_computed_model_field_contracts(
        workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
        routes: Mapping[str, str],
    ) -> p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Rewrite model fields and eager schemas to deferred protocol contracts.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesSemanticModelFieldContracts,
        )

        part = FlextInfraUtilitiesSemanticModelFieldContracts
        return part.plan_computed_model_field_contracts(workspace, sources, routes)

    @staticmethod
    def resolve_model_protocol(model_str: str, routes: Mapping[str, str]) -> str | None:
        """Resolve a model identity route to its public protocol route.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesSemanticModelFieldContracts,
        )

        part = FlextInfraUtilitiesSemanticModelFieldContracts
        return part.resolve_model_protocol(model_str, routes)


class _FlextInfraUtilitiesSemanticOpaquePorts:
    """Calls to ``FlextInfraUtilitiesSemanticOpaquePorts``."""

    @staticmethod
    def opaque_port_changes(
        project: p.Infra.RopeProject,
        rule: p.Infra.RopeContractRule,
        resources: Sequence[p.Infra.RopeResource],
        issues: Sequence[p.Infra.Issue],
        routes: Mapping[str, str],
    ) -> list[p.Infra.RopeChangeContents]:
        """Restructure only opaque fields linked to a diagnosed returning mutator.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesSemanticOpaquePorts,
        )

        part = FlextInfraUtilitiesSemanticOpaquePorts
        return part.opaque_port_changes(project, rule, resources, issues, routes)


class _FlextInfraUtilitiesTypesSemanticNesting:
    """Calls to ``FlextInfraUtilitiesTypesSemanticNesting``."""

    @staticmethod
    def checked_type_reference(scope: p.Infra.RopeScope, expression: str) -> str:
        """Require a dotted name that still resolves to the module binding.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesTypesSemanticNesting,
        )

        part = FlextInfraUtilitiesTypesSemanticNesting
        return part.checked_type_reference(scope, expression)

    @staticmethod
    def quoted_type_edits(
        native: tuple[p.Infra.RopeProject, p.Infra.RopeResource],
        source: str,
        replacement: Callable[[p.Infra.RopeScope, str], str | None],
        *,
        protected: tuple[int, int] | None = None,
        module: p.Infra.RopePyModule | None = None,
    ) -> tuple[p.Infra.SourceRewrite, ...]:
        """Plan the edits that replace types named inside string annotations.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesTypesSemanticNesting,
        )

        part = FlextInfraUtilitiesTypesSemanticNesting
        return part.quoted_type_edits(
            native, source, replacement, protected=protected, module=module
        )

    @staticmethod
    def require_nesting_binding(
        native: tuple[p.Infra.RopeProject, p.Infra.RopePyModule, p.Infra.RopeScope],
        expression: str,
        offset: int,
        sources: Mapping[Path, str],
    ) -> None:
        """Reuse native reaching-definition proof, including star provenance.

        The part documents the rest.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesTypesSemanticNesting,
        )

        part = FlextInfraUtilitiesTypesSemanticNesting
        part.require_nesting_binding(native, expression, offset, sources)

    @staticmethod
    def rewrite_quoted_types(
        native: tuple[p.Infra.RopeProject, p.Infra.RopeResource],
        source: str,
        replacement: Callable[[p.Infra.RopeScope, str], str | None],
        *,
        protected: tuple[int, int] | None = None,
        module: p.Infra.RopePyModule | None = None,
    ) -> str:
        """Replace the types named inside string annotations.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._semantic_cutover import (
            FlextInfraUtilitiesTypesSemanticNesting,
        )

        part = FlextInfraUtilitiesTypesSemanticNesting
        return part.rewrite_quoted_types(
            native, source, replacement, protected=protected, module=module
        )


class FlextInfraUtilitiesSemanticCutover(
    _FlextInfraUtilitiesDeclarationPayload,
    _FlextInfraUtilitiesSemanticBaseAddition,
    _FlextInfraUtilitiesSemanticComposition,
    _FlextInfraUtilitiesSemanticConstantSources,
    _FlextInfraUtilitiesSemanticContracts,
    _FlextInfraUtilitiesSemanticCutoverBase,
    _FlextInfraUtilitiesSemanticCutoverClassScope,
    _FlextInfraUtilitiesSemanticCutoverFacadeBaseCst,
    _FlextInfraUtilitiesSemanticCutoverFacadeBases,
    _FlextInfraUtilitiesSemanticCutoverFacadeOwners,
    _FlextInfraUtilitiesSemanticCutoverNesting,
    _FlextInfraUtilitiesSemanticCutoverOwnMro,
    _FlextInfraUtilitiesSemanticDeclarationRelocation,
    _FlextInfraUtilitiesSemanticDeclarationRetirement,
    _FlextInfraUtilitiesSemanticDelegations,
    _FlextInfraUtilitiesSemanticFamilyTypeReferences,
    _FlextInfraUtilitiesSemanticModelAliases,
    _FlextInfraUtilitiesSemanticModelEnvelopes,
    _FlextInfraUtilitiesSemanticModelFieldContracts,
    _FlextInfraUtilitiesSemanticOpaquePorts,
    _FlextInfraUtilitiesTypesSemanticNesting,
):
    """Plan class-nesting, compatibility-alias, and private-import cutovers."""


__all__: list[str] = ["FlextInfraUtilitiesSemanticCutover"]
