# AUTO-GENERATED FILE — Regenerate with: make check
"""Flext Infra.workspace. Rope package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from flext_infra.workspace._rope.query import FlextInfraWorkspaceRopeQuery


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "FlextInfraWorkspaceRopeQuery": ".query",
}
__all__ = ("FlextInfraWorkspaceRopeQuery",)

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
