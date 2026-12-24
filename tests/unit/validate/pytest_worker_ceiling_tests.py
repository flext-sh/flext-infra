"""Behavioral tests for the pytest worker ceiling.

One way configures it for every project: the fleet default
``parallel-workers`` (2), which a project changes only in its own
``config/tooling.yaml`` overlay. Expected budgets are bounded by the live
machine capacity, never by hardcoded counts.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT.
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra import config
from tests import tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


@flext_infra.FlextInfraTestRunner.nodes.mark.unit
class TestsFlextInfraPytestWorkerCeiling:
    """Public contract of the worker ceiling and its single overlay."""

    @staticmethod
    def test_fleet_default_is_two_workers() -> None:
        """The packaged tooling document declares the generic default."""
        tm.that(config.Infra.tooling.tools.pytest.parallel_workers, eq=2)

    @staticmethod
    def test_fleet_document_names_no_project() -> None:
        """No per-project override map exists in the fleet document."""
        payload = config.Infra.tooling.tools.pytest.model_dump(by_alias=True)
        tm.that("parallel-worker-overrides" in payload, eq=False)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "serialize", (False, True), ids=("budget", "serial")
    )
    def test_project_without_overlay_receives_the_default(
        cached_runner_project: Path,
        *,
        serialize: bool,
    ) -> None:
        """A project that declares nothing runs with the fleet default."""
        runner = u.Tests.PytestRunner.runner_for(cached_runner_project)
        policy = runner.pytest_policy()
        tm.that(policy.parallel_workers, eq=2)
        capacity = u.Infra.machine_worker_capacity(policy.parallel_worker_memory_gb)
        budget = runner.parallel_worker_budget(policy)
        tm.that(budget, eq=min(2, capacity))
        report = (
            cached_runner_project
            / config.Infra.codegen.make.testmon_cache.reports_directory
        )
        for command in (
            runner.build_command(report, serialize=serialize),
            runner.build_coverage_command(report, serialize=serialize),
        ):
            workers = command[command.index("-n") + 1]
            tm.that(workers, eq=str(budget) if budget > 1 and not serialize else "0")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("workers", (1, 3, 4))
    def test_project_overlay_declares_its_own_ceiling(
        cached_runner_project: Path,
        workers: int,
    ) -> None:
        """A project's tooling overlay sets its ceiling without flext naming it."""
        u.Tests.PytestRunner.declare_worker_ceiling(cached_runner_project, workers)
        runner = u.Tests.PytestRunner.runner_for(cached_runner_project)
        policy = runner.pytest_policy()
        tm.that(policy.parallel_workers, eq=workers)
        capacity = u.Infra.machine_worker_capacity(policy.parallel_worker_memory_gb)
        tm.that(runner.parallel_worker_budget(policy), eq=min(workers, capacity))
