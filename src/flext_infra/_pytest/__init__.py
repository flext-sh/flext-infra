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
    from flext_infra._pytest.collection import FlextInfraUtilitiesPytestCollection
    from flext_infra._pytest.config_dependencies import (
        FlextInfraUtilitiesPytestConfigDependencies,
    )
    from flext_infra._pytest.entry import FlextInfraPytestEntry
    from flext_infra._pytest.plugin import FlextInfraUtilitiesPytestPlugin
    from flext_infra._pytest.profile_child import FlextInfraPytestProfileChild
    from flext_infra._pytest.suite_stop import FlextInfraUtilitiesPytestSuiteStop


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "FlextInfraPytestClock": ".clock",
    "FlextInfraPytestEntry": ".entry",
    "FlextInfraPytestProfileChild": ".profile_child",
    "FlextInfraUtilitiesPytestCollection": ".collection",
    "FlextInfraUtilitiesPytestConfigDependencies": ".config_dependencies",
    "FlextInfraUtilitiesPytestPlugin": ".plugin",
    "FlextInfraUtilitiesPytestSuiteStop": ".suite_stop",
}
__all__ = (
    "FlextInfraPytestClock",
    "FlextInfraPytestEntry",
    "FlextInfraPytestProfileChild",
    "FlextInfraUtilitiesPytestCollection",
    "FlextInfraUtilitiesPytestConfigDependencies",
    "FlextInfraUtilitiesPytestPlugin",
    "FlextInfraUtilitiesPytestSuiteStop",
)

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
