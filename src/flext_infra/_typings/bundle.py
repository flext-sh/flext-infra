"""Type declarations for bundle.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from flext_infra import p


class FlextInfraTypesBundle:
    """Canonical type declarations for bundle."""

    type DocsScopeArtifacts = tuple[
        p.Infra.DocScope,
        tuple[tuple[Path, Path, str | None], ...],
    ]


__all__: list[str] = ["FlextInfraTypesBundle"]
