# AUTO-GENERATED FILE — Regenerate with: make check
"""Flext Infra.codemod.loop package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from flext_infra.codemod.loop.accessor_rename import (
        FlextInfraCodemodLoopPhaseAccessorRename,
    )
    from flext_infra.codemod.loop.census_inline import (
        FlextInfraCodemodLoopPhaseCensusInline,
    )
    from flext_infra.codemod.loop.cli_runtime_migration import (
        FlextInfraCodemodLoopPhaseCliRuntimeMigration,
    )
    from flext_infra.codemod.loop.domain_modules import (
        FlextInfraCodemodLoopPhaseDomainModules,
    )
    from flext_infra.codemod.loop.duplicate_apply import (
        FlextInfraCodemodLoopPhaseDuplicateApply,
    )
    from flext_infra.codemod.loop.facade_components import (
        FlextInfraCodemodLoopPhaseFacadeComponents,
    )
    from flext_infra.codemod.loop.import_normalization import (
        FlextInfraCodemodLoopPhaseImportNormalization,
    )


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "FlextInfraCodemodLoopPhaseAccessorRename": ".accessor_rename",
    "FlextInfraCodemodLoopPhaseCensusInline": ".census_inline",
    "FlextInfraCodemodLoopPhaseCliRuntimeMigration": ".cli_runtime_migration",
    "FlextInfraCodemodLoopPhaseDomainModules": ".domain_modules",
    "FlextInfraCodemodLoopPhaseDuplicateApply": ".duplicate_apply",
    "FlextInfraCodemodLoopPhaseFacadeComponents": ".facade_components",
    "FlextInfraCodemodLoopPhaseImportNormalization": ".import_normalization",
}
__all__ = (
    "FlextInfraCodemodLoopPhaseAccessorRename",
    "FlextInfraCodemodLoopPhaseCensusInline",
    "FlextInfraCodemodLoopPhaseCliRuntimeMigration",
    "FlextInfraCodemodLoopPhaseDomainModules",
    "FlextInfraCodemodLoopPhaseDuplicateApply",
    "FlextInfraCodemodLoopPhaseFacadeComponents",
    "FlextInfraCodemodLoopPhaseImportNormalization",
)

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
