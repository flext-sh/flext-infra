"""Verify the global incremental run leaves slow items out of the fast tier.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from flext_infra import FlextInfraTestRunner
from tests import c, tm, u


class TestsFlextInfraPytestRunnerFastCi:
    """Operator order 2026-12-02: make tests runs the fast tests only."""

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("ci_context", "mode", "expected"),
        [
            (True, c.Infra.PytestExecutionMode.GLOBAL_INCREMENTAL, False),
            (False, c.Infra.PytestExecutionMode.GLOBAL_INCREMENTAL, False),
            (True, c.Infra.PytestExecutionMode.FULL, True),
            (False, c.Infra.PytestExecutionMode.FULL, True),
            (True, c.Infra.PytestExecutionMode.COVERAGE, True),
            (True, c.Infra.PytestExecutionMode.INCREMENTAL, False),
        ],
    )
    def test_slow_items_are_carried_except_by_the_fast_tier(
        cached_runner_project: Path,
        *,
        ci_context: bool,
        mode: c.Infra.PytestExecutionMode,
        expected: bool,
    ) -> None:
        """The global incremental run drops slow items with or without CI."""
        runner = u.Tests.PytestRunner.runner_for(
            cached_runner_project, ci_context=ci_context
        )
        tm.that(runner.carries_slow_items(mode), eq=expected)
