"""Gate admission under the execution budget (operator order 2026-12-10).

Every case isolates the queue inside ``tmp_path`` (``XDG_STATE_HOME``), injects
the kernel pressure through the real ``kernel_pressure_root`` setting and plants
holders as ticket files whose liveness locks the test holds, so no real host pressure
decides a result.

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

from tests import FlextInfraConfig, FlextInfraTestRunner, c, m, p, tm, u
from tests.fixtures import TestsFlextInfraGateAdmissionHolder

pytestmark = FlextInfraTestRunner.nodes.mark.slow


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


def _release_holder(tmp_path: Path, name: str = "waiter") -> None:
    """Release one real holder through its declared marker."""
    (tmp_path / f"{name}.release").write_text("1", encoding="utf-8")


def _finish_holder(
    waiter: p.Cli.ManagedProcess,
    started: Path,
) -> None:
    """Require the waiter's admission, then release and reap it."""
    deadline = time.monotonic() + _READY_SECONDS
    stderr = started.with_name(started.name.removesuffix(".started") + ".stderr")
    queued = started.parent / "state" / "flext" / "gate-admission"
    while not started.exists():
        tm.that(
            time.monotonic() < deadline,
            eq=True,
            msg="\n".join(
                path.read_text(encoding="utf-8")
                for path in sorted(queued.rglob("*.json"))
            )
            + (stderr.read_text(encoding="utf-8") if stderr.exists() else ""),
        )
        time.sleep(0.05)
    release = started.with_name(started.name.removesuffix(".started") + ".release")
    release.write_text("1", encoding="utf-8")
    tm.that(tm.ok(waiter.wait(timeout=_READY_SECONDS)), eq=0)


