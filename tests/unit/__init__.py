# AUTO-GENERATED FILE — Regenerate with: make check
"""Tests.unit package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from tests.unit.pyproject_conform_topology_support import (
        TestsFlextInfraPyprojectConformTopologySupport,
    )
    from tests.unit.test_derivation_cache import TestsFlextInfraDerivationCache
    from tests.unit.test_infra_settings_config import TestsFlextInfraSettingsConfig
    from tests.unit.test_pytest_markdown_models import (
        TestsFlextInfraModelsPytestMarkdown,
    )


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "TestsFlextInfraDerivationCache": ".test_derivation_cache",
    "TestsFlextInfraModelsPytestMarkdown": ".test_pytest_markdown_models",
    "TestsFlextInfraPyprojectConformTopologySupport": (
        ".pyproject_conform_topology_support"
    ),
    "TestsFlextInfraSettingsConfig": ".test_infra_settings_config",
}
__all__ = (
    "TestsFlextInfraDerivationCache",
    "TestsFlextInfraModelsPytestMarkdown",
    "TestsFlextInfraPyprojectConformTopologySupport",
    "TestsFlextInfraSettingsConfig",
)

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
