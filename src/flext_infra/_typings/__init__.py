# AUTO-GENERATED FILE — Regenerate with: make check
"""Flext Infra. Typings package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from flext_infra._typings.adapters import FlextInfraTypesAdapters
    from flext_infra._typings.api import FlextInfraTypesApi
    from flext_infra._typings.base import FlextInfraTypesBase
    from flext_infra._typings.bundle import FlextInfraTypesBundle
    from flext_infra._typings.check import FlextInfraTypesCheck
    from flext_infra._typings.collections import FlextInfraTypesCollections
    from flext_infra._typings.pytest_surface import FlextInfraTypesPytest
    from flext_infra._typings.rope import FlextInfraTypesRope
    from flext_infra._typings.semantic_lane import FlextInfraTypesSemanticLane


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "FlextInfraTypesAdapters": ".adapters",
    "FlextInfraTypesApi": ".api",
    "FlextInfraTypesBase": ".base",
    "FlextInfraTypesBundle": ".bundle",
    "FlextInfraTypesCheck": ".check",
    "FlextInfraTypesCollections": ".collections",
    "FlextInfraTypesPytest": ".pytest_surface",
    "FlextInfraTypesRope": ".rope",
    "FlextInfraTypesSemanticLane": ".semantic_lane",
}
__all__ = (
    "FlextInfraTypesAdapters",
    "FlextInfraTypesApi",
    "FlextInfraTypesBase",
    "FlextInfraTypesBundle",
    "FlextInfraTypesCheck",
    "FlextInfraTypesCollections",
    "FlextInfraTypesPytest",
    "FlextInfraTypesRope",
    "FlextInfraTypesSemanticLane",
)

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
