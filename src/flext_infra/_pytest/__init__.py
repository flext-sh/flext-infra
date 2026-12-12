# AUTO-GENERATED FILE — Regenerate with: make check
"""Flext Infra. Pytest package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from flext_infra._pytest.clock import FlextInfraPytestClock
    from flext_infra._pytest.collection import FlextInfraPytestCollection
    from flext_infra._pytest.entry import FlextInfraPytestEntry
    from flext_infra._pytest.profile_child import FlextInfraPytestProfileChild


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "FlextInfraPytestClock": ".clock",
    "FlextInfraPytestCollection": ".collection",
    "FlextInfraPytestEntry": ".entry",
    "FlextInfraPytestProfileChild": ".profile_child",
}
__all__ = (
    "FlextInfraPytestClock",
    "FlextInfraPytestCollection",
    "FlextInfraPytestEntry",
    "FlextInfraPytestProfileChild",
)

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
