"""Execution budget: one declared cap sizes every worker pool (operator 2026-12-10).

Every expectation derives from the declared ``execution_budget`` block; the
cases prove the pool-width owner, the explicit nested share and the refusal of
a pytest worker ceiling above the cap.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import threading
import time
from pathlib import Path

from tests import FlextInfraConfig, FlextInfraTestRunner, e, tm, u


class TestsFlextInfraExecutionBudget:
    """Prove the declared budget, the pool-width owner and the worker validator."""

    _REQUESTS = (1, 2, 4, 64)

    @staticmethod
    def test_declared_budget_is_valid() -> None:
        """The packaged block carries positive limits and an absolute pressure root."""
        budget = FlextInfraConfig.fetch_global().Infra.execution_budget
        tm.that(budget.memory_gib, gt=0)
        tm.that(budget.max_parallel, gt=0)
        tm.that(budget.cpu_pressure_ceiling, gt=0)
        tm.that(budget.io_pressure_ceiling, gt=0)
        tm.that(Path(budget.kernel_pressure_root).is_absolute(), eq=True)

    @staticmethod
    def test_a_relative_pressure_root_is_refused() -> None:
        """The kernel pressure root is validated as an absolute path."""
        infra = FlextInfraConfig.fetch_global().Infra
        payload = infra.model_dump(by_alias=True, exclude_computed_fields=True)
        payload["execution_budget"]["kernel_pressure_root"] = "pressure"
        with FlextInfraTestRunner.nodes.raises(
            e.PydanticValidationError, match="absolute"
        ):
            type(infra).model_validate(payload)

    @classmethod
    def test_pool_width_never_exceeds_the_budget(cls) -> None:
        """Any request is capped by max_parallel and at least one."""
        cap = FlextInfraConfig.fetch_global().Infra.execution_budget.max_parallel
        for requested in cls._REQUESTS:
            width = u.Infra.pool_width(requested)
            tm.that(width, gte=1)
            tm.that(width, lte=min(requested, cap, u.Infra.process_cpus()))

    @staticmethod
    def test_pool_width_never_exceeds_its_items() -> None:
        """A pool never has more workers than jobs."""
        tm.that(u.Infra.pool_width(64, items=1), eq=1)
        tm.that(u.Infra.pool_width(64, items=0), eq=1)

    @staticmethod
    def test_per_worker_memory_bounds_the_width() -> None:
        """Workers that each need the whole budget memory run one at a time."""
        memory = FlextInfraConfig.fetch_global().Infra.execution_budget.memory_gib
        tm.that(u.Infra.pool_width(64, per_worker_gib=memory), eq=1)

    @staticmethod
    def test_a_worker_share_times_the_pool_width_stays_in_the_total() -> None:
        """Inside a pool a nested request is bounded by the share the pool left."""
        total = min(
            FlextInfraConfig.fetch_global().Infra.execution_budget.max_parallel,
            u.Infra.process_cpus(),
        )
        width = u.Infra.pool_width(2, items=2)
        share = u.Infra.bounded_pool_share(2, items=2)
        with u.Infra.bounded_pool(2, items=2):
            inner = u.Infra.pool_width(64, remaining=share)
            tm.that(inner, gte=1)
            tm.that(width * inner, lte=total)
            tm.that(share, eq=u.Infra.worker_share(width))

    @staticmethod
    def test_worker_share_is_bounded_by_the_process_cpus() -> None:
        """A remaining width above the process CPUs never inflates the share."""
        cpus = u.Infra.process_cpus()
        tm.that(u.Infra.worker_share(1, remaining=cpus * 8), eq=cpus)
        tm.that(u.Infra.worker_share(cpus * 8), eq=1)

    @staticmethod
    def test_nested_pools_never_run_more_threads_than_the_total() -> None:
        """Outer workers times inner pools run at most min(max_parallel, CPUs)."""
        total = min(
            FlextInfraConfig.fetch_global().Infra.execution_budget.max_parallel,
            u.Infra.process_cpus(),
        )
        lock = threading.Lock()
        running = 0
        peak = 0

        def leaf() -> None:
            nonlocal running, peak
            with lock:
                running += 1
                peak = max(peak, running)
            time.sleep(0.05)
            with lock:
                running -= 1

        def stage(remaining: int) -> None:
            with u.Infra.bounded_pool(64, remaining=remaining) as inner:
                for future in [inner.submit(leaf) for _ in range(total * 3)]:
                    future.result()

        outer_share = u.Infra.bounded_pool_share(64, items=2)
        with u.Infra.bounded_pool(64, items=2) as outer:
            for future in [outer.submit(stage, outer_share) for _ in range(2)]:
                future.result()
        tm.that(peak, lte=total)

    @staticmethod
    def test_bounded_pool_runs_no_more_than_its_width() -> None:
        """The pool every caller builds never runs wider than ``pool_width``."""
        width = u.Infra.pool_width(64)
        lock = threading.Lock()
        running = 0
        peak = 0

        def job() -> None:
            nonlocal running, peak
            with lock:
                running += 1
                peak = max(peak, running)
            time.sleep(0.05)
            with lock:
                running -= 1

        with u.Infra.bounded_pool(64) as pool:
            for future in [pool.submit(job) for _ in range(width * 3)]:
                future.result()
        tm.that(peak, lte=width)

    @staticmethod
    def test_pytest_workers_above_the_budget_are_refused() -> None:
        """The worker ceiling stays under the execution budget cap."""
        infra = FlextInfraConfig.fetch_global().Infra
        cap = infra.execution_budget.max_parallel
        payload = infra.model_dump(by_alias=True, exclude_computed_fields=True)
        pytest_payload = payload["tooling"]["tools"]["pytest"]
        tm.that(pytest_payload["parallel-workers"], lte=cap)
        type(infra).model_validate(payload)
        pytest_payload["parallel-workers"] = cap + 1
        with FlextInfraTestRunner.nodes.raises(
            e.PydanticValidationError, match="max_parallel"
        ):
            type(infra).model_validate(payload)

    @staticmethod
    def test_make_admission_workers_above_the_budget_are_refused() -> None:
        """The default and each verb override of make.admission stay under the cap."""
        infra = FlextInfraConfig.fetch_global().Infra
        cap = infra.execution_budget.max_parallel
        payload = infra.model_dump(by_alias=True, exclude_computed_fields=True)
        admission = payload["codegen"]["make"]["admission"]
        tm.that(admission["max_processes"], lte=cap)
        verb = infra.codegen.make.verbs[0].name
        admission["overrides"][verb] = {"max_processes": cap + 1}
        with FlextInfraTestRunner.nodes.raises(
            e.PydanticValidationError, match="max_parallel"
        ):
            type(infra).model_validate(payload)
        del admission["overrides"][verb]
        admission["max_processes"] = cap + 1
        with FlextInfraTestRunner.nodes.raises(
            e.PydanticValidationError, match="max_parallel"
        ):
            type(infra).model_validate(payload)

    @staticmethod
    def test_suite_verbs_get_the_agent_run_cpus_and_never_more() -> None:
        """A suite run holds the budget's CPUs (2), every other verb one, none above."""
        infra = FlextInfraConfig.fetch_global().Infra
        admission = infra.codegen.make.admission
        cpus = infra.execution_budget.cpu_count
        limits = admission.verb_limits
        for verb in ("tests", "tests-full", "tests-harness"):
            tm.that(limits[verb].max_processes, eq=cpus)
        tm.that(admission.max_processes, eq=1)
        suite = {"tests", "tests-full", "tests-harness"}
        for verb, limit in limits.items():
            if verb not in suite:
                tm.that(limit.max_processes, eq=1)
        tm.that(max(item.max_processes for item in limits.values()), lte=cpus)

    @staticmethod
    def test_a_suite_run_above_the_agent_run_cpus_is_refused() -> None:
        """A suite override of 3 CPUs breaks the admitted-runs arithmetic at load."""
        infra = FlextInfraConfig.fetch_global().Infra
        wider = infra.execution_budget.cpu_count + 1
        payload = infra.model_dump(by_alias=True, exclude_computed_fields=True)
        payload["codegen"]["make"]["admission"]["overrides"]["tests"] = {
            "max_processes": wider
        }
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            e.PydanticValidationError, match="max_parallel"
        ):
            type(infra).model_validate(payload)

    @staticmethod
    def test_a_worker_the_memory_cannot_hold_fails_loud() -> None:
        """No silent clamp: capacity refuses a worker larger than the memory."""
        budget = FlextInfraConfig.fetch_global().Infra.execution_budget
        with FlextInfraTestRunner.nodes.raises(ValueError, match="cannot hold one"):
            u.Infra.machine_worker_capacity(budget.memory_gib + 1)

    @staticmethod
    def test_child_environment_only_tightens_limits() -> None:
        """Cap all consumers without widening a stricter parent setting."""
        budget = FlextInfraConfig.fetch_global().Infra.execution_budget
        env = u.Infra.capped_parallel_env({
            "MAKEFLAGS": "-k -j 1",
            "RAYON_NUM_THREADS": "1",
            "UV_CONCURRENT_DOWNLOADS": "9999",
        })
        tm.that(env["MAKEFLAGS"], eq="-k -j1")
        tm.that(env["RAYON_NUM_THREADS"], eq="1")
        tm.that(env["PYTHON_CPU_COUNT"], eq=str(budget.cpu_count))
        tm.that(env["UV_CONCURRENT_DOWNLOADS"], eq=str(budget.max_parallel))
        tm.that(env["PREK_CONCURRENT_HOOKS"], eq=str(budget.max_parallel))

    @staticmethod
    def test_effective_limits_walk_to_cgroup_root(tmp_path: Path) -> None:
        """CPU and memory may be enforced by different ancestors."""
        child = tmp_path / "slice" / "scope"
        child.mkdir(parents=True)
        (tmp_path / "cpu.max").write_text("25000 100000")
        (child.parent / "memory.max").write_text("1048576")
        (child / "cpu.max").write_text("max 100000")
        (child / "memory.max").write_text("max")
        tm.that(u.Infra.cgroup_limits(tmp_path, "0::/slice/scope"), eq=(25, 1048576))
        tm.that(u.Infra.cgroup_limits(tmp_path, "0::/"), eq=(25, None))
        (child / "cpu.max").write_text("10000 100000")
        tm.that(u.Infra.cgroup_limits(tmp_path, "0::/slice/scope"), eq=(10, 1048576))

    @staticmethod
    def test_execution_budget_rejects_relaxed_agent_caps() -> None:
        """Reject wider parallelism or higher priority at the configuration boundary."""
        budget = FlextInfraConfig.fetch_global().Infra.execution_budget
        for field, value in (
            ("nice_floor", 9),
            ("nice_floor", 20),
            ("max_parallel", 5),
        ):
            payload = budget.model_dump()
            payload[field] = value
            with FlextInfraTestRunner.nodes.raises(
                e.PydanticValidationError, match=field
            ):
                type(budget).model_validate(payload)
