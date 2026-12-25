"""Process fixture: one heavy gate that holds its admitted slot until released.

Run as ``python -m tests.fixtures.gate_admission_holder <name> <root> <mode>
<budget_seconds> [--repeat] [--repository <path>]``. The process admits itself
through the public ``u.Infra`` owner, records ``<name>.started``, waits for
``<name>.release`` and records ``<name>.ended`` (FLEXT ADR-032). With
``--repeat`` it is a full-weight run under the declared check repeat window:
refused inside the window, and recorded when it succeeds. ``--repository``
names the lane its ticket belongs to (default ``<root>``), so a case that runs
several holders at once keeps one live ticket per lane. ``--after <path>`` makes
the loaded process join the queue only once that path exists. Mode ``report``
holds with its messages on standard output, readable while it waits.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import fcntl
import json
import os
import signal
import sys
import time
from collections.abc import Sequence
from datetime import UTC, datetime
from enum import StrEnum, unique
from pathlib import Path

from tests import FlextInfraConfig, config
from tests import c, m, u


class TestsFlextInfraGateAdmissionHolder:
    """Hold one admitted slot the way a heavy route does."""

    @unique
    class Mode(StrEnum):
        """How the holder holds its slot and what it does once released."""

        HOLD = "hold"
        KEEP = "keep"
        FAIL = "fail"
        NESTED = "nested"
        HANG = "hang"
        COUNT = "count"
        REPORT = "report"

    FAILURE_STATUS = 7
    HANG_SECONDS = 600

    @staticmethod
    def declare_pressure(
        root: Path, cpu: float, io: float = 0.0, *, poll_seconds: int | None = None
    ) -> dict[str, str]:
        """Declare the kernel pressure through the real config overlay.

        Writes the ``cpu`` and ``io`` files under ``root`` and an operator overlay
        that names their directory as ``execution_budget.kernel_pressure_root``
        through the config owner's environment seam, so capacity cases never depend
        on the real host. Calling it again only rewrites the pressure.
        ``poll_seconds`` also fixes the waiters' poll interval, without backoff.

        Returns:
            The environment entry that selects the overlay.

        """
        pressure = root / "kernel-pressure"
        pressure.mkdir(exist_ok=True)
        for resource, percentage in (("cpu", cpu), ("io", io)):
            u.Cli.atomic_write_text_file(
                pressure / resource,
                f"some avg10={percentage:.2f} avg60=0.00 avg300=0.00 total=0\n"
                "full avg10=0.00 avg60=0.00 avg300=0.00 total=0\n",
            ).unwrap()
        delta: dict[str, dict[str, str | int]] = {
            "execution_budget": {"kernel_pressure_root": str(pressure)}
        }
        if poll_seconds is not None:
            delta["gate_admission"] = {
                "poll_seconds": poll_seconds,
                "poll_seconds_max": poll_seconds,
            }
        overlay = f"{FlextInfraConfig.model_config.get('env_prefix')}Infra"
        return {overlay: json.dumps(delta)}

    @staticmethod
    def plant(
        queue: Path,
        sequence: int,
        gate: str,
        *,
        repository: Path | None = None,
        admitted: bool = True,
    ) -> int:
        """Plant one live ticket of ``gate`` owned by this process.

        The ticket is admitted unless ``admitted`` is false, when it is a live
        waiter; its repository defaults to the queue's parent. The ticket's
        liveness lock stays held by the returned descriptor, so the queue sees
        a live owner until the caller closes it.

        Returns:
            The held liveness descriptor.

        """
        now = datetime.now(UTC)
        ticket = queue / f"{sequence:020d}{c.Infra.GATE_ADMISSION_TICKET_SUFFIX}"
        ticket.write_text(
            m.Infra.GateTicket(
                sequence=sequence,
                pid=os.getpid(),
                gate=gate,
                repository=str(queue.parent if repository is None else repository),
                enqueued_at=now,
                admitted_at=now if admitted else None,
                heartbeat_at=now,
            ).model_dump_json(),
            encoding="utf-8",
        )
        (queue / c.Infra.GATE_ADMISSION_SEQUENCE_FILE).write_text(
            str(sequence), encoding="utf-8"
        )
        lock = os.open(
            queue / f"{ticket.name}{c.Infra.GATE_ADMISSION_LIVENESS_SUFFIX}",
            os.O_RDWR | os.O_CREAT | os.O_CLOEXEC,
            0o600,
        )
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return lock

    @staticmethod
    def _options(arguments: Sequence[str], root: Path) -> tuple[bool, Path]:
        """Split the optional flags declared after the budget, and obey ``--after``.

        One live ticket per lane: a case that runs several holders at once
        gives each its own repository, the way separate lanes would.

        Returns:
            Whether the repeat limit applies, and the ticket repository.

        """
        repeat = "--repeat" in arguments
        if "--after" in arguments:
            awaited = Path(arguments[arguments.index("--after") + 1])
            while not awaited.exists():
                time.sleep(0.05)
        if "--repository" in arguments:
            return repeat, Path(arguments[arguments.index("--repository") + 1])
        return repeat, root

    @staticmethod
    def _record_test_admissions(root: Path, budget: m.Infra.RouteBudgetSpec) -> None:
        """Record which nested test runs start without a ticket and which inherit."""
        variable = c.Infra.GATE_ADMISSION_TICKET_ENV
        ancestor = os.environ[variable]
        for verb in (
            c.Infra.VERB_TEST,
            c.Infra.VERB_TEST_FULL,
            c.Infra.VERB_TEST_HARNESS,
        ):
            with u.Infra.gate_admitted_tests(
                verb, root, budget, selection=True
            ) as selected:
                if selected is None and variable not in os.environ:
                    (root / f"{verb}.light").touch()
            with u.Infra.gate_admitted_tests(
                verb, root, budget, selection=False
            ) as unselected:
                if unselected is not None and os.environ.get(variable) == ancestor:
                    (root / f"{verb}.inherited").touch()

    @classmethod
    def main(cls, arguments: Sequence[str]) -> int:
        """Admit, hold until released, and leave with the mode's status.

        Returns:
            Zero, or ``FAILURE_STATUS`` in fail mode.

        """
        name, root_text, mode_text, budget_text, *options = arguments
        root, mode = Path(root_text), cls.Mode(mode_text)
        if mode is cls.Mode.REPORT:
            os.dup2(sys.stdout.fileno(), sys.stderr.fileno())
        repeat, repository = cls._options(options, root)
        budget = m.Infra.RouteBudgetSpec(
            budget_seconds=int(budget_text),
            grace_seconds=(int(budget_text) - 1 if mode is cls.Mode.COUNT else 1),
        )
        if repeat:
            u.Infra.gate_repeat_refuse(
                name, repository, config.Infra.gate_admission.repeat.check
            )
        with u.Infra.gate_admitted(name, repository, budget) as ticket:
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
                cls._record_test_admissions(root, budget)
                with u.Infra.gate_admitted(f"{name}-inner", root, budget):
                    (root / f"{name}.nested").write_text("", encoding="utf-8")
            if mode is cls.Mode.KEEP:
                u.Infra.gate_turn_keep(ticket)
            (root / f"{name}.ended").write_text(str(time.time()), encoding="utf-8")
        if mode is cls.Mode.FAIL:
            return cls.FAILURE_STATUS
        if repeat:
            u.Infra.gate_repeat_record(ticket)
        return 0


if __name__ == "__main__":
    sys.exit(TestsFlextInfraGateAdmissionHolder.main(sys.argv[1:]))

__all__ = ["TestsFlextInfraGateAdmissionHolder"]
