"""Declared initial generation and bounded Make dispatcher recovery.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path
from typing import override

from flext_infra import c, m, p, r, u
from flext_infra._conform import FlextInfraConformWiring
from flext_infra.codegen import FlextInfraCodegenConform, FlextInfraCodegenExecution
from flext_infra.workspace import FlextInfraWorkspaceDetector


class FlextInfraCodegenMakeBootstrap(
    FlextInfraConformWiring,
    FlextInfraCodegenExecution[bool],
):
    """Compose the existing Make planner, publisher and receipt verifier."""

    model_config = m.ConfigDict(use_enum_values=False)

    def _project_fork_check(
        self, root: Path, declaration: p.Infra.CodegenInputs
    ) -> p.Result[bool]:
        """Publish the fork's declared native check through the shared publisher.

        Returns:
            Success on an admitted projection, or the original refusal.

        """
        if declaration.spec.repository.read_only or not declaration.spec.repository.fork_check:
            return r[bool].fail(f"{root}: fork has no writable check declaration")
        template = Path(__file__).resolve().parents[1] / "templates" / c.Infra.TEMPLATE_FORK_MAKEFILE
        rendered = u.Cli.template_render_authenticated(template, declaration.spec)
        if rendered.failure:
            return r[bool].from_failure(rendered)
        result = FlextInfraCodegenConform.Generate.file_plan(
            root, c.Infra.MAKEFILE_FILENAME, rendered.value.rendered,
            inputs=(*declaration.sources, *rendered.value.source_states),
        )
        if result.failure:
            return r[bool].from_failure(result)
        file = result.value
        marker = rendered.value.rendered.splitlines(keepends=True)[0].encode(c.DEFAULT_ENCODING)
        if file.before.content is not None and not file.before.content.startswith(marker):
            return r[bool].fail(f"preserving upstream-owned Makefile: {file.path}")
        if self.effective_dry_run:
            if u.Cli.pending_file_changes((file,)):
                return r[bool].fail(f"stale fork check projection: {file.path}")
            return r[bool].ok(value=True)
        return u.Infra.publish_codegen_plans(
            root, (file,), fork_check=declaration
        ).map(lambda _: True)

    @staticmethod
    def _admit_new_target(requested: Path) -> p.Result[bool]:
        """Admit a new target's own project declaration.

        Returns:
            Success, or the admission failure or kind conflict.

        """
        admitted = FlextInfraWorkspaceDetector.load_workspace_spec(requested)
        if admitted.failure:
            return r[bool].from_failure(admitted)
        return r[bool].ok(value=True)

    def _conform_existing_target(
        self, requested: Path
    ) -> p.Result[p.Infra.CodegenResult]:
        """Conform the Makefile surface of an existing target.

        Returns:
            The native conformance result for the Makefile surface.

        """
        return FlextInfraCodegenConform.execute_request(
            m.Infra.CodegenConformRequest(
                root=requested,
                what=c.Infra.CodegenConformSurface.MAKEFILE,
                mode=(
                    c.Infra.CodegenConformMode.CHECK
                    if self.effective_dry_run
                    else c.Infra.CodegenConformMode.APPLY
                ),
            ),
            execution_context=self,
        )

    @override
    def execute(self) -> p.Result[bool]:
        """Publish an admitted new tree or this existing target's Make bootstrap.

        Returns:
            A completed native publication receipt or the original failure.

        """
        requested = self.repository_root.expanduser().absolute()
        identity = u.Infra.exact_worktree_root(requested)
        if identity.failure:
            return r[bool].from_failure(identity)
        declaration = u.Infra.load_codegen_inputs(requested)
        if declaration.failure:
            return r[bool].from_failure(declaration)
        if declaration.value.kind is c.Infra.ProjectKind.THIRD_PARTY_FORK:
            return self._project_fork_check(requested, declaration.value)
        if declaration.value.spec.repository.fork_check is not None:
            return r[bool].fail(f"fork check declaration requires a distinct upstream remote: {requested}")
        metadata = requested / c.PYPROJECT_FILENAME
        new_project = not metadata.exists() and not metadata.is_symlink()
        if new_project:
            admitted = self._admit_new_target(requested)
            if admitted.failure:
                return admitted
            request = m.Infra.CodegenGenerateRequest(root=requested)
            if self.effective_dry_run:
                return (
                    FlextInfraCodegenConform.Generate
                    .from_request(request, execution_context=self)
                    .flat_map(lambda executor: executor.check_managed(request))
                    .map(lambda _: True)
                )
            # Each generation documents the tree the previous one published;
            # bootstrap repeats until a pass writes nothing (its fixed point).
            for _ in range(c.Infra.BOOTSTRAP_GENERATION_PASSES_MAX):
                generated = FlextInfraCodegenConform.Generate.execute_request(
                    request, execution_context=self
                )
                if generated.failure or not generated.value.written_files:
                    return generated.map(lambda _: True)
            return r[bool].fail(
                f"bootstrap of {requested} did not reach a generation fixed point "
                f"within {c.Infra.BOOTSTRAP_GENERATION_PASSES_MAX} passes"
            )
        return self._conform_existing_target(requested).map(lambda _: True)


__all__: list[str] = ["FlextInfraCodegenMakeBootstrap"]
