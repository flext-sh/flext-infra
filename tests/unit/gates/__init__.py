# AUTO-GENERATED FILE — Regenerate with: make check
"""Tests.unit.gates package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from tests.unit.gates.test_gate_turn import TestsFlextInfraGateTurn
    from tests.unit.gates.test_wrap_structured_blocks import (
        TestsFlextInfraWrapStructuredBlocks,
        TestsFlextInfraWrapTrailingComment,
    )


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "TestsFlextInfraGateTurn": ".test_gate_turn",
    "TestsFlextInfraWrapStructuredBlocks": ".test_wrap_structured_blocks",
    "TestsFlextInfraWrapTrailingComment": ".test_wrap_structured_blocks",
}
__all__ = (
    "TestsFlextInfraGateTurn",
    "TestsFlextInfraWrapStructuredBlocks",
    "TestsFlextInfraWrapTrailingComment",
)

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
