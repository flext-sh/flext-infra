# AUTO-GENERATED FILE — Regenerate with: make check
"""Flext Infra.release package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from flext_infra.release.orchestrator import FlextInfraReleaseOrchestrator
    from flext_infra.release.release import FlextInfraReleaseRelease


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "FlextInfraReleaseOrchestrator": ".orchestrator",
    "FlextInfraReleaseRelease": ".release",
}
__all__ = ("FlextInfraReleaseOrchestrator", "FlextInfraReleaseRelease")

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
