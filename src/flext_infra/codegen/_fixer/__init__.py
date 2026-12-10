# AUTO-GENERATED FILE — Regenerate with: make check
"""Flext Infra.codegen. Fixer package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from flext_infra.codegen._fixer.passes import FlextInfraCodegenFixerPasses
    from flext_infra.codegen._fixer.results import FlextInfraCodegenFixerResults
    from flext_infra.codegen._fixer.workspace import FlextInfraCodegenFixerWorkspace


_LAZY_IMPORTS = {
    "FlextInfraCodegenFixerPasses": ".passes",
    "FlextInfraCodegenFixerResults": ".results",
    "FlextInfraCodegenFixerWorkspace": ".workspace",
}
__all__ = tuple(_LAZY_IMPORTS)

install_lazy_exports(
    __name__,
    globals(),
    _LAZY_IMPORTS,
    public_exports=__all__,
)
