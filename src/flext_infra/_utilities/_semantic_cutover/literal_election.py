"""Election of the one constant a literal means when several share its value.

An equal value never proves which constant a literal means. Only the code around
the literal does; a literal without that proof keeps its source and is recorded
for manual treatment (operator order 2026-12-24, ``flext-l2khm``).

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import re
from collections.abc import Mapping, MutableSequence, Sequence
from pathlib import Path

from flext_infra import c, m, p, t
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeRuntimeModules,
    FlextInfraUtilitiesRopeStructure,
)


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
        statements = FlextInfraUtilitiesRopeStructure.logical_statements(
            module.source_code
        )
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        scope = runtime.scope_at(module, region[0])
        for layout in module.get_source_binding_index().assignment_layouts(scope):
            if (
                layout.annotation is not None
                and layout.annotation[0] <= region[0] < layout.annotation[1]
                and layout.targets
            ):
                return layout.targets[0][0], (), (-1, -2)
        name = (
            scope.pyobject.get_name()
            if scope.get_kind() == c.Infra.RopeScopeKind.FUNCTION
            else ""
        )
        literal_return = any(
            statement.start_offset <= region[0] < statement.end_offset
            and statement.text.strip().startswith("return ")
            for statement in statements
        )
        returned = (
            cls._return_expressions(module, scope, statements) if literal_return else ()
        )
        return name, returned, (-1,)

    @staticmethod
    def _return_expressions(
        module: p.Infra.RopePyModule,
        scope: p.Infra.RopeScope,
        statements: Sequence[p.Infra.LogicalStatement],
    ) -> tuple[str, ...]:
        """Return the source expressions of a function's own return statements.

        Returns:
            The stripped returned expressions in source order.

        """
        first = scope.get_start()
        last = scope.get_end()
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        values: list[str] = []
        for statement in statements:
            if not first <= statement.line <= last:
                continue
            stripped = statement.text.strip()
            if not stripped.startswith("return "):
                continue
            owner = runtime.scope_at(module, statement.start_offset)
            if owner.get_start() != first or owner.get_end() != last:
                continue
            expression = stripped[len("return ") :].strip()
            if expression:
                values.append(expression)
        return tuple(values)


__all__: list[str] = ["FlextInfraUtilitiesSemanticLiteralElection"]
