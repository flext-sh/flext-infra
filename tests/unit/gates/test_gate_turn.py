"""One turn per commit and the overdue batch gate (FLEXT ADR-032).

The queue is isolated in ``tmp_path``. Each case waits in this process through
the public admission owner, while an observer thread reads the queue and changes
what holds it. Other owners are planted tickets and turns; a commit whose check
must keep or lose its turn is a real runner process, the way the hook runner is.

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
from collections.abc import Callable, Generator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, suppress
from datetime import UTC, datetime, timedelta
from pathlib import Path

from tests import FlextInfraConfig, FlextInfraTestRunner, c, m, p, tm, u
from tests.fixtures import TestsFlextInfraGateAdmissionHolder

pytestmark = FlextInfraTestRunner.nodes.mark.slow

_HOT = 99.0
_READY_SECONDS = 20.0
# Longer than two polls of a waiter, so a wrong admission has time to show.
_SETTLE_SECONDS = 3.0
_CHECK = c.Infra.GATE_ADMISSION_CHECK_COMMIT
_TESTS = c.Infra.GATE_ADMISSION_TESTS_COMMIT
_GENERATION = c.Infra.GATE_ADMISSION_GENERATION
# The runner stops at a failed check. With ``tests`` both children load at once,
# and the tests join the queue only once ``next`` exists, which a case creates
# after the passed check; without it the runner stays between its two children.
# The check leads its own session, as a hook started from a terminal does.
_RUNNER = (
    "import os, subprocess, sys, time\n"
    "root, mode, stage, *tests = sys.argv[1:]\n"
    "def gate(name, mode, *options):\n"
    "    return subprocess.Popen(\n"
    "        [sys.executable, '-m', 'tests.fixtures.gate_admission_holder',\n"
    "         name, root, mode, '3600', *options],\n"
    "        env={**os.environ, stage: 'pre-commit'},\n"
    f"        start_new_session=name == {_CHECK!r},\n"
    "    )\n"
    f"check = gate({_CHECK!r}, mode)\n"
    "if tests:\n"
    f"    tests = [gate({_TESTS!r}, 'hold', '--after', root + '/next')]\n"
    "if check.wait():\n"
    "    sys.exit(check.returncode)\n"
    "for child in tests:\n"
    "    sys.exit(child.wait())\n"
    "time.sleep(600)\n"
)


class TestsFlextInfraGateTurn:
    """Prove the reserved turn of a commit and of an overdue batch gate."""

    class Host:
        """One isolated queue, its planted owners and its real processes."""

        def __init__(self, tmp_path: Path) -> None:
            """Declare an idle host with no pressure snapshot."""
            self.root = tmp_path
            self.snapshot = tmp_path / "pressure.json"
            self.queue = tmp_path / "state" / Path(*c.Infra.GATE_ADMISSION_STATE_PARTS)
            self.queue.mkdir(parents=True)
            self.started: list[p.Cli.ManagedProcess] = []
            self.planted: list[int] = []
            self.admitted_at: float | None = None

        def start(self, *command: str) -> p.Cli.ManagedProcess:
            """Start one process outside any hook stage or ancestor ticket.

            Returns:
                The running process, the leader of its own group.

            """
            process = tm.ok(
                u.Cli.process_start(
                    [sys.executable, *command],
                    cwd=Path.cwd(),
                    start_new_session=True,
                    options=m.Cli.ProcessOptions(
                        remove_env_keys=[
                            c.Infra.GATE_ADMISSION_TICKET_ENV,
                            c.Infra.GATE_REPEAT_HOOK_STAGE_ENV,
                        ],
                    ),
                )
            )
            self.started.append(process)
            return process

        def commit(
            self, lane: str, mode: str, *tests: str
        ) -> tuple[p.Cli.ManagedProcess, Path]:
            """Start one commit: a runner with its check and, if named, its tests.

            Returns:
                The runner and the directory of its markers.

            """
            root = self.root / lane
            root.mkdir()
            runner = self.start(
                "-c",
                _RUNNER,
                str(root),
                mode,
                c.Infra.GATE_REPEAT_HOOK_STAGE_ENV,
                *tests,
            )
            return runner, root

        def plant(self, sequence: int, gate: str, *, admitted: bool = True) -> None:
            """Plant one live ticket of an owner that predates turns."""
            with self.locked():
                self.planted.append(
                    TestsFlextInfraGateAdmissionHolder.plant(
                        self.queue, sequence, gate, admitted=admitted
                    )
                )

        def free(self) -> None:
            """End every planted owner."""
            while self.planted:
                os.close(self.planted.pop())

        def reserve(
            self, gate: str, owner: int, seconds: float, *, sequence: int = 1
        ) -> datetime:
            """Plant the turn that ``owner`` reserved for ``gate``.

            Returns:
                When the turn expires.

            """
            now = datetime.now(UTC)
            deadline = now + timedelta(seconds=seconds)
            stat = Path("/proc", str(owner), "stat").read_text(encoding="utf-8")
            ticks = stat.rpartition(")")[2].split()[c.Infra.PROC_STAT_START_INDEX]
            turn = m.Infra.GateTicket(
                sequence=sequence,
                pid=owner,
                gate=gate,
                repository=str(self.queue.parent),
                enqueued_at=now,
                admitted_at=now,
                heartbeat_at=now,
                deadline_at=deadline,
                start_ticks=int(ticks),
            )
            name = f"{turn.sequence:020d}{c.Infra.GATE_ADMISSION_TURN_SUFFIX}"
            (self.queue / name).write_text(turn.model_dump_json(), encoding="utf-8")
            return deadline

        def heat(self, level: c.Infra.HostPressureLevel) -> None:
            """Declare CPU and disk above their ceilings and a current ``level``."""
            TestsFlextInfraGateAdmissionHolder.declare_pressure(self.root, _HOT, _HOT)
            self.publish(level)

        def publish(self, level: c.Infra.HostPressureLevel) -> None:
            """Publish a current host ``level``."""
            u.Cli.atomic_write_text_file(
                self.snapshot,
                json.dumps({
                    "level": level,
                    "observed_at": datetime.now(UTC).isoformat(),
                    "valid_seconds": 3600,
                }),
            ).unwrap()

        def tickets(self) -> dict[Path, m.Infra.GateTicket]:
            """Read the queue as it stands.

            Returns:
                Every ticket by its path.

            """
            return {
                path: m.Infra.GateTicket.model_validate_json(path.read_bytes())
                for path in self.queue.glob(f"*{c.Infra.GATE_ADMISSION_TICKET_SUFFIX}")
            }

        def turns(self) -> list[Path]:
            """List the reserved turns.

            Returns:
                The turn files in the queue.

            """
            return list(self.queue.glob(f"*{c.Infra.GATE_ADMISSION_TURN_SUFFIX}"))

        def queued(self, gate: str, lane: Path) -> bool:
            """Report whether ``gate`` of one lane has a ticket.

            Returns:
                ``True`` once the ticket exists.

            """
            with self.locked():
                return any(
                    record.gate == gate and record.repository == str(lane)
                    for record in self.tickets().values()
                )

        @contextmanager
        def locked(self) -> Generator[None]:
            """Hold the queue lock, so no owner changes a ticket meanwhile."""
            with (self.queue / c.Infra.GATE_ADMISSION_QUEUE_LOCK).open("a") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                yield

        def age(self, gate: str, periods: float) -> None:
            """Backdate a waiter by a number of overdue waits."""
            wait = FlextInfraConfig.fetch_global().Infra.gate_admission.overdue_seconds
            with self.locked():
                for path, record in self.tickets().items():
                    if record.gate == gate:
                        path.write_text(
                            record.model_copy(
                                update={
                                    "enqueued_at": datetime.now(UTC)
                                    - timedelta(seconds=wait * periods)
                                }
                            ).model_dump_json(),
                            encoding="utf-8",
                        )

        def wait(self, gate: str, lane: Path, observe: Callable[[], None]) -> None:
            """Queue ``gate`` in this process while ``observe`` runs beside it.

            ``observe`` changes what holds the queue, so an admission it does
            not cause is a failure of its own checks.
            """

            def watched() -> None:
                try:
                    observe()
                except BaseException:
                    self.stop()
                    raise

            with ThreadPoolExecutor(max_workers=1) as pool:
                watch = pool.submit(watched)
                with u.Infra.gate_admitted(gate, lane, None):
                    self.admitted_at = time.time()
                    watch.result()

        def stop(self) -> None:
            """End every owner, so neither a waiter nor a process outlives a case."""
            with self.locked():
                owners = {record.pid for record in self.tickets().values()}
                for owner in owners - {os.getpid()}:
                    with suppress(ProcessLookupError):
                        os.kill(owner, signal.SIGKILL)
                for turn in self.turns():
                    turn.unlink()
            for process in self.started:
                if process.poll() is None:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait(timeout=_READY_SECONDS)
            self.free()
            TestsFlextInfraGateAdmissionHolder.declare_pressure(self.root, 0.0)
            self.snapshot.unlink(missing_ok=True)

    @FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def host(tmp_path: Path) -> Generator[TestsFlextInfraGateTurn.Host]:
        """Isolate one host in the pre-commit stage and end what a case left.

        Yields:
            The isolated host.

        """
        host = TestsFlextInfraGateTurn.Host(tmp_path)
        state = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state"))
        infra = FlextInfraConfig.fetch_global().Infra
        # The environment source reads the fields of the spec it overlays, and a
        # deferred model resolves them only once it validates.
        m.Infra.GateAdmissionSpec.model_validate(infra.gate_admission.model_dump())
        with u.Tests.env_vars_context(
            {
                **TestsFlextInfraGateAdmissionHolder.declare_pressure(
                    tmp_path, 0.0, poll_seconds=1
                ),
                "MISE_STATE_DIR": os.environ.get("MISE_STATE_DIR", str(state / "mise")),
                "XDG_STATE_HOME": str(tmp_path / "state"),
                c.Infra.GATE_ADMISSION_PRESSURE_FILE_ENV: str(host.snapshot),
            },
            [
                c.Infra.GATE_ADMISSION_TICKET_ENV,
                c.Infra.GATE_REPEAT_HOOK_STAGE_ENV,
                infra.codegen.make.admission.hook_admission.variable,
            ],
        ):
            FlextInfraConfig.reset_for_testing()
            try:
                yield host
            finally:
                host.stop()
        FlextInfraConfig.reset_for_testing()

    @FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def hook_stage() -> Generator[None]:
        """Wait in this process the way a commit hook does.

        Yields:
            Nothing.

        """
        with u.Tests.env_vars_context({
            c.Infra.GATE_REPEAT_HOOK_STAGE_ENV: c.Infra.SETUP_PRE_COMMIT_STAGE
        }):
            yield

    @staticmethod
    def _until(condition: Callable[[], bool], what: str) -> None:
        """Wait for a condition of the real queue, within the ready bound."""
        deadline = time.monotonic() + _READY_SECONDS
        while not condition():
            tm.that(time.monotonic() < deadline, eq=True, msg=f"never: {what}")
            time.sleep(0.05)

    @classmethod
    def _admitted(cls, root: Path, gate: str) -> None:
        cls._until((root / f"{gate}.started").exists, f"{gate} of {root.name} admitted")

    @staticmethod
    def _release(root: Path, gate: str) -> None:
        (root / f"{gate}.release").touch()

    @classmethod
    def test_a_commit_runs_its_check_and_tests_in_one_turn(cls, host: Host) -> None:
        """The tests enter ahead of a commit that queued during the check."""
        _, first = host.commit("first", "keep", "tests")
        cls._admitted(first, _CHECK)
        host.plant(50, _CHECK, admitted=False)
        cls._release(first, _CHECK)
        cls._until((first / f"{_CHECK}.ended").exists, "first check ended")
        (first / "next").touch()
        cls._admitted(first, _TESTS)
        tm.that(host.turns(), eq=[])

    @classmethod
    def test_a_failed_check_gives_its_turn_away(
        cls, host: Host, hook_stage: None
    ) -> None:
        """After a failed check the commit ends and the next one starts."""
        _ = hook_stage
        second = host.root / "second"
        runner, first = host.commit("first", "fail")
        cls._admitted(first, _CHECK)

        def observe() -> None:
            cls._until(lambda: host.queued(_CHECK, second), "second commit queued")
            tm.that(host.admitted_at, none=True)
            cls._release(first, _CHECK)

        host.wait(_CHECK, second, observe)
        tm.that(tm.ok(runner.wait(timeout=_READY_SECONDS)), ne=0)
        tm.that(host.turns(), eq=[])

    @classmethod
    def test_a_commit_killed_before_its_tests_frees_the_turn(
        cls, host: Host, hook_stage: None
    ) -> None:
        """The turn holds other commits, and ends when the runner dies."""
        _ = hook_stage
        second = host.root / "second"
        runner, first = host.commit("first", "keep")
        cls._admitted(first, _CHECK)

        def observe() -> None:
            cls._until(lambda: host.queued(_CHECK, second), "second commit queued")
            cls._release(first, _CHECK)
            cls._until((first / f"{_CHECK}.ended").exists, "first check ended")
            time.sleep(_SETTLE_SECONDS)
            tm.that(len(host.turns()), eq=1)
            tm.that(host.admitted_at, none=True)
            os.killpg(runner.pid, signal.SIGKILL)
            runner.wait(timeout=_READY_SECONDS)

        host.wait(_CHECK, second, observe)

    @classmethod
    def test_a_turn_never_doubles_the_capacity(
        cls, host: Host, hook_stage: None
    ) -> None:
        """An owner that ignores turns may enter first; the tests then wait."""
        _ = hook_stage
        first = host.root / "first"
        host.reserve(_TESTS, os.getpid(), 3600)
        host.plant(50, _CHECK)

        def observe() -> None:
            cls._until(lambda: host.queued(_TESTS, first), "first tests queued")
            time.sleep(_SETTLE_SECONDS)
            tm.that(host.admitted_at, none=True)
            host.free()

        host.wait(_TESTS, first, observe)
        tm.that(host.turns(), eq=[])

    @classmethod
    @FlextInfraTestRunner.nodes.mark.parametrize("gate", [_TESTS, _GENERATION])
    def test_an_unused_turn_expires_and_frees_the_others(
        cls, host: Host, hook_stage: None, gate: str
    ) -> None:
        """A live owner that never enters holds commits only until its deadline."""
        _ = hook_stage
        lane = host.root / "commit"
        owner = host.start("-c", "import time; time.sleep(600)")
        deadline = host.reserve(gate, owner.pid, _SETTLE_SECONDS)

        def observe() -> None:
            cls._until(lambda: host.queued(_CHECK, lane), "commit queued")

        host.wait(_CHECK, lane, observe)
        tm.that((host.admitted_at or 0.0) >= deadline.timestamp(), eq=True)
        tm.that(owner.poll(), none=True)
        tm.that(host.turns(), eq=[])

    @classmethod
    def _running_commit(cls, host: Host) -> Path:
        """Run one commit under high pressure, in the generation's way.

        The generation writes a member of the running commit's own workspace, so
        that commit also blocks it by a workspace conflict.

        Returns:
            The generation's lane.

        """
        host.heat(c.Infra.HostPressureLevel.HIGH)
        host.plant(1, _CHECK)
        return host.queue.parent / "member"

    @classmethod
    def _reserved(cls, host: Host, lane: Path, periods: float) -> None:
        """Age the queued generation and wait for its reserved gap."""
        cls._until(lambda: host.queued(_GENERATION, lane), "generation queued")
        host.age(_GENERATION, periods)
        cls._until(lambda: bool(host.turns()), "gap reserved")
        tm.that(host.admitted_at, none=True)

    @classmethod
    def test_an_overdue_generation_starts_between_two_commits(
        cls, host: Host, hook_stage: None
    ) -> None:
        """Under high pressure it takes the gap, and commits go on beside it.

        The generation is a process of its own: a turn never holds its owner's
        descendants, and every process a case starts descends from this one.
        """
        _ = hook_stage
        lane = cls._running_commit(host)
        commit = host.root / "commit"
        markers = host.root / "generation"
        markers.mkdir()
        host.start(
            "-m",
            "tests.fixtures.gate_admission_holder",
            _GENERATION,
            str(markers),
            TestsFlextInfraGateAdmissionHolder.Mode.HOLD,
            "3600",
            "--repository",
            str(lane),
        )

        def observe() -> None:
            cls._until(lambda: host.queued(_CHECK, commit), "commit queued")
            cls._reserved(host, lane, 1.1)
            host.free()

        host.wait(_CHECK, commit, observe)
        started = markers / f"{_GENERATION}.started"
        generated = float(started.read_text(encoding="utf-8"))
        tm.that(generated < (host.admitted_at or 0.0), eq=True)
        tm.that((markers / f"{_GENERATION}.ended").exists(), eq=False)

    @classmethod
    def test_critical_pressure_holds_an_overdue_generation(cls, host: Host) -> None:
        """Critical pressure keeps the gate waiting and the commits moving."""
        lane = cls._running_commit(host)
        _, commit = host.commit("commit", "hold")

        def observe() -> None:
            cls._until(lambda: host.queued(_CHECK, commit), "commit queued")
            cls._reserved(host, lane, 1.1)
            host.heat(c.Infra.HostPressureLevel.CRITICAL)
            cls._until(lambda: not host.turns(), "reservation dropped")
            host.free()
            cls._admitted(commit, _CHECK)
            tm.that(host.admitted_at, none=True)
            host.heat(c.Infra.HostPressureLevel.NORMAL)

        host.wait(_GENERATION, lane, observe)

    @classmethod
    def test_a_lost_gap_never_holds_commits_for_good(cls, host: Host) -> None:
        """The gate reserves only in every other overdue period."""
        lane = cls._running_commit(host)

        def observe() -> None:
            cls._reserved(host, lane, 1.1)
            host.age(_GENERATION, 2.1)
            cls._until(lambda: not host.turns(), "reservation dropped")
            host.age(_GENERATION, 3.1)
            cls._until(lambda: bool(host.turns()), "gap reserved again")
            host.free()

        host.wait(_GENERATION, lane, observe)

    @classmethod
    def test_an_older_waiter_ahead_keeps_its_place(cls, host: Host) -> None:
        """Behind an owner that predates turns the gate waits, and commits enter."""
        host.heat(c.Infra.HostPressureLevel.HIGH)
        host.plant(1, c.Infra.VERB_CHECK, admitted=False)
        lane = host.root / "generation"
        _, commit = host.commit("commit", "hold")

        def observe() -> None:
            cls._until(lambda: host.queued(_GENERATION, lane), "generation queued")
            host.age(_GENERATION, 1.1)
            cls._admitted(commit, _CHECK)
            time.sleep(_SETTLE_SECONDS)
            tm.that(host.turns(), eq=[])
            tm.that(host.admitted_at, none=True)
            cls._release(commit, _CHECK)
            host.free()

        host.wait(_GENERATION, lane, observe)

    @classmethod
    def test_an_older_waiter_behind_never_holds_the_gap(cls, host: Host) -> None:
        """An owner that predates turns, queued later, does not stop the gate."""
        lane = cls._running_commit(host)

        def observe() -> None:
            cls._reserved(host, lane, 1.1)
            running = host.planted.pop()
            host.plant(50, c.Infra.VERB_CHECK, admitted=False)
            os.close(running)

        host.wait(_GENERATION, lane, observe)
        tm.that([record.gate for record in host.tickets().values()], eq=["check"])

    @classmethod
    def test_a_second_commit_borrows_the_idle_batch_slot(
        cls, host: Host, hook_stage: None
    ) -> None:
        """Two commits run at once on a normal host, and a third one waits."""
        _ = hook_stage
        host.publish(c.Infra.HostPressureLevel.NORMAL)
        host.plant(1, _CHECK)
        second = host.root / "second"

        def borrowed() -> None:
            cls._until(lambda: host.admitted_at is not None, "second commit admitted")

        host.wait(_CHECK, second, borrowed)
        host.admitted_at = None
        host.plant(50, _CHECK)
        third = host.root / "third"

        def full() -> None:
            cls._until(lambda: host.queued(_CHECK, third), "third commit queued")
            time.sleep(_SETTLE_SECONDS)
            tm.that(host.admitted_at, none=True)
            os.close(host.planted.pop())

        host.wait(_CHECK, third, full)
        tm.that(len(host.planted), eq=1)

    @classmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "refusal", ["unmeasured", "high", "hot", "waiting", "running"]
    )
    def test_a_second_commit_waits_without_a_spare_slot(
        cls, host: Host, hook_stage: None, refusal: str
    ) -> None:
        """No current normal reading, a hot CPU or any batch gate refuses it."""
        _ = hook_stage
        if refusal == "high":
            host.publish(c.Infra.HostPressureLevel.HIGH)
        elif refusal == "hot":
            host.heat(c.Infra.HostPressureLevel.NORMAL)
        elif refusal in {"waiting", "running"}:
            host.publish(c.Infra.HostPressureLevel.NORMAL)
            host.plant(1, c.Infra.VERB_CHECK, admitted=refusal == "running")
        host.plant(2, _CHECK)
        second = host.root / "second"

        def observe() -> None:
            cls._until(lambda: host.queued(_CHECK, second), "second commit queued")
            time.sleep(_SETTLE_SECONDS)
            tm.that(host.admitted_at, none=True)
            os.close(host.planted.pop())

        host.wait(_CHECK, second, observe)

    @classmethod
    def test_a_batch_gate_waits_while_its_slot_is_borrowed(cls, host: Host) -> None:
        """Two commits fill the host, and the first one to end frees the batch gate."""
        host.publish(c.Infra.HostPressureLevel.NORMAL)
        host.plant(1, _CHECK)
        host.plant(2, _CHECK)
        lane = host.root / "generation"

        def observe() -> None:
            cls._until(lambda: host.queued(_GENERATION, lane), "generation queued")
            time.sleep(_SETTLE_SECONDS)
            tm.that(host.admitted_at, none=True)
            os.close(host.planted.pop())

        host.wait(_GENERATION, lane, observe)
        tm.that(len(host.planted), eq=1)

    @classmethod
    def test_a_commit_keeps_its_slot_when_a_batch_gate_queues(
        cls, host: Host, hook_stage: None
    ) -> None:
        """Its tests enter beside the other commit, ahead of the batch gate."""
        _ = hook_stage
        host.publish(c.Infra.HostPressureLevel.NORMAL)
        host.plant(1, c.Infra.VERB_CHECK, admitted=False)
        host.plant(2, _CHECK)
        host.reserve(_TESTS, os.getpid(), 3600)

        def observe() -> None:
            cls._until(lambda: host.admitted_at is not None, "tests admitted")

        host.wait(_TESTS, host.root / "first", observe)
        tm.that(len(host.planted), eq=2)
        tm.that(host.turns(), eq=[])

    @classmethod
    @FlextInfraTestRunner.nodes.mark.parametrize("oldest", [True, False])
    def test_two_kept_turns_never_block_each_other(
        cls, host: Host, hook_stage: None, *, oldest: bool
    ) -> None:
        """Under high pressure the older turn runs its tests and the newer waits."""
        _ = hook_stage
        host.publish(c.Infra.HostPressureLevel.HIGH)
        other = host.start("-c", "import time; time.sleep(600)")
        host.reserve(_TESTS, os.getpid(), 3600, sequence=1 if oldest else 2)
        host.reserve(_TESTS, other.pid, 3600, sequence=2 if oldest else 1)
        lane = host.root / "lane"

        def observe() -> None:
            if not oldest:
                cls._until(lambda: host.queued(_TESTS, lane), "newer tests queued")
                time.sleep(_SETTLE_SECONDS)
                tm.that(host.admitted_at, none=True)
                os.killpg(other.pid, signal.SIGKILL)
                other.wait(timeout=_READY_SECONDS)
            cls._until(lambda: host.admitted_at is not None, "tests admitted")

        host.wait(_TESTS, lane, observe)
        tm.that(len(host.turns()), eq=int(oldest))


__all__: list[str] = ["TestsFlextInfraGateTurn"]
