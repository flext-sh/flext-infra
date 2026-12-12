# AUTO-GENERATED FILE — Regenerate with: make check
"""Source-derived structural model contracts.

Copyright (c) 2026 FLEXT Team. All rights reserved.
src/flext_infra/_protocols/census
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping, MutableMapping, MutableSet, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

from flext_cli import FlextCliProtocols

from flext_infra._protocols import FlextInfraProtocolsBase

if TYPE_CHECKING:
    from flext_infra import c, t
    from flext_infra._protocols import (
        FlextInfraProtocolsRope,
        FlextInfraProtocolsTransformers,
    )
    from flext_infra._protocols._codegen import FlextInfraProtocolsCodegenTransaction


class FlextInfraProtocolsCensus:
    """Own the structural contracts declared by its model source."""

    @runtime_checkable
    class ProtocolContractPlacement(FlextInfraProtocolsBase.FrozenArbitrary, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def source_module(self) -> str:
            """Authenticated source module identity."""
            ...

        @property
        def source_class(self) -> str:
            """Full nested declaring class identity."""
            ...

        @property
        def source_path(self) -> Path:
            """Repository-relative source path."""
            ...

        @property
        def line(self) -> int:
            """Native declaration line."""
            ...

        @property
        def category(self) -> c.Infra.ProtocolOrigin:
            """Origin classification proven before any source movement."""
            ...

        @property
        def destination_module(self) -> str:
            """Canonical destination module identity."""
            ...

        @property
        def destination_class(self) -> str:
            """Full nested destination class identity."""
            ...

        @property
        def destination_path(self) -> Path:
            """Repository-relative destination path."""
            ...

        @property
        def public_routes(self) -> tuple[str, ...]:
            """Public facade routes retained by composition."""
            ...

        @property
        def evidence(self) -> tuple[str, ...]:
            """Native origin and consumer observations."""
            ...

        @property
        def dependencies(self) -> tuple[str, ...]:
            """Native protocol dependencies of this contract."""
            ...

    @runtime_checkable
    class ProtocolPlacementCensus(FlextInfraProtocolsBase.FrozenArbitrary, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def contracts(
            self,
        ) -> tuple[FlextInfraProtocolsCensus.ProtocolContractPlacement, ...]:
            """Every discovered structural contract and its placement."""
            ...

        @property
        def findings(self) -> tuple[str, ...]:
            """Origin facts requiring resolution."""
            ...

    @runtime_checkable
    class ProtocolOrganizationPlan(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def census(self) -> FlextInfraProtocolsCensus.ProtocolPlacementCensus:
            """Structural member projected from the owning model.

            The admitted coherent placements, excluding unrelated unresolved
            origins.
            """
            ...

        @property
        def files(
            self,
        ) -> tuple[FlextInfraProtocolsCodegenTransaction.CodegenFilePlan, ...]:
            """Native movement and dependent source effects."""
            ...

        pre_move_sources: Mapping[Path, str]
        findings: tuple[str, ...]

    @runtime_checkable
    class ReferenceSite(FlextInfraProtocolsBase.FrozenArbitrary, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def line(self) -> t.NonNegativeInt:
            """Line number."""
            ...

        @property
        def file_path(self) -> t.NonEmptyStr:
            """Absolute file path."""
            ...

        @property
        def surface(self) -> str:
            """Reference surface (src/tests/examples/scripts)."""
            ...

        @property
        def offset(self) -> t.NonNegativeInt | None:
            """Rope character offset for exact occurrence evidence."""
            ...

    @runtime_checkable
    class Object(FlextInfraProtocolsBase.FrozenArbitrary, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def class_path(self) -> str:
            """Nested class path."""
            ...

        @property
        def project(self) -> t.NonEmptyStr:
            """Project name."""
            ...

        @property
        def line(self) -> t.NonNegativeInt:
            """Line number."""
            ...

        @property
        def file_path(self) -> t.NonEmptyStr:
            """Absolute file path."""
            ...

        @property
        def name(self) -> t.NonEmptyStr:
            """Object identifier."""
            ...

        @property
        def kind(self) -> str:
            """Object kind (class/function/method/constant/local/...)."""
            ...

        @property
        def module_name(self) -> str:
            """Fully-qualified module name for the object."""
            ...

        @property
        def scope_path(self) -> str:
            """Canonical owner/scope path for the object."""
            ...

        @property
        def actual_tier(self) -> str:
            """Tier derived from file location."""
            ...

        @property
        def expected_tier(self) -> str:
            """Tier determined by classifier."""
            ...

        @property
        def is_facade_member(self) -> bool:
            """Whether object is exposed via facade FLEXT."""
            ...

        @property
        def references_count(self) -> t.NonNegativeInt:
            """Number of references excluding the definition site."""
            ...

        @property
        def runtime_references_count(self) -> t.NonNegativeInt:
            """Number of references from runtime/source modules."""
            ...

        @property
        def script_references_count(self) -> t.NonNegativeInt:
            """Number of references from script modules."""
            ...

        @property
        def runtime_reference_sites(
            self,
        ) -> tuple[FlextInfraProtocolsCensus.ReferenceSite, ...]:
            """Runtime/source reference sites."""
            ...

        @property
        def script_reference_sites(
            self,
        ) -> tuple[FlextInfraProtocolsCensus.ReferenceSite, ...]:
            """Script reference sites."""
            ...

        @property
        def all_reference_sites(
            self,
        ) -> tuple[FlextInfraProtocolsCensus.ReferenceSite, ...]:
            """Structural member projected from the owning model.

            Qualified indexed occurrences on all surfaces, including reexports; not
            reachability.
            """
            ...

        @property
        def reference_evidence_collected(self) -> bool:
            """Whether the indexed Rope occurrence search was performed."""
            ...

        @property
        def fingerprint(self) -> str:
            """Normalized Rope-derived semantic fingerprint."""
            ...

        @property
        def payload_fingerprint(self) -> str:
            """Structural member projected from the owning model.

            Diagnostic native Pydantic declaration fingerprint, retaining bases,
            fields, literal defaults, configuration, generics and
            validation/serialization code; never an equivalence proof.
            """
            ...

    @runtime_checkable
    class RemovalPreviewOptions(FlextInfraProtocolsBase.FrozenArbitrary, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def gates(self) -> Sequence[str]:
            """Configured dry-run gate names the preview runs."""
            ...

        @property
        def source_cache(self) -> MutableMapping[Path, str] | None:
            """Live source cache reused across candidates."""
            ...

    @runtime_checkable
    class RemovalCandidate(FlextInfraProtocolsBase.FrozenArbitrary, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def project(self) -> t.NonEmptyStr:
            """Project name."""
            ...

        @property
        def line(self) -> t.NonNegativeInt:
            """Line number."""
            ...

        @property
        def file_path(self) -> t.NonEmptyStr:
            """Absolute file path."""
            ...

        @property
        def object_name(self) -> t.NonEmptyStr:
            """Candidate object name."""
            ...

        @property
        def object_kind(self) -> str:
            """Candidate object kind."""
            ...

        @property
        def scope_path(self) -> str:
            """Canonical owner/scope path for the candidate."""
            ...

        @property
        def reason(self) -> str:
            """Candidate reason (unused)."""
            ...

        @property
        def suggested_action(self) -> str:
            """Suggested removal action for this candidate."""
            ...

        @property
        def runtime_reference_sites(
            self,
        ) -> tuple[FlextInfraProtocolsCensus.ReferenceSite, ...]:
            """Runtime/source references blocking full deletion."""
            ...

        @property
        def script_reference_sites(
            self,
        ) -> tuple[FlextInfraProtocolsCensus.ReferenceSite, ...]:
            """Script references supporting this candidate."""
            ...

    @runtime_checkable
    class Violation(FlextInfraProtocolsBase.FrozenArbitrary, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def project(self) -> t.NonEmptyStr:
            """Project name."""
            ...

        @property
        def object_name(self) -> t.NonEmptyStr:
            """Name of the violating object."""
            ...

        @property
        def object_kind(self) -> str:
            """Object kind (constant/type/protocol/model/utility)."""
            ...

        @property
        def kind(self) -> str:
            """Analysis kind (duplicate/unused/wrong_tier)."""
            ...

        @property
        def severity(self) -> str:
            """Severity level."""
            ...

        @property
        def file_path(self) -> str:
            """File containing violation."""
            ...

        @property
        def line(self) -> t.NonNegativeInt:
            """Line number."""
            ...

        @property
        def description(self) -> str:
            """Human-readable violation description."""
            ...

    @runtime_checkable
    class ScanConfig(FlextInfraProtocolsBase.FrozenArbitrary, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def kind_names(self) -> Sequence[str] | None:
            """Symbol-kind filters."""
            ...

        @property
        def rule_names(self) -> Sequence[str] | None:
            """Violation-rule filters."""
            ...

        @property
        def selected_families(self) -> frozenset[str]:
            """Resolved namespace families."""
            ...

        @property
        def selected_kinds(self) -> frozenset[str] | None:
            """Precomputed kind set."""
            ...

        @property
        def selected_rules(self) -> frozenset[str] | None:
            """Precomputed rule set."""
            ...

        @property
        def include_object_references(self) -> bool:
            """Whether to resolve object references."""
            ...

        @property
        def include_local_scopes(self) -> bool:
            """Whether to include local/nested scopes."""
            ...

    @runtime_checkable
    class ScanFindings(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def project_objects(
            self,
        ) -> Mapping[str, Sequence[FlextInfraProtocolsCensus.Object]]:
            """Object inventory accumulated per project."""
            ...

        @property
        def report_projects(self) -> MutableSet[str]:
            """Projects whose modules produced a census outcome."""
            ...

    @runtime_checkable
    class AliasCensus(FlextInfraProtocolsBase.FrozenArbitrary, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def name(self) -> t.NonEmptyStr:
            """Alias declaration name."""
            ...

        @property
        def canonical(self) -> str:
            """Canonical target name."""
            ...

        @property
        def owner_module(self) -> str:
            """Module owning the alias declaration."""
            ...

        @property
        def kind(self) -> str:
            """Alias kind (assignment/import-alias/all-entry)."""
            ...

        @property
        def users(self) -> tuple[FlextInfraProtocolsCensus.ReferenceSite, ...]:
            """Reference sites using alias."""
            ...

        @property
        def fixable(self) -> bool:
            """Whether the existing cutover can cure it."""
            ...

        @property
        def reason(self) -> str:
            """Why the row is review-only, when it is."""
            ...

        @property
        def cure(self) -> str:
            """Canonical cure owner or command."""
            ...

    @runtime_checkable
    class DuplicateCensus(FlextInfraProtocolsBase.FrozenArbitrary, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def name(self) -> t.NonEmptyStr:
            """Duplicate declaration name."""
            ...

        @property
        def kind(self) -> str:
            """Duplicate object kind."""
            ...

        @property
        def canonical_owner(self) -> str:
            """Elected canonical owner module."""
            ...

        @property
        def modules(self) -> tuple[str, ...]:
            """Modules declaring the name."""
            ...

        @property
        def payload_fingerprint(self) -> str:
            """Diagnostic declaration fingerprint."""
            ...

        @property
        def users(self) -> tuple[FlextInfraProtocolsCensus.ReferenceSite, ...]:
            """Reference sites using copies."""
            ...

        @property
        def fixable(self) -> bool:
            """Whether the duplicate cure can apply it."""
            ...

        @property
        def reason(self) -> str:
            """Why the row is review-only, when it is."""
            ...

        @property
        def cure(self) -> str:
            """Canonical cure owner or command."""
            ...

    @runtime_checkable
    class ShortestFormCensus(FlextInfraProtocolsBase.FrozenArbitrary, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def target(self) -> t.NonEmptyStr:
            """Declaration or use."""
            ...

        @property
        def current_form(self) -> str:
            """Current longer form."""
            ...

        @property
        def canonical_form(self) -> str:
            """Canonical shortest form."""
            ...

        @property
        def kind(self) -> str:
            """Shortest-form kind (wrapper/ceremony/all-entry)."""
            ...

        @property
        def users(self) -> tuple[FlextInfraProtocolsCensus.ReferenceSite, ...]:
            """Reference sites using form."""
            ...

        @property
        def fixable(self) -> bool:
            """Whether the existing owner can cure it."""
            ...

        @property
        def reason(self) -> str:
            """Why the row is review-only, when it is."""
            ...

        @property
        def cure(self) -> str:
            """Canonical cure owner or command."""
            ...

    @runtime_checkable
    class PydanticModelCensus(FlextInfraProtocolsBase.FrozenArbitrary, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def package(self) -> str:
            """Owning FLEXT package."""
            ...

        @property
        def name(self) -> t.NonEmptyStr:
            """Model class name."""
            ...

        @property
        def file_path(self) -> Path:
            """Declaring source file."""
            ...

        @property
        def line(self) -> t.PositiveInt:
            """Declaration line."""
            ...

        @property
        def base(self) -> str:
            """Resolved declared base."""
            ...

        @property
        def preset(self) -> str:
            """Resolved preset name."""
            ...

        @property
        def raw(self) -> bool:
            """Whether the base is raw pydantic.BaseModel."""
            ...

        @property
        def generated(self) -> bool:
            """Whether the declaration is generated."""
            ...

    @runtime_checkable
    class PydanticEnumCensus(FlextInfraProtocolsBase.FrozenArbitrary, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def package(self) -> str:
            """Owning FLEXT package."""
            ...

        @property
        def name(self) -> t.NonEmptyStr:
            """Enum class name."""
            ...

        @property
        def tier(self) -> str:
            """Declaring facade tier letter."""
            ...

        @property
        def file_path(self) -> Path:
            """Declaring source file."""
            ...

        @property
        def line(self) -> t.PositiveInt:
            """Declaration line."""
            ...

        @property
        def generated(self) -> bool:
            """Whether the declaration is generated."""
            ...

    @runtime_checkable
    class PydanticLiteralCensus(FlextInfraProtocolsBase.FrozenArbitrary, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def package(self) -> str:
            """Owning FLEXT package."""
            ...

        @property
        def owner(self) -> str:
            """Nearest declaring owner."""
            ...

        @property
        def values(self) -> tuple[str, ...]:
            """Literal member values."""
            ...

        @property
        def kind(self) -> c.Infra.PydanticLiteralKind:
            """Full-domain, subset or discriminator."""
            ...

        @property
        def file_path(self) -> Path:
            """Declaring source file."""
            ...

        @property
        def line(self) -> t.PositiveInt:
            """Declaration line."""
            ...

        @property
        def generated(self) -> bool:
            """Whether the declaration is generated."""
            ...

    @runtime_checkable
    class PydanticRebuildCensus(FlextInfraProtocolsBase.FrozenArbitrary, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def package(self) -> str:
            """Owning FLEXT package."""
            ...

        @property
        def file_path(self) -> Path:
            """Declaring source file."""
            ...

        @property
        def line(self) -> t.PositiveInt:
            """Call line."""
            ...

        @property
        def generated(self) -> bool:
            """Whether the declaration is generated."""
            ...

    @runtime_checkable
    class PydanticFieldCensus(FlextInfraProtocolsBase.FrozenArbitrary, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def package(self) -> str:
            """Owning FLEXT package."""
            ...

        @property
        def owner(self) -> str:
            """Declaring class name."""
            ...

        @property
        def name(self) -> str:
            """Field name."""
            ...

        @property
        def annotation(self) -> str:
            """Annotation text."""
            ...

        @property
        def described(self) -> bool:
            """Whether the metadata declares a description."""
            ...

        @property
        def file_path(self) -> Path:
            """Declaring source file."""
            ...

        @property
        def line(self) -> t.PositiveInt:
            """Declaration line."""
            ...

        @property
        def generated(self) -> bool:
            """Whether the declaration is generated."""
            ...

    @runtime_checkable
    class PydanticParityCensus(FlextInfraProtocolsBase.FrozenArbitrary, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def package(self) -> str:
            """Owning FLEXT package."""
            ...

        @property
        def kind(self) -> str:
            """missing-protocol or projection-drift."""
            ...

        @property
        def model(self) -> str:
            """Model class name."""
            ...

        @property
        def protocol(self) -> str:
            """Projected protocol name."""
            ...

        @property
        def file_path(self) -> Path:
            """Projection file."""
            ...

        @property
        def line(self) -> t.PositiveInt:
            """Observation line."""
            ...

        @property
        def detail(self) -> str:
            """Divergence detail."""
            ...

    @runtime_checkable
    class PydanticDuplicateModelCensus(
        FlextInfraProtocolsBase.FrozenArbitrary, Protocol
    ):
        """Structural data contract projected from the owning model."""

        @property
        def fingerprint(self) -> t.NonEmptyStr:
            """Payload digest."""
            ...

        @property
        def models(self) -> tuple[str, ...]:
            """Duplicate model identities."""
            ...

    @runtime_checkable
    class PydanticCensus(FlextInfraProtocolsBase.FrozenArbitrary, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def models(self) -> tuple[FlextInfraProtocolsCensus.PydanticModelCensus, ...]:
            """Concrete model inventory."""
            ...

        @property
        def enums(self) -> tuple[FlextInfraProtocolsCensus.PydanticEnumCensus, ...]:
            """Closed-domain enum inventory."""
            ...

        @property
        def literals(
            self,
        ) -> tuple[FlextInfraProtocolsCensus.PydanticLiteralCensus, ...]:
            """Literal annotation inventory."""
            ...

        @property
        def parity(self) -> tuple[FlextInfraProtocolsCensus.PydanticParityCensus, ...]:
            """Model-to-protocol divergence rows."""
            ...

        @property
        def duplicate_models(
            self,
        ) -> tuple[FlextInfraProtocolsCensus.PydanticDuplicateModelCensus, ...]:
            """Exact duplicate declaration payloads."""
            ...

        @property
        def rebuilds(
            self,
        ) -> tuple[FlextInfraProtocolsCensus.PydanticRebuildCensus, ...]:
            """Banned model_rebuild calls."""
            ...

        @property
        def fields(self) -> tuple[FlextInfraProtocolsCensus.PydanticFieldCensus, ...]:
            """Annotated field inventory."""
            ...

    @runtime_checkable
    class CensusFixPlan(FlextInfraProtocolsBase.FrozenArbitrary, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def alias(self) -> tuple[FlextInfraProtocolsCensus.AliasCensus, ...]:
            """Fixable alias rows."""
            ...

        @property
        def duplicate(self) -> tuple[FlextInfraProtocolsCensus.DuplicateCensus, ...]:
            """Fixable duplicate rows."""
            ...

        @property
        def shortest_form(
            self,
        ) -> tuple[FlextInfraProtocolsCensus.ShortestFormCensus, ...]:
            """Fixable shortest-form rows."""
            ...

        @property
        def commands(self) -> tuple[str, ...]:
            """Canonical cure commands per owner."""
            ...

        @property
        def expected_rescan(self) -> t.NonNegativeInt:
            """Rows expected to disappear after cure."""
            ...

    @runtime_checkable
    class DuplicateDefinition(FlextInfraProtocolsBase.FrozenArbitrary, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def item(self) -> FlextInfraProtocolsCensus.Object:
            """Canonical census object."""
            ...

        @property
        def path(self) -> Path:
            """Definition source path."""
            ...

        @property
        def source(self) -> str:
            """Captured module source."""
            ...

        @property
        def statement(self) -> FlextInfraProtocolsRope.LogicalStatement | None:
            """Original Rope definition region."""
            ...

        @property
        def body(self) -> str:
            """Definition source span."""
            ...

        @property
        def consumers(self) -> int:
            """Proven consumer count."""
            ...

        @property
        def layer(self) -> int:
            """Discovered project layer."""
            ...

    @runtime_checkable
    class DuplicateCopyCure(FlextInfraProtocolsBase.FrozenArbitrary, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def definition(self) -> FlextInfraProtocolsCensus.DuplicateDefinition:
            """Verified duplicate definition."""
            ...

        @property
        def consumer_files(self) -> tuple[Path, ...]:
            """Consumers requiring import rebindings."""
            ...

        @property
        def in_module_uses(self) -> int:
            """References within the definition module."""
            ...

    @runtime_checkable
    class DuplicateGroupCure(FlextInfraProtocolsBase.FrozenArbitrary, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def owner(self) -> FlextInfraProtocolsCensus.DuplicateCopyCure:
            """Elected definition and its bindings."""
            ...

        @property
        def copies(self) -> tuple[FlextInfraProtocolsCensus.DuplicateCopyCure, ...]:
            """Copies with proven removal contracts."""
            ...

        @property
        def edits(
            self,
        ) -> tuple[FlextInfraProtocolsTransformers.SemanticMigrationEdit, ...]:
            """Complete proposed source edits."""
            ...

    @runtime_checkable
    class DuplicateDeletion(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def path(self) -> Path:
            """Copy source path."""
            ...

        @property
        def name(self) -> str:
            """Duplicate object name."""
            ...

        @property
        def line(self) -> int:
            """Copy definition line."""
            ...

        @property
        def project(self) -> str:
            """Discovered project identity."""
            ...

    @runtime_checkable
    class DuplicateGroup(FlextInfraProtocolsBase.FrozenArbitrary, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def name(self) -> t.NonEmptyStr:
            """Shared object name across projects."""
            ...

        @property
        def kind(self) -> str:
            """Object kind."""
            ...

        @property
        def definitions(self) -> Sequence[FlextInfraProtocolsCensus.Object]:
            """All definitions of this object."""
            ...

        @property
        def canonical(self) -> str:
            """Most-upstream project (canonical source)."""
            ...

        @property
        def value_identical(self) -> bool:
            """Whether all definitions have identical values."""
            ...

        @property
        def semantic_candidate(self) -> bool:
            """Structural member projected from the owning model.

            Diagnostic Pydantic declarations sharing native structure across names
            or holders; automatic cure requires independent identity and complete
            consumer proof.
            """
            ...

    @runtime_checkable
    class DuplicateCureEdit(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def file_path(self) -> Path:
            """File the cure edit touches."""
            ...

        @property
        def line(self) -> t.PositiveInt:
            """One-based definition or import line of the edit."""
            ...

        @property
        def action(self) -> t.NonEmptyStr:
            """Cure action: keep-owner, delete-copy, rebind-import or bind-owner."""
            ...

        @property
        def detail(self) -> t.NonEmptyStr:
            """Human-readable cure step for review."""
            ...

    @runtime_checkable
    class DuplicateCurePlan(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def name(self) -> t.NonEmptyStr:
            """Duplicated object name."""
            ...

        @property
        def kind(self) -> str:
            """Duplicated object kind."""
            ...

        @property
        def origin(self) -> t.NonEmptyStr:
            """Plan origin: census group or jscpd clone."""
            ...

        @property
        def reason(self) -> t.NonEmptyStr:
            """Why the engine did not auto-unify this duplicate."""
            ...

        @property
        def owner_file_path(self) -> Path:
            """Elected owner definition file."""
            ...

        @property
        def owner_line(self) -> t.PositiveInt:
            """Elected owner definition line."""
            ...

        @property
        def owner_project(self) -> str:
            """Project of the elected owner."""
            ...

        @property
        def edits(self) -> tuple[FlextInfraProtocolsCensus.DuplicateCureEdit, ...]:
            """Proposed manual edits, owner first."""
            ...

    @runtime_checkable
    class DuplicateCureOutcome(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def edits(
            self,
        ) -> tuple[FlextInfraProtocolsTransformers.SemanticMigrationEdit, ...]:
            """Applied source rewrites."""
            ...

        @property
        def plans(self) -> tuple[FlextInfraProtocolsCensus.DuplicateCurePlan, ...]:
            """Manual assisted-cure plans for structural duplicates."""
            ...

        @property
        def files_changed(self) -> t.NonNegativeInt:
            """Files the applied cure rewrote."""
            ...

        @property
        def copies_removed(self) -> t.NonNegativeInt:
            """Duplicate definitions the applied cure deleted."""
            ...

        @property
        def bindings_rewired(self) -> t.NonNegativeInt:
            """Consumer imports the applied cure rebound."""
            ...

    @runtime_checkable
    class ProjectReport(FlextInfraProtocolsBase.FrozenArbitrary, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def project(self) -> t.NonEmptyStr:
            """Project name."""
            ...

        @property
        def objects(self) -> tuple[FlextInfraProtocolsCensus.Object, ...]:
            """Objects discovered for this project."""
            ...

        @property
        def objects_total(self) -> t.NonNegativeInt:
            """Total objects discovered."""
            ...

        @property
        def objects_by_kind(self) -> t.IntMapping:
            """Object count per kind."""
            ...

        @property
        def violations(self) -> tuple[FlextInfraProtocolsCensus.Violation, ...]:
            """Detected violations."""
            ...

        @property
        def violations_total(self) -> t.NonNegativeInt:
            """Total violation count."""
            ...

        @property
        def unused_count(self) -> t.NonNegativeInt:
            """Objects with no non-definition references."""
            ...

        @property
        def removal_candidate_count(self) -> t.NonNegativeInt:
            """Objects eligible for aggressive removal review."""
            ...

        @property
        def removal_candidates(
            self,
        ) -> tuple[FlextInfraProtocolsCensus.RemovalCandidate, ...]:
            """Explicit aggressive-removal candidates for this project."""
            ...

    @runtime_checkable
    class WorkspaceReport(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def protocol_placement(
            self,
        ) -> FlextInfraProtocolsCensus.ProtocolPlacementCensus:
            """Protocol origins and placements inventoried before migration."""
            ...

        constant_consumer_files: t.NonNegativeInt
        constant_consumer_bindings: t.NonNegativeInt
        duplicate_cure_files: t.NonNegativeInt
        duplicate_cure_copies: t.NonNegativeInt
        duplicate_cure_bindings: t.NonNegativeInt

        @property
        def projects(self) -> tuple[FlextInfraProtocolsCensus.ProjectReport, ...]:
            """Per-project reports."""
            ...

        total_objects: t.NonNegativeInt
        total_violations: t.NonNegativeInt

        @property
        def duplicates(self) -> tuple[FlextInfraProtocolsCensus.DuplicateGroup, ...]:
            """Cross-project duplicate groups."""
            ...

        @property
        def duplicate_cure_plans(
            self,
        ) -> tuple[FlextInfraProtocolsCensus.DuplicateCurePlan, ...]:
            """Manual assisted-cure plans for structural duplicates."""
            ...

        unused_count: t.NonNegativeInt
        removal_candidate_count: t.NonNegativeInt

        @property
        def removal_candidates(
            self,
        ) -> tuple[FlextInfraProtocolsCensus.RemovalCandidate, ...]:
            """Explicit aggressive-removal candidates across workspace."""
            ...

        @property
        def alias_census(self) -> tuple[FlextInfraProtocolsCensus.AliasCensus, ...]:
            """Compatibility aliases with canonical target and users."""
            ...

        @property
        def duplicate_census(
            self,
        ) -> tuple[FlextInfraProtocolsCensus.DuplicateCensus, ...]:
            """Duplicate declarations with elected canonical owner."""
            ...

        @property
        def shortest_form_census(
            self,
        ) -> tuple[FlextInfraProtocolsCensus.ShortestFormCensus, ...]:
            """Declarations or uses longer than their canonical form."""
            ...

        @property
        def pydantic_census(self) -> FlextInfraProtocolsCensus.PydanticCensus:
            """Pydantic domain classification and parity."""
            ...

        @property
        def census_fix_plan(self) -> FlextInfraProtocolsCensus.CensusFixPlan:
            """Typed extermination plan over this report's rows."""
            ...

        scan_duration_seconds: float
        parse_errors: t.NonNegativeInt


__all__: list[str] = [
    "FlextInfraProtocolsCensus",
]
