"""Gate admission under the execution budget (operator order 2026-12-10).

Every case isolates the queue inside ``tmp_path`` (``XDG_STATE_HOME``), injects
the host load through the real ``load_source`` setting and plants holders as ticket
files whose liveness locks the test holds, so no host load decides a result.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import fcntl
import json
import os
import signal
import sys
import threading
import time
from collections.abc import Callable, Generator, Mapping
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

import flext_infra
from flext_infra import FlextInfraConfig
from tests import c, m, p, tm, u
from tests.fixtures import TestsFlextInfraGateAdmissionHolder

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


@contextmanager
def _scoped_environment(values: Mapping[str, str | None]) -> Generator[None]:
    """Set (or unset, for ``None``) process variables for the scope, then restore."""
    saved = {key: os.environ.get(key) for key in values}
    try:
        for key, value in values.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        yield
    finally:
        for key, value in saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


@flext_infra.FlextInfraTestRunner.nodes.fixture
def queue(tmp_path: Path) -> Generator[Path]:
    """Isolate the admission queue in ``tmp_path`` and declare an idle host.

    The real ``load_source`` setting points at a file the test writes, and the
    CI markers are cleared.

    Yields:
        The isolated queue directory.

    """
    state_home = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state"))
    with _scoped_environment({
        **TestsFlextInfraGateAdmissionHolder.declare_load(tmp_path, 0.0),
        "MISE_STATE_DIR": str(state_home / "mise"),
        "XDG_STATE_HOME": str(tmp_path / "state"),
        c.Infra.GATE_ADMISSION_PRESSURE_FILE_ENV: None,
        c.Infra.GATE_ADMISSION_TICKET_ENV: None,
        c.Infra.GATE_REPEAT_HOOK_STAGE_ENV: None,
    }):
        FlextInfraConfig.reset_for_testing()
        directory = tmp_path / "state" / Path(*c.Infra.GATE_ADMISSION_STATE_PARTS)
        directory.mkdir(parents=True)
        yield directory
    FlextInfraConfig.reset_for_testing()


def _start_ticks(pid: int) -> int:
    """Read field 22 of ``/proc/<pid>/stat`` (the process start time).

    Returns:
        The start time in clock ticks since boot.

    """
    stat = Path("/proc", str(pid), "stat").read_text(encoding="utf-8")
    return int(stat.rpartition(")")[2].split()[c.Infra.PROC_STAT_START_INDEX])


_HOT = 99.0
_IDLE = 0.0
_RATIO_DIGITS = 6
_CHILD_SECONDS = "15"
# Why: the isolated wait measures ~9s; in the full file, host load pushes the
# same wait past 20s, so the budget must bound a real hang, not normal latency.
_READY_SECONDS = 60.0
_COUNTING_CHILD = (
    "import pathlib, signal, sys, time\n"
    "log = pathlib.Path(sys.argv[1])\n"
    "signal.signal(signal.SIGALRM, lambda *_: log.open('a').write('x'))\n"
    "log.with_name('ready').write_text('1')\n"
    "time.sleep(15)\n"
)
_HOLDER_CODE = (
    "import pathlib, subprocess, sys, time\n"
    "grandchild = subprocess.Popen(['sleep', '15'])\n"
    "pathlib.Path(sys.argv[1]).with_name('grandchild')"
    ".write_text(str(grandchild.pid))\n"
    "time.sleep(15)\n"
)
_SHARED_GROUP = (
    "import pathlib, subprocess, sys, time\n"
    f"holder = subprocess.Popen([sys.executable, '-c', {_HOLDER_CODE!r}, "
    "sys.argv[1]])\n"
    "sibling = subprocess.Popen(['sleep', '15'])\n"
    "pathlib.Path(sys.argv[1]).with_name('pids')"
    ".write_text(f'{holder.pid} {sibling.pid}')\n"
    "time.sleep(15)\n"
)


def _hook_marker(admission_class: str | None) -> Mapping[str, str | None]:
    """Declare the commit hook's admission class marker the way the hook does.

    Returns:
        The declared hook variable bound to ``admission_class`` (unset for none).

    """
    variable = FlextInfraConfig.fetch_global().Infra.codegen.make.admission
    return {variable.hook_admission.variable: admission_class}


@flext_infra.FlextInfraTestRunner.nodes.mark.usefixtures("queue")
class TestsFlextInfraGateAdmissionBudget:
    """Prove one run per host, the finite wait, safe holder expiry and the sweep."""

    @staticmethod
    def _plant_holder(
        queue: Path,
        sequence: int,
        *,
        pid: int,
        lease: tuple[int, int, timedelta] | None = None,
        identity: tuple[int | None, timedelta | None] = (None, None),
    ) -> tuple[Path, int]:
        """Write one admitted ticket and hold its liveness lock like a live owner.

        ``lease`` is ``(budget, grace, heartbeat age)``; ``identity`` is the
        recorded process start time and how long ago the expiry was recorded;
        a recorded start time also records the owner's current process group.

        Returns:
            The ticket path and the held liveness descriptor.

        """
        now = datetime.now(UTC)
        ticket = queue / f"{sequence:020d}{c.Infra.GATE_ADMISSION_TICKET_SUFFIX}"
        ticket.write_text(
            m.Infra.GateTicket(
                sequence=sequence,
                pid=pid,
                gate=f"holder-{sequence}",
                repository=str(queue.parent),
                enqueued_at=now,
                admitted_at=now,
                heartbeat_at=now - (timedelta() if lease is None else lease[2]),
                budget_seconds=None if lease is None else lease[0],
                grace_seconds=None if lease is None else lease[1],
                start_ticks=identity[0],
                process_group=None if identity[0] is None else os.getpgid(pid),
                expired_at=None if identity[1] is None else now - identity[1],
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
        return ticket, lock

    @staticmethod
    def _child(
        tmp_path: Path, *, own_group: bool = True, script: str | None = None
    ) -> p.Cli.ManagedProcess:
        """Start an idle child, by default leading its own session and group.

        Returns:
            The running child.

        """
        child = tm.ok(
            u.Cli.process_start(
                [
                    sys.executable,
                    "-c",
                    script or f"import time; time.sleep({_CHILD_SECONDS})",
                    str(tmp_path / "log"),
                ],
                cwd=tmp_path,
                start_new_session=own_group,
            )
        )
        tm.that(
            (os.getpgid(child.pid) == child.pid) is own_group,
            eq=True,
        )
        return child

    @staticmethod
    def _await_ready(tmp_path: Path) -> None:
        """Wait until the counting child installed its SIGALRM handler."""
        deadline = time.monotonic() + _READY_SECONDS
        while not (tmp_path / "ready").exists():
            tm.that(time.monotonic() < deadline, eq=True)
            time.sleep(0.05)

    @staticmethod
    def _await_file(path: Path) -> None:
        """Wait until a child wrote ``path``."""
        deadline = time.monotonic() + _READY_SECONDS
        while not path.exists():
            tm.that(time.monotonic() < deadline, eq=True)
            time.sleep(0.05)

    @staticmethod
    def _is_dead(pid: int) -> bool:
        """Report whether a process is gone or a zombie nobody has reaped yet.

        Returns:
            ``True`` for no such process or state ``Z``.

        """
        try:
            stat = Path("/proc", str(pid), "stat").read_text(encoding="utf-8")
        except OSError:
            return True
        return stat.rsplit(")", 1)[1].split()[0] == "Z"

    @classmethod
    def _await_dead(cls, pid: int) -> None:
        """Wait until a process is gone or a zombie."""
        deadline = time.monotonic() + _READY_SECONDS
        while not cls._is_dead(pid):
            tm.that(time.monotonic() < deadline, eq=True)
            time.sleep(0.05)

    @staticmethod
    def _read_ticket(ticket: Path) -> p.Infra.GateTicket:
        """Read a ticket file.

        Returns:
            The ticket record.

        """
        return m.Infra.GateTicket.model_validate_json(ticket.read_bytes())

    @classmethod
    def _write_ticket(cls, ticket: Path, **update: datetime) -> None:
        """Rewrite a ticket with the given datetime fields replaced."""
        ticket.write_text(
            cls._read_ticket(ticket).model_copy(update=update).model_dump_json(),
            encoding="utf-8",
        )

    @staticmethod
    def _wait_for_slot(tmp_path: Path, load: float, gate: str = "check") -> None:
        """Queue one read-only gate behind the planted holders; return if admitted."""
        TestsFlextInfraGateAdmissionHolder.declare_load(tmp_path, load)
        with u.Infra.gate_admitted(gate, tmp_path, None):
            return

    @staticmethod
    def _waiter(tmp_path: Path, gate: str = "check") -> p.Cli.ManagedProcess:
        """Start one child that queues on the isolated admission queue.

        Returns:
            The running waiter; it records ``<gate>.started`` once admitted.

        """
        return tm.ok(
            u.Cli.process_start(
                [
                    sys.executable,
                    "-m",
                    "tests.fixtures.gate_admission_holder",
                    gate,
                    str(tmp_path),
                    TestsFlextInfraGateAdmissionHolder.Mode.HOLD.value,
                    "3600",
                ],
                cwd=Path.cwd(),
                start_new_session=True,
            )
        )

    @staticmethod
    def _await_started(
        tmp_path: Path, gate: str, process: p.Cli.ManagedProcess
    ) -> None:
        """Wait until the child is admitted and recorded its start."""
        path = tmp_path / f"{gate}.started"
        deadline = time.monotonic() + _READY_SECONDS
        while not path.exists():
            status = process.poll()
            if status is not None:
                pytest.fail(
                    f"waiter ended before {path}: exit {status}: {process.stderr}"
                )
            tm.that(time.monotonic() < deadline, eq=True, msg=f"never started: {path}")
            time.sleep(0.05)

    @staticmethod
    def _await_waiting(tmp_path: Path, process: p.Cli.ManagedProcess) -> None:
        """Wait until the child owns a queued ticket, which is not admitted."""
        queue = tmp_path / "state" / Path(*c.Infra.GATE_ADMISSION_STATE_PARTS)
        deadline = time.monotonic() + _READY_SECONDS
        while time.monotonic() < deadline:
            for path in queue.glob(f"*{c.Infra.GATE_ADMISSION_TICKET_SUFFIX}"):
                record = m.Infra.GateTicket.model_validate_json(path.read_bytes())
                if record.pid == process.pid and record.admitted_at is None:
                    return
            time.sleep(0.05)
        pytest.fail(f"waiter {process.pid} never queued")

    @staticmethod
    def _await_condition(check: Callable[[], bool], what: str) -> None:
        """Poll until ``check`` holds, failing with ``what`` after the wait."""
        deadline = time.monotonic() + _READY_SECONDS
        while not check():
            tm.that(time.monotonic() < deadline, eq=True, msg=f"never held: {what}")
            time.sleep(0.05)

    @staticmethod
    def _stop(
        tmp_path: Path,
        gate: str,
        process: p.Cli.ManagedProcess,
        *,
        await_admission: bool = False,
    ) -> None:
        """Release an admitted child or kill a queued one, then reap it.

        ``await_admission`` lets a freed queue admit the child first, so the
        sweep it runs on the way is observed before it exits.
        """
        started = tmp_path / f"{gate}.started"
        if await_admission and process.poll() is None:
            deadline = time.monotonic() + _READY_SECONDS
            while not started.exists() and process.poll() is None:
                tm.that(
                    time.monotonic() < deadline,
                    eq=True,
                    msg=f"never started: {gate}",
                )
                time.sleep(0.05)
        if started.exists() and process.poll() is None:
            (tmp_path / f"{gate}.release").write_text("", encoding="utf-8")
        elif process.poll() is None:
            tm.ok(process.kill())
        tm.ok(process.wait(timeout=_READY_SECONDS))

    @staticmethod
    def _drop_load(tmp_path: Path, dropped: threading.Event) -> None:
        """Declare an idle host and record that the drop happened."""
        TestsFlextInfraGateAdmissionHolder.declare_load(tmp_path, _IDLE)
        dropped.set()

    @classmethod
    def test_a_hot_host_holds_a_batch_waiter_until_the_load_drops(
        cls, tmp_path: Path
    ) -> None:
        """Load per host CPU above the ceiling holds a waiter even with no holder."""
        budget = FlextInfraConfig.fetch_global().Infra.execution_budget
        ceiling = budget.load_per_cpu_ceiling
        TestsFlextInfraGateAdmissionHolder.declare_load(tmp_path, ceiling + _HOT)
        tm.that(u.Infra.gate_admission_hot(tmp_path) is not None, eq=True)
        dropped = threading.Event()
        timer = threading.Timer(2.0, cls._drop_load, args=(tmp_path, dropped))
        timer.start()
        try:
            cls._wait_for_slot(tmp_path, ceiling + _HOT)
            tm.that(dropped.is_set(), eq=True)
        finally:
            timer.cancel()
        tm.that(u.Infra.gate_admission_hot(tmp_path), eq=None)

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "gate", [c.Infra.VERB_CHECK, c.Infra.VERB_TEST]
    )
    def test_the_pre_commit_hook_is_admitted_on_a_hot_host(
        cls, tmp_path: Path, gate: str
    ) -> None:
        """The projected pre-commit stage skips the hot check; others wait for the drop."""
        budget = FlextInfraConfig.fetch_global().Infra.execution_budget
        hot = budget.load_per_cpu_ceiling + _HOT
        with _scoped_environment({
            c.Infra.GATE_REPEAT_HOOK_STAGE_ENV: c.Infra.SETUP_PRE_COMMIT_STAGE
        }):
            cls._wait_for_slot(tmp_path, hot, gate=gate)
        dropped = threading.Event()
        timer = threading.Timer(2.0, cls._drop_load, args=(tmp_path, dropped))
        timer.start()
        try:
            cls._wait_for_slot(tmp_path, hot, gate=gate)
            tm.that(dropped.is_set(), eq=True)
        finally:
            timer.cancel()

    @staticmethod
    def test_load_per_cpu_divides_by_the_host_cpus(tmp_path: Path) -> None:
        """A process limited to one CPU still reports the load per host CPU."""
        declared = 0.5
        environment = {
            **TestsFlextInfraGateAdmissionHolder.declare_load(tmp_path, declared),
            "PYTHON_CPU_COUNT": "1",
        }
        child = tm.ok(
            u.Cli.process_start(
                [
                    sys.executable,
                    "-m",
                    "tests.fixtures.gate_admission_holder",
                    "ratio",
                    str(tmp_path),
                    TestsFlextInfraGateAdmissionHolder.Mode.LOAD_RATIO.value,
                    "0",
                ],
                cwd=Path.cwd(),
                options=m.Cli.ProcessOptions(env=environment),
            )
        )
        tm.that(tm.ok(child.wait(timeout=_READY_SECONDS)), eq=0)
        measured = float((tmp_path / "ratio.ratio").read_text(encoding="utf-8"))
        tm.that(round(measured, _RATIO_DIGITS), eq=declared)

    @staticmethod
    def test_a_high_pressure_snapshot_makes_the_host_hot(
        tmp_path: Path,
    ) -> None:
        """A fresh high-pressure snapshot admits nobody; a normal one admits."""
        snapshot = tmp_path / "pressure.json"
        for level, hot in (("high", True), ("critical", True), ("normal", False)):
            snapshot.write_text(
                json.dumps({
                    "level": level,
                    "observed_at": datetime.now(UTC).isoformat(),
                    "valid_seconds": 3600,
                }),
                encoding="utf-8",
            )
            with _scoped_environment({
                c.Infra.GATE_ADMISSION_PRESSURE_FILE_ENV: str(snapshot)
            }):
                reason = u.Infra.gate_admission_hot(tmp_path)
            tm.that(reason is not None, eq=hot)

    @staticmethod
    def test_a_corrupt_snapshot_fails_loud_naming_its_path(tmp_path: Path) -> None:
        """A half-written snapshot is never admitted blindly: the error names it."""
        snapshot = tmp_path / "pressure.json"
        snapshot.write_text('{"level": "hi', encoding="utf-8")
        with (
            _scoped_environment({
                c.Infra.GATE_ADMISSION_PRESSURE_FILE_ENV: str(snapshot)
            }),
            flext_infra.FlextInfraTestRunner.nodes.raises(
                ValueError, match=str(snapshot)
            ),
        ):
            u.Infra.gate_admission_hot(tmp_path)

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("gate", "load"),
        [(c.Infra.VERB_CHECK, _IDLE), (c.Infra.VERB_TEST, _HOT)],
    )
    def test_one_run_per_host(
        cls, queue: Path, tmp_path: Path, gate: str, load: float
    ) -> None:
        """A live holder blocks a waiter, whatever the load."""
        _, lock = cls._plant_holder(queue, 1, pid=os.getpid())
        waiter = cls._waiter(tmp_path, gate)
        try:
            TestsFlextInfraGateAdmissionHolder.declare_load(tmp_path, load)
            cls._await_waiting(tmp_path, waiter)
            tm.that((tmp_path / f"{gate}.started").exists(), eq=False)
        finally:
            TestsFlextInfraGateAdmissionHolder.declare_load(tmp_path, _IDLE)
            os.close(lock)
            cls._stop(tmp_path, gate, waiter, await_admission=True)

    @classmethod
    def test_a_queued_ticket_outlives_the_declared_wait_and_is_admitted(
        cls, queue: Path, tmp_path: Path
    ) -> None:
        """The class wait no longer expires a queued ticket: a freed slot admits it."""
        declared = TestsFlextInfraGateAdmissionHolder.declare_load(tmp_path, _IDLE)
        variable = next(iter(declared))
        source = json.loads(declared[variable])["execution_budget"]["load_source"]
        _, lock = cls._plant_holder(queue, 1, pid=os.getpid())
        with _scoped_environment({
            variable: json.dumps({
                "execution_budget": {
                    "load_source": source,
                    "admission_wait_seconds": 1,
                },
            }),
        }):
            FlextInfraConfig.reset_for_testing()
            waiter = cls._waiter(tmp_path)
            try:
                cls._await_waiting(tmp_path, waiter)
                time.sleep(1.5)
                tm.that((tmp_path / "check.started").exists(), eq=False)
            finally:
                os.close(lock)
            try:
                cls._await_started(tmp_path, "check", waiter)
            finally:
                cls._stop(tmp_path, "check", waiter)
        FlextInfraConfig.reset_for_testing()

    @classmethod
    def test_hung_holder_is_expired_then_swept(
        cls, queue: Path, tmp_path: Path
    ) -> None:
        """A heartbeat past the budget is expired; the freed slot is swept."""
        child = cls._child(tmp_path)
        budget, grace = 10, 30
        ticket, lock = cls._plant_holder(
            queue,
            1,
            pid=child.pid,
            lease=(budget, grace, timedelta(seconds=budget + 1)),
            identity=(_start_ticks(child.pid), None),
        )
        waiter = cls._waiter(tmp_path)
        try:
            tm.that(tm.ok(child.wait(timeout=30)) != 0, eq=True)
        finally:
            os.close(lock)
            cls._stop(tmp_path, "check", waiter, await_admission=True)
        tm.that(ticket.exists(), eq=False)

    @classmethod
    def test_the_expiry_signal_is_sent_once(cls, queue: Path, tmp_path: Path) -> None:
        """No later poll signals the holder again inside the reserve."""
        child = cls._child(tmp_path, script=_COUNTING_CHILD)
        cls._await_ready(tmp_path)
        budget, grace = 10, 600
        ticket, lock = cls._plant_holder(
            queue,
            1,
            pid=child.pid,
            lease=(budget, grace, timedelta(seconds=budget + 1)),
            identity=(_start_ticks(child.pid), None),
        )
        waiter = cls._waiter(tmp_path)
        try:
            cls._await_condition(
                lambda: cls._read_ticket(ticket).expired_at is not None, "expiry"
            )
            time.sleep(
                2 * FlextInfraConfig.fetch_global().Infra.gate_admission.poll_seconds
            )
            tm.that((tmp_path / "log").read_text(encoding="utf-8"), eq="x")
            tm.that(child.poll() is None, eq=True)
        finally:
            os.close(lock)
            tm.ok(child.kill())
            tm.ok(child.wait(timeout=30))
            cls._stop(tmp_path, "check", waiter)

    @classmethod
    def test_holder_past_its_termination_reserve_loses_its_process_group(
        cls, queue: Path, tmp_path: Path
    ) -> None:
        """An expired holder past the reserve that leads its own group is killed."""
        child = cls._child(tmp_path)
        budget, grace = 10, 5
        _, lock = cls._plant_holder(
            queue,
            1,
            pid=child.pid,
            lease=(budget, grace, timedelta(seconds=budget + grace + 1)),
            identity=(
                _start_ticks(child.pid),
                timedelta(seconds=grace + 1),
            ),
        )
        waiter = cls._waiter(tmp_path)
        try:
            tm.that(tm.ok(child.wait(timeout=30)) != 0, eq=True)
        finally:
            os.close(lock)
            cls._stop(tmp_path, "check", waiter, await_admission=True)

    @classmethod
    def test_a_holder_in_a_shared_group_dies_alone_with_its_descendants(
        cls, queue: Path, tmp_path: Path
    ) -> None:
        """A holder that does not lead its group is killed without its sibling."""
        leader = cls._child(tmp_path, script=_SHARED_GROUP)
        cls._await_file(tmp_path / "grandchild")
        cls._await_file(tmp_path / "pids")
        holder, sibling = (
            int(item)
            for item in (tmp_path / "pids").read_text(encoding="utf-8").split()
        )
        grandchild = int((tmp_path / "grandchild").read_text(encoding="utf-8"))
        tm.that(os.getpgid(holder), eq=leader.pid)
        tm.that(holder != leader.pid, eq=True)
        budget, grace = 10, 5
        _, lock = cls._plant_holder(
            queue,
            1,
            pid=holder,
            lease=(budget, grace, timedelta(seconds=budget + grace + 1)),
            identity=(
                _start_ticks(holder),
                timedelta(seconds=grace + 1),
            ),
        )
        waiter = cls._waiter(tmp_path)
        try:
            cls._await_dead(holder)
            cls._await_dead(grandchild)
            tm.that(cls._is_dead(sibling), eq=False)
            tm.that(leader.poll() is None, eq=True)
        finally:
            os.close(lock)
            cls._stop(tmp_path, "check", waiter, await_admission=True)
            os.killpg(leader.pid, signal.SIGKILL)
            tm.ok(leader.wait(timeout=30))

    @classmethod
    def test_passing_the_deadline_expires_a_holder_with_a_young_heartbeat(
        cls, queue: Path, tmp_path: Path
    ) -> None:
        """``deadline_at`` alone sends the one expiry signal; that is intended."""
        child = cls._child(tmp_path, script=_COUNTING_CHILD)
        cls._await_ready(tmp_path)
        ticket, lock = cls._plant_holder(
            queue,
            1,
            pid=child.pid,
            lease=(600, 600, timedelta(seconds=1)),
            identity=(_start_ticks(child.pid), None),
        )
        cls._write_ticket(ticket, deadline_at=datetime.now(UTC) - timedelta(seconds=1))
        waiter = cls._waiter(tmp_path)
        try:
            cls._await_condition(
                lambda: cls._read_ticket(ticket).expired_at is not None, "expiry"
            )
            time.sleep(0.5)
            tm.that((tmp_path / "log").read_text(encoding="utf-8"), eq="x")
        finally:
            os.close(lock)
            tm.ok(child.kill())
            tm.ok(child.wait(timeout=30))
            cls._stop(tmp_path, "check", waiter)

    @classmethod
    def test_the_queue_lives_in_its_own_schema_directory(
        cls, queue: Path, tmp_path: Path
    ) -> None:
        """A writer of this schema creates no file in another schema's directory."""
        tm.that(queue.name, eq=f"v{c.Infra.GATE_ADMISSION_SCHEMA_VERSION}")
        legacy = queue.parent
        cls._wait_for_slot(tmp_path, _IDLE)
        tm.that(sorted(path.name for path in legacy.iterdir()), eq=[queue.name])
        tm.that(any(queue.iterdir()), eq=True)

    @classmethod
    def test_a_holder_that_exited_is_not_signalled_or_recorded(
        cls, queue: Path, tmp_path: Path
    ) -> None:
        """A recorded holder that no longer exists is skipped, never mismatched."""
        child = cls._child(tmp_path)
        started = _start_ticks(child.pid)
        budget, grace = 10, 5
        ticket, lock = cls._plant_holder(
            queue,
            1,
            pid=child.pid,
            lease=(budget, grace, timedelta(seconds=budget + grace + 1)),
            identity=(started, timedelta(seconds=grace + 1)),
        )
        tm.ok(child.kill())
        tm.ok(child.wait(timeout=30))
        waiter = cls._waiter(tmp_path)
        try:
            cls._await_waiting(tmp_path, waiter)
            time.sleep(
                2 * FlextInfraConfig.fetch_global().Infra.gate_admission.poll_seconds
            )
            record = cls._read_ticket(ticket)
            tm.that(record.mismatch_at is None, eq=True)
            tm.that(record.killed_at is None, eq=True)
        finally:
            os.close(lock)
            cls._stop(tmp_path, "check", waiter)

    @classmethod
    def test_the_sigkill_is_sent_once_to_a_holder_that_survives_it(
        cls, queue: Path, tmp_path: Path
    ) -> None:
        """A zombie holder keeps its slot but gets one recorded SIGKILL."""
        child = cls._child(tmp_path)
        budget, grace = 10, 2
        ticket, lock = cls._plant_holder(
            queue,
            1,
            pid=child.pid,
            lease=(budget, grace, timedelta(seconds=budget + grace + 1)),
            identity=(
                _start_ticks(child.pid),
                timedelta(seconds=grace + 1),
            ),
        )
        waiter = cls._waiter(tmp_path)
        try:
            # The child was killed but never reaped here: a zombie that still
            # answers to its pid, so later polls find it again; the single
            # kill is the one recorded before the first signal.
            cls._await_condition(
                lambda: cls._read_ticket(ticket).killed_at is not None, "kill"
            )
            killed = cls._read_ticket(ticket).killed_at
            cls._await_dead(child.pid)
            tm.that(cls._read_ticket(ticket).killed_at, eq=killed)
        finally:
            os.close(lock)
            tm.ok(child.wait(timeout=30))
            cls._stop(tmp_path, "check", waiter)

    @classmethod
    def test_a_reused_pid_is_never_signalled(cls, queue: Path, tmp_path: Path) -> None:
        """A pid with another start time than its ticket is never signalled."""
        child = cls._child(tmp_path)
        budget, grace = 10, 5
        started = _start_ticks(child.pid)
        ticket, lock = cls._plant_holder(
            queue,
            1,
            pid=child.pid,
            lease=(budget, grace, timedelta(seconds=budget + grace + 1)),
            identity=(started + 1, timedelta(seconds=grace + 1)),
        )
        waiter = cls._waiter(tmp_path)
        try:
            cls._await_condition(
                lambda: cls._read_ticket(ticket).mismatch_at is not None, "mismatch"
            )
            first = cls._read_ticket(ticket).mismatch_at
            time.sleep(
                2 * FlextInfraConfig.fetch_global().Infra.gate_admission.poll_seconds
            )
            tm.that(cls._read_ticket(ticket).mismatch_at, eq=first)
            tm.that(child.poll() is None, eq=True)
            tm.that(ticket.exists(), eq=True)
        finally:
            os.close(lock)
            tm.ok(child.kill())
            tm.ok(child.wait(timeout=30))
            cls._stop(tmp_path, "check", waiter)

    @classmethod
    def test_young_heartbeat_keeps_its_live_holder(
        cls, queue: Path, tmp_path: Path
    ) -> None:
        """A holder inside its run budget is never signalled."""
        child = cls._child(tmp_path)
        ticket, lock = cls._plant_holder(
            queue,
            1,
            pid=child.pid,
            lease=(600, 30, timedelta(seconds=1)),
            identity=(_start_ticks(child.pid), None),
        )
        waiter = cls._waiter(tmp_path)
        try:
            cls._await_waiting(tmp_path, waiter)
            time.sleep(
                2 * FlextInfraConfig.fetch_global().Infra.gate_admission.poll_seconds
            )
            tm.that(cls._read_ticket(ticket).expired_at, eq=None)
            tm.that(child.poll() is None, eq=True)
        finally:
            os.close(lock)
            tm.ok(child.kill())
            tm.ok(child.wait(timeout=30))
            cls._stop(tmp_path, "check", waiter)

    @classmethod
    def test_sweep_deletes_orphan_lock_files_not_held(
        cls, queue: Path, tmp_path: Path
    ) -> None:
        """Lock files that no flock holds and no ticket owns disappear."""
        orphan_lock = queue / (
            f"{7:020d}{c.Infra.GATE_ADMISSION_TICKET_SUFFIX}"
            f"{c.Infra.GATE_ADMISSION_LIVENESS_SUFFIX}"
        )
        orphan_lock.write_text("", encoding="utf-8")
        cls._wait_for_slot(tmp_path, _IDLE)
        tm.that(orphan_lock.exists(), eq=False)
        tm.that((queue / c.Infra.GATE_ADMISSION_QUEUE_LOCK).exists(), eq=True)


