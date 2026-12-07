"""Source discovery specification models.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import Annotated, Self

from flext_cli import m

from flext_infra import c, t
from flext_infra._models._config import FlextInfraModelsConfigContract


class FlextInfraModelsConfigStatic:
    """Source discovery specification models."""

    class RopePreferencesSpec(FlextInfraModelsConfigContract.ConfigContract):
        """Native source-engine policy in the engine's own vocabulary."""

        preferred_import_style: c.Infra.RopeImportStyle = m.Field(
            description="Native import form used by identity-preserving refactors"
        )

    class SourceScanSpec(FlextInfraModelsConfigContract.ConfigContract):
        """Canonical production roots and recursively ignored directories."""

        roots: Annotated[
            tuple[t.NonEmptyStr, ...],
            m.Field(description="Ordered production source directory names"),
        ]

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

    class ExtraBudgetSpec(FlextInfraModelsConfigContract.ConfigContract):
        """Wall time one phase adds to the budget of the route that runs it."""

        budget_seconds: Annotated[
            t.PositiveInt,
            m.Field(description="Wall time the phase adds to the route budget"),
        ]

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
            m.Field(description="Window of make mod without LAWS or RULES"),
        ]
        mod_selection: Annotated[
            FlextInfraModelsConfigStatic.GateRepeatWindow,
            m.Field(
                description="Window of make mod repeating one LAWS/RULES selection"
            ),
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

    class GateAdmissionSpec(FlextInfraModelsConfigContract.ConfigContract):
        """Host-wide FIFO admission for heavy gates (FLEXT ADR-032)."""

        capacity_normal: Annotated[
            t.PositiveInt,
            m.Field(description="Concurrent heavy gates admitted at normal pressure"),
        ]
        capacity_high: Annotated[
            t.PositiveInt,
            m.Field(description="Concurrent heavy gates admitted under host pressure"),
        ]
        capacity_full: Annotated[
            t.PositiveInt,
            m.Field(
                description=(
                    "Concurrent heavy gates admitted while a full form "
                    "(check-full, check-full-converge, tests-full, mod-full) "
                    "holds or waits for its slot"
                ),
            ),
        ]
        heartbeat_seconds: Annotated[
            t.PositiveInt,
            m.Field(description="Ceiling of the interval a live ticket renews"),
        ]
        poll_seconds: Annotated[
            t.PositiveInt,
            m.Field(description="Interval between admission decisions of a waiter"),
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
            FlextInfraModelsConfigStatic.ExtraBudgetSpec,
            m.Field(
                description="Budget the local convergence adds to a converging check"
            ),
        ]
        repeat: Annotated[
            FlextInfraModelsConfigStatic.GateRepeatSpec,
            m.Field(description="Repeat limit of the full-weight forms"),
        ]

        @m.model_validator(mode="after")
        def require_bounded_admission(self) -> Self:
            """Keep the declared pressure capacity coherent.

            Returns:
                The resulting ``Self``.

            Raises:
                ValueError: If full capacity exceeds pressure capacity, or
                    pressure capacity exceeds normal capacity.

            """
            if self.capacity_full > self.capacity_high:
                msg = "capacity_full must not exceed capacity_high"
                raise ValueError(msg)
            if self.capacity_high > self.capacity_normal:
                msg = "capacity_high must not exceed capacity_normal"
                raise ValueError(msg)
            return self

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
