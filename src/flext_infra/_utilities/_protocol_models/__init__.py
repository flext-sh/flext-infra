# AUTO-GENERATED FILE — Regenerate with: make check
"""Flext Infra. Utilities. Protocol Models package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from flext_infra._utilities._protocol_models.bootstrap_admission import (
        FlextInfraUtilitiesModelsProtocolBootstrapAdmission,
    )
    from flext_infra._utilities._protocol_models.bootstrap_package import (
        FlextInfraUtilitiesModelsProtocolBootstrapPackage,
    )
    from flext_infra._utilities._protocol_models.bootstrap_sources import (
        FlextInfraUtilitiesModelsProtocolBootstrapSources,
    )
    from flext_infra._utilities._protocol_models.projection_cache import (
        FlextInfraUtilitiesModelsProtocolProjectionCache,
    )


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "FlextInfraUtilitiesModelsProtocolBootstrapAdmission": ".bootstrap_admission",
    "FlextInfraUtilitiesModelsProtocolBootstrapPackage": ".bootstrap_package",
    "FlextInfraUtilitiesModelsProtocolBootstrapSources": ".bootstrap_sources",
    "FlextInfraUtilitiesModelsProtocolProjectionCache": ".projection_cache",
}
__all__ = (
    "FlextInfraUtilitiesModelsProtocolBootstrapAdmission",
    "FlextInfraUtilitiesModelsProtocolBootstrapPackage",
    "FlextInfraUtilitiesModelsProtocolBootstrapSources",
    "FlextInfraUtilitiesModelsProtocolProjectionCache",
)

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
