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
    from flext_infra._typings.base import FlextInfraTypesBase
    from flext_infra._typings.collections import FlextInfraTypesCollections
    from flext_infra._typings.cst_surface import FlextInfraTypesCst
    from flext_infra._typings.pytest_surface import FlextInfraTypesPytest
    from flext_infra._typings.rope import FlextInfraTypesRope
    from flext_infra._typings.rope_native import FlextInfraTypesRopeNative


_LAZY_IMPORTS = {
    "FlextInfraTypesAdapters": ".adapters",
    "FlextInfraTypesBase": ".base",
    "FlextInfraTypesCollections": ".collections",
    "FlextInfraTypesCst": ".cst_surface",
    "FlextInfraTypesPytest": ".pytest_surface",
    "FlextInfraTypesRope": ".rope",
    "FlextInfraTypesRopeNative": ".rope_native",
}
__all__ = tuple(_LAZY_IMPORTS)

install_lazy_exports(
    __name__,
    globals(),
    _LAZY_IMPORTS,
    public_exports=__all__,
)
