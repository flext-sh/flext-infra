"""Shared rope parsing and AST traversal primitives.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
from codecs import BOM_UTF8
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import ClassVar

from flext_cli import u
from rope.base.codeanalyze import ASTLinesAdapter

from flext_infra import c, p, settings
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeAst,
    FlextInfraUtilitiesRopeCore,
    FlextInfraUtilitiesRopeRuntime,
)


class FlextInfraUtilitiesRopeAnalysisAstHelpers(FlextInfraUtilitiesRopeAst):
    """Shared rope parsing and AST traversal primitives."""

    _parse_project: ClassVar[p.Infra.RopeProject | None] = None

    @staticmethod
    def resource_cache_key(
        rope_project: p.Infra.RopeProject,
        resource: p.Infra.RopeResource,
    ) -> tuple[str, str, str]:
        """Key export facts by authenticated source, not physical timestamps.

        Returns:
            The project, resource path, and authenticated source digest.

        Raises:
            TypeError: If the resource has no native source module.

        """
        module = FlextInfraUtilitiesRopeCore.resolve_pymodule(
            rope_project, resource
        ).get_module()
        if not FlextInfraUtilitiesRopeRuntime.source_module(module):
            message = "Rope export facts require an authenticated source module"
            raise TypeError(message)
        rope_project.source_bytes(Path(resource.real_path))
        digest = u.Cli.sha256_bytes(module.source_code.encode(c.DEFAULT_ENCODING))
        return (rope_project.root.real_path, resource.path, digest)

    @staticmethod
    def local_name(pyname: p.Infra.RopePyName, resource: p.Infra.RopeResource) -> bool:
        """Return whether one Rope name is defined in ``resource``.

        Returns:
            Whether one Rope name is defined in ``resource``.

        """
        if isinstance(pyname, (p.Infra.RopeImportedName, p.Infra.RopeImportedModule)):
            return False
        # p.Infra declares
        # get_definition_location() as tuple-always (every other caller
        # unpacks directly); the old None guard was dead code.
        module, line = pyname.get_definition_location()
        origin = module.get_resource() if module is not None else None
        return line is not None and origin is not None and origin.path == resource.path

    @staticmethod
    def statement_target_names(statement: p.Infra.RopeAstNode) -> list[str]:
        """Extract target names from an Assign/AnnAssign/PEP-695 TypeAlias.

        Returns:
            The resulting ``list[str]``.

        """
        kind = FlextInfraUtilitiesRopeAnalysisAstHelpers.node_kind(statement)
        if kind == "AnnAssign":
            target = getattr(statement, "target", None)
            name = getattr(target, "id", "") if target is not None else ""
            return [name] if name else []
        if kind == "TypeAlias":
            name_node = getattr(statement, "name", None)
            name = getattr(name_node, "id", "")
            return [name] if isinstance(name, str) and name else []
        targets = getattr(statement, "targets", []) or []
        names: list[str] = []
        for target in targets:
            name = getattr(target, "id", "")
            if isinstance(name, str) and name:
                names.append(name)
        return names

    @staticmethod
    def parse_string_module(source: str) -> p.Infra.RopeSourceModule:
        """Parse ``source`` to a rope ``PyModule`` via a shared parsing project.

        Uses rope's ``libutils.get_string_module`` so callers don't need to
        manage temporary files. Parse failures raise; rope contract failures
        escape — the function never returns ``None``.

        Returns:
            The resulting ``p.Infra.RopeSourceModule``.

        """
        rope_project = FlextInfraUtilitiesRopeAnalysisAstHelpers._shared_parse_project()
        result: p.Infra.RopeSourceModule = (
            FlextInfraUtilitiesRopeRuntime.build_string_module(rope_project, source)
        )
        return result

    @staticmethod
    def _shared_parse_project() -> p.Infra.RopeProject:
        """Return a process-wide rope project usable for string parsing.

        Returns:
            A process-wide rope project usable for string parsing.

        """
        cached = FlextInfraUtilitiesRopeAnalysisAstHelpers._parse_project
        if cached is None:
            # Root-cause fix: the anchor was a hardcoded
            # operator path that crashed CI (FileNotFoundError) and silently bound
            # the parse project to the wrong tree locally. Anchor on the validated
            # settings SSOT, with cwd as last resort — both exist where CLI runs.
            # Path() coercion keeps this correct while settings migrates the
            # field from str to Path (both accepted).
            repository_root = settings.Infra.repository_root
            anchor = Path(repository_root) if repository_root else Path.cwd()
            cached = FlextInfraUtilitiesRopeCore.init_rope_project(anchor)
            FlextInfraUtilitiesRopeAnalysisAstHelpers._parse_project = cached
        return cached

    @staticmethod
    def walk_ast_nodes(root: p.Infra.RopeAstNode) -> Sequence[p.Infra.RopeAstNode]:
        """Return every AST node reachable from ``root``, ``root`` included.

        Returns:
            Every AST node reachable from ``root``, ``root`` included.

        """
        if not isinstance(root, ast.AST):
            return []
        return tuple(ast.walk(root))

    @classmethod
    def module_level_node(
        cls,
        node: p.Infra.RopeAstNode,
        parent_map: Mapping[int, p.Infra.RopeAstNode],
    ) -> bool:
        """Return True when ``node`` is a direct child of the module body.

        Walks the parent chain; a node nested inside any ClassDef/FunctionDef is
        NOT module-level. Shared SSOT for placement detectors.

        Returns:
            True when ``node`` is a direct child of the module body.

        """
        current = node
        while True:
            parent = parent_map.get(id(current))
            if parent is None:
                return False
            if not FlextInfraUtilitiesRopeAnalysisAstHelpers.ast_node(parent):
                return False
            parent_kind = cls.node_kind(parent)
            if parent_kind in {"ClassDef", "FunctionDef", "AsyncFunctionDef"}:
                return False
            if parent_kind == "Module":
                return True
            current = parent

    @staticmethod
    def name_of(node: p.AttributeProbe) -> str:
        """Return ``node.id`` (Name) or ``node.attr`` (Attribute) or ``""``.

        Returns:
            ``node.id`` (Name) or ``node.attr`` (Attribute) or ``""``.

        """
        if not FlextInfraUtilitiesRopeAnalysisAstHelpers.ast_node(node):
            return ""
        identifier = getattr(node, "id", None)
        if isinstance(identifier, str) and identifier:
            return identifier
        attr = getattr(node, "attr", None)
        if isinstance(attr, str) and attr:
            return attr
        return ""

    @staticmethod
    def line_col_range(node: p.AttributeProbe) -> tuple[int, int, int, int] | None:
        """Return ``(lineno, col_offset, end_lineno, end_col_offset)`` for an AST node.

        Returns:
            ``(lineno, col_offset, end_lineno, end_col_offset)`` for an AST node.

        """
        if not FlextInfraUtilitiesRopeAnalysisAstHelpers.ast_node(node):
            return None
        lineno = getattr(node, "lineno", None)
        col_offset = getattr(node, "col_offset", None)
        end_lineno = getattr(node, "end_lineno", None) or lineno
        end_col_offset = getattr(node, "end_col_offset", None) or col_offset
        if not (
            isinstance(lineno, int)
            and isinstance(col_offset, int)
            and isinstance(end_lineno, int)
            and isinstance(end_col_offset, int)
        ):
            return None
        return (lineno, col_offset, end_lineno, end_col_offset)

    @staticmethod
    def source_spans(
        source: str,
    ) -> Callable[[p.AttributeProbe], tuple[int, int] | None]:
        """Read the lines of one source once and locate any of its nodes.

        Rope's adapter splits the lines as the parser does and converts the UTF-8
        columns. The parser drops a leading byte order mark, so the adapter reads
        the text after it.

        Returns:
            A reader of the character offsets of a node; ``None`` without a span.

        """
        header = FlextInfraUtilitiesRopeAnalysisAstHelpers.text_start(source)
        lines = ASTLinesAdapter(source[header:])

        def span(node: p.AttributeProbe) -> tuple[int, int] | None:
            """Locate one node.

            Returns:
                The start and end character offsets, or ``None`` without a span.

            """
            start, end = lines[node]
            return (
                None if start is None or end is None else (header + start, header + end)
            )

        return span

    @staticmethod
    def node_span_offsets(
        source: str,
        node: p.AttributeProbe,
    ) -> tuple[int, int] | None:
        """Resolve one AST node's start and end character offsets in source.

        A caller that locates several nodes of one source keeps ``source_spans``.

        Returns:
            The start and end character offsets, or ``None`` without a span.

        """
        return FlextInfraUtilitiesRopeAnalysisAstHelpers.source_spans(source)(node)

    @staticmethod
    def text_start(source: str) -> int:
        """Locate the first character the parser reads.

        Returns:
            One after a leading byte order mark, otherwise zero.

        """
        return int(source.startswith(BOM_UTF8.decode(c.DEFAULT_ENCODING)))

    @staticmethod
    def assignment_target_names(node: p.AttributeProbe) -> Sequence[str]:
        """Return direct assignment target names represented by one AST node.

        Returns:
            Direct assignment target names represented by one AST node.

        """
        return FlextInfraUtilitiesRopeAnalysisAstHelpers._assignment_target_names(node)

    @staticmethod
    def _assignment_target_names(node: p.AttributeProbe) -> Sequence[str]:
        """Return direct assignment target names represented by one AST node.

        Returns:
            Direct assignment target names represented by one AST node.

        """
        if not FlextInfraUtilitiesRopeAnalysisAstHelpers.ast_node(node):
            return ()
        if isinstance(node, ast.AnnAssign):
            target_name = FlextInfraUtilitiesRopeAnalysisAstHelpers.name_of(node.target)
            return (target_name,) if target_name else ()
        if not isinstance(node, ast.Assign):
            return ()
        names: list[str] = []
        for target in node.targets:
            target_name = FlextInfraUtilitiesRopeAnalysisAstHelpers.name_of(target)
            if target_name:
                names.append(target_name)
        return tuple(names)


__all__: list[str] = ["FlextInfraUtilitiesRopeAnalysisAstHelpers"]
