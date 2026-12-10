# AUTO-GENERATED FILE — Regenerate with: make check
"""Flext Infra.check package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from flext_infra.check.gate_registry import FlextInfraGateRegistry
    from flext_infra.check.workspace import FlextInfraCheckWorkspace
    from flext_infra.check.workspace_check import FlextInfraWorkspaceChecker
    from flext_infra.check.workspace_check_gates import FlextInfraWorkspaceCheckGates
    from flext_infra.check.workspace_check_union import FlextInfraWorkspaceCheckUnion


_LAZY_IMPORTS = {
    "FlextInfraCheckWorkspace": ".workspace",
    "FlextInfraGateRegistry": ".gate_registry",
    "FlextInfraWorkspaceCheckGates": ".workspace_check_gates",
    "FlextInfraWorkspaceCheckUnion": ".workspace_check_union",
    "FlextInfraWorkspaceChecker": ".workspace_check",
}
__all__ = tuple(_LAZY_IMPORTS)

install_lazy_exports(
    __name__,
    globals(),
    _LAZY_IMPORTS,
    public_exports=__all__,
)
