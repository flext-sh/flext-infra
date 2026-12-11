# AUTO-GENERATED FILE — Regenerate with: make check
"""Flext Infra. Preview package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from flext_infra._preview.wiring import FlextInfraPreviewWiring


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {"FlextInfraPreviewWiring": ".wiring"}
__all__ = ("FlextInfraPreviewWiring",)

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
