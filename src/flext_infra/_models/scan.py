"""Domain models for the shared utilities subpackage.

Scan violation and result models used by infrastructure scanning utilities.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from types import MappingProxyType
from typing import Annotated

from flext_cli import m

from flext_infra import c, t
from flext_infra._models import FlextInfraModelsBase, FlextInfraModelsMixins


class FlextInfraModelsScan:
    """Shared utility domain models for scanning and analysis."""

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

    class AmbiguousLiteral(FlextInfraModelsMixins.PositiveLineMixin, m.ContractModel):
        """One literal kept because several constants declare its value."""

        path: Annotated[Path, m.Field(description="Source module of the literal")]
        literal: Annotated[str, m.Field(description="Literal exactly as written")]
        candidates: Annotated[
            tuple[str, ...],
            m.Field(description="Constant references that declare the same value"),
        ]

    class AmbiguousLiteralReport(m.ContractModel):
        """Literals the latest run that inspected them left for manual treatment."""

        literals: Annotated[
            tuple[FlextInfraModelsScan.AmbiguousLiteral, ...],
            m.Field(description="Kept literals, ordered by module and line"),
        ] = ()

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

        phase_states: Annotated[
            tuple[tuple[tuple[str, str], ...], ...],
            m.Field(description="Fingerprints the cross-phase cycle check observes"),
        ]
        drifted: Annotated[
            tuple[Path, ...],
            m.Field(description="Captured inputs another actor changed on disk"),
        ] = ()
        quarantined: Annotated[
            tuple[FlextInfraModelsScan.ModModuleQuarantine, ...],
            m.Field(description="Modules whose attributed failures voided the plan"),
        ] = ()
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


__all__: list[str] = ["FlextInfraModelsScan"]
