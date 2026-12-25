"""Rope-backed import and rename operations.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
import re
from collections import defaultdict
from collections.abc import Callable, Mapping, MutableMapping, Sequence
from pathlib import Path
from typing import ClassVar

from flext_cli import u

from flext_infra import c, m, p, r, t
from flext_infra._models import FlextInfraModelsTransformers
from flext_infra._utilities import (
    FlextInfraUtilitiesProjectManagedArtifacts,
    FlextInfraUtilitiesProtectedEditLinting,
)
from flext_infra._utilities._pyproject import FlextInfraUtilitiesPyprojectConform
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeAnalysis,
    FlextInfraUtilitiesRopeCore,
    FlextInfraUtilitiesRopeRuntime,
    FlextInfraUtilitiesRopeRuntimeModules,
    FlextInfraUtilitiesRopeRuntimeTypes,
)
from flext_infra._utilities._semantic_cutover import (
    FlextInfraUtilitiesSemanticFamilyTypeReferences,
)


class FlextInfraUtilitiesRopeImports:
    """Rope-backed import organization and rename helpers."""

    # What stands before the import of a generated call: its signature and docs.
    _CALL_HEAD: ClassVar[re.Pattern[str]] = re.compile(
        r'( *)def .*?:\n(?:\1    r?"""(?:(?!""").)*"""\n+)?\1    ', re.DOTALL
    )
    # How a call passes each kind of parameter, in the order a call lists them.
    _ARGUMENT_FORMS: ClassVar[Mapping[str, str]] = {
        "posonly": "{0}",
        "positional": "{0}",
        "vararg": "*{0}",
        "kwonly": "{0}={0}",
        "kwarg": "**{0}",
    }

    @classmethod
    def passed_arguments(cls, function: p.Infra.RopeSourceFunction) -> str:
        """Pass every parameter on under its own kind, without the class receiver.

        Returns:
            The argument list of the call.

        """
        order = tuple(cls._ARGUMENT_FORMS)
        passed = function.get_parameter_layout()[function.get_kind() == "classmethod" :]
        return ", ".join(
            cls._ARGUMENT_FORMS[role].format(argument)
            for role, argument in sorted(passed, key=lambda item: order.index(item[0]))
        )

    @classmethod
    def called_part(
        cls, function: p.Infra.RopeSourceFunction, package: str
    ) -> str | None:
        """Name the part of a private domain that a generated operation calls.

        Returns:
            The part, or nothing when a static method does anything else than
            import one part of ``package`` and pass its parameters on to it.

        """
        module, scope = function.get_module(), function.get_scope()
        layouts = module.get_source_binding_index().import_layouts(scope=scope)
        if (
            len(layouts) != 1
            or layouts[0].module_name != package
            or len(layouts[0].aliases) != 1
            or function.get_kind() != "staticmethod"
        ):
            return None
        name, alias, _span = layouts[0].aliases[0]
        first, last = layouts[0].region
        head = module.source_code[
            module.lines.get_line_start(scope.get_start()) : first
        ]
        tail = module.source_code[last : module.lines.get_line_end(scope.get_end())]
        call = f"part.{function.get_name()}({cls.passed_arguments(function)})"
        generated = (
            alias in {None, name}
            and cls._CALL_HEAD.fullmatch(head) is not None
            and "".join(tail.split()).replace(",)", ")").replace("returnpart.", "part.")
            == f"part={name}{call}".replace(" ", "")
        )
        return name if generated else None

    @classmethod
    def source_import_statements(
        cls,
        project: p.Infra.RopeProject,
        source: str,
        *,
        resource: p.Infra.RopeResource | None = None,
    ) -> tuple[p.Infra.RopeImportStatement, ...]:
        """Collect declared imports from Rope's parsed tree in source order.

        The parsed import nodes cover every lexical scope and exclude strings
        and comments. Rope's native factories own the resulting records without
        reparsing declarations or inferring occurrences to inventory them.

        Args:
            project: The Rope project instance.
            source: The source code to analyze.
            resource: The source owner, including for projected source bytes.

        Returns:
            A tuple of Rope import statements found in the source.

        Raises:
            ValueError: If a parsed import has no complete source span.

        """
        # AST columns are UTF-8 byte offsets; index the source once for every import.
        source_lines = source.encode(c.DEFAULT_ENCODING).splitlines(keepends=True)
        statements: list[p.Infra.RopeImportStatement] = []
        for node in cls._source_import_nodes(project, source, resource=resource):
            if node.end_lineno is None or node.end_col_offset is None:
                msg = "Rope import declaration has no complete source span"
                raise ValueError(msg)
            selected = source_lines[node.lineno - 1 : node.end_lineno]
            if len(selected) == 1:
                selected[0] = selected[0][node.col_offset : node.end_col_offset]
            else:
                selected[0] = selected[0][node.col_offset :]
                selected[-1] = selected[-1][: node.end_col_offset]
            declaration = b"".join(selected).decode(c.DEFAULT_ENCODING)
            # Keep Rope's parser and source-line adapter on the same newline form.
            declaration = declaration.replace("\r\n", "\n").replace("\r", "\n")
            names = tuple((alias.name, alias.asname) for alias in node.names)
            import_info = (
                FlextInfraUtilitiesRopeRuntime.from_import(
                    node.module or "", node.level, names
                )
                if isinstance(node, ast.ImportFrom)
                else FlextInfraUtilitiesRopeRuntime.normal_import(names)
            )
            statements.append(
                FlextInfraUtilitiesRopeRuntime.import_statement(
                    import_info, node.lineno, node.end_lineno + 1, declaration
                )
            )
        return tuple(statements)

    @classmethod
    def source_import_targets(
        cls,
        project: p.Infra.RopeProject,
        source: str,
        *,
        resource: p.Infra.RopeResource | None = None,
    ) -> tuple[tuple[str | None, Sequence[str]], ...]:
        """Collect each declared import's module and imported names in order.

        The optional resource identifies the owner; the supplied source remains
        authoritative even when its planned bytes differ from the physical file.

        Returns:
            One ``(module, names)`` pair per import statement; ``module`` keeps
            its relative dots and is ``None`` for a plain ``import``.

        """
        return tuple(
            (
                f"{'.' * node.level}{node.module or ''}"
                if isinstance(node, ast.ImportFrom)
                else None,
                tuple(alias.name for alias in node.names),
            )
            for node in cls._source_import_nodes(project, source, resource=resource)
        )

    @staticmethod
    def _source_import_nodes(
        project: p.Infra.RopeProject,
        source: str,
        *,
        resource: p.Infra.RopeResource | None = None,
    ) -> Sequence[t.Infra.PythonImportNode]:
        """Collect import nodes from Rope's parsed tree in source order.

        The parsed import nodes cover every lexical scope and exclude strings
        and comments.

        Returns:
            The import nodes of every lexical scope, in source order.

        """
        tree = FlextInfraUtilitiesRopeRuntimeModules.build_string_module(
            project,
            source,
            resource=resource,
        ).get_ast()
        pending: list[ast.AST] = [tree]
        imports: list[t.Infra.PythonImportNode] = []
        while pending:
            node = pending.pop()
            if isinstance(node, c.Infra.AST_IMPORT_TYPES):
                imports.append(node)
                continue
            # Imports occur only in statements. Keep every statement container,
            # including exception handlers and match cases, but not expressions.
            pending.extend(
                child
                for child in ast.iter_child_nodes(node)
                if isinstance(child, ast.stmt | ast.ExceptHandler | ast.match_case)
            )
        imports.sort(key=lambda node: (node.lineno, node.col_offset))
        return imports

    @staticmethod
    def import_statements(
        module_imports: t.Infra.RopeModuleImports,
    ) -> Sequence[t.Infra.RopeImportStatement]:
        """Return validated Rope import statements from one module import collection.

        Returns:
            Validated Rope import statements from one module import collection.

        """
        return tuple(module_imports.imports)

    @staticmethod
    def import_statement_module_name(
        import_statement: t.Infra.RopeImportStatement,
    ) -> str | None:
        """Return the declared module name, preserving relative import depth.

        Returns:
            The declared module name, preserving relative import depth.

        """
        import_info = import_statement.import_info
        if not FlextInfraUtilitiesRopeRuntime.from_import_info(import_info):
            return None
        module_name = f"{'.' * import_info.level}{import_info.module_name}"
        return module_name or None

    @staticmethod
    def import_statement_names_and_aliases(
        import_statement: t.Infra.RopeImportStatement,
    ) -> Sequence[tuple[str, str | None]]:
        """Return validated imported-name pairs from one Rope import statement.

        Returns:
            Validated imported-name pairs from one Rope import statement.

        """
        import_info = import_statement.import_info
        if not (
            FlextInfraUtilitiesRopeRuntime.from_import_info(import_info)
            or FlextInfraUtilitiesRopeRuntime.normal_import_info(import_info)
        ):
            return ()
        return tuple(import_info.names_and_aliases)

    @classmethod
    def imported_module_paths(
        cls,
        module_imports: t.Infra.RopeModuleImports,
        *,
        current_package: str = "",
    ) -> Sequence[str]:
        """Return runtime import targets represented by a Rope module import set.

        Returns:
            Runtime import targets represented by a Rope module import set.

        """
        imported_paths: list[str] = []
        for import_statement in cls.import_statements(module_imports):
            declared_name = (
                getattr(import_statement.import_info, "module_name", "") or ""
            )
            level = getattr(import_statement.import_info, "level", 0) or 0
            module_name = cls.import_statement_module_name(import_statement)
            names_and_aliases = cls.import_statement_names_and_aliases(import_statement)
            if current_package and level > 0:
                resolved = FlextInfraUtilitiesRopeAnalysis.resolve_import_module(
                    current_package=current_package,
                    module_name=declared_name,
                    level=level,
                )
                if not resolved:
                    resolved = current_package
                if resolved != declared_name:
                    module_name = resolved
            if module_name is not None:
                imported_paths.append(module_name)
                imported_paths.extend(
                    f"{module_name}.{name}" for name, _alias in names_and_aliases
                )
                continue
            imported_paths.extend(name for name, _alias in names_and_aliases)
        return tuple(imported_paths)

    @staticmethod
    def find_occurrences(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeResource,
        offset: int,
        *,
        resources: Sequence[t.Infra.RopeResource] | None = None,
        options: p.Infra.RopeOccurrenceOptions | None = None,
    ) -> Sequence[t.Infra.RopeLocation]:
        """Find all occurrences of the symbol at offset across the project.

        Returns:
            The resulting ``Sequence[t.Infra.RopeLocation]``.

        Raises:
            RuntimeError: If rope find_occurrences failed for.

        """
        policy = options or m.Infra.RopeOccurrenceOptions()
        runtime_errors: tuple[type[BaseException], ...] = (
            *FlextInfraUtilitiesRopeRuntime.runtime_errors(),
            TypeError,
            RecursionError,
        )
        try:
            return FlextInfraUtilitiesRopeRuntime.runtime_find_occurrences(
                rope_project,
                resource,
                offset,
                resources=resources,
                options=policy,
            )
        except runtime_errors as exc:
            msg = (
                "rope find_occurrences failed for "
                f"{resource.path}@{offset}: {type(exc).__name__}: {exc!s}"
            )
            raise RuntimeError(msg) from exc

    @staticmethod
    def location_file_path(location: t.Infra.RopeLocation) -> Path | None:
        """Resolve one Rope occurrence back to an absolute file path.

        Returns:
            The resulting ``Path | None``.

        """
        resource = getattr(location, "resource", None)
        real_path = getattr(resource, "real_path", None)
        if isinstance(real_path, str) and real_path:
            return Path(real_path).resolve()
        path = getattr(resource, "path", None)
        if isinstance(path, str) and path:
            return Path(path)
        return None

    @staticmethod
    def indexed_search_resources(
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        *,
        resource: t.Infra.RopeResource,
        name: str,
        definition_path: Path,
        dependent_import_targets: Sequence[str] = (),
    ) -> tuple[t.Infra.RopeResource, ...]:
        """Build the reachability resource set for semantic occurrence searches.

        The workspace name index already narrows the candidate module set to
        files that contain ``name`` textually. This helper converts that cheap
        index into concrete Rope resources so callers can still rely on Rope's
        semantic identity checks without scanning the full project, keeping the
        removal-planning resource set: package reexports stay excluded and the
        candidates narrow to the import dependents when targets are given.

        Returns:
            The resulting ``tuple[t.Infra.RopeResource, ...]``.

        """
        resolved_definition = definition_path.resolve()
        dependent_paths: frozenset[str] | None = None
        if dependent_import_targets:
            dependent_candidates: set[Path] = {resolved_definition}
            for import_target in dependent_import_targets:
                dependent_candidates.update(
                    path.resolve()
                    for path in rope_workspace.import_dependents(import_target)
                )
            dependent_paths = frozenset(str(path) for path in dependent_candidates)

        def admitted(resolved_path: Path) -> bool:
            return (
                resolved_path != resolved_definition
                and resolved_path.name != c.Infra.INIT_PY
                and (dependent_paths is None or str(resolved_path) in dependent_paths)
            )

        return FlextInfraUtilitiesRopeImports._indexed_search_resources(
            rope_workspace,
            resource=resource,
            name=name,
            definition_path=resolved_definition,
            occurrence_admitted=admitted,
        )

    @staticmethod
    def indexed_surface_search_resources(
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        *,
        resource: t.Infra.RopeResource,
        name: str,
        definition_path: Path,
    ) -> tuple[t.Infra.RopeResource, ...]:
        """Build the report-only resource set that spans package reexports.

        Report-only callers index every surface, so ``__init__`` reexports stay
        admissible and the candidate set is not narrowed to import dependents.

        Returns:
            The resulting ``tuple[t.Infra.RopeResource, ...]``.

        """
        resolved_definition = definition_path.resolve()

        def admitted(resolved_path: Path) -> bool:
            return resolved_path != resolved_definition

        return FlextInfraUtilitiesRopeImports._indexed_search_resources(
            rope_workspace,
            resource=resource,
            name=name,
            definition_path=resolved_definition,
            occurrence_admitted=admitted,
        )

    @staticmethod
    def _indexed_search_resources(
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        *,
        resource: t.Infra.RopeResource,
        name: str,
        definition_path: Path,
        occurrence_admitted: Callable[[Path], bool],
    ) -> tuple[t.Infra.RopeResource, ...]:
        """Collect deduplicated Rope resources from the workspace name index.

        Returns:
            The resulting ``tuple[t.Infra.RopeResource, ...]``.

        Raises:
            RuntimeError: If rope search resource unavailable for indexed path.

        """
        occurrences = rope_workspace.name_index().get(name, ())
        seen_paths = {str(definition_path)}
        resources: list[t.Infra.RopeResource] = [resource]
        for path, _surface, _lines in occurrences:
            resolved_path = path.resolve()
            if not occurrence_admitted(resolved_path):
                continue
            cache_key = str(resolved_path)
            if cache_key in seen_paths:
                continue
            candidate_resource = rope_workspace.resource(resolved_path)
            if candidate_resource is None:
                msg = (
                    "rope search resource unavailable for indexed path "
                    f"{resolved_path} while resolving '{name}'"
                )
                raise RuntimeError(msg)
            seen_paths.add(cache_key)
            resources.append(candidate_resource)
        return tuple(resources)

    @staticmethod
    def organize_imports(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeFile,
        *,
        apply: bool,
    ) -> p.Result[bool]:
        """Organize imports for one rope resource using rope's import tools.

        ``r.ok(True)`` when rope produced a non-empty change set; the
        change is applied when ``apply`` is set. ``r.ok(False)`` when
        rope produced no changes (already organised). ``r.fail(reason)``
        when rope raised a refactoring/resource/type error.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        runtime_errors: tuple[type[BaseException], ...] = (
            *FlextInfraUtilitiesRopeRuntime.rope_syntax_errors(),
            *FlextInfraUtilitiesRopeRuntime.runtime_errors(),
            TypeError,
        )
        try:
            original_source = resource.read()
            organizer = FlextInfraUtilitiesRopeRuntime.import_organizer(rope_project)
            changes = organizer.organize_imports(resource)
        except runtime_errors as exc:
            return r[bool].fail(f"rope organize_imports raised: {exc!s}", exception=exc)
        if changes is None:
            return r[bool].ok(value=False)
        members = FlextInfraUtilitiesRopeRuntime.change_set_members(
            changes.changes,
            f"unexpected rope organize_imports result type: {type(changes).__name__}",
        )
        if members.failure:
            return r[bool].from_failure(members)
        change_list = members.unwrap()
        if not change_list:
            return r[bool].ok(value=False)
        changed = any(change.new_contents != original_source for change in change_list)
        if changed and apply:
            FlextInfraUtilitiesProjectManagedArtifacts.contained_write_targets(
                Path(rope_project.root.real_path),
                tuple(Path(change.resource.real_path) for change in change_list),
            )
            rope_project.do(changes)
        return r[bool].ok(changed)

    @classmethod
    def normalize_imports(
        cls,
        rope_project: t.Infra.RopeProject,
        *,
        file_paths: Sequence[Path],
        preserve_canonical_aliases: bool = False,
    ) -> p.Result[bool]:
        """Normalize imports with Ruff and preserve semantic facade references.

        Ruff owns removal and ordering because it understands quoted typing
        expressions, including cast arguments. Rope's unused-import pass drops
        imports used only in those expressions before Ruff can inspect them.
        Rope still resolves canonical aliases when their preservation is requested.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        existing_paths = (
            FlextInfraUtilitiesProjectManagedArtifacts.contained_write_targets(
                Path(rope_project.root.real_path),
                tuple(path for path in file_paths if path.is_file()),
            )
        )
        if not existing_paths:
            return r[bool].ok(value=False)
        canonical_imports: MutableMapping[
            Path,
            list[tuple[str, tuple[str, ...]]],
        ] = {}
        if preserve_canonical_aliases:
            try:
                canonical_imports = cls._collect_canonical_alias_imports(
                    rope_project,
                    existing_paths,
                )
            except ValueError as exc:
                return r[bool].fail(str(exc), exception=exc)
        before = {path: path.read_bytes() for path in existing_paths}
        check_result = FlextInfraUtilitiesProtectedEditLinting.ruff_files(
            (c.Infra.CHECK, "--fix", "--select", "I,F401"), existing_paths
        )
        if check_result.failure:
            return r[bool].from_failure(check_result)
        if preserve_canonical_aliases:
            restore_result = cls._ensure_canonical_alias_imports(
                rope_project,
                canonical_imports,
            )
            if restore_result.failure:
                return r[bool].from_failure(restore_result)
        format_result = FlextInfraUtilitiesProtectedEditLinting.ruff_files(
            (c.Infra.FORMAT,), existing_paths
        )
        if format_result.failure:
            return r[bool].from_failure(format_result)
        return r[bool].ok(
            any(path.read_bytes() != before[path] for path in existing_paths),
        )

    @classmethod
    def _collect_canonical_alias_imports(
        cls,
        rope_project: t.Infra.RopeProject,
        file_paths: Sequence[Path],
    ) -> MutableMapping[Path, list[tuple[str, tuple[str, ...]]]]:
        """Collect canonical runtime-alias imports eligible for semantic restore.

        Returns:
            The resulting ``MutableMapping[Path, list[tuple[str,
                tuple[str, ...]]]]``.

        Raises:
            ValueError: If ``referenced_result.failure``.

        """
        runtime_aliases = u.runtime_alias_names(c.Infra.PKG_INFRA_UNDERSCORE)
        canonical_modules = frozenset({
            c.Infra.PKG_CORE_UNDERSCORE,
            c.Infra.PKG_INFRA_UNDERSCORE,
        })
        collected: MutableMapping[Path, list[tuple[str, tuple[str, ...]]]] = {}
        for file_path in file_paths:
            resource = FlextInfraUtilitiesRopeCore.resolve_resource_from_path(
                rope_project,
                file_path,
            )
            if resource is None:
                continue
            module_imports = FlextInfraUtilitiesRopeCore.resolve_module_imports(
                rope_project,
                resource,
            )
            entries: list[tuple[str, tuple[str, ...]]] = []
            for import_stmt in cls.import_statements(module_imports):
                import_info = import_stmt.import_info
                if (
                    not FlextInfraUtilitiesRopeRuntime.from_import_info(import_info)
                    or import_info.level != 0
                ):
                    continue
                if import_info.module_name not in canonical_modules:
                    continue
                plain_names = [
                    (name, alias)
                    for name, alias in import_info.names_and_aliases
                    if alias is None
                ]
                if not plain_names or not all(
                    name in runtime_aliases for name, _alias in plain_names
                ):
                    continue
                referenced_result = cls._referenced_runtime_aliases(
                    resource.read(),
                    tuple(name for name, _alias in plain_names),
                )
                if referenced_result.failure:
                    msg = referenced_result.error or "alias reference scan failed"
                    raise ValueError(msg)
                referenced_aliases = referenced_result.unwrap()
                alias_names = tuple(
                    name for name, _alias in plain_names if name in referenced_aliases
                )
                if not alias_names:
                    continue
                entries.append((import_info.module_name, alias_names))
            if entries:
                collected[file_path] = entries
        return collected

    @staticmethod
    def _referenced_runtime_aliases(
        source: str,
        aliases: Sequence[str],
    ) -> p.Result[frozenset[str]]:
        """Return runtime aliases referenced after Ruff cleanup.

        Returns:
            Runtime aliases referenced after Ruff cleanup.

        """
        alias_set = frozenset(aliases)
        referenced: set[str] = set()
        try:
            tree = ast.parse(source)
        except SyntaxError as exc:
            return r[frozenset[str]].fail(
                f"source is not parseable after import cleanup: {exc!s}",
                exception=exc,
            )
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and node.id in alias_set:
                referenced.add(node.id)
                continue
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                literal = node.value
                referenced.update(
                    alias for alias in alias_set if f"{alias}." in literal
                )
        return r[frozenset[str]].ok(frozenset(referenced))

    @classmethod
    def _ensure_canonical_alias_imports(
        cls,
        rope_project: t.Infra.RopeProject,
        collected: MutableMapping[Path, list[tuple[str, tuple[str, ...]]]],
    ) -> p.Result[bool]:
        """Re-add canonical runtime-alias imports removed by Ruff F401 cleanup.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        changed_any = False
        for file_path, entries in collected.items():
            restore_result = cls._restore_alias_imports(
                rope_project,
                file_path,
                entries,
            )
            if restore_result.failure:
                return r[bool].from_failure(restore_result)
            changed_any = changed_any or restore_result.unwrap()
        return r[bool].ok(changed_any)

    @classmethod
    def _restore_alias_imports(
        cls,
        rope_project: t.Infra.RopeProject,
        file_path: Path,
        entries: Sequence[tuple[str, tuple[str, ...]]],
    ) -> p.Result[bool]:
        """Restore one file's referenced canonical aliases Rope removed.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        resource = FlextInfraUtilitiesRopeCore.resolve_resource_from_path(
            rope_project,
            file_path,
        )
        if resource is None:
            return r[bool].ok(value=False)
        module_imports = FlextInfraUtilitiesRopeCore.resolve_module_imports(
            rope_project,
            resource,
        )
        referenced_aliases_result = cls._referenced_runtime_aliases(
            resource.read(),
            tuple(alias for _module_name, aliases in entries for alias in aliases),
        )
        if referenced_aliases_result.failure:
            return r[bool].from_failure(referenced_aliases_result)
        referenced_aliases = referenced_aliases_result.unwrap()
        current = cls._current_plain_aliases(module_imports)
        changed = False
        for module_name, alias_names in entries:
            missing = sorted(
                (frozenset(alias_names) & referenced_aliases)
                - current.get(module_name, set()),
            )
            if not missing:
                continue
            existing = current.get(module_name, set())
            if existing:
                # Merge into the existing from-import via rope mutation.
                changed = (
                    cls._merge_missing_into_statement(
                        module_imports,
                        module_name,
                        missing,
                    )
                    or changed
                )
            else:
                module_imports.add_import(
                    FlextInfraUtilitiesRopeRuntime.from_import(
                        module_name,
                        0,
                        [(name, None) for name in missing],
                    ),
                )
                changed = True
        if not changed:
            return r[bool].ok(value=False)
        module_imports.remove_duplicates()
        module_imports.sort_imports()
        updated_source = module_imports.get_changed_source()
        if updated_source == resource.read():
            return r[bool].ok(value=False)
        FlextInfraUtilitiesProjectManagedArtifacts.contained_write_targets(
            Path(rope_project.root.real_path), (Path(resource.real_path),)
        )
        resource.write(updated_source)
        return r[bool].ok(value=True)

    @staticmethod
    def _current_plain_aliases(
        module_imports: t.Infra.RopeModuleImports,
    ) -> MutableMapping[str, set[str]]:
        """Map each absolute from-import's module to its unaliased names.

        Returns:
            The module name to unaliased imported names.

        """
        current: MutableMapping[str, set[str]] = defaultdict(set)
        for import_stmt in FlextInfraUtilitiesRopeImports.import_statements(
            module_imports,
        ):
            import_info = import_stmt.import_info
            if (
                not FlextInfraUtilitiesRopeRuntime.from_import_info(import_info)
                or import_info.level != 0
            ):
                continue
            current[import_info.module_name].update(
                name for name, alias in import_info.names_and_aliases if alias is None
            )
        return current

    @staticmethod
    def _merge_missing_into_statement(
        module_imports: t.Infra.RopeModuleImports,
        module_name: str,
        missing: Sequence[str],
    ) -> bool:
        """Merge missing names into the module's existing absolute from-import.

        Returns:
            True when a matching statement was found and mutated.

        """
        for import_stmt in FlextInfraUtilitiesRopeImports.import_statements(
            module_imports,
        ):
            import_info = import_stmt.import_info
            if (
                not FlextInfraUtilitiesRopeRuntime.from_import_info(import_info)
                or import_info.level != 0
                or import_info.module_name != module_name
            ):
                continue
            merged = list(import_info.names_and_aliases)
            present = {name for name, alias in merged if alias is None}
            merged.extend(
                (name, None) for name in sorted(missing) if name not in present
            )
            import_stmt.import_info = FlextInfraUtilitiesRopeRuntime.from_import(
                module_name,
                0,
                merged,
            )
            return True
        return False

    @classmethod
    def package_root_import_owner(
        cls, project_root: Path, source_module: str
    ) -> str | None:
        """Resolve an own-package target; foreign-package findings stay residue.

        Returns:
            The declared project package or no owned relocation target.

        """
        own = FlextInfraUtilitiesPyprojectConform.project_package_name(project_root)
        return own if source_module.split(".", maxsplit=1)[0] == own else None

    @classmethod
    def plan_package_root_import(
        cls,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        file_path: Path,
        *,
        source_module: str,
        aliases: Sequence[str],
    ) -> p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Plan an own-package import without publishing or rebinding foreign names.

        The project declaration owns the target. Rope owns import bindings and
        aliases; foreign-package findings remain unmodified residue.

        Returns:
            A typed source edit, no-op, or an explicit resource/ownership failure.

        """
        entry = rope_workspace.module(file_path)
        root = entry.project_root if entry is not None else None
        if root is None:
            return r[tuple[p.Infra.SemanticMigrationEdit, ...]].fail(
                f"import owner has no declared project: {file_path}",
            )
        own = cls.package_root_import_owner(root, source_module)
        if own is None:
            return r[tuple[p.Infra.SemanticMigrationEdit, ...]].ok(())
        resource = rope_workspace.resource(file_path)
        if resource is None:
            return r[tuple[p.Infra.SemanticMigrationEdit, ...]].fail(
                f"import owner is not a Rope resource: {file_path}",
            )
        original = resource.read()
        updated = cls.plan_from_import_aliases(
            rope_workspace.rope_project,
            resource,
            source_module=source_module,
            target_module=own,
            aliases=aliases,
        )
        if updated.failure:
            return r[tuple[p.Infra.SemanticMigrationEdit, ...]].from_failure(updated)
        if updated.value == original:
            return r[tuple[p.Infra.SemanticMigrationEdit, ...]].ok(())
        return r[tuple[p.Infra.SemanticMigrationEdit, ...]].ok((
            m.Infra.SemanticMigrationEdit(
                file_path=file_path.resolve(),
                original_source=original,
                updated_source=updated.value,
                changes=(f"bound import to declared package {own}",),
            ),
        ))

    @classmethod
    def plan_from_import_aliases(
        cls,
        rope_project: p.Infra.RopeProject,
        resource: p.Infra.RopeFile,
        *,
        source_module: str,
        target_module: str,
        aliases: Sequence[str],
    ) -> p.Result[str]:
        """Prepare indexed imports in their original lexical boundaries.

        Returns:
            Candidate source, or an admission refusal before any resource write.

        """
        module = FlextInfraUtilitiesRopeRuntimeTypes.require_source_module(
            FlextInfraUtilitiesRopeCore.resolve_pymodule(rope_project, resource)
        )
        original = module.source_code
        selected = frozenset(aliases)
        if not selected or source_module == target_module:
            return r[str].ok(original)
        endpoints = (
            (source_module, rope_project.find_module(source_module)),
            (target_module, rope_project.find_module(target_module)),
        )
        consumers = cls._reject_module_alias_consumers(
            rope_project,
            resource,
            original.splitlines(keepends=True),
            endpoints[0][1],
            selected,
        )
        if consumers.failure:
            return r[str].from_failure(consumers)
        imports = cls._relocation_imports(rope_project, resource, module, endpoints)
        changes: list[p.Infra.SourceRewrite] = []
        for declaration, provider, scope in imports:
            if any(name == "*" for name, _alias, _region in declaration.aliases):
                admission = cls._reject_star_consumer(
                    rope_project, resource, provider, consumers.value
                )
                if admission.failure:
                    return r[str].from_failure(admission)
            moved = tuple(
                (name, alias)
                for name, alias, _region in declaration.aliases
                if name in selected
            )
            if provider != source_module or not moved:
                continue
            admission = cls._admit_moved_aliases(
                resource, declaration, moved, (imports, scope), endpoints
            )
            if admission.failure:
                return r[str].from_failure(admission)
            rendered = cls._render_import_alias_statement(
                module, declaration, target_module, selected
            )
            if rendered.failure:
                return r[str].from_failure(rendered)
            changes.extend(rendered.value)
        return r[str].ok(
            FlextInfraUtilitiesRopeRuntime.content_change(
                resource, original, changes
            ).new_contents
            if changes
            else original
        )

    @classmethod
    def _relocation_imports(
        cls,
        rope_project: p.Infra.RopeProject,
        resource: p.Infra.RopeFile,
        module: p.Infra.RopeSourceModule,
        endpoints: tuple[
            tuple[str, p.Infra.RopeResource | None],
            tuple[str, p.Infra.RopeResource | None],
        ],
    ) -> list[tuple[p.Infra.RopeSourceImportLayout, str, p.Infra.RopeScope]]:
        """Collect endpoint imports and wildcard imports from enclosing packages.

        Returns:
            Each relevant declaration with its provider and structural scope.

        """
        names = frozenset(name for name, _owner in endpoints)
        index = module.get_source_binding_index()
        imports: list[
            tuple[p.Infra.RopeSourceImportLayout, str, p.Infra.RopeScope]
        ] = []
        for declaration in index.import_layouts():
            if declaration.module_region is None:
                continue
            provider = cls._import_provider(
                rope_project, resource, declaration, endpoints
            )
            if provider is None:
                continue
            if provider not in names and not (
                any(name == "*" for name, _alias, _region in declaration.aliases)
                and any(name.startswith(f"{provider}.") for name in names)
            ):
                continue
            context = index.context_at(declaration.region[0])
            imports.append((declaration, provider, context.structural_scope))
        return imports

    @staticmethod
    def _import_provider(
        rope_project: p.Infra.RopeProject,
        resource: p.Infra.RopeFile,
        declaration: p.Infra.RopeSourceImportLayout,
        endpoints: tuple[
            tuple[str, p.Infra.RopeResource | None],
            tuple[str, p.Infra.RopeResource | None],
        ],
    ) -> str | None:
        """Resolve the absolute provider of one import declaration.

        Returns:
            The provider module name, or None when no native provider exists.

        """
        provider = declaration.module_name or ""
        if not declaration.level:
            return provider
        imported = rope_project.find_relative_module(
            provider, resource.parent, declaration.level
        )
        if imported is None:
            # No native provider means this declaration has not been
            # elected as either relocation endpoint. A matching local
            # spelling alone must not capture an unrelated import.
            return None
        matched = tuple(
            name
            for name, owner in endpoints
            if owner is not None and owner.real_path == imported.real_path
        )
        return (
            matched[0]
            if matched
            else FlextInfraUtilitiesRopeCore.resolve_pymodule(
                rope_project, imported
            ).get_name()
        )

    @staticmethod
    def _reject_star_consumer(
        rope_project: p.Infra.RopeProject,
        resource: p.Infra.RopeFile,
        provider: str,
        consumers: tuple[p.Infra.RopePyName, ...],
    ) -> p.Result[bool]:
        """Refuse a star import whose public exports bind a module consumer.

        Returns:
            Successful admission or the unresolved/unsupported star refusal.

        """
        if rope_project.find_module(provider) is None:
            return r[bool].fail(f"unresolved Rope star-import provider: {provider}")
        imported = FlextInfraUtilitiesRopeRuntimeTypes.require_declared_source_module(
            rope_project, provider
        )
        index = imported.get_source_binding_index()
        attributes = imported.get_attributes()
        exported = index.assignment_string_sequence(c.Infra.DUNDER_ALL)
        source = imported.source_code
        if any(
            fragment.context.access == "read"
            and source[fragment.start : fragment.end] == c.Infra.DUNDER_ALL
            for fragment in index.fragments
        ):
            exported = tuple(attributes)
        elif exported is None:
            exported = tuple(name for name in attributes if not name.startswith("_"))
        if any(
            FlextInfraUtilitiesRopeRuntime.same_name(expected, binding)
            for name, binding in attributes.items()
            if name in exported
            for expected in consumers
        ):
            return r[bool].fail(
                f"unsupported Rope module/star consumer: {resource.path}"
            )
        return r[bool].ok(value=True)

    @staticmethod
    def _admit_moved_aliases(
        resource: p.Infra.RopeFile,
        declaration: p.Infra.RopeSourceImportLayout,
        moved: tuple[tuple[str, str | None], ...],
        scoped: tuple[
            Sequence[tuple[p.Infra.RopeSourceImportLayout, str, p.Infra.RopeScope]],
            p.Infra.RopeScope,
        ],
        endpoints: tuple[
            tuple[str, p.Infra.RopeResource | None],
            tuple[str, p.Infra.RopeResource | None],
        ],
    ) -> p.Result[bool]:
        """Refuse conflicting or ambiguous bindings of the moved aliases.

        Returns:
            Successful admission or the conflict/unresolved/ambiguity refusal.

        """
        imports, scope = scoped
        (source_module, source_resource), (target_module, _target) = endpoints
        bound = tuple(alias or name for name, alias, _region in declaration.aliases)
        if len(set(bound)) != len(bound):
            return r[bool].fail(f"conflicting Rope imported binding: {resource.path}")
        if source_resource is None:
            return r[bool].fail(f"unresolved Rope source module: {source_module}")
        for other, other_provider, other_scope in imports:
            if other_provider != target_module or other_scope is not scope:
                continue
            if any(
                name == "*"
                or any(
                    (alias or name) == (moved_alias or moved_name)
                    and name != moved_name
                    for moved_name, moved_alias in moved
                )
                for name, alias, _region in other.aliases
            ):
                return r[bool].fail(f"ambiguous Rope target binding: {target_module}")
        return r[bool].ok(value=True)

    @classmethod
    def _reject_module_alias_consumers(
        cls,
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeFile,
        lines: Sequence[str],
        source_resource: t.Infra.RopeResource | None,
        aliases: frozenset[str],
    ) -> p.Result[tuple[p.Infra.RopePyName, ...]]:
        """Reject selected exports in runtime or scoped quoted type attributes.

        Returns:
            The selected export identities for subsequent star-import validation.

        """
        selected_names = (
            tuple(
                binding
                for name, binding in FlextInfraUtilitiesRopeCore
                .resolve_pymodule(
                    rope_project,
                    source_resource,
                )
                .get_attributes()
                .items()
                if name in aliases
            )
            if source_resource is not None
            else ()
        )
        pymodule = FlextInfraUtilitiesRopeRuntimeTypes.require_source_module(
            FlextInfraUtilitiesRopeCore.resolve_pymodule(rope_project, resource)
        )
        source = "".join(lines)
        protected = (
            FlextInfraUtilitiesSemanticFamilyTypeReferences.expression_payload_ranges(
                source, rope_project, pymodule.get_scope(), module=pymodule
            )
        )
        for (
            begin,
            end,
        ) in FlextInfraUtilitiesSemanticFamilyTypeReferences.reference_regions(source):
            expression = source[begin:end]
            if "." not in expression or any(
                start <= begin < end <= stop for start, stop in protected
            ):
                continue
            binding = FlextInfraUtilitiesRopeRuntime.expression_name(
                FlextInfraUtilitiesRopeRuntime.scope_at(pymodule, begin),
                expression,
            )
            if any(
                FlextInfraUtilitiesRopeRuntime.same_name(expected, binding)
                for expected in selected_names
            ):
                msg = (
                    f"unsupported Rope module consumer: "
                    f"{resource.path}:{pymodule.lines.get_line_number(begin)}"
                )
                return r[tuple[p.Infra.RopePyName, ...]].fail(msg)
        type_sources = FlextInfraUtilitiesSemanticFamilyTypeReferences
        for expression, scope, line in type_sources.scoped_quoted_type_references(
            "".join(lines),
            rope_project,
            pymodule,
        ):
            if "." not in expression:
                continue
            binding = FlextInfraUtilitiesRopeRuntime.expression_name(scope, expression)
            if any(
                FlextInfraUtilitiesRopeRuntime.same_name(expected, binding)
                for expected in selected_names
            ):
                msg = f"unsupported Rope module consumer: {resource.path}:{line}"
                return r[tuple[p.Infra.RopePyName, ...]].fail(msg)
        return r[tuple[p.Infra.RopePyName, ...]].ok(selected_names)

    @staticmethod
    def _render_import_alias_statement(
        module: p.Infra.RopeSourceModule,
        statement: p.Infra.RopeSourceImportLayout,
        target_module: str,
        aliases: frozenset[str],
    ) -> p.Result[tuple[p.Infra.SourceRewrite, ...]]:
        """Use native import serialization while retaining original trivia.

        Returns:
            Disjoint source changes, or an unsupported inline-suite refusal.

        """
        provider = statement.module_region
        if provider is None:
            return r[tuple[p.Infra.SourceRewrite, ...]].fail(
                "Scoped relocation requires a from-import provider"
            )
        groups: list[tuple[bool, list[tuple[str, str | None]]]] = []
        for name, alias, _region in statement.aliases:
            selected = name in aliases
            if groups and groups[-1][0] == selected:
                groups[-1][1].append((name, alias))
            else:
                groups.append((selected, [(name, alias)]))
        if not groups:
            return r[tuple[p.Infra.SourceRewrite, ...]].ok(())
        first_selected, first_names = groups[0]
        edits: list[p.Infra.SourceRewrite] = []
        if first_selected:
            edits.append(
                FlextInfraModelsTransformers.SourceRewrite(
                    start=provider[0], end=provider[1], text=target_module
                )
            )
        if len(groups) == 1:
            return r[tuple[p.Infra.SourceRewrite, ...]].ok(tuple(edits))
        begin, end = statement.region
        line = module.lines.get_line_number(begin)
        indentation = module.source_code[module.lines.get_line_start(line) : begin]
        if indentation.strip():
            return r[tuple[p.Infra.SourceRewrite, ...]].fail(
                "Scoped relocation cannot split an inline mixed import"
            )
        # The original first group retains every comment, parenthesis and
        # whitespace token. Only indexed aliases and separators are removed.
        edits.extend(
            FlextInfraModelsTransformers.SourceRewrite(
                start=region[0], end=region[1], text=""
            )
            for _name, _alias, region in statement.aliases[len(first_names) :]
        )
        edits.extend(
            FlextInfraModelsTransformers.SourceRewrite(start=left, end=right, text="")
            for left, right in statement.separators[len(first_names) - 1 :]
        )
        declarations = [
            FlextInfraUtilitiesRopeRuntime.from_import(
                target_module if selected else (statement.module_name or ""),
                0 if selected else statement.level,
                names,
            ).get_import_statement()
            for selected, names in groups[1:]
        ]
        edits.append(
            FlextInfraModelsTransformers.SourceRewrite(
                start=end,
                end=end,
                text="".join(
                    "\n" + indentation + declaration for declaration in declarations
                ),
            )
        )
        return r[tuple[p.Infra.SourceRewrite, ...]].ok(tuple(edits))

    @staticmethod
    def _persisted_import_block(
        rope_project: t.Infra.RopeProject,
        module_imports: t.Infra.RopeModuleImports,
        resource: t.Infra.RopeFile,
        *,
        apply: bool,
    ) -> str | None:
        """Normalize, render, and optionally write one module's import block.

        ``None`` when the rendered block already matches the file on disk.

        Returns:
            The resulting ``str | None``.

        """
        module_imports.remove_duplicates()
        module_imports.sort_imports()
        updated: str = module_imports.get_changed_source()
        if updated == resource.read():
            return None
        if apply:
            FlextInfraUtilitiesProjectManagedArtifacts.contained_write_targets(
                Path(rope_project.root.real_path), (Path(resource.real_path),)
            )
            resource.write(updated)
        return updated

    @staticmethod
    def add_import(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeFile,
        from_module: str,
        names: Sequence[str],
        *,
        apply: bool = True,
    ) -> str | None:
        """Add ``from <module> import <names>`` using rope's ImportOrganizer.

        Returns:
            The resulting ``str | None``.

        """
        module_imports = FlextInfraUtilitiesRopeCore.resolve_module_imports(
            rope_project,
            resource,
        )
        module_imports.add_import(
            FlextInfraUtilitiesRopeRuntime.from_import(
                from_module,
                0,
                [(name, None) for name in sorted(names)],
            ),
        )
        return FlextInfraUtilitiesRopeImports._persisted_import_block(
            rope_project,
            module_imports,
            resource,
            apply=apply,
        )

    @staticmethod
    def remove_import_names(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeFile,
        from_module: str,
        names: Sequence[str],
        *,
        apply: bool = True,
    ) -> str | None:
        """Remove specific names from ``from <module> import ...``.

        Returns:
            The resulting ``str | None``.

        """
        names_to_remove = frozenset(names)
        module_imports = FlextInfraUtilitiesRopeCore.resolve_module_imports(
            rope_project,
            resource,
        )
        changed = False
        import_statements = FlextInfraUtilitiesRopeImports.import_statements(
            module_imports,
        )
        for import_stmt in import_statements:
            import_info = import_stmt.import_info
            from_import = (
                import_info
                if FlextInfraUtilitiesRopeRuntime.from_import_info(import_info)
                and import_info.level == 0
                and import_info.module_name == from_module
                else None
            )
            if from_import is None:
                continue
            kept = [
                (name, alias)
                for name, alias in from_import.names_and_aliases
                if name not in names_to_remove
            ]
            if len(kept) < len(from_import.names_and_aliases):
                import_stmt.import_info = FlextInfraUtilitiesRopeRuntime.from_import(
                    from_module,
                    0,
                    kept,
                )
                changed = True
        if not changed:
            return None
        return FlextInfraUtilitiesRopeImports._persisted_import_block(
            rope_project,
            module_imports,
            resource,
            apply=apply,
        )

    # ------------------------------------------------------------------
    # Import alignment: every relative from-import takes its absolute form
    # ------------------------------------------------------------------

    @staticmethod
    def _absolute_from_import(source_module: str, module_name: str, level: int) -> str:
        """Resolve one relative from-import target to its absolute module name.

        Python resolves ``level`` dots from the module's own package, so a
        module ``a.b.c`` with ``level=1`` imports from ``a.b``.

        Returns:
            The resulting ``str``.

        """
        parts = source_module.split(".")
        base = parts[: max(len(parts) - level, 0)]
        return ".".join(part for part in (*base, module_name) if part)

    @classmethod
    def align_module_imports(
        cls,
        *,
        rope_project: t.Infra.RopeProject,
        repository_root: Path,
        index: p.Infra.RopeWorkspaceIndex,
    ) -> p.Result[tuple[p.Infra.CodegenFilePlan, ...]]:
        """Plan absolute-form rewrites for every relative from-import.

        Package initializers are generated and render their own imports, so
        only authored modules are planned.

        Returns:
            The resulting ``p.Result[tuple[p.Infra.CodegenFilePlan, ...]]``.

        """
        file_plans: list[p.Infra.CodegenFilePlan] = []
        for entry in sorted(
            index.modules_by_path.values(),
            key=lambda item: str(item.file_path),
        ):
            if entry.is_package_init or not entry.module_name:
                continue
            plan_result = cls._align_entry_imports(
                rope_project,
                repository_root,
                entry,
            )
            if plan_result.failure:
                return r[tuple[p.Infra.CodegenFilePlan, ...]].from_failure(
                    plan_result,
                )
            plan_value, plan_present = plan_result.value
            if plan_present and plan_value is not None:
                file_plans.append(plan_value)
        return r[tuple[p.Infra.CodegenFilePlan, ...]].ok(tuple(file_plans))

    @classmethod
    def _align_entry_imports(
        cls,
        rope_project: t.Infra.RopeProject,
        repository_root: Path,
        entry: p.Infra.RopeModuleIndexEntry,
    ) -> p.Result[tuple[p.Infra.CodegenFilePlan | None, bool]]:
        """Plan the absolute-form rewrite of one indexed module's imports.

        Returns:
            One file plan when the module's imports change; otherwise None.

        """
        file_path = entry.file_path
        resource = (
            FlextInfraUtilitiesRopeCore.resolve_resource_from_path(
                rope_project,
                file_path,
            )
            if file_path.is_file()
            else None
        )
        if resource is None:
            return r[tuple[p.Infra.CodegenFilePlan, bool]].ok((None, False))
        module_imports = FlextInfraUtilitiesRopeCore.resolve_module_imports(
            rope_project,
            resource,
        )
        changed = cls._rewrite_relative_from_imports(
            module_imports,
            entry.module_name,
        )
        if not changed:
            return r[tuple[p.Infra.CodegenFilePlan, bool]].ok((None, False))
        updated_source = module_imports.get_changed_source()
        original_source = resource.read()
        if updated_source == original_source:
            return r[tuple[p.Infra.CodegenFilePlan, bool]].ok((None, False))
        before = u.Cli.atomic_read_binary_file_state(file_path, required=False)
        if before.failure:
            return r[tuple[p.Infra.CodegenFilePlan | None, bool]].from_failure(before)
        snapshot = before.unwrap()
        if snapshot.mode is None:
            return r[tuple[p.Infra.CodegenFilePlan | None, bool]].fail(
                f"import source has no permission snapshot: {file_path}",
            )
        return r[tuple[p.Infra.CodegenFilePlan, bool]].ok(
            (
                m.Infra.CodegenFilePlan(
                    project=repository_root,
                    path=file_path.resolve(),
                    before=snapshot,
                    desired_content=updated_source.encode("utf-8"),
                    desired_mode=snapshot.mode,
                ),
                True,
            ),
        )

    @classmethod
    def _rewrite_relative_from_imports(
        cls,
        module_imports: t.Infra.RopeModuleImports,
        source_module: str,
    ) -> bool:
        """Rewrite every relative from-import of one module to absolute form.

        Returns:
            True when any import statement changed.

        Raises:
            ValueError: If a relative import level escapes the package.

        """
        changed = False
        for import_stmt in cls.import_statements(module_imports):
            import_info = import_stmt.import_info
            if not FlextInfraUtilitiesRopeRuntime.from_import_info(import_info):
                continue
            level = import_info.level or 0
            if level == 0:
                continue
            absolute = cls._absolute_from_import(
                source_module,
                import_info.module_name or "",
                level,
            )
            if not absolute:
                msg = (
                    f"relative import level {level} escapes the package of "
                    f"{source_module}"
                )
                raise ValueError(msg)
            import_stmt.import_info = FlextInfraUtilitiesRopeRuntime.from_import(
                absolute,
                0,
                list(import_info.names_and_aliases),
            )
            changed = True
        return changed


__all__: list[str] = ["FlextInfraUtilitiesRopeImports"]
