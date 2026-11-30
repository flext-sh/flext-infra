"""Caller-bound codegen handlers inherited by the public API service.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from flext_cli import FlextCli

from flext_infra import (
    c,
    codegen,
    config,
    h,
    m,
    p,
    r,
    settings,
    t,
    u,
    workspace as workspace_services,
)


class FlextInfraCodegenHandlers:
    """Compose each codegen operation from the caller's actual capabilities."""

    @classmethod
    def codegen_routes(
        cls: type[p.Infra.CodegenService],
        *,
        provide: t.Cli.NullaryOperation[p.Infra.CodegenService],
    ) -> tuple[p.Cli.ResultCommandRoute, ...]:
        """Declare codegen request contracts and caller-bound handlers once.

        Returns:
            The existing result routes bound to this public API instance.

        """
        return FlextCli.service_routes(
            cls,
            provide=provide,
            owner=FlextInfraCodegenHandlers,
            operation_prefix="codegen_",
            success_formatter=FlextInfraCodegenHandlers._codegen_message,
        )

    @staticmethod
    def _codegen_message(operation: str, value: t.Cli.ResultValue) -> str:
        """Render a public codegen receipt at the CLI's output boundary.

        Returns:
            The resulting ``str``.

        Raises:
            TypeError: If Codegen operation.

        """
        if not isinstance(value, p.Infra.CodegenResult):
            message = f"Codegen operation {operation} returned no generation receipt"
            raise TypeError(message)
        if operation == "codegen_conform":
            return "project conformance complete"
        return (
            "generation receipt: "
            f"repositories={len(value.plan.repositories)} "
            f"planned_files={len(value.plan.files)} "
            f"written_files={len(value.written_files)} "
            f"errors={len(value.errors)}\n"
            "managed projection generation complete"
        )

    @h.handler(command=m.Infra.CodegenGenerateRequest)
    def codegen_generate(
        self: p.Infra.CodegenExecutionContext,
        request: p.Infra.CodegenGenerateRequest,
    ) -> p.Result[p.Infra.CodegenResult]:
        """Generate projections only inside the declared workspace topology.

        Exceptions from collaborator binding or generation propagate unchanged.

        Returns:
            The delegated generation Result, including any reported failure.

        """
        requested = request.root.expanduser().resolve()
        caller_root = settings.fetch_global().Infra.runtime_root
        if (
            caller_root is not None
            and not requested.is_relative_to(caller_root.resolve())
            and request.what not in c.Infra.ALLOW_UNPROVISIONED_SURFACES
            and not u.Infra.runtime_python(requested).is_file()
        ):
            return r[p.Infra.CodegenResult].fail(
                f"generation target {requested} has no provisioned Python "
                "environment; run make setup and make check in the target checkout"
            )
        u.Infra.gate_health_refuse(requested, gates=("check",))
        with u.Infra.gate_admitted(
            c.Infra.GATE_ADMISSION_GENERATION,
            requested,
            config.Infra.gate_admission.generation,
        ):
            return u.Infra.runtime_owner_root(requested).flat_map(
                lambda workspace_root: (
                    workspace_services.FlextInfraWorkspaceDetector.load_workspace_spec(
                        workspace_root,
                        allow_unprovisioned_members=(
                            request.what in c.Infra.ALLOW_UNPROVISIONED_SURFACES
                        ),
                    ).flat_map(
                        lambda observed: (
                            r[m.Infra.CodegenRootSelection].create_from_callable(
                                lambda: m.Infra.CodegenRootSelection(
                                    workspace_root=workspace_root,
                                    requested_root=requested,
                                    members=u.Infra.generation_root_members(
                                        workspace_root,
                                        observed,
                                    ),
                                ),
                            )
                        ).flat_map(
                            lambda admitted: (
                                codegen.FlextInfraCodegenConform.Generate.execute_request(
                                    request,
                                    execution_context=self,
                                    repository_root=admitted.workspace_root,
                                )
                            )
                        )
                    )
                )
            )

    @h.handler(command=m.Infra.CodegenConformRequest)
    def codegen_conform(
        self: p.Infra.CodegenExecutionContext,
        request: p.Infra.CodegenConformRequest,
    ) -> p.Result[p.Infra.CodegenResult]:
        """Observe or repair projections without retaining request state on the API.

        Exceptions from collaborator binding or conformance propagate unchanged.

        Returns:
            The delegated observation or repair Result, including reported failures.

        """
        return codegen.FlextInfraCodegenConform.execute_request(
            request,
            execution_context=self,
        )


__all__: list[str] = ["FlextInfraCodegenHandlers"]
