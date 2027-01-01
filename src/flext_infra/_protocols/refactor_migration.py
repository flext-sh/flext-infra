# AUTO-GENERATED FILE — Regenerate with: make check
"""Source-derived structural model contracts.

Copyright (c) 2026 FLEXT Team. All rights reserved.
src/flext_infra/_protocols/refactor_migration
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Literal, Protocol, runtime_checkable

from flext_cli import FlextCliProtocols

from flext_infra._protocols import FlextInfraProtocolsBase

if TYPE_CHECKING:
    from flext_infra import t


class FlextInfraProtocolsRefactorMigration:
    """Own the structural contracts declared by its model source."""

    @runtime_checkable
    class CodemodPrimitiveOwner(FlextInfraProtocolsBase.FrozenArbitrary, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def arg(self) -> tuple[str, str]:
            """The primitive's module and public expression."""
            ...

    @runtime_checkable
    class AccessorMigrationRule(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def source_name(self) -> t.NonEmptyStr:
            """Canonical symbol name to replace."""
            ...

        @property
        def replacement_name(self) -> t.NonEmptyStr:
            """Canonical symbol name used as replacement."""
            ...

        @property
        def reason(self) -> t.NonEmptyStr:
            """Human-readable explanation for the rename."""
            ...

        @property
        def origin(self) -> str:
            """Canonical API origin this rewrite is tied to."""
            ...

        @property
        def operation(self) -> Literal["rename", "normalize-field"]:
            """Transformation applied to proven owned references."""
            ...

        @property
        def declaring_class(self) -> t.NonEmptyStr | None:
            """Qualified class that declares the accessor and field."""
            ...

        @property
        def field(self) -> t.NonEmptyStr | None:
            """Backing field passed to the public normalizer."""
            ...

    @runtime_checkable
    class AccessorMigrationChange(FlextInfraProtocolsBase.FrozenArbitrary, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def file(self) -> t.NonEmptyStr:
            """Absolute file path."""
            ...

        @property
        def line(self) -> t.NonNegativeInt:
            """1-based source line number when available."""
            ...

        @property
        def original_name(self) -> t.NonEmptyStr:
            """Original accessor or helper name."""
            ...

        @property
        def replacement_name(self) -> str:
            """Suggested or applied replacement name."""
            ...

        @property
        def automated(self) -> bool:
            """Whether the migration was performed automatically."""
            ...

        @property
        def reason(self) -> str:
            """Human-readable migration rationale."""
            ...

    @runtime_checkable
    class AccessorMigrationFile(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def file(self) -> t.NonEmptyStr:
            """Absolute file path."""
            ...

        @property
        def lint_tools(self) -> tuple[str, ...]:
            """Selected lint tools used for preview rendering."""
            ...

        @property
        def automated_changes(
            self,
        ) -> tuple[FlextInfraProtocolsRefactorMigration.AccessorMigrationChange, ...]:
            """Automated rewrites captured for this file."""
            ...

        @property
        def warnings(
            self,
        ) -> tuple[FlextInfraProtocolsRefactorMigration.AccessorMigrationChange, ...]:
            """Manual follow-up warnings for this file."""
            ...

        @property
        def diff(self) -> str:
            """Unified diff preview for the file."""
            ...

        @property
        def lint_before(
            self,
        ) -> t.Infra.LintSnapshot[FlextInfraProtocolsBase.LintGateResult]:
            """Lint output before the proposed rewrite."""
            ...

        @property
        def lint_after(
            self,
        ) -> t.Infra.LintSnapshot[FlextInfraProtocolsBase.LintGateResult]:
            """Lint output after the proposed rewrite."""
            ...

        @property
        def new_lint_errors(self) -> Mapping[str, Sequence[str]]:
            """Lint errors introduced by the proposed rewrite."""
            ...

    @runtime_checkable
    class AccessorMigrationReport(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def workspace(self) -> t.NonEmptyStr:
            """Repository root path."""
            ...

        @property
        def dry_run(self) -> bool:
            """Dry-run indicator."""
            ...

        @property
        def files_scanned(self) -> t.NonNegativeInt:
            """Total Python files scanned."""
            ...

        @property
        def files_with_changes(self) -> t.NonNegativeInt:
            """Files with automated rewrites."""
            ...

        @property
        def automated_change_count(self) -> t.NonNegativeInt:
            """Total automated rewrites detected."""
            ...

        @property
        def warning_count(self) -> t.NonNegativeInt:
            """Total manual follow-up warnings detected."""
            ...

        @property
        def lint_tools(self) -> tuple[str, ...]:
            """Canonical lint tool list used by this run."""
            ...

        @property
        def lint_before_totals(self) -> t.IntMapping:
            """Per-tool count of lint lines before rewrites."""
            ...

        @property
        def lint_after_totals(self) -> t.IntMapping:
            """Per-tool count of lint lines after rewrites."""
            ...

        @property
        def new_lint_error_totals(self) -> t.IntMapping:
            """Per-tool count of newly introduced lint lines."""
            ...

        @property
        def files(
            self,
        ) -> tuple[FlextInfraProtocolsRefactorMigration.AccessorMigrationFile, ...]:
            """Preview entries included in this report."""
            ...


__all__: list[str] = [
    "FlextInfraProtocolsRefactorMigration",
]
