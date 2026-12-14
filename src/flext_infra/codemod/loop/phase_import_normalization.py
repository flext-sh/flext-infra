"""Plan and publish import normalization against one workspace snapshot.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

from flext_infra import c, m, p, r, u
from flext_infra._utilities import _rope
from flext_infra._utilities._import_law.lazy import FlextInfraUtilitiesImportLawLazy
from flext_infra.codegen import FlextInfraCodegenLazyInit
from flext_infra.transformers import _semantic


class FlextInfraCodemodLoopPhaseImportNormalization:
    """Select writers independently of the providers needed to resolve their names."""

    name = "import-normalization"

    def __init__(
        self, *, paths: Sequence[Path] | None = None, lazy_only: bool = False
    ) -> None:
        """Limit writes to the selected files without narrowing dependency reads."""
        self.paths = None if paths is None else frozenset(paths)
        self.lazy_only = lazy_only
        if lazy_only:
            self.name = "lazy-imports"

    def plan_lazy_imports(
        self, root: Path, workspace: p.Infra.RopeWorkspaceDsl
    ) -> p.Result[tuple[p.Infra.CodegenFilePlan, ...]]:
        """Converge selected consumers in memory before admitting any writes.

        Returns:
            Stable plans or the first convergence failure.

        """
        result = r[tuple[p.Infra.CodegenFilePlan, ...]]
        runtime = _rope.FlextInfraUtilitiesRopeRuntime
        project, snapshot = workspace.rope_project, workspace.snapshot
        paths = {
            path
            for member in snapshot.members
            if member.is_relative_to(root)
            for path in u.Infra.workspace_python_files(snapshot, member)
        }
        if not paths:
            return result.fail(f"No Python sources in the Rope snapshot for {root}")
        selected = paths if self.paths is None else paths.intersection(self.paths)
        policy = FlextInfraUtilitiesImportLawLazy(workspace, paths)
        plans: list[p.Infra.CodegenFilePlan] = []
        for path in sorted(selected.difference(policy.protected)):
            item = u.Infra.workspace_source(snapshot, path)
            if (
                not item.module
                or path.name == c.Infra.INIT_PY
                or item.text.startswith(c.Infra.AUTOGEN_MARKER)
                or u.Infra.import_module_role(item.module) == "layer0"
            ):
                continue
            policy.inputs.clear()
            source = item.text
            resource = runtime.file_resource_at(project, path)
            for _ in range(c.Infra.IMPORT_NORMALIZATION_MAX_PASSES):
                module = runtime.build_string_module(project, source, resource=resource)
                changes = policy.edits(module, item.module)
                if not changes:
                    break
                source = runtime.content_change(resource, source, changes).new_contents
            else:
                return result.fail(f"Lazy imports did not converge for {path}")
            if source != item.text:
                plans.append(
                    m.Infra.CodegenFilePlan(
                        project=item.member,
                        path=path,
                        before=item.state,
                        owner=self.name,
                        desired_mode=item.state.mode,
                        desired_content=source.encode(c.DEFAULT_ENCODING),
                        inputs=policy.inputs_for(path),
                    )
                )
        return result.ok((*plans, *policy.adapter_plans()))

    @staticmethod
    def _normalize(
        root: Path,
        paths: Sequence[Path],
        sources: Mapping[Path, str],
        snapshot: p.Infra.WorkspaceSnapshot,
    ) -> p.Result[tuple[p.Infra.CodegenFilePlan, ...]]:
        initializers = FlextInfraCodegenLazyInit.plan_candidate(
            root, declared_files=(), snapshot=snapshot
        )
        if initializers.failure:
            return initializers
        return u.Infra.plan_import_normalization(
            root,
            paths,
            sources=sources,
            declared_files=initializers.value,
            snapshot=snapshot,
        )

    def plan(
        self,
        root: Path,
        preflight: p.Infra.ModScanReport,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        *,
        sources: Mapping[Path, str],
    ) -> p.Result[tuple[p.Infra.CodegenFilePlan, ...]]:
        """Normalize only the selected files belonging to each enabled project.

        Returns:
            All selected plans or a planning failure.

        """
        del preflight
        if self.lazy_only:
            return self.plan_lazy_imports(root, rope_workspace)
        files: list[p.Infra.CodegenFilePlan] = []
        for member in u.Infra.governed_project_roots(root):
            if not u.Infra.namespace_enabled(member):
                continue
            selected = tuple(
                path
                for path in sources
                if self.paths is None or path in self.paths
                if path.is_relative_to(member)
                and path.suffix in {c.Infra.EXT_PYTHON, c.Infra.EXT_PYTHON_STUB}
                and (u.Infra.project_root(path) or member) == member
            )
            if selected:
                planned = self._normalize(
                    member, selected, sources, rope_workspace.snapshot
                )
                if planned.failure:
                    return planned
                files.extend(planned.value)
        return r[tuple[p.Infra.CodegenFilePlan, ...]].ok(tuple(files))

    @staticmethod
    def _publish(
        root: Path, files: Sequence[p.Infra.CodegenFilePlan]
    ) -> p.Result[bool]:
        if not files:
            return r[bool].ok(value=False)
        publication = _semantic.FlextInfraTransformersSemanticPublication
        return publication.publish_semantic_artifact_plans(
            files,
            repository_root=root,
            options=m.Infra.SemanticPublicationOptions(projection_roots=(root,)),
        ).map(bool)

    @classmethod
    def apply_files(cls, project_root: Path, files: Sequence[Path]) -> bool:
        """Publish the requested files and their projections together.

        Returns:
            Whether publication changed any artifact.

        """
        with u.Infra.workspace_snapshot(project_root, (project_root,)) as snapshot:
            sources = {
                path: item.text
                for path, item in u.Infra.workspace_sources(snapshot).items()
            }
            planned = cls._normalize(project_root, files, sources, snapshot).unwrap()
        return cls._publish(project_root, planned).unwrap()

    @classmethod
    def apply(
        cls,
        root: Path,
        preflight: p.Infra.ModScanReport,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
    ) -> p.Result[bool]:
        """Publish the complete plan only after every project succeeds.

        Returns:
            Whether publication changed any artifact.

        """
        inventory = u.Infra.workspace_sources(rope_workspace.snapshot)
        sources = {path: item.text for path, item in inventory.items()}
        planned = cls().plan(root, preflight, rope_workspace, sources=sources)
        if planned.failure:
            return r[bool].from_failure(planned)
        return cls._publish(root, planned.value)


__all__ = ["FlextInfraCodemodLoopPhaseImportNormalization"]
