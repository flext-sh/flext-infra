"""Method categorization for class-body reordering — extracted concern.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

if TYPE_CHECKING:
    from flext_infra import t


class FlextInfraUtilitiesRopeMethodOrder:
    """Categorize methods by decorators and name pattern.

    Composed into FlextInfraUtilitiesRopeHelpers via inheritance (no state).
    """

    _DECORATOR_TO_CATEGORY: ClassVar[t.StrPairSequence] = [
        ("staticmethod", "static"),
        ("classmethod", "class"),
    ]


__all__: list[str] = ["FlextInfraUtilitiesRopeMethodOrder"]
