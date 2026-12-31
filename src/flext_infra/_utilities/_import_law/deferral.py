"""Place each import where its name is needed under the FLEXT import law.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
import sys
from collections.abc import Mapping, MutableMapping, Sequence

from flext_infra import c, p
from flext_infra._utilities._import_law import (
    FlextInfraUtilitiesImportLawPlacement,
    FlextInfraUtilitiesImportLawRoutes,
)
from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAst


class FlextInfraUtilitiesImportLawDeferral(
    FlextInfraUtilitiesImportLawRoutes,
    FlextInfraUtilitiesImportLawPlacement,
):
    """Keep at module level only what the module needs to be created.

    A base class, a decorator, a default or a class value stays at module
    level. A name read only in types moves under ``if TYPE_CHECKING:``. A name
    read only inside functions is imported by each function that reads it, so
    loading the module loads none of the providers its calls may never reach.
    An annotation that the runtime can read counts as a creation-time read.
    """

    @classmethod
    def _import_law_deferral_edits(
        cls,
        state: p.Infra.ImportLawPass,
        lines: Sequence[str],
    ) -> Sequence[tuple[int, int, Sequence[str]]]:
        """Move every deferrable module-level import to its readers.

        Returns:
            The planned edits, or the empty no-op sequence.

        """
        if (
            state.scope.bootstrap_dependency
            or not cls._import_law_defers_providers(state.scope)
            or not cls._import_law_defers_annotations(state.tree)
        ):
            return ()
        candidates = {
            alias.asname or alias.name: (node, alias)
            for node in state.tree.body
            if isinstance(node, c.Infra.AST_IMPORT_TYPES)
            and cls._import_law_root_package(node) not in sys.stdlib_module_names
            for alias in node.names
            if alias.name != "*"
            # ``import a.b`` binds ``a`` and loads ``a.b``: the name alone
            # does not say which module its readers need.
            and (alias.asname or "." not in alias.name)
        }
        readers = cls._import_law_deferred_readers(state, lines, frozenset(candidates))
        typing_lines: list[str] = []
        inserts: MutableMapping[int, MutableMapping[int, list[ast.alias]]] = {}
        moved: set[int] = set()
        for name, (functions, typed) in readers.items():
            node, alias = candidates[name]
            moved.add(id(alias))
            if typed:
                typing_lines.append(cls._import_law_render(node, (alias,)))
            for function in functions:
                line = cls._import_law_first_statement_line(function)
                inserts.setdefault(line, {}).setdefault(node.lineno, []).append(alias)
        if not moved:
            return ()
        statements = {
            node.lineno: node for node, _ in candidates.values() if node.names
        }
        edits: list[tuple[int, int, Sequence[str]]] = []
        for node in statements.values():
            kept = [alias for alias in node.names if id(alias) not in moved]
            if len(kept) != len(node.names):
                edits.append((
                    node.lineno,
                    cls._import_law_end_line(node),
                    (cls._import_law_render(node, kept),) if kept else (),
                ))
        for line, imports in inserts.items():
            indent = cls._import_law_line_indent(lines[line - 1])
            edits.append((
                line,
                line - 1,
                tuple(
                    f"{indent}{cls._import_law_render(statements[origin], aliases)}"
                    for origin, aliases in sorted(imports.items())
                ),
            ))
        edits.extend(cls._import_law_insertion_edits(state, (), typing_lines))
        return tuple(edits)

    @classmethod
    def _import_law_deferred_readers(
        cls,
        state: p.Infra.ImportLawPass,
        lines: Sequence[str],
        names: frozenset[str],
    ) -> Mapping[str, tuple[Sequence[ast.FunctionDef | ast.AsyncFunctionDef], bool]]:
        """Return each name no creation-time statement reads, with its readers.

        Returns:
            The functions that read each deferrable name, outermost first, and
            whether an annotation reads it too.

        """
        bindings = cls._import_law_root_alias_lexical_bindings(state)
        typing_ids = cls._import_law_annotation_ids(
            state.tree, state.parents, state.deferred_class_lines
        ) - cls._import_law_inspected_annotation_ids(state)
        eager = (
            set(state.scope.own_exports)
            | FlextInfraUtilitiesRopeAst.ast_type_alias_reads(state.tree)
            | cls._import_law_rebound_names(state.tree, bindings[1])
        )
        typed: set[str] = set()
        functions: dict[str, dict[int, ast.FunctionDef | ast.AsyncFunctionDef]] = {}
        for node in ast.walk(state.tree):
            typed |= names & cls._import_law_quoted_cast_names(node)
            if (
                not isinstance(node, ast.Name)
                or node.id not in names
                or node.id in eager
                or not cls._import_law_read_reaches_module(node, state, bindings)
            ):
                continue
            if id(node) in typing_ids or cls._import_law_inside_type_checking(
                node, state.parents
            ):
                typed.add(node.id)
                continue
            function = cls._import_law_outermost_function(node, state.parents)
            if function is None or not cls._import_law_accepts_import(function, lines):
                eager.add(node.id)
                continue
            functions.setdefault(node.id, {})[id(function)] = function
        return {
            name: (tuple(functions.get(name, {}).values()), name in typed)
            for name in sorted((typed | set(functions)) - eager)
        }

    @staticmethod
    def _import_law_rebound_names(
        tree: ast.Module,
        globals_: Mapping[int, set[str]],
    ) -> frozenset[str]:
        """Return the names a statement other than one import also binds.

        A ``global`` declaration, an assignment or a second import makes the
        module binding a state its readers share, never a plain provider.

        Returns:
            The names whose module binding must stay in the module.

        """
        imported = [
            alias.asname or alias.name.partition(".")[0]
            for node in tree.body
            if isinstance(node, c.Infra.AST_IMPORT_TYPES)
            for alias in node.names
        ]
        stored = {
            node.id
            for statement in tree.body
            if not isinstance(statement, c.Infra.AST_DEFINITION_TYPES)
            for node in ast.walk(statement)
            if isinstance(node, ast.Name) and not isinstance(node.ctx, ast.Load)
        }
        repeated = {name for name in imported if imported.count(name) > 1}
        return frozenset(stored.union(repeated, *globals_.values()))

    @classmethod
    def _import_law_outermost_function(
        cls,
        node: ast.AST,
        parents: Mapping[int, ast.AST],
    ) -> ast.FunctionDef | ast.AsyncFunctionDef | None:
        """Return the outermost function whose call evaluates one read.

        Returns:
            The function, or ``None`` when creating the module evaluates it.

        """
        outermost: ast.AST | None = None
        scope = cls._import_law_enclosing_scope(node, parents)
        while scope is not None:
            if not isinstance(scope, ast.ClassDef):
                outermost = scope
            scope = cls._import_law_enclosing_scope(scope, parents)
        return (
            outermost
            if isinstance(outermost, ast.FunctionDef | ast.AsyncFunctionDef)
            else None
        )

    @classmethod
    def _import_law_accepts_import(
        cls,
        function: ast.FunctionDef | ast.AsyncFunctionDef,
        lines: Sequence[str],
    ) -> bool:
        """Return whether a function body opens on a line of its own.

        Returns:
            Whether an import statement fits before its first statement.

        """
        line = cls._import_law_first_statement_line(function)
        statement = function.body[cls._import_law_docstring_offset(function)]
        column = statement.col_offset
        return line > function.lineno and not lines[line - 1][:column].strip()

    @staticmethod
    def _import_law_docstring_offset(
        function: ast.FunctionDef | ast.AsyncFunctionDef,
    ) -> int:
        """Return the index of the first statement after a docstring.

        Returns:
            ``1`` when a docstring precedes another statement, else ``0``.

        """
        return int(
            ast.get_docstring(function, clean=False) is not None
            and len(function.body) > 1
        )

    @classmethod
    def _import_law_first_statement_line(
        cls, function: ast.FunctionDef | ast.AsyncFunctionDef
    ) -> int:
        """Return the line where a function's executable body starts.

        Returns:
            The first line of the statement, its decorators included.

        """
        statement = function.body[cls._import_law_docstring_offset(function)]
        if isinstance(statement, c.Infra.AST_DEFINITION_TYPES):
            return min((
                statement.lineno,
                *(item.lineno for item in statement.decorator_list),
            ))
        return statement.lineno

    @classmethod
    def _import_law_inspected_annotation_ids(
        cls, state: p.Infra.ImportLawPass
    ) -> frozenset[int]:
        """Return the ids inside annotations that the runtime can resolve.

        A decorator or a consumer that receives the function as a value can
        read its signature, and that reading resolves names in the module. The
        bound of a class type parameter is read when a generic model is built.

        Returns:
            The ids of every node inside such an annotation.

        """
        called = {
            id(node.func) for node in ast.walk(state.tree) if isinstance(node, ast.Call)
        }
        values = {
            node.id if isinstance(node, ast.Name) else node.attr
            for node in ast.walk(state.tree)
            if isinstance(node, ast.Name | ast.Attribute)
            and isinstance(node.ctx, ast.Load)
            and id(node) not in called
        }
        ids: set[int] = set()
        for node in ast.walk(state.tree):
            if isinstance(node, c.Infra.AST_FUNCTION_TYPES):
                inspected = node.name in values or not all(
                    cls._import_law_keeps_signature_private(item)
                    for item in node.decorator_list
                )
            elif isinstance(node, ast.ClassDef):
                inspected = node.lineno not in state.deferred_class_lines
            else:
                continue
            if inspected:
                ids.update(
                    id(sub)
                    for annotation in cls._import_law_lazy_annotations(node)
                    for sub in ast.walk(annotation)
                )
        return frozenset(ids)

    @staticmethod
    def _import_law_keeps_signature_private(decorator: ast.expr) -> bool:
        """Return whether a decorator is one that never reads a signature.

        Returns:
            Whether the decorator is a language-level method marker.

        """
        name = decorator.attr if isinstance(decorator, ast.Attribute) else decorator
        if isinstance(name, ast.Name):
            name = name.id
        return name in c.Infra.IMPORT_LAW_SIGNATURE_PRIVATE_DECORATORS

    @staticmethod
    def _import_law_quoted_cast_names(node: ast.AST) -> frozenset[str]:
        """Return the names a quoted ``cast`` target reads as a type.

        Returns:
            The names inside the quoted expression, empty for any other node.

        """
        if not (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "cast"
            and node.args
            and isinstance(node.args[0], ast.Constant)
            and isinstance(node.args[0].value, str)
        ):
            return frozenset()
        return frozenset(
            item.id
            for item in ast.walk(ast.parse(node.args[0].value, mode="eval"))
            if isinstance(item, ast.Name)
        )


__all__: list[str] = ["FlextInfraUtilitiesImportLawDeferral"]
