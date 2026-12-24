"""Class naming law: a class name never carries a numbered split marker.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
import re
from collections.abc import Mapping
from pathlib import Path


class FlextInfraCodemodClassPartNames:
    """Report every class named after a split number instead of its duty."""

    _PART_MARKER = re.compile(r"(?:Part|_part)_?\d+(?![a-z])")

    @classmethod
    def class_part_name_findings(cls, sources: Mapping[Path, str]) -> tuple[str, ...]:
        """List the classes whose name carries a ``PartNN`` split marker.

        The law refuses and points at the declaration; the responsibility that
        replaces the number is a decision only the owner of the class makes.

        Returns:
            One ``path:line: name`` finding per class; empty when all conform.

        """
        return tuple(
            f"{path}:{line}: class `{name}` is named after a split number; "
            "name its responsibility"
            for path in sorted(sources)
            for line, name in sorted(
                (node.lineno, node.name)
                for node in ast.walk(ast.parse(sources[path], filename=str(path)))
                if isinstance(node, ast.ClassDef) and cls._PART_MARKER.search(node.name)
            )
        )


__all__: list[str] = ["FlextInfraCodemodClassPartNames"]
