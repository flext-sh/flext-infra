"""Execute a foreground command under the host budget.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

from flext_infra import config, m, u


class FlextInfraRunService:
    """Select a native resource backend before starting user code."""

    @staticmethod
    def _already_bounded() -> bool:
        """Inspect cgroup v2 before moving a nested command.

        Returns:
            Whether the current group already enforces both ceilings.

        """
        budget = config.Infra.execution_budget
        group = Path("/proc/self/cgroup").read_text(encoding="utf-8").strip()
        if not group.startswith("0::/"):
            return False
        root = Path("/sys/fs/cgroup") / group[4:]
        quota, period = (root / "cpu.max").read_text(encoding="ascii").split()
        memory = (root / "memory.max").read_text(encoding="ascii").strip()
        return (
            quota.isdecimal()
            and int(quota) <= budget.cpu_count * int(period)
            and memory.isdecimal()
            and int(memory) <= budget.memory_gib << 30
        )

    @staticmethod
    def _scope() -> list[str]:
        """Probe the exact launcher without ever retrying the payload.

        Returns:
            The native launcher or an empty prefix.

        """
        budget = config.Infra.execution_budget
        launcher = shutil.which("systemd-run") if sys.platform == "linux" else None
        if launcher:
            prefix = [
                launcher,
                "--user",
                "--scope",
                "--quiet",
                "--expand-environment=no",
                f"--property=CPUQuota={budget.cpu_count * 100}%",
                f"--property=MemoryMax={budget.memory_gib}G",
                "--",
            ]
            try:
                if FlextInfraRunService._already_bounded():
                    return []
            except OSError as exc:
                u.debug(f"Cannot inspect inherited limits: {exc}")
            probe = u.Cli.run(
                [*prefix, sys.executable, "-c", "pass"],
                m.Cli.RunRequest(timeout=5),
            )
            if probe.success:
                return prefix
            reason = probe.error
        else:
            reason = f"no resource backend on {sys.platform}"
        u.warning(f"Running without kernel resource limits: {reason}")
        return []

    @classmethod
    def execute(cls, command: list[str]) -> int:
        """Inherit the caller's terminal, directory and environment.

        Returns:
            The shell status of the command.

        """
        budget = config.Infra.execution_budget
        prefix = cls._scope()
        env = os.environ.copy()
        for key, limit in (
            ("PYTHON_CPU_COUNT", budget.cpu_count),
            ("RAYON_NUM_THREADS", budget.max_parallel),
            ("PYTEST_XDIST_AUTO_NUM_WORKERS", budget.max_parallel),
            ("UV_CONCURRENT_BUILDS", budget.max_parallel),
        ):
            current = env.get(key, "")
            if not current.isdecimal() or not 0 < int(current) <= limit:
                env[key] = str(limit)
        if os.name == "posix":
            os.setpriority(
                os.PRIO_PROCESS,
                0,
                max(os.getpriority(os.PRIO_PROCESS, 0), budget.nice_floor),
            )
        started = u.Cli.process_start(
            [*prefix, *command],
            options=m.Cli.ProcessOptions(env=env),
            capture=False,
            start_new_session=False,
        )
        if started.failure:
            u.fatal(f"Cannot launch command: {started.error}")
            return 1
        status = started.value.wait()
        if status.failure:
            u.fatal(f"Cannot wait for command: {status.error}")
            return 1
        code = status.value
        if code:
            u.fatal(f"Command exited with status {code}")
        return code if code >= 0 else 128 - code