@FlextInfraTestRunner.nodes.fixture
def queue(tmp_path: Path) -> Generator[Path]:
    """Isolate the admission queue in ``tmp_path`` and declare an idle host.

    The real ``kernel_pressure_root`` setting points at files the test writes, and
    the CI markers are cleared.

    Yields:
        The isolated queue directory.

    """
    state_home = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state"))
    with _scoped_environment({
        **TestsFlextInfraGateAdmissionHolder.declare_pressure(tmp_path, 0.0),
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


def _close_all_later(locks: list[int], delay: float = 1.0) -> None:
    """Close every planted liveness lock from one timer."""

    def close() -> None:
        for lock in locks:
            os.close(lock)

    threading.Timer(delay, close).start()


def _start_ticks(pid: int) -> int:
    """Read field 22 of ``/proc/<pid>/stat`` (the process start time).

    Returns:
        The start time in clock ticks since boot.

    """
    stat = Path("/proc", str(pid), "stat").read_text(encoding="utf-8")
    return int(stat.rpartition(")")[2].split()[c.Infra.PROC_STAT_START_INDEX])


_HOT = 100.0
_IDLE = 0.0
_WAIT_SECONDS = 1.0
_CHILD_SECONDS = "15"
_READY_SECONDS = 20.0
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


def _run_test_route(
    project: Path,
    verb: str,
    *arguments: str,
    expected_exit: int = 0,
) -> str:
    """Run a public test route over a governed standalone project.

    Returns:
        The route diagnostics after checking its native exit.

    """
    u.Tests.write_project_beads_config(project, "runner-sample")
    u.Tests.git_bootstrap(
        project,
        (
            "remote",
            "set-url",
            c.Infra.GIT_ORIGIN,
            u.Tests.WorktreeFixture.governed_repository_url("runner-sample"),
        ),
    )
    completed = tm.ok(
        u.Cli.run(
            [
                sys.executable,
                "-m",
                "flext_infra",
                "workspace",
                verb,
                "--repository-root",
                str(project),
                "--scope",
                c.Infra.CodegenConformScope.SELF.value,
                *arguments,
            ],
            m.Cli.RunRequest(check=False, cwd=project),
        )
    )
    diagnostic = completed.stdout + completed.stderr
    tm.that(completed.exit_code, eq=expected_exit, msg=diagnostic)
    return diagnostic


def _hook_marker(admission_class: str | None) -> Mapping[str, str | None]:
    """Declare the commit hook's admission class marker the way the hook does.

    Returns:
        The declared hook variable bound to ``admission_class`` (unset for none).

    """
    variable = FlextInfraConfig.fetch_global().Infra.codegen.make.admission
    return {variable.hook_admission.variable: admission_class}


@FlextInfraTestRunner.nodes.mark.usefixtures("queue")
class TestsFlextInfraGateAdmissionBudget:
    """Prove one run per host, the obedient wait, safe holder expiry and the sweep."""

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
    def _await_condition(condition: Callable[[], bool], label: str) -> None:
        """Wait until ``condition`` holds, bounded by the ready window."""
        deadline = time.monotonic() + _READY_SECONDS
        while not condition():
            tm.that(time.monotonic() < deadline, eq=True, msg=label)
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
    def _wait_for_slot(
        tmp_path: Path,
        pressure: float,
        gate: str = "check",
    ) -> None:
        """Queue one read-only gate behind the planted holders; return if admitted."""
        TestsFlextInfraGateAdmissionHolder.declare_pressure(tmp_path, pressure)
        with u.Infra.gate_admitted(gate, tmp_path, None):
            return

    @classmethod
    def _start_waiter(
        cls,
        tmp_path: Path,
        pressure: float,
        name: str = "waiter",
    ) -> tuple[p.Cli.ManagedProcess, Path]:
        """Queue one real holder that records its admission in ``<name>.started``.

        The waiter is a real subprocess running the gate owner: a thread
        cannot own a process deadline (``process_deadline_scope`` refuses off
        the main interpreter thread), so a blocked route is observed through
        the files it writes.

        Returns:
            The running waiter and its admission marker path.

        """
        TestsFlextInfraGateAdmissionHolder.declare_pressure(tmp_path, pressure)
        waiter = tm.ok(
            u.Cli.process_start(
                [
                    sys.executable,
                    "-m",
                    "tests.fixtures.gate_admission_holder",
                    name,
                    str(tmp_path),
                    TestsFlextInfraGateAdmissionHolder.Mode.HOLD,
                    "3600",
                ],
                cwd=Path.cwd(),
                start_new_session=True,
                options=m.Cli.ProcessOptions(
                    remove_env_keys=[c.Infra.GATE_ADMISSION_TICKET_ENV],
                    stderr_file=tmp_path / f"{name}.stderr",
                ),
            )
        )
        return waiter, tmp_path / f"{name}.started"

    @staticmethod
    def test_a_hot_host_holds_a_batch_waiter_until_the_host_cools(
        tmp_path: Path,
    ) -> None:
        """Pressure above a ceiling holds a waiter even with no holder."""
        waiter, started = TestsFlextInfraGateAdmissionBudget._start_waiter(
            tmp_path, _HOT
        )
        tm.that(u.Infra.gate_admission_hot(tmp_path) is not None, eq=True)
        time.sleep(_WAIT_SECONDS)
        tm.that(started.exists(), eq=False)
        TestsFlextInfraGateAdmissionHolder.declare_pressure(tmp_path, _IDLE)
        tm.that(u.Infra.gate_admission_hot(tmp_path), eq=None)
        TestsFlextInfraGateAdmissionBudget._await_file(started)
        _release_holder(tmp_path, "waiter")
        tm.that(tm.ok(waiter.wait(timeout=_READY_SECONDS)), eq=0)

    @staticmethod
    def test_idle_progress_requires_current_normal_pressure(tmp_path: Path) -> None:
        """Authorize one idle start on a hot host only with current normal pressure."""
        snapshot = tmp_path / "pressure.json"
        TestsFlextInfraGateAdmissionHolder.declare_pressure(tmp_path, _HOT)
        with _scoped_environment({
            c.Infra.GATE_ADMISSION_PRESSURE_FILE_ENV: str(snapshot)
        }):
            tm.that(
                u.Infra.gate_admission_hot(tmp_path, idle=True) is not None, eq=True
            )
            for level, offset in (
                ("high", 0),
                ("critical", 0),
                ("normal", -7200),
                ("normal", 7200),
                ("normal", 0),
            ):
                observed = datetime.now(UTC) + timedelta(seconds=offset)
                snapshot.write_text(
                    json.dumps({
                        "level": level,
                        "observed_at": observed.isoformat(),
                        "valid_seconds": 3600,
                    }),
                    encoding="utf-8",
                )
                tm.that(u.Infra.gate_admission_hot(tmp_path) is not None, eq=True)
                tm.that(
                    u.Infra.gate_admission_hot(tmp_path, idle=True) is None,
                    eq=level == "normal" and offset == 0,
                )
            TestsFlextInfraGateAdmissionBudget._wait_for_slot(tmp_path, _HOT)

    @staticmethod
    def test_the_pre_commit_hook_is_admitted_on_a_hot_host(
        tmp_path: Path,
    ) -> None:
        """The projected pre-commit stage skips the hot check."""
        wait = TestsFlextInfraGateAdmissionBudget._wait_for_slot
        for gate in ("check", "tests"):
            with _scoped_environment({
                c.Infra.GATE_REPEAT_HOOK_STAGE_ENV: c.Infra.SETUP_PRE_COMMIT_STAGE
            }):
                wait(tmp_path, _HOT, gate=gate)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("cpu", "disk", "reason"),
        [
            (0.0, 0.0, None),
            (1.0, 0.0, "host cpu pressure"),
            (0.0, 1.0, "host io pressure"),
        ],
    )
    def test_cpu_or_disk_pressure_alone_makes_the_host_hot(
        tmp_path: Path, cpu: float, disk: float, reason: str | None
    ) -> None:
        """At both ceilings the host is not hot; above either one it is."""
        budget = FlextInfraConfig.fetch_global().Infra.execution_budget
        TestsFlextInfraGateAdmissionHolder.declare_pressure(
            tmp_path,
            budget.cpu_pressure_ceiling + cpu,
            budget.io_pressure_ceiling + disk,
        )
        hot = u.Infra.gate_admission_hot(tmp_path)
        tm.that((hot or "").startswith(reason or ""), eq=True)
        tm.that(hot is None, eq=reason is None)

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
            FlextInfraTestRunner.nodes.raises(ValueError, match=str(snapshot)),
        ):
            u.Infra.gate_admission_hot(tmp_path)

    @classmethod
    def test_one_run_per_host(cls, queue: Path, tmp_path: Path) -> None:
        """A live holder blocks a waiter, whatever the pressure, until it leaves."""
        cls._wait_for_slot(tmp_path, _IDLE)
        _, lock = cls._plant_holder(queue, 1, pid=os.getpid())
        waiter, started = cls._start_waiter(tmp_path, _IDLE)
        try:
            time.sleep(_WAIT_SECONDS)
            tm.that(started.exists(), eq=False)
        finally:
            os.close(lock)
        _finish_holder(waiter, started)

    @classmethod
    def test_hung_holder_is_expired_then_swept(
        cls, queue: Path, tmp_path: Path
    ) -> None:
        """A heartbeat past the budget records expired_at; the freed slot is swept."""
        child = cls._child(tmp_path)
        budget, grace = 1, 1
        ticket, lock = cls._plant_holder(
            queue,
            1,
            pid=child.pid,
            lease=(budget, grace, timedelta(seconds=budget + 1)),
            identity=(_start_ticks(child.pid), None),
        )
        try:
            waiter, _started = cls._start_waiter(tmp_path, _IDLE)
            cls._await_condition(
                lambda: cls._read_ticket(ticket).expired_at is not None, "expiry"
            )
            tm.that(tm.ok(child.wait(timeout=30)) != 0, eq=True)
        finally:
            os.close(lock)
            _release_holder(tmp_path, "waiter")
            tm.that(tm.ok(waiter.wait(timeout=_READY_SECONDS)), eq=0)
        cls._wait_for_slot(tmp_path, _IDLE)
        tm.that(ticket.exists(), eq=False)

    @classmethod
    def test_the_expiry_signal_is_sent_once(cls, queue: Path, tmp_path: Path) -> None:
        """No later waiter signals the holder again inside the reserve."""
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
        try:
            waiter, started = cls._start_waiter(tmp_path, _IDLE)
            cls._await_condition(
                lambda: cls._read_ticket(ticket).expired_at is not None, "expiry"
            )
            time.sleep(0.5)
            tm.that((tmp_path / "log").read_text(encoding="utf-8"), eq="x")
            tm.that(child.poll() is None, eq=True)
        finally:
            os.close(lock)
        _finish_holder(waiter, started)
        tm.ok(child.kill())
        tm.ok(child.wait(timeout=30))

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
        try:
            waiter, _started = cls._start_waiter(tmp_path, _IDLE)
            tm.that(tm.ok(child.wait(timeout=30)) != 0, eq=True)
        finally:
            os.close(lock)
            _release_holder(tmp_path, "waiter")
            tm.that(tm.ok(waiter.wait(timeout=_READY_SECONDS)), eq=0)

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
        try:
            waiter, _started = cls._start_waiter(tmp_path, _IDLE)
            cls._await_dead(holder)
            cls._await_dead(grandchild)
            tm.that(cls._is_dead(sibling), eq=False)
            tm.that(leader.poll() is None, eq=True)
        finally:
            os.close(lock)
            _release_holder(tmp_path, "waiter")
            tm.that(tm.ok(waiter.wait(timeout=_READY_SECONDS)), eq=0)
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
        try:
            waiter, _started = cls._start_waiter(tmp_path, _IDLE)
            cls._await_condition((tmp_path / "log").exists, "expiry signal")
            tm.that((tmp_path / "log").read_text(encoding="utf-8"), eq="x")
            tm.that(cls._read_ticket(ticket).expired_at is not None, eq=True)
        finally:
            os.close(lock)
            _release_holder(tmp_path, "waiter")
            tm.that(tm.ok(waiter.wait(timeout=_READY_SECONDS)), eq=0)
            tm.ok(child.kill())
            tm.ok(child.wait(timeout=30))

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
        try:
            waiter, marker = cls._start_waiter(tmp_path, _IDLE)
            time.sleep(_WAIT_SECONDS)
            tm.that(marker.exists(), eq=False)
            record = cls._read_ticket(ticket)
            tm.that(record.mismatch_at is None, eq=True)
            tm.that(record.killed_at is None, eq=True)
        finally:
            os.close(lock)
            _finish_holder(waiter, marker)

    @classmethod
    def test_the_sigkill_is_sent_once_to_a_holder_that_survives_it(
        cls, queue: Path, tmp_path: Path
    ) -> None:
        """A zombie holder keeps its slot but gets one recorded SIGKILL."""
        child = cls._child(tmp_path)
        budget, grace = 10, 5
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
        try:
            waiter, _started = cls._start_waiter(tmp_path, _IDLE)
            # The child was killed but never reaped here: a zombie that still
            # answers to its pid, so later waiters find it again; the single
            # kill is the one recorded before the first signal.
            cls._await_condition(
                lambda: cls._read_ticket(ticket).killed_at is not None, "kill"
            )
            killed = cls._read_ticket(ticket).killed_at
            tm.that(killed is not None, eq=True)
            # The process object proves the kill; /proc/<pid> alone races
            # with a pid reused elsewhere on this host. Delivery is not
            # synchronous with the recorded signal, so it is awaited.
            cls._await_condition(lambda: child.poll() is not None, "termination")
            time.sleep(0.5)
            tm.that(cls._read_ticket(ticket).killed_at, eq=killed)
        finally:
            os.close(lock)
            _release_holder(tmp_path, "waiter")
            tm.that(tm.ok(waiter.wait(timeout=_READY_SECONDS)), eq=0)
            tm.ok(child.wait(timeout=30))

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
        try:
            waiter, _started = cls._start_waiter(tmp_path, _IDLE)
            cls._await_condition(
                lambda: cls._read_ticket(ticket).mismatch_at is not None, "mismatch"
            )
            first = cls._read_ticket(ticket).mismatch_at
            tm.that(first is not None, eq=True)
            time.sleep(0.5)
            tm.that(cls._read_ticket(ticket).mismatch_at, eq=first)
            tm.that(child.poll() is None, eq=True)
            tm.that(ticket.exists(), eq=True)
        finally:
            os.close(lock)
            _release_holder(tmp_path, "waiter")
            tm.that(tm.ok(waiter.wait(timeout=_READY_SECONDS)), eq=0)
            tm.ok(child.kill())
            tm.ok(child.wait(timeout=30))

    @classmethod
    def test_young_heartbeat_keeps_its_live_holder(
        cls, queue: Path, tmp_path: Path
    ) -> None:
        """A holder inside its run budget is never signalled."""
        child = cls._child(tmp_path)
        _, lock = cls._plant_holder(
            queue,
            1,
            pid=child.pid,
            lease=(600, 30, timedelta(seconds=1)),
            identity=(_start_ticks(child.pid), None),
        )
        try:
            waiter, started = cls._start_waiter(tmp_path, _IDLE)
            time.sleep(_WAIT_SECONDS)
            tm.that(started.exists(), eq=False)
            tm.that(child.poll() is None, eq=True)
        finally:
            os.close(lock)
            _finish_holder(waiter, started)
            tm.ok(child.kill())
            tm.ok(child.wait(timeout=30))

    @staticmethod
    def test_a_bounded_suite_route_declares_a_run_budget() -> None:
        """Sum the selected project clocks and reserve the longest shutdown."""
        policy = FlextInfraConfig.fetch_global().Infra.tooling.tools.pytest
        policies = (
            policy.model_copy(
                update={
                    "run_timeout_seconds": 267,
                    "harness_run_timeout_seconds": 333,
                    "termination_grace_seconds": 10,
                }
            ),
            policy.model_copy(
                update={
                    "run_timeout_seconds": 251,
                    "harness_run_timeout_seconds": 301,
                    "termination_grace_seconds": 11,
                }
            ),
        )
        mode = c.Infra.PytestExecutionMode
        for execution_mode, selected, deadline in (
            (mode.GLOBAL_INCREMENTAL, False, 529),
            (mode.GLOBAL_INCREMENTAL, True, 529),
            (mode.FULL, True, 529),
            (mode.HARNESS, False, 645),
        ):
            budget = tm.not_none(
                u.Infra.gate_admission_suite_budget(
                    execution_mode,
                    policies,
                    selected=selected,
                )
            )
            tm.that(budget.budget_seconds, eq=deadline)
            tm.that(budget.grace_seconds, eq=11)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("verb", "selection", "budget", "grace"),
        (
            (c.Infra.VERB_TEST, (), 278, 11),
            (c.Infra.VERB_TEST_FULL, ("--tests", "tests/test_runtime.py"), 278, 11),
            (c.Infra.VERB_TEST_FULL, (), None, None),
        ),
        ids=("incremental-collection-error", "bounded-file", "unbounded-population"),
    )
    def test_workspace_admission_respects_the_execution_mode(
        cached_runner_project: Path,
        verb: str,
        selection: tuple[str, ...],
        budget: int | None,
        grace: int | None,
    ) -> None:
        """Observe bounded tickets before real collection failures reach the CLI.

        The complete population without explicit selection runs a healthy suite
        to prove that its admission ticket has no deadline.
        """
        tooling = cached_runner_project / "config" / "tooling.yaml"
        tooling.parent.mkdir(exist_ok=True)
        tooling.write_text(
            "Infra:\n"
            "  tooling:\n"
            "    tools:\n"
            "      pytest:\n"
            "        run-timeout-seconds: 267\n"
            "        termination-grace-seconds: 11\n"
            "        parallel-workers: 1\n",
            encoding="utf-8",
        )
        observed = cached_runner_project.parent / "ticket.json"
        imports = "import os\nimport pathlib\n\n"
        read_ticket = (
            f"    ticket = os.environ[{c.Infra.GATE_ADMISSION_TICKET_ENV!r}]\n"
            f"    pathlib.Path({str(observed)!r}).write_bytes(\n"
            "        pathlib.Path(ticket).read_bytes()\n"
            "    )\n"
        )
        fixture = cached_runner_project / "tests" / "test_runtime.py"
        bounded = budget is not None
        expected_exit = int(c.Infra.PytestExitCode.OK)
        if bounded:
            (cached_runner_project / "conftest.py").write_text(
                imports + "def pytest_sessionstart(session):\n" + read_ticket,
                encoding="utf-8",
            )
            fixture.write_text(
                "import flext_absent_admission_test_dependency\n", encoding="utf-8"
            )
            expected_exit = (
                1 if verb == c.Infra.VERB_TEST else c.Infra.PytestExitCode.INTERRUPTED
            )
        else:
            fixture.write_text(
                imports + "def test_ticket() -> None:\n" + read_ticket, encoding="utf-8"
            )
        diagnostic = _run_test_route(
            cached_runner_project,
            verb,
            *selection,
            expected_exit=expected_exit,
        )
        if bounded:
            tm.that(
                "No module named 'flext_absent_admission_test_dependency'"
                in diagnostic,
                eq=True,
            )
            make = FlextInfraConfig.fetch_global().Infra.codegen.make
            reports = make.testmon_cache.reports_directory
            receipt = (
                "selection-outcome.json"
                if verb == c.Infra.VERB_TEST
                else "suite-outcome.json"
            )
            outcome_path = next((cached_runner_project / reports).glob(f"*/{receipt}"))
            outcome = m.Cli.ProcessOutcome.model_validate_json(
                outcome_path.read_bytes()
            )
            tm.that(outcome.raw_return_code, eq=c.Infra.PytestExitCode.INTERRUPTED)
        ticket = m.Infra.GateTicket.model_validate_json(observed.read_bytes())
        tm.that(ticket.gate, eq=verb)
        tm.that(ticket.budget_seconds, eq=budget)
        tm.that(ticket.grace_seconds, eq=grace)
        tm.that(ticket.deadline_at is None, eq=budget is None)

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


