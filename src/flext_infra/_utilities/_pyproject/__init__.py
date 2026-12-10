# AUTO-GENERATED FILE — Regenerate with: make check
"""Flext Infra. Utilities. Pyproject package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from flext_infra._utilities._pyproject.base import (
        FlextInfraUtilitiesPyprojectConformBase,
    )
    from flext_infra._utilities._pyproject.conform import (
        FlextInfraUtilitiesPyprojectConform,
    )
    from flext_infra._utilities._pyproject.document import (
        FlextInfraUtilitiesPyprojectDocument,
    )
    from flext_infra._utilities._pyproject.overlay import (
        FlextInfraUtilitiesPyprojectOverlay,
    )
    from flext_infra._utilities._pyproject.requirements import (
        FlextInfraUtilitiesPyprojectRequirements,
    )
    from flext_infra._utilities._pyproject.toml_phases import (
        FlextInfraUtilitiesPyprojectTomlPhases,
    )
    from flext_infra._utilities._pyproject.uv_sources import (
        FlextInfraUtilitiesPyprojectUvSources,
    )


_LAZY_IMPORTS = {
    "FlextInfraUtilitiesPyprojectConform": ".conform",
    "FlextInfraUtilitiesPyprojectConformBase": ".base",
    "FlextInfraUtilitiesPyprojectDocument": ".document",
    "FlextInfraUtilitiesPyprojectOverlay": ".overlay",
    "FlextInfraUtilitiesPyprojectRequirements": ".requirements",
    "FlextInfraUtilitiesPyprojectTomlPhases": ".toml_phases",
    "FlextInfraUtilitiesPyprojectUvSources": ".uv_sources",
}
__all__ = tuple(_LAZY_IMPORTS)

install_lazy_exports(
    __name__,
    globals(),
    _LAZY_IMPORTS,
    public_exports=__all__,
)
