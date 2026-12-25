"""Documentation and maintenance CLI route ownership.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from flext_infra import c, infra, m, p, u
from flext_infra.docs import (
    FlextInfraDocAuditor,
    FlextInfraDocBuilder,
    FlextInfraDocCollector,
    FlextInfraDocFixer,
    FlextInfraDocFormatter,
    FlextInfraDocGenerator,
    FlextInfraDocServer,
    FlextInfraDocValidator,
)
from flext_infra.maintenance import (
    FlextInfraMaintenanceClean,
    FlextInfraMaintenancePythonVersion,
    FlextInfraMaintenanceSonarcloud,
    FlextInfraMaintenanceSonarcloudIssues,
)


class FlextInfraValidationRoutes:
    """Own the documentation and maintenance routes."""

    @staticmethod
    def docs_routes() -> tuple[p.Cli.ResultCommandRoute, ...]:
        """Build the documentation group's native model and handler bindings.

        Returns:
            The ordered documentation command routes.

        """
        return (
            m.Cli.ResultCommandRoute(
                name="collect",
                help_text=(
                    "Collect associated plan sources "
                    "and publish authenticated projections"
                ),
                model_cls=m.Infra.DocsCollectRequest,
                handler=FlextInfraDocCollector.collect,
                success_message="Configured plan sources collected and published",
            ),
            m.Cli.ResultCommandRoute(
                name="generate",
                help_text="Generate project docs through the publication transaction",
                model_cls=m.Infra.DocsGenerateRequest,
                handler=FlextInfraDocGenerator.execute_request,
                success_formatter=lambda reports: (
                    u.Cli.json_dumps(u.normalize_to_json_value(reports)).value
                ),
                success_message="Generated documentation committed and verified",
            ),
            *u.Infra.result_routes((
                (
                    "fmt",
                    "Format documentation through the canonical markdown-format gate",
                    FlextInfraDocFormatter,
                    infra.docs_format,
                    "Format completed successfully",
                ),
                (
                    "audit",
                    "Audit documentation for broken links and forbidden terms",
                    FlextInfraDocAuditor,
                    FlextInfraDocAuditor.execute_command,
                    "Audit completed successfully",
                ),
                (
                    "fix",
                    "Fix documentation issues",
                    FlextInfraDocFixer,
                    FlextInfraDocFixer.execute_command,
                    "Fix completed successfully",
                ),
                (
                    "build",
                    "Build MkDocs sites",
                    FlextInfraDocBuilder,
                    FlextInfraDocBuilder.execute_command,
                    "Build completed successfully",
                ),
                (
                    "serve",
                    "Serve one MkDocs site in dev mode (blocking preview)",
                    FlextInfraDocServer,
                    FlextInfraDocServer.execute_command,
                    "Serve completed successfully",
                ),
                (
                    "validate",
                    "Validate documentation",
                    FlextInfraDocValidator,
                    FlextInfraDocValidator.execute_command,
                    "Validate completed successfully",
                ),
            )),
        )

    @staticmethod
    def maintenance_routes() -> tuple[p.Cli.ResultCommandRoute, ...]:
        """Build the maintenance group's native model and handler bindings.

        Returns:
            The ordered maintenance command routes.

        """
        return u.Infra.result_routes((
            (
                c.Infra.VERB_RUN,
                "Enforce Python version constraints",
                FlextInfraMaintenancePythonVersion,
                FlextInfraMaintenancePythonVersion.execute_command,
                "Maintenance completed",
            ),
            (
                c.Infra.VERB_CLEAN,
                "Report or remove declared disposables owned by this repository",
                FlextInfraMaintenanceClean,
                FlextInfraMaintenanceClean.execute_command,
                "Clean completed",
            ),
            (
                c.Infra.VERB_SONARCLOUD_SYNC,
                (
                    "Write the SSOT SonarCloud issue exclusions to the server-side "
                    "project settings (requires SONAR_TOKEN)"
                ),
                FlextInfraMaintenanceSonarcloud,
                FlextInfraMaintenanceSonarcloud.execute_command,
                "SonarCloud issue exclusions match the SSOT",
            ),
            (
                c.Infra.VERB_SONARCLOUD_ISSUES,
                "Read unresolved new-code SonarCloud issues (requires SONAR_TOKEN)",
                FlextInfraMaintenanceSonarcloudIssues,
                FlextInfraMaintenanceSonarcloudIssues.execute_command,
                "SonarCloud issue search completed",
            ),
        ))


__all__: list[str] = ["FlextInfraValidationRoutes"]
