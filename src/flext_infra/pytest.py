"""Extracted facade class for pytest.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from flext_infra._pytest import (
    FlextInfraPytestClock,
    FlextInfraPytestEntry,
    FlextInfraPytestProfileChild,
)


class FlextInfraFlextInfraPytest(
    FlextInfraPytestClock,
    FlextInfraPytestEntry,
    FlextInfraPytestProfileChild,
):
    """Facade for pytest."""


__all__: list[str] = ["FlextInfraFlextInfraPytest"]
