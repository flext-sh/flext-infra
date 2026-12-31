"""Type declarations for api.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from flext_infra import p


class FlextInfraTypesApi:
    """Canonical type declarations for api."""

    type WorkspaceTestAdmission = Callable[
        [tuple[p.Infra.PytestConfig, ...], Callable[[], p.Result[int]]],
        p.Result[int],
    ]


__all__: list[str] = ["FlextInfraTypesApi"]
