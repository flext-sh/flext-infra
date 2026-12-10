# AUTO-GENERATED FILE — Regenerate with: make check
"""Flext Infra. Promoted package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from flext_infra._promoted.base import FlextInfraPromotedBase
    from flext_infra._promoted.discovery import FlextInfraPromotedDiscovery
    from flext_infra._promoted.dispatch import FlextInfraPromotedDispatch
    from flext_infra._promoted.registry import FlextInfraPromotedRegistry


_LAZY_IMPORTS = {
    "FlextInfraPromotedBase": ".base",
    "FlextInfraPromotedDiscovery": ".discovery",
    "FlextInfraPromotedDispatch": ".dispatch",
    "FlextInfraPromotedRegistry": ".registry",
}
__all__ = tuple(_LAZY_IMPORTS)

install_lazy_exports(
    __name__,
    globals(),
    _LAZY_IMPORTS,
    public_exports=__all__,
)
