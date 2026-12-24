"""Caller-bound codegen handlers inherited by the public API service.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from contextlib import ExitStack
from pathlib import Path
from typing import TYPE_CHECKING

from flext_cli import FlextCli

from flext_infra import (
    c,
    config,
    e,
    h,
    m,
    p,
    r,
    settings,
    t,
    u,
    workspace as workspace_services,
)
from flext_infra.codegen import FlextInfraCodegenConform
from flext_infra.services import FlextInfraCliModProgress

if TYPE_CHECKING:
    from collections.abc import Sequence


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
        self: p.Infra.CodegenService,
        request: p.Infra.CodegenGenerateRequest,
    ) -> p.Result[p.Infra.CodegenResult]:
        """Generate projections only inside the declared workspace topology.

        A complete generation first applies its codemod rules under the same
        admission, so every projection reads the normalized sources.
        Missing files during admission return a failed Result with their cause.
        Collaborator binding, generation and cleanup exceptions propagate unchanged.

        Returns:
            The original admission failure or the delegated generation Result.

        """
        requested = request.root.expanduser().resolve()
        allow_unprovisioned = request.what in c.Infra.ALLOW_UNPROVISIONED_SURFACES
        admitted = u.Infra.runtime_owner_root(requested).flat_map(
            lambda workspace_root: (
                workspace_services.FlextInfraWorkspaceDetector.load_workspace_spec(
                    workspace_root,
                    allow_unprovisioned_members=allow_unprovisioned,
                ).flat_map(
                    lambda observed: r[
                        m.Infra.CodegenRootSelection
                    ].create_from_callable(
                        lambda: m.Infra.CodegenRootSelection(
                            workspace_root=workspace_root,
                            requested_root=requested,
                            members=u.Infra.generation_root_members(
                                workspace_root,
                                observed,
                            ),
                        ),
                    )
                )
            )
        )
        if admitted.failure:
            return r[p.Infra.CodegenResult].from_failure(admitted)
        workspace_root = admitted.value.workspace_root
        caller_root = settings.fetch_global().Infra.runtime_root
        if (
            caller_root is not None
            and not requested.is_relative_to(caller_root.resolve())
            and not allow_unprovisioned
            and not u.Infra.runtime_python(
                requested, runtime_root=workspace_root
            ).is_file()
        ):
            return r[p.Infra.CodegenResult].fail(
                f"generation target {requested} has no provisioned Python "
                "environment; run make setup and make gen in the target checkout"
            )
        with ExitStack() as stack:
            try:
                stack.enter_context(
                    u.Infra.gate_admitted(
                        c.Infra.GATE_ADMISSION_GENERATION,
                        requested,
                        config.Infra.gate_admission.generation,
                    )
                )
            except FileNotFoundError as exc:
                return e.fail_operation(
                    "admit code generation",
                    exc,
                    result_type=r[p.Infra.CodegenResult],
                )
            normalized = FlextInfraCodegenHandlers._normalize_sources(
                self, request, admitted.value
            )
            if normalized.failure:
                return r[p.Infra.CodegenResult].from_failure(normalized)
            return FlextInfraCodegenConform.Generate.execute_request(
                request,
                execution_context=self,
                repository_root=workspace_root,
            )

    @staticmethod
    def _normalize_sources(
        service: p.Infra.CodegenService,
        request: p.Infra.CodegenGenerateRequest,
        selection: p.Infra.CodegenRootSelection,
    ) -> p.Result[Sequence[t.Cli.ResultValue]]:
        """Apply the generation codemod rules to each selected repository.

        A partial surface writes only what it names, so it changes no source.

        Returns:
            The rule results in order, or the first failure.

        """
        roots: tuple[Path, ...] = ()
        if request.what == c.Infra.CodegenConformSurface.ALL:
            roots = (selection.requested_root,)
            if (
                request.scope == c.Infra.CodegenConformScope.ALL
                and selection.requested_root == selection.workspace_root
            ):
                roots += selection.members
        progress = FlextInfraCliModProgress()
        return r[t.Cli.ResultValue].traverse(
            [(root, rule) for root in roots for rule in c.Infra.GENERATION_RULE_IDS],
            lambda item: service.mod(
                m.Infra.ModCommand(repository_root=item[0], rule=item[1]),
                progress,
            ),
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
        return FlextInfraCodegenConform.execute_request(
            request,
            execution_context=self,
        )


__all__: list[str] = ["FlextInfraCodegenHandlers"]
