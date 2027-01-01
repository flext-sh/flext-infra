"""Source discovery specification models.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import PurePosixPath
from typing import Annotated, Self

from flext_cli import m

from flext_infra import c, t
from flext_infra._models._config import FlextInfraModelsConfigContract


class FlextInfraModelsConfigStatic:
    """Source discovery specification models."""

    class RopePreferencesSpec(FlextInfraModelsConfigContract.ConfigContract):
        """Native source-engine policy in the engine's own vocabulary."""

        preferred_import_style: t.DocumentInput[c.Infra.RopeImportStyle] = m.Field(
            description="Native import form used by identity-preserving refactors"
        )

    class SourceScanSpec(FlextInfraModelsConfigContract.ConfigContract):
        """Canonical production roots and recursively ignored directories."""

        roots: Annotated[
            t.DocumentInput[tuple[t.NonEmptyStr, ...]],
            m.Field(description="Ordered production source directory names"),
        ]

    class ExecutionBudgetSpec(FlextInfraModelsConfigContract.ConfigContract):
        """Resources every agent-run command fits (operator order 2026-12-10)."""

        cpu_count: Annotated[t.PositiveInt, m.Field(description="CPU quota in cores")]
        nice_floor: Annotated[
            int, m.Field(ge=10, le=19, description="Minimum niceness")
        ]
        memory_gib: Annotated[
            t.PositiveInt,
            m.Field(description="Physical memory one run may use, in GiB"),
        ]
        max_parallel: Annotated[
            t.PositiveInt,
            m.Field(
                le=4, description="Ceiling of every worker pool and xdist worker count"
            ),
        ]
        cpu_pressure_ceiling: Annotated[
            float,
            m.Field(
                gt=0,
                lt=100,
                description=(
                    "Percentage of the last 10 seconds some task waited for a CPU "
                    "(kernel some avg10) above which the host is hot"
                ),
            ),
        ]
        io_pressure_ceiling: Annotated[
            float,
            m.Field(
                gt=0,
                lt=100,
                description=(
                    "Percentage of the last 10 seconds some task waited for disk "
                    "(kernel some avg10) above which the host is hot"
                ),
            ),
        ]
        kernel_pressure_root: Annotated[
            t.NonEmptyStr,
            m.Field(
                description=(
                    "Absolute directory of the kernel pressure files the admission "
                    "reads (cpu and io)"
                ),
            ),
        ]

        @m.field_validator("kernel_pressure_root")
        @classmethod
        def _validate_absolute_kernel_pressure_root(cls, value: str) -> str:
            if not PurePosixPath(value).is_absolute():
                msg = f"execution_budget.kernel_pressure_root must be absolute: {value}"
                raise ValueError(msg)
            return value

    class RouteBudgetSpec(FlextInfraModelsConfigContract.ConfigContract):
        """Wall-time budget one heavy route arms after it is admitted."""

        budget_seconds: Annotated[
            t.PositiveInt,
            m.Field(description="Wall time from admission to forced termination"),
        ]
        grace_seconds: Annotated[
            t.PositiveInt,
            m.Field(description="Graceful termination reserve inside the budget"),
        ]

        @m.model_validator(mode="after")
        def require_grace_inside_budget(self) -> Self:
            """Keep the termination reserve strictly inside the budget.

            Returns:
                The resulting ``Self``.

            Raises:
                ValueError: If the grace reserve does not fit in the budget.

            """
            if self.grace_seconds >= self.budget_seconds:
                msg = "grace_seconds must be less than budget_seconds"
                raise ValueError(msg)
            return self

    class GateRepeatWindow(FlextInfraModelsConfigContract.ConfigContract):
        """Repeat window of one full-weight heavy-gate form (FLEXT ADR-032)."""

        window_seconds: Annotated[
            t.PositiveInt,
            m.Field(
                description="Time after a success during which the form is refused"
            ),
        ]
        lighter: Annotated[
            t.NonEmptyStr,
            m.Field(description="Lighter command a refusal names"),
        ]

    class GateRepeatSpec(FlextInfraModelsConfigContract.ConfigContract):
        """Repeat windows of the full-weight heavy-gate forms per checkout."""

        check: Annotated[
            FlextInfraModelsConfigStatic.GateRepeatWindow,
            m.Field(description="Window of a complete make check"),
        ]
        tests_full: Annotated[
            FlextInfraModelsConfigStatic.GateRepeatWindow,
            m.Field(description="Window of make tests-full"),
        ]
        mod_full: Annotated[
            FlextInfraModelsConfigStatic.GateRepeatWindow,
            m.Field(description="Window of make mod without RULES"),
        ]
        mod_selection: Annotated[
            FlextInfraModelsConfigStatic.GateRepeatWindow,
            m.Field(description="Window of make mod repeating one RULES selection"),
        ]

    class ModEvidenceSpec(FlextInfraModelsConfigContract.ConfigContract):
        """Retention of the native scan artifacts that mod evidence references."""

        native_artifact_retention_seconds: Annotated[
            t.PositiveInt,
            m.Field(
                description=(
                    "Age after which an artifact no published evidence references "
                    "is removed; longer than any route that can still publish it"
                ),
            ),
        ]

    class GateAdmissionInteractiveSpec(FlextInfraModelsConfigContract.ConfigContract):
        """Interactive admission class of the commit hook (ADR-032, 2026-12-11)."""

        capacity: Annotated[
            t.PositiveInt,
            m.Field(description="Concurrent commit-hook gates admitted on the host"),
        ]

    class GateAdmissionSpec(FlextInfraModelsConfigContract.ConfigContract):
        """Host-wide FIFO admission for heavy gates (FLEXT ADR-032)."""

        capacity: Annotated[
            t.PositiveInt,
            m.Field(description="Concurrent batch heavy gates admitted on the host"),
        ]
        interactive: Annotated[
            FlextInfraModelsConfigStatic.GateAdmissionInteractiveSpec,
            m.Field(description="Separate class and FIFO of the commit hook's gates"),
        ]
        heartbeat_seconds: Annotated[
            t.PositiveInt,
            m.Field(description="Ceiling of the interval a live ticket renews"),
        ]
        poll_seconds: Annotated[
            t.PositiveInt,
            m.Field(description="Interval between admission decisions of a waiter"),
        ]
        poll_seconds_max: Annotated[
            t.PositiveInt,
            m.Field(description="Ceiling of the backed-off interval between decisions"),
        ]
        overdue_seconds: Annotated[
            t.PositiveInt,
            m.Field(
                description=(
                    "Wait after which a batch gate takes the gap between two commits, "
                    "unless host pressure is critical"
                ),
            ),
        ]
        turn_seconds: Annotated[
            t.PositiveInt,
            m.Field(description="Longest time a reserved turn stays unused"),
        ]
        generation: Annotated[
            FlextInfraModelsConfigStatic.RouteBudgetSpec,
            m.Field(description="Budget of codegen generate after admission"),
        ]
        modification: Annotated[
            FlextInfraModelsConfigStatic.RouteBudgetSpec,
            m.Field(description="Budget of refactor mod after admission"),
        ]
        converge: Annotated[
            FlextInfraModelsConfigStatic.RouteBudgetSpec,
            m.Field(
                description="Budget the local convergence adds to a converging check"
            ),
        ]
        repeat: Annotated[
            FlextInfraModelsConfigStatic.GateRepeatSpec,
            m.Field(description="Repeat limit of the full-weight forms"),
        ]

    class ConsolidationOutcome(FlextInfraModelsConfigContract.ConfigContract):
        """Per-file constants consolidation outcome."""

        found: Annotated[
            int, m.Field(description="Canonical matches found in the file")
        ]
        lines: Annotated[
            tuple[str, ...], m.Field(description="Report lines for the file")
        ]
        record: Annotated[
            t.JsonMapping | None,
            m.Field(description="Applied-change record; none outside application"),
        ]
        applied: Annotated[int, m.Field(description="Replacements applied to the file")]


__all__: list[str] = ["FlextInfraModelsConfigStatic"]
