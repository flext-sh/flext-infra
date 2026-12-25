# AUTO-GENERATED FILE — Regenerate with: make check
"""Tests.unit.codemod package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from tests.unit.codemod.class_nesting_owner_support import (
        TestsFlextInfraClassNestingSupport,
    )
    from tests.unit.codemod.declaration_relocation_support import (
        TestsFlextInfraDeclarationRelocationSupport,
    )
    from tests.unit.codemod.test_codemod_import_cycle_source_scan import (
        TestsFlextInfraCodemodImportCycleSourceScan,
    )
    from tests.unit.codemod.test_domain_modules import TestsFlextInfraDomainModules
    from tests.unit.codemod.test_import_forms import TestsFlextInfraCodemodImportForms
    from tests.unit.codemod.test_mod_selection_preflight import (
        TestsFlextInfraModSelectionPreflight,
    )
    from tests.unit.codemod.test_promoted_header_migration import (
        TestsFlextInfraPromotedHeaderMigration,
    )
    from tests.unit.codemod.test_service_isolation import (
        TestsFlextInfraCodemodServiceIsolation,
    )


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "TestsFlextInfraClassNestingSupport": ".class_nesting_owner_support",
    "TestsFlextInfraCodemodImportCycleSourceScan": (
        ".test_codemod_import_cycle_source_scan"
    ),
    "TestsFlextInfraCodemodImportForms": ".test_import_forms",
    "TestsFlextInfraCodemodServiceIsolation": ".test_service_isolation",
    "TestsFlextInfraDeclarationRelocationSupport": ".declaration_relocation_support",
    "TestsFlextInfraDomainModules": ".test_domain_modules",
    "TestsFlextInfraModSelectionPreflight": ".test_mod_selection_preflight",
    "TestsFlextInfraPromotedHeaderMigration": ".test_promoted_header_migration",
}
__all__ = (
    "TestsFlextInfraClassNestingSupport",
    "TestsFlextInfraCodemodImportCycleSourceScan",
    "TestsFlextInfraCodemodImportForms",
    "TestsFlextInfraCodemodServiceIsolation",
    "TestsFlextInfraDeclarationRelocationSupport",
    "TestsFlextInfraDomainModules",
    "TestsFlextInfraModSelectionPreflight",
    "TestsFlextInfraPromotedHeaderMigration",
)

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