@FlextInfraTestRunner.nodes.mark.usefixtures("queue")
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
        """Admit ``verb``'s route under the current marker within the short wait.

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
        TestsFlextInfraGateAdmissionHolder.declare_pressure(tmp_path, _HOT)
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
    def test_an_explicit_selection_runs_on_a_hot_host_beside_full_batch_slots(
        cls, queue: Path, tmp_path: Path, cached_runner_project: Path
    ) -> None:
        """The public tests route starts a selection without a ticket or a wait."""
        infra = FlextInfraConfig.fetch_global().Infra
        selected = cached_runner_project / "tests" / "test_light.py"
        selected.write_text(
            "import os\n\n\n"
            "def test_light() -> None:\n"
            f"    assert {c.Infra.GATE_ADMISSION_TICKET_ENV!r} not in os.environ\n",
            encoding="utf-8",
        )
        TestsFlextInfraGateAdmissionHolder.declare_pressure(tmp_path, _HOT)
        spec = infra.gate_admission
        locks = cls._fill(queue, spec.capacity, c.Infra.VERB_CHECK_FULL)
        try:
            _run_test_route(
                cached_runner_project,
                infra.codegen.make.admission.light_test_verb,
                "--tests",
                str(selected.relative_to(cached_runner_project)),
            )
        finally:
            for lock in locks:
                os.close(lock)
        sequence = (queue / c.Infra.GATE_ADMISSION_SEQUENCE_FILE).read_text("utf-8")
        tm.that(int(sequence), eq=spec.capacity)

    @staticmethod
    def test_a_failed_selection_under_the_hook_restores_its_ancestor_ticket(
        tmp_path: Path,
    ) -> None:
        """A light run takes no interactive ticket and gives its ancestor's back."""
        ancestor = str(tmp_path / "ancestor.json")
        variable = c.Infra.GATE_ADMISSION_TICKET_ENV

        def fail_selected() -> None:
            with u.Infra.gate_admitted_tests(
                c.Infra.VERB_TEST, tmp_path, None, selection=True
            ) as ticket:
                tm.that(ticket, none=True)
                tm.that(variable in os.environ, eq=False)
                msg = "selected test failed"
                raise RuntimeError(msg)

        with _scoped_environment({**_hook_marker("interactive"), variable: ancestor}):
            with FlextInfraTestRunner.nodes.raises(
                RuntimeError, match="selected test failed"
            ):
                fail_selected()
            tm.that(os.environ[variable], eq=ancestor)

    @classmethod
    def _waiting_holder(
        cls,
        tmp_path: Path,
        gate: str,
    ) -> tuple[p.Cli.ManagedProcess, Path]:
        """Start one real gate waiter for ``gate`` and return its marker path.

        Returns:
            The running waiter and the ``<gate>.started`` marker it writes once
            admitted.

        """
        waiter = tm.ok(
            u.Cli.process_start(
                [
                    sys.executable,
                    "-m",
                    "tests.fixtures.gate_admission_holder",
                    gate,
                    str(tmp_path),
                    TestsFlextInfraGateAdmissionHolder.Mode.HOLD,
                    "3600",
                ],
                cwd=Path.cwd(),
                start_new_session=True,
                options=m.Cli.ProcessOptions(
                    remove_env_keys=[c.Infra.GATE_ADMISSION_TICKET_ENV]
                ),
            )
        )
        return waiter, tmp_path / f"{gate}.started"

    @classmethod
    def test_a_batch_waiter_never_takes_an_interactive_slot(
        cls, queue: Path, tmp_path: Path
    ) -> None:
        """Free interactive slots do not admit batch work past full batch slots."""
        spec = FlextInfraConfig.fetch_global().Infra.gate_admission
        locks = cls._fill(queue, spec.capacity, c.Infra.VERB_CHECK_FULL)
        gate = u.Infra.gate_admission_commit_gate(c.Infra.VERB_CHECK)
        waiter, marker = cls._waiting_holder(tmp_path, gate)
        try:
            time.sleep(_WAIT_SECONDS)
            tm.that(marker.exists(), eq=False)
        finally:
            for lock in locks:
                os.close(lock)
        _finish_holder(waiter, marker)

    @classmethod
    def test_a_full_interactive_class_holds_the_hook_wait_only(
        cls, queue: Path, tmp_path: Path
    ) -> None:
        """Interactive holders at capacity hold the hook; batch is still admitted."""
        spec = FlextInfraConfig.fetch_global().Infra.gate_admission
        locks = cls._fill(
            queue, spec.interactive.capacity, c.Infra.GATE_ADMISSION_CHECK_COMMIT
        )
        with _scoped_environment(_hook_marker("interactive")):
            gate = u.Infra.gate_admission_commit_gate(c.Infra.VERB_TEST)
        # One lane holds one ticket: the hook waits in its own lane, so the
        # batch admit below is a different lane, never a duplicate enqueue.
        hook_root = tmp_path / "hook-lane"
        hook_root.mkdir()
        waiter, marker = cls._waiting_holder(hook_root, gate)
        try:
            time.sleep(_WAIT_SECONDS)
            tm.that(marker.exists(), eq=False)
            with _scoped_environment(_hook_marker(None)):
                tm.that(cls._admit(tmp_path, c.Infra.VERB_TEST), eq=c.Infra.VERB_TEST)
        finally:
            for lock in locks:
                os.close(lock)
        _finish_holder(waiter, marker)

    @classmethod
    def test_a_running_commit_never_starves_batch_work_on_a_hot_host(
        cls, queue: Path, tmp_path: Path
    ) -> None:
        """On a hot host with normal pressure, one batch run starts beside a commit."""
        snapshot = tmp_path / "pressure.json"
        snapshot.write_text(
            json.dumps({
                "level": "normal",
                "observed_at": datetime.now(UTC).isoformat(),
                "valid_seconds": 3600,
            }),
            encoding="utf-8",
        )
        commit = TestsFlextInfraGateAdmissionHolder.plant(
            queue, 1, c.Infra.GATE_ADMISSION_CHECK_COMMIT
        )
        try:
            with _scoped_environment({
                **_hook_marker(None),
                c.Infra.GATE_ADMISSION_PRESSURE_FILE_ENV: str(snapshot),
            }):
                TestsFlextInfraGateAdmissionHolder.declare_pressure(tmp_path, _HOT)
                tm.that(
                    cls._admit(tmp_path, c.Infra.VERB_CHECK),
                    eq=c.Infra.VERB_CHECK,
                )
        finally:
            os.close(commit)

    @staticmethod
    def test_batch_work_under_the_hook_marker_fails_loud(tmp_path: Path) -> None:
        """A route without an interactive form cannot borrow the hook's class."""
        with (
            _scoped_environment(_hook_marker("interactive")),
            FlextInfraTestRunner.nodes.raises(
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
            FlextInfraTestRunner.nodes.raises(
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
        with FlextInfraTestRunner.nodes.raises(
            ValueError, match="exceeds execution_budget"
        ):
            type(declared).model_validate({
                **dict(declared),
                "gate_admission": raised,
            })


class TestsFlextInfraGateAdmissionStateRoot:
    """The Python and Make readers resolve one state root (flext-yphfx)."""

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("declared", "expected"),
        [
            ("/flext state", Path("/flext state")),
            ("relative", Path.home() / ".local" / "state"),
            ("", Path.home() / ".local" / "state"),
        ],
        ids=["absolute", "relative", "empty"],
    )
    def test_make_and_the_queue_share_the_platform_state_root(
        declared: str, expected: Path
    ) -> None:
        """A relative ``XDG_STATE_HOME`` is invalid, so both fall back to HOME."""
        environment = {"XDG_STATE_HOME": declared}
        project = tm.not_none(u.Infra.project_root(Path(__file__)))
        database = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "--print-data-base", "--dry-run", "help"],
                cwd=project,
                env=environment,
            )
        )
        tm.that(database.stdout.splitlines(), has=f"FLEXT_STATE_HOME := {expected}")
        with _scoped_environment(environment):
            tm.that(
                u.Infra.gate_admission_root(),
                eq=expected.joinpath(*c.Infra.GATE_ADMISSION_STATE_PARTS),
            )


