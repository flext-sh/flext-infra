# AUTO-GENERATED FILE — Regenerate with: make check
"""Tests.unit.refactor package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from tests.unit.refactor.test_generated_call_imports import (
        TestsFlextInfraGeneratedCallImports,
    )
    from tests.unit.refactor.test_infra_refactor_import_normalization_order import (
        TestsFlextInfraRefactorImportNormalizationOrder,
    )
    from tests.unit.refactor.test_module_move_consumers import (
        TestsFlextInfraRefactorModuleMoveConsumers,
    )


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "TestsFlextInfraGeneratedCallImports": ".test_generated_call_imports",
    "TestsFlextInfraRefactorImportNormalizationOrder": (
        ".test_infra_refactor_import_normalization_order"
    ),
    "TestsFlextInfraRefactorModuleMoveConsumers": ".test_module_move_consumers",
}
__all__ = (
    "TestsFlextInfraGeneratedCallImports",
    "TestsFlextInfraRefactorImportNormalizationOrder",
    "TestsFlextInfraRefactorModuleMoveConsumers",
)

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
