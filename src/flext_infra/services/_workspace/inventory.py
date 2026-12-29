"""Read workspace identity and installed member inventory.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from flext_infra import m, p, r, t, u
from flext_infra.workspace import (
    FlextInfraWorkspaceDetector,
    FlextInfraWorkspaceEnvironmentProvenance,
)


class FlextInfraWorkspaceInventory:
    """Read workspace identity and installed member inventory."""

    @staticmethod
    def editable_members(
        params: p.Infra.WorkspaceRequest,
    ) -> p.Cli.ErasedCommandResult:
        """Print eligible relative member paths from installed provenance.

        Returns:
            The eligible count or the original provenance failure.

        """
        selected = FlextInfraWorkspaceEnvironmentProvenance.editable_members(
            params.repository_root,
        )
        if selected.failure:
            return r[int].from_failure(selected)
        for repository in selected.value:
            u.Cli.emit_raw(f"{repository.path}\n")
        return r[int].ok(len(selected.value))

    @staticmethod
    def git_identity(
        request: p.Infra.GitRepoRequest,
    ) -> p.Cli.ErasedCommandResult:
        """Publish the canonical Git checkout identity as its owning model.

        Returns:
            The checkout identity or the original resolution failure.

        """
        return u.Infra.git_identity(request).map(
            m.Infra.GitIdentityReport.model_validate
        )

    @staticmethod
    def detect_workspace(
        params: FlextInfraWorkspaceDetector,
    ) -> p.Result[str]:
        """Expose the detected profile's wire value through the CLI transport.

        Returns:
            The profile string or the unchanged detection failure.

        """
        return FlextInfraWorkspaceDetector.execute_command(params).map(
            lambda profile: profile.value,
        )

    @staticmethod
    def payload_json_formatter(payload: t.JsonPayload) -> str:
        """Serialize an erased command payload through the canonical JSON owner.

        Returns:
            The canonical JSON text of the payload.

        """
        return u.Cli.json_dumps(u.normalize_to_json_value(payload)).unwrap()


__all__: list[str] = ["FlextInfraWorkspaceInventory"]
