"""Extracted facade class for codemod.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from flext_infra._utilities._codemod import (
    FlextInfraUtilitiesCodemodRules,
    FlextInfraUtilitiesCodemodScopes,
)


class FlextInfraUtilitiesCodemod(
    FlextInfraUtilitiesCodemodRules,
    FlextInfraUtilitiesCodemodScopes,
):
    """Facade for codemod."""


__all__: list[str] = ["FlextInfraUtilitiesCodemod"]
