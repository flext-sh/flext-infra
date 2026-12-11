# AUTO-GENERATED FILE — Regenerate with: make check
"""Tests.refactor package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from tests.refactor.test_rope_stubs import TestsFlextInfraRefactorRopeStubs


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "TestsFlextInfraRefactorRopeStubs": ".test_rope_stubs",
}
__all__ = ("TestsFlextInfraRefactorRopeStubs",)

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
