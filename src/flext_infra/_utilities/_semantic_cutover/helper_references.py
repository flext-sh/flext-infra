"""Keep original type bindings alive through Rope's immutable class move.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping, MutableMapping, Sequence
from pathlib import Path

from flext_infra import m, p
from flext_infra._utilities import FlextInfraUtilitiesWorkspaceSnapshot
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeClassMove,
    FlextInfraUtilitiesRopeCore,
    FlextInfraUtilitiesRopeRuntimeModules,
    FlextInfraUtilitiesRopeRuntimeTypes,
)
from flext_infra._utilities._semantic_cutover import (
    FlextInfraUtilitiesTypesSemanticNesting,
)


class FlextInfraUtilitiesSemanticHelperReferences(
    FlextInfraUtilitiesTypesSemanticNesting,
):
    """Plan quoted references while the declaration still has its original identity."""

    @classmethod
    def _prepared_helper_source(
        cls,
        move: p.Infra.ResolvedClassMove,
        project: p.Infra.RopeProject,
        path: Path,
        source: str,
        *,
        protected: tuple[int, int] | None,
    ) -> tuple[str, str | None]:
        """Return one file's helper-prepared source and its quoted binding.

        Returns:
            The resulting ``(prepared source, quoted expression)`` pair.

        Raises:
            ValueError: If quoted helper import changed its elected binding.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        root = Path(project.root.real_path)
        resource = project.get_resource(path.relative_to(root).as_posix())
        module = FlextInfraUtilitiesRopeCore.resolve_pymodule(
            project,
            FlextInfraUtilitiesRopeRuntimeTypes.require_file_resource(
                resource, resource.path
            ),
        )
        updated, expression = cls._moved_quoted_source(
            move,
            resource,
            source,
            protected=protected,
        )
        if expression is not None and path != move.request.target_file:
            changed = runtime.build_string_module(project, updated, resource=resource)
            updated, binding = runtime.import_binding(
                project,
                changed,
                move.target_module,
                move.request.class_name,
            )
            if binding != expression:
                msg = f"quoted helper import changed its elected binding: {path}"
                raise ValueError(msg)
        return cls._original_helper_imports(move, resource, updated, module), expression

    @classmethod
    def _helper_move_plan(
        cls,
        request: p.Infra.ClassMoveRequest,
        *,
        sources: Mapping[Path, str],
        quoted: bool = True,
    ) -> tuple[p.Infra.SemanticMigrationEdit, ...]:

        project = request.rope_project
        root = Path(project.root.real_path)
        origin = FlextInfraUtilitiesRopeCore.resolve_pymodule(
            project,
            project.get_resource(request.source_file.relative_to(root).as_posix()),
        )
        expected = origin.get_attribute(request.class_name)
        target = FlextInfraUtilitiesRopeCore.resolve_pymodule(
            project,
            project.get_resource(request.target_file.relative_to(root).as_posix()),
        )
        move = m.Infra.ResolvedClassMove.model_validate({
            "request": (request),
            "declaration": (expected),
            "origin_module": (origin.get_name()),
            "target_module": (target.get_name()),
        })
        declaration = cls._helper_declaration_scope(origin, request.class_name)
        prepared = dict(sources)
        quoted_imports: MutableMapping[Path, str] = {}
        for path, source in sources.items():
            if quoted:
                updated, expression = cls._prepared_helper_source(
                    move,
                    project,
                    path,
                    source,
                    protected=(declaration.get_start(), declaration.get_end())
                    if path == request.source_file
                    else None,
                )
            else:
                updated, expression = source, None
            if expression is not None and path != request.target_file:
                quoted_imports[path] = expression
            prepared[path] = updated
        cls._move_prepared_helper(move, prepared, quoted_imports)
        return tuple(
            m.Infra.SemanticMigrationEdit(
                file_path=path,
                original_source=source,
                updated_source=prepared[path],
                changes=(f"Rope moved {request.class_name} and its bound references",),
            )
            for path, source in sources.items()
            if source != prepared[path]
        )

    @staticmethod
    def _move_prepared_helper(
        move: p.Infra.ResolvedClassMove,
        prepared: MutableMapping[Path, str],
        quoted_imports: Mapping[Path, str],
    ) -> None:
        """Move the declaration in its prepared view and retain quoted imports.

        Raises:
            ValueError: If moved helper import changed its quoted binding.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        request = move.request
        root = Path(request.rope_project.root.real_path)
        with FlextInfraUtilitiesWorkspaceSnapshot.workspace_planned_source_view(
            request.rope_project, prepared
        ) as snapshot:
            origin = runtime.build_string_module(
                snapshot,
                prepared[request.source_file],
                resource=snapshot.get_resource(
                    request.source_file.relative_to(root).as_posix()
                ),
            )
            line = (
                FlextInfraUtilitiesSemanticHelperReferences._helper_declaration_scope(
                    origin, request.class_name
                ).get_start()
            )
            moved = FlextInfraUtilitiesRopeClassMove.plan_class_move(
                m.Infra.ClassMoveRequest(
                    rope_project=snapshot,
                    source_file=request.source_file,
                    target_file=request.target_file,
                    class_name=request.class_name,
                    line=line,
                    apply=False,
                ),
                sources=prepared,
            )
            for edit in moved:
                prepared[edit.file_path] = edit.updated_source
            target_resource = snapshot.get_resource(
                request.target_file.relative_to(root).as_posix(),
            )
            prepared[request.target_file] = (
                FlextInfraUtilitiesSemanticHelperReferences._without_self_bindings(
                    snapshot,
                    target_resource,
                    prepared[request.target_file],
                )
            )
            for path, expression in quoted_imports.items():
                resource = snapshot.get_resource(path.relative_to(root).as_posix())
                module = runtime.build_string_module(
                    snapshot,
                    prepared[path],
                    resource=resource,
                )
                prepared[path], binding = runtime.import_binding(
                    snapshot,
                    module,
                    move.target_module,
                    request.class_name,
                )
                if binding != expression:
                    msg = f"moved helper import changed its quoted binding: {path}"
                    raise ValueError(msg)
            FlextInfraUtilitiesSemanticHelperReferences._rebind_origin_imports(
                move,
                snapshot,
                prepared,
            )

    @staticmethod
    def _rebind_origin_imports(
        move: p.Infra.ResolvedClassMove,
        snapshot: p.Infra.RopeProject,
        prepared: MutableMapping[Path, str],
    ) -> None:
        """Point surviving origin imports at the moved declaration.

        Inspect native import records against the original snapshot identity,
        never against a surviving line's spelling or a post-move declaration.
        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        request = move.request
        root = Path(snapshot.root.real_path)
        origin = FlextInfraUtilitiesRopeCore.resolve_pymodule(
            snapshot,
            snapshot.get_resource(request.source_file.relative_to(root).as_posix()),
        )
        expected = origin.get_attribute(request.class_name)
        for path, source in prepared.items():
            resource = snapshot.get_resource(path.relative_to(root).as_posix())
            original = FlextInfraUtilitiesRopeCore.resolve_pymodule(snapshot, resource)
            module = runtime.build_string_module(snapshot, source, resource=resource)
            imports = runtime.module_imports_for_pymodule(snapshot, module)
            names = original.get_scope().get_names()
            moved: list[tuple[str, str | None]] = []
            for statement in tuple(imports.imports):
                info = statement.import_info
                if not isinstance(info, p.Infra.RopeFromImport):
                    continue
                kept, matched = (
                    FlextInfraUtilitiesSemanticHelperReferences._partition_helper_import(
                        info,
                        names,
                        expected,
                        request.class_name,
                    )
                )
                if not matched:
                    continue
                statement.import_info = runtime.from_import(
                    info.module_name,
                    info.level,
                    kept,
                )
                moved.extend(matched)
            if moved:
                imports.add_import(runtime.from_import(move.target_module, 0, moved))
                prepared[path] = imports.get_changed_source()

    @staticmethod
    def _without_self_bindings(
        project: p.Infra.RopeProject,
        resource: p.Infra.RopeResource,
        source: str,
    ) -> str:
        """Drop imports a destination owner already declares for itself.

        MoveGlobal carries the helper's own imports into the destination. When
        the destination is the owner of an imported name (the tier utilities
        module binding ``u``), that import re-enters the module being defined
        and cycles at runtime; the destination's own declaration is the binding
        its moved code resolves.

        Returns:
            The resulting ``str``.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        module = runtime.build_string_module(project, source, resource=resource)
        declared = {
            name
            for name, binding in module.get_scope().get_defined_names().items()
            if not isinstance(
                binding, (p.Infra.RopeImportedName, p.Infra.RopeImportedModule)
            )
        }
        imports = runtime.module_imports_for_pymodule(project, module)
        changed = False
        for statement in tuple(imports.imports):
            info = statement.import_info
            if not isinstance(info, p.Infra.RopeFromImport):
                continue
            kept = [
                (imported, alias)
                for imported, alias in info.names_and_aliases
                if (alias or imported) not in declared
            ]
            if len(kept) != len(info.names_and_aliases):
                statement.import_info = runtime.from_import(
                    info.module_name,
                    info.level,
                    kept,
                )
                changed = True
        return imports.get_changed_source() if changed else source

    @staticmethod
    def _helper_declaration_scope(
        module: p.Infra.RopeParsedModule, name: str
    ) -> p.Infra.RopeScope:
        """Require exactly one original declaration identity in the native scope.

        Returns:
            The unique class scope declaring the helper identity.

        Raises:
            ValueError: If the identity is declared zero or multiple times.

        """
        declarations = tuple(
            scope
            for scope in module.get_scope().get_scopes()
            if scope.get_kind() in {"Class", "Function"}
            and scope.pyobject.get_name() == name
        )
        if len(declarations) != 1:
            msg = (
                "shared helper requires one native declaration: "
                f"{module.get_name()}:{name}"
            )
            raise ValueError(msg)
        return declarations[0]

    @classmethod
    def _moved_quoted_source(
        cls,
        move: p.Infra.ResolvedClassMove,
        resource: p.Infra.RopeResource,
        source: str,
        *,
        protected: tuple[int, int] | None,
    ) -> tuple[str, str | None]:

        runtime = FlextInfraUtilitiesRopeRuntimeModules
        request = move.request
        project = request.rope_project
        module = FlextInfraUtilitiesRopeCore.resolve_pymodule(
            project,
            FlextInfraUtilitiesRopeRuntimeTypes.require_file_resource(
                resource, resource.path
            ),
        )
        expression: str | None = None

        def replacement(scope: p.Infra.RopeScope, value: str) -> str | None:
            nonlocal expression
            if not runtime.same_name(
                move.declaration,
                runtime.expression_name(scope, value),
            ):
                return None
            if expression is None:
                if Path(resource.real_path) == request.target_file:
                    expression = request.class_name
                else:
                    _, expression = runtime.import_binding(
                        project,
                        module,
                        move.target_module,
                        request.class_name,
                    )
            return cls.checked_type_reference(scope, expression)

        updated = cls.rewrite_quoted_types(
            (project, resource),
            source,
            replacement,
            protected=protected,
        )
        return (updated, expression)

    @classmethod
    def _original_helper_imports(
        cls,
        move: p.Infra.ResolvedClassMove,
        resource: p.Infra.RopeResource,
        source: str,
        original: p.Infra.RopePyModule,
    ) -> str:
        """Resolve reexports to the original declaration before MoveGlobal cuts it.

        Returns:
            The resulting ``str``.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        project = move.request.rope_project
        origin = move.origin_module
        module = runtime.build_string_module(project, source, resource=resource)
        imports = runtime.module_imports_for_pymodule(project, module)
        scope = original.get_scope()
        names = scope.get_names()
        moved: list[tuple[str, str | None]] = []
        for statement in tuple(imports.imports):
            info = statement.import_info
            if not isinstance(info, p.Infra.RopeFromImport) or (
                info.module_name == origin and info.level == 0
            ):
                continue
            kept, matched = cls._partition_helper_import(
                info,
                names,
                move.declaration,
                move.request.class_name,
            )
            moved.extend(matched)
            if len(kept) != len(info.names_and_aliases):
                statement.import_info = runtime.from_import(
                    info.module_name,
                    info.level,
                    kept,
                )
        if not moved:
            return source
        imports.add_import(runtime.from_import(origin, 0, moved))
        return imports.get_changed_source()

    @staticmethod
    def _partition_helper_import(
        info: p.Infra.RopeFromImport,
        names: Mapping[str, p.Infra.RopePyName],
        expected: p.Infra.RopePyName,
        name: str,
    ) -> tuple[
        Sequence[tuple[str, str | None]],
        Sequence[tuple[str, str | None]],
    ]:
        """Separate imports of this declaration from unrelated bindings.

        Returns:
            The resulting ``tuple[Sequence[tuple[str, str | None]],
                Sequence[tuple[str, str | None]]]``.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        kept: list[tuple[str, str | None]] = []
        moved: list[tuple[str, str | None]] = []
        for imported, alias in info.names_and_aliases:
            if imported == "*":
                kept.append((imported, alias))
                moved.extend(
                    (name, local if local != name else None)
                    for local, binding in names.items()
                    if isinstance(binding, p.Infra.RopeImportedName)
                    and binding.imported_module.module_name == info.module_name
                    and binding.imported_module.level == info.level
                    and runtime.same_name(expected, binding)
                )
                continue
            binding = names.get(alias or imported)
            if (
                isinstance(binding, p.Infra.RopeImportedName)
                and binding.imported_module.module_name == info.module_name
                and binding.imported_module.level == info.level
                and runtime.same_name(expected, binding)
            ):
                local = alias or imported
                moved.append((name, local if local != name else None))
            else:
                kept.append((imported, alias))
        return (kept, moved)


__all__: list[str] = ["FlextInfraUtilitiesSemanticHelperReferences"]
