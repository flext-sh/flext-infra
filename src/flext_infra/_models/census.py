"""Unified census pipeline models — accessed via m.Infra.Census.*.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import (
    Mapping,
    MutableMapping,
    MutableSequence,
    MutableSet,
    Sequence,
)
from pathlib import Path
from typing import Annotated, ClassVar

from flext_core import m

from flext_infra import c, t
from flext_infra._models import (
    FlextInfraModelsBase,
    FlextInfraModelsMixins,
    FlextInfraModelsRope,
    FlextInfraModelsTransformers,
)
from flext_infra._models._codegen import FlextInfraModelsCodegenTransaction


class FlextInfraModelsCensus:
    """Unified census pipeline models scoped under m.Infra.Census.*."""

    """Namespace for unified census pipeline data contracts."""

    class ProtocolContractPlacement(FlextInfraModelsBase.FrozenArbitrary):
        """Portable native origin and destination of one structural contract."""

        source_module: str = m.Field(description="Authenticated source module identity")
        source_class: str = m.Field(description="Full nested declaring class identity")
        source_path: Path = m.Field(description="Repository-relative source path")
        line: int = m.Field(ge=1, description="Native declaration line")
        category: c.Infra.ProtocolOrigin = m.Field(
            description="Origin classification proven before any source movement"
        )
        destination_module: str = m.Field(
            description="Canonical destination module identity"
        )
        destination_class: str = m.Field(
            description="Full nested destination class identity"
        )
        destination_path: Path = m.Field(
            description="Repository-relative destination path"
        )
        public_routes: tuple[str, ...] = m.Field(
            default=(), description="Public facade routes retained by composition"
        )
        evidence: tuple[str, ...] = m.Field(
            default=(), description="Native origin and consumer observations"
        )
        dependencies: tuple[str, ...] = m.Field(
            default=(), description="Native protocol dependencies of this contract"
        )

    class ProtocolPlacementCensus(FlextInfraModelsBase.FrozenArbitrary):
        """Complete protocol inventory, with unresolved origins kept explicit."""

        contracts: tuple[FlextInfraModelsCensus.ProtocolContractPlacement, ...] = (
            m.Field(
                default=(),
                description="Every discovered structural contract and its placement",
            )
        )
        findings: tuple[str, ...] = m.Field(
            default=(), description="Origin facts requiring resolution"
        )

    class ProtocolOrganizationPlan(m.ArbitraryTypesModel):
        """One censused placement cohort and the source epoch native moves consumed."""

        census: FlextInfraModelsCensus.ProtocolPlacementCensus = m.Field(
            description=(
                "The admitted coherent placements, excluding unrelated "
                "unresolved origins"
            )
        )
        files: tuple[FlextInfraModelsCodegenTransaction.CodegenFilePlan, ...] = m.Field(
            default=(), description="Native movement and dependent source effects"
        )
        pre_move_sources: Mapping[Path, str] = m.Field(
            description=(
                "Authenticated before epoch including empty destination scaffolds"
            )
        )
        findings: tuple[str, ...] = m.Field(
            default=(),
            description="Unresolved census facts kept outside admitted move cohorts",
        )

    class ReferenceSite(
        FlextInfraModelsMixins.AbsoluteFilePathTextMixin,
        FlextInfraModelsMixins.RequiredNonNegativeLineMixin,
        FlextInfraModelsBase.FrozenArbitrary,
    ):
        """Single reference site supporting a census classification."""

        surface: Annotated[
            str,
            m.Field(description="Reference surface (src/tests/examples/scripts)"),
        ] = c.Infra.DEFAULT_SRC_DIR
        offset: Annotated[
            t.NonNegativeInt | None,
            m.Field(description="Rope character offset for exact occurrence evidence"),
        ] = None

    class Object(
        FlextInfraModelsMixins.AbsoluteFilePathTextMixin,
        FlextInfraModelsMixins.RequiredNonNegativeLineMixin,
        FlextInfraModelsMixins.ProjectNameMixin,
        FlextInfraModelsMixins.NestedClassPathMixin,
        FlextInfraModelsBase.FrozenArbitrary,
    ):
        """Single discovered Python object with tier and classification metadata."""

        name: Annotated[t.NonEmptyStr, m.Field(description="Object identifier")]
        kind: Annotated[
            str,
            m.Field(
                description="Object kind (class/function/method/constant/local/...)",
            ),
        ]
        module_name: Annotated[
            str,
            m.Field(description="Fully-qualified module name for the object"),
        ] = ""
        scope_path: Annotated[
            str,
            m.Field(description="Canonical owner/scope path for the object"),
        ] = ""
        actual_tier: Annotated[
            str,
            m.Field(description="Tier derived from file location"),
        ] = ""
        expected_tier: Annotated[
            str,
            m.Field(description="Tier determined by classifier"),
        ] = ""
        is_facade_member: Annotated[
            bool,
            m.Field(description="Whether object is exposed via facade FLEXT"),
        ] = False
        references_count: Annotated[
            t.NonNegativeInt,
            m.Field(description="Number of references excluding the definition site"),
        ] = 0
        runtime_references_count: Annotated[
            t.NonNegativeInt,
            m.Field(description="Number of references from runtime/source modules"),
        ] = 0
        script_references_count: Annotated[
            t.NonNegativeInt,
            m.Field(description="Number of references from script modules"),
        ] = 0
        runtime_reference_sites: tuple[
            FlextInfraModelsCensus.ReferenceSite,
            ...,
        ] = m.Field(default_factory=tuple, description="Runtime/source reference sites")
        script_reference_sites: tuple[
            FlextInfraModelsCensus.ReferenceSite,
            ...,
        ] = m.Field(default_factory=tuple, description="Script reference sites")
        all_reference_sites: tuple[
            FlextInfraModelsCensus.ReferenceSite,
            ...,
        ] = m.Field(
            default_factory=tuple,
            description=(
                "Qualified indexed occurrences on all surfaces, "
                "including reexports; "
                "not reachability"
            ),
        )
        reference_evidence_collected: Annotated[
            bool,
            m.Field(
                description="Whether the indexed Rope occurrence search was performed",
            ),
        ] = False
        fingerprint: Annotated[
            str,
            m.Field(description="Normalized Rope-derived semantic fingerprint"),
        ] = ""
        payload_fingerprint: Annotated[
            str,
            m.Field(
                description=(
                    "Diagnostic native Pydantic declaration fingerprint, retaining "
                    "bases, fields, literal defaults, configuration, generics and "
                    "validation/serialization code; never an equivalence proof"
                ),
            ),
        ] = ""

    class RemovalPreviewOptions(FlextInfraModelsBase.FrozenArbitrary):
        """Gate selection and source cache shared by one removal preview batch."""

        gates: Annotated[
            Sequence[str],
            m.Field(description="Configured dry-run gate names the preview runs"),
        ]
        source_cache: Annotated[
            MutableMapping[Path, str] | None,
            m.Field(description="Live source cache reused across candidates"),
        ] = None

    class RemovalCandidate(
        FlextInfraModelsMixins.AbsoluteFilePathTextMixin,
        FlextInfraModelsMixins.RequiredNonNegativeLineMixin,
        FlextInfraModelsMixins.ProjectNameMixin,
        FlextInfraModelsBase.FrozenArbitrary,
    ):
        """Explicit aggressive-removal candidate derived from census results."""

        object_name: Annotated[
            t.NonEmptyStr,
            m.Field(description="Candidate object name"),
        ]
        object_kind: Annotated[str, m.Field(description="Candidate object kind")]
        scope_path: Annotated[
            str,
            m.Field(description="Canonical owner/scope path for the candidate"),
        ] = ""
        reason: Annotated[str, m.Field(description="Candidate reason (unused)")]
        suggested_action: Annotated[
            str,
            m.Field(description="Suggested removal action for this candidate"),
        ]
        runtime_reference_sites: tuple[
            FlextInfraModelsCensus.ReferenceSite,
            ...,
        ] = m.Field(
            default_factory=tuple,
            description="Runtime/source references blocking full deletion",
        )
        script_reference_sites: tuple[
            FlextInfraModelsCensus.ReferenceSite,
            ...,
        ] = m.Field(
            default_factory=tuple,
            description="Script references supporting this candidate",
        )

    class Violation(
        FlextInfraModelsMixins.ProjectNameMixin, FlextInfraModelsBase.FrozenArbitrary
    ):
        """One census analysis finding over the object inventory."""

        object_name: Annotated[
            t.NonEmptyStr,
            m.Field(description="Name of the violating object"),
        ]
        object_kind: Annotated[
            str,
            m.Field(description="Object kind (constant/type/protocol/model/utility)"),
        ]
        kind: Annotated[
            str,
            m.Field(description="Analysis kind (duplicate/unused/wrong_tier)"),
        ]
        severity: Annotated[str, m.Field(description="Severity level")] = (
            c.Infra.GateSeverity.WARNING.value
        )
        file_path: Annotated[str, m.Field(description="File containing violation")]
        line: Annotated[t.NonNegativeInt, m.Field(description="Line number")] = 0
        description: Annotated[
            str,
            m.Field(description="Human-readable violation description"),
        ] = ""

    class ScanConfig(FlextInfraModelsBase.FrozenArbitrary):
        """Resolved per-collect scan configuration shared across modules."""

        kind_names: Annotated[
            Sequence[str] | None,
            m.Field(description="Symbol-kind filters"),
        ]
        rule_names: Annotated[
            Sequence[str] | None,
            m.Field(description="Violation-rule filters"),
        ]
        selected_families: Annotated[
            frozenset[str],
            m.Field(description="Resolved namespace families"),
        ]
        selected_kinds: Annotated[
            frozenset[str] | None,
            m.Field(description="Precomputed kind set"),
        ]
        selected_rules: Annotated[
            frozenset[str] | None,
            m.Field(description="Precomputed rule set"),
        ]
        include_object_references: Annotated[
            bool,
            m.Field(description="Whether to resolve object references"),
        ]
        include_local_scopes: Annotated[
            bool,
            m.Field(description="Whether to include local/nested scopes"),
        ]

    class ScanFindings(m.ArbitraryTypesModel):
        """Per-project census findings accumulated across the scanned modules.

        The collector shares these accumulators with every module scan and
        then assembles the workspace report from them.
        """

        model_config: ClassVar[t.ConfigDict] = m.ConfigDict(frozen=True)

        project_objects: Annotated[
            MutableMapping[
                str,
                MutableSequence[FlextInfraModelsCensus.Object],
            ],
            m.Field(description="Object inventory accumulated per project"),
        ]
        report_projects: Annotated[
            MutableSet[str],
            m.Field(description="Projects whose modules produced a census outcome"),
        ]

    class AliasCensus(FlextInfraModelsBase.FrozenArbitrary):
        """One compatibility alias with its canonical target and users."""

        name: Annotated[t.NonEmptyStr, m.Field(description="Alias declaration name")]
        canonical: Annotated[str, m.Field(description="Canonical target name")] = ""
        owner_module: Annotated[
            str, m.Field(description="Module owning the alias declaration")
        ] = ""
        kind: Annotated[
            str,
            m.Field(description="Alias kind (assignment/import-alias/all-entry)"),
        ]
        users: tuple[
            FlextInfraModelsCensus.ReferenceSite,
            ...,
        ] = m.Field(default_factory=tuple, description="Reference sites using alias")
        fixable: Annotated[
            bool, m.Field(description="Whether the existing cutover can cure it")
        ] = False
        reason: Annotated[
            str, m.Field(description="Why the row is review-only, when it is")
        ] = ""
        cure: Annotated[str, m.Field(description="Canonical cure owner or command")] = (
            "ban-compat-alias"
        )

    class DuplicateCensus(FlextInfraModelsBase.FrozenArbitrary):
        """One duplicate declaration group with elected canonical owner."""

        name: Annotated[
            t.NonEmptyStr, m.Field(description="Duplicate declaration name")
        ]
        kind: Annotated[str, m.Field(description="Duplicate object kind")]
        canonical_owner: Annotated[
            str, m.Field(description="Elected canonical owner module")
        ] = ""
        modules: tuple[str, ...] = m.Field(
            default_factory=tuple, description="Modules declaring the name"
        )
        payload_fingerprint: Annotated[
            str, m.Field(description="Diagnostic declaration fingerprint")
        ] = ""
        users: tuple[
            FlextInfraModelsCensus.ReferenceSite,
            ...,
        ] = m.Field(default_factory=tuple, description="Reference sites using copies")
        fixable: Annotated[
            bool, m.Field(description="Whether the duplicate cure can apply it")
        ] = False
        reason: Annotated[
            str, m.Field(description="Why the row is review-only, when it is")
        ] = ""
        cure: Annotated[str, m.Field(description="Canonical cure owner or command")] = (
            "duplicate-apply"
        )

    class ShortestFormCensus(FlextInfraModelsBase.FrozenArbitrary):
        """One declaration or use that is longer than its canonical form."""

        target: Annotated[t.NonEmptyStr, m.Field(description="Declaration or use")]
        current_form: Annotated[str, m.Field(description="Current longer form")] = ""
        canonical_form: Annotated[
            str, m.Field(description="Canonical shortest form")
        ] = ""
        kind: Annotated[
            str,
            m.Field(description="Shortest-form kind (wrapper/ceremony/all-entry)"),
        ]
        users: tuple[
            FlextInfraModelsCensus.ReferenceSite,
            ...,
        ] = m.Field(default_factory=tuple, description="Reference sites using form")
        file_path: Annotated[
            Path | None,
            m.Field(description="Declaring source file, when the row names one"),
        ] = None
        line: Annotated[
            t.NonNegativeInt,
            m.Field(description="Declaration line, zero when unknown"),
        ] = 0
        fixable: Annotated[
            bool, m.Field(description="Whether the existing owner can cure it")
        ] = False
        reason: Annotated[
            str, m.Field(description="Why the row is review-only, when it is")
        ] = ""
        cure: Annotated[str, m.Field(description="Canonical cure owner or command")] = (
            "manual-review"
        )

    class PydanticModelCensus(FlextInfraModelsBase.FrozenArbitrary):
        """One concrete Pydantic model and the base it declares."""

        package: Annotated[str, m.Field(description="Owning FLEXT package")] = ""
        name: Annotated[t.NonEmptyStr, m.Field(description="Model class name")]
        file_path: Annotated[Path, m.Field(description="Declaring source file")]
        line: Annotated[t.PositiveInt, m.Field(description="Declaration line")]
        base: Annotated[str, m.Field(description="Resolved declared base")] = ""
        preset: Annotated[str, m.Field(description="Resolved preset name")] = ""
        raw: Annotated[
            bool, m.Field(description="Whether the base is raw pydantic.BaseModel")
        ] = False
        generated: Annotated[
            bool, m.Field(description="Whether the declaration is generated")
        ] = False

    class PydanticEnumCensus(FlextInfraModelsBase.FrozenArbitrary):
        """One closed-domain ``StrEnum`` with its facade tier."""

        package: Annotated[str, m.Field(description="Owning FLEXT package")] = ""
        name: Annotated[t.NonEmptyStr, m.Field(description="Enum class name")]
        tier: Annotated[str, m.Field(description="Declaring facade tier letter")] = ""
        file_path: Annotated[Path, m.Field(description="Declaring source file")]
        line: Annotated[t.PositiveInt, m.Field(description="Declaration line")]
        generated: Annotated[
            bool, m.Field(description="Whether the declaration is generated")
        ] = False

    class PydanticLiteralCensus(FlextInfraModelsBase.FrozenArbitrary):
        """One ``Literal`` annotation and its domain classification."""

        package: Annotated[str, m.Field(description="Owning FLEXT package")] = ""
        owner: Annotated[str, m.Field(description="Nearest declaring owner")] = ""
        values: tuple[str, ...] = m.Field(
            default_factory=tuple, description="Literal member values"
        )
        kind: Annotated[
            c.Infra.PydanticLiteralKind,
            m.Field(description="Full-domain, subset or discriminator"),
        ]
        file_path: Annotated[Path, m.Field(description="Declaring source file")]
        line: Annotated[t.PositiveInt, m.Field(description="Declaration line")]
        generated: Annotated[
            bool, m.Field(description="Whether the declaration is generated")
        ] = False

    class PydanticRebuildCensus(FlextInfraModelsBase.FrozenArbitrary):
        """One ``model_rebuild`` call: a declaration defect, banned outright."""

        package: Annotated[str, m.Field(description="Owning FLEXT package")] = ""
        file_path: Annotated[Path, m.Field(description="Declaring source file")]
        line: Annotated[t.PositiveInt, m.Field(description="Call line")]
        generated: Annotated[
            bool, m.Field(description="Whether the declaration is generated")
        ] = False

    class PydanticFieldCensus(FlextInfraModelsBase.FrozenArbitrary):
        """One annotated model field and its metadata coverage."""

        package: Annotated[str, m.Field(description="Owning FLEXT package")] = ""
        owner: Annotated[str, m.Field(description="Declaring class name")] = ""
        name: Annotated[str, m.Field(description="Field name")] = ""
        annotation: Annotated[str, m.Field(description="Annotation text")] = ""
        described: Annotated[
            bool, m.Field(description="Whether the metadata declares a description")
        ] = False
        file_path: Annotated[Path, m.Field(description="Declaring source file")]
        line: Annotated[t.PositiveInt, m.Field(description="Declaration line")] = 1
        generated: Annotated[
            bool, m.Field(description="Whether the declaration is generated")
        ] = False

    class PydanticParityCensus(FlextInfraModelsBase.FrozenArbitrary):
        """One divergence between a model and its projected protocol."""

        package: Annotated[str, m.Field(description="Owning FLEXT package")] = ""
        kind: Annotated[
            str, m.Field(description="missing-protocol or projection-drift")
        ]
        model: Annotated[str, m.Field(description="Model class name")] = ""
        protocol: Annotated[str, m.Field(description="Projected protocol name")] = ""
        file_path: Annotated[Path, m.Field(description="Projection file")]
        line: Annotated[t.PositiveInt, m.Field(description="Observation line")]
        detail: Annotated[str, m.Field(description="Divergence detail")] = ""

    class PydanticDuplicateModelCensus(FlextInfraModelsBase.FrozenArbitrary):
        """Models whose exact declaration payload is identical."""

        fingerprint: Annotated[t.NonEmptyStr, m.Field(description="Payload digest")]
        models: tuple[str, ...] = m.Field(
            default_factory=tuple, description="Duplicate model identities"
        )

    class PydanticCensus(FlextInfraModelsBase.FrozenArbitrary):
        """Typed Pydantic domain census mounted on the workspace report."""

        models: tuple[
            FlextInfraModelsCensus.PydanticModelCensus,
            ...,
        ] = m.Field(default_factory=tuple, description="Concrete model inventory")
        enums: tuple[
            FlextInfraModelsCensus.PydanticEnumCensus,
            ...,
        ] = m.Field(default_factory=tuple, description="Closed-domain enum inventory")
        literals: tuple[
            FlextInfraModelsCensus.PydanticLiteralCensus,
            ...,
        ] = m.Field(default_factory=tuple, description="Literal annotation inventory")
        parity: tuple[
            FlextInfraModelsCensus.PydanticParityCensus,
            ...,
        ] = m.Field(
            default_factory=tuple, description="Model-to-protocol divergence rows"
        )
        duplicate_models: tuple[
            FlextInfraModelsCensus.PydanticDuplicateModelCensus,
            ...,
        ] = m.Field(
            default_factory=tuple, description="Exact duplicate declaration payloads"
        )
        rebuilds: tuple[
            FlextInfraModelsCensus.PydanticRebuildCensus,
            ...,
        ] = m.Field(default_factory=tuple, description="Banned model_rebuild calls")
        fields: tuple[
            FlextInfraModelsCensus.PydanticFieldCensus,
            ...,
        ] = m.Field(default_factory=tuple, description="Annotated field inventory")

    class CensusFixPlan(FlextInfraModelsBase.FrozenArbitrary):
        """Typed extermination plan over the census rows."""

        alias: tuple[
            FlextInfraModelsCensus.AliasCensus,
            ...,
        ] = m.Field(default_factory=tuple, description="Fixable alias rows")
        duplicate: tuple[
            FlextInfraModelsCensus.DuplicateCensus,
            ...,
        ] = m.Field(default_factory=tuple, description="Fixable duplicate rows")
        shortest_form: tuple[
            FlextInfraModelsCensus.ShortestFormCensus,
            ...,
        ] = m.Field(default_factory=tuple, description="Fixable shortest-form rows")
        commands: tuple[str, ...] = m.Field(
            default_factory=tuple, description="Canonical cure commands per owner"
        )
        expected_rescan: Annotated[
            t.NonNegativeInt,
            m.Field(description="Rows expected to disappear after cure"),
        ] = 0

    class DuplicateDefinition(FlextInfraModelsBase.FrozenArbitrary):
        """One verified duplicate definition and its Rope-owned source region."""

        item: Annotated[
            FlextInfraModelsCensus.Object,
            m.Field(description="Canonical census object"),
        ]
        path: Annotated[Path, m.Field(description="Definition source path")]
        source: Annotated[str, m.Field(description="Captured module source")]
        statement: Annotated[
            FlextInfraModelsRope.LogicalStatement | None,
            m.Field(description="Original Rope definition region"),
        ]
        body: Annotated[str, m.Field(description="Definition source span")]
        consumers: Annotated[int, m.Field(description="Proven consumer count")]
        layer: Annotated[int, m.Field(description="Discovered project layer")]

    class DuplicateCopyCure(FlextInfraModelsBase.FrozenArbitrary):
        """One duplicate removal and its proven consumer rebindings."""

        definition: Annotated[
            FlextInfraModelsCensus.DuplicateDefinition,
            m.Field(description="Verified duplicate definition"),
        ]
        consumer_files: Annotated[
            tuple[Path, ...],
            m.Field(description="Consumers requiring import rebindings"),
        ]
        in_module_uses: Annotated[
            int,
            m.Field(description="References within the definition module"),
        ]

    class DuplicateGroupCure(FlextInfraModelsBase.FrozenArbitrary):
        """One elected owner and the complete duplicate publication plan."""

        owner: Annotated[
            FlextInfraModelsCensus.DuplicateCopyCure,
            m.Field(description="Elected definition and its bindings"),
        ]
        copies: Annotated[
            tuple[
                FlextInfraModelsCensus.DuplicateCopyCure,
                ...,
            ],
            m.Field(description="Copies with proven removal contracts"),
        ]
        edits: Annotated[
            tuple[
                FlextInfraModelsTransformers.SemanticMigrationEdit,
                ...,
            ],
            m.Field(description="Complete proposed source edits"),
        ]

    class DuplicateDeletion(m.ContractModel):
        """One duplicate definition scheduled for removal."""

        model_config: ClassVar[t.ConfigDict] = m.ConfigDict(frozen=True)

        path: Annotated[Path, m.Field(description="Copy source path")]
        name: Annotated[str, m.Field(description="Duplicate object name")]
        line: Annotated[int, m.Field(description="Copy definition line")]
        project: Annotated[str, m.Field(description="Discovered project identity")]

    class DuplicateGroup(FlextInfraModelsBase.FrozenArbitrary):
        """Cross-project duplicate object cluster."""

        name: Annotated[
            t.NonEmptyStr,
            m.Field(description="Shared object name across projects"),
        ]
        kind: Annotated[str, m.Field(description="Object kind")]
        definitions: MutableSequence[FlextInfraModelsCensus.Object] = m.Field(
            description="All definitions of this object",
        )
        canonical: Annotated[
            str,
            m.Field(description="Most-upstream project (canonical source)"),
        ] = ""
        value_identical: Annotated[
            bool,
            m.Field(description="Whether all definitions have identical values"),
        ] = False
        semantic_candidate: Annotated[
            bool,
            m.Field(
                description=(
                    "Diagnostic Pydantic declarations sharing native structure "
                    "across names or holders; automatic cure requires independent "
                    "identity and complete consumer proof"
                ),
            ),
        ] = False

    class DuplicateCureEdit(m.ContractModel):
        """One proposed or applied source rewrite of a duplicate cure."""

        model_config: ClassVar[t.ConfigDict] = m.ConfigDict(frozen=True)

        file_path: Annotated[Path, m.Field(description="File the cure edit touches")]
        line: Annotated[
            t.PositiveInt,
            m.Field(description="One-based definition or import line of the edit"),
        ]
        action: Annotated[
            t.NonEmptyStr,
            m.Field(
                description=(
                    "Cure action: keep-owner, delete-copy, rebind-import or bind-owner"
                ),
            ),
        ]
        detail: Annotated[
            t.NonEmptyStr,
            m.Field(description="Human-readable cure step for review"),
        ]

    class DuplicateCurePlan(m.ContractModel):
        """Manual assisted-cure plan for one duplicate the engine never auto-writes.

        Structural clones and identity-proven groups outside the trivial
        contract are reported, never rewritten: the plan names the elected
        owner and every proposed edit so the cure stays reviewable.
        """

        model_config: ClassVar[t.ConfigDict] = m.ConfigDict(frozen=True)

        name: Annotated[t.NonEmptyStr, m.Field(description="Duplicated object name")]
        kind: Annotated[str, m.Field(description="Duplicated object kind")]
        origin: Annotated[
            t.NonEmptyStr,
            m.Field(description="Plan origin: census group or jscpd clone"),
        ]
        reason: Annotated[
            t.NonEmptyStr,
            m.Field(description="Why the engine did not auto-unify this duplicate"),
        ]
        owner_file_path: Annotated[
            Path,
            m.Field(description="Elected owner definition file"),
        ]
        owner_line: Annotated[
            t.PositiveInt,
            m.Field(description="Elected owner definition line"),
        ]
        owner_project: Annotated[
            str,
            m.Field(description="Project of the elected owner"),
        ] = ""
        edits: tuple[
            FlextInfraModelsCensus.DuplicateCureEdit,
            ...,
        ] = m.Field(
            default_factory=tuple,
            description="Proposed manual edits, owner first",
        )

    class DuplicateCureOutcome(m.ContractModel):
        """Planned and applied result of one duplicate-cure run.

        ``edits`` stays empty unless ``apply`` published through the journaled
        transaction; ``plans`` always carries every manual assisted-cure plan.
        """

        model_config: ClassVar[t.ConfigDict] = m.ConfigDict(frozen=True)

        edits: tuple[
            FlextInfraModelsTransformers.SemanticMigrationEdit,
            ...,
        ] = m.Field(default_factory=tuple, description="Applied source rewrites")
        plans: tuple[
            FlextInfraModelsCensus.DuplicateCurePlan,
            ...,
        ] = m.Field(
            default_factory=tuple,
            description="Manual assisted-cure plans for structural duplicates",
        )
        files_changed: Annotated[
            t.NonNegativeInt,
            m.Field(description="Files the applied cure rewrote"),
        ] = 0
        copies_removed: Annotated[
            t.NonNegativeInt,
            m.Field(description="Duplicate definitions the applied cure deleted"),
        ] = 0
        bindings_rewired: Annotated[
            t.NonNegativeInt,
            m.Field(description="Consumer imports the applied cure rebound"),
        ] = 0

    class ProjectReport(
        FlextInfraModelsMixins.ProjectNameMixin, FlextInfraModelsBase.FrozenArbitrary
    ):
        """Per-project census summary."""

        objects: tuple[
            FlextInfraModelsCensus.Object,
            ...,
        ] = m.Field(
            default_factory=tuple,
            description="Objects discovered for this project",
        )
        objects_total: Annotated[
            t.NonNegativeInt,
            m.Field(description="Total objects discovered"),
        ] = 0
        objects_by_kind: Annotated[
            t.IntMapping,
            m.Field(description="Object count per kind"),
        ]
        violations: tuple[
            FlextInfraModelsCensus.Violation,
            ...,
        ] = m.Field(
            default_factory=tuple,
            description="Detected violations",
        )
        violations_total: Annotated[
            t.NonNegativeInt,
            m.Field(description="Total violation count"),
        ] = 0
        unused_count: Annotated[
            t.NonNegativeInt,
            m.Field(description="Objects with no non-definition references"),
        ] = 0
        removal_candidate_count: Annotated[
            t.NonNegativeInt,
            m.Field(description="Objects eligible for aggressive removal review"),
        ] = 0
        removal_candidates: tuple[
            FlextInfraModelsCensus.RemovalCandidate,
            ...,
        ] = m.Field(
            default_factory=tuple,
            description="Explicit aggressive-removal candidates for this project",
        )

    class WorkspaceReport(m.ArbitraryTypesModel):
        """Workspace-wide census summary."""

        protocol_placement: FlextInfraModelsCensus.ProtocolPlacementCensus = m.Field(
            description="Protocol origins and placements inventoried before migration",
        )

        constant_consumer_files: Annotated[
            t.NonNegativeInt,
            m.Field(
                description=("Files with identity-proven constant consumer rewrites"),
            ),
        ] = 0
        constant_consumer_bindings: Annotated[
            t.NonNegativeInt,
            m.Field(
                description=(
                    "Imported bindings rewired to canonical constants facades"
                ),
            ),
        ] = 0
        duplicate_cure_files: Annotated[
            t.NonNegativeInt,
            m.Field(description="Files rewritten by the applied duplicate cure"),
        ] = 0
        duplicate_cure_copies: Annotated[
            t.NonNegativeInt,
            m.Field(description="Duplicate copies the applied duplicate cure deleted"),
        ] = 0
        duplicate_cure_bindings: Annotated[
            t.NonNegativeInt,
            m.Field(description="Consumer imports the applied duplicate cure rebound"),
        ] = 0
        projects: tuple[
            FlextInfraModelsCensus.ProjectReport,
            ...,
        ] = m.Field(
            default_factory=tuple,
            description="Per-project reports",
        )
        total_objects: Annotated[
            t.NonNegativeInt,
            m.Field(description="Total objects across workspace"),
        ] = 0
        total_violations: Annotated[
            t.NonNegativeInt,
            m.Field(description="Total violations across workspace"),
        ] = 0
        duplicates: tuple[
            FlextInfraModelsCensus.DuplicateGroup,
            ...,
        ] = m.Field(
            default_factory=tuple,
            description="Cross-project duplicate groups",
        )
        duplicate_cure_plans: tuple[
            FlextInfraModelsCensus.DuplicateCurePlan,
            ...,
        ] = m.Field(
            default_factory=tuple,
            description="Manual assisted-cure plans for structural duplicates",
        )
        unused_count: Annotated[
            t.NonNegativeInt,
            m.Field(description="Total unused objects"),
        ] = 0
        removal_candidate_count: Annotated[
            t.NonNegativeInt,
            m.Field(description="Total objects eligible for aggressive removal review"),
        ] = 0
        removal_candidates: tuple[
            FlextInfraModelsCensus.RemovalCandidate,
            ...,
        ] = m.Field(
            default_factory=tuple,
            description="Explicit aggressive-removal candidates across workspace",
        )
        alias_census: tuple[
            FlextInfraModelsCensus.AliasCensus,
            ...,
        ] = m.Field(
            default_factory=tuple,
            description="Compatibility aliases with canonical target and users",
        )
        duplicate_census: tuple[
            FlextInfraModelsCensus.DuplicateCensus,
            ...,
        ] = m.Field(
            default_factory=tuple,
            description="Duplicate declarations with elected canonical owner",
        )
        shortest_form_census: tuple[
            FlextInfraModelsCensus.ShortestFormCensus,
            ...,
        ] = m.Field(
            default_factory=tuple,
            description="Declarations or uses longer than their canonical form",
        )
        pydantic_census: Annotated[
            FlextInfraModelsCensus.PydanticCensus,
            m.Field(description="Pydantic domain classification and parity"),
        ]
        census_fix_plan: Annotated[
            FlextInfraModelsCensus.CensusFixPlan,
            m.Field(description="Typed extermination plan over this report's rows"),
        ]
        scan_duration_seconds: Annotated[
            float,
            m.Field(description="Wall-clock scan duration"),
        ] = 0.0
        parse_errors: Annotated[
            t.NonNegativeInt,
            m.Field(description="Files that failed to parse"),
        ] = 0


__all__: list[str] = ["FlextInfraModelsCensus"]
