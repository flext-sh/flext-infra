"""A letter facade opens without its parts and still inherits them.

The module of a facade holds two views of one composition. Running code sees a
class that only lists its parts, so the engine of ``flext_core`` imports the
part a name comes from on first use. Type checkers and Rope see the class that
inherits every part, because the last definition of a name is the one they
read. Only the composed text is input; the running view is written from it.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import textwrap
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import ClassVar

from rope.base import ast

from flext_infra import c, p, r
from flext_infra._utilities import FlextInfraUtilitiesProtectedEditLinting


class FlextInfraUtilitiesFacadeLazyForm:
    """Convert a facade source between its composed and its lazy form."""

    _LAZY_GUARD: ClassVar[str] = f"if not {c.Infra.TYPING_GUARD_NAME}:\n"
    _INDENT: ClassVar[str] = "    "

    @classmethod
    def facade_published_source(
        cls, repository_root: Path, path: Path, rendered: str
    ) -> p.Result[str]:
        """Return the form in which the facade at ``path`` is written.

        An importable package opens lazily. The facades of the internal tiers
        (``tests``, ``examples``, ``scripts``) hold authored members and stay
        composed.

        Returns:
            The normalized source, or the reason it has no lazy form.

        """
        if c.Infra.DEFAULT_SRC_DIR not in path.relative_to(repository_root).parts:
            return r[str].ok(rendered)
        return cls.facade_lazy_source(rendered).flat_map(
            lambda text: FlextInfraUtilitiesProtectedEditLinting.normalize_source(
                repository_root, path, text
            )
        )

    @classmethod
    def facade_lazy_source(cls, source: str) -> p.Result[str]:
        """Write both views of a facade that inherits its parts.

        Returns:
            The lazy source, the composed source when no class inherits a part,
            or the declaration that is no composition.

        """
        composed = cls.facade_composed_source(source)
        tree = ast.parse(composed)
        owners = [
            node
            for node in tree.body
            if isinstance(node, ast.ClassDef) and cls._inherits_class(node)
        ]
        if not owners:
            return r[str].ok(composed)
        outside = [node for node in tree.body if node not in owners]
        try:
            routes = cls._routes(tree)
            runtime = [
                ast.unparse(statement)
                for owner in owners
                for statement in cls._runtime_view(owner, owner.name, routes)
            ]
        except TypeError as exc:
            return r[str].fail_op("write the lazy form of a facade", exc)
        read = {
            name.id
            for node in outside
            for name in ast.walk(node)
            if isinstance(name, ast.Name)
        }
        moved = [
            node
            for node in outside
            if isinstance(node, ast.ImportFrom)
            and routes.keys() & (names := cls._imported_names(node))
            and node.module not in {"__future__", c.Infra.TYPING_GUARD_MODULE}
            and not names & read
        ]
        lines = composed.splitlines(keepends=True)
        declared = "\n\n".join((
            "\n".join(cls._text(lines, node) for node in moved),
            *(cls._text(lines, owner) for owner in owners),
        ))
        views = "".join((
            cls._LAZY_GUARD,
            textwrap.indent(
                "\n".join((
                    "from flext_core import "
                    + ", ".join(c.Infra.LAZY_NAMESPACE_HELPERS),
                    *runtime,
                )),
                cls._INDENT,
            ),
            "\nelse:\n",
            textwrap.indent(declared, cls._INDENT),
            "\n",
        ))
        return r[str].ok(
            cls._with_guard(
                cls._spliced(lines, [*moved, *owners[1:]], owners[0], views)
            )
        )

    @classmethod
    def facade_composed_source(cls, source: str) -> str:
        """Return the one class view a lazy facade was written from.

        Returns:
            The composed source; a source without both views is returned as is.

        """
        tree = ast.parse(source)
        lines = source.splitlines(keepends=True)
        for node in tree.body:
            if (
                isinstance(node, ast.If)
                and node.orelse
                and "".join(lines[node.lineno - 1 : node.lineno]) == cls._LAZY_GUARD
            ):
                view = "\n\n".join(cls._text(lines, x) for x in node.orelse)
                return cls._without_guard(
                    cls._spliced(lines, [], node, textwrap.dedent(view))
                )
        return source

    @staticmethod
    def _inherits_class(owner: ast.ClassDef) -> bool:
        """Return whether ``owner`` or a namespace in it inherits a class."""
        return any(
            isinstance(node, ast.ClassDef) and node.bases for node in ast.walk(owner)
        )

    @staticmethod
    def _imported_names(node: ast.ImportFrom) -> set[str]:
        """Return the local names an import binds."""
        return {alias.asname or alias.name for alias in node.names}

    @staticmethod
    def _routes(tree: ast.Module) -> Mapping[str, tuple[str, str]]:
        """Return the package and exported name behind each imported name."""
        return {
            alias.asname or alias.name: (node.module, alias.name)
            for node in tree.body
            if isinstance(node, ast.ImportFrom) and node.module and not node.level
            for alias in node.names
        }

    @classmethod
    def _runtime_view(
        cls, owner: ast.ClassDef, path: str, routes: Mapping[str, tuple[str, str]]
    ) -> Sequence[ast.stmt]:
        """Return the class without bases, then the parts of it and its namespaces.

        Returns:
            The class statement followed by one declaration per composed class,
            the innermost first.

        Raises:
            TypeError: If the class declares more than its composition.

        """
        body: list[ast.stmt] = []
        calls: list[ast.stmt] = []
        for node in owner.body:
            if isinstance(node, ast.ClassDef):
                nested, *declared = cls._runtime_view(
                    node, f"{path}.{node.name}", routes
                )
                body.append(nested)
                calls.extend(declared)
            elif isinstance(node, ast.Pass) or (
                isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)
            ):
                body.append(node)
            else:
                msg = f"facade {path} declares a member of its own: line {node.lineno}"
                raise TypeError(msg)
        if owner.keywords or owner.decorator_list or owner.type_params:
            msg = f"facade {path} is more than a composition: line {owner.lineno}"
            raise TypeError(msg)
        parts = tuple(cls._part(base, path, routes) for base in owner.bases)
        meta, declare = c.Infra.LAZY_NAMESPACE_HELPERS
        if parts:
            calls.extend(ast.parse(f"{declare}({path}, {parts!r})").body)
        keywords = [ast.keyword("metaclass", ast.Name(meta))] if parts else []
        view = ast.ClassDef(
            name=owner.name,
            bases=[],
            keywords=keywords,
            body=body,
            decorator_list=[],
            type_params=[],
        )
        return [view, *calls]

    @staticmethod
    def _part(
        base: ast.expr, path: str, routes: Mapping[str, tuple[str, str]]
    ) -> tuple[str, str]:
        """Return the package root and the exported name of one base.

        Returns:
            The pair the engine resolves.

        Raises:
            TypeError: If the base is no imported class.

        """
        head, _, rest = ast.unparse(base).partition(".")
        route = routes.get(head)
        if route is None or not all(
            map(str.isidentifier, rest.split(".") * bool(rest))
        ):
            msg = (
                f"facade {path} inherits {ast.unparse(base)}, which it does not import"
            )
            raise TypeError(msg)
        return route[0], f"{route[1]}.{rest}" if rest else route[1]

    @staticmethod
    def _text(lines: Sequence[str], node: ast.stmt) -> str:
        """Return the whole lines of one statement, without the last break."""
        return "".join(lines[node.lineno - 1 : node.end_lineno]).rstrip("\n")

    @classmethod
    def _spliced(
        cls,
        lines: Sequence[str],
        removed: Sequence[ast.stmt],
        replaced: ast.stmt,
        view: str,
    ) -> str:
        """Return the source with ``view`` in place of one statement.

        Returns:
            The source without the removed statements and their trailing blanks.

        """
        edited = list(lines)
        for node in removed:
            end = node.end_lineno or node.lineno
            while end < len(lines) and not lines[end].strip():
                end += 1
            edited[node.lineno - 1 : end] = [""] * (end - node.lineno + 1)
        head = "".join(edited[: replaced.lineno - 1]).rstrip()
        tail = "".join(edited[replaced.end_lineno :]).strip("\n")
        return "\n\n".join(filter(None, (head, view.strip("\n"), tail))) + "\n"

    @classmethod
    def _guard_import(cls, source: str) -> ast.ImportFrom | None:
        """Return the statement that imports the typing guard, when one does."""
        return next(
            (
                node
                for node in ast.parse(source).body
                if isinstance(node, ast.ImportFrom)
                and node.module == c.Infra.TYPING_GUARD_MODULE
                and c.Infra.TYPING_GUARD_NAME in cls._imported_names(node)
            ),
            None,
        )

    @classmethod
    def _with_guard(cls, source: str) -> str:
        """Return the source with the typing guard imported once."""
        if cls._guard_import(source) is not None:
            return source
        first = next(
            node
            for node in ast.parse(source).body
            if not isinstance(node, ast.Expr)
            and getattr(node, "module", None) != "__future__"
        )
        lines = source.splitlines(keepends=True)
        lines.insert(
            first.lineno - 1,
            f"from {c.Infra.TYPING_GUARD_MODULE} import {c.Infra.TYPING_GUARD_NAME}"
            "\n\n",
        )
        return "".join(lines)

    @classmethod
    def _without_guard(cls, source: str) -> str:
        """Return the source without a typing guard nothing reads."""
        name = c.Infra.TYPING_GUARD_NAME
        node = cls._guard_import(source)
        if node is None or any(
            isinstance(read, ast.Name) and read.id == name
            for read in ast.walk(ast.parse(source))
        ):
            return source
        node.names = [alias for alias in node.names if alias.name != name]
        view = ast.unparse(node) if node.names else ""
        return cls._spliced(source.splitlines(keepends=True), [], node, view)


__all__: list[str] = ["FlextInfraUtilitiesFacadeLazyForm"]
