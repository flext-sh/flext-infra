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

from tests import FlextInfraPytestRunner, FlextInfraTestRunner, c, config, m, tm, u

pytestmark = FlextInfraTestRunner.nodes.mark.slow


@FlextInfraTestRunner.nodes.mark.unit
class TestsFlextInfraPytestWorkerCeiling:
    """Public contract of the worker ceiling and its single overlay."""

    @staticmethod
    def test_fleet_default_is_two_workers() -> None:
        """The packaged tooling document declares the generic default."""
        tm.that(config.Infra.tooling.tools.pytest.parallel_workers, eq=2)

    @staticmethod
    def test_exactly_one_form_is_required() -> None:
        """Both or neither form set is rejected."""
        with FlextInfraTestRunner.nodes.raises(ValueError, match="exactly one"):
            m.Infra.PytestWorkerCeiling.model_validate({})
        with FlextInfraTestRunner.nodes.raises(ValueError, match="exactly one"):
            m.Infra.PytestWorkerCeiling.model_validate({
                "workers": 4,
                "cpu_fraction": "1/4",
            })

    @staticmethod
    def test_cpu_fraction_shape_is_validated() -> None:
        """Non-fraction strings are rejected at validation."""
        with FlextInfraTestRunner.nodes.raises(ValueError, match="cpu_fraction"):
            m.Infra.PytestWorkerCeiling.model_validate({"cpu_fraction": "quarter"})

    @staticmethod
    def test_fraction_resolves_from_the_process_cpu_count() -> None:
        """A 1/4 ceiling resolves to max(1, cpus//4) of the process count."""
        ceiling = m.Infra.PytestWorkerCeiling.model_validate({"cpu_fraction": "1/4"})
        cpus = u.Infra.process_cpus()
        expected = max(1, cpus // 4)
        resolved = FlextInfraPytestRunner.resolve_worker_ceiling(ceiling, cpus)
        tm.that(resolved, eq=expected)
        tm.that(resolved, eq=max(1, resolved))

    @staticmethod
    def test_fraction_never_yields_zero_on_a_single_cpu_host() -> None:
        """A fraction of one CPU still resolves to one worker."""
        ceiling = m.Infra.PytestWorkerCeiling.model_validate({"cpu_fraction": "1/4"})
        resolved = FlextInfraPytestRunner.resolve_worker_ceiling(ceiling, 1)
        tm.that(resolved, eq=1)

    @staticmethod
    def test_absolute_workers_pass_through() -> None:
        """An absolute ceiling resolves to itself regardless of CPU count."""
        ceiling = m.Infra.PytestWorkerCeiling.model_validate({"workers": 3})
        resolved = FlextInfraPytestRunner.resolve_worker_ceiling(
            ceiling,
            u.Infra.process_cpus(),
        )
        tm.that(resolved, eq=3)

    @staticmethod
    def test_default_arrives_as_a_bare_int_and_passes_through() -> None:
        """The fleet-wide default (int) resolves unchanged."""
        resolved = FlextInfraPytestRunner.resolve_worker_ceiling(
            2,
            u.Infra.process_cpus(),
        )
        tm.that(resolved, eq=2)

    @staticmethod
    def test_declared_overrides_come_from_the_typed_ssot() -> None:
        """The tooling SSOT carries validated ceilings of either form."""
        overrides = config.Infra.tooling.tools.pytest.parallel_worker_overrides
        for declared in overrides.values():
            tm.that(
                (declared.workers is None) != (declared.cpu_fraction is None),
                eq=True,
            )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "declared_name",
        (None, *config.Infra.tooling.tools.pytest.parallel_worker_overrides),
    )
    @FlextInfraTestRunner.nodes.mark.parametrize(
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
    @FlextInfraTestRunner.nodes.mark.parametrize("workers", (1, 3))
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
