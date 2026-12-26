"""Capture a workspace checker verdict.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from flext_infra import p, r, u
from flext_infra.check import FlextInfraGateRegistry
from flext_infra.workspace import FlextInfraWorkspaceEnvironmentProvenance


class FlextInfraWorkspaceGateCapture:
    """Capture a workspace checker verdict."""

    @classmethod
    def capture_gate(
        cls,
        params: p.Infra.GateCaptureRequest,
    ) -> p.Cli.ErasedCommandResult:
        """Retain the original checker process and return its unchanged status.

        Returns:
            The input or capture failure; a captured status exits with itself.

        """
        root = params.repository_root.expanduser().resolve()
        status = u.Infra.load_codegen_inputs(root).flat_map(
            lambda inputs: cls.captured_gate_status(params, inputs)
        )
        if status.success:
            u.Cli.framework_exit(status.value)
        return r[bool].from_failure(status)

    @classmethod
    def captured_gate_status(
        cls,
        params: p.Infra.GateCaptureRequest,
        inputs: p.Infra.CodegenInputs,
    ) -> p.Result[int]:
        """Capture the original checker once and return its unchanged status.

        Returns:
            The checker process's raw return code, or the capture failure.

        """
        report_output = u.Infra.env_value(
            inputs.spec.make.check_report_output_environment_variable
        )
        request = (
            params.model_copy(update={"report_output": Path(report_output)})
            if report_output
            else params
        )

        def runtime_identity(gates: Sequence[str]) -> p.Result[str]:
            return FlextInfraGateRegistry(
                project_gates=inputs.spec.make.project_check_gates
            ).runtime_identity(
                gates,
                installed_identity=(
                    FlextInfraWorkspaceEnvironmentProvenance.installed_toolchain_identity()
                ),
            )

        return u.Infra.git_capture_gate(
            request,
            inputs=inputs,
            load_inputs=u.Infra.load_codegen_inputs,
            read_runtime_identity=runtime_identity,
        ).map(lambda report: report.process.raw_return_code)


__all__: list[str] = ["FlextInfraWorkspaceGateCapture"]
