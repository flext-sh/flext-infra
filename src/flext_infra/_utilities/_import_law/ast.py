"""Shared AST, scope and line-edit helpers of import normalization.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
import operator
from collections.abc import Iterable, Mapping, Sequence
from typing import ClassVar

from flext_infra import c, p
from flext_infra._utilities._import_law import FlextInfraUtilitiesImportLawPolicy


class FlextInfraUtilitiesImportLawAst(FlextInfraUtilitiesImportLawPolicy):
    """Parse, scope and edit module sources for import rewrites."""

    # Names the class fields of the planned sources evaluate at runtime.
    _field_evaluated_names: ClassVar[frozenset[str]] = frozenset()

    @staticmethod
    def _import_law_iter_imports(
        tree: ast.Module,
    ) -> Sequence[ast.Import | ast.ImportFrom]:
        """Return every import statement anywhere in the module, in order.

        Returns:
            The resulting ``Sequence[ast.Import | ast.ImportFrom]``.

        """
        return sorted(
            (
                node
                for node in ast.walk(tree)
                if isinstance(node, c.Infra.AST_IMPORT_TYPES)
            ),
            key=operator.attrgetter("lineno"),
        )

    @classmethod
    def _import_law_enclosing_scope(
        cls,
        node: ast.AST,
        parents: Mapping[int, ast.AST],
    ) -> ast.AST | None:
        """Return the lexical scope that evaluates one node.

        Definition headers and a comprehension's first iterable run in the
        enclosing scope. Arguments bind in their function; comprehensions
        bind targets in their own scope.

        Returns:
            The innermost enclosing scope, or ``None`` at module level.

        """
        child = node
        current = parents.get(id(child))
        while current is not None:
            if cls._import_law_scope_evaluates(node, child, current, parents):
                return current
            child = current
            current = parents.get(id(current))
        return None

    @classmethod
    def _import_law_scope_evaluates(
        cls,
        node: ast.AST,
        child: ast.AST,
        scope: ast.AST,
        parents: Mapping[int, ast.AST],
    ) -> bool:
        """Return whether ``scope`` evaluates ``node`` reached through ``child``.

        Returns:
            True when ``scope`` is the lexical scope of the node.

        """
        match scope:
            case ast.FunctionDef() | ast.AsyncFunctionDef():
                return isinstance(node, ast.arg) or child in scope.body
            case ast.Lambda():
                return isinstance(node, ast.arg) or child is scope.body
            case ast.ClassDef():
                return child in scope.body
            case ast.ListComp() | ast.SetComp() | ast.DictComp() | ast.GeneratorExp():
                return cls._import_law_comprehension_owns_node(node, scope, parents)
            case _:
                return False

    @staticmethod
    def _import_law_comprehension_owns_node(
        node: ast.AST,
        scope: ast.ListComp | ast.SetComp | ast.DictComp | ast.GeneratorExp,
        parents: Mapping[int, ast.AST],
    ) -> bool:
        """Keep the first iterable outside its comprehension's lexical bindings.

        Returns:
            Whether the original node reaches this scope without its first iterable.

        """
        first = scope.generators[0].iter
        ancestor = node
        while ancestor is not scope:
            if ancestor is first:
                return False
            parent = parents.get(id(ancestor))
            if parent is None:
                return False
            ancestor = parent
        return True

    @staticmethod
    def _import_law_is_type_checking_test(test: ast.expr) -> bool:
        """Return whether one ``if`` test is the ``TYPE_CHECKING`` guard.

        Returns:
            Whether the test names ``TYPE_CHECKING``.

        """
        return (isinstance(test, ast.Name) and test.id == "TYPE_CHECKING") or (
            isinstance(test, ast.Attribute)
            and test.attr == "TYPE_CHECKING"
            and isinstance(test.value, ast.Name)
            and test.value.id == "typing"
        )

    @classmethod
    def _import_law_inside_type_checking(
        cls,
        node: ast.AST,
        parents: Mapping[int, ast.AST],
    ) -> bool:
        """Return whether the node sits in the body of an ``if TYPE_CHECKING:``.

        The ``else`` branch of that guard runs at import time, so a node there
        is a runtime read, not a typing-only one.

        Returns:
            Whether the node sits in the body of an ``if TYPE_CHECKING:`` block.

        """
        child = node
        current = parents.get(id(node))
        while current is not None:
            if (
                isinstance(current, ast.If)
                and cls._import_law_is_type_checking_test(current.test)
                and any(statement is child for statement in current.body)
            ):
                return True
            child = current
            current = parents.get(id(current))
        return False

    @classmethod
    def _import_law_annotation_ids(
        cls,
        tree: ast.Module,
        parents: Mapping[int, ast.AST],
        deferred_class_lines: frozenset[int],
    ) -> frozenset[int]:
        """Return the ids of every node inside a non-evaluated annotation.

        Function argument and return annotations and module-level variable
        annotations are strings under ``from __future__ import annotations``;
        PEP 695 type-parameter bounds and defaults are lazily evaluated by the
        language, and function-local variable annotations are never evaluated.
        A ``type`` alias value is lazy too, unless a class field names the
        alias: Pydantic evaluates it then. Class-body annotations remain
        runtime-sensitive unless native ancestry proves ordinary class
        construction or the declaration is a ClassVar.

        Returns:
            The resulting ``frozenset[int]``.

        """
        ids: set[int] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef) and node.lineno in deferred_class_lines:
                for statement in node.body:
                    if isinstance(statement, ast.AnnAssign):
                        ids.update(id(sub) for sub in ast.walk(statement.annotation))
            for annotation in cls._import_law_lazy_annotations(node):
                ids.update(id(sub) for sub in ast.walk(annotation))
            if isinstance(node, ast.AnnAssign) and (
                node in tree.body
                or cls._import_law_is_classvar_annotation(node.annotation)
                or cls._import_law_function_local(node, parents)
            ):
                # Module-level annotations are deferred; ``ClassVar[...]``
                # members are excluded from Pydantic/dataclass field
                # processing; function-local annotations are never evaluated
                # (PEP 526).
                ids.update(id(sub) for sub in ast.walk(node.annotation))
        return frozenset(ids)

    @classmethod
    def _import_law_field_evaluated_names(
        cls, sources: Iterable[str]
    ) -> frozenset[str]:
        """Return the names class-field annotations evaluate, through aliases.

        A field annotation names an alias directly or through its facade; the
        alias value names further aliases. The closure over every source is the
        set of ``type`` aliases a model build evaluates at runtime.

        Returns:
            Every name reachable from a class-field annotation.

        """
        aliases: dict[str, set[str]] = {}
        pending: set[str] = set()
        for source in sources:
            if "type " not in source and "class " not in source:
                continue
            for node in ast.walk(ast.parse(source)):
                if isinstance(node, ast.TypeAlias):
                    aliases.setdefault(node.name.id, set()).update(
                        cls._import_law_read_names(node.value)
                    )
                elif isinstance(node, ast.ClassDef):
                    pending |= cls._import_law_field_names(node)
        evaluated: set[str] = set()
        while pending:
            name = pending.pop()
            if name not in evaluated:
                evaluated.add(name)
                pending |= aliases.get(name, set()) - evaluated
        return frozenset(evaluated)

    @classmethod
    def _import_law_field_names(cls, node: ast.ClassDef) -> set[str]:
        """Return the names one class evaluates to build its fields.

        Returns:
            The names its non-``ClassVar`` annotations read.

        """
        return {
            name
            for field in node.body
            if isinstance(field, ast.AnnAssign)
            and not cls._import_law_is_classvar_annotation(field.annotation)
            for name in cls._import_law_read_names(field.annotation)
        }

    @staticmethod
    def _import_law_read_names(expression: ast.expr) -> set[str]:
        """Return the names one annotation reads bare, from a facade or a class.

        A member of any other module object (``ast.Name``) names that module's
        class, never a declared alias.

        Returns:
            The bare names and the members reached through a facade letter or class.

        """
        names: set[str] = set()
        for node in ast.walk(expression):
            if isinstance(node, ast.Name):
                names.add(node.id)
            elif isinstance(node, ast.Attribute):
                root: ast.expr = node
                while isinstance(root, ast.Attribute):
                    root = root.value
                if isinstance(root, ast.Name) and (
                    root.id in c.Infra.ALIAS_NAMES or root.id[:1].isupper()
                ):
                    names.add(node.attr)
        return names

    @classmethod
    def _import_law_lazy_annotations(cls, node: ast.AST) -> Sequence[ast.expr]:
        """Return one node's annotations the language never evaluates eagerly.

        Function argument and return annotations and PEP 695/696
        type-parameter bounds and defaults, and the value of a ``type`` alias
        no class field names.

        Returns:
            The node's lazily evaluated annotation expressions.

        """
        annotations: list[ast.expr] = []
        if isinstance(node, c.Infra.AST_FUNCTION_TYPES):
            arguments = node.args
            annotations.extend(
                argument.annotation
                for argument in (
                    *arguments.posonlyargs,
                    *arguments.args,
                    *arguments.kwonlyargs,
                    *((arguments.vararg,) if arguments.vararg else ()),
                    *((arguments.kwarg,) if arguments.kwarg else ()),
                )
                if argument.annotation is not None
            )
            if node.returns is not None:
                annotations.append(node.returns)
        if isinstance(node, (*c.Infra.AST_FUNCTION_TYPES, ast.ClassDef, ast.TypeAlias)):
            for parameter in node.type_params:
                if isinstance(parameter, ast.TypeVar) and parameter.bound:
                    annotations.append(parameter.bound)
                if (
                    isinstance(parameter, c.Infra.AST_TYPE_PARAM_TYPES)
                    and parameter.default_value is not None
                ):
                    annotations.append(parameter.default_value)
        if (
            isinstance(node, ast.TypeAlias)
            and node.name.id not in cls._field_evaluated_names
        ):
            annotations.append(node.value)
        return annotations

    @staticmethod
    def _import_law_function_local(
        node: ast.AnnAssign, parents: Mapping[int, ast.AST]
    ) -> bool:
        """Return whether a variable annotation's nearest scope is a function.

        Returns:
            Whether the annotation lives in a function body.

        """
        scope = parents.get(id(node))
        while scope is not None and not isinstance(
            scope, (*c.Infra.AST_FUNCTION_TYPES, ast.ClassDef)
        ):
            scope = parents.get(id(scope))
        return isinstance(scope, c.Infra.AST_FUNCTION_TYPES)

    @staticmethod
    def _import_law_is_classvar_annotation(annotation: ast.expr) -> bool:
        """Return whether an annotation is a ``ClassVar[...]`` subscription.

        Returns:
            Whether the annotation is a ``ClassVar[...]`` subscription.

        """
        if not isinstance(annotation, ast.Subscript):
            return False
        value = annotation.value
        return (isinstance(value, ast.Name) and value.id == "ClassVar") or (
            isinstance(value, ast.Attribute) and value.attr == "ClassVar"
        )

    @staticmethod
    def _import_law_defers_annotations(tree: ast.Module) -> bool:
        """Return whether the module defers annotation evaluation.

        Returns:
            Whether ``from __future__ import annotations`` is declared.

        """
        return any(
            isinstance(node, ast.ImportFrom)
            and node.module == "__future__"
            and any(alias.name == "annotations" for alias in node.names)
            for node in tree.body
        )

    @classmethod
    def _import_law_runtime_uses(
        cls,
        state: p.Infra.ImportLawPass,
        name: str,
    ) -> bool:
        """Return whether one binding is read anywhere at runtime.

        A read is typing-only when it sits inside a ``TYPE_CHECKING`` block or,
        in a module that defers annotations, inside a function signature or
        module-level variable annotation.

        Returns:
            Whether the binding has at least one runtime read.

        """
        return name in state.scope.own_exports or name in state.runtime_reads

    @classmethod
    def _import_law_runtime_read_index(
        cls,
        tree: ast.Module,
        parents: Mapping[int, ast.AST],
        deferred_class_lines: frozenset[int],
    ) -> Mapping[str, tuple[ast.Name, ...]]:
        """Index runtime reads for both placement and causal diagnostics.

        Returns:
            Loads outside deferred annotations and typing guards by binding.

        """
        typing_only = (
            cls._import_law_annotation_ids(tree, parents, deferred_class_lines)
            if cls._import_law_defers_annotations(tree)
            else ()
        )
        reads: dict[str, list[ast.Name]] = {}
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Name)
                and isinstance(node.ctx, ast.Load)
                and id(node) not in typing_only
                and not cls._import_law_inside_type_checking(node, parents)
            ):
                reads.setdefault(node.id, []).append(node)
        return {name: tuple(nodes) for name, nodes in reads.items()}

    @staticmethod
    def _import_law_end_line(node: ast.stmt) -> int:
        """Return one statement's inclusive end line.

        Returns:
            The resulting ``int``.

        """
        return node.end_lineno or node.lineno

    @staticmethod
    def _import_law_line_indent(line: str) -> str:
        """Return one line's leading whitespace.

        Returns:
            The resulting ``str``.

        """
        return line[: len(line) - len(line.lstrip())]

    @staticmethod
    def _import_law_clause(alias: ast.alias) -> str:
        """Render one import alias clause.

        Returns:
            ``name`` or ``name as asname``.

        """
        return alias.name if alias.asname is None else f"{alias.name} as {alias.asname}"

    @classmethod
    def _import_law_apply_edits(
        cls,
        source: str,
        edits: Sequence[tuple[int, int, Sequence[str]]],
    ) -> str | None:
        """Apply non-overlapping line edits; ``None`` when they collide.

        A span ``(n, n - 1)`` inserts BEFORE line ``n``; a span ``(a, b)``
        with ``b >= a`` replaces lines ``a..b``; a span with an empty
        replacement deletes its lines.

        Returns:
            The resulting ``str | None``.

        """
        lines = source.splitlines()
        ordered = sorted(edits, key=operator.itemgetter(0, 1), reverse=True)
        last_start: int | None = None
        for start, end, replacement in ordered:
            if last_start is not None and end >= last_start:
                return None
            last_start = start
            if not replacement:
                if end >= start:
                    lines[start - 1 : end] = ()
                continue
            if end < start:
                lines[start - 1 : start - 1] = list(replacement)
                continue
            lines[start - 1 : end] = list(replacement)
        return "\n".join(lines).rstrip() + "\n"


__all__: list[str] = ["FlextInfraUtilitiesImportLawAst"]
