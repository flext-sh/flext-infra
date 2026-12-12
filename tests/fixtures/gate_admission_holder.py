"""Process fixture: one heavy gate that holds its admitted slot until released.

Run as ``python -m tests.fixtures.gate_admission_holder <name> <root> <mode>
<budget_seconds> [repeat]``. The process admits itself through the public
``u.Infra`` owner, records ``<name>.started``, waits for ``<name>.release`` and
records ``<name>.ended`` (FLEXT ADR-032). With ``repeat`` it is a full-weight
run under the declared check repeat window: refused inside the window, and
recorded when it succeeds.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import json
import signal
import sys
import time
from collections.abc import Sequence
from enum import StrEnum, unique
from pathlib import Path

from flext_infra import FlextInfraConfig, config
from tests import m
from tests import u



class TestsFlextInfraGateAdmissionHolder:
    """Hold one admitted slot the way a heavy route does."""

    @unique
    class Mode(StrEnum):
        """What the holder does once it is released."""

        HOLD = "hold"
        FAIL = "fail"
        NESTED = "nested"
        GEN_HEALTH = "gen-health"
        HANG = "hang"
        COUNT = "count"
        FULL_HEALTH = "full-health"
        CONVERGE_HEALTH = "converge-health"
        LOAD_RATIO = "load-ratio"

    FAILURE_STATUS = 7
    HANG_SECONDS = 600

    @staticmethod
    def declare_load(root: Path, load_per_cpu: float) -> dict[str, str]:
        """Declare the host load through the real config overlay.

        Writes a load-average file under ``root`` and an operator overlay that
        names it as ``execution_budget.load_source`` through the config owner's
        environment seam, so capacity cases never depend on the real host load.
        Calling it again only rewrites the load.

        Returns:
            The environment entry that selects the overlay.

        """
        loadavg = root / "loadavg"
        loadavg.write_text(
            f"{load_per_cpu * u.Infra.host_cpus()} 0.00 0.00 1/1 1\n",
            encoding="utf-8",
        )
        delta = json.dumps({"execution_budget": {"load_source": str(loadavg)}})
        return {f"{FlextInfraConfig.model_config.get('env_prefix')}Infra": delta}

    @classmethod
    def main(cls, arguments: Sequence[str]) -> int:
        """Admit, hold until released, and leave with the mode's status.

        Returns:
            Zero, or ``FAILURE_STATUS`` in fail mode.

        """
        name, root_text, mode_text, budget_text, *repeat = arguments
        root, mode = Path(root_text), cls.Mode(mode_text)
        if mode is cls.Mode.LOAD_RATIO:
            (root / f"{name}.ratio").write_text(
                str(u.Infra.host_load_per_cpu()), encoding="utf-8"
            )
            return 0
        if mode is cls.Mode.CONVERGE_HEALTH:
            u.Infra.gate_health_record(root, "check", success=False)
            u.Infra.gate_health_refuse(root, gates=("check",))
            return 0
        if mode in {cls.Mode.GEN_HEALTH, cls.Mode.FULL_HEALTH}:
            u.Infra.gate_health_record(root, "tests", success=False)
            u.Infra.gate_health_refuse(
                root,
                gates=("check",) if mode is cls.Mode.GEN_HEALTH else ("check", "tests"),
            )
            return 0
        budget = m.Infra.RouteBudgetSpec(
            budget_seconds=int(budget_text),
            grace_seconds=(
                int(budget_text) - 1 if mode is cls.Mode.COUNT else 1
            ),
        )
        if repeat:
            u.Infra.gate_repeat_refuse(
                name, root, config.Infra.gate_admission.repeat.check
            )
        with u.Infra.gate_admitted(name, root, budget) as ticket:
            (root / f"{name}.started").write_text(str(time.time()), encoding="utf-8")
            if mode is cls.Mode.COUNT:
                # Record every expiry signal the holder receives.
                alarms = root / f"{name}.alarms"
                signal.signal(
                    signal.SIGALRM,
                    lambda *_: alarms.open("a", encoding="utf-8").write("x"),
                )
                (root / f"{name}.armed").write_text("", encoding="utf-8")
            if mode is cls.Mode.HANG:
                # A main thread stuck past its deadline: the deadline signal
                # is ignored while the heartbeat thread keeps running.
                signal.signal(signal.SIGALRM, signal.SIG_IGN)
                time.sleep(cls.HANG_SECONDS)
            while not (root / f"{name}.release").exists():
                time.sleep(0.1)
            if mode is cls.Mode.NESTED:
                with u.Infra.gate_admitted(f"{name}-inner", root, budget):
                    (root / f"{name}.nested").write_text("", encoding="utf-8")
            (root / f"{name}.ended").write_text(str(time.time()), encoding="utf-8")
        if mode is cls.Mode.FAIL:
            return cls.FAILURE_STATUS
        if repeat:
            u.Infra.gate_repeat_record(ticket)
        return 0


if __name__ == "__main__":
    sys.exit(TestsFlextInfraGateAdmissionHolder.main(sys.argv[1:]))

__all__ = ["TestsFlextInfraGateAdmissionHolder"]
