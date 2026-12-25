"""Semantic test-namespace import cutover planning.

A test module reads every first-party name through the generated ``tests``
namespace. The names that namespace publishes come from its own lazy
initializer, and a package is first-party when its initializer is a generator
projection: this module lists no package and no name.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import NamedTuple

from flext_infra import c, p, t
from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeModules
from flext_infra._utilities._semantic_cutover import (
    FlextInfraUtilitiesSemanticCutoverEdits,
)


class _TestsNamespace(NamedTuple):
    """The generated ``tests`` package of one project and what it publishes."""

    root: Path
    published: frozenset[str]
    providers: frozenset[str]
    project: p.Infra.RopeProject


class FlextInfraUtilitiesSemanticCutoverTestNamespaceImports(
    FlextInfraUtilitiesSemanticCutoverEdits,
):
    """Rewrite test imports to the generated ``tests`` namespace.

    Only a name the namespace publishes moves; any other name keeps its import,
    because moving it would create an import that fails at run time.
    """

    @classmethod
    def _plan_test_namespace_imports(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
    ) -> p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Plan the import rewrites of every project's test consumers.

        Returns:
            One edit per test module whose imports move to the namespace.

        """
        namespaces = tuple(
            namespace
            for member in workspace.snapshot.members
            if (namespace := cls._tests_namespace(workspace, member, sources))
            is not None
        )
        owners = {
            path: namespace
            for path, _source in cls._editable_sources(sources)
            for namespace in namespaces
            if cls._consumes_namespace(namespace, path)
        }
        return cls._semantic_edits(
            tuple(
                (path, source)
                for path, source in cls._editable_sources(sources)
                if path in owners
            ),
            lambda path, source: cls._rewrite_test_imports(owners[path], path, source),
        )

    @staticmethod
    def _tests_namespace(
        workspace: p.Infra.RopeWorkspaceDsl,
        member: Path,
        sources: Mapping[Path, str],
    ) -> _TestsNamespace | None:
        """Read one project's published ``tests`` names from its initializer.

        Returns:
            The namespace, or ``None`` when the project publishes no names.

        """
        root = member.resolve() / c.Infra.DIR_TESTS
        initializer = root / c.Infra.INIT_PY
        source = sources.get(initializer)
        if source is None:
            return None
        bindings = FlextInfraUtilitiesRopeRuntimeModules.resolve_lazy_export_bindings(
            c.Infra.DIR_TESTS, initializer, source, project=workspace.rope_project
        )
        if not bindings:
            return None
        return _TestsNamespace(
            root=root,
            published=frozenset(bindings),
            providers=frozenset(binding.target for binding in bindings.values()),
            project=workspace.rope_project,
        )

    @staticmethod
    def _consumes_namespace(namespace: _TestsNamespace, path: Path) -> bool:
        """Tell a consumer from a module the namespace itself is built from.

        A provider, or a module of a private family directory, is read while
        ``tests`` loads: importing the namespace there would close a cycle.

        Returns:
            Whether ``path`` reads its names through the namespace.

        """
        if path.name == c.Infra.INIT_PY or not path.is_relative_to(namespace.root):
            return False
        parts = path.relative_to(namespace.root.parent).with_suffix("").parts
        return ".".join(parts) not in namespace.providers and not any(
            part.startswith("_") for part in parts
        )

    @classmethod
    def _rewrite_test_imports(
        cls, namespace: _TestsNamespace, path: Path, source: str
    ) -> t.Infra.TransformResult:
        """Rewrite one module's import statements in their own scope.

        Returns:
            The rewritten source and the applied changes.

        """
        tree = FlextInfraUtilitiesRopeRuntimeModules.build_string_module(
            namespace.project, source
        ).get_ast()
        edits: list[tuple[ast.stmt | ast.expr, str]] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                edits.extend(cls._from_import_edits(namespace, path, node))
            elif isinstance(node, ast.Import):
                edits.extend(cls._plain_import_edits(namespace, tree, node))
        if not edits:
            return source, ()
        return (
            cls._replace_nodes(source, edits),
            ("rewired test imports to the generated tests namespace",),
        )

    @classmethod
    def _from_import_edits(
        cls, namespace: _TestsNamespace, path: Path, node: ast.ImportFrom
    ) -> tuple[tuple[ast.stmt | ast.expr, str], ...]:
        """Split one ``from`` import into published and retained names.

        Returns:
            The statement's replacement, or nothing when no name moves.

        """
        package = path.relative_to(namespace.root.parent).parent.parts
        prefix = package[: len(package) - node.level + 1] if node.level else ()
        module = ".".join((*prefix, *((node.module,) if node.module else ())))
        if module == c.Infra.DIR_TESTS or not cls._first_party(namespace, module):
            return ()
        moved = [alias for alias in node.names if alias.name in namespace.published]
        if not moved:
            return ()
        retained = [alias for alias in node.names if alias not in moved]
        statements = [ast.ImportFrom(module=c.Infra.DIR_TESTS, names=moved, level=0)]
        if retained:
            statements.append(
                ast.ImportFrom(module=node.module, names=retained, level=node.level)
            )
        indent = "\n" + " " * node.col_offset
        return ((node, indent.join(ast.unparse(item) for item in statements)),)

    @classmethod
    def _plain_import_edits(
        cls, namespace: _TestsNamespace, tree: ast.Module, node: ast.Import
    ) -> tuple[tuple[ast.stmt | ast.expr, str], ...]:
        """Replace ``import package`` and its ``package.Name`` reads.

        The module name may have no other use, every name read from it must be
        published, and none of those names may already be bound in the module.

        Returns:
            The statement's and the reads' replacements, or nothing.

        """
        if len(node.names) != 1:
            return ()
        imported = node.names[0]
        bound = imported.asname or imported.name
        if "." in bound or not cls._first_party(namespace, imported.name):
            return ()
        reads = [
            item
            for item in ast.walk(tree)
            if isinstance(item, ast.Attribute)
            and isinstance(item.value, ast.Name)
            and item.value.id == bound
        ]
        uses = sum(
            isinstance(item, ast.Name) and item.id == bound for item in ast.walk(tree)
        )
        names = {item.attr for item in reads}
        if (
            not reads
            or len(reads) != uses
            or not names <= namespace.published
            or names & cls._bound_names(tree)
        ):
            return ()
        statement = ast.ImportFrom(
            module=c.Infra.DIR_TESTS,
            names=[ast.alias(name=name) for name in sorted(names)],
            level=0,
        )
        return (
            (node, ast.unparse(statement)),
            *((item, item.attr) for item in reads),
        )

    @staticmethod
    def _bound_names(tree: ast.Module) -> frozenset[str]:
        """Collect every identifier any scope of the module binds.

        Returns:
            The bound identifiers.

        """
        names: set[str] = set()
        for node in ast.walk(tree):
            match node:
                case ast.Name(id=name, ctx=ast.Store() | ast.Del()):
                    names.add(name)
                case ast.arg(arg=name):
                    names.add(name)
                case (
                    ast.FunctionDef(name=name)
                    | ast.AsyncFunctionDef(name=name)
                    | ast.ClassDef(name=name)
                ):
                    names.add(name)
                case ast.alias(name=name, asname=asname):
                    names.add(asname or name.split(".", 1)[0])
                case (
                    ast.ExceptHandler(name=str(name))
                    | ast.MatchAs(name=str(name))
                    | ast.MatchStar(name=str(name))
                    | ast.MatchMapping(rest=str(name))
                ):
                    names.add(name)
                case _:
                    continue
        return frozenset(names)

    @staticmethod
    def _first_party(namespace: _TestsNamespace, module: str) -> bool:
        """Tell whether the module's root package is a generator projection.

        Returns:
            Whether the root package carries a generated initializer.

        """
        package = module.split(".", 1)[0]
        if package == c.Infra.DIR_TESTS:
            return True
        resource = namespace.project.find_module(package)
        if resource is None:
            return False
        initializer = Path(resource.real_path) / c.Infra.INIT_PY
        return initializer.is_file() and (
            FlextInfraUtilitiesRopeRuntimeModules
            .file_resource_at(namespace.project, initializer)
            .read()
            .startswith(c.Infra.AUTOGEN_MARKER)
        )

    @staticmethod
    def _replace_nodes(
        source: str, edits: Sequence[tuple[ast.stmt | ast.expr, str]]
    ) -> str:
        """Replace parsed nodes by their UTF-8 spans, last one first.

        Returns:
            The rewritten source.

        Raises:
            ValueError: If a node has no complete source span.

        """
        raw = source.encode(c.DEFAULT_ENCODING)
        starts = [0]
        for line in raw.splitlines(keepends=True):
            starts.append(starts[-1] + len(line))
        spans: list[tuple[int, int, bytes]] = []
        for node, text in edits:
            if node.end_lineno is None or node.end_col_offset is None:
                msg = "test import has no complete source span"
                raise ValueError(msg)
            spans.append((
                starts[node.lineno - 1] + node.col_offset,
                starts[node.end_lineno - 1] + node.end_col_offset,
                text.encode(c.DEFAULT_ENCODING),
            ))
        for start, end, replacement in sorted(spans, reverse=True):
            raw = raw[:start] + replacement + raw[end:]
        return raw.decode(c.DEFAULT_ENCODING)


__all__: list[str] = ["FlextInfraUtilitiesSemanticCutoverTestNamespaceImports"]
