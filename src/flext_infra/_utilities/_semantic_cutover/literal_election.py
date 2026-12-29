"""Election of the one constant a literal means when several share its value.

An equal value never proves which constant a literal means. Only the code around
the literal does; a literal without that proof keeps its source and is recorded
for manual treatment (operator order 2026-12-24, ``flext-l2khm``).

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
import re
from collections.abc import Iterator, Mapping, MutableSequence, Sequence
from pathlib import Path

from flext_infra import m, p, t
from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeModules


class FlextInfraUtilitiesSemanticLiteralElection:
    """Elect one candidate per literal region or record why none is proven."""

    @classmethod
    def _elected_literals(
        cls,
        module: p.Infra.RopePyModule,
        matches: Mapping[tuple[int, int], Sequence[str]],
        path: Path,
        kept: MutableSequence[p.Infra.AmbiguousLiteral],
    ) -> Mapping[tuple[int, int], str]:
        """Return the proven references and add each ambiguous literal to ``kept``.

        Returns:
            The constant reference of each region a rule proves.

        """
        source = module.source_code
        elected: dict[tuple[int, int], str] = {}
        for region, candidates in matches.items():
            proven = (
                set(candidates)
                if len(candidates) == 1
                else cls._proven_candidates(module, region, candidates)
            )
            if len(proven) == 1:
                elected[region] = proven.pop()
                continue
            kept.append(
                m.Infra.AmbiguousLiteral(
                    path=path,
                    line=source.count("\n", 0, region[0]) + 1,
                    literal=source[region[0] : region[1]],
                    candidates=tuple(candidates),
                )
            )
        return elected

    @classmethod
    def _proven_candidates(
        cls,
        module: p.Infra.RopePyModule,
        region: tuple[int, int],
        candidates: Sequence[str],
    ) -> set[str]:
        """Collect every candidate that some tie-break rule proves alone.

        - Returned literal: another ``return`` of the function returns the constant.
        - Returned literal or frozenset: the function has the constant's name.
        - ``Literal`` annotation: the field has the name of the member or its enum.

        Rules that prove different constants contradict each other, so the caller
        keeps the literal unless exactly one constant is left.

        Returns:
            The constants the rules prove.

        """
        name, returned, segments = cls._literal_context(module, region)
        proven = {reference for reference in candidates if reference in returned}
        # Python names a special method; its name says nothing about the value.
        for segment in () if name.startswith("__") else segments:
            named = [
                reference
                for reference in candidates
                if cls._words(reference.split(".")[segment]) == cls._words(name)
            ]
            if len(named) == 1:
                proven.update(named)
        return proven

    @staticmethod
    def _words(identifier: str) -> t.StrTuple:
        """Split a snake, upper or camel case name into lowercase words.

        Returns:
            The words in order.

        """
        return tuple(
            word.lower()
            for word in re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+", identifier)
        )

    @classmethod
    def _literal_context(
        cls, module: p.Infra.RopePyModule, region: tuple[int, int]
    ) -> tuple[str, t.StrTuple, tuple[int, ...]]:
        """Read the declaration that owns one literal region.

        Returns:
            The owner's name, the sibling expressions a returned literal is
            compared with, and the reference segments the name may equal.

        """
        name, returned, literal_return = "", (), False
        # A breadth-first walk meets an outer declaration before an inner one.
        for node in ast.walk(module.get_ast()):
            if isinstance(node, ast.AnnAssign):
                if isinstance(node.target, ast.Name) and cls._encloses(
                    module, node.annotation, region
                ):
                    return node.target.id, (), (-1, -2)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if cls._encloses(module, node, region):
                    name, returned = node.name, tuple(cls._own_returns(node))
            elif isinstance(node, ast.Return) and isinstance(node.value, ast.Constant):
                literal_return |= cls._encloses(module, node, region)
        return name, returned if literal_return else (), (-1,)

    @staticmethod
    def _encloses(
        module: p.Infra.RopePyModule,
        node: ast.stmt | ast.expr,
        region: tuple[int, int],
    ) -> bool:
        """Tell whether a node's source holds the whole region.

        Returns:
            Whether the region lies inside the node.

        """
        source = module.source_code
        line = source.count("\n", 0, region[0]) + 1
        if not node.lineno <= line <= (node.end_lineno or node.lineno):
            return False
        start = FlextInfraUtilitiesRopeRuntimeModules.source_offset(source, node)
        text = ast.get_source_segment(source, node) or ""
        return start <= region[0] and region[1] <= start + len(text)

    @classmethod
    def _own_returns(cls, node: ast.AST) -> Iterator[str]:
        """Render each returned expression, leaving nested scopes out.

        Yields:
            The source form of every expression the node itself returns.

        """
        for child in ast.iter_child_nodes(node):
            if isinstance(
                child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)
            ):
                continue
            if isinstance(child, ast.Return) and child.value is not None:
                yield ast.unparse(child.value)
            yield from cls._own_returns(child)


__all__: list[str] = ["FlextInfraUtilitiesSemanticLiteralElection"]
