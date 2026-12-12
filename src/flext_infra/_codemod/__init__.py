# AUTO-GENERATED FILE — Regenerate with: make check
"""Flext Infra. Codemod package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from flext_infra._codemod.scan_cache import FlextInfraCodemodScanCache


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "FlextInfraCodemodScanCache": ".scan_cache",
}
__all__ = ("FlextInfraCodemodScanCache",)

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
