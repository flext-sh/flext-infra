# AUTO-GENERATED FILE — Regenerate with: make check
"""Flext Infra.validate. Pytest package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from flext_infra.validate._pytest.diag_xml import FlextInfraValidatePytestDiagXml


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "FlextInfraValidatePytestDiagXml": ".diag_xml",
}
__all__ = ("FlextInfraValidatePytestDiagXml",)

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
