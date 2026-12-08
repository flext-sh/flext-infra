# AUTO-GENERATED FILE — Regenerate with: make check
"""Flext Infra.workspace package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from flext_infra.workspace.detector import FlextInfraWorkspaceDetector
    from flext_infra.workspace.environment import FlextInfraWorkspaceEnvironment
    from flext_infra.workspace.environment_contracts import (
        FlextInfraWorkspaceEnvironmentContracts,
    )
    from flext_infra.workspace.environment_provenance import (
        FlextInfraWorkspaceEnvironmentProvenance,
    )
    from flext_infra.workspace.fleet_gaps import FlextInfraWorkspaceFleetGaps
    from flext_infra.workspace.flext_binding import FlextInfraBindingService
    from flext_infra.workspace.flext_editable import FlextInfraWorkspaceFlextEditable
    from flext_infra.workspace.governance import FlextInfraWorkspaceGovernance
    from flext_infra.workspace.lock_completeness import (
        FlextInfraWorkspaceLockCompleteness,
    )
    from flext_infra.workspace.native_reference import (
        FlextInfraWorkspaceNativeReference,
    )
    from flext_infra.workspace.native_setup import FlextInfraNativeSetup
    from flext_infra.workspace.propagation import FlextInfraWorkspacePropagation
    from flext_infra.workspace.rope import FlextInfraRopeWorkspace
    from flext_infra.workspace.runtime_dependencies import (
        FlextInfraRuntimeDependencyCollector,
    )
    from flext_infra.workspace.setup_integration import (
        FlextInfraWorkspaceSetupIntegration,
    )


__all__: tuple[str, ...] = (
    "FlextInfraBindingService",
    "FlextInfraNativeSetup",
    "FlextInfraRopeWorkspace",
    "FlextInfraRuntimeDependencyCollector",
    "FlextInfraWorkspaceDetector",
    "FlextInfraWorkspaceEnvironment",
    "FlextInfraWorkspaceEnvironmentContracts",
    "FlextInfraWorkspaceEnvironmentProvenance",
    "FlextInfraWorkspaceFleetGaps",
    "FlextInfraWorkspaceFlextEditable",
    "FlextInfraWorkspaceGovernance",
    "FlextInfraWorkspaceLockCompleteness",
    "FlextInfraWorkspaceNativeReference",
    "FlextInfraWorkspacePropagation",
    "FlextInfraWorkspaceSetupIntegration",
)

install_lazy_exports(
    __name__,
    globals(),
    {
        "FlextInfraBindingService": ".flext_binding",
        "FlextInfraNativeSetup": ".native_setup",
        "FlextInfraRopeWorkspace": ".rope",
        "FlextInfraRuntimeDependencyCollector": ".runtime_dependencies",
        "FlextInfraWorkspaceDetector": ".detector",
        "FlextInfraWorkspaceEnvironment": ".environment",
        "FlextInfraWorkspaceEnvironmentContracts": ".environment_contracts",
        "FlextInfraWorkspaceEnvironmentProvenance": ".environment_provenance",
        "FlextInfraWorkspaceFleetGaps": ".fleet_gaps",
        "FlextInfraWorkspaceFlextEditable": ".flext_editable",
        "FlextInfraWorkspaceGovernance": ".governance",
        "FlextInfraWorkspaceLockCompleteness": ".lock_completeness",
        "FlextInfraWorkspaceNativeReference": ".native_reference",
        "FlextInfraWorkspacePropagation": ".propagation",
        "FlextInfraWorkspaceSetupIntegration": ".setup_integration",
    },
    public_exports=__all__,
)
