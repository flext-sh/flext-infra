"""Semantic publication through the shared codegen file publisher.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Sequence
from contextlib import closing
from os.path import commonpath
from pathlib import Path

from flext_infra import c, config, m, p, r, u
from flext_infra.codegen import FlextInfraCodegenLazyInit, FlextInfraStagedPackage


class FlextInfraTransformersSemanticPublication:
    """Plan semantic file effects once and publish them through one owner."""

    @classmethod
    def publish_semantic_artifact_plans(
        cls,
        plans: Sequence[p.Infra.CodegenFilePlan],
        *,
        repository_root: Path,
        options: p.Infra.SemanticPublicationOptions | None = None,
        publish: bool = True,
    ) -> p.Result[tuple[Path, ...]]:
        """Compose declared projections, then publish or report pending effects.

        Every declared validator accepts the normalized candidate before any
        live destination changes. Publication receives those same admitted bytes.

        Returns:
            Published paths, the paths a publication would change when
            ``publish`` is false, or the first planning/publication failure.

        """
        selected = m.Infra.SemanticPublicationOptions() if options is None else options
        composed = cls._with_projections(
            plans, repository_root, selected.projection_roots, inputs=selected.inputs
        )
        if composed.failure:
            return r[tuple[Path, ...]].from_failure(composed)
        if (
            not publish
            and selected.validator is None
            and selected.plan_validator is None
        ):
            return cls._pending_paths(composed.value)
        changes = u.Infra.normalized_codegen_changes(composed.value)
        if changes.failure:
            return r[tuple[Path, ...]].from_failure(changes)
        accepted = (
            r[bool].ok(value=True)
            if selected.plan_validator is None
            else selected.plan_validator(changes.value)
        )
        if accepted.success:
            accepted = cls._previewed_acceptance(
                changes.value, repository_root, selected
            )
        if accepted.failure:
            return r[tuple[Path, ...]].from_failure(accepted)
        if not publish:
            return cls._pending_paths(composed.value)
        return u.Infra.publish_normalized_codegen_plans(
            repository_root, composed.value, changes.value
        )

    @staticmethod
    def _previewed_acceptance(
        changes: tuple[p.Cli.FileChange, ...],
        repository_root: Path,
        options: p.Infra.SemanticPublicationOptions,
    ) -> p.Result[bool]:
        """Run the view-root validator on the previewed candidate tree.

        Returns:
            Acceptance of the previewed candidate, or the first preview or
            validator failure.

        """
        validator = options.validator
        if validator is None:
            return r[bool].ok(value=True)
        workspaces = tuple(
            dict.fromkeys(
                u.Infra.import_project_roots(root)[0].resolve()
                for root in options.projection_roots
            )
        )
        publication_root = repository_root.resolve()
        containing = FlextInfraStagedPackage.workspace_root(
            workspaces[0] if workspaces else publication_root
        )
        if containing.failure:
            return r[bool].from_failure(containing)
        # A publication root above its changed checkouts is staged as their parent.
        composed = len(workspaces) > 1 or not publication_root.is_relative_to(
            containing.value
        )
        if composed:
            # A changed checkout without any package is staged beside them.
            for change in changes:
                if any(change.path.is_relative_to(root) for root in workspaces):
                    continue
                checkout = FlextInfraStagedPackage.workspace_root(change.path.parent)
                if checkout.failure:
                    return r[bool].from_failure(checkout)
                workspaces = (
                    *(
                        root
                        for root in workspaces
                        if not root.is_relative_to(checkout.value)
                    ),
                    checkout.value,
                )
        scope = (
            Path(commonpath((publication_root, *workspaces)))
            if composed
            else containing.value
        )
        relative = publication_root.relative_to(scope)
        previewed = FlextInfraStagedPackage().preview_sources(
            publication_root,
            {
                change.path: None
                if change.desired_content is None
                else change.desired_content.decode(c.DEFAULT_ENCODING)
                for change in changes
            },
            lambda view_root, _paths: validator(view_root / relative),
            options=m.Infra.StageSourceOptions(
                workspaces=workspaces if composed else (),
                modes={
                    change.path: change.desired_mode
                    for change in changes
                    if change.desired_mode is not None
                },
            ),
        )
        accepted = previewed.flat_map(lambda verdict: verdict)
        if accepted.success and not accepted.value:
            return r[bool].fail("semantic candidate acceptance rejected")
        return accepted

    @classmethod
    def publish_semantic_file_plans(
        cls,
        plans: Sequence[p.Infra.SemanticFilePlan],
        *,
        repository_root: Path,
        options: p.Infra.SemanticPublicationOptions | None = None,
        codegen: p.Infra.CodegenConfigSpec | None = None,
    ) -> p.Result[tuple[Path, ...]]:
        """Publish every changed semantic file plan.

        ``None`` content means no semantic change, never deletion.

        Returns:
            Published paths, or the first planning/publication failure.

        """
        concrete = cls.plan_semantic_file_plans(plans, codegen)
        if concrete.failure:
            return r[tuple[Path, ...]].from_failure(concrete)
        return cls.publish_semantic_artifact_plans(
            concrete.value, repository_root=repository_root, options=options
        )

    @staticmethod
    def _require_authored(
        path: Path,
        before: p.Cli.AtomicFileState,
        template_sources: frozenset[Path],
    ) -> p.Result[bool]:
        """Refuse to edit a generator projection in place of its generator.

        Returns:
            Success for an authored file or a declared template source.

        """
        if (
            path.resolve() not in template_sources
            and before.content is not None
            and before.content.startswith(
                c.Infra.AUTOGEN_MARKER.encode(c.DEFAULT_ENCODING)
            )
        ):
            return r[bool].fail(
                f"generated findings require canonical generator repair: {path}"
            )
        return r[bool].ok(value=True)

    @classmethod
    def plan_semantic_file_plans(
        cls,
        plans: Sequence[p.Infra.SemanticFilePlan],
        codegen: p.Infra.CodegenConfigSpec | None = None,
    ) -> p.Result[tuple[p.Infra.CodegenFilePlan, ...]]:
        """Convert every changed semantic plan into one owned codegen file plan.

        A generated source outside the declared template inventory requires
        canonical generator repair and is rejected here.

        Returns:
            The concrete codegen file plans, or the first rejected plan.

        """
        result_type = r[tuple[p.Infra.CodegenFilePlan, ...]]
        files: list[p.Infra.CodegenFilePlan] = []
        template_sources = u.Infra.codegen_template_sources(
            config.Infra.codegen if codegen is None else codegen,
        )
        for plan in plans:
            if plan.desired_content is None:
                continue
            if plan.desired_mode is None:
                return result_type.fail(f"semantic desired mode is absent: {plan.path}")
            editable = cls._require_authored(plan.path, plan.before, template_sources)
            if editable.failure:
                return result_type.from_failure(editable)
            files.append(
                m.Infra.CodegenFilePlan(
                    project=plan.project,
                    path=plan.path,
                    before=plan.before,
                    desired_content=plan.desired_content,
                    desired_mode=plan.desired_mode,
                    owner="semantic",
                ),
            )
        return result_type.ok(tuple(files))

    @classmethod
    def edit_file_plans(
        cls,
        root: Path,
        edits: Sequence[p.Infra.SemanticMigrationEdit],
        *,
        owner: str,
    ) -> p.Result[tuple[p.Infra.CodegenFilePlan, ...]]:
        """Bind each final edit to its destination's current state, once.

        The owning project is elected inside ``root`` only: a dependency module
        reached through the Python path never becomes its own project here.
        A generated destination is refused, as in ``plan_semantic_file_plans``.

        Returns:
            One plan per edit, or the first unreadable or generated destination.

        """
        result_type = r[tuple[p.Infra.CodegenFilePlan, ...]]
        files: list[p.Infra.CodegenFilePlan] = []
        template_sources = u.Infra.codegen_template_sources(config.Infra.codegen)
        for edit in edits:
            before = u.Infra.codegen_target_snapshot(edit.file_path)
            if before.failure:
                return result_type.from_failure(before)
            editable = cls._require_authored(
                edit.file_path, before.value, template_sources
            )
            if editable.failure:
                return result_type.from_failure(editable)
            files.append(
                m.Infra.CodegenFilePlan(
                    project=u.Infra.nearest_project_root(root, edit.file_path) or root,
                    path=edit.file_path,
                    before=before.value,
                    desired_content=None
                    if edit.retire_file
                    else edit.updated_source.encode(c.DEFAULT_ENCODING),
                    desired_mode=None
                    if edit.retire_file
                    else before.value.mode
                    if before.value.content is not None
                    else config.Infra.codegen.modes.file_default,
                    owner=owner,
                )
            )
        return result_type.ok(tuple(files))

    @staticmethod
    def _pending_paths(
        plans: Sequence[p.Infra.CodegenFilePlan],
    ) -> p.Result[tuple[Path, ...]]:
        """Report the destinations a publication of ``plans`` would change.

        Returns:
            The pending paths, or the first normalization failure.

        """
        changes = u.Infra.normalized_codegen_changes(plans)
        if changes.failure:
            return r[tuple[Path, ...]].from_failure(changes)
        return r[tuple[Path, ...]].ok(
            tuple(
                change.path
                for change in changes.value
                if u.Infra.atomic_file_state_differs(
                    change.before,
                    desired_content=change.desired_content,
                    desired_mode=change.desired_mode,
                )
            )
        )

    @staticmethod
    def _planned_projection(
        workspace: Path,
        roots: tuple[Path, ...],
        scoped: tuple[p.Infra.CodegenFilePlan, ...],
        scope_roots: Sequence[Path],
    ) -> p.Result[tuple[p.Infra.CodegenFilePlan, ...]]:
        """Plan one workspace's lazy-init projection over its declared candidates.

        A candidate the native parser rejects surfaces as a failed Result, so no
        syntactically invalid source is ever published.

        Returns:
            The projection plans, or the planning failure.

        """
        try:
            with (
                u.Infra.open_project(workspace, project_roots=roots) as live,
                closing(
                    u.Infra.planned_project(
                        live,
                        election=u.Infra.native_election(live),
                        declared_files=scoped,
                    )
                ) as source_project,
            ):
                return FlextInfraCodegenLazyInit(
                    repository_root=workspace,
                    project_scope_roots=tuple(scope_roots),
                ).plan_files(source_project=source_project)
        except u.Infra.rope_syntax_errors() as exc:
            return r[tuple[p.Infra.CodegenFilePlan, ...]].fail(
                f"lazy-init projection rejected by the parser: {exc!s}",
                exception=exc,
            )

    @staticmethod
    def _with_projections(
        plans: Sequence[p.Infra.CodegenFilePlan],
        repository_root: Path,
        projection_roots: tuple[Path, ...],
        *,
        inputs: tuple[p.Cli.AtomicFileState, ...] = (),
    ) -> p.Result[tuple[p.Infra.CodegenFilePlan, ...]]:
        """Join the lazy-init projections the planned sources require.

        Each declared workspace projects its own roots: a cross-root campaign
        composes one projection per import workspace, never one Rope view
        spanning foreign checkouts.

        Returns:
            The semantic plans plus their projections, or the first conflict.

        """
        result_type = r[tuple[p.Infra.CodegenFilePlan, ...]]
        admitted = result_type.create_from_callable(
            lambda: u.Infra.codegen_compose_file_plans(plans, inputs=inputs)
        )
        if admitted.failure:
            return admitted
        if not projection_roots:
            return admitted
        repository = repository_root.resolve()
        workspaces: dict[Path, list[Path]] = {}
        for root in dict.fromkeys(projection_roots):
            resolved = root.resolve()
            workspace = (
                repository
                if resolved.is_relative_to(repository)
                else u.Infra.import_project_roots(resolved)[0].resolve()
            )
            workspaces.setdefault(workspace, []).append(resolved)
        combined = admitted.value
        for workspace, scope_roots in workspaces.items():
            scoped = tuple(
                plan
                for plan in combined
                if plan.path.resolve().is_relative_to(workspace)
            )
            roots = tuple(
                dict.fromkeys((
                    *scope_roots,
                    *(plan.project.resolve() for plan in scoped),
                ))
            )
            generated = FlextInfraTransformersSemanticPublication._planned_projection(
                workspace, roots, scoped, scope_roots
            )
            if generated.failure:
                return result_type.from_failure(generated)
            prior, staged = combined, generated.value
            composed = result_type.create_from_callable(
                lambda prior=prior, staged=staged: u.Infra.codegen_compose_file_plans(
                    (*prior, *staged), ordered=True, inputs=inputs
                )
            )
            if composed.failure:
                return composed
            combined = composed.value
        return result_type.ok(combined)


__all__: list[str] = ["FlextInfraTransformersSemanticPublication"]
