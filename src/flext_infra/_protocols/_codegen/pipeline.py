# AUTO-GENERATED FILE — Regenerate with: make check
"""Source-derived structural model contracts.

Copyright (c) 2026 FLEXT Team. All rights reserved.
src/flext_infra/_protocols/_codegen/pipeline
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

from flext_cli import FlextCliProtocols

from flext_infra._protocols import FlextInfraProtocolsBase

if TYPE_CHECKING:
    from flext_cli import p

    from flext_infra import t
    from flext_infra._protocols import FlextInfraProtocolsWorkspaceSnapshot
    from flext_infra._protocols._codegen import FlextInfraProtocolsCodegenTransaction
    from flext_infra._protocols._config import (
        FlextInfraProtocolsConfigArtifact,
        FlextInfraProtocolsConfigRelease,
        FlextInfraProtocolsConfigRepository,
        FlextInfraProtocolsConfigWorkspace,
    )


class FlextInfraProtocolsCodegenPipeline:
    """Own the structural contracts declared by its model source."""

    @runtime_checkable
    class CodegenCommand(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def repository_root(self) -> Path:
            """Repository root."""
            ...

        @property
        def projects(self) -> Sequence[str] | None:
            """Projects to process; repeat --projects NAME as needed."""
            ...

        @property
        def verbose(self) -> bool:
            """Verbose output."""
            ...

        @property
        def apply(self) -> bool:
            """Apply changes instead of running in dry-run mode."""
            ...

        @property
        def gates(self) -> Sequence[str]:
            """Structural member projected from the owning model.

            Gate names for post-transform validation; empty resolves the requested
            gate set from the typed Make spec at runtime.
            """
            ...

        @property
        def dry_run(self) -> bool:
            """Whether writes are disabled (inverse of apply)."""
            ...

        @property
        def check_only(self) -> bool:
            """Validate without writing."""
            ...

        @property
        def output_format(self) -> str:
            """Output format (json|text)."""
            ...

    @runtime_checkable
    class CodegenAutoFixCommand(CodegenCommand, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def rules_only(self) -> bool:
            """Run only deterministic namespace rules."""
            ...

    @runtime_checkable
    class CandidateBootstrapCommand(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def repository_root(self) -> Path:
            """Repository with the candidate declarations."""
            ...

        @property
        def dry_run(self) -> bool:
            """Validate without writing."""
            ...

        @property
        def check_only(self) -> bool:
            """Validate without writing."""
            ...

        @property
        def apply_changes(self) -> bool:
            """Apply the complete candidate campaign."""
            ...

    @runtime_checkable
    class CodegenRootSelection(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def workspace_root(self) -> Path:
            """Resolved workspace root."""
            ...

        @property
        def requested_root(self) -> Path:
            """Resolved requested generation root."""
            ...

        @property
        def members(self) -> tuple[Path, ...]:
            """Resolved declared member checkouts."""
            ...

    @runtime_checkable
    class CodegenRepositoryPlanOutcome(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        repository: t.NonEmptyStr

        @property
        def files(
            self,
        ) -> tuple[FlextInfraProtocolsCodegenTransaction.CodegenFilePlan, ...]:
            """Governed and retired file plans."""
            ...

        @property
        def environment(
            self,
        ) -> FlextInfraProtocolsConfigRelease.UvEnvironmentPlan | None:
            """Uv environment plan of the repository."""
            ...

        elapsed: float

    @runtime_checkable
    class CodegenPlan(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        request: FlextInfraProtocolsConfigArtifact.CodegenGenerateRequest

        @property
        def repositories(
            self,
        ) -> tuple[FlextInfraProtocolsConfigRepository.RepositoryRef, ...]:
            """Selected repositories in deterministic order."""
            ...

        @property
        def workspace(self) -> FlextInfraProtocolsConfigWorkspace.WorkspaceSpec:
            """Workspace governing the selection."""
            ...

        @property
        def uv_environments(
            self,
        ) -> tuple[FlextInfraProtocolsConfigRelease.UvEnvironmentPlan, ...]:
            """Uv plans paired with selected repositories."""
            ...

        @property
        def files(
            self,
        ) -> tuple[FlextInfraProtocolsCodegenTransaction.CodegenFilePlan, ...]:
            """All render results validated before application."""
            ...

        @property
        def outcomes(
            self,
        ) -> tuple[
            FlextInfraProtocolsCodegenPipeline.CodegenRepositoryPlanOutcome, ...
        ]:
            """Original repository outcomes retained for coherent admission."""
            ...

    @runtime_checkable
    class CodegenResult(FlextInfraProtocolsBase.FrozenArbitrary, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def plan(self) -> FlextInfraProtocolsCodegenPipeline.CodegenPlan:
            """The plan actually used by the producer."""
            ...

        @property
        def written_files(self) -> tuple[Path, ...]:
            """Files atomically replaced by apply."""
            ...

        @property
        def errors(self) -> tuple[str, ...]:
            """Fail-closed validation or write errors."""
            ...

    @runtime_checkable
    class CodegenConformPorts(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def docs_planner(self) -> FlextInfraProtocolsBase.DocsArtifactPlannerFactory:
            """Builds the docs planner for one conform scope."""
            ...

        @property
        def file_publisher(self) -> FlextInfraProtocolsBase.CodegenFilePublisher:
            """Shared guarded normalization and publication owner."""
            ...

        @property
        def source_preview(self) -> FlextInfraProtocolsBase.SourcePreview:
            """Native staged source-view owner."""
            ...

        @property
        def candidate_validator(
            self,
        ) -> Callable[[Path, Path, tuple[Path, ...]], p.Result[bool]]:
            """Native cold-import admission in the source runtime."""
            ...

        @property
        def component_planner(self) -> FlextInfraProtocolsBase.SourceComponentPlanner:
            """Shared recursive facade composition planner."""
            ...

    @runtime_checkable
    class CodegenConformState(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        source_inputs: dict[Path, p.Cli.AtomicFileState]
        source_imports: dict[Path, tuple[frozenset[str], frozenset[str]]]

        @property
        def lazy_init_plans(
            self,
        ) -> Mapping[
            str, tuple[FlextInfraProtocolsCodegenTransaction.CodegenFilePlan, ...]
        ]:
            """Structural member projected from the owning model.

            Run-scoped facts ledger of complete lazy-init plans by input key, shared
            by every conform planning phase so none re-plans a captured source
            state.
            """
            ...

        request: FlextInfraProtocolsConfigArtifact.CodegenGenerateRequest | None

        @property
        def provider_plans(
            self,
        ) -> tuple[FlextInfraProtocolsCodegenTransaction.CodegenFilePlan, ...] | None:
            """Original cohort plans available to native source reads."""
            ...

        @property
        def lazy_init_plans(
            self,
        ) -> Mapping[
            tuple[object, ...],
            tuple[FlextInfraProtocolsCodegenTransaction.CodegenFilePlan, ...],
        ]:
            """Structural member projected from the owning model.

            This invocation's one lazy-init plan per distinct planning key: a second
            stage over the same snapshot reuses the first result.
            """
            ...

        repository_root: Path
        initial_workspace: FlextInfraProtocolsConfigWorkspace.WorkspaceSpec | None
        ports: FlextInfraProtocolsCodegenPipeline.CodegenConformPorts | None
        docs_planner: FlextInfraProtocolsBase.DocsArtifactPlanner | None
        snapshot: FlextInfraProtocolsWorkspaceSnapshot.WorkspaceSnapshot | None


__all__: list[str] = [
    "FlextInfraProtocolsCodegenPipeline",
]
