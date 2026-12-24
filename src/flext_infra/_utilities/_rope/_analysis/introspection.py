"""Rope-backed class and module introspection helpers.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
import operator
from collections.abc import Mapping, MutableSequence, Sequence
from typing import TYPE_CHECKING, ClassVar

from flext_infra import m
from flext_infra._utilities._rope import FlextInfraUtilitiesRopeCore

if TYPE_CHECKING:
    from flext_infra import p, t


class FlextInfraUtilitiesRopeAnalysisIntrospection:
    """Rope-backed class and module introspection helpers.

    Extracted mixin providing: resolve_class_nested_classes,
    resolve_module_symbols, extract_public_methods_from_dir.
    """

    _METHOD_KIND_LABELS: ClassVar[Mapping[str, str]] = {
        "staticmethod": "static",
        "classmethod": "class",
    }

    @staticmethod
    def resolve_module_symbols(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeResource,
    ) -> Sequence[p.Infra.SymbolInfo]:
        """Return top-level symbols defined in one module through Rope metadata.

        Returns:
            Top-level symbols defined in one module through Rope metadata.

        """
        result: MutableSequence[p.Infra.SymbolInfo] = []
        pymodule = FlextInfraUtilitiesRopeCore.resolve_pymodule(rope_project, resource)
        tree = pymodule.get_ast()
        for node in tree.body:
            result.extend(
                FlextInfraUtilitiesRopeAnalysisIntrospection._module_symbols_from_node(
                    node,
                ),
            )
        return sorted(result, key=operator.attrgetter("line"))

    @staticmethod
    def _module_symbols_from_node(
        node: p.AttributeProbe,
    ) -> Sequence[p.Infra.SymbolInfo]:
        """Return top-level symbol entries represented by one Rope AST node.

        Returns:
            Top-level symbol entries represented by one Rope AST node.

        """
        node_kind = node.__class__.__name__
        line = FlextInfraUtilitiesRopeAnalysisIntrospection._ast_line(node)
        if node_kind == "ClassDef":
            name = FlextInfraUtilitiesRopeAnalysisIntrospection._ast_named_value(node)
            return (
                (m.Infra.SymbolInfo(name=name, kind="class", line=line),)
                if name
                else ()
            )
        if node_kind in {"FunctionDef", "AsyncFunctionDef"}:
            name = FlextInfraUtilitiesRopeAnalysisIntrospection._ast_named_value(node)
            return (
                (m.Infra.SymbolInfo(name=name, kind="function", line=line),)
                if name
                else ()
            )
        return tuple(
            m.Infra.SymbolInfo(name=name, kind="assignment", line=line)
            for name in FlextInfraUtilitiesRopeAnalysisIntrospection._assignment_names(
                node,
                node_kind,
            )
        )

    @staticmethod
    def _assignment_names(node: p.AttributeProbe, node_kind: str) -> Sequence[str]:
        """Return assignment-like target names from one top-level AST node.

        Returns:
            Assignment-like target names from one top-level AST node.

        """
        if isinstance(node, ast.Assign):
            return tuple(
                name
                for target in node.targets
                if (
                    name
                    := FlextInfraUtilitiesRopeAnalysisIntrospection._ast_named_value(
                        target,
                    )
                )
            )
        if isinstance(node, ast.AnnAssign):
            name = FlextInfraUtilitiesRopeAnalysisIntrospection._ast_named_value(
                node.target,
            )
            return (name,) if name else ()
        if node_kind == "TypeAlias":
            name = FlextInfraUtilitiesRopeAnalysisIntrospection._ast_named_value(node)
            return (name,) if name else ()
        return ()

    @staticmethod
    def _ast_named_value(node: p.AttributeProbe | None) -> str:
        """Return ``name``/``id`` carried by a Rope AST node.

        Returns:
            ``name``/``id`` carried by a Rope AST node.

        """
        if node is None:
            return ""
        direct: p.AttributeProbe = getattr(node, "name", "")
        if isinstance(direct, str) and direct:
            return direct
        identifier: p.AttributeProbe = getattr(node, "id", "")
        if isinstance(identifier, str) and identifier:
            return identifier
        nested: p.AttributeProbe = getattr(direct, "id", "")
        if isinstance(nested, str):
            return nested
        return ""

    @staticmethod
    def _ast_line(node: p.AttributeProbe) -> int:
        """Return a stable one-based source line for a Rope AST node.

        Returns:
            A stable one-based source line for a Rope AST node.

        """
        line: p.AttributeProbe = getattr(node, "lineno", 1)
        return line if isinstance(line, int) and line > 0 else 1


__all__: list[str] = ["FlextInfraUtilitiesRopeAnalysisIntrospection"]
