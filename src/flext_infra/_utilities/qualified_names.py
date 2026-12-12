"""LibCST qualified-name metadata utilities.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING, override

import libcst as cst
from libcst.metadata import (
    MetadataWrapper,
    QualifiedName,
    QualifiedNameProvider,
    QualifiedNameSource,
)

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

        Raises:
            ValueError: If an imported identity has unresolved or competing roots.

        """
        proven: set[QualifiedName] = set()
        for name in names:
            if name.source is not QualifiedNameSource.IMPORT:
                proven.add(name)
                continue
            if not roots:
                msg = "unresolved qualified alias lexical root"
                raise ValueError(msg)
            compatible = [
                root
                for root in roots
                if root.source is QualifiedNameSource.IMPORT
                and (name.name == root.name or name.name.startswith(f"{root.name}."))
            ]
            if not compatible:
                continue
            if len(compatible) != len(roots):
                msg = "ambiguous qualified alias lexical root"
                raise ValueError(msg)
            proven.add(name)
        return frozenset(proven)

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

        class _ResidueCollector(cst.CSTVisitor):
            METADATA_DEPENDENCIES = (QualifiedNameProvider,)

            def __init__(self, candidates: Container[str]) -> None:
                self.candidates = candidates
                self.residue: set[str] = set()

            @override
            def on_visit(self, node: t.Infra.SyntaxTree.CSTNode) -> bool:
                names = tuple(self.get_metadata(QualifiedNameProvider, node, ()))
                if isinstance(node, FlextInfraSyntaxTree.nodes.Attribute) and any(
                    name.name in self.candidates for name in names
                ):
                    names = tuple(
                        cls.prove_import_root(
                            names,
                            tuple(
                                self.get_metadata(
                                    QualifiedNameProvider,
                                    cls.lexical_root(node),
                                    (),
                                ),
                            ),
                        ),
                    )
                self.residue.update(
                    qualified_name.name
                    for qualified_name in names
                    if qualified_name.name in self.candidates
                )
                return True

        collector = _ResidueCollector(candidates)
        MetadataWrapper(cst.parse_module(source)).visit(collector)
        return frozenset(collector.residue)


__all__: list[str] = ["FlextInfraUtilitiesQualifiedNames"]
