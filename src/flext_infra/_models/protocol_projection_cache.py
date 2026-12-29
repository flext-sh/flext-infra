"""Persistent entries of the model protocol projection cache.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

from flext_cli import m

from flext_infra import t


class FlextInfraModelsProtocolProjectionCache:
    """Records the projection cache persists in the Infra work directory."""

    # Recorded names and projected sources are exact bytes: whitespace is data.
    class ProtocolProjectionInput(m.ContractModel, str_strip_whitespace=False):
        """One overlaid-view question the projection asked and its answer."""

        kind: Annotated[
            t.Infra.RopeSourceInputKind,
            m.Field(description="View question: content, witness, probe or listing"),
        ]
        path: Annotated[Path, m.Field(description="Physical path the view resolved")]
        answer: Annotated[
            t.Infra.RopeSourceInputAnswer,
            m.Field(
                description=(
                    "Content digest (none when absent), probe result or child names"
                ),
            ),
        ]

    class ProtocolProjectionEntry(m.ContractModel, str_strip_whitespace=False):
        """One projection result and the complete inputs that produced it."""

        inputs: Annotated[
            tuple[FlextInfraModelsProtocolProjectionCache.ProtocolProjectionInput, ...],
            m.Field(description="Every view question of the projection, answered"),
        ]
        sources: Annotated[
            dict[str, str],
            m.Field(description="Repository-relative projected protocol sources"),
        ]
        retired: Annotated[
            tuple[str, ...],
            m.Field(description="Repository-relative projections the run retires"),
        ]
        diagnostics: Annotated[
            tuple[str, ...],
            m.Field(description="Warnings the projection emitted, replayed on a hit"),
        ]


__all__: list[str] = ["FlextInfraModelsProtocolProjectionCache"]
