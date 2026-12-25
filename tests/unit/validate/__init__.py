# AUTO-GENERATED FILE — Regenerate with: make check
"""Tests.unit.validate package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from tests.unit.validate.fresh_import_budget_tests import (
        TestsFlextInfraFreshImportBudget,
    )
    from tests.unit.validate.pytest_runner_report_destination_tests import (
        TestsFlextInfraPytestRunnerReportDestination,
    )


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "TestsFlextInfraFreshImportBudget": ".fresh_import_budget_tests",
    "TestsFlextInfraPytestRunnerReportDestination": (
        ".pytest_runner_report_destination_tests"
    ),
}
__all__ = (
    "TestsFlextInfraFreshImportBudget",
    "TestsFlextInfraPytestRunnerReportDestination",
)

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
