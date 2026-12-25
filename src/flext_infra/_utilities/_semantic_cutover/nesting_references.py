"""Binding-aware reference rewrites for automatic class nesting.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import itertools
from collections.abc import Callable, Container, Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING

from flext_infra import c, m, p
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeCore,
    FlextInfraUtilitiesRopeRuntimeModules,
    FlextInfraUtilitiesRopeRuntimeRefactors,
    FlextInfraUtilitiesRopeRuntimeTypes,
    FlextInfraUtilitiesRopeStructure,
)
from flext_infra._utilities._semantic_cutover import (
    FlextInfraUtilitiesSemanticCutoverNestingModuleAliases,
    FlextInfraUtilitiesTypesSemanticNesting,
)

if TYPE_CHECKING:
    from flext_infra import t


class FlextInfraUtilitiesSemanticCutoverNestingReferences(
    FlextInfraUtilitiesSemanticCutoverNestingModuleAliases,
):
    """Rewrite imports and usages of classes moved below a module owner."""

    class _NestingReferences:
        """Plan one module's import and reference rewrites to the nested owners.

        Rope owns every fact: the source binding index supplies reference
        roles, structural scopes and import layouts, the occurrence finder
        supplies primary ranges, and rope scopes resolve each binding.
        """

        _ANNOTATION_ROLES = frozenset({
            "parameter-annotation",
            "return-annotation",
            "variable-annotation",
            "type-alias-value",
        })
        _FUNCTION_HEADER_ROLES = frozenset({"type-parameter-expression"})
        _CLASS_HEADER_ROLES = frozenset({
            "class-base",
            "class-keyword",
            "type-parameter-expression",
        })
        _FUNCTION_ROLES = frozenset({
            "lambda-body",
            "comprehension-first-iter",
            "comprehension-inner",
            "comprehension-store",
        })
        _SKIPPED_ROLES = frozenset({"formal-token", "lambda-formal", "type-alias-name"})

        def __init__(
            self,
            *,
            module_bindings: tuple[
                Mapping[str, Mapping[str, str]],
                Mapping[str, p.Infra.RopeResource],
                frozenset[str],
            ],
            definitions: Mapping[str, str],
            native: tuple[p.Infra.RopeProject, p.Infra.RopeFile],
            inventory: tuple[str, Mapping[Path, str]],
            resolvers: tuple[
                Callable[..., str],
                Callable[[p.Infra.LogicalStatement], str],
                Callable[..., tuple[str, str]],
            ],
        ) -> None:
            source, sources = inventory
            bindings_by_module, providers_by_module, self.spellings = module_bindings
            self.imported_module, self.member_name, self.import_route = resolvers
            self.bindings_by_module = bindings_by_module
            self.definitions = definitions
            self.sources = sources
            self.project, self.resource = native
            self.original = FlextInfraUtilitiesRopeCore.resolve_pymodule(
                self.project,
                self.resource,
            )
            self.module_name = self.original.get_name()
            self.is_package_init = Path(self.resource.real_path).name == c.Infra.INIT_PY
            if source != self.original.source_code:
                msg = "nesting reference proof requires the immutable original source"
                raise ValueError(msg)
            self.index = self.original.get_source_binding_index()
            self.statements = tuple(
                FlextInfraUtilitiesRopeStructure.logical_statements(source)
            )
            self.top_level = tuple(
                statement for statement in self.statements if statement.indent == 0
            )
            self.elected_source = source
            self.identities: list[
                tuple[p.Infra.RopePyName, p.Infra.RopeSemanticModule, str]
            ] = []
            for module, bindings in bindings_by_module.items():
                provider = FlextInfraUtilitiesRopeRuntimeTypes.require_semantic_module(
                    FlextInfraUtilitiesRopeCore.resolve_pymodule(
                        self.project,
                        providers_by_module[module],
                    ),
                )
                self.identities.extend(
                    (provider.get_attribute(name), provider, f"{owner}.{name}")
                    for name, owner in bindings.items()
                )
            self.future_annotations = False
            self.wildcard_names: set[str] = set()
            self.retired_imports: set[str] = set()
            self.retired_layouts: list[
                tuple[p.Infra.RopeSourceImportLayout, frozenset[int]]
            ] = []

        def _destination(
            self, module: str, prefix: str, scope: p.Infra.RopeScope
        ) -> str:
            runtime = FlextInfraUtilitiesRopeRuntimeModules
            root, separator, suffix = prefix.partition(".")
            if module == self.original.get_name():
                selected = prefix
            else:
                elected_module = runtime.build_string_module(
                    self.project,
                    self.elected_source,
                    resource=self.resource,
                )
                self.elected_source, selected = runtime.import_binding(
                    self.project,
                    elected_module,
                    module,
                    root,
                )
                if separator:
                    selected = f"{selected}.{suffix}"
            current = runtime.build_string_module(
                self.project,
                self.elected_source,
                resource=self.resource,
            )
            selected_root = selected.partition(".")[0]
            previous = runtime.expression_name(self.original.get_scope(), selected_root)
            elected_binding = runtime.expression_name(
                current.get_scope(), selected_root
            )
            if (
                module != self.original.get_name()
                and previous is not None
                and not runtime.same_name(previous, elected_binding)
            ):
                msg = f"occupied native nesting destination: {selected}"
                raise ValueError(msg)
            return FlextInfraUtilitiesTypesSemanticNesting.checked_type_reference(
                scope,
                selected,
            )

        def _moved_matches(
            self, actual: p.Infra.RopePyName | None
        ) -> list[tuple[p.Infra.RopeSemanticModule, str]]:
            """Match one binding to the moved members it is declared by.

            Native name comparison equates bindings by their builtin value, so
            ``LIMIT = len`` alone would claim every ``len``. A moved member is
            the binding itself: its declaration site must be the same too.

            Returns:
                The provider and destination of every matching moved member.

            """
            if actual is None:
                return []
            site = self._declaration_site(actual)
            return [
                (origin, bound)
                for identity, origin, bound in self.identities
                if FlextInfraUtilitiesRopeRuntimeModules.same_name(identity, actual)
                and self._declaration_site(identity) == site
            ]

        @staticmethod
        def _declaration_site(
            name: p.Infra.RopePyName,
        ) -> tuple[str | None, int | None]:
            """Locate one declaration by file and line.

            A quoted annotation is resolved over a second parse of its module,
            so the module object itself does not identify the declaration.

            Returns:
                The declaring file, when it has one, and the line.

            """
            holder, line = name.get_definition_location()
            resource = None if holder is None else holder.get_resource()
            return (None if resource is None else resource.path), line

        def _replacement(
            self,
            scope: p.Infra.RopeScope,
            expression: str,
            offset: int,
        ) -> str | None:
            if expression.rpartition(".")[-1] not in self.spellings:
                return None
            runtime = FlextInfraUtilitiesRopeRuntimeModules
            root = expression.partition(".")[0]
            actual = runtime.expression_name(scope, expression)
            matches = self._moved_matches(actual)
            root_binding = runtime.expression_name(scope, root)
            if not matches and not isinstance(root_binding, p.Infra.RopeAssignedName):
                return None
            proof = FlextInfraUtilitiesRopeStructure
            declarations = proof.single_reaching_declarations(
                self.original,
                scope,
                root,
            )
            self._reject_ambiguous_alias(expression, declarations)
            if not matches:
                return None
            FlextInfraUtilitiesTypesSemanticNesting.require_nesting_binding(
                (self.project, self.original, scope),
                expression,
                offset,
                self.sources,
            )
            replacements = {
                self._matched_destination(scope, expression, actual, match)
                for match in matches
            }
            if len(replacements) != 1:
                msg = (
                    "ambiguous native nesting destinations: "
                    f"{expression}: {sorted(replacements)}"
                )
                raise ValueError(msg)
            return replacements.pop()

        def _reject_ambiguous_alias(
            self,
            expression: str,
            declarations: Sequence[tuple[p.Infra.LogicalStatement, int]],
        ) -> None:
            runtime = FlextInfraUtilitiesRopeRuntimeModules
            if len(declarations) > 1:
                for row, _offset in declarations:
                    if row.category not in {
                        c.Infra.StatementCategory.IMPORT,
                        c.Infra.StatementCategory.FROM_IMPORT,
                    }:
                        continue
                    imported = runtime.build_string_module(
                        self.project,
                        row.text.strip(),
                        resource=self.resource,
                    )
                    candidate = runtime.expression_name(
                        imported.get_scope(), expression
                    )
                    if self._moved_matches(candidate):
                        msg = (
                            "ambiguous or reassigned native "
                            f"nesting alias: {expression}"
                        )
                        raise ValueError(msg)

        def _matched_destination(
            self,
            scope: p.Infra.RopeScope,
            expression: str,
            actual: p.Infra.RopePyName | None,
            match: tuple[p.Infra.RopeSemanticModule, str],
        ) -> str:
            runtime = FlextInfraUtilitiesRopeRuntimeModules
            origin, bound = match
            owner, member = bound.split(".", maxsplit=1)
            receiver, separator, _name = expression.rpartition(".")
            provider = origin
            if separator:
                receiver_name = runtime.expression_name(scope, receiver)
                if receiver_name is None:
                    msg = f"unresolved native nesting receiver: {expression}"
                    raise ValueError(msg)
                provider = FlextInfraUtilitiesRopeRuntimeTypes.require_semantic_module(
                    receiver_name.get_object(),
                )
            elif isinstance(actual, p.Infra.RopeImportedName):
                provider = FlextInfraUtilitiesRopeRuntimeTypes.require_semantic_module(
                    actual.imported_module.get_object(),
                )
            module, prefix = self.import_route(
                self.project,
                (provider, origin),
                owner,
                self.sources,
                consumer=self.original.get_name(),
            )
            destination = (
                f"{receiver}.{prefix}"
                if separator and module == provider.get_name()
                else self._destination(module, prefix, scope)
            )
            return f"{destination}.{member}"

        def type_reference(
            self,
            scope: p.Infra.RopeScope,
            expression: str,
        ) -> str | None:
            """Rewrite a quoted reference through its longest moved prefix.

            Returns:
                The rewritten reference, or ``None`` when no prefix of the
                dotted expression names a moved member.

            """
            offset = len(self.original.source_code)
            parts = expression.split(".")
            for size in range(len(parts), 0, -1):
                moved = self._replacement(scope, ".".join(parts[:size]), offset)
                if moved is not None:
                    return ".".join((moved, *parts[size:]))
            return None

        def rewrites_module(self, quoted: Sequence[p.Infra.SourceRewrite]) -> bool:
            """Report whether any occurrence here can reach a moved member.

            A name written here declares a member instead of reading it, so a
            module that only declares members needs no reference rewrite.

            Returns:
                Whether the module holds a quoted edit, a retired import, a
                wildcard, an export list or a read of a moved member's spelling.

            """
            if quoted or self.retired_layouts or self.index.name_offsets("__all__"):
                return True
            if any(
                name == "*"
                for layout in self.index.import_layouts()
                for name, _alias, _region in layout.aliases
            ):
                return True
            source = self.original.source_code
            # Only a bare name written here declares; an attribute store on a
            # moved member still reaches it.
            return any(
                self.index.context_at(offset).access not in {"write", "delete"}
                or source[:offset].rstrip().endswith(".")
                for name in self.spellings & self.index.accessed_names()
                for offset in self.index.name_offsets(name)
            )

        def _import_owner(self, statement: str, name: str, local: str) -> str | None:
            """Admit an import only through its original native declaration.

            Returns:
                The original owner name, or ``None`` when the import has no
                provenance match.

            Raises:
                ValueError: When the import has no imported-name provenance or
                    is ambiguous.

            """
            runtime = FlextInfraUtilitiesRopeRuntimeModules
            imported = runtime.build_string_module(
                self.project,
                statement,
                resource=self.resource,
            )
            actual = imported.get_scope().get_names().get(local)
            matches = self._moved_matches(actual)
            if not matches:
                return None
            match actual:
                case p.Infra.RopeImportedName():
                    provider = (
                        FlextInfraUtilitiesRopeRuntimeTypes.require_semantic_module(
                            actual.imported_module.get_object(),
                        )
                    )
                case _:
                    msg = (
                        f"native nesting import has no imported-name provenance: {name}"
                    )
                    raise ValueError(msg)
            if len(matches) != 1:
                msg = f"ambiguous native nesting import: {provider.get_name()}.{name}"
                raise ValueError(msg)
            origin, bound = matches[0]
            owner, _member = bound.split(".", maxsplit=1)
            module, prefix = self.import_route(
                self.project,
                (provider, origin),
                owner,
                self.sources,
                consumer=self.original.get_name(),
            )
            self._destination(module, prefix, self.original.get_scope())
            return owner

        def prove_imports(self) -> None:
            """Prove every member import before any reference reads it.

            Records future annotations, wildcard names and retired imports. The
            proof that retires an import also admits its local spelling, so the
            import and its uses are always rewritten together.
            """
            source = self.original.source_code
            for layout in self.index.import_layouts():
                if layout.module_region is None:
                    continue
                if layout.module_name == "__future__" and any(
                    name == "annotations" for name, _alias, _region in layout.aliases
                ):
                    self.future_annotations = True
                bindings = self.bindings_by_module.get(
                    self.imported_module(
                        layout.module_name,
                        layout.level,
                        module_name=self.module_name,
                        is_package_init=self.is_package_init,
                    ),
                    {},
                )
                if any(name == "*" for name, _alias, _region in layout.aliases):
                    self.wildcard_names.update(bindings)
                    continue
                statement = source[layout.region[0] : layout.region[1]]
                retired = frozenset(
                    position
                    for position, (name, alias, _region) in enumerate(layout.aliases)
                    if self._import_owner(statement, name, alias or name) is not None
                )
                if retired:
                    spelled = frozenset(
                        alias or name
                        for position, (name, alias, _region) in enumerate(
                            layout.aliases
                        )
                        if position in retired
                    )
                    self.retired_imports.update(spelled)
                    self.spellings |= spelled
                    self.retired_layouts.append((layout, retired))

        def _resolves_bare_after_nesting(
            self, context: p.Infra.RopeSourceBindingContext, offset: int
        ) -> bool:
            """Report whether a moved class stays reachable by its bare name here.

            References are rewritten before the structural move, so the current
            source cannot answer this; the plan can. A nested class suite looks
            names up in the module globals, and the owner name is not bound
            until that class statement finishes, so the planner leaves both
            ends of an immediate suite reference at module level. A method body
            does not see the owner scope either, so there the qualified form is
            the one that resolves when the method later runs. A class header
            belongs to the suite around the class, so only a class body decides
            the name; a nested model's decorator in the owner body keeps the
            bare name of a member that moved above it. An annotation inside a
            class that is itself being nested does not resolve as a bare name:
            the undefined-name gate rejects it, including the class's own
            annotations. An annotation directly on the owner still sees those
            siblings. Walking the rope structural scopes outward, a function
            body therefore means qualify, an annotation inside a moved class
            means qualify, and any other reference that lands in the owner body
            keeps the bare name.

            Returns:
                The resulting ``bool``.

            """
            role = context.role
            if role in self._FUNCTION_ROLES:
                return False
            in_annotation = role in self._ANNOTATION_ROLES
            current: p.Infra.RopeScope | None = context.structural_scope
            header = True
            while current is not None:
                kind = current.get_kind()
                if kind == c.Infra.RopeScopeKind.MODULE:
                    return self._module_keeps_bare_name(offset)
                if kind == c.Infra.RopeScopeKind.CLASS:
                    if not (header and role in self._CLASS_HEADER_ROLES):
                        return self._class_body_keeps_bare_name(
                            current, in_annotation=in_annotation
                        )
                elif not (
                    kind == c.Infra.RopeScopeKind.FUNCTION
                    and header
                    and self._function_header_reference(role)
                ):
                    return False
                header = False
                current = current.parent
            return False

        def _function_header_reference(self, role: str) -> bool:
            """Report whether a role belongs to a function header, not its body.

            Decorators and defaults already belong to the enclosing scope; only
            the header annotations and type parameters of the function reach it
            without being its body.

            Returns:
                Whether the reference sits in the function header.

            """
            header_annotation = (
                role in {"parameter-annotation", "return-annotation"}
                and not self.future_annotations
            )
            return header_annotation or role in self._FUNCTION_HEADER_ROLES

        def _module_keeps_bare_name(self, offset: int) -> bool:
            """Decide a reference that lands in one module-level statement.

            A moved module binding executes in the owner body, unless its
            dotted destination is a generic scope of its own: that class hides
            the owner namespace from the value it encloses.

            Returns:
                Whether the enclosing top-level member keeps the bare name.

            """
            enclosing = [
                statement
                for statement in self.top_level
                if statement.start_offset <= offset
            ]
            if not enclosing:
                return False
            statement = enclosing[-1]
            if statement.text.lstrip().startswith("@"):
                following = [
                    item
                    for item in self.top_level
                    if item.start_offset > statement.start_offset
                    and not item.text.lstrip().startswith("@")
                ]
                if not following:
                    return False
                statement = following[0]
            if statement.category not in {
                c.Infra.StatementCategory.CLASS_DEF,
                c.Infra.StatementCategory.FUNC_DEF,
                c.Infra.StatementCategory.TYPE_ALIAS,
                c.Infra.StatementCategory.ASSIGN,
                c.Infra.StatementCategory.ANN_ASSIGN,
            }:
                return False
            destination = self.definitions.get(self.member_name(statement))
            return destination is not None and "." not in destination

        def _class_body_keeps_bare_name(
            self, scope: p.Infra.RopeScope, *, in_annotation: bool
        ) -> bool:
            """Decide a reference that lands in the body of one class scope.

            Returns:
                ``True`` when the class is the owner or a moved member and the
                reference is not an annotation inside a class being nested.

            """
            name = scope.pyobject.get_name()
            if in_annotation and name in self.definitions:
                return False
            return name in self.definitions or name in set(self.definitions.values())

        def _validate_wildcard_binding(
            self,
            context: p.Infra.RopeSourceBindingContext,
            expression: str,
            actual: p.Infra.RopePyName | None,
        ) -> None:
            if actual is not None or expression not in self.wildcard_names:
                return
            match context.environment.lookup(expression):
                case None:
                    msg = f"unresolved native wildcard nesting reference: {expression}"
                    raise ValueError(msg)
                case p.Infra.RopeImportedName():
                    msg = f"unresolved native nesting import reference: {expression}"
                    raise ValueError(msg)
                case _:
                    pass

        @staticmethod
        def _type_parameter_root(
            context: p.Infra.RopeSourceBindingContext, root: str
        ) -> bool:
            # Native type-parameter bindings distinguish them from module aliases.
            return isinstance(
                context.environment.lookup(root),
                FlextInfraUtilitiesRopeRuntimeModules.runtime_type(
                    "rope.base.sourcebindings", "TypeParameterName"
                ),
            )

        @classmethod
        def _binds_in_place(
            cls,
            occurrence: p.Infra.RopeOccurrence,
            context: p.Infra.RopeSourceBindingContext,
        ) -> bool:
            """Return whether the occurrence spells a binding, not a reference.

            Definitions, assignment and deletion targets, keyword argument
            names and formal parameters are written by their own syntax, so a
            rewrite must leave them exactly as they are.

            Returns:
                Whether the occurrence keeps its spelling.

            """
            return (
                occurrence.is_defined()
                or occurrence.is_written()
                or occurrence.is_function_keyword_parameter()
                or context.role in cls._SKIPPED_ROLES
                or context.access in {"write", "delete"}
            )

        def _reference_edit(
            self,
            occurrence: p.Infra.RopeOccurrence,
        ) -> m.Infra.SourceRewrite | None:
            """Authorize one reference in the immutable original native scope.

            Returns:
                The rewrite of the reference's dotted primary, or ``None`` when
                it keeps its spelling.

            Raises:
                ValueError: When a local binding hides the destination.

            """
            context = self.index.context_at(occurrence.offset)
            start, end = occurrence.get_primary_range()
            expression = "".join(self.original.source_code[start:end].split())
            # A store through a receiver still reaches the moved member.
            spelled = (
                self._binds_in_place(occurrence, context) and "." not in expression
            )
            if (
                spelled
                or not all(part.isidentifier() for part in expression.split("."))
                or self._type_parameter_root(context, expression.partition(".")[0])
                or (
                    expression in self.definitions
                    and self._resolves_bare_after_nesting(context, start)
                )
            ):
                return None
            runtime = FlextInfraUtilitiesRopeRuntimeModules
            scope = runtime.reading_scope(
                self.original, start, expression.partition(".")[0]
            )
            if scope is None:
                return None
            actual = runtime.expression_name(scope, expression)
            self._validate_wildcard_binding(context, expression, actual)
            bound = self._replacement(scope, expression, start)
            if bound is None:
                return None
            if (
                runtime.reading_scope(self.original, start, bound.partition(".")[0])
                is None
            ):
                msg = f"shadowed native nesting destination: {bound}"
                raise ValueError(msg)
            return m.Infra.SourceRewrite(start=start, end=end, text=bound)

        def _reference_edits(self) -> Sequence[m.Infra.SourceRewrite]:
            """Collect the outermost rewrite of every proven reference.

            Returns:
                Disjoint reference rewrites in source order.

            """
            import_regions = tuple(
                layout.region for layout in self.index.import_layouts()
            )
            finder = FlextInfraUtilitiesRopeRuntimeRefactors.lexical_occurrence_finder
            occurrences = sorted(
                (
                    occurrence
                    for name in self.spellings & self.index.accessed_names()
                    for code in (frozenset(self.index.name_offsets(name)),)
                    for occurrence in finder(self.project, name).find_occurrences(
                        pymodule=self.original
                    )
                    if occurrence.offset in code
                    and not any(
                        first <= occurrence.offset < last
                        for first, last in import_regions
                    )
                ),
                key=lambda occurrence: occurrence.offset,
            )
            edits = [
                edit
                for occurrence in occurrences
                if (edit := self._reference_edit(occurrence)) is not None
            ]
            return [
                edit
                for edit in edits
                if not any(
                    other is not edit
                    and other.start <= edit.start
                    and edit.end <= other.end
                    for other in edits
                )
            ]

        def _export_edits(self) -> Sequence[m.Infra.SourceRewrite]:
            """Drop retired names from literal ``__all__`` sequences.

            Returns:
                Rewrites removing each retired string and its separator.

            """
            retired = self.definitions.keys() | self.retired_imports
            edits: list[m.Infra.SourceRewrite] = []
            for layout in self.index.assignment_layouts(
                name="__all__", include_string_tokens=True
            ):
                if (
                    layout.kind not in {"Assign", "AnnAssign"}
                    or len(layout.targets) != 1
                    or layout.string_tokens is None
                    or layout.value is None
                    or all(value not in retired for value, _ in layout.string_tokens)
                ):
                    continue
                edits.extend(
                    self._sequence_edits(
                        layout.value,
                        layout.string_tokens,
                        retired,
                    )
                )
            return edits

        def _sequence_edits(
            self,
            value: tuple[int, int],
            tokens: Sequence[tuple[str, tuple[int, int]]],
            retired: Container[str],
        ) -> Sequence[m.Infra.SourceRewrite]:
            """Remove retired literals while the declaration stays a sequence.

            A tuple that keeps one entry keeps its trailing comma, and a bare
            tuple that keeps none becomes an empty tuple, so the declaration
            never degrades into one string.

            Returns:
                Rewrites over the declaration's own value region.

            """
            source = self.original.source_code
            kept = [region for name, region in tokens if name not in retired]
            opening = source[value[0]]
            if not kept and opening not in "([{":
                return (m.Infra.SourceRewrite(start=value[0], end=value[1], text="()"),)
            edits = [
                m.Infra.SourceRewrite(
                    start=start, end=self._separator_end(end), text=""
                )
                for name, (start, end) in tokens
                if name in retired
            ]
            if (
                opening not in "[{"
                and len(kept) == 1
                and self._separator_end(kept[0][1]) == kept[0][1]
            ):
                edits.append(
                    m.Infra.SourceRewrite(start=kept[0][1], end=kept[0][1], text=",")
                )
            return edits

        def _separator_end(self, end: int) -> int:
            """Return the end of the comma and spacing that follow one literal.

            Returns:
                The offset after the separator, or ``end`` when none follows.

            """
            source = self.original.source_code
            cursor = end
            while cursor < len(source) and source[cursor] in " \t":
                cursor += 1
            if cursor >= len(source) or source[cursor] != ",":
                return end
            cursor += 1
            while cursor < len(source) and source[cursor].isspace():
                cursor += 1
            return cursor

        def rewritten(self, quoted: Sequence[p.Infra.SourceRewrite]) -> str:
            """Return the module source with every proven rewrite applied.

            Returns:
                The rewritten source, retired imports removed at every level.

            """
            edits = [
                *quoted,
                *self._reference_edits(),
                *self._export_edits(),
                *self._import_edits(),
            ]
            return FlextInfraUtilitiesRopeRuntimeRefactors.content_change(
                self.resource, self.original.source_code, edits
            ).new_contents

        def _import_edits(self) -> Sequence[m.Infra.SourceRewrite]:
            """Remove retired aliases through rope's import layouts at any depth.

            A statement keeps its surviving aliases. A statement that loses
            every alias leaves its suite; when that empties an indented suite,
            the first such statement becomes ``pass`` so the suite stays valid.

            Returns:
                Rewrites over the original import regions.

            """
            emptied = {
                layout.region[0]
                for layout, retired in self.retired_layouts
                if len(retired) == len(layout.aliases)
            }
            suites, guards = self._emptied_suites(emptied)
            edits: list[m.Infra.SourceRewrite] = list(
                itertools.starmap(self._statement_removal, guards)
            )
            for layout, retired in self.retired_layouts:
                start, end = layout.region
                if any(first <= start < last for first, last in guards):
                    continue
                if start not in emptied:
                    edits.extend(self._alias_removals(layout, retired))
                elif start in suites:
                    edits.append(
                        m.Infra.SourceRewrite(start=start, end=end, text="pass")
                    )
                else:
                    edits.append(self._statement_removal(start, end))
            return edits

        def _alias_removals(
            self,
            layout: p.Infra.RopeSourceImportLayout,
            retired: Container[int],
        ) -> Sequence[m.Infra.SourceRewrite]:
            """Remove each retired alias with its own separator and comment.

            When every alias of a parenthesized import stands alone on its
            line with its own comma (the last may omit it), a retired alias
            leaves with that whole line and its comment, and the comment lines
            that follow stay. Otherwise an alias before the last surviving one
            leaves up to the next alias, and the aliases after it leave from
            the end of that surviving name to the end of the last one.

            Returns:
                One removal per retired alias or trailing run.

            """
            source = self.original.source_code
            spans = [span for _name, _alias, span in layout.aliases]
            last_kept = max(
                position for position in range(len(spans)) if position not in retired
            )
            lines_removal = [
                self._own_alias_line(span, last=position == len(spans) - 1)
                for position, span in enumerate(spans)
            ]
            closing = "".join(
                line.partition("#")[0]
                for line in source[spans[-1][1] : layout.region[1]].splitlines()
            ).split()
            per_line = (
                "(" in source[layout.region[0] : spans[0][0]]
                and all(removal is not None for removal in lines_removal)
                and (closing == [")"] or self._comma_on_own_line(spans[-1]))
            )
            edits: list[m.Infra.SourceRewrite] = []
            for position in (item for item in range(len(spans)) if item in retired):
                removal = lines_removal[position]
                if per_line and removal is not None:
                    edits.append(removal)
                elif position < last_kept:
                    edits.append(
                        m.Infra.SourceRewrite(
                            start=spans[position][0],
                            end=spans[position + 1][0],
                            text="",
                        )
                    )
            if not per_line and last_kept < len(spans) - 1:
                edits.append(
                    m.Infra.SourceRewrite(
                        start=spans[last_kept][1], end=spans[-1][1], text=""
                    )
                )
            return edits

        def _comma_on_own_line(self, span: tuple[int, int]) -> bool:
            """Return whether an alias's comma follows it on the same line.

            Returns:
                Whether the comma sits on the alias's own line.

            """
            lines = self.original.lines
            close = lines.get_line_end(lines.get_line_number(span[0]))
            after = self.original.source_code[span[1] : close].lstrip(" \t")
            return after.startswith(",")

        def _own_alias_line(
            self, span: tuple[int, int], *, last: bool
        ) -> m.Infra.SourceRewrite | None:
            """Return the removal of an alias's whole line when it stands alone.

            The alias must be followed by its own comma unless it is the last.

            Returns:
                The line removal with its trailing comment, or no removal when
                the line holds anything else.

            """
            source = self.original.source_code
            lines = self.original.lines
            start, end = span
            line = lines.get_line_number(start)
            head = lines.get_line_start(line)
            close = lines.get_line_end(line)
            after = source[end:close].lstrip(" \t")
            if not last and not after.startswith(","):
                return None
            rest = after.removeprefix(",").strip()
            if source[head:start].strip() or (rest and not rest.startswith("#")):
                return None
            return m.Infra.SourceRewrite(
                start=head, end=min(close + 1, len(source)), text=""
            )

        def _code_start(self, statement: p.Infra.LogicalStatement) -> int:
            """Return where a rope logical statement's code begins.

            Returns:
                The offset after the statement's indentation.

            """
            lines = self.original.lines
            return lines.get_line_start(statement.line) + statement.indent

        def _emptied_suites(
            self, emptied: set[int]
        ) -> tuple[set[int], set[tuple[int, int]]]:
            """Decide each indented suite that loses every statement.

            A module-level ``if`` guard without another branch leaves whole;
            any other emptied suite keeps one ``pass``.

            Returns:
                The import starts that become ``pass`` and the guard regions
                that leave entirely.

            """
            ordered = sorted(self.statements, key=lambda item: item.start_offset)
            elected: set[int] = set()
            guards: set[tuple[int, int]] = set()
            for position, statement in enumerate(ordered):
                if self._code_start(statement) not in emptied or not statement.indent:
                    continue
                low, high = self._suite_bounds(ordered, position)
                suite = ordered[low : high + 1]
                starts = {
                    self._code_start(item)
                    for item in suite
                    if item.indent == statement.indent
                }
                if not starts <= emptied or starts & elected:
                    continue
                header = ordered[low - 1] if low else None
                following = ordered[high + 1] if high + 1 < len(ordered) else None
                if header is not None and self._sole_branch_guard(header, following):
                    guards.add((self._code_start(header), suite[-1].end_offset))
                elected.add(min(starts))
            return elected, guards

        @staticmethod
        def _suite_bounds(
            ordered: Sequence[p.Infra.LogicalStatement], position: int
        ) -> tuple[int, int]:
            """Return the first and last statement of one statement's suite.

            Returns:
                The inclusive bounds of the statements at or below its depth.

            """
            indent = ordered[position].indent
            low = position
            while low > 0 and ordered[low - 1].indent >= indent:
                low -= 1
            high = position
            while high + 1 < len(ordered) and ordered[high + 1].indent >= indent:
                high += 1
            return low, high

        @staticmethod
        def _sole_branch_guard(
            header: p.Infra.LogicalStatement,
            following: p.Infra.LogicalStatement | None,
        ) -> bool:
            """Return whether a module ``if`` guard has no other branch.

            Rope classifies ``elif`` and ``else`` as other statements at the
            guard's own depth, so any such follower keeps the guard.

            Returns:
                Whether the guard can leave with its emptied suite.

            """
            if header.indent or header.category != c.Infra.StatementCategory.IF_GUARD:
                return False
            return (
                following is None
                or following.indent > 0
                or following.category != c.Infra.StatementCategory.OTHER
            )

        def _statement_removal(self, start: int, end: int) -> m.Infra.SourceRewrite:
            """Remove one statement, with its own line when it is alone on it.

            A statement that is the one-line body of a compound header, as in
            ``if c: import x``, becomes ``pass`` so the header keeps a body. The
            semicolon before a statement that follows on the line leaves too.

            Returns:
                The removal rewrite.

            """
            lines = self.original.lines
            first = lines.get_line_start(lines.get_line_number(start))
            last = lines.get_line_end(lines.get_line_number(max(start, end - 1)))
            source = self.original.source_code
            if source[first:start].rstrip().endswith(":"):
                return m.Infra.SourceRewrite(start=start, end=end, text="pass")
            rest = source[end:last].lstrip()
            if rest.startswith(";"):
                end = last - len(rest.removeprefix(";").lstrip())
            if source[first:start].strip() or source[end:last].strip():
                return m.Infra.SourceRewrite(start=start, end=end, text="")
            return m.Infra.SourceRewrite(
                start=first, end=min(last + 1, len(source)), text=""
            )

    @staticmethod
    def _moved_spellings(
        project: p.Infra.RopeProject,
        names: frozenset[str],
        sources: Mapping[Path, str],
    ) -> frozenset[str]:
        """Collect every spelling that can name one of the moved members.

        A reference ends in the member's own name or in the alias an import
        gave it, in any planned module it was republished through; each module
        adds the local names of the imports it proves. Any other spelling
        needs no native resolution. Rope's import layouts own the aliases; a
        module without an ``as`` token declares none and is not indexed.

        Returns:
            The member names and all their import aliases.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        aliases = {
            (name, alias)
            for source in sources.values()
            if " as " in source
            for layout in runtime
            .build_string_module(project, source)
            .get_source_binding_index()
            .import_layouts()
            for name, alias, _region in layout.aliases
            if alias is not None
        }
        spellings: frozenset[str] = frozenset()
        while spellings != names:
            spellings = names
            names |= {local for name, local in aliases if name in names}
        return spellings

    @staticmethod
    def _native_member_name(statement: p.Infra.LogicalStatement) -> str:
        if statement.category == c.Infra.StatementCategory.TYPE_ALIAS:
            return FlextInfraUtilitiesRopeStructure.header_name(
                statement.text.partition("=")[0],
            )
        if statement.category in {
            c.Infra.StatementCategory.CLASS_DEF,
            c.Infra.StatementCategory.FUNC_DEF,
        }:
            return FlextInfraUtilitiesRopeStructure.header_name(statement.text)
        return FlextInfraUtilitiesRopeStructure.target_name(statement)

    @classmethod
    def _rewrite_class_nesting_references(
        cls,
        source: str,
        *,
        native: tuple[p.Infra.RopeProject, p.Infra.RopeFile],
        bindings: tuple[
            Mapping[str, Mapping[str, str]],
            Mapping[str, p.Infra.RopeResource],
            frozenset[str],
        ],
        definitions: Mapping[str, str],
        sources: Mapping[Path, str],
    ) -> str:
        """Return binding-proven import and usage rewrites without effects.

        Returns:
            Binding-proven import and usage rewrites without effects.

        """
        planner = cls._NestingReferences(
            module_bindings=bindings,
            definitions=definitions,
            native=native,
            inventory=(source, sources),
            resolvers=(
                cls._imported_module,
                cls._native_member_name,
                cls._nesting_import_route,
            ),
        )
        planner.prove_imports()
        quoted = FlextInfraUtilitiesTypesSemanticNesting.quoted_type_edits(
            native,
            source,
            planner.type_reference,
        )
        if not planner.rewrites_module(quoted):
            return source
        updated = planner.rewritten(quoted)
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        original = runtime.module_imports_for_pymodule(native[0], planner.original)
        elected = runtime.module_imports_for_pymodule(
            native[0],
            runtime.build_string_module(
                native[0],
                planner.elected_source,
                resource=native[1],
            ),
        )
        insertions: list[t.Infra.RopeFromImport | t.Infra.RopeNormalImport] = []
        for statement in elected.imports:
            info = statement.import_info
            previous = [
                old.import_info
                for old in original.imports
                if type(old.import_info) is type(info)
                and (
                    not isinstance(info, p.Infra.RopeFromImport)
                    or (
                        isinstance(old.import_info, p.Infra.RopeFromImport)
                        and old.import_info.module_name == info.module_name
                        and old.import_info.level == info.level
                    )
                )
            ]
            added = [
                pair
                for pair in info.names_and_aliases
                if not any(pair in old.names_and_aliases for old in previous)
            ]
            if added:
                insertions.append(
                    runtime.from_import(info.module_name, info.level, added)
                    if isinstance(info, p.Infra.RopeFromImport)
                    else runtime.normal_import(added)
                )
        if not insertions:
            return updated
        imports = runtime.module_imports_for_pymodule(
            native[0],
            runtime.build_string_module(native[0], updated, resource=native[1]),
        )
        for insertion in insertions:
            imports.add_import(insertion)
        return imports.get_changed_source()


__all__: list[str] = ["FlextInfraUtilitiesSemanticCutoverNestingReferences"]
