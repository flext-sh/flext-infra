# AUTO-GENERATED FILE — Regenerate with: make check
"""Flext Infra.refactor. Project package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from flext_infra.refactor._project.classifier_deps import (
        FlextInfraRefactorProjectClassifierDeps,
    )
    from flext_infra.refactor._project.classifier_family import (
        FlextInfraRefactorProjectClassifierFamily,
    )


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "FlextInfraRefactorProjectClassifierDeps": ".classifier_deps",
    "FlextInfraRefactorProjectClassifierFamily": ".classifier_family",
}
__all__ = (
    "FlextInfraRefactorProjectClassifierDeps",
    "FlextInfraRefactorProjectClassifierFamily",
)

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
