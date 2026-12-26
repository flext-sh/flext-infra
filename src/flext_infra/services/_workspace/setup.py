"""Bind workspace setup commands.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from flext_infra import m, p, u
from flext_infra.workspace import (
    FlextInfraNativeSetup,
    FlextInfraWorkspaceSetupIntegration,
)


class FlextInfraWorkspaceSetup:
    """Bind workspace setup commands."""

    @staticmethod
    def qualify_setup(
        params: p.Infra.NativeSetupQualificationRequest,
    ) -> p.Cli.ErasedCommandResult:
        """Execute the elected native qualification within setup.

        Returns:
            The observation count or the original setup failure.

        """
        return FlextInfraNativeSetup.qualify_pending(
            params.repository_root,
            params.pending_report,
        )

    @staticmethod
    def routes() -> tuple[p.Cli.ResultCommandRoute, ...]:
        """Bind setup requests.

        Returns:
            The setup routes in declaration order.

        """
        return u.Infra.result_routes((
            (
                "authorize-environments",
                "Authorize existing direnv projections in governed local checkouts",
                m.Infra.WorkspaceRequest,
                FlextInfraWorkspaceSetupIntegration.authorize_environments,
                None,
            ),
            (
                "install-hooks",
                "Install or retire setup's managed local Git hook sections",
                m.Infra.WorkspaceRequest,
                FlextInfraWorkspaceSetupIntegration.install_hooks,
                None,
            ),
            (
                "publish-shell-activation",
                (
                    "Publish the managed shell activation that puts the locked "
                    "Mise "
                    "and "
                    "direnv on PATH and loads the checkout environment by default"
                ),
                m.Infra.WorkspaceRequest,
                FlextInfraWorkspaceSetupIntegration.publish_shell_activation,
                None,
            ),
        ))


__all__: list[str] = ["FlextInfraWorkspaceSetup"]
