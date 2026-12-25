"""Explicit generation, conformance observation and repair composition.

The generation executor remains private. Its public operation is inherited through
the owning Generate subfacade; conformance retains its distinct request contract.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from flext_infra import c, m, p, r, t, u
from flext_infra.codegen._conform import FlextInfraCodegenConformExecute
from flext_infra.workspace import FlextInfraWorkspaceNativeReference


class FlextInfraCodegenConform:
    """Observe or repair declarations before the shared projection publication."""

    class Generate(FlextInfraCodegenConformExecute):
        """Expose the existing generation operation through its owning MRO."""

    @classmethod
    def _admission_preflight(
        cls,
        execution_context: p.Infra.CodegenExecutionContext | None,
        admitted: p.Infra.CodegenConformRequest,
    ) -> p.Result[p.Infra.CodegenResult] | None:
        """Run facade and configuration admissions before publication.

        Returns:
            The admission failure, or ``None`` when every admission passes.

        """
        if execution_context is None:
            return r[p.Infra.CodegenResult].fail(
                "source bootstrap requires bound generation collaborators"
            )
        # Preflight admissions run before any publication: a failing facade
        # or invalid project configuration must leave the tree untouched.
        if admitted.what not in {
            c.Infra.CodegenConformSurface.FACADES,
            c.Infra.CodegenConformSurface.LAZY_INIT,
        }:
            bootstrap = u.Infra.bootstrap_protocol_model_sources(
                admitted.root.expanduser().resolve(),
                ports=execution_context.codegen_conform_collaborators(),
            )
            if bootstrap.failure:
                return r[p.Infra.CodegenResult].from_failure(bootstrap)
        config_admission = u.Infra.load_codegen_inputs(
            admitted.root.expanduser().resolve(),
        )
        if config_admission.failure:
            return r[p.Infra.CodegenResult].from_failure(config_admission)
        return None

    @classmethod
    def execute_request(
        cls,
        request: p.Infra.CodegenConformRequest,
        *,
        execution_context: p.Infra.CodegenExecutionContext | None,
        repository_root: t.Infra.Path | None = None,
    ) -> p.Result[p.Infra.CodegenResult]:
        """Admit conformance once and compose its validated native instance.

        Returns:
            The observation or complete repair outcome with its original cause.

        """
        admitted = m.Infra.CodegenConformRequest.model_validate(
            request, from_attributes=True
        )
        preflight = cls._admission_preflight(execution_context, admitted)
        if preflight is not None:
            return preflight
        bound = cls.Generate.from_request(
            admitted,
            execution_context=execution_context,
            repository_root=repository_root,
        )
        if bound.failure:
            return r[p.Infra.CodegenResult].from_failure(bound)
        return cls._execute_admitted(admitted, bound.value)

    @classmethod
    def _execute_admitted(
        cls,
        admitted: p.Infra.CodegenConformRequest,
        executor: FlextInfraCodegenConformExecute,
    ) -> p.Result[p.Infra.CodegenResult]:
        if admitted.mode is c.Infra.CodegenConformMode.CHECK:
            native = FlextInfraWorkspaceNativeReference
            with native.compilation_scope():
                return executor.check_managed(admitted)
        governed = cls._migrate_governed_declarations(executor, admitted)
        if governed.failure:
            return r[p.Infra.CodegenResult].from_failure(governed)
        if admitted.what is not c.Infra.CodegenConformSurface.ALL:
            return executor.execute()
        return executor.execute_managed(admitted)

    @classmethod
    def _migrate_governed_declarations(
        cls,
        executor: FlextInfraCodegenConformExecute,
        request: p.Infra.CodegenConformRequest,
    ) -> p.Result[bool]:
        """Migrate declarations when the surface is governed.

        Returns:
            Success when no migration is due or its only failure is a retained
            planning issue, otherwise the migration failure.

        """
        root = request.root.expanduser().resolve()
        inputs = u.Infra.load_codegen_inputs(root)
        if inputs.failure:
            return r[bool].from_failure(inputs)
        contract = executor.surface_contract(request.what, codegen=inputs.value.spec)
        if not contract.complete_governed:
            return r[bool].ok(value=True)
        return cls._migrate_repository_declarations(executor, request)

    @classmethod
    def _migrate_repository_declarations(
        cls,
        executor: FlextInfraCodegenConformExecute,
        request: p.Infra.CodegenConformRequest,
    ) -> p.Result[bool]:
        """Publish declaration migrations before any runtime detector read.

        Returns:
            Success after publishing every selected target's migration.

        """
        targets = u.Infra.repository_operation_targets(request.root, request.scope)
        if targets.failure:
            return r[bool].from_failure(targets)
        root = request.root.expanduser().resolve()
        files: list[p.Infra.CodegenFilePlan] = []
        for target in targets.value:
            if not target.root.resolve().is_relative_to(root):
                return r[bool].fail(
                    f"declared repository escapes workspace root: {target.root}",
                )
            if (
                target.managed is False
                or not u.Infra.workspace_manifest_path(target.root).is_file()
            ):
                continue
            inputs = u.Infra.load_codegen_inputs(target.root)
            if inputs.failure:
                return r[bool].from_failure(inputs)
            planned = executor.repository_declaration_migration_plans(
                target.root, inputs.value
            )
            if planned.failure:
                return r[bool].from_failure(planned)
            files.extend(planned.value)
        ports = executor.state.ports
        if ports is None:
            return r[bool].fail("conformance requires facade-wired file publication")

        def published(_paths: tuple[Path, ...]) -> bool:
            return True

        return ports.file_publisher.publish_codegen_plans(request.root, files).map(
            published
        )


__all__: list[str] = ["FlextInfraCodegenConform"]