@pytest.mark.usefixtures("queue")
class TestsFlextInfraGateAdmissionClasses:
    """Prove the interactive class of ADR-032 amendment 2026-12-11 item 3."""

    @staticmethod
    def _fill(queue: Path, count: int, gate: str, first: int = 1) -> list[int]:
        """Plant ``count`` live holders of ``gate``.

        Returns:
            The held liveness descriptors.

        """
        return [
            TestsFlextInfraGateAdmissionHolder.plant(queue, sequence, gate)
            for sequence in range(first, first + count)
        ]

    @staticmethod
    def _admit(tmp_path: Path, verb: str) -> str:
        """Admit ``verb``'s route under the current marker.

        Returns:
            The admitted gate name.

        """
        gate = u.Infra.gate_admission_commit_gate(verb)
        with u.Infra.gate_admitted(gate, tmp_path, None) as ticket:
            return ticket.gate

    @classmethod
    def test_a_commit_hook_gate_is_admitted_on_a_hot_host_beside_full_batch_slots(
        cls, queue: Path, tmp_path: Path
    ) -> None:
        """Hot-host pressure and full batch slots leave the projected hook eligible."""
        infra = FlextInfraConfig.fetch_global().Infra
        TestsFlextInfraGateAdmissionHolder.declare_load(
            tmp_path, infra.execution_budget.load_per_cpu_ceiling + _HOT
        )
        tm.that(u.Infra.gate_admission_hot(queue) is not None, eq=True)
        spec = infra.gate_admission
        locks = cls._fill(queue, spec.capacity, c.Infra.VERB_CHECK_FULL)
        try:
            with _scoped_environment({
                **_hook_marker("interactive"),
                c.Infra.GATE_REPEAT_HOOK_STAGE_ENV: c.Infra.SETUP_PRE_COMMIT_STAGE,
            }):
                for verb in (c.Infra.VERB_CHECK, c.Infra.VERB_TEST):
                    tm.that(
                        cls._admit(tmp_path, verb),
                        eq=c.Infra.GATE_ADMISSION_INTERACTIVE_FORMS[verb],
                    )
        finally:
            for lock in locks:
                os.close(lock)

    @classmethod
    def test_a_batch_waiter_never_takes_an_interactive_slot(
        cls, queue: Path, tmp_path: Path
    ) -> None:
        """Free interactive slots do not admit batch work past full batch slots."""
        spec = FlextInfraConfig.fetch_global().Infra.gate_admission
        locks = cls._fill(queue, spec.capacity, c.Infra.VERB_CHECK_FULL)
        waiter = TestsFlextInfraGateAdmissionBudget._waiter(
            tmp_path, c.Infra.VERB_CHECK
        )
        try:
            with _scoped_environment(_hook_marker(None)):
                TestsFlextInfraGateAdmissionBudget._await_waiting(tmp_path, waiter)
                tm.that(
                    (tmp_path / f"{c.Infra.VERB_CHECK}.started").exists(), eq=False
                )
            for lock in locks:
                os.close(lock)
            locks.clear()
            TestsFlextInfraGateAdmissionBudget._await_started(
                tmp_path, c.Infra.VERB_CHECK, waiter
            )
        finally:
            for lock in locks:
                os.close(lock)
            TestsFlextInfraGateAdmissionBudget._stop(
                tmp_path, c.Infra.VERB_CHECK, waiter
            )

    @classmethod
    def test_a_full_interactive_class_bounds_the_hook_wait_only(
        cls, queue: Path, tmp_path: Path
    ) -> None:
        """Interactive holders at capacity hold the hook; batch is still admitted."""
        spec = FlextInfraConfig.fetch_global().Infra.gate_admission
        locks = cls._fill(
            queue, spec.interactive.capacity, c.Infra.GATE_ADMISSION_CHECK_COMMIT
        )
        with _scoped_environment(_hook_marker("interactive")):
            gate = u.Infra.gate_admission_commit_gate(c.Infra.VERB_TEST)
            waiter = TestsFlextInfraGateAdmissionBudget._waiter(tmp_path, gate)
            try:
                TestsFlextInfraGateAdmissionBudget._await_waiting(tmp_path, waiter)
                tm.that((tmp_path / f"{gate}.started").exists(), eq=False)
            finally:
                for lock in locks:
                    os.close(lock)
            TestsFlextInfraGateAdmissionBudget._await_started(tmp_path, gate, waiter)
            TestsFlextInfraGateAdmissionBudget._stop(tmp_path, gate, waiter)
        with _scoped_environment(_hook_marker(None)):
            tm.that(cls._admit(tmp_path, c.Infra.VERB_TEST), eq=c.Infra.VERB_TEST)

    @staticmethod
    def test_batch_work_under_the_hook_marker_fails_loud(tmp_path: Path) -> None:
        """A route without an interactive form cannot borrow the hook's class."""
        with (
            _scoped_environment(_hook_marker("interactive")),
            flext_infra.FlextInfraTestRunner.nodes.raises(
                ValueError, match="cannot take an interactive"
            ),
            u.Infra.gate_admitted(
                c.Infra.GATE_ADMISSION_MODIFICATION_FULL, tmp_path, None
            ),
        ):
            pass

    @staticmethod
    def test_an_unknown_class_marker_fails_loud() -> None:
        """A misspelled marker never falls back to a class."""
        with (
            _scoped_environment(_hook_marker("urgent")),
            flext_infra.FlextInfraTestRunner.nodes.raises(
                ValueError, match="names no admission class"
            ),
        ):
            u.Infra.gate_admission_class()

    @staticmethod
    def test_the_classes_never_exceed_the_parallelism_budget() -> None:
        """Raising either class's capacity past max_parallel fails at load."""
        declared = FlextInfraConfig.fetch_global().Infra
        raised = declared.gate_admission.model_copy(
            update={"capacity": declared.execution_budget.max_parallel}
        )
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match="exceeds execution_budget"
        ):
            type(declared).model_validate({
                **dict(declared),
                "gate_admission": raised,
            })


