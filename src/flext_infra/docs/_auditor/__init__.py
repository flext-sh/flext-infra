# AUTO-GENERATED FILE — Regenerate with: make check
"""Flext Infra.docs. Auditor package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from flext_infra.docs._auditor.checks import FlextInfraDocsAuditorChecks
    from flext_infra.docs._auditor.report import FlextInfraDocsAuditorReport


_LAZY_IMPORTS = {
    "FlextInfraDocsAuditorChecks": ".checks",
    "FlextInfraDocsAuditorReport": ".report",
}
__all__ = tuple(_LAZY_IMPORTS)

install_lazy_exports(
    __name__,
    globals(),
    _LAZY_IMPORTS,
    public_exports=__all__,
)
