# AUTO-GENERATED FILE — Regenerate with: make check
"""Flext Infra. Utilities. Codemod package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from flext_infra._utilities._codemod.import_form_rules import (
        FlextInfraUtilitiesCodemodImportFormRules,
    )
    from flext_infra._utilities._codemod.import_law_rules import (
        FlextInfraUtilitiesCodemodImportLawRules,
    )
    from flext_infra._utilities._codemod.native_package_utilities import (
        FlextInfraUtilitiesCodemodNativePackage,
    )
    from flext_infra._utilities._codemod.project import (
        FlextInfraUtilitiesCodemodProject,
    )
    from flext_infra._utilities._codemod.rules_distributions import (
        FlextInfraUtilitiesCodemodRulesDistributions,
    )
    from flext_infra._utilities._codemod.type_set_rules import (
        FlextInfraUtilitiesCodemodTypeSetRules,
    )


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "FlextInfraUtilitiesCodemodImportFormRules": ".import_form_rules",
    "FlextInfraUtilitiesCodemodImportLawRules": ".import_law_rules",
    "FlextInfraUtilitiesCodemodNativePackage": ".native_package_utilities",
    "FlextInfraUtilitiesCodemodProject": ".project",
    "FlextInfraUtilitiesCodemodRulesDistributions": ".rules_distributions",
    "FlextInfraUtilitiesCodemodTypeSetRules": ".type_set_rules",
}
__all__ = (
    "FlextInfraUtilitiesCodemodImportFormRules",
    "FlextInfraUtilitiesCodemodImportLawRules",
    "FlextInfraUtilitiesCodemodNativePackage",
    "FlextInfraUtilitiesCodemodProject",
    "FlextInfraUtilitiesCodemodRulesDistributions",
    "FlextInfraUtilitiesCodemodTypeSetRules",
)

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
