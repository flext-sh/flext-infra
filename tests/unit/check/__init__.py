# AUTO-GENERATED FILE — Regenerate with: make check
"""Tests.unit.check package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from tests.unit.check.test_mutation_leases import TestsFlextInfraMutationLeases


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "TestsFlextInfraMutationLeases": ".test_mutation_leases",
}
__all__ = ("TestsFlextInfraMutationLeases",)

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
