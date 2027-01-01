"""Refactor migration model mixins for rope-oriented orchestration.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Annotated, ClassVar, Literal, Self

from flext_cli import m

from flext_infra import t
from flext_infra._models import FlextInfraModelsBase


class FlextInfraModelsRefactorMigration:
    """Mixin containing migration/reporting contracts for refactor orchestration."""

    class CodemodPrimitiveOwner(FlextInfraModelsBase.FrozenArbitrary):
        """One public primitive whose native implementation closure is asked."""

        arg: Annotated[
            tuple[str, str],
            m.Field(description="The primitive's module and public expression"),
        ]

    class AccessorMigrationRule(m.ContractModel):
        """Declarative origin-bound accessor transformation."""

        model_config: ClassVar[t.ConfigDict] = m.ConfigDict(frozen=True)

        source_name: Annotated[
            t.NonEmptyStr,
            m.Field(description="Canonical symbol name to replace"),
        ]
        replacement_name: Annotated[
            t.NonEmptyStr,
            m.Field(description="Canonical symbol name used as replacement"),
        ]
        reason: Annotated[
            t.NonEmptyStr,
            m.Field(description="Human-readable explanation for the rename"),
        ]
        origin: Annotated[
            str,
            m.Field(description="Canonical API origin this rewrite is tied to"),
        ] = ""
        operation: Annotated[
            Literal["rename", "normalize-field"],
            m.Field(description="Transformation applied to proven owned references"),
        ] = "rename"
        declaring_class: Annotated[
            t.NonEmptyStr | None,
            m.Field(description="Qualified class that declares the accessor and field"),
        ] = None
        field: Annotated[
            t.NonEmptyStr | None,
            m.Field(description="Backing field passed to the public normalizer"),
        ] = None

        @m.model_validator(mode="after")
        def _require_expression_owner(self) -> Self:
            """Reject expression rules without complete declaration identity.

            Returns:
                The complete typed migration rule.

            Raises:
                ValueError: If a field-normalization rule lacks its owner or field.

            """
            if self.operation == "normalize-field" and (
                self.declaring_class is None or self.field is None
            ):
                msg = "Field normalization requires declaring_class and field"
                raise ValueError(msg)
            return self

    class AccessorMigrationChange(FlextInfraModelsBase.FrozenArbitrary):
        """Single automated rename or manual warning emitted by accessor migration."""

        file: Annotated[t.NonEmptyStr, m.Field(description="Absolute file path")]
        line: Annotated[
            t.NonNegativeInt,
            m.Field(description="1-based source line number when available"),
        ]
        original_name: Annotated[
            t.NonEmptyStr,
            m.Field(description="Original accessor or helper name"),
        ]
        replacement_name: Annotated[
            str,
            m.Field(description="Suggested or applied replacement name"),
        ] = ""
        automated: Annotated[
            bool,
            m.Field(description="Whether the migration was performed automatically"),
        ]
        reason: Annotated[
            str,
            m.Field(description="Human-readable migration rationale"),
        ]

    class AccessorMigrationFile(m.ArbitraryTypesModel):
        """Per-file preview for accessor migration dry-runs and applies.

        Enforcement exemption: internal tooling model with intentional
        mutable state.
        """

        model_config: ClassVar[t.ConfigDict] = m.ConfigDict(frozen=True)

        file: Annotated[t.NonEmptyStr, m.Field(description="Absolute file path")]
        lint_tools: tuple[str, ...] = m.Field(
            default_factory=tuple,
            description="Selected lint tools used for preview rendering",
        )
        automated_changes: tuple[
            FlextInfraModelsRefactorMigration.AccessorMigrationChange,
            ...,
        ] = m.Field(
            default_factory=tuple,
            description="Automated rewrites captured for this file",
        )
        warnings: tuple[
            FlextInfraModelsRefactorMigration.AccessorMigrationChange,
            ...,
        ] = m.Field(
            default_factory=tuple,
            description="Manual follow-up warnings for this file",
        )
        diff: Annotated[
            str,
            m.Field(description="Unified diff preview for the file"),
        ] = ""
        lint_before: Annotated[
            t.Infra.LintSnapshot[FlextInfraModelsBase.LintGateResult],
            m.Field(description="Lint output before the proposed rewrite"),
        ]
        lint_after: Annotated[
            t.Infra.LintSnapshot[FlextInfraModelsBase.LintGateResult],
            m.Field(description="Lint output after the proposed rewrite"),
        ]
        new_lint_errors: Annotated[
            Mapping[str, Sequence[str]],
            m.Field(description="Lint errors introduced by the proposed rewrite"),
        ]

    class AccessorMigrationReport(m.ArbitraryTypesModel):
        """Workspace-scale report for accessor migration orchestration.

        Enforcement exemption: internal tooling model with intentional
        mutable state.
        """

        model_config: ClassVar[t.ConfigDict] = m.ConfigDict(frozen=True)

        workspace: Annotated[t.NonEmptyStr, m.Field(description="Repository root path")]
        dry_run: Annotated[bool, m.Field(description="Dry-run indicator")]
        files_scanned: Annotated[
            t.NonNegativeInt,
            m.Field(description="Total Python files scanned"),
        ]
        files_with_changes: Annotated[
            t.NonNegativeInt,
            m.Field(description="Files with automated rewrites"),
        ]
        automated_change_count: Annotated[
            t.NonNegativeInt,
            m.Field(description="Total automated rewrites detected"),
        ]
        warning_count: Annotated[
            t.NonNegativeInt,
            m.Field(description="Total manual follow-up warnings detected"),
        ]
        lint_tools: tuple[str, ...] = m.Field(
            default_factory=tuple,
            description="Canonical lint tool list used by this run",
        )
        lint_before_totals: Annotated[
            t.IntMapping,
            m.Field(description="Per-tool count of lint lines before rewrites"),
        ]
        lint_after_totals: Annotated[
            t.IntMapping,
            m.Field(description="Per-tool count of lint lines after rewrites"),
        ]
        new_lint_error_totals: Annotated[
            t.IntMapping,
            m.Field(description="Per-tool count of newly introduced lint lines"),
        ]
        files: tuple[
            FlextInfraModelsRefactorMigration.AccessorMigrationFile,
            ...,
        ] = m.Field(
            default_factory=tuple,
            description="Preview entries included in this report",
        )


__all__ = ("FlextInfraModelsRefactorMigration",)