@FlextInfraTestRunner.nodes.mark.usefixtures("queue")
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

    @staticmethod
    def test_a_host_without_kernel_pressure_fails_loud(tmp_path: Path) -> None:
        """An unreadable measure is never taken for an idle host."""
        TestsFlextInfraGateAdmissionHolder.declare_pressure(tmp_path, _IDLE)
        (tmp_path / "kernel-pressure" / "io").unlink()
        with FlextInfraTestRunner.nodes.raises(FileNotFoundError):
            u.Infra.gate_admission_hot(tmp_path)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "content",
        [
            "",
            "0.50 0.40 0.30 1/1 1\n",
            "some avg10=nan avg60=0.00\n",
            "full avg10=0.00 avg60=0.00\n",
        ],
    )
    def test_a_malformed_kernel_pressure_fails_loud(
        tmp_path: Path, content: str
    ) -> None:
        """A file in another format names itself and never reads as idle."""
        TestsFlextInfraGateAdmissionHolder.declare_pressure(tmp_path, _IDLE)
        pressure = tmp_path / "kernel-pressure" / "io"
        pressure.write_text(content, encoding="utf-8")
        with FlextInfraTestRunner.nodes.raises(ValueError, match=str(pressure)):
            u.Infra.gate_admission_hot(tmp_path)

    @classmethod
    def test_a_managed_host_warns_once_without_a_traceback(
        cls,
        queue: Path,
        tmp_path: Path,
        capfd: FlextInfraTestRunner.nodes.CaptureFixture[str],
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
        cls,
        queue: Path,
        tmp_path: Path,
        capfd: FlextInfraTestRunner.nodes.CaptureFixture[str],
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
            TestsFlextInfraGateAdmissionHolder.declare_pressure(tmp_path, _HOT)
            tm.that(u.Infra.gate_admission_hot(queue) is not None, eq=True)
        captured = capfd.readouterr()
        tm.that("host pressure snapshot" in captured.out + captured.err, eq=False)
        tm.that((queue / c.Infra.GATE_ADMISSION_WARNED_FILE).exists(), eq=False)


class TestsFlextInfraGateAdmissionDuplicate:
    """Prove the duplicate-enqueue refusal and one ticket per lane (ADR-032)."""

    @staticmethod
    def test_a_duplicate_enqueue_is_refused_naming_the_live_ticket(
        queue: Path, tmp_path: Path
    ) -> None:
        """A second live ticket of one gate and repository is refused at once."""
        lock = TestsFlextInfraGateAdmissionHolder.plant(
            queue, 1, c.Infra.VERB_CHECK, repository=tmp_path, admitted=False
        )
        try:
            with (
                FlextInfraTestRunner.nodes.raises(
                    RuntimeError,
                    match=f"live ticket {1:020d}{c.Infra.GATE_ADMISSION_TICKET_SUFFIX}",
                ),
                u.Infra.gate_admitted(c.Infra.VERB_CHECK, tmp_path, None),
            ):
                pass
        finally:
            os.close(lock)
        tm.that(len(list(queue.glob(f"*{c.Infra.GATE_ADMISSION_TICKET_SUFFIX}"))), eq=1)

    @staticmethod
    def test_a_second_gate_of_the_same_lane_is_refused(
        queue: Path, tmp_path: Path
    ) -> None:
        """One lane holds one ticket: another gate of the same checkout is refused."""
        lock = TestsFlextInfraGateAdmissionHolder.plant(
            queue, 1, c.Infra.VERB_CHECK, repository=tmp_path, admitted=False
        )
        try:
            with (
                FlextInfraTestRunner.nodes.raises(
                    RuntimeError, match="one queued process per lane"
                ),
                u.Infra.gate_admitted(c.Infra.VERB_TEST, tmp_path, None),
            ):
                pass
        finally:
            os.close(lock)
        tm.that(len(list(queue.glob(f"*{c.Infra.GATE_ADMISSION_TICKET_SUFFIX}"))), eq=1)
