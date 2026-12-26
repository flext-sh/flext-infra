# AUTO-GENERATED FILE — Regenerate with: make check
"""Flext Infra.services package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from flext_infra.services.candidate_bootstrap import (
        FlextInfraCandidateBootstrapService,
    )
    from flext_infra.services.cli_dispatch import FlextInfraCliDispatchService
    from flext_infra.services.cli_mod_progress import FlextInfraCliModProgress
    from flext_infra.services.cli_routes import FlextInfraCliRouteService
    from flext_infra.services.cli_routes_codegen import FlextInfraCodegenRoutes
    from flext_infra.services.cli_routes_refactor import FlextInfraRefactorRoutes
    from flext_infra.services.cli_routes_validate import FlextInfraValidationRoutes
    from flext_infra.services.cli_routes_validate_commands import (
        FlextInfraValidationCommandRoutes,
    )
    from flext_infra.services.codegen import FlextInfraCodegenHandlers
    from flext_infra.services.mod import FlextInfraModHandlers
    from flext_infra.services.release import FlextInfraReleaseRoutes
    from flext_infra.services.run import FlextInfraRunService
    from flext_infra.services.run_platform import FlextInfraRunPlatform
    from flext_infra.services.workspace import FlextInfraWorkspaceRoutes


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "FlextInfraCandidateBootstrapService": ".candidate_bootstrap",
    "FlextInfraCliDispatchService": ".cli_dispatch",
    "FlextInfraCliModProgress": ".cli_mod_progress",
    "FlextInfraCliRouteService": ".cli_routes",
    "FlextInfraCodegenHandlers": ".codegen",
    "FlextInfraCodegenRoutes": ".cli_routes_codegen",
    "FlextInfraModHandlers": ".mod",
    "FlextInfraRefactorRoutes": ".cli_routes_refactor",
    "FlextInfraReleaseRoutes": ".release",
    "FlextInfraRunPlatform": ".run_platform",
    "FlextInfraRunService": ".run",
    "FlextInfraValidationCommandRoutes": ".cli_routes_validate_commands",
    "FlextInfraValidationRoutes": ".cli_routes_validate",
    "FlextInfraWorkspaceRoutes": ".workspace",
}
__all__ = (
    "FlextInfraCandidateBootstrapService",
    "FlextInfraCliDispatchService",
    "FlextInfraCliModProgress",
    "FlextInfraCliRouteService",
    "FlextInfraCodegenHandlers",
    "FlextInfraCodegenRoutes",
    "FlextInfraModHandlers",
    "FlextInfraRefactorRoutes",
    "FlextInfraReleaseRoutes",
    "FlextInfraRunPlatform",
    "FlextInfraRunService",
    "FlextInfraValidationCommandRoutes",
    "FlextInfraValidationRoutes",
    "FlextInfraWorkspaceRoutes",
)

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
