"""Append composed bases to one authenticated class declaration.

One owner for the insertion both the facade composition and the declarative
contract catalog use: the rewrite opens a base list on a bare declaration or
appends after the last declared base, retaining every original offset.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
from collections.abc import Sequence

from flext_infra import c, m, p


class FlextInfraUtilitiesSemanticBaseAddition:
    """Plan the insertion of composed bases into a class header."""

    @staticmethod
    def class_base_addition(
        lines: Sequence[str],
        declaration: ast.ClassDef,
        additions: Sequence[str],
    ) -> p.Infra.SourceRewrite:
        """Plan appending composed bases to one class declaration header.

        Returns:
            The insertion rewrite after the last declared base, or the rewrite
            opening a base list on a previously bare declaration.

        Raises:
            ValueError: If the declaration or its last base has no complete span.

        """
        rendered = ", ".join(additions)
        if declaration.bases:
            last = declaration.bases[-1]
            if last.end_lineno is None or last.end_col_offset is None:
                msg = "composition base has no complete source span"
                raise ValueError(msg)
            prefix = lines[last.end_lineno - 1].encode(c.DEFAULT_ENCODING)
            end = sum(len(line) for line in lines[: last.end_lineno - 1]) + len(
                prefix[: last.end_col_offset].decode(c.DEFAULT_ENCODING)
            )
            return m.Infra.SourceRewrite(start=end, end=end, text=f", {rendered}")
        line = lines[declaration.lineno - 1]
        column = len(
            line.encode(c.DEFAULT_ENCODING)[: declaration.col_offset].decode(
                c.DEFAULT_ENCODING
            )
        )
        colon = line.index(":", column)
        start = sum(len(item) for item in lines[: declaration.lineno - 1]) + colon
        return m.Infra.SourceRewrite(start=start, end=start + 1, text=f"({rendered}):")


__all__: list[str] = ["FlextInfraUtilitiesSemanticBaseAddition"]
