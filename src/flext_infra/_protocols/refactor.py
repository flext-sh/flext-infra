# AUTO-GENERATED FILE — Regenerate with: make check
"""Source-derived structural model contracts.

Copyright (c) 2026 FLEXT Team. All rights reserved.
src/flext_infra/_protocols/refactor
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
from collections import defaultdict
from collections.abc import (
    Callable,
    Mapping,
    MutableMapping,
    MutableSequence,
    MutableSet,
    Sequence,
)
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

from flext_cli import FlextCliProtocols

from flext_infra._protocols import FlextInfraProtocolsBase, FlextInfraProtocolsMixins
from flext_infra._protocols._codegen import FlextInfraProtocolsCodegenTransaction

if TYPE_CHECKING:
    from flext_cli import p

    from flext_infra import t
    from flext_infra._protocols import (
        FlextInfraProtocolsCensus,
        FlextInfraProtocolsRopeRuntime,
        FlextInfraProtocolsTransformers,
        FlextInfraProtocolsWorkspaceSnapshot,
    )


class FlextInfraProtocolsRefactor:
    """Own the structural contracts declared by its model source."""

    @runtime_checkable
    class SemanticBehaviorOwners(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def modules(self) -> Mapping[str, tuple[str, bool]]:
            """Qualified source text and package identities."""
            ...

        @property
        def owners(self) -> Mapping[tuple[str, str], tuple[tuple[str, str], ...]]:
            """Utility class candidates by package and method."""
            ...

        @property
        def contextual(self) -> frozenset[tuple[str, str, str, str]]:
            """Methods requiring dispatch through their facade."""
            ...

    @runtime_checkable
    class SemanticBehaviorResolution(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        path: Path

        @property
        def inventory(self) -> FlextInfraProtocolsRefactor.SemanticBehaviorOwners:
            """Declared behavior owners."""
            ...

        typing_directory: str
        identities: frozenset[tuple[str, str]]
        lineages: MutableMapping[tuple[str, str], tuple[tuple[str, str], ...]]
        obsolete: MutableSet[tuple[str, str]]

    @runtime_checkable
    class ModConvergencePolicy(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def apply(self) -> bool:
            """Whether planned changes are published."""
            ...

        @property
        def max_passes(self) -> t.PositiveInt:
            """Publication rounds before convergence is checked."""
            ...

    @runtime_checkable
    class ModTextCommand(FlextInfraProtocolsMixins.WriteMixin, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def rule_ids(self) -> tuple[t.NonEmptyStr, ...]:
            """Exact text rule IDs; empty selects the catalogue."""
            ...

    @runtime_checkable
    class ModuleMoveCommand(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def repository_root(self) -> Path:
            """Owning repository root."""
            ...

        @property
        def source_file(self) -> Path:
            """Existing Python module."""
            ...

        @property
        def destination_directory(self) -> Path | None:
            """Existing destination package directory."""
            ...

        @property
        def destination_file(self) -> Path | None:
            """Exact Python file destination for joint semantic publication."""
            ...

    @runtime_checkable
    class RopeRenameOptions(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        resources: Sequence[FlextInfraProtocolsWorkspaceSnapshot.RopeResource]
        in_hierarchy: bool
        docs: bool

    @runtime_checkable
    class RopeSearchOptions(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        resources: Sequence[FlextInfraProtocolsWorkspaceSnapshot.RopeResource] | None
        in_hierarchy: bool
        unsure: bool

    @runtime_checkable
    class RopeFinderOptions(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def imports(self) -> bool:
            """Whether imported bindings are followed."""
            ...

        @property
        def in_hierarchy(self) -> bool:
            """Whether inherited declarations are followed."""
            ...

        @property
        def include_unsure(self) -> bool:
            """Whether uncertain native occurrences are accepted."""
            ...

    @runtime_checkable
    class RopeMoveOptions(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        resources: Sequence[FlextInfraProtocolsWorkspaceSnapshot.RopeResource]
        destination_offset: int | None
        match_filter: (
            Callable[[FlextInfraProtocolsRopeRuntime.RopeOccurrence], bool] | None
        )

    @runtime_checkable
    class SemanticRenameDecision(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def declaration(self) -> FlextInfraProtocolsCensus.Object:
            """Actual introducing declaration from semantic discovery."""
            ...

        @property
        def replacement_name(self) -> t.NonEmptyStr:
            """Explicit canonical domain name."""
            ...

        @property
        def reason(self) -> t.NonEmptyStr:
            """Domain evidence supporting this name."""
            ...

        @property
        def contracts(self) -> tuple[FlextInfraProtocolsCensus.Object, ...]:
            """Observed independent typing declarations of this contract."""
            ...

    @runtime_checkable
    class SemanticRenameSelection(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def qualified_name(self) -> t.NonEmptyStr:
            """Introducing class, callable, or module identity."""
            ...

        @property
        def replacement_name(self) -> t.NonEmptyStr:
            """Canonical domain name."""
            ...

        @property
        def reason(self) -> t.NonEmptyStr:
            """Semantic justification."""
            ...

        @property
        def contracts(self) -> Sequence[str]:
            """Independent typing identities."""
            ...

    @runtime_checkable
    class SemanticRenameSelections(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def decisions(
            self,
        ) -> tuple[FlextInfraProtocolsRefactor.SemanticRenameSelection, ...]:
            """Explicit domain names for inventoried owners."""
            ...

        @property
        def consumer_roots(self) -> tuple[Path, ...]:
            """Explicit external consumer checkout roots for this run."""
            ...

    @runtime_checkable
    class SemanticRewireIntent(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def supplier_root(self) -> Path:
            """Supplier repository relative to the artifact workspace."""
            ...

        @property
        def source_path(self) -> Path:
            """Supplier-relative original module."""
            ...

        @property
        def destination_path(self) -> Path:
            """Supplier-relative destination module."""
            ...

        @property
        def kind(self) -> t.NonEmptyStr:
            """Native census binding kind."""
            ...

        @property
        def source_module(self) -> t.NonEmptyStr:
            """Original import identity."""
            ...

        @property
        def source_scope(self) -> str:
            """Original lexical binding path; empty for a module."""
            ...

        @property
        def destination_module(self) -> t.NonEmptyStr:
            """Current supplier import identity."""
            ...

        @property
        def destination_scope(self) -> str:
            """Current lexical binding path; empty for a module."""
            ...

        @property
        def public_routes(self) -> tuple[tuple[str, str], ...]:
            """Native module and public binding routes retained."""
            ...

        @property
        def receiver_rewrites(self) -> Mapping[str, str]:
            """Native receiver member paths retained by a method transfer."""
            ...

    @runtime_checkable
    class SemanticRenamePlan(
        FlextInfraProtocolsCodegenTransaction.SemanticSourcePlan, Protocol
    ):
        """Structural data contract projected from the owning model."""

        @property
        def decisions(
            self,
        ) -> tuple[FlextInfraProtocolsRefactor.SemanticRenameDecision, ...]:
            """Resolved declarations and their domain naming decisions."""
            ...

        @property
        def rewires(
            self,
        ) -> tuple[FlextInfraProtocolsRefactor.SemanticRewireIntent, ...]:
            """Census-derived portable identities for external consumers."""
            ...

        @property
        def rewire_sources(self) -> Mapping[Path, str]:
            """Workspace-relative pre-move source/scaffold overlay bytes."""
            ...

        @property
        def edits(
            self,
        ) -> tuple[FlextInfraProtocolsTransformers.SemanticMigrationEdit, ...]:
            """Exact source bytes before and after the native rename."""
            ...

        @property
        def moves(self) -> tuple[tuple[Path, Path], ...]:
            """Native module source and destination effects."""
            ...

    @runtime_checkable
    class RefactorNamespaceEnforceInput(
        FlextInfraProtocolsMixins.WriteMixin,
        FlextInfraProtocolsMixins.ModuleSelectionMixin,
        Protocol,
    ):
        """Structural data contract projected from the owning model."""

    @runtime_checkable
    class CensusOptions(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def consumer_roots(self) -> tuple[Path, ...]:
            """Explicit external consumer checkout roots for this census."""
            ...

        @property
        def source_plan_output(self) -> Path | None:
            """Destination for the same authenticated SemanticSourcePlan."""
            ...

        @property
        def json_output(self) -> str | None:
            """Path to write JSON report."""
            ...

        @property
        def impact_map_output(self) -> str | None:
            """Path to write impact map JSON."""
            ...

        @property
        def kinds(self) -> Sequence[str] | None:
            """Optional symbol-kind filters."""
            ...

        @property
        def census_kinds(self) -> Sequence[str] | None:
            """Optional extermination-kind filters."""
            ...

        @property
        def rules(self) -> Sequence[str] | None:
            """Optional violation-rule filters."""
            ...

        @property
        def families(self) -> Sequence[str] | None:
            """Optional namespace-family filters."""
            ...

        @property
        def include_local_scopes(self) -> bool:
            """Include locals, parameters and nested scopes."""
            ...

    @runtime_checkable
    class CensusInput(CensusOptions, FlextInfraProtocolsMixins.WriteMixin, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def check_only(self) -> bool:
            """Validate without writing."""
            ...

        @property
        def dry_run_mode(self) -> bool:
            """Inspect without writing."""
            ...

        @property
        def output_format(self) -> str:
            """Output format (json|text)."""
            ...

    @runtime_checkable
    class AccessorMigrationInput(
        FlextInfraProtocolsMixins.WriteMixin,
        FlextInfraProtocolsMixins.ModuleSelectionMixin,
        FlextInfraProtocolsMixins.NamespaceSelectionMixin,
        Protocol,
    ):
        """Structural data contract projected from the owning model."""

        @property
        def preview_limit(self) -> t.PositiveInt:
            """Maximum number of file previews to include in the report."""
            ...

    @runtime_checkable
    class Result(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        file_path: Path
        success: bool
        modified: bool
        error: str | None
        changes: Sequence[str]
        refactored_code: str | None

    @runtime_checkable
    class RefactorProjectInfo(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        name: t.NonEmptyStr
        path: Path
        src_path: Path
        package_roots: MutableSet[str]

    @runtime_checkable
    class FileImportData(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        imported_modules: MutableSet[str]
        imported_symbols: MutableSet[str]

    @runtime_checkable
    class ProjectClassification(FlextInfraProtocolsBase.FrozenArbitrary, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def project_kind(self) -> t.NonEmptyStr:
            """Project kind (core, domain, platform, integration, app)."""
            ...

        @property
        def family_chains(self) -> Mapping[str, Sequence[str]]:
            """Family letter to FLEXT chain mapping."""
            ...

    @runtime_checkable
    class WrapperRewriteAccumulator(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        updates: MutableMapping[Path, str]
        expected_sources: MutableMapping[Path, str]
        changed_files: MutableSequence[str]
        total_replacements: int
        total_core_replacements: int
        import_rewrite_candidates: int
        per_project_changes: defaultdict[str, int]
        per_project_replacements: defaultdict[str, int]

    @runtime_checkable
    class ModConvergenceRequest(FlextInfraProtocolsBase.FrozenArbitrary, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def apply(self) -> bool:
            """Publish the planned changes."""
            ...

        @property
        def max_passes(self) -> int:
            """Publication rounds before declaring convergence."""
            ...

    @runtime_checkable
    class ModCommand(FlextInfraProtocolsMixins.ScopeMixin, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def check(self) -> bool:
            """Validate without writing."""
            ...

        @property
        def dry_run_mode(self) -> bool:
            """Inspect without writing."""
            ...

        @property
        def rename_plan(self) -> Path | None:
            """Authenticated semantic rename artifact to consume."""
            ...

        @property
        def consumer_roots(self) -> tuple[Path, ...]:
            """Explicit external consumer checkout roots for this run."""
            ...

        @property
        def rule_id(self) -> t.NonEmptyStr | None:
            """One exact concrete codemod rule ID."""
            ...

        @property
        def rule_ids(self) -> tuple[t.NonEmptyStr, ...] | None:
            """Exact text rule IDs; repeat for each selection."""
            ...

        @property
        def apply(self) -> bool:
            """Whether this invocation writes: neither check nor dry-run."""
            ...

    @runtime_checkable
    class SemanticRenamePlanCommand(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def repository_root(self) -> Path:
            """Complete governed workspace."""
            ...

        @property
        def decisions(self) -> t.NonEmptyStr:
            """SemanticRenameSelections JSON."""
            ...

        @property
        def output(self) -> Path:
            """Workspace-contained plan artifact destination."""
            ...

    @runtime_checkable
    class SemanticRenamePreviewCommand(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def repository_root(self) -> Path:
            """Complete governed workspace."""
            ...

        @property
        def plan(self) -> Path:
            """Authenticated semantic rename artifact."""
            ...

    @runtime_checkable
    class ApplyRenamesInput(FlextInfraProtocolsMixins.WriteMixin, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def rename_definitions(self) -> bool:
            """Atomically rename owned declarations and references."""
            ...

        @property
        def csv(self) -> t.NonEmptyStr:
            """Path to the old,new rename-list CSV."""
            ...

        @property
        def roots(self) -> Sequence[str]:
            """Directories to scan for rename targets."""
            ...

        @property
        def bindings(self) -> Mapping[str, Sequence[str]]:
            """Structural member projected from the owning model.

            CSV expression prefixes mapped to current public Rope owner identities.
            """
            ...

        @property
        def text_globs(self) -> Sequence[str]:
            """Structural member projected from the owning model.

            Explicit root-relative non-Python documentation and configuration text
            surfaces.
            """
            ...

        @property
        def python_documentation(self) -> bool:
            """Structural member projected from the owning model.

            Rename comments and actual Python docstrings, preserving executable
            string payloads.
            """
            ...

        @property
        def exclude_globs(self) -> Sequence[str]:
            """Declared generated projections excluded from campaign targets."""
            ...

    @runtime_checkable
    class ApplyRenamesReport(FlextInfraProtocolsBase.FrozenArbitrary, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def preview_diff(self) -> str:
            """Unified diff from authenticated planned source bytes."""
            ...

        @property
        def label(self) -> t.NonEmptyStr:
            """Rename-list label."""
            ...

        @property
        def files_scanned(self) -> t.NonNegativeInt:
            """Text files scanned."""
            ...

        @property
        def occurrences(self) -> t.NonNegativeInt:
            """Pending authenticated source edit spans from the current scan."""
            ...

        @property
        def files_changed(self) -> t.NonNegativeInt:
            """Files rewritten in apply mode."""
            ...

        @property
        def applied(self) -> bool:
            """Whether changes were applied."""
            ...

        @property
        def published_states(self) -> tuple[p.Cli.AtomicFileState, ...]:
            """Authenticated states of the acknowledged published paths."""
            ...

    @runtime_checkable
    class ParsedPythonModule(FlextInfraProtocolsBase.FrozenArbitrary, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def source(self) -> str:
            """Raw source text."""
            ...

        @property
        def tree(self) -> FlextInfraProtocolsRopeRuntime.RopePyModule:
            """Parsed PyObject module representation."""
            ...

    @runtime_checkable
    class ImportLawScope(FlextInfraProtocolsBase.FrozenArbitrary, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def project_root(self) -> Path:
            """Governed project root."""
            ...

        @property
        def file_path(self) -> Path:
            """Normalized module path."""
            ...

        @property
        def namespace_dir(self) -> Path:
            """Directory of the namespace owning the module."""
            ...

        @property
        def module(self) -> str:
            """Dotted name of the module."""
            ...

        @property
        def layer(self) -> int:
            """Module's import-layer rank."""
            ...

        @property
        def own_exports(self) -> frozenset[str]:
            """Names the module declares in its own __all__."""
            ...

        @property
        def facade_dependencies(self) -> frozenset[str]:
            """Facade aliases whose runtime providers depend on this module."""
            ...

        @property
        def cycle(self) -> frozenset[str]:
            """Members of the runtime import cycle it closes."""
            ...

        @property
        def family_letter(self) -> str | None:
            """Structural member projected from the owning model.

            Facade letter of the family package holding the module, or None outside
            every family package.
            """
            ...

        @property
        def bootstrap_dependency(self) -> bool:
            """Structural member projected from the owning model.

            Whether the package root executes this module before its lazy exports
            exist; only such a module imports directly.
            """
            ...

        @property
        def namespace(self) -> str:
            """Structural member projected from the owning model.

            Qualified publishing package derived from the explicit module facts.
            """
            ...

    @runtime_checkable
    class ImportLawPass(FlextInfraProtocolsBase.FrozenArbitrary, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def scope(self) -> FlextInfraProtocolsRefactor.ImportLawScope:
            """Module facts of the pass."""
            ...

        @property
        def tree(self) -> ast.Module:
            """Parsed module."""
            ...

        @property
        def runtime_reads(self) -> Mapping[str, tuple[ast.Name, ...]]:
            """Runtime loads by binding in AST walk order."""
            ...

        @property
        def parents(self) -> Mapping[int, ast.AST]:
            """Child node id to parent node map."""
            ...

        @property
        def bindings(self) -> Mapping[str, ast.stmt]:
            """Module-level statement binding each top name."""
            ...

        @property
        def root_exports(self) -> Mapping[str, str]:
            """Names the namespace root publishes lazily."""
            ...

        @property
        def sources(self) -> Mapping[Path, str] | None:
            """Captured sources used by this normalization pass."""
            ...

        @property
        def source_project(
            self,
        ) -> FlextInfraProtocolsWorkspaceSnapshot.RopeProject | None:
            """Native source view owning this pass."""
            ...

        @property
        def deferred_class_lines(self) -> frozenset[int]:
            """Class declarations with proven ordinary construction."""
            ...


__all__: list[str] = [
    "FlextInfraProtocolsRefactor",
]
