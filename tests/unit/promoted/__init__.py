# AUTO-GENERATED FILE — Regenerate with: make check
"""Tests.unit.promoted package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from tests.unit.promoted.test_command_header import (
        TestsFlextInfraPromotedCommandHeader,
    )
    from tests.unit.promoted.test_command_stem import TestsFlextInfraPromotedCommandStem


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "TestsFlextInfraPromotedCommandHeader": ".test_command_header",
    "TestsFlextInfraPromotedCommandStem": ".test_command_stem",
}
__all__ = ("TestsFlextInfraPromotedCommandHeader", "TestsFlextInfraPromotedCommandStem")

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
