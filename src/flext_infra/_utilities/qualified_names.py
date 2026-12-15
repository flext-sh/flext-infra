"""Qualified-name utilities over the native syntax owners.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
import builtins
from collections.abc import Sequence
from typing import TYPE_CHECKING

import libcst as cst
from libcst.metadata import QualifiedName

from flext_infra import FlextInfraSyntaxTree, p, t

if TYPE_CHECKING:
    from collections.abc import Container


class FlextInfraUtilitiesQualifiedNames:
    """Resolve lazy LibCST qualified-name metadata through its public visitor API."""

    @staticmethod
    def lexical_root(node: t.Infra.SyntaxTree.CSTNode) -> t.Infra.SyntaxTree.CSTNode:
        """Return the lexical receiver underlying a dotted attribute expression.

        Returns:
            The leftmost receiver node.

        """
        while isinstance(node, FlextInfraSyntaxTree.nodes.Attribute):
            node = node.value
        return node

    @staticmethod
    def prove_import_root(
        names: tuple[QualifiedName, ...],
        roots: tuple[QualifiedName, ...],
    ) -> frozenset[QualifiedName]:
        """Require imported attribute identities to agree with lexical root bindings.

        Returns:
            Identities compatible with the lexical root, excluding shadowed imports.

        """
        by_identity = {(name.name, name.source.name): name for name in names}
        native = FlextInfraUtilitiesQualifiedNames.NativeQualifiedNames
        proven = native.prove_import_root(
            tuple((name.name, name.source.name) for name in names),
            tuple((root.name, root.source.name) for root in roots),
        )
        return frozenset(by_identity[identity] for identity in proven)

    @staticmethod
    def dotted_name(node: t.Infra.SyntaxTree.BaseExpression | None) -> str | None:
        """Return a static dotted name, or ``None`` for a dynamic expression.

        Returns:
            A static dotted name, or ``None`` for a dynamic expression.

        """
        if isinstance(node, FlextInfraSyntaxTree.nodes.Name):
            return node.value
        if isinstance(node, FlextInfraSyntaxTree.nodes.Attribute):
            parent = FlextInfraUtilitiesQualifiedNames.dotted_name(node.value)
            return f"{parent}.{node.attr.value}" if parent else None
        return None

    @staticmethod
    def without_exports(
        value: t.Infra.SyntaxTree.BaseExpression,
        names: Container[str],
    ) -> t.Infra.SyntaxTree.BaseExpression:
        """Drop ``names`` from a literal ``__all__`` list or tuple expression.

        Returns:
            The resulting ``cst.BaseExpression``.

        """
        if not isinstance(
            value, FlextInfraSyntaxTree.nodes.List | FlextInfraSyntaxTree.nodes.Tuple
        ):
            return value
        return value.with_changes(
            elements=tuple(
                element
                for element in value.elements
                if not isinstance(
                    element.value, FlextInfraSyntaxTree.nodes.SimpleString
                )
                or not isinstance(element.value.evaluated_value, str)
                or element.value.evaluated_value not in names
            ),
        )

    @staticmethod
    def filter_exports[N: (t.Infra.SyntaxTree.Assign, t.Infra.SyntaxTree.AnnAssign)](
        node: N,
        names: Container[str],
    ) -> N:
        """Drop ``names`` from an ``__all__`` assignment; other assignments pass.

        Returns:
            The resulting ``N``.

        """
        targets = (
            tuple(target.target for target in node.targets)
            if isinstance(node, FlextInfraSyntaxTree.nodes.Assign)
            else (node.target,)
        )
        if (
            len(targets) != 1
            or not isinstance(targets[0], FlextInfraSyntaxTree.nodes.Name)
            or targets[0].value != "__all__"
            or node.value is None
        ):
            return node
        return node.with_changes(
            value=FlextInfraUtilitiesQualifiedNames.without_exports(node.value, names),
        )

    @staticmethod
    def normalized_import_aliases(
        aliases: Sequence[t.Infra.SyntaxTree.ImportAlias],
        *,
        parenthesized: bool,
    ) -> tuple[t.Infra.SyntaxTree.ImportAlias, ...]:
        """Repair separators after import aliases were dropped or rewritten.

        Returns:
            The resulting ``tuple[cst.ImportAlias, ...]``.

        """
        last_index = len(aliases) - 1
        return tuple(
            alias.with_changes(comma=cst.MaybeSentinel.DEFAULT)
            if index == last_index and not parenthesized
            else alias.with_changes(
                comma=cst.Comma(whitespace_after=cst.SimpleWhitespace(" ")),
            )
            if index < last_index
            and not isinstance(alias.comma, FlextInfraSyntaxTree.nodes.Comma)
            else alias
            for index, alias in enumerate(aliases)
        )

    @staticmethod
    def rebinds_name_in_place(
        parent: p.AttributeProbe, node: t.Infra.SyntaxTree.CSTNode
    ) -> bool:
        """Return whether ``parent`` spells ``node`` as a binding, not a reference.

        An import alias, an attribute's own ``attr``, and a keyword argument's
         name are written by the surrounding syntax, so a rename must leave them
         exactly as they are.

        Returns:
            Whether ``parent`` spells ``node`` as a binding, not a reference.

        """
        if isinstance(parent, FlextInfraSyntaxTree.nodes.ImportAlias):
            return True
        if (
            isinstance(parent, FlextInfraSyntaxTree.nodes.Attribute)
            and parent.attr is node
        ):
            return True
        return (
            isinstance(parent, FlextInfraSyntaxTree.nodes.Arg)
            and parent.keyword is node
        )

    @classmethod
    def qualified_name_residue(
        cls,
        source: str,
        candidates: Container[str],
    ) -> frozenset[str]:
        """Return candidate qualified names referenced by Python source.

        Returns:
            Candidate qualified names referenced by Python source.

        """
        resolver = cls.NativeQualifiedNames(ast.parse(source))
        residue: set[str] = set()
        for node in ast.walk(resolver.tree):
            if not isinstance(node, ast.Attribute):
                continue
            names = resolver.names(node)
            if any(name in candidates for name, _source in names):
                names = cls.NativeQualifiedNames.prove_import_root(
                    names,
                    resolver.names(resolver.root(node)),
                )
            residue.update(name for name, _source in names if name in candidates)
        return frozenset(residue)

    class NativeQualifiedNames:
        """Every possible qualified identity of a node, from scopes alone.

        Equivalent to libcst's ``QualifiedNameProvider`` for the identities this
        package consumes: ``IMPORT`` names are the imported dotted path,
        ``LOCAL`` names are the scope path plus the bound name, and unresolved
        names fall back to ``builtins``.
        """

        IMPORT = "IMPORT"

        @classmethod
        def prove_import_root(
            cls,
            names: tuple[tuple[str, str], ...],
            roots: tuple[tuple[str, str], ...],
        ) -> tuple[tuple[str, str], ...]:
            """Keep imported identities that agree with the lexical root bindings.

            Returns:
                Identities compatible with the lexical root, excluding shadowed imports.

            Raises:
                ValueError: If an imported identity has unresolved or competing roots.

            """
            proven: list[tuple[str, str]] = []
            for name, source in names:
                if source != cls.IMPORT:
                    proven.append((name, source))
                    continue
                if not roots:
                    msg = "unresolved qualified alias lexical root"
                    raise ValueError(msg)
                compatible = [
                    root
                    for root, root_source in roots
                    if root_source == cls.IMPORT
                    and (name == root or name.startswith(f"{root}."))
                ]
                if not compatible:
                    continue
                if len(compatible) != len(roots):
                    msg = "ambiguous qualified alias lexical root"
                    raise ValueError(msg)
                proven.append((name, source))
            return tuple(proven)

        def parent_of(self, node: ast.AST) -> ast.AST | None:
            """Return the syntactic parent of one node.

            Returns:
                The parent node, or None for the root.

            """
            return self._parents.get(id(node))

        def scope_bindings(
            self,
            node: ast.AST,
            name: str,
        ) -> tuple[tuple[str, str], ...]:
            """Return the bindings of ``name`` visible from one node's scope.

            Returns:
                The nearest scope's bindings of the name, or nothing.

            """
            scope = self._scope_of.get(id(node))
            while scope is not None:
                entries = self._bindings.get(id(scope), {}).get(name)
                if entries:
                    return tuple(entries)
                scope = self._scope_parent.get(id(scope))
            return ()

        LOCAL = "LOCAL"
        BUILTIN = "BUILTIN"

        def __init__(self, tree: ast.Module) -> None:
            self.tree = tree
            self._parents: dict[int, ast.AST] = {}
            for parent in ast.walk(tree):
                for child in ast.iter_child_nodes(parent):
                    self._parents[id(child)] = parent
            self._scope_of: dict[int, ast.AST] = {}
            self._scope_parent: dict[int, ast.AST | None] = {}
            self._prefix: dict[int, str] = {}
            self._bindings: dict[int, dict[str, list[tuple[str, str]]]] = {}
            self._prefix[id(tree)] = ""
            self._walk(tree, tree, "")

        @staticmethod
        def root(node: ast.Attribute) -> ast.expr:
            """Return the leftmost receiver of a dotted attribute.

            Returns:
                The leftmost receiver node.

            """
            current: ast.expr = node
            while isinstance(current, ast.Attribute):
                current = current.value
            return current

        def names(self, node: ast.AST) -> tuple[tuple[str, str], ...]:
            """Return every possible (qualified name, source) identity of a node.

            Returns:
                The possible identities, as ``(name, source)`` pairs.

            """
            if isinstance(node, ast.Attribute):
                attributes: list[str] = []
                receiver: ast.AST = node
                while isinstance(receiver, ast.Attribute):
                    attributes.append(receiver.attr)
                    receiver = receiver.value
                suffix = ".".join(reversed(attributes))
                return tuple(
                    (f"{name}.{suffix}", source)
                    for name, source in self.names(receiver)
                )
            if not isinstance(node, ast.Name):
                return ()
            scope = self._scope_of.get(id(node))
            while scope is not None:
                entries = self._bindings.get(id(scope), {}).get(node.id)
                if entries:
                    return tuple(entries)
                scope = self._scope_parent.get(id(scope))
            if hasattr(builtins, node.id):
                return ((f"builtins.{node.id}", self.BUILTIN),)
            return ()

        def _bind(
            self,
            scope: ast.AST,
            name: str,
            qualified: str,
            source: str,
        ) -> None:
            entries = self._bindings.setdefault(id(scope), {}).setdefault(name, [])
            entry = (qualified, source)
            if entry not in entries:
                entries.append(entry)

        def _bind_target(self, target: ast.AST, scope: ast.AST) -> None:
            prefix = self._prefix[id(scope)]
            if isinstance(target, ast.Name):
                self._bind(scope, target.id, f"{prefix}{target.id}", self.LOCAL)
            elif isinstance(target, (ast.Tuple, ast.List)):
                for element in target.elts:
                    self._bind_target(element, scope)
            elif isinstance(target, ast.Starred):
                self._bind_target(target.value, scope)

        @staticmethod
        def _parameters(arguments: ast.arguments) -> tuple[ast.arg, ...]:
            """Flatten every declared parameter, in declaration order.

            Returns:
                The declared parameters.

            """
            return (
                *arguments.posonlyargs,
                *arguments.args,
                *((arguments.vararg,) if arguments.vararg else ()),
                *arguments.kwonlyargs,
                *((arguments.kwarg,) if arguments.kwarg else ()),
            )

        def _walk_defaults(
            self,
            arguments: ast.arguments,
            scope: ast.AST,
            prefix: str,
        ) -> None:
            for default in (
                *arguments.defaults,
                *(item for item in arguments.kw_defaults if item is not None),
            ):
                self._walk(default, scope, prefix)

        def _walk_definition(
            self,
            node: ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef,
            scope: ast.AST,
            prefix: str,
        ) -> None:
            qualified = f"{prefix}{node.name}"
            self._bind(scope, node.name, qualified, self.LOCAL)
            for decorator in node.decorator_list:
                self._walk(decorator, scope, prefix)
            self._scope_parent[id(node)] = scope
            if isinstance(node, ast.ClassDef):
                for base in node.bases:
                    self._walk(base, scope, prefix)
                for keyword in node.keywords:
                    self._walk(keyword, scope, prefix)
                inner_prefix = f"{qualified}."
                self._prefix[id(node)] = inner_prefix
                for statement in node.body:
                    self._walk(statement, node, inner_prefix)
                return
            self._walk_defaults(node.args, scope, prefix)
            inner_prefix = f"{qualified}.<locals>."
            self._prefix[id(node)] = inner_prefix
            for parameter in self._parameters(node.args):
                self._bind(
                    node,
                    parameter.arg,
                    f"{inner_prefix}{parameter.arg}",
                    self.LOCAL,
                )
            for statement in node.body:
                self._walk(statement, node, inner_prefix)

        def _walk_comprehension(
            self,
            node: ast.ListComp | ast.SetComp | ast.GeneratorExp | ast.DictComp,
            scope: ast.AST,
            prefix: str,
        ) -> None:
            generators = node.generators
            self._walk(generators[0].iter, scope, prefix)
            inner_prefix = f"{prefix}<comprehension>."
            self._prefix[id(node)] = inner_prefix
            self._scope_parent[id(node)] = scope
            for index, generator in enumerate(generators):
                self._bind_target(generator.target, node)
                for condition in generator.ifs:
                    self._walk(condition, node, inner_prefix)
                if index:
                    self._walk(generator.iter, node, inner_prefix)
            if isinstance(node, ast.DictComp):
                self._walk(node.key, node, inner_prefix)
                self._walk(node.value, node, inner_prefix)
                return
            self._walk(node.elt, node, inner_prefix)

        def _walk_lambda(
            self,
            node: ast.Lambda,
            scope: ast.AST,
            prefix: str,
        ) -> None:
            self._walk_defaults(node.args, scope, prefix)
            inner_prefix = f"{prefix}<lambda>.<locals>."
            self._prefix[id(node)] = inner_prefix
            self._scope_parent[id(node)] = scope
            for parameter in self._parameters(node.args):
                self._bind(
                    node,
                    parameter.arg,
                    f"{inner_prefix}{parameter.arg}",
                    self.LOCAL,
                )
            self._walk(node.body, node, inner_prefix)

        def _bind_import(self, node: ast.Import, scope: ast.AST) -> None:
            for imported in node.names:
                local = imported.asname or imported.name.partition(".")[0]
                qualified = imported.name if imported.asname else local
                self._bind(scope, local, qualified, self.IMPORT)

        def _bind_import_from(self, node: ast.ImportFrom, scope: ast.AST) -> None:
            module = node.module or ""
            for imported in node.names:
                if imported.name == "*":
                    continue
                local = imported.asname or imported.name
                qualified = f"{module}.{imported.name}" if module else imported.name
                self._bind(scope, local, qualified, self.IMPORT)

        def _bind_statement(
            self,
            node: ast.AST,
            scope: ast.AST,
            prefix: str,
        ) -> None:
            if isinstance(
                node,
                ast.Assign | ast.AnnAssign | ast.AugAssign | ast.NamedExpr,
            ):
                targets = (
                    node.targets if isinstance(node, ast.Assign) else (node.target,)
                )
                for target in targets:
                    self._bind_target(target, scope)
            elif isinstance(node, ast.For | ast.AsyncFor):
                self._bind_target(node.target, scope)
            elif isinstance(node, ast.With | ast.AsyncWith):
                for item in node.items:
                    if item.optional_vars is not None:
                        self._bind_target(item.optional_vars, scope)
            elif isinstance(node, ast.ExceptHandler) and node.name:
                self._bind(scope, node.name, f"{prefix}{node.name}", self.LOCAL)

        def _walk(self, node: ast.AST, scope: ast.AST, prefix: str) -> None:
            self._scope_of[id(node)] = scope
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
                self._walk_definition(node, scope, prefix)
                return
            if isinstance(
                node,
                ast.ListComp | ast.SetComp | ast.GeneratorExp | ast.DictComp,
            ):
                self._walk_comprehension(node, scope, prefix)
                return
            if isinstance(node, ast.Lambda):
                self._walk_lambda(node, scope, prefix)
                return
            if isinstance(node, ast.Import):
                self._bind_import(node, scope)
                return
            if isinstance(node, ast.ImportFrom):
                self._bind_import_from(node, scope)
                return
            self._bind_statement(node, scope, prefix)
            for child in ast.iter_child_nodes(node):
                self._walk(child, scope, prefix)


__all__: list[str] = ["FlextInfraUtilitiesQualifiedNames"]
