"""Execution-budget pool sizing: the only owner of pools and CPU counts.

Operator order 2026-12-10: every run fits the declared ``execution_budget``
(``memory_gib``, ``max_parallel``). Every worker pool is sized here and no
other module constructs a pool or reads a CPU count (``ban-unbounded-pool``).
The remaining width is explicit: ``bounded_pool_share`` reports the ``share``
each worker of the pool built with the same arguments may still spend, and a
worker that builds an inner pool passes that share as ``remaining`` so nested
pools never exceed the total. The pool itself is the native
``ThreadPoolExecutor``: no stdlib class is subclassed, so every provider fact
stays resolvable.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from flext_cli import u

from flext_infra import c, config


class FlextInfraUtilitiesExecutionBudget:
    """Size every worker pool inside the declared execution budget."""

    @staticmethod
    def capped_parallel_env(env: Mapping[str, str]) -> dict[str, str]:
        """Bound child worker pools without increasing inherited limits.

        Returns:
            Environment overrides for the current process or its children.

        """
        budget = config.Infra.execution_budget
        jobs = budget.max_parallel
        flags, marker, assignments = env.get("MAKEFLAGS", "").partition(" -- ")
        pattern = r"(?<!\S)(?:-?j|--jobs)(?:[= ]?(\d+))?(?!\S)"
        for request in re.finditer(pattern, flags):
            if request[1] and int(request[1]) > 0:
                jobs = min(jobs, int(request[1]))
        flags = re.sub(pattern, "", flags).strip()
        updated = {"MAKEFLAGS": f"{flags} -j{jobs}{marker}{assignments}".lstrip()}
        for key in (
            "PYTHON_CPU_COUNT",
            "RAYON_NUM_THREADS",
            "PYTEST_XDIST_AUTO_NUM_WORKERS",
            "PREK_CONCURRENT_HOOKS",
            "PYREFLY_THREADS",
            "UV_THREADPOOL_SIZE",
            "UV_CONCURRENT_DOWNLOADS",
            "UV_CONCURRENT_BUILDS",
            "UV_CONCURRENT_INSTALLS",
        ):
            limit = (
                budget.cpu_count if key == "PYTHON_CPU_COUNT" else budget.max_parallel
            )
            value = env.get(key, "")
            updated[key] = (
                value if value.isdecimal() and 0 < int(value) <= limit else str(limit)
            )
        return updated

    @classmethod
    def apply_verb_budget(cls) -> None:
        """Apply the public in-process priority and parallelism policy once."""
        os.environ.update(cls.capped_parallel_env(u.Cli.process_env()))
        if os.name == "posix":
            try:
                current = os.getpriority(os.PRIO_PROCESS, 0)
                floor = config.Infra.execution_budget.nice_floor
                if current < floor:
                    os.setpriority(os.PRIO_PROCESS, 0, floor)
            except OSError as exc:
                u.warning(f"Cannot apply execution priority: {exc}")

    @staticmethod
    def cgroup_limits(root: Path, membership: str) -> tuple[float | None, int | None]:
        """Read the tightest visible cgroup v2 ceilings, including the mount root.

        Returns:
            CPU percentage and memory bytes, independently absent when unlimited.

        Raises:
            ValueError: When membership is outside the visible unified hierarchy.

        """
        group = next(
            (line[4:] for line in membership.splitlines() if line.startswith("0::/")),
            None,
        )
        if group is None or ".." in Path(group).parts or Path(group).is_absolute():
            msg = "No visible unified cgroup"
            raise ValueError(msg)
        cpu: float | None = None
        memory: int | None = None
        directory = root / group
        while True:
            # The real root and groups without a delegated controller omit its file.
            cpu_path = directory / "cpu.max"
            if cpu_path.is_file():
                quota, period = cpu_path.read_text(encoding="ascii").split()
                if quota != "max":
                    percent = int(quota) * 100 / int(period)
                    cpu = percent if cpu is None else min(cpu, percent)
            memory_path = directory / "memory.max"
            if memory_path.is_file():
                raw = memory_path.read_text(encoding="ascii").strip()
                if raw != "max":
                    memory = int(raw) if memory is None else min(memory, int(raw))
            if directory == root:
                return cpu, memory
            directory = directory.parent

    @staticmethod
    def process_cpus() -> int:
        """Count the CPUs this process may use.

        The Make admission prelude exports ``PYTHON_CPU_COUNT`` with the verb's
        declared CPUs, so the process CPU count carries that limit (ADR-032).

        Returns:
            The process CPU count, at least one.

        """
        return os.process_cpu_count() or 1

    @staticmethod
    def host_hot_resource() -> str | None:
        """Name the kernel pressure above its declared ceiling.

        Each resource file of ``execution_budget.kernel_pressure_root`` starts with
        the ``some`` line, whose ``avg10`` is the percentage of the last ten seconds
        in which at least one task waited for that resource (ADR-032 Decision 9).

        Returns:
            The first resource above its ceiling with both values, or ``None``.

        Raises:
            ValueError: If a pressure file does not start with that line; a
                malformed measure is never taken for an idle host.

        """
        budget = config.Infra.execution_budget
        root = Path(budget.kernel_pressure_root)
        for resource, ceiling in (
            ("cpu", budget.cpu_pressure_ceiling),
            ("io", budget.io_pressure_ceiling),
        ):
            path = root / resource
            some = re.match(
                r"some avg10=(\d+\.\d+) ", path.read_text(encoding=c.DEFAULT_ENCODING)
            )
            if some is None:
                msg = f"kernel pressure file {path} is not valid"
                raise ValueError(msg)
            pressure = float(some[1])
            if pressure > ceiling:
                return (
                    f"host {resource} pressure {pressure:.0f}%"
                    f" above its {ceiling:.0f}% ceiling"
                )
        return None

    @staticmethod
    def physical_memory_gib() -> int:
        """Read the host physical memory.

        Returns:
            The physical memory in whole GiB.

        """
        return (
            os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
        ) // c.Infra.BYTES_PER_GIB

    @classmethod
    def pool_width(
        cls,
        requested: int,
        *,
        items: int | None = None,
        per_worker_gib: int = 1,
        remaining: int | None = None,
    ) -> int:
        """Size one worker pool inside the execution budget.

        The width is the requested width bounded by ``remaining`` (the whole
        ``max_parallel`` when omitted), by this process's CPUs and by the
        budget memory over the per-worker cost.

        Returns:
            The width, at least one.

        """
        physical_gib = cls.physical_memory_gib()
        budget = config.Infra.execution_budget
        width = min(
            requested,
            budget.max_parallel if remaining is None else remaining,
            cls.process_cpus(),
            min(budget.memory_gib, physical_gib) // per_worker_gib,
        )
        return max(1, width if items is None else min(width, items))

    @classmethod
    def worker_share(cls, width: int, *, remaining: int | None = None) -> int:
        """Split the remaining width among ``width`` workers.

        The total is the remaining width (the whole ``max_parallel`` when
        omitted) bounded by this process's CPUs, so the workers times what
        each of them spends never exceed it.

        Returns:
            The width one worker may spend, at least one.

        """
        budget = config.Infra.execution_budget
        total = budget.max_parallel if remaining is None else remaining
        return max(1, min(total, cls.process_cpus()) // max(1, width))

    @classmethod
    def bounded_pool(
        cls,
        requested: int,
        *,
        items: int | None = None,
        per_worker_gib: int = 1,
        remaining: int | None = None,
    ) -> ThreadPoolExecutor:
        """Build the native thread pool every caller uses, sized once here.

        A worker that builds an inner pool passes ``bounded_pool_share`` of the
        same arguments as ``remaining``, so the inner pool is bounded by what
        the outer left.

        Returns:
            A native pool no wider than the remaining execution budget.

        """
        return ThreadPoolExecutor(
            max_workers=cls.pool_width(
                requested,
                items=items,
                per_worker_gib=per_worker_gib,
                remaining=remaining,
            )
        )

    @classmethod
    def bounded_pool_share(
        cls,
        requested: int,
        *,
        items: int | None = None,
        per_worker_gib: int = 1,
        remaining: int | None = None,
    ) -> int:
        """Report the width each worker of ``bounded_pool`` may still spend.

        The accessor sizes the pool exactly as ``bounded_pool`` does, so the
        share a worker receives can never disagree with the pool it runs in.

        Returns:
            The width one worker may spend, at least one.

        """
        return cls.worker_share(
            cls.pool_width(
                requested,
                items=items,
                per_worker_gib=per_worker_gib,
                remaining=remaining,
            ),
            remaining=remaining,
        )


__all__: list[str] = ["FlextInfraUtilitiesExecutionBudget"]
