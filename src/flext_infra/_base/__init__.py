# AUTO-GENERATED FILE — Regenerate with: make check
"""Flext Infra. Base package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from flext_infra._base.payload import FlextInfraBasePayload
    from flext_infra._base.projects import FlextInfraBaseProjects


_LAZY_IMPORTS = {
    "FlextInfraBasePayload": ".payload",
    "FlextInfraBaseProjects": ".projects",
}
__all__ = tuple(_LAZY_IMPORTS)

install_lazy_exports(
    __name__,
    globals(),
    _LAZY_IMPORTS,
    public_exports=__all__,
)
