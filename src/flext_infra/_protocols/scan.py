# AUTO-GENERATED FILE — Regenerate with: make check
"""Source-derived structural model contracts.

Copyright (c) 2026 FLEXT Team. All rights reserved.
src/flext_infra/_protocols/scan
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

from flext_cli import FlextCliProtocols

from flext_infra._protocols import FlextInfraProtocolsBase, FlextInfraProtocolsMixins

if TYPE_CHECKING:
    from flext_infra import c, t


class FlextInfraProtocolsScan:
    """Own the structural contracts declared by its model source."""

    @runtime_checkable
    class ScanViolation(FlextInfraProtocolsMixins.PositiveLineMixin, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def message(self) -> str:
            """Human-readable violation description."""
            ...

        @property
        def severity(self) -> str:
            """Violation severity level."""
            ...

        @property
        def rule_id(self) -> str | None:
            """Optional rule identifier."""
            ...

    @runtime_checkable
    class ScanResult(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        file_path: Path

        @property
        def violations(self) -> Sequence[FlextInfraProtocolsScan.ScanViolation]:
            """Violations found in the file."""
            ...

        detector_name: str

    @runtime_checkable
    class AmbiguousLiteral(FlextInfraProtocolsMixins.PositiveLineMixin, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def path(self) -> Path:
            """Source module of the literal."""
            ...

        @property
        def literal(self) -> str:
            """Literal exactly as written."""
            ...

        @property
        def candidates(self) -> tuple[str, ...]:
            """Constant references that declare the same value."""
            ...

    @runtime_checkable
    class AmbiguousLiteralReport(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def literals(self) -> tuple[FlextInfraProtocolsScan.AmbiguousLiteral, ...]:
            """Kept literals, ordered by module and line."""
            ...

    @runtime_checkable
    class ModModuleQuarantine(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def path(self) -> Path:
            """Absolute source module the failure names."""
            ...

        @property
        def cause(self) -> str:
            """Original failure message of the planner."""
            ...

        @property
        def error_code(self) -> str | None:
            """Original failure code, when declared."""
            ...

    @runtime_checkable
    class ModQuarantineExclusion(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def phase(self) -> str:
            """Phase whose complete contribution was dropped."""
            ...

        @property
        def modules(self) -> tuple[Path, ...]:
            """Quarantined modules the dropped change touched."""
            ...

        @property
        def paths(self) -> tuple[Path, ...]:
            """Every target of the dropped coherent change."""
            ...

    @runtime_checkable
    class ModPhaseAdvance(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        phase_states: tuple[tuple[tuple[str, str], ...], ...]
        drifted: tuple[Path, ...]

        @property
        def quarantined(
            self,
        ) -> tuple[FlextInfraProtocolsScan.ModModuleQuarantine, ...]:
            """Modules whose attributed failures voided the plan."""
            ...

        pending: tuple[Path, ...]

    @runtime_checkable
    class ModTextRule(FlextInfraProtocolsBase.FrozenArbitrary, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def rule_id(self) -> t.NonEmptyStr:
            """Exact unique text-rule identifier."""
            ...

        @property
        def description(self) -> str:
            """Human-readable rewrite intent."""
            ...

        @property
        def include(self) -> Sequence[str]:
            """Fnmatch globs a target path must match."""
            ...

        @property
        def exclude(self) -> Sequence[str]:
            """Fnmatch globs a target path must not match."""
            ...

        @property
        def distributions(self) -> Sequence[str]:
            """Structural member projected from the owning model.

            Declared project distributions selected for this rule; empty selects
            all.
            """
            ...

        @property
        def find(self) -> t.NonEmptyStr:
            """Regex source pattern to locate."""
            ...

        @property
        def replace(self) -> str:
            """Expansion template replacing each match."""
            ...

        @property
        def flags(self) -> Sequence[str]:
            """Regex flag names from the SSOT map."""
            ...

        @property
        def capture_equals(self) -> Mapping[str, str]:
            """Named regex captures and their required exact values."""
            ...

        @property
        def expected(self) -> int | None:
            """Exact finding count the rule must produce when set."""
            ...

        @property
        def render(self) -> c.Infra.ModTextRender | None:
            """Declared renderer replacing each match instead."""
            ...

    @runtime_checkable
    class ModTextFinding(FlextInfraProtocolsBase.FrozenArbitrary, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def rule_id(self) -> t.NonEmptyStr:
            """Exact text-rule identifier."""
            ...

        @property
        def file(self) -> Path:
            """Workspace-relative target path."""
            ...

        @property
        def line(self) -> t.NonNegativeInt:
            """One-based match line."""
            ...

        @property
        def text(self) -> str:
            """Exact matched source text."""
            ...

        @property
        def replacement(self) -> str:
            """Expanded replacement for the match."""
            ...

    @runtime_checkable
    class ModTextReport(FlextInfraProtocolsBase.FrozenArbitrary, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def findings(self) -> t.NonNegativeInt:
            """Complete finding count."""
            ...

        @property
        def actionable(self) -> t.NonNegativeInt:
            """Matches whose replacement differs from the text."""
            ...

        @property
        def files(self) -> frozenset[Path]:
            """Files containing findings."""
            ...

        @property
        def entries(self) -> tuple[FlextInfraProtocolsScan.ModTextFinding, ...]:
            """Every validated text finding in stable order."""
            ...


__all__: list[str] = [
    "FlextInfraProtocolsScan",
]
