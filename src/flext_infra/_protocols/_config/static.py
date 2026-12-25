# AUTO-GENERATED FILE — Regenerate with: make check
"""Source-derived structural model contracts.

Copyright (c) 2026 FLEXT Team. All rights reserved.
src/flext_infra/_protocols/_config/static
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

from flext_infra._protocols._config import FlextInfraProtocolsConfigContract

if TYPE_CHECKING:
    from flext_infra import c, t


class FlextInfraProtocolsConfigStatic:
    """Own the structural contracts declared by its model source."""

    @runtime_checkable
    class RopePreferencesSpec(
        FlextInfraProtocolsConfigContract.ConfigContract, Protocol
    ):
        """Structural data contract projected from the owning model."""

        @property
        def preferred_import_style(self) -> c.Infra.RopeImportStyle:
            """Native import form used by identity-preserving refactors."""
            ...

    @runtime_checkable
    class SourceScanSpec(FlextInfraProtocolsConfigContract.ConfigContract, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def roots(self) -> tuple[t.NonEmptyStr, ...]:
            """Ordered production source directory names."""
            ...

    @runtime_checkable
    class ExecutionBudgetSpec(
        FlextInfraProtocolsConfigContract.ConfigContract, Protocol
    ):
        """Structural data contract projected from the owning model."""

        @property
        def cpu_count(self) -> t.PositiveInt:
            """CPU quota in cores."""
            ...

        @property
        def nice_floor(self) -> int:
            """Minimum niceness."""
            ...

        @property
        def memory_gib(self) -> t.PositiveInt:
            """Physical memory one run may use, in GiB."""
            ...

        @property
        def max_parallel(self) -> t.PositiveInt:
            """Ceiling of every worker pool and xdist worker count."""
            ...

        @property
        def cpu_pressure_ceiling(self) -> float:
            """Structural member projected from the owning model.

            Percentage of the last 10 seconds some task waited for a CPU (kernel
            some avg10) above which the host is hot.
            """
            ...

        @property
        def io_pressure_ceiling(self) -> float:
            """Structural member projected from the owning model.

            Percentage of the last 10 seconds some task waited for disk (kernel some
            avg10) above which the host is hot.
            """
            ...

        @property
        def kernel_pressure_root(self) -> t.NonEmptyStr:
            """Structural member projected from the owning model.

            Absolute directory of the kernel pressure files the admission reads (cpu
            and io).
            """
            ...

    @runtime_checkable
    class RouteBudgetSpec(FlextInfraProtocolsConfigContract.ConfigContract, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def budget_seconds(self) -> t.PositiveInt:
            """Wall time from admission to forced termination."""
            ...

        @property
        def grace_seconds(self) -> t.PositiveInt:
            """Graceful termination reserve inside the budget."""
            ...

    @runtime_checkable
    class GateRepeatWindow(FlextInfraProtocolsConfigContract.ConfigContract, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def window_seconds(self) -> t.PositiveInt:
            """Time after a success during which the form is refused."""
            ...

        @property
        def lighter(self) -> t.NonEmptyStr:
            """Lighter command a refusal names."""
            ...

    @runtime_checkable
    class GateRepeatSpec(FlextInfraProtocolsConfigContract.ConfigContract, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def check(self) -> FlextInfraProtocolsConfigStatic.GateRepeatWindow:
            """Window of a complete make check."""
            ...

        @property
        def tests_full(self) -> FlextInfraProtocolsConfigStatic.GateRepeatWindow:
            """Window of make tests-full."""
            ...

        @property
        def mod_full(self) -> FlextInfraProtocolsConfigStatic.GateRepeatWindow:
            """Window of make mod without RULES."""
            ...

        @property
        def mod_selection(self) -> FlextInfraProtocolsConfigStatic.GateRepeatWindow:
            """Window of make mod repeating one RULES selection."""
            ...

    @runtime_checkable
    class ModEvidenceSpec(FlextInfraProtocolsConfigContract.ConfigContract, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def native_artifact_retention_seconds(self) -> t.PositiveInt:
            """Structural member projected from the owning model.

            Age after which an artifact no published evidence references is removed;
            longer than any route that can still publish it.
            """
            ...

    @runtime_checkable
    class GateAdmissionInteractiveSpec(
        FlextInfraProtocolsConfigContract.ConfigContract, Protocol
    ):
        """Structural data contract projected from the owning model."""

        @property
        def capacity(self) -> t.PositiveInt:
            """Concurrent commit-hook gates admitted on the host."""
            ...

    @runtime_checkable
    class GateAdmissionSpec(FlextInfraProtocolsConfigContract.ConfigContract, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def capacity(self) -> t.PositiveInt:
            """Concurrent batch heavy gates admitted on the host."""
            ...

        @property
        def interactive(
            self,
        ) -> FlextInfraProtocolsConfigStatic.GateAdmissionInteractiveSpec:
            """Separate class and FIFO of the commit hook's gates."""
            ...

        @property
        def heartbeat_seconds(self) -> t.PositiveInt:
            """Ceiling of the interval a live ticket renews."""
            ...

        @property
        def poll_seconds(self) -> t.PositiveInt:
            """Interval between admission decisions of a waiter."""
            ...

        @property
        def poll_seconds_max(self) -> t.PositiveInt:
            """Ceiling of the backed-off interval between decisions."""
            ...

        @property
        def overdue_seconds(self) -> t.PositiveInt:
            """Structural member projected from the owning model.

            Wait after which a batch gate takes the gap between two commits, unless
            host pressure is critical.
            """
            ...

        @property
        def turn_seconds(self) -> t.PositiveInt:
            """Longest time a reserved turn stays unused."""
            ...

        @property
        def generation(self) -> FlextInfraProtocolsConfigStatic.RouteBudgetSpec:
            """Budget of codegen generate after admission."""
            ...

        @property
        def modification(self) -> FlextInfraProtocolsConfigStatic.RouteBudgetSpec:
            """Budget of refactor mod after admission."""
            ...

        @property
        def converge(self) -> FlextInfraProtocolsConfigStatic.RouteBudgetSpec:
            """Budget the local convergence adds to a converging check."""
            ...

        @property
        def repeat(self) -> FlextInfraProtocolsConfigStatic.GateRepeatSpec:
            """Repeat limit of the full-weight forms."""
            ...

    @runtime_checkable
    class ConsolidationOutcome(
        FlextInfraProtocolsConfigContract.ConfigContract, Protocol
    ):
        """Structural data contract projected from the owning model."""

        @property
        def found(self) -> int:
            """Canonical matches found in the file."""
            ...

        @property
        def lines(self) -> tuple[str, ...]:
            """Report lines for the file."""
            ...

        @property
        def record(self) -> t.JsonMapping | None:
            """Applied-change record; none outside application."""
            ...

        @property
        def applied(self) -> int:
            """Replacements applied to the file."""
            ...


__all__: list[str] = [
    "FlextInfraProtocolsConfigStatic",
]
