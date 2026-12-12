"""Complete scaffold planning for ``codegen new``.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import override

from flext_infra import c, m, p, r, settings, u
from flext_infra.codegen import FlextInfraCodegenLazyInit, FlextInfraCodegenScaffolder
from flext_infra.codegen._conform import FlextInfraCodegenConformExistingPlan
from flext_infra.deps import FlextInfraPyprojectModernizer


class FlextInfraCodegenConformScaffoldPlan(FlextInfraCodegenConformExistingPlan):
    """Complete scaffold planning for ``codegen new``."""

    @override
    def _plan_existing_repository(
        self,
        *,
        target: p.Infra.RepositoryConformTarget,
        workspace: p.Infra.WorkspaceSpec,
        codegen: p.Infra.CodegenConfigSpec,
        contract: p.Infra.CodegenConformSurfaceContract,
    ) -> p.Result[Sequence[p.Infra.CodegenFilePlan]]:
        """Conform an existing repository and scaffold its absent family files.

        An existing ``internal_flext`` repository receives each absent facade
        family file from the same scaffold templates ``codegen new`` renders;
        a file already present is never seeded here. Conformance derives package
        tooling from the same candidate that supplies its authored sources.

        Returns:
            The existing plans followed by the absent family scaffold plans.

        """
        absent = (
            self._absent_family_destinations(target, workspace, codegen)
            if contract.templates and contract.custom
            else {}
        )
        if not absent:
            return super()._plan_existing_repository(
                target=target, workspace=workspace, codegen=codegen, contract=contract
            )
        # The artifact graph is keyed by template destinations; the checkout
        # paths they render to only filter the resulting plans.
        scaffold = self._plan_scaffold_repository(
            target=target,
            workspace=workspace,
            codegen=codegen,
            seeds_only=True,
            contract=contract.model_copy(
                update={"destinations": frozenset(absent), "pyproject": False}
            ),
        )
        rendered = frozenset(absent.values())
        if scaffold.failure:
            return scaffold
        root = target.root
        seeds = tuple(
            plan
            for plan in scaffold.value
            if plan.path.relative_to(root).as_posix() in rendered
            or not plan.path.exists()
        )
        previous = self.state.provider_plans
        self.state.provider_plans = tuple(
            m.Infra.CodegenFilePlan.model_validate(plan)
            for plan in u.Infra.codegen_compose_file_plans(
                (*(previous or ()), *seeds), ordered=True
            )
        )
        try:
            with self._source_view(root, declared_files=seeds):
                existing = super()._plan_existing_repository(
                    target=target,
                    workspace=workspace,
                    codegen=codegen,
                    contract=contract,
                )
        finally:
            self.state.provider_plans = previous
        return existing.map(
            lambda plans: tuple({plan.path: plan for plan in (*seeds, *plans)}.values())
        )

    @staticmethod
    def _absent_family_destinations(
        target: p.Infra.RepositoryConformTarget,
        workspace: p.Infra.WorkspaceSpec,
        codegen: p.Infra.CodegenConfigSpec,
    ) -> Mapping[str, str]:
        """Select the scaffold-only family destinations absent from the checkout.

        Returns:
            Each absent template destination mapped to the checkout path it
            renders to; empty outside an identified internal FLEXT repository.

        """
        project = workspace.project
        if (
            project is None
            or project.package_name is None
            or target.repository.kind is not c.Infra.ProjectKind.INTERNAL_FLEXT
        ):
            return {}
        package = Path(c.Infra.DEFAULT_SRC_DIR) / project.package_name
        # Adopting an existing checkout also needs the family components and
        # layer-zero seeds. Existing authored destinations are never replaced.
        bootstrap_package = not (target.root / package / c.Infra.INIT_PY).is_file()
        family_roots = FlextInfraCodegenConformScaffoldPlan._family_facades(package)
        destinations = (
            (
                entry.destination,
                entry.requires_package,
                Path(
                    entry.destination.format(
                        package_name=project.package_name,
                        ns=project.namespace,
                        **u.Infra.runtime_module_names(
                            project_name=target.repository.distribution,
                            codegen=codegen,
                        ),
                    )
                ),
            )
            for entry in codegen.templates.entries
            if entry.ownership is None
            and entry.source is not None
            and target.make_profile in entry.profiles
        )
        return {
            template: destination.as_posix()
            for template, requires_package, destination in destinations
            if (
                any(
                    destination == family_root
                    or destination.is_relative_to(family_root)
                    for family_root in family_roots
                )
                or (bootstrap_package and requires_package)
            )
            and not (target.root / destination).exists()
        }

    @staticmethod
    def _family_facades(package: Path) -> frozenset[Path]:
        """Locate the public facades declared by the family catalog.

        Returns:
            The elected facade paths within the supplied package.

        """
        return frozenset(
            package / f"{family.module}.py"
            for family in u.Infra.facade_families().values()
        )

    @classmethod
    def _mark_facade_seeds(
        cls, package: Path, sources: tuple[p.Infra.CodegenFilePlan, ...]
    ) -> tuple[p.Infra.CodegenFilePlan, ...]:
        """Identify new template facades before Rope elects their namespace bases.

        Returns:
            The same source cohort with generated ownership on its absent facades.

        """
        facades = cls._family_facades(package)
        header = f"{c.Infra.AUTOGEN_HEADER}\n".encode(c.DEFAULT_ENCODING)
        marked: list[p.Infra.CodegenFilePlan] = []
        for plan in sources:
            content = plan.desired_content
            if (
                plan.path in facades
                and plan.before.content is None
                and content is not None
                and not content.startswith(c.Infra.AUTOGEN_MARKER.encode())
            ):
                marked.append(
                    plan.model_copy(update={"desired_content": header + content})
                )
            else:
                marked.append(plan)
        return tuple(marked)

    def _plan_scaffold_repository(
        self,
        *,
        target: p.Infra.RepositoryConformTarget,
        workspace: p.Infra.WorkspaceSpec,
        codegen: p.Infra.CodegenConfigSpec,
        contract: p.Infra.CodegenConformSurfaceContract,
        seeds_only: bool = False,
    ) -> p.Result[Sequence[p.Infra.CodegenFilePlan]]:
        """Render template and stem seeds, composing them for a new repository.

        Returns:
            The resulting ``p.Result[Sequence[p.Infra.CodegenFilePlan]]``.

        """
        project = workspace.project
        if project is None:
            return r[Sequence[p.Infra.CodegenFilePlan]].fail(
                f"scaffold workspace has no project metadata: {workspace.name}",
            )
        root = target.root
        required_data_destinations = frozenset(
            entry.destination
            for entry in codegen.templates.entries
            if any(
                Path(entry.destination).is_relative_to(Path(path))
                for path in project.packaged_data_paths
            )
        )
        selected_destinations = (
            None
            if contract.destinations is None
            else codegen.templates.artifact_closure(contract.destinations)
        )
        # New and existing repositories share the exact same
        # root-scoped modernizer pipeline, so first generation is a fixed point.
        # A declared subproject consumes the workspace root
        # tooling profile even before the atomic scaffold creates files on disk.
        scaffold_entries = tuple(
            (
                entry,
                entry.destination.format(
                    package_name=project.package_name,
                    ns=project.namespace,
                    **u.Infra.runtime_module_names(
                        project_name=target.repository.distribution,
                        codegen=codegen,
                    ),
                ),
            )
            for entry in codegen.templates.entries
            if entry.source is not None
            and target.make_profile in entry.profiles
            and u.Infra.codegen_bootstrap_provider_available(entry, workspace)
            and (entry.destination != c.PYPROJECT_FILENAME or contract.pyproject)
            and (
                contract.delegates
                or entry.destination == c.PYPROJECT_FILENAME
                or entry.destination in required_data_destinations
                or (
                    selected_destinations is not None
                    and entry.destination in selected_destinations
                )
            )
            and (not entry.requires_release_protocol or target.publishes_release)
            and (not entry.requires_beads or workspace.beads is not None)
            and (not entry.requires_package or target.repository.package)
            and (
                selected_destinations is None
                or entry.destination in selected_destinations
                or entry.destination in required_data_destinations
            )
        )
        modernizer = FlextInfraPyprojectModernizer(
            repository_root=root,
            skip_check=True,
            managed_artifacts=u.Infra.empty_snapshot().resolution,
        )
        # Why: a scaffold's declared roots are the complete
        # future topology only for a subproject/standalone target; a workspace
        # root aggregates subproject trees it has not declared here.
        lazy_sources = self._existing_lazy_sources(root)
        if lazy_sources.failure:
            return r[Sequence[p.Infra.CodegenFilePlan]].from_failure(lazy_sources)
        tooling_request = m.Infra.ToolingContextRequest(
            # The declared runtime root (Make's RUNTIME_ROOT) runs the
            # scaffold's code; undeclared, the scaffold owns its runtime.
            environment_dir=u.Infra.runtime_environment_dir(
                root, runtime_root=settings.fetch_global().Infra.runtime_root
            ),
            planned_sources={
                plan.path: plan.desired_content.decode(c.DEFAULT_ENCODING)
                for plan in lazy_sources.value
                if plan.path.suffix == c.Infra.EXT_PYTHON
                and plan.desired_content is not None
            },
            project_name=target.repository.distribution,
            package_name=project.package_name,
            path=root / c.PYPROJECT_FILENAME,
            codegen=codegen,
            runtime_dependency_overlay=project.runtime_dependency_overlay,
            declared_project_dependencies=(),
            topology=m.Infra.PyprojectDeclaredTopology(
                root_modules=project.root_modules,
                root_packages=project.root_packages,
                repository_namespace_packages=project.repository_namespace_packages,
                packaged_data_paths=project.packaged_data_paths,
                planned_data_files=tuple(
                    destination for _, destination in scaffold_entries
                ),
                declared_python_dirs=tuple(
                    self._scaffold_python_dirs(
                        codegen.templates.entries, target.make_profile
                    ),
                ),
                declared_python_dirs_are_complete=(
                    target.make_profile is not c.Infra.MakeProfile.WORKSPACE
                ),
                analysis_exclusions=tuple(
                    path.as_posix()
                    for path in (
                        *target.external_dependency_paths,
                        *workspace.external_dependency_paths,
                    )
                ),
            ),
        )
        with self._source_view(
            root,
            declared_files=tuple(lazy_sources.value),
        ) as source_project:
            tooling_result = modernizer.resolve_tooling_context(
                tooling_request, source_project=source_project
            )
            if tooling_result.failure:
                return r[Sequence[p.Infra.CodegenFilePlan]].from_failure(tooling_result)
            render_inputs = self.resolve_render_inputs(
                target=target,
                workspace=workspace,
                codegen=codegen,
                tooling_runtime=tooling_result.value,
                managed_artifacts=u.Infra.empty_snapshot(),
            )
            context = self._project_render_context(
                render_inputs,
                planned_data_files=tuple(
                    destination for _, destination in scaffold_entries
                ),
            )
            if context.failure:
                return r[Sequence[p.Infra.CodegenFilePlan]].from_failure(context)
            targets = self._validated_scaffold_targets(codegen, root, scaffold_entries)
            planned = targets.flat_map(
                lambda _validated: self._scaffold_planned_entries(
                    render_inputs, context.value, scaffold_entries
                )
            )
            if planned.failure or not contract.custom:
                return planned
            stems = (
                FlextInfraCodegenScaffolder.plan_stems(
                    root, project, codegen.scaffold, planned.value
                )
                if target.repository.package and project.package_name is not None
                else ()
            )
            sources = (*planned.value, *stems)
            if (seeds_only or stems) and project.package_name is not None:
                sources = self._mark_facade_seeds(
                    root / c.Infra.DEFAULT_SRC_DIR / project.package_name, sources
                )
            return self._with_planned_facade_rebinds(
                planned=sources,
                compose_stems=bool(stems) and not seeds_only,
                scaffold_entries=scaffold_entries,
                render_inputs=render_inputs,
            )

    def _scaffold_planned_entries(
        self,
        render_inputs: p.Infra.CodegenRenderInputs,
        context: p.Infra.ProjectRenderContext,
        scaffold_entries: tuple[tuple[p.Infra.TemplateEntrySpec, str], ...],
    ) -> p.Result[Sequence[p.Infra.CodegenFilePlan]]:
        """Plan scaffold entries in dependency order using the owned render state.

        Returns:
            The ordered plans, or the first entry failure.

        """
        result_type = r[Sequence[p.Infra.CodegenFilePlan]]
        planned: list[p.Infra.CodegenFilePlan] = []
        # The pyproject plans first: renders that derive from its requirements
        # (the dependabot cooldown exclusion) read the planned bytes.
        for entry, destination in sorted(
            scaffold_entries,
            key=lambda item: item[1] != c.PYPROJECT_FILENAME,
        ):
            entry_plan = self._scaffold_entry_plan(
                entry=entry,
                destination=destination,
                render_inputs=render_inputs,
                context=context,
                planned_manifests=self._candidate_manifests(planned),
            )
            if entry_plan.failure:
                return result_type.from_failure(entry_plan)
            file_plan = entry_plan.value
            metadata = render_inputs.target.root / c.PYPROJECT_FILENAME
            if file_plan.path != metadata and any(
                item.path == metadata for item in planned
            ):
                file_plan = file_plan.model_copy(
                    update={
                        "tracking_dependencies": tuple(
                            dict.fromkeys((*file_plan.tracking_dependencies, metadata))
                        ),
                    },
                )
            planned.append(file_plan)
        return self._artifact_dependency_plans(
            render_inputs.codegen,
            render_inputs.target.root,
            planned,
        )

    def _validated_scaffold_targets(
        self,
        codegen: p.Infra.CodegenConfigSpec,
        root: Path,
        scaffold_entries: tuple[tuple[p.Infra.TemplateEntrySpec, str], ...],
    ) -> p.Result[bool]:
        """Validate every scaffold template source and destination path.

        One selection and one formatted path govern validation and planning.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        result_type = r[bool]
        seen_destinations: set[str] = set()
        for entry, destination in scaffold_entries:
            source = self._validated_template_source(
                codegen,
                entry,
                destination,
            )
            if source.failure:
                return result_type.from_failure(source)
            destination_check = self._validated_destination(
                root,
                destination,
                seen_destinations,
            )
            if destination_check.failure:
                return result_type.from_failure(destination_check)
            seen_destinations.add(destination)
        return result_type.ok(value=True)

    @staticmethod
    def _validated_template_source(
        codegen: p.Infra.CodegenConfigSpec,
        entry: p.Infra.TemplateEntrySpec,
        destination: str,
    ) -> p.Result[bool]:
        """Prove a render entry's template source exists inside its root.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        result_type = r[bool]
        if entry.source is None:
            return result_type.fail(
                f"render entry has no template source: {destination}",
            )
        source = u.Infra.codegen_artifact_source(codegen, entry)
        if not source.is_file():
            return result_type.fail(
                f"artifact source is missing: {entry.source}",
            )
        return result_type.ok(value=True)

    @staticmethod
    def _validated_destination(
        root: Path,
        destination: str,
        seen_destinations: set[str],
    ) -> p.Result[bool]:
        """Confine one template destination inside the root, without duplicates.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        result_type = r[bool]
        relative = Path(destination)
        if relative.is_absolute() or ".." in relative.parts:
            return result_type.fail(
                f"template destination escapes repository root: {destination}",
            )
        if destination in seen_destinations:
            return result_type.fail(
                f"duplicate template destination: {destination}",
            )
        path = root / relative
        if path.exists() and not path.is_file():
            return result_type.fail(
                f"template destination is not a regular file: {path}",
            )
        for parent in path.parents:
            if parent == root:
                break
            if parent.exists() and not parent.is_dir():
                return result_type.fail(
                    f"template destination parent is not a directory: {parent}",
                )
        return result_type.ok(value=True)

    def _with_planned_facade_rebinds(
        self,
        *,
        planned: tuple[p.Infra.CodegenFilePlan, ...],
        compose_stems: bool,
        scaffold_entries: tuple[tuple[p.Infra.TemplateEntrySpec, str], ...],
        render_inputs: m.Infra.CodegenRenderInputs,
    ) -> p.Result[Sequence[p.Infra.CodegenFilePlan]]:
        """Render the final pyproject over the sources the scaffold plans.

        The pyproject renders before the sources, but its first-party
        namespaces are facts of those sources: derived from the tree before
        publication it omits every facade the scaffold creates, and the next
        generation adds them. Once every source is planned, the scope is
        derived from the planned bytes and the pyproject is rendered once more
        with it; nothing rendered earlier reads that scope.

        Returns:
            The resulting ``p.Result[Sequence[p.Infra.CodegenFilePlan]]``.

        """
        result_type = r[Sequence[p.Infra.CodegenFilePlan]]
        pyproject_entry = next(
            (
                entry
                for entry, destination in scaffold_entries
                if destination == c.PYPROJECT_FILENAME
            ),
            None,
        )
        root = render_inputs.target.root
        projected = {plan.path: plan for plan in planned}
        with self._source_view(
            root,
            declared_files=tuple(projected.values()),
        ) as source_project:
            exports = FlextInfraCodegenLazyInit(
                repository_root=root,
                project_scope_roots=(root,),
                facts=self.state.lazy_init_plans,
            ).plan_files(source_project=source_project)
        if exports.failure:
            return result_type.from_failure(exports)
        projected.update((plan.path, plan) for plan in exports.value)
        if compose_stems:
            components = self._stem_components_with_exports(
                root, tuple(projected.values())
            )
            if components.failure:
                return result_type.from_failure(components)
            projected.update((plan.path, plan) for plan in components.value)
        planned = tuple(projected.values())
        if pyproject_entry is None:
            return result_type.ok(planned)
        with self._source_view(root, declared_files=planned) as source_project:
            tooling = render_inputs.tooling_runtime
            planned_inputs = render_inputs.model_copy(
                update={
                    "tooling_runtime": self.planned_source_tooling(
                        render_inputs, planned, source_project=source_project
                    ),
                }
            )
            if planned_inputs.tooling_runtime is tooling:
                return result_type.ok(planned)
            context = self._project_render_context(
                planned_inputs,
                planned_data_files=tuple(
                    destination for _, destination in scaffold_entries
                ),
            )
            if context.failure:
                return result_type.from_failure(context)
            final = self._scaffold_entry_plan(
                entry=pyproject_entry,
                destination=c.PYPROJECT_FILENAME,
                render_inputs=planned_inputs,
                context=context.value,
                planned_manifests=self._candidate_manifests(planned),
            )
            return final.map(
                lambda rendered: tuple(
                    rendered if plan.path == rendered.path else plan for plan in planned
                )
            )

    def _stem_components_with_exports(
        self, root: Path, planned: tuple[p.Infra.CodegenFilePlan, ...]
    ) -> p.Result[tuple[p.Infra.CodegenFilePlan, ...]]:
        """Compose new stems and their exports in the same source cohort.

        Returns:
            The composed candidate or its original planning failure.

        """
        components = self._component_projection(root, planned, selection=None)
        if components.failure:
            return components
        projected = {plan.path: plan for plan in (*planned, *components.value)}
        return self._projected_exports(root, tuple(projected.values())).map(
            lambda exports: tuple(
                {**projected, **{plan.path: plan for plan in exports}}.values()
            )
        )

    def _scaffold_entry_plan(
        self,
        *,
        entry: p.Infra.TemplateEntrySpec,
        destination: str,
        render_inputs: p.Infra.CodegenRenderInputs,
        context: p.Infra.ProjectRenderContext,
        planned_manifests: tuple[p.Infra.CodegenFilePlan, ...] = (),
    ) -> p.Result[p.Infra.CodegenFilePlan]:
        """Render one scaffold entry into its file plan.

        A rendered pyproject advances this operation's existing render state.

        Returns:
            The finalized entry's file plan.

        """
        result_type = r[p.Infra.CodegenFilePlan]
        root = render_inputs.target.root
        if entry.source is None:
            return result_type.fail(
                f"render entry has no template source: {destination}",
            )
        rendered = self._rendered_artifact_source(
            render_inputs,
            m.Infra.ArtifactRenderRoute.model_validate({
                "entry": (entry),
                "destination": (destination),
                "failure_prefix": (
                    "stage=templates "
                    f"repository={render_inputs.target.repository.name} "
                ),
                "project_context": (context),
                "planned_manifests": (planned_manifests),
            }),
        )
        if rendered.failure:
            return result_type.from_failure(rendered)
        rendered_content = (
            rendered.map(lambda payload: payload.rendered)
            if entry.source_kind == "resource"
            else self.compose_project_artifact(
                root,
                destination,
                rendered.value.rendered,
                render_inputs=render_inputs,
            )
        )
        if rendered_content.failure:
            return result_type.from_failure(rendered_content)
        names = None
        if destination == c.PYPROJECT_FILENAME:
            names = self.direct_sources(
                render_inputs,
                composed=rendered_content.value,
            )
            if names.failure:
                return result_type.from_failure(names)
        inputs = (
            *rendered.value.source_states,
            *(
                ()
                if entry.bootstrap_distribution is None
                else (
                    *render_inputs.workspace.inputs,
                    *(
                        state
                        for plan in planned_manifests
                        for state in (plan.before, *plan.inputs)
                    ),
                )
            ),
        )
        planned = (
            self.file_plan(
                root,
                destination,
                rendered_content.value,
                mode=render_inputs.codegen.modes.file_default,
                inputs=inputs,
            )
            if entry.ownership is None
            else self.owned_file_plan(
                root,
                destination,
                rendered_content.value,
                ownership=entry.ownership,
                inputs=inputs,
            )
        )
        if planned.success and names is not None:
            render_inputs.planned_direct_sources = names.value
        return planned


__all__: list[str] = ["FlextInfraCodegenConformScaffoldPlan"]
