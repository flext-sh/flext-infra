"""Compose workspace command routes.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from functools import partial

from flext_infra import c, infra, m, p, u
from flext_infra.services._workspace import (
    FlextInfraWorkspaceAttestation,
    FlextInfraWorkspaceCheck,
    FlextInfraWorkspaceGateCapture,
    FlextInfraWorkspaceInventory,
    FlextInfraWorkspaceNativeGate,
    FlextInfraWorkspaceSetup,
    FlextInfraWorkspaceTestRoutes,
)
from flext_infra.workspace import (
    FlextInfraWorkspaceDetector,
    FlextInfraWorkspaceEnvironmentProvenance,
    FlextInfraWorkspaceFleetGaps,
    FlextInfraWorkspaceFlextEditable,
    FlextInfraWorkspaceLockCompleteness,
    FlextInfraWorkspacePropagation,
)


class FlextInfraWorkspaceRoutes:
    """Compose workspace command routes."""

    @staticmethod
    def workspace_routes() -> tuple[p.Cli.ResultCommandRoute, ...]:
        """Build the workspace group's native model and handler bindings.

        The routes that format their JSON payload stay explicit; every
        other route is one data row of the shared route-table builder.

        Returns:
            The ordered workspace command routes.

        """
        return (
            m.Cli.ResultCommandRoute(
                name="qualify-setup",
                help_text="Attach elected native process observations to this setup",
                model_cls=m.Infra.NativeSetupQualificationRequest,
                handler=FlextInfraWorkspaceSetup.qualify_setup,
            ),
            m.Cli.ResultCommandRoute(
                name="signing-identity",
                help_text="Inspect native public signing references without key access",
                model_cls=m.Infra.GitRepoRequest,
                handler=u.Infra.git_signing_identity,
                success_formatter=FlextInfraWorkspaceInventory.payload_json_formatter,
            ),
            m.Cli.ResultCommandRoute(
                name=c.Infra.FLEET_GAPS_ROUTE_NAME,
                help_text=(
                    "Report every declared repository's hygiene gaps (dirty paths, "
                    "open PRs, unmerged branches, violation counts, standards "
                    "presence) and publish the receipt"
                ),
                model_cls=FlextInfraWorkspaceFleetGaps,
                handler=FlextInfraWorkspaceFleetGaps.execute_command,
                success_formatter=FlextInfraWorkspaceInventory.payload_json_formatter,
            ),
            *FlextInfraWorkspaceSetup.routes(),
            *FlextInfraWorkspaceTestRoutes.routes(),
            *u.Infra.result_routes((
                (
                    "capture-gate",
                    "Execute the original checker once and publish its receipt",
                    m.Infra.GateCaptureRequest,
                    FlextInfraWorkspaceGateCapture.capture_gate,
                    None,
                ),
                (
                    c.Infra.VERB_NATIVE_GATE,
                    "Run one native command under the admitted gate budget",
                    m.Infra.NativeGateRequest,
                    FlextInfraWorkspaceNativeGate.native_gate,
                    None,
                ),
                (
                    c.Infra.VERB_VERIFY_ATTESTATION,
                    (
                        "Prove one tree and commit from signed gate receipts before "
                        "any "
                        "gate runs"
                    ),
                    m.Infra.GateAttestationVerifyRequest,
                    FlextInfraWorkspaceAttestation.verify_attestation,
                    None,
                ),
                (
                    c.Infra.VERB_CHECK,
                    "Run every read-only validation of the check verb in one process",
                    m.Infra.GateCaptureRequest,
                    partial(
                        FlextInfraWorkspaceCheck.check,
                        capture_gate_status=FlextInfraWorkspaceGateCapture.captured_gate_status,
                    ),
                    "check verb validations passed",
                ),
                (
                    "identity",
                    "Report canonical Git checkout identity",
                    m.Infra.GitRepoRequest,
                    FlextInfraWorkspaceInventory.git_identity,
                    "workspace Git identity resolved",
                ),
                (
                    "editable-members",
                    "List declared members with authenticated installed editables",
                    m.Infra.WorkspaceRequest,
                    FlextInfraWorkspaceInventory.editable_members,
                    None,
                ),
                (
                    c.Infra.FLEXT_EDITABLE_ROUTE_NAME,
                    (
                        "Install and record setup's FLEXT editable selection; without "
                        "--flext-root remove the receipt"
                    ),
                    m.Infra.FlextEditableRequest,
                    FlextInfraWorkspaceFlextEditable.execute_request,
                    None,
                ),
                (
                    "verify-environment",
                    "Verify live workspace editable provenance",
                    m.Infra.WorkspaceRequest,
                    FlextInfraWorkspaceEnvironmentProvenance.execute_request,
                    "workspace editable provenance verified",
                ),
                (
                    "verify-lock",
                    "Verify the committed uv.lock carries every referenced package",
                    m.Infra.WorkspaceRequest,
                    FlextInfraWorkspaceLockCompleteness.execute_request,
                    "lock completeness verified",
                ),
                (
                    "detect",
                    "Detect workspace or standalone mode",
                    FlextInfraWorkspaceDetector,
                    FlextInfraWorkspaceInventory.detect_workspace,
                    None,
                ),
                (
                    "propagate",
                    "Publish this workspace's flext-infra to every member",
                    FlextInfraWorkspacePropagation,
                    infra.workspace_propagate,
                    None,
                ),
            )),
        )


__all__: list[str] = ["FlextInfraWorkspaceRoutes"]
