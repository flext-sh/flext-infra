# AUTO-GENERATED FILE — Regenerate with: make check
"""Tests.unit.codegen. Utility Facade Projection package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from tests.unit.codegen._utility_facade_projection.behavior import (
        UtilityFacadeBehavior,
    )
    from tests.unit.codegen._utility_facade_projection.owner_publication import (
        UtilityFacadeOwnerPublication,
    )
    from tests.unit.codegen._utility_facade_projection.planning import (
        UtilityFacadePlanning,
    )
    from tests.unit.codegen._utility_facade_projection.publication import (
        UtilityFacadePublication,
    )


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "UtilityFacadeBehavior": ".behavior",
    "UtilityFacadeOwnerPublication": ".owner_publication",
    "UtilityFacadePlanning": ".planning",
    "UtilityFacadePublication": ".publication",
}
__all__ = (
    "UtilityFacadeBehavior",
    "UtilityFacadeOwnerPublication",
    "UtilityFacadePlanning",
    "UtilityFacadePublication",
)

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
