"""Promote shared test behavior using its original Rope declaration identity.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping, MutableMapping, Sequence
from pathlib import Path

from flext_cli import u

from flext_infra import c, m, p
from flext_infra._utilities import (
    FlextInfraUtilitiesCodegenNamespace,
    FlextInfraUtilitiesProjectDiscovery,
    FlextInfraUtilitiesWorkspaceSnapshot,
)
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeClassMove,
    FlextInfraUtilitiesRopeCorePyModule,
    FlextInfraUtilitiesRopeModulePatch,
    FlextInfraUtilitiesRopeRuntimeModules,
    FlextInfraUtilitiesRopeRuntimeRefactors,
    FlextInfraUtilitiesRopeRuntimeTypes,
)
from flext_infra._utilities._semantic_cutover import (
    FlextInfraUtilitiesSemanticHelperReferences,
)
from flext_infra._utilities._semantic_cutover.declaration_relocation import (
    FlextInfraUtilitiesSemanticDeclarationRelocation,
)


class FlextInfraUtilitiesSemanticTestHelpers(
    FlextInfraUtilitiesSemanticHelperReferences,
):
    """Discover shared test helpers and move them to their tier utilities owner."""

    @classmethod
    def _loose_helper_edits(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
    ) -> tuple[p.Infra.SemanticMigrationEdit, ...]:
        """Relocate every loose helper outside the utilities family to ``u``.

        Returns:
            The complete source edits for the relocations, including new modules.

        """
        editable = {
            path.resolve(): source
            for path, source in sources.items()
            if not source.startswith(c.Infra.AUTOGEN_MARKER)
        }
        if not editable:
            return ()
        repository_root = Path(workspace.repository_root).resolve()
        working = dict(sources)
        changes: MutableMapping[Path, list[str]] = {}
        refused: set[tuple[Path, str]] = set()
        state = (working, editable, changes, refused)
        for path in sorted(editable):
            if path.is_relative_to(repository_root):
                cls._relocate_path_helpers(workspace, path, state)
        return tuple(
            m.Infra.SemanticMigrationEdit(
                file_path=path,
                original_source=sources.get(path),
                updated_source=working[path],
                changes=tuple(operations),
            )
            for path, operations in sorted(changes.items())
            if sources.get(path) != working[path]
        )

    @classmethod
    def _relocate_path_helpers(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        path: Path,
        state: tuple[
            MutableMapping[Path, str],
            MutableMapping[Path, str],
            MutableMapping[Path, list[str]],
            set[tuple[Path, str]],
        ],
    ) -> None:
        """Relocate every non-exempt top-level helper of one module."""
        working = state[0]
        while cls._has_loose_function(working[path]):
            if not cls._relocate_one_helper(workspace, path, state):
                break

    @classmethod
    def _relocate_one_helper(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        path: Path,
        state: tuple[
            MutableMapping[Path, str],
            MutableMapping[Path, str],
            MutableMapping[Path, list[str]],
            set[tuple[Path, str]],
        ],
    ) -> bool:
        """Relocate the first non-exempt helper of one module.

        Returns:
            Whether another declaration was inspected or relocated.

        """
        working, editable, changes, refused = state
        destination = cls._loose_helper_destination(workspace, path)
        if destination is None:
            return False
        initializer = destination.parent / c.Infra.INIT_PY
        created_initializer = initializer not in working
        if created_initializer:
            working[initializer] = cls._utility_initializer_seed()
            editable[initializer] = working[initializer]
        if destination not in working:
            working[destination] = cls._utility_module_seed()
            editable[destination] = working[destination]
        with FlextInfraUtilitiesWorkspaceSnapshot.workspace_planned_source_view(
            workspace.rope_project,
            working,
        ) as project:
            declaration = cls._next_loose_helper(project, path, refused)
            if declaration is None:
                return False
            name, line = declaration
            try:
                module = FlextInfraUtilitiesRopeCorePyModule.resolve_pymodule(
                    project,
                    FlextInfraUtilitiesRopeRuntimeModules.file_resource_at(
                        project, path
                    ),
                )
                scope = next(
                    child
                    for child in module.get_scope().get_scopes()
                    if child.get_kind() == "Function"
                    and child.pyobject.get_name() == name
                    and child.get_start() == line
                )
                required_imports = cls._used_import_statements(
                    project, module, scope, working[path]
                )
                quoted = any(
                    f"'{name}" in source or f'"{name}' in source
                    for item, source in working.items()
                    if item in {path, destination} or name in source
                )
                planned = cls._helper_move_plan(
                    m.Infra.ClassMoveRequest(
                        rope_project=project,
                        source_file=path,
                        target_file=destination,
                        class_name=name,
                        line=line,
                        apply=False,
                    ),
                    sources={
                        item: working[item]
                        for item in sorted(editable)
                        if item in {path, destination} or name in working[item]
                    },
                    quoted=quoted,
                )
                cls._commit_helper_edits(
                    workspace,
                    (path, destination, name, planned, required_imports),
                    state,
                )
                if created_initializer:
                    changes.setdefault(initializer, []).append(
                        "created utility package initializer"
                    )
            except ValueError as error:
                refused.add((path, name))
                u.Cli.warning(
                    f"mod: loose helper relocation refused {path}:{name}: {error}"
                )
        return True

    @classmethod
    def _commit_helper_edits(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        move: tuple[
            Path,
            Path,
            str,
            tuple[p.Infra.SemanticMigrationEdit, ...],
            tuple[p.Infra.RopeImportInfo, ...],
        ],
        state: tuple[
            MutableMapping[Path, str],
            MutableMapping[Path, str],
            MutableMapping[Path, list[str]],
            set[tuple[Path, str]],
        ],
    ) -> None:
        """Publish one helper move only after its import graph is proven safe.

        Raises:
            ValueError: If the move does not remove its declaration or introduces
                a runtime import cycle.

        """
        working, editable, changes, _refused = state
        path, destination, name, planned, required_imports = move
        if not any(edit.file_path == path for edit in planned):
            msg = f"loose helper move did not remove its declaration: {path}:{name}"
            raise ValueError(msg)
        candidate = dict(working)
        for edit in planned:
            candidate[edit.file_path] = edit.updated_source
        candidate[destination] = cls._with_helper_imports(
            workspace, destination, required_imports, candidate
        )
        if cls._may_export_alias(candidate[path], name):
            cls._remove_moved_helper_export(workspace, path, name, candidate)
        public_name = cls._public_helper_name(name)
        if public_name != name:
            cls._rename_helper_in_candidate(
                workspace, destination, name, public_name, candidate
            )
        FlextInfraUtilitiesSemanticDeclarationRelocation.preflight_semantic_import_graph(
            workspace, working, candidate
        )
        touched = {
            item
            for item, source in candidate.items()
            if working.get(item) != source
        }
        for changed_path in sorted(touched):
            working[changed_path] = candidate[changed_path]
            editable[changed_path] = candidate[changed_path]
            changes.setdefault(changed_path, []).append(
                f"relocated loose helper {public_name} from {path.name}"
            )

    @staticmethod
    def _public_helper_name(name: str) -> str:
        """Return the public family name of a relocated helper.

        Returns:
            The name without a leading privacy underscore.

        """
        if name.startswith("_") and not name.startswith("__"):
            return name.lstrip("_") or name
        return name

    @staticmethod
    def _used_import_statements(
        project: p.Infra.RopeProject,
        module: p.Infra.RopePyModule,
        scope: p.Infra.RopeScope,
        source: str,
    ) -> tuple[p.Infra.RopeImportInfo, ...]:
        """Return the origin imports a relocated helper still reads.

        Returns:
            The import records needed by the moved function.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        used = FlextInfraUtilitiesSemanticDeclarationRelocation.payload_loaded_names(
            project, module, scope, source
        )
        selected: list[p.Infra.RopeImportInfo] = []
        for information in (
            FlextInfraUtilitiesSemanticDeclarationRelocation.native_import_infos(
                project, module
            )
        ):
            aliases = tuple(
                (imported, alias)
                for imported, alias in information.names_and_aliases
                if (alias or imported.split(".")[0]) in used
            )
            if not aliases:
                continue
            selected.append(
                runtime.from_import(information.module_name, information.level, aliases)
                if isinstance(information, p.Infra.RopeFromImport)
                else runtime.normal_import(aliases)
            )
        return tuple(selected)

    @staticmethod
    def _with_helper_imports(
        workspace: p.Infra.RopeWorkspaceDsl,
        destination: Path,
        required: tuple[p.Infra.RopeImportInfo, ...],
        candidate: Mapping[Path, str],
    ) -> str:
        """Add the helper's required origin imports to its destination module.

        Returns:
            The destination source with its imports organized.

        """
        if not required:
            return candidate[destination]
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        with FlextInfraUtilitiesWorkspaceSnapshot.workspace_planned_source_view(
            workspace.rope_project, candidate
        ) as project:
            module = FlextInfraUtilitiesRopeCorePyModule.resolve_pymodule(
                project,
                runtime.file_resource_at(project, destination),
            )
            organized = runtime.module_imports_for_pymodule(project, module)
            for information in required:
                organized.add_import(information)
            return organized.get_changed_source()

    @classmethod
    def _rename_helper_in_candidate(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        destination: Path,
        name: str,
        public_name: str,
        candidate: MutableMapping[Path, str],
    ) -> None:
        """Rename one relocated helper in the candidate and every consumer."""
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        with FlextInfraUtilitiesWorkspaceSnapshot.workspace_planned_source_view(
            workspace.rope_project, candidate
        ) as project:
            resource = runtime.file_resource_at(project, destination)
            module = FlextInfraUtilitiesRopeCorePyModule.resolve_pymodule(
                project, resource
            )
            scope = next(
                (
                    child
                    for child in module.get_scope().get_scopes()
                    if child.get_kind() == "Function"
                    and child.pyobject.get_name() == name
                ),
                None,
            )
            if scope is None:
                msg = f"relocated helper is absent before rename: {destination}:{name}"
                raise ValueError(msg)
            offset = FlextInfraUtilitiesRopeCorePyModule.find_identifier_offset_in_lines(
                candidate[destination].splitlines(keepends=True),
                line=scope.get_start(),
                symbol=name,
            )
            if offset is None:
                msg = f"relocated helper has no native identifier: {destination}:{name}"
                raise ValueError(msg)
            resources = tuple(
                runtime.file_resource_at(project, item)
                for item in sorted(candidate)
                if item.suffix == c.Infra.EXT_PYTHON
                and (item == destination or name in candidate[item])
            )
            renamed = FlextInfraUtilitiesRopeRuntimeRefactors.rename_changes(
                project,
                resource,
                offset,
                public_name,
                options=m.Infra.RopeRenameOptions(resources=resources),
            )
        for change in renamed.changes:
            if not isinstance(change, p.Infra.RopeChangeContents):
                msg = "relocated helper rename produced a non-content effect"
                raise TypeError(msg)
            changed_path = Path(change.resource.real_path).resolve()
            if changed_path in candidate:
                candidate[changed_path] = change.new_contents

    @classmethod
    def _remove_moved_helper_export(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        path: Path,
        name: str,
        candidate: MutableMapping[Path, str],
    ) -> None:
        """Drop a relocated helper from the original module's literal ``__all__``."""
        snapshot = FlextInfraUtilitiesWorkspaceSnapshot
        with snapshot.workspace_planned_source_view(
            workspace.rope_project, candidate
        ) as native:
            module = FlextInfraUtilitiesRopeCorePyModule.resolve_pymodule(
                native,
                FlextInfraUtilitiesRopeRuntimeModules.file_resource_at(
                    native,
                    path,
                ),
            )
            candidate[path] = (
                FlextInfraUtilitiesRopeModulePatch.remove_runtime_alias_export(
                    module, alias=name
                )
            )

    @staticmethod
    def _has_loose_function(source: str) -> bool:
        """Return whether the source text can hold a module-level function.

        This is only a cheap prefilter; the native Rope scope is the authority
        for electing a declaration.

        Returns:
            Whether any top-level ``def`` line exists.

        """
        return any(
            line.startswith(("def ", "async def ")) for line in source.splitlines()
        )

    @staticmethod
    def _may_export_alias(source: str, name: str) -> bool:
        """Return whether a source can export the moved helper in ``__all__``.

        Returns:
            Whether the literal export may mention the name.

        """
        return "__all__" in source and (f'"{name}"' in source or f"'{name}'" in source)

    @staticmethod
    def _loose_helper_destination(
        workspace: p.Infra.RopeWorkspaceDsl,
        path: Path,
    ) -> Path | None:
        """Return the tier utilities destination for a non-utilities module.

        Returns:
            The utilities module path, or ``None`` for the utilities family.

        """
        namespace = FlextInfraUtilitiesCodegenNamespace
        family = namespace.facade_family_of_source(path)
        utility = c.Infra.FacadeFamily.U
        if family == utility:
            return None
        project_root = FlextInfraUtilitiesProjectDiscovery.nearest_project_root(
            Path(workspace.repository_root).resolve(),
            path,
            source_project=workspace.rope_project,
        )
        if project_root is None:
            return None
        return FlextInfraUtilitiesRopeClassMove.family_declaration_target_file(
            project_root=project_root,
            source_file=path,
            family=utility,
        )

    @classmethod
    def _next_loose_helper(
        cls,
        project: p.Infra.RopeProject,
        path: Path,
        refused: set[tuple[Path, str]],
    ) -> tuple[str, int] | None:
        """Return the first non-exempt loose function declaration of a module.

        Returns:
            The helper name and line, or ``None`` when no helper remains.

        """
        module = FlextInfraUtilitiesRopeCorePyModule.resolve_pymodule(
            project,
            FlextInfraUtilitiesRopeRuntimeModules.file_resource_at(project, path),
        )
        if not FlextInfraUtilitiesRopeRuntimeTypes.source_module(module):
            return None
        for scope in sorted(
            (
                child
                for child in module.get_scope().get_scopes()
                if child.get_kind() == "Function"
            ),
            key=lambda item: item.get_start(),
            reverse=True,
        ):
            name = scope.pyobject.get_name()
            if (path, name) in refused or cls._helper_is_exempt(
                project, module, path, scope
            ):
                continue
            return name, scope.get_start()
        return None

    @classmethod
    def _helper_is_exempt(
        cls,
        project: p.Infra.RopeProject,
        module: p.Infra.RopePyModule,
        path: Path,
        scope: p.Infra.RopeScope,
    ) -> bool:
        """Return whether one loose function belongs to a closed exception.

        Returns:
            Whether the declaration is exempt from the helper-to-utilities rule.

        """
        name = scope.pyobject.get_name()
        if name == "main" or (name.startswith("__") and name.endswith("__")):
            return True
        if path.name == "lazy.py" and name in c.Infra.LAZY_BOOTSTRAP_HELPERS:
            return True
        if path.name == "conftest.py":
            return True
        if c.Infra.DIR_TESTS not in path.parts:
            return False
        return (
            "fixtures" in path.parts
            or name.startswith(("test_", "pytest_", "setup_", "teardown_"))
            or cls._pytest_function_decorated(project, module, scope)
        )

    @staticmethod
    def _utility_initializer_seed() -> str:
        """Return the generated initializer marker for a new utilities package.

        Returns:
            The initializer source text.

        """
        return (
            f"{c.Infra.AUTOGEN_HEADER}\n"
            '"""Utilities package for relocated helpers.\n\n'
            "Copyright (c) 2026 FLEXT Team. All rights reserved.\n"
            'SPDX-License-Identifier: MIT\n"""\n\n'
            "from __future__ import annotations\n"
        )

    @staticmethod
    def _utility_module_seed() -> str:
        """Return the minimal authored source for a new utility module.

        Returns:
            The module source text.

        """
        return (
            '"""Utilities for relocated helpers.\n\n'
            "Copyright (c) 2026 FLEXT Team. All rights reserved.\n"
            'SPDX-License-Identifier: MIT\n"""\n\n'
            "from __future__ import annotations\n\n"
        )

    @classmethod
    def _test_helper_edits(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
    ) -> tuple[p.Infra.SemanticMigrationEdit, ...]:
        editable = {
            path.resolve(): source
            for path, source in sources.items()
            if not source.startswith(c.Infra.AUTOGEN_MARKER)
        }
        candidates = tuple(
            path
            for path in sorted(editable)
            if path.is_relative_to(workspace.repository_root)
            and c.Infra.DIR_TESTS in path.parts
            and (
                workspace.convention(path).module_policy.is_fixture_module
                or (path.stem.startswith("_") and path.stem != "__init__")
            )
        )
        if not candidates:
            return ()
        working = dict(sources)
        changes: MutableMapping[Path, list[str]] = {}
        for path in candidates:
            while True:
                with FlextInfraUtilitiesWorkspaceSnapshot.workspace_planned_source_view(
                    workspace.rope_project, working
                ) as project:
                    move = cls._shared_helper_move(
                        workspace,
                        project,
                        path,
                        working,
                        frozenset(editable),
                    )
                    if move is None:
                        break
                    planned = cls._helper_move_plan(
                        move,
                        sources={path: working[path] for path in editable},
                    )
                    if not any(edit.file_path == path for edit in planned):
                        msg = (
                            f"shared test helper move did not remove "
                            f"its declaration: {path}"
                        )
                        raise ValueError(msg)
                    for edit in planned:
                        working[edit.file_path] = edit.updated_source
                        changes.setdefault(edit.file_path, []).extend(edit.changes)
                    snapshot = FlextInfraUtilitiesWorkspaceSnapshot
                    with snapshot.workspace_candidate_project(
                        workspace.repository_root,
                        planned_sources=working,
                        source_project=project,
                    ) as native:
                        module = FlextInfraUtilitiesRopeCorePyModule.resolve_pymodule(
                            native,
                            FlextInfraUtilitiesRopeRuntimeModules.file_resource_at(
                                native, path
                            ),
                        )
                        working[path] = (
                            FlextInfraUtilitiesRopeModulePatch.remove_runtime_alias_export(
                                module, alias=move.class_name
                            )
                        )
        return tuple(
            m.Infra.SemanticMigrationEdit(
                file_path=path,
                original_source=sources[path],
                updated_source=working[path],
                changes=tuple(operations),
            )
            for path, operations in sorted(changes.items())
            if sources[path] != working[path]
        )

    @classmethod
    def _shared_helper_move(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        project: p.Infra.RopeProject,
        path: Path,
        sources: Mapping[Path, str],
        editable: frozenset[Path],
    ) -> p.Infra.ClassMoveRequest | None:
        """Elect the shared helper declaration one file moves under.

        Returns:
            The elected class-move request, or none when nothing moves.

        """
        root = Path(project.root.real_path)
        resources = tuple(
            project.get_resource(item.relative_to(root).as_posix())
            for item in sorted(editable)
        )
        module = FlextInfraUtilitiesRopeCorePyModule.resolve_pymodule(
            project, project.get_file(path.relative_to(root).as_posix())
        )
        fixture = cls._fixture_move(project, path, module, sources)
        if fixture is not None:
            return fixture
        return cls._shared_declaration_move(
            project, path, sources, resources, (workspace, sources, module)
        )

    @classmethod
    def _shared_declaration_move(
        cls,
        project: p.Infra.RopeProject,
        path: Path,
        sources: Mapping[Path, str],
        resources: Sequence[p.Infra.RopeResource],
        owner_context: tuple[
            p.Infra.RopeWorkspaceDsl, Mapping[Path, str], p.Infra.RopePyModule
        ],
    ) -> p.Infra.ClassMoveRequest | None:
        """Elect one shared class or function declaration for the utilities move.

        Returns:
            The elected class-move request, or none when nothing is shared.

        Raises:
            ValueError: If a shared declaration lost its identifier or target.

        """
        module = owner_context[2]
        for declaration in (
            scope
            for scope in module.get_scope().get_scopes()
            if scope.get_kind() in {"Class", "Function"}
        ):
            name = declaration.pyobject.get_name()
            members = (declaration, *cls._helper_callable_scopes(declaration))
            behavior = any(member.get_kind() == "Function" for member in members)
            if any(
                member.pyobject.get_name().startswith(
                    c.Infra.NAMESPACE_PYTEST_MODULE_PREFIX
                )
                for member in members
                if member.get_kind() == "Function"
            ):
                continue
            offset = (
                FlextInfraUtilitiesRopeCorePyModule.find_identifier_offset_in_lines
            )(
                sources[path].splitlines(keepends=True),
                line=declaration.get_start(),
                symbol=name,
            )
            if offset is None:
                msg = f"shared helper declaration has no identifier: {path}:{name}"
                raise ValueError(msg)
            references = FlextInfraUtilitiesRopeRuntimeModules.runtime_find_occurrences(
                project,
                project.get_resource(
                    path.relative_to(Path(project.root.real_path)).as_posix()
                ),
                offset,
                resources=resources,
                options=m.Infra.RopeOccurrenceOptions(in_hierarchy=False, unsure=False),
            )
            if not any(
                reference.resource is not None
                and Path(reference.resource.real_path).resolve() != path
                for reference in references
            ):
                continue
            return cls._destination_class_move(
                owner_context, project, path, declaration, "u" if behavior else "m"
            )
        return None

    @classmethod
    def _destination_class_move(
        cls,
        owner_context: tuple[
            p.Infra.RopeWorkspaceDsl, Mapping[Path, str], p.Infra.RopePyModule
        ],
        project: p.Infra.RopeProject,
        path: Path,
        declaration: p.Infra.RopeScope,
        letter: str,
    ) -> p.Infra.ClassMoveRequest | None:
        """Bind one shared declaration's move into the tests utilities owner.

        Returns:
            The class-move request into the elected owner surface, or ``None`` when
            a tier has no writable authored owner.

        Raises:
            ValueError: If the destination already binds the name without moving.

        """
        workspace, sources, _module = owner_context
        root = Path(project.root.real_path)
        name = declaration.pyobject.get_name()
        resource = project.get_resource(path.relative_to(root).as_posix())
        target = cls._test_utilities_owner(workspace, path, sources, letter=letter)
        if target is None:
            return None
        target_resource = project.get_resource(target.relative_to(root).as_posix())
        target_module = FlextInfraUtilitiesRopeCorePyModule.resolve_pymodule(
            project, target_resource
        )
        if name in target_module.get_attributes() and not (
            cls._destination_imports_moving_declaration(
                project, resource, name, target_module.get_attribute(name)
            )
        ):
            msg = f"shared helper destination already binds {name}: {target}"
            raise ValueError(msg)
        return m.Infra.ClassMoveRequest(
            rope_project=project,
            source_file=path,
            target_file=target,
            class_name=name,
            line=declaration.get_start(),
            apply=False,
        )

    @classmethod
    def _fixture_move(
        cls,
        project: p.Infra.RopeProject,
        path: Path,
        module: p.Infra.RopePyModule,
        sources: Mapping[Path, str],
    ) -> p.Infra.ClassMoveRequest | None:
        """Elect pytest fixture declarations by native decorator binding identity.

        Returns:
            The elected class-move request, or none when no fixture declares.

        Raises:
            ValueError: If a fixture decorator has no declaration owner.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        declarations = tuple(module.get_scope().get_scopes())
        functions = tuple(
            scope for scope in declarations if scope.get_kind() == "Function"
        )
        if not functions:
            return None
        fixture_binding = project.get_module("pytest").get_attribute("fixture")
        fragments = module.get_source_binding_index().fragments
        for fragment in fragments:
            if (
                fragment.context.role != "decorator"
                or fragment.context.structural_scope is not module.get_scope()
            ):
                continue
            binding = runtime.expression_name(
                fragment.context.environment,
                module.source_code[fragment.start : fragment.end],
            )
            if binding is None or not runtime.same_name(binding, fixture_binding):
                continue
            line = module.lines.get_line_number(fragment.start)
            owners = tuple(
                scope
                for scope in declarations
                if scope.get_start() > line
                and scope.parent is fragment.context.structural_scope
            )
            if not owners:
                msg = (
                    f"fixture decorator has no native declaration owner: {path}:{line}"
                )
                raise ValueError(msg)
            owner = min(owners, key=lambda scope: scope.get_start())
            if owner.get_kind() != "Function":
                msg = f"fixture decorator owner is not a function: {path}:{line}"
                raise ValueError(msg)
            target = next(
                (
                    parent / "conftest.py"
                    for parent in path.parents
                    if parent / "conftest.py" in sources
                ),
                None,
            )
            if target is None:
                msg = f"fixture declaration has no existing conftest owner: {path}"
                raise ValueError(msg)
            name = owner.pyobject.get_name()
            target_resource = project.get_resource(
                target.relative_to(Path(project.root.real_path)).as_posix()
            )
            destination = FlextInfraUtilitiesRopeCorePyModule.resolve_pymodule(
                project, target_resource
            )
            if name in destination.get_attributes():
                msg = f"fixture destination already binds {name}: {target}"
                raise ValueError(msg)
            return m.Infra.ClassMoveRequest(
                rope_project=project,
                source_file=path,
                target_file=target,
                class_name=name,
                line=owner.get_start(),
                apply=False,
            )
        return None

    @classmethod
    def _helper_callable_scopes(
        cls, scope: p.Infra.RopeScope
    ) -> tuple[p.Infra.RopeScope, ...]:
        """Traverse source-owned scopes without exposing syntax nodes.

        Returns:
            Every descendant scope, depth-first, including each child itself.

        """
        return tuple(
            descendant
            for child in scope.get_scopes()
            for descendant in (child, *cls._helper_callable_scopes(child))
        )

    @staticmethod
    def _destination_imports_moving_declaration(
        project: p.Infra.RopeProject,
        source: p.Infra.RopeResource,
        name: str,
        bound: p.Infra.RopePyName,
    ) -> bool:
        """Return whether this binding imports the declaration being moved.

        Returns:
            The resulting ``bool``.

        """
        if (
            not isinstance(bound, p.Infra.RopeImportedName)
            or bound.imported_name != name
        ):
            return False
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        expected = FlextInfraUtilitiesRopeCorePyModule.resolve_pymodule(
            project, source
        ).get_attribute(name)
        return runtime.same_name(expected, bound) and (
            runtime.imported_module_path(project, bound)
            == Path(source.real_path).resolve()
        )

    @staticmethod
    def _test_utilities_owner(
        workspace: p.Infra.RopeWorkspaceDsl,
        path: Path,
        sources: Mapping[Path, str],
        *,
        letter: str = "u",
    ) -> Path | None:
        """Elect the unique declared behavior or payload facade in this tier.

        Returns:
            The resulting ``Path``, or ``None`` when the tier has no authored facade.

        Raises:
            ValueError: If shared test helper has competing utilities facades.

        """
        prefix = workspace.convention(path).module_policy.project_prefix
        owners = tuple(
            candidate
            for candidate, source in sources.items()
            if candidate.parent in path.parents
            and not source.startswith(c.Infra.AUTOGEN_MARKER)
            and (policy := workspace.convention(candidate).module_policy).expected_alias
            == letter
            and policy.project_prefix == prefix
            and policy.is_internal_namespace
        )
        if not owners:
            return None
        if len(owners) != 1:
            msg = (
                f"shared test helper requires one {letter} facade: {path}; "
                f"owners={owners}"
            )
            raise ValueError(msg)
        return owners[0]


__all__: list[str] = ["FlextInfraUtilitiesSemanticTestHelpers"]
