# AUTO-GENERATED FILE — Regenerate with: make check
"""Flext Infra.refactor package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from flext_infra.refactor.accessor import FlextInfraRefactorAccessor
    from flext_infra.refactor.accessor_migration import (
        FlextInfraAccessorMigrationOrchestrator,
    )
    from flext_infra.refactor.census import FlextInfraRefactorCensus
    from flext_infra.refactor.project import FlextInfraRefactorProject
    from flext_infra.refactor.project_classifier import FlextInfraProjectClassifier
    from flext_infra.refactor.wrapper import FlextInfraRefactorWrapper
    from flext_infra.refactor.wrapper_root_namespace import (
        FlextInfraWrapperRootNamespaceRefactor,
    )


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "FlextInfraAccessorMigrationOrchestrator": ".accessor_migration",
    "FlextInfraProjectClassifier": ".project_classifier",
    "FlextInfraRefactorAccessor": ".accessor",
    "FlextInfraRefactorCensus": ".census",
    "FlextInfraRefactorProject": ".project",
    "FlextInfraRefactorWrapper": ".wrapper",
    "FlextInfraWrapperRootNamespaceRefactor": ".wrapper_root_namespace",
}
__all__ = (
    "FlextInfraAccessorMigrationOrchestrator",
    "FlextInfraProjectClassifier",
    "FlextInfraRefactorAccessor",
    "FlextInfraRefactorCensus",
    "FlextInfraRefactorProject",
    "FlextInfraRefactorWrapper",
    "FlextInfraWrapperRootNamespaceRefactor",
)

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