@pytest.mark.usefixtures("queue")
class TestsFlextInfraGateAdmissionPressureAbsence:
    """Prove ADR-032 amendment 2026-12-12: who consults the pressure snapshot."""

    @staticmethod
    def _runner(*, ci: bool) -> Mapping[str, str | None]:
        """Declare a CI runner (the remote marker) or a managed host (no marker).

        Returns:
            The declared CI variables, unset for a managed host.

        """
        make_ci = FlextInfraConfig.fetch_global().Infra.codegen.make.ci
        return {
            make_ci.variable: None,
            make_ci.remote_variable: make_ci.remote_value if ci else None,
        }

    @staticmethod
    def _declared_snapshot(tmp_path: Path) -> Path:
        """Resolve the declared snapshot path under the isolated state home.

        Returns:
            The path the admission reads without an override.

        """
        declared = FlextInfraConfig.fetch_global().Infra.codegen.make.admission
        return tmp_path / "state" / declared.pressure_file

    @classmethod
    def test_a_managed_host_warns_once_without_a_traceback(
        cls, queue: Path, tmp_path: Path, capfd: pytest.CaptureFixture[str]
    ) -> None:
        """An unexpected absence is one diagnostic WARNING, never an exception."""
        snapshot = cls._declared_snapshot(tmp_path)
        tm.that(snapshot.exists(), eq=False)
        with _scoped_environment(cls._runner(ci=False)):
            tm.that(u.Infra.gate_admission_hot(queue), eq=None)
            tm.that(u.Infra.gate_admission_hot(queue), eq=None)
        captured = capfd.readouterr()
        output = captured.out + captured.err
        tm.that(output.count(f"host pressure snapshot {snapshot} is missing"), eq=1)
        tm.that("Traceback" in output, eq=False)
        tm.that("FileNotFoundError" in output, eq=False)

    @classmethod
    def test_a_ci_runner_does_not_consult_the_snapshot(
        cls, queue: Path, tmp_path: Path, capfd: pytest.CaptureFixture[str]
    ) -> None:
        """Absent by design on a CI runner: no warning, and no read of the file."""
        snapshot = cls._declared_snapshot(tmp_path)
        with _scoped_environment(cls._runner(ci=True)):
            tm.that(u.Infra.gate_admission_hot(queue), eq=None)
            snapshot.parent.mkdir(parents=True, exist_ok=True)
            snapshot.write_text(
                json.dumps({
                    "level": "critical",
                    "observed_at": datetime.now(UTC).isoformat(),
                    "valid_seconds": 3600,
                }),
                encoding="utf-8",
            )
            tm.that(u.Infra.gate_admission_hot(queue), eq=None)
            override = {c.Infra.GATE_ADMISSION_PRESSURE_FILE_ENV: str(snapshot)}
            with _scoped_environment(override):
                tm.that(u.Infra.gate_admission_hot(queue), eq="host pressure critical")
            TestsFlextInfraGateAdmissionHolder.declare_load(tmp_path, _HOT)
            tm.that(u.Infra.gate_admission_hot(queue) is not None, eq=True)
        captured = capfd.readouterr()
        tm.that("host pressure snapshot" in captured.out + captured.err, eq=False)
        tm.that((queue / c.Infra.GATE_ADMISSION_WARNED_FILE).exists(), eq=False)


