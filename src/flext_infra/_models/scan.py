"""Domain models for the shared utilities subpackage.

Scan violation and result models used by infrastructure scanning utilities.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, MutableMapping, Sequence
from pathlib import Path
from types import MappingProxyType
from typing import Annotated, ClassVar, Literal, Self

from flext_cli import m

from flext_infra import c, p, t
from flext_infra._models import (
    FlextInfraModelsBase,
    FlextInfraModelsCodemod,
    FlextInfraModelsMixins,
)


class FlextInfraModelsScan:
    """Shared utility domain models for scanning and analysis."""

    class ModScanPublication(m.ContractModel):
        """Typed invocation metadata for the existing scan evidence publisher."""

        command: Annotated[
            c.Infra.ModScanCommand, m.Field(description="Actual native scan operation")
        ]
        scope: Annotated[
            Sequence[str], m.Field(description="Actual governed scan scope")
        ]
        relative_path: Annotated[
            Path, m.Field(description="Invocation evidence destination under root")
        ] = c.Infra.MOD_SCAN_REPORT_RELATIVE_PATH
        repositories: Annotated[
            Sequence[str], m.Field(description="Observed repository inventory")
        ] = ()
        rule_ids: Annotated[
            Sequence[str], m.Field(description="Actual elected rule inventory")
        ] = ()

    class ScanViolation(FlextInfraModelsMixins.PositiveLineMixin, m.ContractModel):
        """A single violation found during file scanning."""

        message: Annotated[
            str,
            m.Field(description="Human-readable violation description"),
        ]
        severity: Annotated[str, m.Field(description="Violation severity level")]
        rule_id: Annotated[
            str | None,
            m.Field(description="Optional rule identifier"),
        ] = None

    class ScanResult(m.ArbitraryTypesModel):
        """Result of scanning a single file."""

        file_path: Annotated[Path, m.Field(description="Path to the scanned file")]
        violations: Annotated[
            Sequence[FlextInfraModelsScan.ScanViolation],
            m.Field(description="Violations found in the file"),
        ] = m.Field(default_factory=tuple)
        detector_name: Annotated[
            str,
            m.Field(description="Name of the detector that produced this result"),
        ]

    class ModNativeRecord(m.ContractModel):
        """Exact range of one complete record in an authenticated native artifact."""

        offset: Annotated[
            int,
            m.Field(
                ge=0,
                strict=True,
                description="Record start byte in the native artifact",
            ),
        ]
        length: Annotated[
            int,
            m.Field(
                gt=0, strict=True, description="Complete native record byte length"
            ),
        ]
        sha256: Annotated[
            str,
            m.Field(
                pattern=r"^[0-9a-f]{64}$",
                strict=True,
                description="Digest of the complete native record bytes",
            ),
        ]

    class ModReplacementOffsets(m.ContractModel):
        """UTF-8 byte coordinates supplied by the ast-grep JSON contract."""

        start: Annotated[
            int,
            m.Field(ge=0, strict=True, description="Inclusive start byte"),
        ]
        end: Annotated[
            int,
            m.Field(ge=0, strict=True, description="Exclusive end byte"),
        ]

    class ModOccurrence(FlextInfraModelsBase.FrozenArbitrary):
        """Operational rule occurrence consumed by semantic planning and transport."""

        rule_file: Annotated[
            t.NonEmptyStr,
            m.Field(description="Rule document file producing the finding"),
        ]
        rule_id: Annotated[
            t.NonEmptyStr,
            m.Field(description="Exact ast-grep rule identifier"),
        ]
        repository: Annotated[
            t.NonEmptyStr,
            m.Field(description="Workspace repository owning the file"),
        ]
        catalog_digest: Annotated[
            str | None, m.Field(description="Authenticated native rule document digest")
        ] = None
        message: Annotated[
            str | None,
            m.Field(description="Rule catalog message for the finding, when declared"),
        ] = None
        module_absence: Annotated[
            bool,
            m.Field(
                description="Occurrence anchored by native module absence predicate"
            ),
        ] = False
        file: Annotated[Path, m.Field(description="Workspace-relative finding path")]
        source_owner: Annotated[
            Literal["authored", "generator"],
            m.Field(description="Writable authority for the finding source"),
        ] = "authored"
        source_state: Annotated[
            m.Cli.AtomicFileState | None,
            m.Field(
                exclude=True,
                description="Live source snapshot; evidence stores its input once",
            ),
        ] = None
        range: Annotated[
            t.JsonMapping,
            m.Field(description="Exact ast-grep source range payload"),
        ]
        text: Annotated[str, m.Field(description="Exact matched source text")]
        replacement: Annotated[
            str | None,
            m.Field(description="Exact replacement when the rule provides one"),
        ] = None
        actionable: Annotated[
            bool,
            m.Field(description="Whether applying the rule changes source bytes"),
        ]
        classification: Annotated[
            c.Infra.ModScanFindingClass,
            m.Field(description="Rule mutability and byte-change classification"),
        ]
        replacement_offsets: FlextInfraModelsScan.ModReplacementOffsets | None = (
            m.Field(
                default=None,
                description="Native byte span for the proposed replacement",
            )
        )

    class ModScanFinding(ModOccurrence):
        """Native occurrence carrying the complete authenticated record's identity."""

        severity: Literal["error", "warning", "info", "hint"] = m.Field(
            description="Severity supplied by the native rule result"
        )
        origin: Literal[
            c.Infra.ModFindingOrigin.NATIVE, c.Infra.ModFindingOrigin.OWNED_PATH
        ] = m.Field(
            default=c.Infra.ModFindingOrigin.NATIVE,
            description="Syntax scan or owned inventory admission",
        )
        native_record: FlextInfraModelsScan.ModNativeRecord = m.Field(
            description="Authenticated range and digest of the complete finding record"
        )
        native_receipt: Annotated[
            t.Port[p.Cli.AtomicFileReceipt] | None,
            m.Field(
                exclude=True, description="Shared native artifact; persisted by index"
            ),
        ] = None

    class ModScanSourceContext(m.ArbitraryTypesModel):
        """One scan's per-file authentication and ownership indexes."""

        project_source_roots: Annotated[
            Mapping[Path, Path] | None,
            m.Field(description="Physical scan roots for logical catalog projects"),
        ] = None
        inventory: Annotated[
            Mapping[
                Path,
                m.Cli.AtomicFileState | None,
            ],
            m.Field(
                description=(
                    "Exact sources captured before the native scan; a lexical "
                    "stub leaf is a path-only entry without content"
                )
            ),
        ]
        repository_roots: Annotated[
            tuple[Path, ...],
            m.Field(description="Governed roots in nearest-owner precedence"),
        ]
        authenticated: Annotated[
            MutableMapping[
                str,
                t.Port[
                    p.Result[
                        tuple[
                            Path,
                            m.Cli.AtomicFileState,
                        ]
                    ]
                ],
            ],
            m.Field(description="One authentication per file"),
        ] = m.Field(default_factory=dict)
        repositories: Annotated[
            MutableMapping[Path, str],
            m.Field(description="One ownership election per file"),
        ] = m.Field(default_factory=dict)
        runner: Annotated[
            t.Port[p.Cli.CommandRunner] | None,
            m.Field(
                description=(
                    "Command runner port of the native scanner; absent selects the "
                    "engine's default runner"
                )
            ),
        ] = None
        scan_batch_files: Annotated[
            int | None,
            m.Field(
                ge=1,
                description=(
                    "Targets per native scan batch; absent selects the configured "
                    "codegen batch size"
                ),
            ),
        ] = None
        parallel_share: Annotated[
            t.PositiveInt | None,
            m.Field(
                description=(
                    "Width the calling wave left to this scan (its worker share); "
                    "absent lets the scan use the whole execution budget"
                ),
            ),
        ] = None

    class ModScanFindingReference(ModScanFinding):
        """Serialized occurrence referencing the report's authenticated inventory."""

        source_path: Annotated[
            Path | None,
            m.Field(
                description="Authenticated source input, or absent on source drift"
            ),
        ]
        native_artifact: Annotated[
            int,
            m.Field(ge=0, strict=True, description="Complete native artifact index"),
        ]

    class ModScanCounts[FindingT: ModOccurrence](m.ArbitraryTypesModel):
        """Authenticated findings are the sole source of serialized scan counts."""

        model_config: ClassVar[t.ConfigDict] = m.ConfigDict(frozen=True)

        entries: Annotated[
            tuple[FindingT, ...],
            m.Field(description="Every validated ast-grep finding in stable order"),
        ]

        @m.computed_field
        @property
        def findings(self) -> t.NonNegativeInt:
            """Complete native occurrence count, including source drift."""
            return len(self.entries)

        @m.computed_field
        @property
        def actionable(self) -> t.NonNegativeInt:
            """Native occurrences whose admitted fix changes source bytes."""
            return sum(
                entry.classification == c.Infra.ModScanFindingClass.ACTIONABLE
                for entry in self.entries
            )

        @m.computed_field
        @property
        def detection_only(self) -> t.NonNegativeInt:
            """Native occurrences produced by rules without a fix."""
            return sum(
                entry.classification == c.Infra.ModScanFindingClass.DETECTION_ONLY
                for entry in self.entries
            )

        @m.computed_field
        @property
        def non_actionable_with_fix(self) -> t.NonNegativeInt:
            """Native occurrences whose declared fix leaves identical bytes."""
            return sum(
                entry.classification
                == c.Infra.ModScanFindingClass.NON_ACTIONABLE_WITH_FIX
                for entry in self.entries
            )

        @m.computed_field
        @property
        def deferred(self) -> t.NonNegativeInt:
            """Drifted native occurrences retained as evidence, never admitted edits."""
            return sum(
                entry.classification
                == c.Infra.ModScanFindingClass.DEFERRED_SOURCE_DRIFT
                for entry in self.entries
            )

    class ModOccurrenceReport[FindingT: ModOccurrence](ModScanCounts[FindingT]):
        """Operational occurrence inventory shared by planning and native scanning."""

        files: Annotated[
            frozenset[Path],
            m.Field(description="Files containing findings"),
        ]

    class ModScanReport(ModOccurrenceReport[ModScanFinding]):
        """Native scan inventory with complete atomically published output receipts."""

        repository_root: Path | None = m.Field(
            default=None, description="Repository elected by the original native scan"
        )
        source_files: tuple[Path, ...] | None = m.Field(
            default=None,
            description="Explicit original source selection, when supplied",
        )
        rule_plan: t.Port[p.Infra.CodemodRulePlan] | None = m.Field(
            default=None, description="Actual rule plan consumed by the native scan"
        )
        catalog_states: tuple[t.Port[p.Cli.AtomicFileState], ...] | None = m.Field(
            default=None, description="Original rule and configuration input snapshots"
        )
        native_artifacts: tuple[t.Port[p.Cli.AtomicFileReceipt], ...] = m.Field(
            description="Complete authenticated native output inventory"
        )
        native_failures: tuple[str, ...] = m.Field(
            default=(),
            description=(
                "Blocking failures of scanners that stopped early; entries then "
                "hold only the complete records those scanners had published"
            ),
        )

        @m.model_validator(mode="after")
        def _validate_native_records(self) -> Self:
            artifacts = {artifact.path: artifact for artifact in self.native_artifacts}
            if len(artifacts) != len(self.native_artifacts):
                msg = "native scan artifacts must have unique paths"
                raise ValueError(msg)
            for entry in self.entries:
                artifact = entry.native_receipt
                if artifact is None or artifacts.get(artifact.path) != artifact:
                    msg = "native scan finding lacks its declared artifact"
                    raise ValueError(msg)
                if (
                    artifact.size is None
                    or entry.native_record.offset + entry.native_record.length
                    > artifact.size
                ):
                    msg = "native scan finding escapes its declared artifact"
                    raise ValueError(msg)
            return self

    class ModModuleQuarantine(m.ContractModel):
        """One source module excluded from a mod run by its own planning failure."""

        path: Annotated[
            Path, m.Field(description="Absolute source module the failure names")
        ]
        cause: Annotated[
            str, m.Field(description="Original failure message of the planner")
        ]
        error_code: Annotated[
            str | None, m.Field(description="Original failure code, when declared")
        ] = None

    class ModQuarantineExclusion(m.ContractModel):
        """One phase's coherent change dropped whole for touching quarantine."""

        phase: Annotated[
            str, m.Field(description="Phase whose complete contribution was dropped")
        ]
        modules: Annotated[
            tuple[Path, ...],
            m.Field(description="Quarantined modules the dropped change touched"),
        ]
        paths: Annotated[
            tuple[Path, ...],
            m.Field(description="Every target of the dropped coherent change"),
        ]

    class ModPhaseAdvance(m.ArbitraryTypesModel):
        """Outcome of one joint mod iteration over the current source state."""

        report: Annotated[
            FlextInfraModelsScan.ModScanReport,
            m.Field(description="Scan of the post-iteration sources"),
        ]
        phase_states: Annotated[
            tuple[tuple[tuple[str, str], ...], ...],
            m.Field(description="Fingerprints the cross-phase cycle check observes"),
        ]
        drifted: Annotated[
            tuple[Path, ...],
            m.Field(description="Captured inputs another actor changed on disk"),
        ] = ()
        quarantined: Annotated[
            FlextInfraModelsScan.ModModuleQuarantine | None,
            m.Field(description="Module whose attributed failure voided the plan"),
        ] = None
        pending: Annotated[
            tuple[Path, ...],
            m.Field(description="Sources an unpublished candidate would write"),
        ] = ()

    class ModTextRule(FlextInfraModelsBase.FrozenArbitrary):
        """One declarative sed-by-list entry with its exact rewrite receipt."""

        rule_id: Annotated[
            t.NonEmptyStr,
            m.Field(description="Exact unique text-rule identifier"),
        ]
        description: Annotated[
            str,
            m.Field(description="Human-readable rewrite intent"),
        ] = ""
        include: Annotated[
            Sequence[str],
            m.Field(description="fnmatch globs a target path must match"),
        ] = ()
        exclude: Annotated[
            Sequence[str],
            m.Field(description="fnmatch globs a target path must not match"),
        ] = ()
        distributions: Annotated[
            Sequence[str],
            m.Field(
                description=(
                    "Declared project distributions selected "
                    "for this rule; empty selects all"
                ),
            ),
        ] = ()
        find: Annotated[
            t.NonEmptyStr,
            m.Field(description="Regex source pattern to locate"),
        ]
        replace: Annotated[
            str,
            m.Field(description="Expansion template replacing each match"),
        ] = ""
        flags: Annotated[
            Sequence[str],
            m.Field(description="Regex flag names from the SSOT map"),
        ] = ()
        capture_equals: Annotated[
            Mapping[str, str],
            m.Field(description="Named regex captures and their required exact values"),
        ] = m.Field(default_factory=lambda: MappingProxyType[str, str]({}))
        expected: Annotated[
            int | None,
            m.Field(
                ge=0,
                description="Exact finding count the rule must produce when set",
            ),
        ] = None
        render: Annotated[
            c.Infra.ModTextRender | None,
            m.Field(description="Declared renderer replacing each match instead"),
        ] = None

    class ModTextFinding(FlextInfraModelsBase.FrozenArbitrary):
        """One text-rule match with its computed replacement."""

        rule_id: Annotated[
            t.NonEmptyStr,
            m.Field(description="Exact text-rule identifier"),
        ]
        file: Annotated[Path, m.Field(description="Workspace-relative target path")]
        line: Annotated[t.NonNegativeInt, m.Field(description="One-based match line")]
        text: Annotated[str, m.Field(description="Exact matched source text")]
        replacement: Annotated[
            str,
            m.Field(description="Expanded replacement for the match"),
        ]

    class ModTextReport(FlextInfraModelsBase.FrozenArbitrary):
        """Complete text-rule findings for one fixed-point pass."""

        findings: Annotated[
            t.NonNegativeInt,
            m.Field(description="Complete finding count"),
        ]
        actionable: Annotated[
            t.NonNegativeInt,
            m.Field(description="Matches whose replacement differs from the text"),
        ]
        files: Annotated[
            frozenset[Path],
            m.Field(description="Files containing findings"),
        ]
        entries: Annotated[
            tuple[
                FlextInfraModelsScan.ModTextFinding,
                ...,
            ],
            m.Field(description="Every validated text finding in stable order"),
        ]

    class ModScanEvidence(ModScanCounts[ModScanFindingReference]):
        """Complete replace-on-run evidence for one public mod scan."""

        model_config: ClassVar[t.ConfigDict] = m.ConfigDict(frozen=True)

        schema_version: Annotated[
            int,
            m.Field(
                strict=True,
                ge=c.Infra.MOD_SCAN_REPORT_SCHEMA_VERSION,
                le=c.Infra.MOD_SCAN_REPORT_SCHEMA_VERSION,
                description="Exact structured evidence schema",
            ),
        ]
        inputs: Annotated[
            FlextInfraModelsCodemod.CodemodBindingSnapshot,
            m.Field(description="Single authenticated inventory for all occurrences"),
        ]
        native_artifacts: tuple[m.Cli.AtomicFileReceipt, ...] = m.Field(
            min_length=1,
            description=(
                "Durable native artifacts stored once for all occurrence references"
            ),
        )
        command: Annotated[
            c.Infra.ModScanCommand,
            m.Field(description="Public mod scan mode"),
        ]
        root: Annotated[Path, m.Field(description="Absolute scanned workspace root")]
        scope: Annotated[
            tuple[t.NonEmptyStr, ...],
            m.Field(min_length=1, description="Exact ast-grep target scope"),
        ]
        totals_by_class: Annotated[
            Mapping[c.Infra.ModScanFindingClass, t.NonNegativeInt],
            m.Field(description="Complete finding totals by mutability class"),
        ]
        totals_by_repository: Annotated[
            Mapping[str, t.NonNegativeInt],
            m.Field(description="Complete finding totals by repository"),
        ]
        totals_by_rule: Annotated[
            Mapping[str, t.NonNegativeInt],
            m.Field(description="Complete finding totals by rule identifier"),
        ]

        @m.model_validator(mode="after")
        def hydrate_occurrence_inputs(self) -> Self:
            """Resolve persisted references through the typed closed inventory.

            Returns:
                The resulting ``Self``.

            Raises:
                ValueError: If mod scan classification inventory is incomplete; or if
                    mod scan.

            """
            if set(self.totals_by_class) != set(c.Infra.MOD_SCAN_CLASS_COUNT_FIELDS):
                msg = "mod scan classification inventory is incomplete"
                raise ValueError(msg)
            for classification, field in c.Infra.MOD_SCAN_CLASS_COUNT_FIELDS.items():
                if self.totals_by_class[classification] != getattr(self, field):
                    msg = f"mod scan {field} differs from authenticated entries"
                    raise ValueError(msg)
            for field, totals in (
                ("repository", self.totals_by_repository),
                ("rule_id", self.totals_by_rule),
            ):
                counted = Counter(dict.fromkeys(totals, 0))
                counted.update(getattr(entry, field) for entry in self.entries)
                if dict(counted) != dict(totals):
                    msg = f"mod scan {field} totals differ from authenticated entries"
                    raise ValueError(msg)
            indexed = {state.path: state for state in self.inputs.states}
            entries: list[FlextInfraModelsScan.ModScanFindingReference] = []
            for entry in self.entries:
                source = (
                    None if entry.source_path is None else indexed[entry.source_path]
                )
                if entry.native_artifact >= len(self.native_artifacts):
                    msg = (
                        f"mod scan native artifact is missing: {entry.native_artifact}"
                    )
                    raise ValueError(msg)
                artifact = self.native_artifacts[entry.native_artifact]
                if (
                    artifact.size is None
                    or entry.native_record.offset + entry.native_record.length
                    > artifact.size
                ):
                    msg_0 = "mod scan native record escapes its authenticated artifact"
                    raise ValueError(msg_0)
                entries.append(
                    entry.model_copy(
                        update={
                            "source_state": source,
                            "native_receipt": artifact,
                        }
                    )
                )
            return self.model_copy(update={"entries": tuple(entries)})

    class ModScanEvidenceReceipt(FlextInfraModelsBase.FrozenArbitrary):
        """Authenticated publication identity and its exact evidence payload."""

        path: Annotated[Path, m.Field(description="Published evidence destination")]
        sha256: Annotated[t.NonEmptyStr, m.Field(description="Published byte digest")]
        evidence: Annotated[
            FlextInfraModelsScan.ModScanEvidence,
            m.Field(description="Exact structured evidence that was published"),
        ]


__all__: list[str] = ["FlextInfraModelsScan"]
