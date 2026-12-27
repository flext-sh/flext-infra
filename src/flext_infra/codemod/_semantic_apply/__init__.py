# AUTO-GENERATED FILE — Regenerate with: make check
"""Flext Infra.codemod. Semantic Apply package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from flext_infra.codemod._semantic_apply.roots import (
        FlextInfraCodemodSemanticApplyRoots,
    )


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "FlextInfraCodemodSemanticApplyRoots": ".roots",
}
__all__ = ("FlextInfraCodemodSemanticApplyRoots",)

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
