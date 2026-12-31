"""Type declarations for semantic lane.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from flext_infra import p


class FlextInfraTypesSemanticLane:
    """Canonical type declarations for semantic lane."""

    type Replay = Mapping[str, Callable[[bytes], p.Result[bytes]]]


__all__: list[str] = ["FlextInfraTypesSemanticLane"]
