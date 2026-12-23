# AUTO-GENERATED FILE — Regenerate with: make check
"""Flext Infra.codemod.loop package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from flext_infra.codemod.loop.phase_accessor_rename import (
        FlextInfraCodemodLoopPhaseAccessorRename,
    )
    from flext_infra.codemod.loop.phase_census_inline import (
        FlextInfraCodemodLoopPhaseCensusInline,
    )
    from flext_infra.codemod.loop.phase_cli_runtime_migration import (
        FlextInfraCodemodLoopPhaseCliRuntimeMigration,
    )
    from flext_infra.codemod.loop.phase_duplicate_apply import (
        FlextInfraCodemodLoopPhaseDuplicateApply,
    )
    from flext_infra.codemod.loop.phase_facade_components import (
        FlextInfraCodemodLoopPhaseFacadeComponents,
    )
    from flext_infra.codemod.loop.phase_import_normalization import (
        FlextInfraCodemodLoopPhaseImportNormalization,
    )
    from flext_infra.codemod.loop.phase_production_usage import (
        FlextInfraCodemodLoopPhaseProductionUsage,
    )


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "FlextInfraCodemodLoopPhaseAccessorRename": ".phase_accessor_rename",
    "FlextInfraCodemodLoopPhaseCensusInline": ".phase_census_inline",
    "FlextInfraCodemodLoopPhaseCliRuntimeMigration": ".phase_cli_runtime_migration",
    "FlextInfraCodemodLoopPhaseDuplicateApply": ".phase_duplicate_apply",
    "FlextInfraCodemodLoopPhaseFacadeComponents": ".phase_facade_components",
    "FlextInfraCodemodLoopPhaseImportNormalization": ".phase_import_normalization",
    "FlextInfraCodemodLoopPhaseProductionUsage": ".phase_production_usage",
}
__all__ = (
    "FlextInfraCodemodLoopPhaseAccessorRename",
    "FlextInfraCodemodLoopPhaseCensusInline",
    "FlextInfraCodemodLoopPhaseCliRuntimeMigration",
    "FlextInfraCodemodLoopPhaseDuplicateApply",
    "FlextInfraCodemodLoopPhaseFacadeComponents",
    "FlextInfraCodemodLoopPhaseImportNormalization",
    "FlextInfraCodemodLoopPhaseProductionUsage",
)

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
