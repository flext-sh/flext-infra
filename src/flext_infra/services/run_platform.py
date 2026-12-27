"""Native resource enforcement for foreground execution.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path
from typing import TYPE_CHECKING

from flext_cli import FlextCliUtilities

from flext_infra import c
from flext_infra._utilities import FlextInfraUtilitiesExecutionBudget
from flext_infra.services import FlextInfraRunService

if TYPE_CHECKING:
    from flext_infra import p


class FlextInfraRunPlatform:
    """Select a verified systemd user scope or report unavailable enforcement."""

    @staticmethod
    def _verify(prefix: list[str], root: Path, cpu: float, memory: int) -> bool:
        """Keep the probe alive on stdin while reading its actual cgroup.

        Returns:
            Whether both requested ceilings apply in the transient scope.

        """
        reader = shutil.which("cat", path=os.defpath)
        if reader is None:
            return False
        probe = FlextCliUtilities.Cli.process_start(
            [*prefix, reader, "/proc/self/cgroup", "-"],
            start_new_session=True,
        )
        if probe.failure:
            return False
        child = probe.value
        try:
            line = child.stdout_read_until(b"\n", timeout=5)
            if line.failure:
                return False
            actual_cpu, actual_memory = (
                FlextInfraUtilitiesExecutionBudget.cgroup_limits(
                    root, line.value.decode()
                )
            )
        finally:
            # Communicating closes stdin so cat exits and the scope can disappear.
            status = child.wait(timeout=5)
            if status.failure and child.poll() is None:
                stopped = child.kill()
                if stopped.failure or child.wait(timeout=5).failure:
                    FlextCliUtilities.warning("Cannot reap the resource probe")
        return (
            status.success
            and status.value == 0
            and actual_cpu is not None
            and actual_cpu <= cpu
            and actual_memory is not None
            and actual_memory <= memory
        )

    @classmethod
    def _linux_scope(cls, budget: p.Infra.ExecutionBudgetSpec) -> list[str] | None:
        """Retain stricter inherited limits if the command moves to a new group.

        Returns:
            An empty prefix for an already bounded tree, or a verified launcher.

        """
        root = Path("/sys/fs/cgroup")
        membership = Path("/proc/self/cgroup").read_text(encoding="utf-8")
        cpu, memory = FlextInfraUtilitiesExecutionBudget.cgroup_limits(root, membership)
        target_cpu = budget.cpu_count * 100
        target_memory = budget.memory_gib * c.Infra.BYTES_PER_GIB
        if (
            cpu is not None
            and cpu <= target_cpu
            and memory is not None
            and memory <= target_memory
        ):
            return []
        launcher = shutil.which("systemd-run", path=os.defpath)
        if not launcher:
            return None
        quota = min(cpu, target_cpu) if cpu is not None else target_cpu
        ceiling = min(memory, target_memory) if memory is not None else target_memory
        prefix = [
            launcher,
            "--user",
            "--scope",
            "--quiet",
            "--expand-environment=no",
            f"--property=CPUQuota={quota:g}%",
            f"--property=MemoryMax={ceiling}",
            "--",
        ]
        return prefix if cls._verify(prefix, root, quota, ceiling) else None

    @classmethod
    def scope(cls, budget: p.Infra.ExecutionBudgetSpec) -> list[str]:
        """Determine the platform prefix before starting the command exactly once.

        Returns:
            Verified resource launcher arguments or an empty prefix.

        """
        if sys.platform == "linux":
            try:
                prefix = cls._linux_scope(budget)
                if prefix is not None:
                    return prefix
            except (OSError, ValueError) as exc:
                FlextCliUtilities.debug(f"Cannot inspect effective limits: {exc}")
        FlextCliUtilities.warning(
            f"Running without verified kernel resource limits on {sys.platform}"
        )
        return []

    @classmethod
    def execute(cls, command: list[str]) -> int:
        """Run one foreground command inside the scope of this platform.

        Returns:
            The command status.

        """
        return FlextInfraRunService(scope=cls.scope).execute(command)


__all__: list[str] = ["FlextInfraRunPlatform"]
