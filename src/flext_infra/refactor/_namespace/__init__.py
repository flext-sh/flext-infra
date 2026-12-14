# AUTO-GENERATED FILE — Regenerate with: make check
"""Flext Infra.refactor. Namespace package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from flext_infra.refactor._namespace.enforcer_project import (
        FlextInfraRefactorNamespaceEnforcerProject,
    )


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "FlextInfraRefactorNamespaceEnforcerProject": ".enforcer_project",
}
__all__ = ("FlextInfraRefactorNamespaceEnforcerProject",)

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
