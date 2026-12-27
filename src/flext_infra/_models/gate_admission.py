"""Host-wide heavy-gate admission records (FLEXT ADR-032).

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import Annotated, Literal

from flext_cli import m

from flext_infra import c, t


class FlextInfraModelsGateAdmission:
    """Records exchanged through the per-host heavy-gate queue."""

    class GateTicket(m.ContractModel):
        """One queued or admitted heavy gate; content is diagnostic and decisive."""

        sequence: Annotated[
            t.PositiveInt, m.Field(description="Monotonic FIFO position")
        ]
        pid: Annotated[t.PositiveInt, m.Field(description="Ticket owner process")]
        gate: Annotated[t.NonEmptyStr, m.Field(description="Admitted gate name")]
        repository: Annotated[
            t.NonEmptyStr, m.Field(description="Repository the gate acts on")
        ]
        enqueued_at: Annotated[
            t.AwareDatetime, m.Field(description="Time the ticket joined the queue")
        ]
        admitted_at: Annotated[
            t.AwareDatetime | None,
            m.Field(description="Admission time; none while waiting"),
        ] = None
        heartbeat_at: Annotated[
            t.AwareDatetime, m.Field(description="Last liveness refresh by the owner")
        ]
        budget_seconds: Annotated[
            t.PositiveInt | None,
            m.Field(description="Run budget of the owner; none for a native deadline"),
        ] = None
        grace_seconds: Annotated[
            t.PositiveInt | None,
            m.Field(description="Termination reserve inside the run budget"),
        ] = None
        start_ticks: Annotated[
            t.PositiveInt | None,
            m.Field(description="Owner start time (/proc stat field 22) at enqueue"),
        ] = None
        mismatch_at: Annotated[
            t.AwareDatetime | None,
            m.Field(description="Time a waiter logged a pid/start-time mismatch"),
        ] = None
        process_group: Annotated[
            t.PositiveInt | None,
            m.Field(description="Process group the owner ran in at enqueue"),
        ] = None
        deadline_at: Annotated[
            t.AwareDatetime | None,
            m.Field(description="Run budget plus reserve; the lease renews up to it"),
        ] = None
        expired_at: Annotated[
            t.AwareDatetime | None,
            m.Field(description="Time a waiter signalled the hung owner; once only"),
        ] = None
        killed_at: Annotated[
            t.AwareDatetime | None,
            m.Field(description="Time a waiter sent the single SIGKILL; once only"),
        ] = None

    class GateRunRecord(m.ContractModel):
        """Latest recorded run of one gate and selection.

        ``status`` defaults to ``success`` so existing repeat-ledger entries
        (which only ever recorded successes) stay valid.
        """

        gate: Annotated[t.NonEmptyStr, m.Field(description="Gate that was run")]
        status: Annotated[
            Literal["success", "failure"],
            m.Field(description="Outcome of the run"),
        ] = "success"
        selection: Annotated[
            tuple[t.NonEmptyStr, ...],
            m.Field(description="LAWS/RULES selection; empty when unselected"),
        ] = ()
        repository: Annotated[
            t.NonEmptyStr, m.Field(description="Checkout root the run acted on")
        ]
        admitted_at: Annotated[
            t.AwareDatetime, m.Field(description="Admission time of the run")
        ]
        finished_at: Annotated[
            t.AwareDatetime, m.Field(description="Time the run finished")
        ]

    class GateWaitSample(m.ContractModel):
        """Decided slot, pressure and rendered queue state for one waiter."""

        eligible: Annotated[
            bool, m.Field(description="Whether this ticket may take a slot")
        ]
        hot: Annotated[
            str | None,
            m.Field(description="Host pressure above the ceiling when sampled"),
        ]
        state: Annotated[
            t.NonEmptyStr,
            m.Field(description="Rendered queue state for diagnostics"),
        ]

    class HostPressureSnapshot(m.ExternalContractModel):
        """Host-pressure level published by the host-budget owner."""

        level: Annotated[
            c.Infra.HostPressureLevel,
            m.Field(description="Measured host memory-pressure level"),
        ]
        observed_at: Annotated[t.AwareDatetime, m.Field(description="Measurement time")]
        valid_seconds: Annotated[
            t.PositiveInt,
            m.Field(description="Seconds after observed_at the level stays valid"),
        ]


__all__: list[str] = ["FlextInfraModelsGateAdmission"]
