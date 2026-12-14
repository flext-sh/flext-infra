# AUTO-GENERATED FILE — Regenerate with: make check
"""Flext Infra.refactor. Census package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from flext_infra.refactor._census.collect import FlextInfraRefactorCensusCollect
    from flext_infra.refactor._census.collect_helpers import (
        FlextInfraRefactorCensusCollectHelpers,
    )
    from flext_infra.refactor._census.filters import FlextInfraRefactorCensusFilters
    from flext_infra.refactor._census.objects import FlextInfraRefactorCensusObjects
    from flext_infra.refactor._census.project import FlextInfraRefactorCensusProject
    from flext_infra.refactor._census.removal import FlextInfraRefactorCensusRemoval
    from flext_infra.refactor._census.render import FlextInfraRefactorCensusRender


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "FlextInfraRefactorCensusCollect": ".collect",
    "FlextInfraRefactorCensusCollectHelpers": ".collect_helpers",
    "FlextInfraRefactorCensusFilters": ".filters",
    "FlextInfraRefactorCensusObjects": ".objects",
    "FlextInfraRefactorCensusProject": ".project",
    "FlextInfraRefactorCensusRemoval": ".removal",
    "FlextInfraRefactorCensusRender": ".render",
}
__all__ = (
    "FlextInfraRefactorCensusCollect",
    "FlextInfraRefactorCensusCollectHelpers",
    "FlextInfraRefactorCensusFilters",
    "FlextInfraRefactorCensusObjects",
    "FlextInfraRefactorCensusProject",
    "FlextInfraRefactorCensusRemoval",
    "FlextInfraRefactorCensusRender",
)

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
