# AUTO-GENERATED FILE — Regenerate with: make check
"""Tests.unit.deps package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from tests.unit.deps.test_diagnostic_path_exceptions import (
        TestsFlextInfraDepsDiagnosticPathExceptions,
    )


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "TestsFlextInfraDepsDiagnosticPathExceptions": ".test_diagnostic_path_exceptions",
}
__all__ = ("TestsFlextInfraDepsDiagnosticPathExceptions",)

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
