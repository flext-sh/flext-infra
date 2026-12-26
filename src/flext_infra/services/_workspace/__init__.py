# AUTO-GENERATED FILE — Regenerate with: make check
"""Flext Infra.services. Workspace package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from flext_infra.services._workspace.tests import FlextInfraWorkspaceTestRoutes


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "FlextInfraWorkspaceTestRoutes": ".tests",
}
__all__ = ("FlextInfraWorkspaceTestRoutes",)

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
