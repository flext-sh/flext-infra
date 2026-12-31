"""Composed semantic cutover planner exposing one parameterized entry point.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping
from contextlib import closing
from typing import TYPE_CHECKING

from flext_infra import c, m, p, r
from flext_infra._utilities import (
    FlextInfraUtilitiesProjectManagedArtifacts,
    FlextInfraUtilitiesWorkspaceSnapshot,
)
from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeModules
from flext_infra._utilities._semantic_cutover import (
    FlextInfraUtilitiesSemanticConstantConsumers,
    FlextInfraUtilitiesSemanticContracts,
    FlextInfraUtilitiesSemanticCutoverAliases,
    FlextInfraUtilitiesSemanticCutoverExternalModelOwner,
    FlextInfraUtilitiesSemanticCutoverFacadeBases,
    FlextInfraUtilitiesSemanticCutoverModelFields,
    FlextInfraUtilitiesSemanticCutoverNesting,
    FlextInfraUtilitiesSemanticDeclarationRelocation,
    FlextInfraUtilitiesSemanticModelAliases,
)

if TYPE_CHECKING:
    from pathlib import Path


class FlextInfraUtilitiesSemanticCutoverBase(
    FlextInfraUtilitiesSemanticContracts,
    FlextInfraUtilitiesSemanticCutoverExternalModelOwner,
    FlextInfraUtilitiesSemanticDeclarationRelocation,
    FlextInfraUtilitiesSemanticConstantConsumers,
    FlextInfraUtilitiesSemanticCutoverNesting,
    FlextInfraUtilitiesSemanticCutoverAliases,
    FlextInfraUtilitiesSemanticCutoverFacadeBases,
    FlextInfraUtilitiesSemanticCutoverModelFields,
):
    """Plan every semantic ``make mod`` cutover through one typed contract."""

    @classmethod
    def plan_semantic_cutover(
        cls,
        phase: c.Infra.SemanticCutoverPhase,
        *,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
        import_normalizer: p.Infra.SourceImportNormalizer | None = None,
    ) -> p.ResultView[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Plan one phase without effects at its declared result boundary.

        A typed failure of ``u.Infra.MOD_MODULE_FAILURE_TYPES`` born for
        one module (its context names ``c.Infra.MOD_FAILURE_MODULE_KEY``) or
        for several (``c.Infra.MOD_FAILURE_CAUSES_KEY``) becomes the phase's
        failed result, so its ``error_data`` attributes them. Every engine
        exception escapes unchanged.

        Returns:
            The immutable result view of the selected phase's source edits.

        """
        attempt = r.safe(
            cls._plan_semantic_cutover_phase,
            exceptions=FlextInfraUtilitiesWorkspaceSnapshot.MOD_MODULE_FAILURE_TYPES,
        )(
            phase,
            rope_workspace=rope_workspace,
            sources=sources,
            import_normalizer=import_normalizer,
        )
        if attempt.failure:
            return r[tuple[p.Infra.SemanticMigrationEdit, ...]].from_failure(attempt)
        return attempt.value

    @classmethod
    def _plan_semantic_cutover_phase(
        cls,
        phase: c.Infra.SemanticCutoverPhase,
        *,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
        import_normalizer: p.Infra.SourceImportNormalizer | None,
    ) -> p.ResultView[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Plan one phase without effects; the first exception escapes unchanged.

        ``rope_workspace`` supplies the repository root and, for class
        nesting, the module ownership policy. Original policy and layout
        reads share authenticated source authority; the exploratory Rope SDK
        retains its independent mutable lifetime.

        Returns:
            The immutable result view of the selected phase's source edits.

        Raises:
            ValueError: If the phase is unsupported.

        """
        if type(phase) is not c.Infra.SemanticCutoverPhase:
            message = f"unsupported semantic cutover phase: {phase}"
            raise ValueError(message)
        dispatch = {
            c.Infra.SemanticCutoverPhase.DECLARATION_RELOCATION: lambda: (
                cls._plan_behavior_and_declarations(rope_workspace, sources)
            ),
            c.Infra.SemanticCutoverPhase.CLASS_NESTING: lambda: (
                cls._plan_class_nesting_phase(rope_workspace, sources)
            ),
            c.Infra.SemanticCutoverPhase.LOOSE_DECLARATIONS: lambda: (
                cls._plan_loose_declarations_phase(rope_workspace, sources)
            ),
            c.Infra.SemanticCutoverPhase.EXTERNAL_MODEL_OWNER: lambda: (
                cls._plan_external_model_owner(rope_workspace, sources)
            ),
            c.Infra.SemanticCutoverPhase.CONSTANT_CONSUMERS: lambda: (
                cls._plan_constant_consumers(rope_workspace, sources)
            ),
            c.Infra.SemanticCutoverPhase.CONTRACT_NORMALIZATION: lambda: (
                cls._plan_rope_contracts(rope_workspace, sources)
            ),
            c.Infra.SemanticCutoverPhase.COMPAT_ALIAS: lambda: cls._plan_alias_cutover(
                rope_workspace, sources, import_normalizer
            ),
            c.Infra.SemanticCutoverPhase.FACADE_BASE: lambda: cls._plan_facade_bases(
                rope_workspace, sources
            ),
            c.Infra.SemanticCutoverPhase.MODEL_FIELDS: lambda: cls._plan_model_fields(
                sources, source_project=rope_workspace.rope_project
            ),
        }
        return dispatch[phase]()

    @classmethod
    def _plan_class_nesting_phase(
        cls,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
    ) -> p.ResultView[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Plan class nesting under the module policy captured by source authority.

        Returns:
            The immutable result view of the phase's source edits.

        """
        captured = FlextInfraUtilitiesProjectManagedArtifacts.load_codegen_inputs(
            rope_workspace.repository_root, source_project=rope_workspace.rope_project
        )
        if captured.failure:
            return r[tuple[p.Infra.SemanticMigrationEdit, ...]].from_failure(captured)
        return cls._plan_class_nesting(rope_workspace, sources, captured.value.spec)

    @classmethod
    def _plan_loose_declarations_phase(
        cls,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
    ) -> p.ResultView[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Plan only loose Protocol and model declarations under their module owner.

        Returns:
            The immutable result view of the phase's source edits.

        """
        captured = FlextInfraUtilitiesProjectManagedArtifacts.load_codegen_inputs(
            rope_workspace.repository_root, source_project=rope_workspace.rope_project
        )
        if captured.failure:
            return r[tuple[p.Infra.SemanticMigrationEdit, ...]].from_failure(captured)
        return cls._plan_loose_declarations(
            rope_workspace, sources, captured.value.spec
        )

    @classmethod
    def _plan_behavior_and_declarations(
        cls,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
    ) -> p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Keep consumer rebinding and declaration relocation in one candidate.

        Args:
            rope_workspace: The rope workspace for refactoring.
            sources: A mapping of source file paths to their contents.

        Returns:
            A result containing a tuple of semantic migration edits.

        """
        rules = cls.declared_contract_rules(rope_workspace.repository_root)
        typing_rules = tuple(
            rule
            for rule in rules
            if rule.phase == c.Infra.SemanticCutoverPhase.DECLARATION_RELOCATION
            and rule.operation
            == c.Infra.RopeContractOperation.RELOCATE_TYPING_DECLARATION
        )
        working = dict(sources)
        original: dict[Path, str | None] = dict(sources.items())
        if typing_rules:
            typing_planned = cls.plan_contract_rules(
                rope_workspace,
                working,
                typing_rules,
                options=m.Infra.ContractAdmissionOptions.model_validate({}),
            )
            if typing_planned.failure:
                return typing_planned
            for edit in typing_planned.value:
                original.setdefault(edit.file_path, edit.original_source)
                working[edit.file_path] = edit.updated_source
        with closing(
            FlextInfraUtilitiesRopeRuntimeModules.snapshot_project(
                rope_workspace.rope_project, working
            )
        ) as project:
            consumers = cls._plan_behavior_consumers(
                working,
                native_project=project,
                source_project=rope_workspace.rope_project,
                project_roots=rope_workspace.snapshot.members,
            )
        if consumers.failure:
            return consumers
        for edit in consumers.value:
            working[edit.file_path] = edit.updated_source
        helpers = cls._loose_helper_edits(rope_workspace, working)
        for edit in helpers:
            working[edit.file_path] = edit.updated_source
        declarations = cls._plan_declaration_relocation(rope_workspace, working)
        if declarations.failure:
            return declarations
        for edit in declarations.value:
            original.setdefault(edit.file_path, edit.original_source)
            working[edit.file_path] = edit.updated_source
        if consumers.value or typing_rules:
            cls._preflight_declaration_graph(rope_workspace, sources, working)
        return r[tuple[p.Infra.SemanticMigrationEdit, ...]].ok(
            tuple(
                m.Infra.SemanticMigrationEdit(
                    file_path=path,
                    original_source=sources.get(path),
                    updated_source=working[path],
                    changes=("resolved behavior and declaration ownership",),
                )
                for path in sorted(working)
                if working[path] != sources.get(path)
            )
        )

    @classmethod
    def _plan_alias_cutover(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
        import_normalizer: p.Infra.SourceImportNormalizer | None,
    ) -> p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Compose model-alias retirement with existing API-alias policy.

        Returns:
            The composed migration edits, or the first planning failure.

        """
        aliases = FlextInfraUtilitiesSemanticModelAliases.plan_model_aliases(
            workspace, sources
        )
        if aliases.failure:
            return aliases
        working = dict(sources)
        working.update((edit.file_path, edit.updated_source) for edit in aliases.value)
        api = cls._plan_api_aliases(workspace, working, import_normalizer)
        if api.failure:
            return api
        working.update((edit.file_path, edit.updated_source) for edit in api.value)
        return r[tuple[p.Infra.SemanticMigrationEdit, ...]].ok(
            tuple(
                m.Infra.SemanticMigrationEdit(
                    file_path=path,
                    original_source=source,
                    updated_source=working[path],
                    changes=("composed native alias retirement",),
                )
                for path, source in sources.items()
                if working[path] != source
            )
        )


__all__: list[str] = ["FlextInfraUtilitiesSemanticCutoverBase"]
