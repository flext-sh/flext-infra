# AUTO-GENERATED FILE — Regenerate with: make check
"""Tests.unit.validate package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from tests.unit.validate.pytest_runner_report_destination_tests import (
        TestsFlextInfraPytestRunnerReportDestination,
    )


__all__: tuple[str, ...] = ("TestsFlextInfraPytestRunnerReportDestination",)

install_lazy_exports(
    __name__,
    globals(),
    {
        "TestsFlextInfraPytestRunnerReportDestination": (
            ".pytest_runner_report_destination_tests"
        ),
    },
    public_exports=__all__,
)
