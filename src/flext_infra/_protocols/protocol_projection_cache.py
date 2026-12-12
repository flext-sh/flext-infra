# AUTO-GENERATED FILE — Regenerate with: make check
"""Source-derived structural model contracts.

Copyright (c) 2026 FLEXT Team. All rights reserved.
src/flext_infra/_protocols/protocol_projection_cache
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

from flext_cli import FlextCliProtocols

if TYPE_CHECKING:
    from flext_infra import t


class FlextInfraProtocolsProtocolProjectionCache:
    """Own the structural contracts declared by its model source."""

    @runtime_checkable
    class ProtocolProjectionInput(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def kind(self) -> t.Infra.RopeSourceInputKind:
            """View question: content, witness, probe or listing."""
            ...

        @property
        def path(self) -> Path:
            """Physical path the view resolved."""
            ...

        @property
        def answer(self) -> t.Infra.RopeSourceInputAnswer:
            """Content digest (none when absent), probe result or child names."""
            ...

    @runtime_checkable
    class ProtocolProjectionEntry(FlextCliProtocols.BaseModel, Protocol):
        """Structural data contract projected from the owning model."""

        @property
        def inputs(
            self,
        ) -> tuple[
            FlextInfraProtocolsProtocolProjectionCache.ProtocolProjectionInput, ...
        ]:
            """Every view question of the projection, answered."""
            ...

        @property
        def sources(self) -> dict[str, str]:
            """Repository-relative projected protocol sources."""
            ...

        @property
        def retired(self) -> tuple[str, ...]:
            """Repository-relative projections the run retires."""
            ...

        @property
        def diagnostics(self) -> tuple[str, ...]:
            """Warnings the projection emitted, replayed on a hit."""
            ...


__all__: list[str] = [
    "FlextInfraProtocolsProtocolProjectionCache",
]
