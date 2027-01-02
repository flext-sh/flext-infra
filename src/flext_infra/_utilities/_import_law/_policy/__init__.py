# AUTO-GENERATED FILE — Regenerate with: make check
"""Flext Infra. Utilities. Import Law. Policy package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from flext_infra._utilities._import_law._policy.namespace import (
        FlextInfraUtilitiesImportLawPolicyNamespace,
    )
    from flext_infra._utilities._import_law._policy.publication import (
        FlextInfraUtilitiesImportLawPolicyPublication,
    )
    from flext_infra._utilities._import_law._policy.upstream import (
        FlextInfraUtilitiesImportLawPolicyUpstream,
    )


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "FlextInfraUtilitiesImportLawPolicyNamespace": ".namespace",
    "FlextInfraUtilitiesImportLawPolicyPublication": ".publication",
    "FlextInfraUtilitiesImportLawPolicyUpstream": ".upstream",
}
__all__ = (
    "FlextInfraUtilitiesImportLawPolicyNamespace",
    "FlextInfraUtilitiesImportLawPolicyPublication",
    "FlextInfraUtilitiesImportLawPolicyUpstream",
)

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
