"""Lazy-init ``__init__.py`` planning orchestrator (PEP 562).

Binds the run's source view, indexes each selected repository, and delegates
planning, letter election and rendering to the ``u.Infra.lazy_init_*``
owners; publication belongs to the shared publisher.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import time
from collections.abc import Callable, Generator, Mapping, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Annotated, cast, override

from flext_infra import c, m, p, r, u
from flext_infra._models import FlextInfraModelsMixins
from flext_infra._models._codegen import (
    FlextInfraModelsCodegenLazyInit,
    FlextInfraModelsCodegenTransaction,
)
from flext_infra._protocols import FlextInfraProtocolsWorkspaceSnapshot
from flext_infra._utilities import (
    FlextInfraUtilitiesCodegenFilePlan,
    FlextInfraUtilitiesCodegenNamespace,
    FlextInfraUtilitiesLazyInitPlan,
    FlextInfraUtilitiesLazyInitRender,
    FlextInfraUtilitiesProjectDiscovery,
    FlextInfraUtilitiesWorkspaceSnapshot,
)
from flext_infra._utilities._rope._analysis import (
    FlextInfraUtilitiesRopeAnalysisWorkspace,
)
from flext_infra._utilities.generation_inventory import (
    FlextInfraGenerationInventory,
    FlextInfraUtilitiesGenerationInventory,
)
from flext_infra._utilities.generation_python_model import FlextInfraGenerationPythonModel
from flext_infra.codegen import FlextInfraCodegenExecution
from flext_infra.deps.phases import FlextInfraToolTablesPhase


class FlextInfraCodegenLazyInit(
    FlextInfraCodegenExecution[bool],
    FlextInfraModelsMixins.ModuleSelectionMixin,
):
    """Plan every generated ``__init__.py`` of the selected repositories."""

    project_scope_roots: Annotated[
        Sequence[Path] | None,
        m.Field(
            description=(
                "Repository roots selected by conformance; None plans every "
                "package of the repository root"
            ),
        ),
    ] = None

    @classmethod
    def plan_candidate(
        cls,
        root: Path,
        *,
        declared_files: tuple[p.Infra.CodegenFilePlan, ...],
        snapshot: FlextInfraProtocolsWorkspaceSnapshot.WorkspaceSnapshot | None = None,
        inventory: FlextInfraGenerationInventory | None = None,
        selection: tuple[Path, c.Infra.FacadeFamily | None] | None = None,
    ) -> p.Result[tuple[p.Infra.CodegenFilePlan, ...]]:
        """Plan this candidate's exports through the existing public initializer.

        A selected facade retains its package and private-family projections,
        plus initializer consumers already changed by authenticated native moves.
        A selected package retains its descendants and affected native consumers;
        its absent family does not select every family in the repository.
        None preserves the complete repository planning contract.
        The snapshot retains ownership of the native project; the candidate
        borrows it only for this scoped initializer binding.

        Returns:
            The same initializer cohort for conformance and source composition.

        """
        if inventory is not None:
            def plan(module: str) -> p.Result[tuple[FlextInfraModelsCodegenTransaction.CodegenFilePlan, ...]]:
                return cls(repository_root=root, project_scope_roots=(root,), module=module).plan_generation(inventory=inventory)
            return cls._selected_plans(root, declared_files, inventory, set(inventory.sources), selection, plan)
        if snapshot is None:
            msg = "initializer planning requires a captured source view"
            raise ValueError(msg)
        with FlextInfraUtilitiesWorkspaceSnapshot.facade_source_project(
            root,
            declared_files=declared_files,
            source_project=snapshot.engine,
        ) as (
            project,
            sources,
        ):
            def native_plan(module: str) -> p.Result[tuple[FlextInfraModelsCodegenTransaction.CodegenFilePlan, ...]]:
                return cls(repository_root=root, project_scope_roots=(root,), module=module).plan_files(source_project=project, snapshot=snapshot)
            return cls._selected_plans(root, declared_files, project, set(sources), selection, native_plan)

    @staticmethod
    def _selected_plans(
        root: Path,
        declared_files: tuple[p.Infra.CodegenFilePlan, ...],
        project: FlextInfraProtocolsWorkspaceSnapshot.SourceReader,
        sources: set[Path],
        selection: tuple[Path, c.Infra.FacadeFamily | None] | None,
        plan: Callable[[str], p.Result[tuple[FlextInfraModelsCodegenTransaction.CodegenFilePlan, ...]]],
    ) -> p.Result[tuple[FlextInfraModelsCodegenTransaction.CodegenFilePlan, ...]]:
        """Limit the semantic initializer cohort to the elected family or package."""
        if selection is not None and selection[1] is None:
            destination = selection[0]
            consumers = {
                plan.path.parent / c.Infra.INIT_PY
                for plan in declared_files
                if plan.project == root
                and plan.path.suffix == c.Infra.EXT_PYTHON
                and FlextInfraUtilitiesCodegenFilePlan.codegen_file_requires_effect(
                    plan
                )
                and plan.path.parent / c.Infra.INIT_PY != destination
                and plan.path.parent / c.Infra.INIT_PY in sources
            }
            files: dict[
                Path, FlextInfraModelsCodegenTransaction.CodegenFilePlan
            ] = {}
            for target in sorted({destination, *consumers}):
                module = FlextInfraUtilitiesProjectDiscovery.module_name_for_file(
                    target, project_root=root, source_project=project
                )
                if not module:
                    return r[
                        tuple[
                            FlextInfraModelsCodegenTransaction.CodegenFilePlan, ...
                        ]
                    ].fail(f"selected initializer has no native package: {target}")
                planned = plan(module)
                if planned.failure:
                    return planned
                files.update(
                    (file.path, file)
                    for file in planned.value
                    if file.path.is_relative_to(destination.parent)
                    or file.path in consumers
                )
            return r[
                tuple[FlextInfraModelsCodegenTransaction.CodegenFilePlan, ...]
            ].ok(tuple(files[path] for path in sorted(files)))
        planned = plan("")
        if selection is None:
            return planned
        destination, family = selection
        family_root = (
            destination.parent
            if family is None
            else destination.parent
            / FlextInfraUtilitiesCodegenNamespace.facade_families()[
                family
            ].directory
        )
        consumers = {
            plan.path
            for plan in declared_files
            if plan.path.name == c.Infra.INIT_PY
            and FlextInfraUtilitiesCodegenFilePlan.codegen_file_requires_effect(
                plan
            )
        }

        def family_files(
            files: Sequence[FlextInfraModelsCodegenTransaction.CodegenFilePlan],
        ) -> tuple[FlextInfraModelsCodegenTransaction.CodegenFilePlan, ...]:
            return tuple(
                file
                for file in files
                if file.path.is_relative_to(family_root)
                or file.path == destination.parent / c.Infra.INIT_PY
                or file.path in consumers
            )

        return planned.map(family_files)

    @override
    def execute(self) -> p.Result[bool]:
        """Check lazy-init drift; publication belongs to conform.

        Returns:
            Success when every planned initializer matches its source.

        """
        planned = self.plan_files()
        if planned.failure:
            return r[bool].from_failure(planned)
        if not self.effective_dry_run:
            return r[bool].fail(c.Infra.LazyInitMessage.PUBLICATION_OWNED_BY_CONFORM)
        changed = tuple(
            str(plan.path)
            for plan in planned.value
            if FlextInfraUtilitiesCodegenFilePlan.codegen_file_requires_effect(plan)
        )
        if changed:
            return r[bool].fail(
                c.Infra.LazyInitMessage.DRIFT.format(
                    count=len(changed), paths=", ".join(changed)
                )
            )
        return r[bool].ok(value=True)

    def plan_files(
        self,
        *,
        source_project: FlextInfraProtocolsWorkspaceSnapshot.RopeProject | None = None,
        snapshot: FlextInfraProtocolsWorkspaceSnapshot.WorkspaceSnapshot | None = None,
    ) -> p.Result[tuple[FlextInfraModelsCodegenTransaction.CodegenFilePlan, ...]]:
        """Return the immutable initializer plans; publication belongs to conform.

        The index of every selected root is a view over the run snapshot's
        listing; a caller without a run snapshot gets one scoped to this plan.

        Returns:
            The initializer file plans sorted by path, or the first failure.

        """
        result_type = r[tuple[FlextInfraModelsCodegenTransaction.CodegenFilePlan, ...]]
        message = c.Infra.LazyInitMessage
        workspace = self.repository_root.resolve()
        started = time.monotonic()
        u.Cli.info(f"stage=lazy-init state=start root={workspace}")
        scoped = self.project_scope_roots is not None
        roots = tuple(
            sorted({root.resolve() for root in self.project_scope_roots or ()})
        ) or (workspace,)
        if not (
            workspace.is_dir()
            if source_project is None
            else source_project.source_query(workspace, "isdir")
        ):
            return result_type.fail(
                message.WORKSPACE_NOT_DIR.format(workspace=workspace)
            )
        with (
            self._source_view(workspace, source_project, roots) as view,
            self._run_snapshot(
                workspace, roots, snapshot, source_project=view
            ) as shared,
        ):
            invalid = next(
                (
                    root
                    for root in roots
                    if not root.is_relative_to(workspace)
                    or not view.source_query(root, "isdir")
                ),
                None,
            )
            if invalid is not None:
                return result_type.fail(
                    message.SCOPE_OUTSIDE.format(workspace=workspace, root=invalid)
                )
            indexes = {
                root: FlextInfraUtilitiesRopeAnalysisWorkspace.index_rope_workspace(
                    shared,
                    root,
                    project=None if view is shared.engine else view,
                    project_roots=(root,) if scoped else None,
                )
                for root in roots
            }
            return self._indexed_plans(
                indexes, workspace, scoped=scoped, started=started,
                make_run=lambda root, providers: FlextInfraUtilitiesLazyInitPlan.lazy_init_run(
                    view, indexes[root], root=root, scoped=scoped, overrides=(shared, providers)
                ),
            )

    def plan_generation(
        self,
        *,
        declared_files: tuple[p.Infra.CodegenFilePlan, ...] = (),
        inventory: FlextInfraGenerationInventory | None = None,
    ) -> p.Result[tuple[FlextInfraModelsCodegenTransaction.CodegenFilePlan, ...]]:
        """Plan initializers from captured declarations and installed import roots."""
        workspace = self.repository_root.resolve()
        started = time.monotonic()
        u.Cli.info(f"stage=lazy-init state=start root={workspace}")
        roots = tuple(sorted({root.resolve() for root in self.project_scope_roots or ()})) or (workspace,)
        scoped = self.project_scope_roots is not None
        if inventory is None:
            captured = FlextInfraUtilitiesGenerationInventory.generation_inventory(
                workspace, roots, declared_files=declared_files,
            )
            if captured.failure:
                return r[tuple[FlextInfraModelsCodegenTransaction.CodegenFilePlan, ...]].from_failure(captured)
            inventory = captured.value
        indexes = {}
        for root in roots:
            entries = []
            for source in inventory.sources.values():
                if source.member != root:
                    continue
                path = source.path
                package = FlextInfraUtilitiesProjectDiscovery.package_name_for_dir(
                    path.parent, project_root=root, source_project=inventory
                )
                entries.append(m.Infra.RopeModuleIndexEntry(
                    file_path=path, resource_path=path.relative_to(root).as_posix(),
                    module_name=source.module_name, package_name=package,
                    package_dir=path.parent, project_root=root,
                    is_package_init=path.name in {c.Infra.INIT_PY, c.Infra.INIT_PYI},
                ))
            indexes[root] = FlextInfraUtilitiesRopeAnalysisWorkspace.workspace_index_from_entries(root, entries)

        def make_run(root: Path, providers: Mapping[str, Path]) -> FlextInfraModelsCodegenLazyInit.LazyInitRun:
            model = FlextInfraModelsCodegenLazyInit.PythonModelRun(
                root=workspace, source_project=inventory,
                declarations=FlextInfraGenerationPythonModel(inventory, root),
                module_files={
                    source.module_name: source.path for source in inventory.sources.values()
                    if source.member == root and source.module_name and source.path.suffix == c.Infra.EXT_PYTHON
                },
                modules={}, project_notices={},
            )
            return FlextInfraUtilitiesLazyInitPlan.lazy_init_model_run(
                model, indexes[root], root=root, scoped=scoped, providers=providers
            )

        return self._indexed_plans(indexes, workspace, scoped=scoped, started=started, make_run=make_run)

    def _indexed_plans(
        self, indexes: Mapping[Path, p.Infra.RopeWorkspaceIndex], workspace: Path, *,
        scoped: bool, started: float,
        make_run: Callable[[Path, Mapping[str, Path]], FlextInfraModelsCodegenLazyInit.LazyInitRun],
    ) -> p.Result[tuple[FlextInfraModelsCodegenTransaction.CodegenFilePlan, ...]]:
        """Render the selected, already-indexed roots in stable order."""
        result_type = r[tuple[FlextInfraModelsCodegenTransaction.CodegenFilePlan, ...]]
        message = c.Infra.LazyInitMessage
        targets = self._targets(
            cast(
                Mapping[Path, FlextInfraModelsCodegenLazyInit.RopeWorkspaceIndex],
                indexes,
            ),
            scoped=scoped,
        )
        if targets.failure:
            return result_type.from_failure(targets)
        providers = {
            package: directory / c.Infra.INIT_PY
            for other_index in indexes.values()
            for package, directory in other_index.package_dir_by_name.items()
        }
        by_path: dict[Path, FlextInfraModelsCodegenTransaction.CodegenFilePlan] = {}
        for root, target in targets.value.items():
            planned = self._plan_root(make_run(root, providers), target)
            if planned.failure:
                return planned
            for file_plan in planned.value:
                if by_path.setdefault(file_plan.path, file_plan) != file_plan:
                    return result_type.fail(
                        message.CONFLICTING_PLANS.format(path=file_plan.path)
                    )
        files = tuple(by_path[path] for path in sorted(by_path))
        effects = sum(
            map(
                FlextInfraUtilitiesCodegenFilePlan.codegen_file_requires_effect,
                files,
            )
        )
        u.Cli.info(
            f"stage=lazy-init state=end root={workspace} "
            f"elapsed={time.monotonic() - started:.3f}s files={len(files)} "
            f"effects={effects}"
        )
        return result_type.ok(files)

    def _targets(
        self,
        indexes: Mapping[Path, FlextInfraModelsCodegenLazyInit.RopeWorkspaceIndex],
        *,
        scoped: bool,
    ) -> p.Result[Mapping[Path, Path | None]]:
        """Select each root's target package; ``None`` plans the whole root.

        Returns:
            The planned roots with their target, or an unresolved selection.

        """
        result_type = r[Mapping[Path, Path | None]]
        if not self.module:
            return result_type.ok(dict.fromkeys(indexes))
        found = {
            root: FlextInfraUtilitiesLazyInitPlan.lazy_init_target_dirs(
                index, root, module=self.module, scoped=scoped
            )
            for root, index in indexes.items()
        }
        selected = {root: dirs[0] for root, dirs in found.items() if dirs}
        if sum(map(len, found.values())) != 1:
            template = (
                c.Infra.LazyInitMessage.TARGET_AMBIGUOUS
                if selected
                else c.Infra.LazyInitMessage.TARGET_NOT_FOUND
            )
            return result_type.fail(template.format(module=self.module))
        return result_type.ok(selected)

    @staticmethod
    def _plan_root(
        run: FlextInfraModelsCodegenLazyInit.LazyInitRun,
        target: Path | None,
    ) -> p.Result[tuple[FlextInfraModelsCodegenTransaction.CodegenFilePlan, ...]]:
        """Plan and render one repository bottom-up from its source inventory.

        Returns:
            The repository's initializer file plans, or the first failure.

        """
        plans = FlextInfraUtilitiesLazyInitPlan.lazy_init_plan_root(run, target)
        if plans.failure:
            return r[
                tuple[FlextInfraModelsCodegenTransaction.CodegenFilePlan, ...]
            ].from_failure(plans)
        owners = {
            FlextInfraUtilitiesLazyInitRender.lazy_init_project_root(
                run.model, plan.context.pkg_dir
            )
            for plan in plans.value
        }
        return FlextInfraUtilitiesLazyInitPlan.lazy_init_file_plans(
            run,
            plans.value,
            first_party={
                owner: frozenset(
                    FlextInfraToolTablesPhase.first_party_namespaces(
                        path=owner, source_project=run.model.source_project
                    )
                )
                for owner in owners
            },
        )

    @staticmethod
    @contextmanager
    def _run_snapshot(
        workspace: Path,
        roots: tuple[Path, ...],
        snapshot: FlextInfraProtocolsWorkspaceSnapshot.WorkspaceSnapshot | None,
        source_project: (
            FlextInfraProtocolsWorkspaceSnapshot.RopeProject | None
        ) = None,
    ) -> Generator[FlextInfraProtocolsWorkspaceSnapshot.WorkspaceSnapshot]:
        """Bind the run's snapshot without replacing an injected one.

        The plan's source view is borrowed, so one native project serves both the
        stage's source reads and its snapshot instead of a second overlay project
        over the same roots.

        Yields:
            The injected snapshot, or one scoped to this plan.

        """
        if snapshot is not None:
            yield snapshot
            return
        with FlextInfraUtilitiesWorkspaceSnapshot.workspace_snapshot(
            workspace,
            tuple(dict.fromkeys((workspace, *roots))),
            source_project=source_project,
        ) as scoped:
            yield scoped

    @staticmethod
    @contextmanager
    def _source_view(
        workspace: Path,
        source_project: FlextInfraProtocolsWorkspaceSnapshot.RopeProject | None,
        roots: tuple[Path, ...],
    ) -> Generator[FlextInfraProtocolsWorkspaceSnapshot.RopeProject]:
        """Bind the run's source view without replacing an injected one.

        Yields:
            The source view every source is read through.

        Raises:
            ValueError: When the injected view does not cover the workspace.

        """
        if source_project is not None:
            if not workspace.is_relative_to(Path(source_project.root.real_path)):
                raise ValueError(c.Infra.LazyInitMessage.VIEW_OUTSIDE)
            yield source_project
            return
        with FlextInfraUtilitiesWorkspaceSnapshot.facade_source_project(
            workspace,
            project_roots=tuple(
                root for root in roots if root.is_relative_to(workspace)
            ),
        ) as (project, _):
            yield project


__all__: list[str] = ["FlextInfraCodegenLazyInit"]
