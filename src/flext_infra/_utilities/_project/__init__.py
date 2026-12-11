# AUTO-GENERATED FILE — Regenerate with: make check
"""Flext Infra. Utilities. Project package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from flext_infra._utilities._project.discovery_candidates import (
        FlextInfraUtilitiesProjectDiscoveryCandidates,
    )
    from flext_infra._utilities._project.discovery_shape import (
        FlextInfraUtilitiesProjectDiscoveryShape,
    )


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "FlextInfraUtilitiesProjectDiscoveryCandidates": ".discovery_candidates",
    "FlextInfraUtilitiesProjectDiscoveryShape": ".discovery_shape",
}
__all__ = (
    "FlextInfraUtilitiesProjectDiscoveryCandidates",
    "FlextInfraUtilitiesProjectDiscoveryShape",
)

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
