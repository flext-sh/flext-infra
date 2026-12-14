"""LibCST qualified-name metadata utilities.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING, override

import flext_infra
from flext_infra import t

if TYPE_CHECKING:
    from collections.abc import Sequence

    from flext_infra import p


if TYPE_CHECKING:
    from collections.abc import Container

    from libcst.metadata import QualifiedName


class FlextInfraUtilitiesQualifiedNames:
    """Resolve lazy LibCST qualified-name metadata through its public visitor API."""

    @staticmethod
    def lexical_root(node: t.Infra.SyntaxTree.CSTNode) -> t.Infra.SyntaxTree.CSTNode:
        """Return the lexical receiver underlying a dotted attribute expression.

        Returns:
            The leftmost receiver node.

        """
        while isinstance(node, flext_infra.FlextInfraSyntaxTree.nodes.Attribute):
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
            if name.source is not flext_infra.FlextInfraSyntaxTree.metadata.QualifiedNameSource.IMPORT:
                proven.add(name)
                continue
            if not roots:
                msg = "unresolved qualified alias lexical root"
                raise ValueError(msg)
            compatible = [
                root
                for root in roots
                if root.source is flext_infra.FlextInfraSyntaxTree.metadata.QualifiedNameSource.IMPORT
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
        if isinstance(node, flext_infra.FlextInfraSyntaxTree.nodes.Name):
            return node.value
        if isinstance(node, flext_infra.FlextInfraSyntaxTree.nodes.Attribute):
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
            value, flext_infra.FlextInfraSyntaxTree.nodes.List | flext_infra.FlextInfraSyntaxTree.nodes.Tuple
        ):
            return value
        return value.with_changes(
            elements=tuple(
                element
                for element in value.elements
                if not isinstance(
                    element.value, flext_infra.FlextInfraSyntaxTree.nodes.SimpleString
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
            if isinstance(node, flext_infra.FlextInfraSyntaxTree.nodes.Assign)
            else (node.target,)
        )
        if (
            len(targets) != 1
            or not isinstance(targets[0], flext_infra.FlextInfraSyntaxTree.nodes.Name)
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
            alias.with_changes(comma=flext_infra.FlextInfraSyntaxTree.nodes.MaybeSentinel.DEFAULT)
            if index == last_index and not parenthesized
            else alias.with_changes(
                comma=flext_infra.FlextInfraSyntaxTree.nodes.Comma(whitespace_after=flext_infra.FlextInfraSyntaxTree.nodes.SimpleWhitespace(" ")),
            )
            if index < last_index
            and not isinstance(alias.comma, flext_infra.FlextInfraSyntaxTree.nodes.Comma)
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
        if isinstance(parent, flext_infra.FlextInfraSyntaxTree.nodes.ImportAlias):
            return True
        if (
            isinstance(parent, flext_infra.FlextInfraSyntaxTree.nodes.Attribute)
            and parent.attr is node
        ):
            return True
        return (
            isinstance(parent, flext_infra.FlextInfraSyntaxTree.nodes.Arg)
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

        cst = flext_infra.FlextInfraSyntaxTree.nodes
        metadata = flext_infra.FlextInfraSyntaxTree.metadata

        class _ResidueCollector(cst.CSTVisitor):
            METADATA_DEPENDENCIES = (metadata.QualifiedNameProvider,)

            def __init__(self, candidates: Container[str]) -> None:
                self.candidates = candidates
                self.residue: set[str] = set()

            @override
            def on_visit(self, node: t.Infra.SyntaxTree.CSTNode) -> bool:
                names = tuple(self.get_metadata(metadata.QualifiedNameProvider, node, ()))
                if isinstance(node, flext_infra.FlextInfraSyntaxTree.nodes.Attribute) and any(
                    name.name in self.candidates for name in names
                ):
                    names = tuple(
                        cls.prove_import_root(
                            names,
                            tuple(
                                self.get_metadata(
                                    metadata.QualifiedNameProvider,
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
        metadata.MetadataWrapper(cst.parse_module(source)).visit(collector)
        return frozenset(collector.residue)


__all__: list[str] = ["FlextInfraUtilitiesQualifiedNames"]