class TestsFlextInfraGateAdmissionDuplicate:
    """Prove the duplicate-enqueue refusal of ADR-032 amendment 2026-12-10."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("held", "attempted"),
        [
            (c.Infra.VERB_CHECK, c.Infra.VERB_CHECK),
            (c.Infra.VERB_CHECK, c.Infra.VERB_TEST),
            (c.Infra.GATE_ADMISSION_CHECK_CONVERGING, c.Infra.VERB_CHECK_FULL),
        ],
    )
    def test_a_second_enqueue_of_the_repository_is_refused_for_any_gate(
        queue: Path, tmp_path: Path, held: str, attempted: str
    ) -> None:
        """A second live ticket of the repository is refused, whatever its gate."""
        lock = TestsFlextInfraGateAdmissionHolder.plant(
            queue, 1, held, repository=tmp_path, admitted=False
        )
        try:
            with (
                flext_infra.FlextInfraTestRunner.nodes.raises(
                    RuntimeError,
                    match=(
                        f"live ticket {1:020d}"
                        f"{c.Infra.GATE_ADMISSION_TICKET_SUFFIX} "
                        f"\\({held} pid {os.getpid()}"
                    ),
                ),
                u.Infra.gate_admitted(attempted, tmp_path, None),
            ):
                pass
        finally:
            os.close(lock)
        tm.that(len(list(queue.glob(f"*{c.Infra.GATE_ADMISSION_TICKET_SUFFIX}"))), eq=1)
