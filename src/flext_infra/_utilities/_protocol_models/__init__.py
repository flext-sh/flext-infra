# AUTO-GENERATED FILE — Regenerate with: make check
"""Flext Infra. Utilities. Protocol Models package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from flext_infra._utilities._protocol_models.normalization import (
        FlextInfraUtilitiesModelsProtocolNormalization,
    )
    from flext_infra._utilities._protocol_models.projection_cache import (
        FlextInfraUtilitiesModelsProtocolProjectionCache,
    )


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "FlextInfraUtilitiesModelsProtocolNormalization": ".normalization",
    "FlextInfraUtilitiesModelsProtocolProjectionCache": ".projection_cache",
}
__all__ = (
    "FlextInfraUtilitiesModelsProtocolNormalization",
    "FlextInfraUtilitiesModelsProtocolProjectionCache",
)

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
