# AUTO-GENERATED FILE — Regenerate with: make check
"""Source-derived structural model contracts.

Copyright (c) 2026 FLEXT Team. All rights reserved.
src/flext_infra/_protocols/gate_admission
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Literal, Protocol, runtime_checkable

from flext_cli import FlextCliProtocols

if TYPE_CHECKING:
    from flext_infra import c, t


class FlextInfraProtocolsGateAdmission:
    """Own the structural contracts declared by its model source."""

    @runtime_checkable
    class GateTicket(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def sequence(self) -> t.PositiveInt:
            """Monotonic FIFO position."""
            ...

        @property
        def pid(self) -> t.PositiveInt:
            """Ticket owner process."""
            ...

        @property
        def gate(self) -> t.NonEmptyStr:
            """Admitted gate name."""
            ...

        @property
        def repository(self) -> t.NonEmptyStr:
            """Repository the gate acts on."""
            ...

        @property
        def enqueued_at(self) -> t.AwareDatetime:
            """Time the ticket joined the queue."""
            ...

        @property
        def admitted_at(self) -> t.AwareDatetime | None:
            """Admission time; none while waiting."""
            ...

        @property
        def heartbeat_at(self) -> t.AwareDatetime:
            """Last liveness refresh by the owner."""
            ...

        @property
        def budget_seconds(self) -> t.PositiveInt | None:
            """Run budget of the owner; none for a native deadline."""
            ...

        @property
        def grace_seconds(self) -> t.PositiveInt | None:
            """Termination reserve inside the run budget."""
            ...

        @property
        def start_ticks(self) -> t.PositiveInt | None:
            """Owner start time (/proc stat field 22) at enqueue."""
            ...

        @property
        def mismatch_at(self) -> t.AwareDatetime | None:
            """Time a waiter logged a pid/start-time mismatch."""
            ...

        @property
        def process_group(self) -> t.PositiveInt | None:
            """Process group the owner ran in at enqueue."""
            ...

        @property
        def deadline_at(self) -> t.AwareDatetime | None:
            """Run budget plus reserve; the lease renews up to it."""
            ...

        @property
        def expired_at(self) -> t.AwareDatetime | None:
            """Time a waiter signalled the hung owner; once only."""
            ...

        @property
        def killed_at(self) -> t.AwareDatetime | None:
            """Time a waiter sent the single SIGKILL; once only."""
            ...

    @runtime_checkable
    class GateRunRecord(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def gate(self) -> t.NonEmptyStr:
            """Gate that was run."""
            ...

        @property
        def status(self) -> Literal["success", "failure"]:
            """Outcome of the run."""
            ...

        @property
        def selection(self) -> tuple[t.NonEmptyStr, ...]:
            """LAWS/RULES selection; empty when unselected."""
            ...

        @property
        def repository(self) -> t.NonEmptyStr:
            """Checkout root the run acted on."""
            ...

        @property
        def admitted_at(self) -> t.AwareDatetime:
            """Admission time of the run."""
            ...

        @property
        def finished_at(self) -> t.AwareDatetime:
            """Time the run finished."""
            ...

    @runtime_checkable
    class GateWaitSample(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def eligible(self) -> bool:
            """Whether this ticket may take a slot."""
            ...

        @property
        def hot(self) -> str | None:
            """Host pressure above the ceiling when sampled."""
            ...

        @property
        def state(self) -> t.NonEmptyStr:
            """Rendered queue state for diagnostics."""
            ...

    @runtime_checkable
    class HostPressureSnapshot(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def level(self) -> c.Infra.HostPressureLevel:
            """Measured host memory-pressure level."""
            ...

        @property
        def observed_at(self) -> t.AwareDatetime:
            """Measurement time."""
            ...

        @property
        def valid_seconds(self) -> t.PositiveInt:
            """Seconds after observed_at the level stays valid."""
            ...


__all__: list[str] = [
    "FlextInfraProtocolsGateAdmission",
]
