"""Compose source-owned facade capabilities without a second Python engine.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from flext_infra._utilities import (
    FlextInfraUtilitiesCodegenNamespace,
    FlextInfraUtilitiesFacadeComponents,
    FlextInfraUtilitiesWorkspaceSnapshot,
)


class FlextInfraUtilitiesCodegenFacades(
    FlextInfraUtilitiesFacadeComponents,
    FlextInfraUtilitiesCodegenNamespace,
    FlextInfraUtilitiesWorkspaceSnapshot,
):
    """Expose native publication and projection owners through the same MRO."""


__all__: list[str] = ["FlextInfraUtilitiesCodegenFacades"]
