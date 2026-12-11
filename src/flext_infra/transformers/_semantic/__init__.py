# AUTO-GENERATED FILE — Regenerate with: make check
"""Flext Infra.transformers. Semantic package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from flext_infra.transformers._semantic.publication import (
        FlextInfraTransformersSemanticPublication,
    )


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "FlextInfraTransformersSemanticPublication": ".publication",
}
__all__ = ("FlextInfraTransformersSemanticPublication",)

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
