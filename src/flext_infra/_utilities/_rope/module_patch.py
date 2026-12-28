"""Native module bindings and import changes over the caller's source candidate.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
import re
from collections.abc import Callable, Generator, Set as AbstractSet
from contextlib import contextmanager
from itertools import chain
from pathlib import Path

from rope.base import simplify

from flext_infra import c, m, p, r, t
from flext_infra._utilities import FlextInfraUtilitiesWorkspaceSnapshot
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeRuntime,
    FlextInfraUtilitiesRopeRuntimeModules,
    FlextInfraUtilitiesRopeRuntimeRefactors,
)
from flext_infra._utilities._rope._analysis import (
    FlextInfraUtilitiesRopeAnalysisExports,
)


class FlextInfraUtilitiesRopeModulePatch:
    """Compose native metadata, refactorings and import planning without effects."""

    @staticmethod
    def runtime_alias_bindings(
        module: p.Infra.RopeSourceModule, *, alias: str
    ) -> tuple[p.Infra.RopeSourceAssignmentLayout, ...]:
        """Return direct assignments without inferring unrelated values."""
        return tuple(
            binding
            for binding in module.get_source_binding_index().assignment_layouts(
                name=alias
            )
            if binding.kind in {"Assign", "AnnAssign"}
        )

    @classmethod
    def facade_letter_names_at(
        cls, project: p.Infra.RopeProject, path: Path
    ) -> frozenset[str]:
        """Read published class aliases through their native bindings.

        Returns:
            The resulting ``frozenset[str]``.

        """
        runtime = FlextInfraUtilitiesRopeRuntime
        module = runtime.require_source_module(
            project.get_pymodule(
                runtime.file_resource_at(project, path), force_errors=True
            )
        )
        letters: set[str] = set()
        for name in FlextInfraUtilitiesRopeAnalysisExports.public_export_names_source(
            module
        ):
            if not name.islower() or name.startswith("_"):
                continue
            if len(cls.runtime_alias_bindings(module, alias=name)) != 1:
                continue
            binding = module.get_source_binding_index().assignment_layouts(
                name=name, resolve_values=True
            )[0]
            root, value = binding.root_binding, binding.value_binding
            if (
                root is not None
                and runtime.abstract_class(root.get_object())
                and value is not None
                and runtime.abstract_class(value.get_object())
            ):
                letters.add(name)
        return frozenset(letters)

    @classmethod
    def remove_runtime_alias_export(
        cls, module: p.Infra.RopeSourceModule, *, alias: str
    ) -> str:
        """Remove one explicit alias through native export metadata.

        Returns:
            The resulting ``str``.

        """
        exports = FlextInfraUtilitiesRopeAnalysisExports.public_export_names_source(
            module
        )
        return (
            cls.rewrite_all_declaration(
                module, names=[name for name in exports if name != alias]
            )
            if alias in exports
            else module.source_code
        )

    @staticmethod
    def rewrite_all_declaration(
        module: p.Infra.RopeSourceModule, *, names: list[str]
    ) -> str:
        """Replace a unique literal export declaration by native source region.

        Returns:
            The resulting ``str``.

        Raises:
            ValueError: If ambiguous __all__ declarations during facade repair; or if
                facade repair requires an explicit literal __all__ declaration; or if
                export declaration has no source resource.

        """
        declarations = module.get_source_binding_index().assignment_layouts(
            name="__all__"
        )
        if len(declarations) > 1:
            msg = "ambiguous __all__ declarations during facade repair"
            raise ValueError(msg)
        source = module.source_code
        rendered = f"__all__: list[str] = {names!r}"
        if not declarations:
            return source.rstrip() + "\n\n" + rendered + "\n"
        declaration = declarations[0]
        if (
            declaration.kind not in {"Assign", "AnnAssign"}
            or len(declaration.targets) != 1
            or declaration.string_sequence is None
        ):
            msg = "facade repair requires an explicit literal __all__ declaration"
            raise ValueError(msg)
        resource = module.get_resource()
        if resource is None:
            msg = "export declaration has no source resource"
            raise ValueError(msg)
        start, end = declaration.region
        return FlextInfraUtilitiesRopeRuntimeRefactors.content_change(
            resource,
            source,
            (m.Infra.SourceRewrite(start=start, end=end, text=rendered),),
        ).new_contents

    @staticmethod
    def ensure_from_import(
        source_module: p.Infra.RopeSourceModule, *, module: str, name: str
    ) -> str:
        """Delegate insertion and binding reuse to the native import manager.

        Returns:
            The resulting ``str``.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        imports = runtime.module_imports_for_pymodule(
            source_module.pycore.project, source_module
        )
        imports.add_import(runtime.from_import(module, 0, ((name, None),)))
        return imports.get_changed_source()

    @classmethod
    def prune_released_imports(
        cls,
        original: p.Infra.RopeSourceModule,
        updated: str,
        *,
        retired: AbstractSet[str] = frozenset(),
    ) -> str:
        """Remove only the imports whose last reference an edit removed.

        A typing guard that imports nothing but released names goes whole, and
        with it the last reference to the name it tests.

        Returns:
            Rope's rewritten module, preserving previously unused imports.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        project = original.pycore.project
        resource = original.get_resource()
        candidate = runtime.build_string_module(project, updated, resource=resource)
        before = runtime.module_imports_for_pymodule(project, original)
        after = runtime.module_imports_for_pymodule(project, candidate)
        released = (before.get_used_names(original) | retired) - after.get_used_names(
            candidate
        )
        if not released:
            return updated
        branches = [
            node
            for node in candidate.get_ast().body
            if cls._released_guard(node, released)
        ]
        if not branches:
            after.filter_names(lambda name: name not in released)
            return after.get_changed_source()
        return cls.prune_released_imports(
            original,
            FlextInfraUtilitiesRopeRuntimeRefactors.content_change(
                FlextInfraUtilitiesRopeRuntime.require_file_resource(
                    resource, original.get_name()
                ),
                updated,
                [cls.statement_removal(candidate, node) for node in branches],
            ).new_contents,
            retired=retired,
        )

    @staticmethod
    def _released_guard(statement: ast.stmt, released: AbstractSet[str]) -> bool:
        """Whether a statement is a typing guard over released imports alone.

        Returns:
            True when nothing in the guard is read any longer.

        """
        match statement:
            case ast.If(
                test=ast.Name(id=c.Infra.TYPING_GUARD_NAME)
                | ast.Attribute(attr=c.Infra.TYPING_GUARD_NAME),
                orelse=[],
            ):
                return all(
                    isinstance(item, ast.Import | ast.ImportFrom)
                    and {
                        alias.asname or alias.name.partition(".")[0]
                        for alias in item.names
                    }
                    <= released
                    for item in statement.body
                )
            case _:
                return False

    @staticmethod
    def statement_removal(
        module: p.Infra.RopeSourceModule, statement: ast.stmt, *, text: str = ""
    ) -> p.Infra.SourceRewrite:
        """Replace whole lines of one statement with its decorators and comments.

        A comment belongs to the statement it sits on, without a blank between.

        Returns:
            The edit in Rope's own line coordinates.

        """
        lines = module.lines
        decorators = (
            statement.decorator_list
            if isinstance(statement, c.Infra.AST_DEFINITION_TYPES)
            else []
        )
        first = min(item.lineno for item in (statement, *decorators))
        comments = {
            lines.get_line_number(start)
            for start, _end, _groups in simplify.ignored_regions(module.source_code)
            if module.source_code[start] == "#"
        }
        while first - 1 in comments and lines.get_line(first - 1).lstrip().startswith(
            "#"
        ):
            first -= 1
        last = statement.end_lineno or statement.lineno
        return m.Infra.SourceRewrite(
            start=lines.get_line_start(first),
            end=min(lines.get_line_end(last) + 1, len(module.source_code)),
            text=text,
        )

    @staticmethod
    @contextmanager
    def candidate_module(
        module: p.Infra.RopeSourceModule, source: str
    ) -> Generator[p.Infra.RopeSourceModule]:
        """Retain the complete candidate while binding one changed module.

        Yields:
            Each ``p.Infra.RopeSourceModule``.

        Raises:
            ValueError: If candidate module has no source resource.

        """
        project = module.pycore.project
        resource = module.get_resource()
        if resource is None:
            msg = "candidate module has no source resource"
            raise ValueError(msg)
        path = Path(resource.real_path)
        declarations = FlextInfraUtilitiesWorkspaceSnapshot.workspace_declared_sources(
            Path(project.root.real_path), (), {path: source}, source_project=project
        )
        with project.source_view(
            declared_files=declarations, additional_source_folders=None
        ) as candidate:
            yield FlextInfraUtilitiesRopeRuntime.require_source_module(
                candidate.get_pymodule(candidate.get_resource(resource.path))
            )

    @staticmethod
    def _changed_source(
        module: p.Infra.RopeSourceModule,
        changes: p.Infra.RopeChangeSet | None,
    ) -> str:
        """Read the current resource's native content change.

        Returns:
            The resulting ``str``.

        Raises:
            ValueError: If native module rewrite changed another resource.

        """
        resource = module.get_resource()
        if changes is None or not changes.changes:
            return module.source_code
        selected = tuple(
            change.new_contents
            for change in changes.changes
            if isinstance(change, p.Infra.RopeChangeContents)
            and resource is not None
            and change.resource.real_path == resource.real_path
        )
        if len(selected) != 1 or len(changes.changes) != 1:
            msg = "native module rewrite changed another resource"
            raise ValueError(msg)
        return selected[0]

    @staticmethod
    def _empty_branch_bodies(module: p.Infra.RopeSourceModule) -> frozenset[str]:
        """Name the empty statements that form a whole ``if`` body.

        Reads the tree Rope already parsed for the module.

        Returns:
            ``pass`` and/or ``...`` when some branch holds only that statement.

        """
        bodies: set[str] = set()
        for node in ast.walk(module.get_ast()):
            if not isinstance(node, ast.If) or len(node.body) != 1:
                continue
            only = node.body[0]
            if isinstance(only, ast.Pass):
                bodies.add("pass")
            elif (
                isinstance(only, ast.Expr)
                and isinstance(only.value, ast.Constant)
                and only.value.value is Ellipsis
            ):
                bodies.add("...")
        return frozenset(bodies)

    @classmethod
    def _retire_empty_typing_guards(
        cls, module: p.Infra.RopeSourceModule, resource: p.Infra.RopeResource
    ) -> str:
        """Remove ``TYPE_CHECKING`` branches whose whole body is empty.

        Returns:
            The module text without its empty typing guards.

        """
        project = module.pycore.project
        source = module.source_code
        # Rope evaluates every branch condition before it compares the branch
        # body, inferring whole call chains per ``if``; only a module that holds
        # this empty branch can match the pattern. Removing one kind of empty
        # branch never creates the other, so the module's own tree decides both.
        bodies = cls._empty_branch_bodies(module)
        for statement in ("pass", "..."):
            if statement not in bodies:
                continue
            with cls.candidate_module(module, source) as candidate:
                changes = FlextInfraUtilitiesRopeRuntimeRefactors.restructure_changes(
                    project,
                    m.Infra.RopeRestructureRequest(
                        pattern=f"if ${{guard}}:\n    {statement}",
                        goal="",
                        arguments={"guard": "name=typing.TYPE_CHECKING"},
                        resources=(resource,),
                    ),
                )
                source = cls._changed_source(candidate, changes)
        return source

    @classmethod
    def strip_type_checking_scaffold(
        cls, module: p.Infra.RopeSourceModule
    ) -> p.Result[str]:
        """Retire empty typing guards through native semantic restructuring.

        Returns:
            The native candidate text on the existing typed result boundary.

        Raises:
            ValueError: If typing scaffold has no source resource.

        """
        project = module.pycore.project
        resource = module.get_resource()
        if resource is None:
            msg = "typing scaffold has no source resource"
            raise ValueError(msg)
        source = cls._retire_empty_typing_guards(module, resource)
        if not any(
            layout.module_name == "typing"
            or (
                layout.module_name is None
                and any(name == "typing" for name, _, _ in layout.aliases)
            )
            for layout in module.get_source_binding_index().import_layouts()
        ):
            return r[str].ok(source)
        with cls.candidate_module(module, source) as candidate:
            runtime = FlextInfraUtilitiesRopeRuntime
            imports = FlextInfraUtilitiesRopeRuntimeModules.module_imports_for_pymodule(
                project, candidate
            )
            # Only the typing guard's own bindings are retired, so only their
            # reads are needed: a whole-module unused-import analysis concludes
            # every class scope, including MROs that span a whole facade.
            loaded = frozenset(
                candidate.source_code[fragment.start : fragment.end]
                for fragment in candidate.get_source_binding_index().fragments
                if fragment.context.access == "read"
                and candidate.source_code[fragment.start : fragment.end].isidentifier()
            )
            for item in imports.imports:
                before = item.import_info
                retained = frozenset(
                    pair
                    for pair in before.names_and_aliases
                    if (pair[1] or pair[0].partition(".")[0]) in loaded
                )
                if runtime.from_import_info(before) and before.module_name == "typing":
                    item.import_info = runtime.from_import(
                        before.module_name,
                        before.level,
                        tuple(
                            pair
                            for pair in before.names_and_aliases
                            if pair[0] != "TYPE_CHECKING" or pair in retained
                        ),
                    )
                elif runtime.normal_import_info(before):
                    item.import_info = runtime.normal_import(
                        tuple(
                            pair
                            for pair in before.names_and_aliases
                            if pair[0] != "typing" or pair in retained
                        )
                    )
                else:
                    item.import_info = before
            return r[str].ok(imports.get_changed_source())

    @staticmethod
    def _apply_alias_rename(
        resource: p.Infra.RopeFile,
        candidate: p.Infra.RopeSourceModule,
        words: p.Infra.RopeWorder,
        source: str,
        *,
        selection: tuple[p.Infra.RopeSourceFragment, str, str],
    ) -> p.Result[str]:
        """Rename one aliased own-package import to its original binding.

        ``selection`` holds the aliased import fragment, its alias, and the
        original binding. The candidate module belongs to the same project
        that ``candidate_module`` bound, so its core owns the rename.

        Returns:
            The renamed candidate text, or the typed occupation or no-change
            refusal.

        """
        runtime = FlextInfraUtilitiesRopeRuntime
        refactors = FlextInfraUtilitiesRopeRuntimeRefactors
        fragment, alias, original = selection
        if resource.exists() and resource.read() != source:
            # The rename offsets belong to the held text epoch; rope computes
            # changes against the resource's own bytes. A divergent epoch
            # would splice foreign content into the candidate — refuse it as
            # typed evidence instead.
            return r[str].fail(
                f"import alias rename raced its source epoch: {resource.real_path}"
            )
        index = candidate.get_source_binding_index()
        # Rope's rename also rewrites the matching ``__all__`` entry, so an
        # alias the module publishes would vanish from its public contract.
        declarations = index.assignment_layouts(name="__all__")
        if any(layout.string_sequence is None for layout in declarations) or (
            not declarations and "__all__" in candidate.get_scope().get_defined_names()
        ):
            return r[str].fail(
                f"import alias rename needs a literal __all__ to prove the "
                f"public names: {alias} (original {original}) in "
                f"{resource.real_path}"
            )
        if any(alias in (layout.string_sequence or ()) for layout in declarations):
            return r[str].fail(
                f"import alias is published in __all__ and stays a public "
                f"name: {alias} (original {original}) in {resource.real_path}"
            )
        imported = index.context_at(fragment.start).environment.lookup(alias)
        offset = words.get_word_range(fragment.end - 1)[0]
        # Every reference the rename rewrites must still reach the import:
        # a nearer binding of the original name would capture it.
        references = (
            fragment.start,
            *(
                location.offset
                for location in runtime.runtime_find_occurrences(
                    candidate.pycore.project, resource, offset, resources=(resource,)
                )
            ),
        )
        for reference in references:
            existing = index.context_at(reference).environment.lookup(original)
            if existing is not None and not runtime.same_name(existing, imported):
                return r[str].fail(
                    f"import alias destination is occupied: {original} "
                    f"(alias {alias}) in {resource.real_path}"
                )
        changes = refactors.rename_changes(
            candidate.pycore.project,
            resource,
            offset,
            original,
            options=m.Infra.RopeRenameOptions(resources=(resource,), docs=False),
        )
        rewritten = FlextInfraUtilitiesRopeModulePatch._changed_source(
            candidate, changes
        )
        if rewritten == source:
            return r[str].fail(f"native import alias rename made no change: {alias}")
        return r[str].ok(value=rewritten)

    @classmethod
    def unalias_own_package_imports(
        cls,
        module: p.Infra.RopeSourceModule,
        *,
        package: str,
        source: str | None = None,
    ) -> p.Result[str]:
        """Plan imported bindings with expected refusals on the result boundary.

        ``source`` is the candidate text to canonicalize; omitted, it is the
        module's own current text on disk.

        Returns:
            Native candidate text, or a typed binding-collision/no-change refusal.

        Raises:
            TypeError: If native import aliases require Worder.
            ValueError: If the supplied native module has no source resource.

        """
        runtime = FlextInfraUtilitiesRopeRuntime
        refactors = FlextInfraUtilitiesRopeRuntimeRefactors
        resource = module.get_resource()
        if resource is None:
            msg = "import alias has no source resource"
            raise ValueError(msg)
        current = module.source_code if source is None else source
        while True:
            with cls.candidate_module(module, current) as candidate:
                words = runtime.runtime_callable("rope.base.worder", "Worder")(current)
                if not isinstance(words, p.Infra.RopeWorder):
                    msg = "native import aliases require Worder"
                    raise TypeError(msg)
                selected = next(
                    (
                        (fragment, alias, original)
                        for fragment in candidate.get_source_binding_index().fragments
                        if words.is_from_aliased(fragment.start)
                        if (provider := words.get_from_module(fragment.start))
                        is not None
                        and (provider == package or provider.startswith(f"{package}."))
                        if (alias := words.get_from_aliased(fragment.start)) is not None
                        and alias not in c.Infra.ALIAS_NAMES
                        if (original := words.get_word_at(fragment.start))
                    ),
                    None,
                )
                if selected is None:
                    return r[str].ok(current)
                fragment, alias, original = selected
                if alias == original:
                    current = refactors.content_change(
                        resource,
                        current,
                        (
                            m.Infra.SourceRewrite(
                                start=fragment.start, end=fragment.end, text=original
                            ),
                        ),
                    ).new_contents
                    continue
                renamed = cls._apply_alias_rename(
                    resource,
                    candidate,
                    words,
                    current,
                    selection=selected,
                )
                if renamed.failure:
                    return renamed
                current = renamed.value

    @classmethod
    def bind_published_names(
        cls,
        module: p.Infra.RopeSourceModule,
        source: str,
        *,
        route: Callable[
            [str, str, frozenset[t.StrTuple] | None], tuple[str, str] | None
        ],
    ) -> tuple[str, tuple[tuple[int, str, bool], ...]]:
        """Bind every published name through the lazy package that publishes it.

        ADR-028 Decision 10 forbids a name reached through a package or module
        object (``pkg.Name``) and a name imported from a module path. ``route``
        elects the package and name for one ``(owner, name)`` and the member
        paths read from it. Without paths it elects the declared class name
        instead, which serves a read whose published name is taken.

        Returns:
            The candidate text and, for each read that stays unbound, its line,
            its reason and whether the published name is already taken (false
            when no package publishes the name).

        Raises:
            ValueError: If the supplied native module has no source resource.

        """
        resource = module.get_resource()
        if resource is None:
            msg = "published names require a source resource"
            raise ValueError(msg)
        while True:
            with cls.candidate_module(module, source) as candidate:
                edits, violations = cls._published_name_edits(candidate, route)
            if not edits:
                return source, violations
            source = FlextInfraUtilitiesRopeRuntimeRefactors.content_change(
                resource, source, edits
            ).new_contents

    @classmethod
    def _published_name_edits(
        cls,
        module: p.Infra.RopeSourceModule,
        route: Callable[
            [str, str, frozenset[t.StrTuple] | None], tuple[str, str] | None
        ],
    ) -> tuple[tuple[p.Infra.SourceRewrite, ...], tuple[tuple[int, str, bool], ...]]:
        """Plan the first import whose names a lazy package publishes.

        Returns:
            The edits of that import, or the reads left without a route once
            no import can change.

        """
        source = module.source_code
        violations: list[tuple[int, str, bool]] = []
        for entry in module.get_source_binding_index().import_layouts():
            start, end = entry.region
            for selected in entry.aliases:
                edits, clauses, blocked, retained = cls._published_reads(
                    module, entry, selected, route
                )
                violations.extend(blocked)
                if not clauses:
                    continue
                kept = ", ".join(
                    f"{name} as {local}" if local else name
                    for name, local, _ in (
                        item for item in entry.aliases if retained or item != selected
                    )
                )
                origin = f"from {entry.module_name} " if entry.module_name else ""
                indent = source[source.rfind("\n", 0, start) + 1 : start]
                text = f"\n{indent}".join((
                    *((f"{origin}import {kept}",) if kept else ()),
                    *clauses,
                ))
                statement = m.Infra.SourceRewrite(start=start, end=end, text=text)
                return (*edits, statement), ()
        return (), tuple(violations)

    @classmethod
    def _published_reads(
        cls,
        module: p.Infra.RopeSourceModule,
        entry: p.Infra.RopeSourceImportLayout,
        selected: tuple[str, str | None, tuple[int, int]],
        route: Callable[
            [str, str, frozenset[t.StrTuple] | None], tuple[str, str] | None
        ],
    ) -> tuple[
        tuple[p.Infra.SourceRewrite, ...],
        tuple[str, ...],
        tuple[tuple[int, str, bool], ...],
        bool,
    ]:
        """Route the reads of one imported name or package object.

        Returns:
            The read edits, the import clauses that serve them, the reads no
            route binds, and whether the original import is still read.

        """
        imported, alias, _ = selected
        source = module.source_code
        local = alias or imported
        home = module.get_source_binding_index().context_at(entry.region[0]).environment
        binding = home.lookup(local)
        named = (
            route(entry.module_name, imported, frozenset())
            if entry.module_name
            else None
        )
        owner = ".".join(filter(None, (entry.module_name, imported)))
        if (
            binding is not None
            and entry.module_name
            and named is not None
            and named != (entry.module_name, imported)
        ):
            # Another class may serve this one: what the module reads decides.
            paths = frozenset(
                cls._member_path(source, end)
                for _, end in cls._bound_reads(module, local, binding)
            )
            named = route(entry.module_name, imported, paths)
        if binding is None or named == (entry.module_name, imported):
            return (), (), (), True
        if named is not None and not named[1]:
            line = source.count("\n", 0, entry.region[0]) + 1
            return (), (), ((line, cls._missing_route(named[0], owner), False),), True
        members, dot = c.Infra.IDENTIFIER_PATTERN, c.Infra.MEMBER_DOT_PATTERN
        if named is None and not any(
            route(owner, member.group(), frozenset())
            for found in re.finditer(rf"\b{re.escape(local)}{dot.pattern}", source)
            if (member := members.match(source, found.end()))
        ):
            return (), (), (), True
        if named is not None and alias:
            clause = f"from {named[0]} import {named[1]} as {alias}"
            return (), (clause,), (), False
        return cls._routed_reads(
            module,
            cls._bound_reads(module, local, binding),
            (owner, named),
            (home, binding),
            route,
        )

    @staticmethod
    def _member_path(source: str, end: int) -> t.StrTuple:
        """Read the dotted members that follow one read.

        Returns:
            The member names in order, empty for a read of the name itself.

        """
        path: list[str] = []
        while (dot := c.Infra.MEMBER_DOT_PATTERN.match(source, end)) and (
            member := c.Infra.IDENTIFIER_PATTERN.match(source, dot.end())
        ):
            path.append(member.group())
            end = member.end()
        return tuple(path)

    @staticmethod
    def _bound_reads(
        module: p.Infra.RopeSourceModule, local: str, binding: p.Infra.RopePyName
    ) -> tuple[tuple[int, int], ...]:
        """Locate the reads of one import binding by lexical scope alone.

        An import binds its name lexically, so the syntax tree and the scope of
        each read decide it. Only a quoted annotation naming the import needs the
        native finder, which infers every call of the module.

        Returns:
            The source range of every read of the binding.

        """
        index = module.get_source_binding_index()
        nodes = tuple(ast.walk(module.get_ast()))
        if any(
            isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and local in node.value
            for node in nodes
        ) and index.quoted_annotation_references(local):
            finder = FlextInfraUtilitiesRopeRuntimeRefactors.create_occurrence_finder(
                module.pycore.project, local, binding, imports=False
            )
            return tuple(
                read.get_word_range()
                for read in finder.find_occurrences(pymodule=module)
            )
        source = module.source_code
        starts = (0, *(found.end() for found in re.finditer(r"\n", source)))
        return tuple(
            (start, start + len(local))
            for node in nodes
            if isinstance(node, ast.Name) and node.id == local
            for line in (starts[node.lineno - 1],)
            for start in (
                line
                + len(
                    source[line : line + node.col_offset]
                    .encode(c.DEFAULT_ENCODING)[: node.col_offset]
                    .decode(c.DEFAULT_ENCODING)
                ),
            )
            if index.context_at(start).environment.lookup(local) is binding
        )

    @classmethod
    def _routed_reads(
        cls,
        module: p.Infra.RopeSourceModule,
        reads: tuple[tuple[int, int], ...],
        origin: tuple[str, tuple[str, str] | None],
        lexical: tuple[p.Infra.RopeScope, p.Infra.RopePyName],
        route: Callable[
            [str, str, frozenset[t.StrTuple] | None], tuple[str, str] | None
        ],
    ) -> tuple[
        tuple[p.Infra.SourceRewrite, ...],
        tuple[str, ...],
        tuple[tuple[int, str, bool], ...],
        bool,
    ]:
        """Rewrite each native read to the published name that serves it.

        Returns:
            The read edits, the import clauses that serve them, the reads no
            route binds, and whether the original import is still read.

        """
        owner, named = origin
        source = module.source_code
        edits: list[p.Infra.SourceRewrite] = []
        clauses = {} if named is None else {named: None}
        blocked: list[tuple[int, str, bool]] = []
        retained = False
        for start, name_end in reads:
            target, end = named, name_end
            if named is None:
                dot = c.Infra.MEMBER_DOT_PATTERN.match(source, end)
                member = (
                    c.Infra.IDENTIFIER_PATTERN.match(source, dot.end()) if dot else None
                )
                if member is None:
                    retained = True
                    continue
                end = member.end()
                target = route(
                    owner, member.group(), frozenset({cls._member_path(source, end)})
                )
            member_path = "".join(source[name_end:end].split())
            if target is None:
                retained = True
            elif not target[1]:
                line = source.count("\n", 0, start) + 1
                blocked.append((
                    line,
                    cls._missing_route(target[0], f"{owner}{member_path}"),
                    False,
                ))
            elif served := next(
                (
                    elected
                    # The declared name is asked for only where the first is taken.
                    for elected in chain(
                        (target,), (route(*taken, None) for taken in (target,))
                    )
                    if elected is not None
                    and cls._reads_published_name(
                        module, start, elected, lexical, route
                    )
                ),
                None,
            ):
                clauses[served] = None
                edits.append(
                    m.Infra.SourceRewrite(start=start, end=end, text=served[1])
                )
            else:
                line = source.count("\n", 0, start) + 1
                taken = f"name {target[1]} of {target[0]} is already taken"
                read = f"{source[start:name_end]}{member_path}"
                blocked.append((line, f"{read}: {taken}", True))
        return (
            tuple(edits),
            tuple(f"from {package} import {name}" for package, name in clauses),
            tuple(blocked),
            retained or bool(blocked),
        )

    @staticmethod
    def _missing_route(package: str, read: str) -> str:
        """Name the owner, the name and the forms that would publish it.

        Returns:
            The reason of a read that no route binds.

        """
        name = read.rpartition(".")[2]
        forms = "; ".join(c.Infra.PUBLICATION_FORMS)
        return f"{package} does not publish {read}: publish {name} there as {forms}"

    @staticmethod
    def _reads_published_name(
        module: p.Infra.RopeSourceModule,
        offset: int,
        target: tuple[str, str],
        lexical: tuple[p.Infra.RopeScope, p.Infra.RopePyName],
        route: Callable[
            [str, str, frozenset[t.StrTuple] | None], tuple[str, str] | None
        ],
    ) -> bool:
        """Report whether the published name is free, or already bound to it.

        Returns:
            Whether a read at ``offset`` can use the published name directly.

        """
        home, binding = lexical
        bound = home.lookup(target[1])
        reader = module.get_source_binding_index().context_at(offset).environment
        return reader.lookup(target[1]) is bound and (
            bound is None
            or bound is binding
            or (
                isinstance(bound, p.Infra.RopeImportedName)
                and target
                in {
                    held := (
                        bound.imported_module.module_name or "",
                        bound.imported_name,
                    ),
                    route(*held, frozenset()),
                }
            )
        )


__all__: list[str] = ["FlextInfraUtilitiesRopeModulePatch"]
