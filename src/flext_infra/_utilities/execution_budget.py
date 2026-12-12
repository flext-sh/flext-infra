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
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from flext_infra import c, config


class FlextInfraUtilitiesExecutionBudget:
    """Size every worker pool inside the declared execution budget."""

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
    def host_cpus() -> int:
        """Count the CPUs of the whole host, whatever this process may use.

        ``PYTHON_CPU_COUNT`` overrides ``os.cpu_count`` too, so the kernel's own
        processor list is the source.

        Returns:
            The host CPU count, at least one.

        """
        lines = Path(c.Infra.PROC_CPUINFO).read_text(encoding=c.DEFAULT_ENCODING)
        return (
            sum(
                line.startswith(c.Infra.PROC_CPUINFO_PROCESSOR)
                for line in lines.splitlines()
            )
            or 1
        )

    @classmethod
    def host_load_per_cpu(cls) -> float:
        """Read the host's 1-minute load average per CPU of the whole host.

        The load comes from the declared ``execution_budget.load_source`` file.

        Returns:
            The 1-minute load average divided by the host CPU count.

        """
        source = Path(config.Infra.execution_budget.load_source)
        load = float(source.read_text(encoding=c.DEFAULT_ENCODING).split()[0])
        return load / cls.host_cpus()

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
