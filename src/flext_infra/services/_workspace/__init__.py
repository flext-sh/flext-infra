# AUTO-GENERATED FILE — Regenerate with: make check
"""Flext Infra.services. Workspace package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from flext_infra.services._workspace.attestation import (
        FlextInfraWorkspaceAttestation,
    )
    from flext_infra.services._workspace.capture_gate import (
        FlextInfraWorkspaceGateCapture,
    )
    from flext_infra.services._workspace.check import FlextInfraWorkspaceCheck
    from flext_infra.services._workspace.inventory import FlextInfraWorkspaceInventory
    from flext_infra.services._workspace.native_gate import (
        FlextInfraWorkspaceNativeGate,
    )
    from flext_infra.services._workspace.setup import FlextInfraWorkspaceSetup
    from flext_infra.services._workspace.tests import FlextInfraWorkspaceTestRoutes


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "FlextInfraWorkspaceAttestation": ".attestation",
    "FlextInfraWorkspaceCheck": ".check",
    "FlextInfraWorkspaceGateCapture": ".capture_gate",
    "FlextInfraWorkspaceInventory": ".inventory",
    "FlextInfraWorkspaceNativeGate": ".native_gate",
    "FlextInfraWorkspaceSetup": ".setup",
    "FlextInfraWorkspaceTestRoutes": ".tests",
}
__all__ = (
    "FlextInfraWorkspaceAttestation",
    "FlextInfraWorkspaceCheck",
    "FlextInfraWorkspaceGateCapture",
    "FlextInfraWorkspaceInventory",
    "FlextInfraWorkspaceNativeGate",
    "FlextInfraWorkspaceSetup",
    "FlextInfraWorkspaceTestRoutes",
)

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
