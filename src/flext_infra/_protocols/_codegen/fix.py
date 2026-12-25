# AUTO-GENERATED FILE — Regenerate with: make check
"""Source-derived structural model contracts.

Copyright (c) 2026 FLEXT Team. All rights reserved.
src/flext_infra/_protocols/_codegen/fix
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import MutableSet, Sequence
from typing import TYPE_CHECKING, Protocol, runtime_checkable

from flext_cli import FlextCliProtocols

from flext_infra._protocols import FlextInfraProtocolsMixins

if TYPE_CHECKING:
    from flext_infra import t
    from flext_infra._protocols._codegen import FlextInfraProtocolsCodegenScaffold


class FlextInfraProtocolsCodegenFix:
    """Own the structural contracts declared by its model source."""

    @runtime_checkable
    class AutoFixResult(FlextInfraProtocolsMixins.ProjectNameMixin, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def violations_fixed(
            self,
        ) -> Sequence[FlextInfraProtocolsCodegenScaffold.CensusViolation]:
            """Fixed violations."""
            ...

        @property
        def violations_skipped(
            self,
        ) -> Sequence[FlextInfraProtocolsCodegenScaffold.CensusViolation]:
            """Skipped violations (not auto-fixable)."""
            ...

        files_modified: Sequence[str]

    @runtime_checkable
    class FacadeFamily(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def letter(self) -> t.NonEmptyStr:
            """Facade letter of the import-layer order."""
            ...

        @property
        def module(self) -> t.NonEmptyStr:
            """Stem of the facade module declaring the letter."""
            ...

        @property
        def suffix(self) -> t.NonEmptyStr:
            """Facade class suffix past the shared class stem."""
            ...

        @property
        def directory(self) -> str:
            """Private family package beside the facade module."""
            ...

        @property
        def directories(self) -> frozenset[str]:
            """Public and private family package directory names."""
            ...

        @property
        def file_names(self) -> frozenset[str]:
            """Public and private facade module file names."""
            ...

    @runtime_checkable
    class NamespaceModulePolicy(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        enforce_contract: bool
        export_symbols: bool
        include_in_lazy_init: bool
        project_prefix: str
        expected_alias: str | None
        expected_family: str | None
        inherited_namespaces: Sequence[str]
        is_internal_namespace: bool
        family_tokens: Sequence[str]
        accepted_suffixes: Sequence[str]
        allow_main_export: bool
        allow_type_alias: bool
        is_fixture_module: bool
        type_checking_imports: Sequence[str]

    @runtime_checkable
    class FixContext(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def violations_fixed(
            self,
        ) -> Sequence[FlextInfraProtocolsCodegenScaffold.CensusViolation]:
            """List of violations that were fixed."""
            ...

        @property
        def violations_skipped(
            self,
        ) -> Sequence[FlextInfraProtocolsCodegenScaffold.CensusViolation]:
            """List of violations that were skipped."""
            ...

        files_modified: MutableSet[str]

        @property
        def has_changes(self) -> bool:
            """Whether at least one file was modified."""
            ...

        def skip(self, *, module: str, rule: str, line: int, message: str) -> None:
            """Skip."""
            ...

        def fix(self, *, module: str, rule: str, line: int, message: str) -> None:
            """Fix."""
            ...


__all__: list[str] = [
    "FlextInfraProtocolsCodegenFix",
]
