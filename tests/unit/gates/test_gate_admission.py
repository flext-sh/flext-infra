"""Host-wide heavy-gate admission through its public ``u.Infra`` owner (ADR-032).

Every case starts real holder processes (``tests.fixtures.gate_admission_holder``)
that admit themselves against a queue inside ``tmp_path``. Real waits are kept
to one admission poll each. The module is process-bound: 35 cases measured
209 s at the 2 vCPU budget against the native runner's 240 s suite clock.
The margin is declared here, never bought by raising the limit; a case that
cannot fit is a defect of the case or of its holder startup, not a reason to
extend the clock.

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
from collections.abc import Callable, Generator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from tests import FlextInfraCli, FlextInfraConfig, FlextInfraTestRunner, c, m, p, tm, u
from tests.fixtures import TestsFlextInfraGateAdmissionHolder

pytestmark = FlextInfraTestRunner.nodes.mark.slow

_WAIT_SECONDS = 180.0
# A blocked waiter plus the ticket blocking it.
_QUEUED_WITH_BLOCKER = 2


class TestsFlextInfraGateAdmission:
    """Prove FIFO admission, capacity, liveness, nesting and repeat limit."""

    @staticmethod
    def _environment(tmp_path: Path, level: str | None) -> dict[str, str]:
        state_home = Path(
            os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")
        )
        environment = {
            "XDG_STATE_HOME": str(tmp_path / "state"),
            "MISE_STATE_DIR": os.environ.get(
                "MISE_STATE_DIR", str(state_home / "mise")
            ),
            **TestsFlextInfraGateAdmissionHolder.declare_pressure(tmp_path, 0.0),
        }
        if level is not None:
            snapshot = tmp_path / "pressure.json"
            snapshot.write_text(
                json.dumps({
                    "level": level,
                    "observed_at": datetime.now(UTC).isoformat(),
                    "valid_seconds": 3600,
                }),
                encoding="utf-8",
            )
            environment[c.Infra.GATE_ADMISSION_PRESSURE_FILE_ENV] = str(snapshot)
        return environment

    @staticmethod
    @contextmanager
    def _waiting_here(environment: dict[str, str]) -> Generator[None]:
        """Let this process admit itself against the queue of ``environment``."""
        infra = FlextInfraConfig.fetch_global().Infra
        # The environment source reads the fields of the spec it overlays, and a
        # deferred model resolves them only once it validates.
        m.Infra.GateAdmissionSpec.model_validate(infra.gate_admission.model_dump())
        ci = infra.codegen.make.ci
        with u.Tests.env_vars_context(
            environment,
            [
                ci.variable,
                ci.remote_variable,
                c.Infra.GATE_REPEAT_HOOK_STAGE_ENV,
                c.Infra.GATE_ADMISSION_TICKET_ENV,
                c.Infra.GATE_ADMISSION_PRESSURE_FILE_ENV,
            ],
        ):
            FlextInfraConfig.reset_for_testing()
            yield
        FlextInfraConfig.reset_for_testing()

    @classmethod
    def _gate(
        cls,
        environment: dict[str, str],
        name: str,
        mode: str = TestsFlextInfraGateAdmissionHolder.Mode.HOLD,
        *,
        policy: tuple[int, bool] = (3600, False),
        root: Path | None = None,
    ) -> p.Cli.ManagedProcess:
        """Start one holder that admits itself, records its run and waits for release.

        The runner's own CI and hook-stage markers never leak into a holder:
        only ``environment`` decides whether the repeat limit applies.

        Returns:
            The running holder process.

        """
        ci = FlextInfraConfig.fetch_global().Infra.codegen.make.ci
        budget_seconds, repeat = policy
        return tm.ok(
            u.Cli.process_start(
                [
                    sys.executable,
                    "-m",
                    "tests.fixtures.gate_admission_holder",
                    name,
                    str(root or Path(environment["XDG_STATE_HOME"]).parent),
                    mode,
                    str(budget_seconds),
                    *(("--repeat",) if repeat else ()),
                    # One live ticket per lane: concurrent holders of a case
                    # admit as separate lanes, as separate checkouts would.
                    "--repository",
                    str(Path(environment["XDG_STATE_HOME"]).parent / f"lane-{name}"),
                ],
                cwd=Path.cwd(),
                start_new_session=True,
                options=m.Cli.ProcessOptions(
                    env=environment,
                    remove_env_keys=[
                        key
                        for key in (
                            ci.variable,
                            ci.remote_variable,
                            c.Infra.GATE_REPEAT_HOOK_STAGE_ENV,
                            c.Infra.GATE_ADMISSION_TICKET_ENV,
                            c.Infra.GATE_ADMISSION_PRESSURE_FILE_ENV,
                        )
                        if key not in environment
                    ],
                ),
            )
        )

    @classmethod
    def _gate_in(
        cls,
        environment: dict[str, str],
        name: str,
        root: Path,
        *,
        invocation_root: Path | None = None,
    ) -> p.Cli.ManagedProcess:
        """Start one held gate whose ticket repository is ``root``.

        Returns:
            The running holder process.

        """
        ci = FlextInfraConfig.fetch_global().Infra.codegen.make.ci
        return tm.ok(
            u.Cli.process_start(
                [
                    sys.executable,
                    "-m",
                    "tests.fixtures.gate_admission_holder",
                    name,
                    str(root),
                    TestsFlextInfraGateAdmissionHolder.Mode.HOLD,
                    "3600",
                ],
                cwd=invocation_root or Path.cwd(),
                options=m.Cli.ProcessOptions(
                    env=environment,
                    remove_env_keys=[
                        key
                        for key in (
                            ci.variable,
                            ci.remote_variable,
                            c.Infra.GATE_REPEAT_HOOK_STAGE_ENV,
                            c.Infra.GATE_ADMISSION_TICKET_ENV,
                            c.Infra.GATE_ADMISSION_PRESSURE_FILE_ENV,
                        )
                        if key not in environment
                    ],
                ),
            )
        )

    @staticmethod
    def _await(path: Path, process: p.Cli.ManagedProcess | None = None) -> None:
        deadline = time.monotonic() + _WAIT_SECONDS
        while not path.exists():
            if process is not None and process.poll() is not None:
                status = tm.ok(process.wait(timeout=_WAIT_SECONDS))
                if not path.exists():
                    FlextInfraTestRunner.nodes.fail(
                        f"{path} never appeared (exit {status}): {process.stderr}"
                    )
            tm.that(time.monotonic() < deadline, eq=True, msg=f"never appeared: {path}")
            time.sleep(0.05)

    @staticmethod
    def _await_waiting(tmp_path: Path, process: p.Cli.ManagedProcess) -> None:
        queue = tmp_path / "state" / Path(*c.Infra.GATE_ADMISSION_STATE_PARTS)
        # Starting a real holder under host load costs seconds before it writes
        # its ticket; this readiness bound is not a product limit.
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            for path in queue.glob(f"*{c.Infra.GATE_ADMISSION_TICKET_SUFFIX}"):
                if not path.exists():
                    continue
                ticket = m.Infra.GateTicket.model_validate_json(path.read_bytes())
                if ticket.pid == process.pid:
                    tm.that(ticket.admitted_at is None, eq=True)
                    return
            time.sleep(0.05)
        FlextInfraTestRunner.nodes.fail(f"Gate process {process.pid} did not queue")

    @staticmethod
    def _tickets(tmp_path: Path) -> list[Path]:
        """List the live queue tickets of the case's isolated state home.

        Returns:
            The ticket files, sorted by sequence.

        """
        queue = tmp_path / "state" / Path(*c.Infra.GATE_ADMISSION_STATE_PARTS)
        return sorted(queue.glob(f"*{c.Infra.GATE_ADMISSION_TICKET_SUFFIX}"))

    @classmethod
    def _ticket_of(cls, tmp_path: Path, process: p.Cli.ManagedProcess) -> Path:
        """Find the ticket one holder process owns.

        Returns:
            The ticket path written by ``process``.

        """
        owned = (
            path
            for path in cls._tickets(tmp_path)
            if m.Infra.GateTicket.model_validate_json(path.read_bytes()).pid
            == process.pid
        )
        return tm.not_none(
            next(owned, None), msg=f"process {process.pid} wrote no ticket"
        )

    @classmethod
    def _release(cls, tmp_path: Path, name: str, process: p.Cli.ManagedProcess) -> int:
        (tmp_path / f"{name}.release").write_text("", encoding="utf-8")
        return tm.ok(process.wait(timeout=_WAIT_SECONDS))

    @staticmethod
    def test_a_lane_holds_one_queued_process_of_any_gate(
        tmp_path: Path,
        monkeypatch: FlextInfraTestRunner.nodes.MonkeyPatch,
    ) -> None:
        """Um ticket vivo do repositório recusa o segundo, de qualquer gate."""
        for key, value in TestsFlextInfraGateAdmission._environment(
            tmp_path, None
        ).items():
            monkeypatch.setenv(key, value)
        queue = tmp_path / "state" / Path(*c.Infra.GATE_ADMISSION_STATE_PARTS)
        queue.mkdir(parents=True)
        lock = TestsFlextInfraGateAdmissionHolder.plant(
            queue, 1, "check", repository=tmp_path
        )
        try:
            with (
                FlextInfraTestRunner.nodes.raises(
                    RuntimeError, match="a second enqueue is refused"
                ),
                u.Infra.gate_admitted("tests", tmp_path, None),
            ):
                pass
        finally:
            os.close(lock)

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_mutating_gate_waits_for_an_overlapping_workspace(
        cls,
        tmp_path: Path,
    ) -> None:
        """A gen beside a gen on its parent or child checkout is not admitted."""
        environment = cls._environment(tmp_path, "normal")
        workspace = tmp_path / "workspace"
        member = workspace / "member"
        member.mkdir(parents=True)
        gate = c.Infra.GATE_ADMISSION_GENERATION
        queue = tmp_path / "state" / Path(*c.Infra.GATE_ADMISSION_STATE_PARTS)
        queue.mkdir(parents=True)
        lock = TestsFlextInfraGateAdmissionHolder.plant(
            queue, 1, gate, repository=workspace
        )
        waiter: p.Cli.ManagedProcess | None = None
        try:
            waiter = cls._gate_in(environment, gate, member)
            cls._await_waiting(tmp_path, waiter)
            tm.that((member / f"{gate}.started").exists(), eq=False)
        finally:
            os.close(lock)
            if waiter is not None:
                tm.that(cls._release(member, gate, waiter), eq=0)
        tm.that((member / f"{gate}.started").exists(), eq=True)

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_conflict_blocked_head_does_not_stall_an_unrelated_workspace(
        cls,
        tmp_path: Path,
    ) -> None:
        """A batch writer blocks its own hook while an unrelated hook proceeds."""
        (tmp_path / ".mise.toml").write_text("[tools]\n", encoding="utf-8")
        environment = {
            **cls._environment(tmp_path, "normal"),
            "PYTHONPATH": str(Path.cwd()),
            "RUNTIME_ROOT": str(tmp_path),
        }
        workspace = tmp_path / "workspace"
        unrelated = tmp_path / "unrelated"
        # One lane holds one ticket: the blocked hook queues from a member of
        # the writer's workspace, which still conflicts by path overlap.
        member = workspace / "member"
        for directory in (workspace, unrelated, member):
            directory.mkdir(parents=True)
        writer = c.Infra.GATE_ADMISSION_GENERATION
        hook = c.Infra.GATE_ADMISSION_CHECK_COMMIT
        queue = tmp_path / "state" / Path(*c.Infra.GATE_ADMISSION_STATE_PARTS)
        queue.mkdir(parents=True)
        lock = TestsFlextInfraGateAdmissionHolder.plant(
            queue, 1, writer, repository=workspace
        )
        try:
            blocked = TestsFlextInfraGateAdmissionHolder.plant(
                queue, 2, hook, repository=member, admitted=False
            )
            try:
                independent = cls._gate_in(
                    environment, hook, unrelated, invocation_root=tmp_path
                )
                try:
                    cls._await(unrelated / f"{hook}.started", independent)
                    _, waiting, running = (
                        m.Infra.GateTicket.model_validate_json(path.read_bytes())
                        for path in cls._tickets(tmp_path)
                    )
                    tm.that(waiting.repository, eq=str(member))
                    tm.that(waiting.admitted_at is None, eq=True)
                    tm.that(running.pid, eq=independent.pid)
                    tm.that(running.admitted_at is not None, eq=True)
                finally:
                    tm.that(cls._release(unrelated, hook, independent), eq=0)
            finally:
                os.close(blocked)
        finally:
            os.close(lock)

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("status", [0, 17])
    def test_native_gate_preserves_child_status(
        cls, tmp_path: Path, status: int
    ) -> None:
        """Keep the child status, working directory and one terminal failure."""
        output = cls._native_gate(
            tmp_path, f"import os, sys; print(os.getcwd()); sys.exit({status})", "5"
        )
        tm.that(output.outcome.raw_return_code, eq=status)
        tm.that(str(tmp_path) in output.stdout, eq=True)
        entries = [
            m.ConfigMap.model_validate_json(line) for line in output.stderr.splitlines()
        ]
        fatal_events = [
            entry
            for entry in entries
            if entry.get("level") == c.LogLevel.CRITICAL.lower()
        ]
        if status == c.Infra.PROCESS_SUCCESS_EXIT_CODE:
            tm.that(fatal_events, eq=[])
            return
        tm.that(len(fatal_events), eq=1)
        tm.that(fatal_events[0].get("event"), eq=f"Process exited with code {status}")
        tm.that(fatal_events[0].get("error_code"), eq=c.Infra.PROCESS_EXIT_ERROR_CODE)
        tm.that(
            fatal_events[0].get("error_data"),
            eq=m.Infra.ProcessExit(
                exit_code=status, classification="failure"
            ).model_dump(),
        )

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_native_gate_bounds_child_execution(cls, tmp_path: Path) -> None:
        """The admitted child cannot outlive the declared execution budget."""
        output = cls._native_gate(tmp_path, "import time; time.sleep(60)", "2")
        tm.that(output.outcome.timed_out, eq=False)
        tm.that(output.outcome.raw_return_code, eq=124)

    @classmethod
    def _native_gate(
        cls, tmp_path: Path, program: str, budget: str
    ) -> p.Cli.CommandOutput:
        """Invoke the installed CLI against an isolated admission queue.

        Returns:
            The native route output with JSON logging and its shell status.

        """
        settings_type = tm.instance(
            FlextInfraCli.runtime_bootstrap_options().settings_type,
            p.ModelType,
        )
        env_prefix = tm.instance(settings_type.model_config.get("env_prefix"), str)
        return tm.ok(
            u.Cli.run(
                [
                    sys.executable,
                    "-m",
                    "flext_infra",
                    "workspace",
                    "native-gate",
                    "--repository-root",
                    str(tmp_path),
                    "--budget-seconds",
                    budget,
                    f"--argv={sys.executable}",
                    "--argv=-c",
                    f"--argv={program}",
                ],
                m.Cli.RunRequest(
                    check=False,
                    timeout=10,
                    env={
                        **cls._environment(tmp_path, "normal"),
                        f"{env_prefix}LOGGING_PROFILE": "json",
                    },
                    remove_env_keys=[c.Infra.GATE_ADMISSION_TICKET_ENV],
                ),
            )
        )

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @pytest.mark.parametrize("hot", [False, True])
    def test_gates_are_admitted_one_at_a_time_in_fifo_order(
        cls, tmp_path: Path, *, hot: bool
    ) -> None:
        """Normal pressure permits serial FIFO progress even on a hot host."""
        environment = cls._environment(tmp_path, "normal")
        if hot:
            TestsFlextInfraGateAdmissionHolder.declare_pressure(tmp_path, 100.0)
        # Start interpreters together. FIFO follows ticket order, not spawn order.
        gates = {name: cls._gate(environment, name) for name in ("a", "b", "c")}
        try:
            deadline = time.monotonic() + _WAIT_SECONDS
            while len(cls._tickets(tmp_path)) < len(gates):
                tm.that(time.monotonic() < deadline, eq=True)
                time.sleep(0.05)
            first, second, third = (
                m.Infra.GateTicket.model_validate_json(path.read_bytes()).gate
                for path in cls._tickets(tmp_path)
            )
            cls._await(tmp_path / f"{first}.started", gates[first])
            for name in (second, third):
                cls._await_waiting(tmp_path, gates[name])
                tm.that((tmp_path / f"{name}.started").exists(), eq=False)
            (tmp_path / f"{first}.release").touch()
            cls._await(tmp_path / f"{second}.started", gates[second])
            tm.that((tmp_path / f"{third}.started").exists(), eq=False)
        finally:
            for name in gates:
                (tmp_path / f"{name}.release").touch()
            for process in gates.values():
                tm.that(tm.ok(process.wait(timeout=_WAIT_SECONDS)), eq=0)
        for earlier, later in ((first, second), (second, third)):
            end = (tmp_path / f"{earlier}.ended").read_text(encoding="utf-8")
            start = (tmp_path / f"{later}.started").read_text(encoding="utf-8")
            tm.that(float(start) >= float(end), eq=True)
        tm.that("position 1" in gates[second].stderr, eq=True)
        tm.that(f"{first} pid" in gates[second].stderr, eq=True)

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_normal_pressure_admits_one_and_queues_the_second(
        cls, tmp_path: Path
    ) -> None:
        """Without a pressure source one gate runs per host and the next waits."""
        environment = cls._environment(tmp_path, None)
        queue = tmp_path / "state" / Path(*c.Infra.GATE_ADMISSION_STATE_PARTS)
        queue.mkdir(parents=True)
        lock = TestsFlextInfraGateAdmissionHolder.plant(
            queue, 1, c.Infra.VERB_CHECK, repository=tmp_path / "blocker"
        )

        def release() -> None:
            deadline = time.monotonic() + _WAIT_SECONDS
            while (
                len(cls._tickets(tmp_path)) < _QUEUED_WITH_BLOCKER
                and time.monotonic() < deadline
            ):
                time.sleep(0.05)
            os.close(lock)

        helper = threading.Thread(target=release, daemon=True)
        helper.start()
        try:
            second = cls._gate(environment, "second")
            cls._await_waiting(tmp_path, second)
            tm.that((tmp_path / "second.started").exists(), eq=False)
        finally:
            helper.join(timeout=_WAIT_SECONDS)
        cls._await(tmp_path / "second.started")
        tm.that(cls._release(tmp_path, "second", second), eq=0)

    @classmethod
    def test_admitted_route_status_is_returned_unchanged(cls, tmp_path: Path) -> None:
        """An admitted route leaves with its own status."""
        environment = cls._environment(tmp_path, None)
        gate = cls._gate(
            environment,
            "failing",
            TestsFlextInfraGateAdmissionHolder.Mode.FAIL,
        )
        cls._await(tmp_path / "failing.started")
        tm.that(
            cls._release(tmp_path, "failing", gate),
            eq=TestsFlextInfraGateAdmissionHolder.FAILURE_STATUS,
        )

    @classmethod
    def test_unresolvable_tool_fails_before_the_route_queues(
        cls, tmp_path: Path
    ) -> None:
        """Preflight refuses a route whose declared tools cannot resolve.

        With no Mise on the PATH no declared tool resolves, so the route ends
        before it writes a ticket: the queue never holds a slot for it.
        """
        environment = {**cls._environment(tmp_path, None), "PATH": str(tmp_path)}
        gate = cls._gate(environment, "preflight")
        tm.that(tm.ok(gate.wait(timeout=_WAIT_SECONDS)), ne=0)
        tm.fail((tmp_path / "preflight.started").exists())
        queue = tmp_path / "state" / Path(*c.Infra.GATE_ADMISSION_STATE_PARTS)
        tm.that(
            [path.name for path in queue.glob("*.json")] if queue.is_dir() else [],
            empty=True,
        )

    @classmethod
    def test_budget_armed_at_admission_ends_the_route_with_the_timeout_status(
        cls, tmp_path: Path
    ) -> None:
        """A route that outlives its budget stops with the timeout status."""
        environment = cls._environment(tmp_path, None)
        gate = cls._gate(environment, "slow", policy=(2, False))
        cls._await(tmp_path / "slow.started")
        tm.that(
            tm.ok(gate.wait(timeout=_WAIT_SECONDS)),
            eq=c.Infra.PROCESS_TIMEOUT_EXIT_CODE,
        )
        tm.that((tmp_path / "slow.ended").exists(), eq=False)

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_queue_wait_never_counts_against_the_budget(cls, tmp_path: Path) -> None:
        """A waiter queued longer than its budget still runs once admitted."""
        environment = cls._environment(tmp_path, "normal")
        queue = tmp_path / "state" / Path(*c.Infra.GATE_ADMISSION_STATE_PARTS)
        queue.mkdir(parents=True)
        lock = TestsFlextInfraGateAdmissionHolder.plant(
            queue, 1, c.Infra.VERB_CHECK, repository=tmp_path / "blocker"
        )

        budget_seconds = 2

        def release() -> None:
            deadline = time.monotonic() + _WAIT_SECONDS
            while (
                len(cls._tickets(tmp_path)) < _QUEUED_WITH_BLOCKER
                and time.monotonic() < deadline
            ):
                time.sleep(0.05)
            # Keep the blocker past the waiter's declared budget after its
            # ticket exists: the measured queue wait is then real.
            time.sleep(budget_seconds)
            os.close(lock)

        helper = threading.Thread(target=release, daemon=True)
        helper.start()
        try:
            waiter = cls._gate(environment, "waiter", policy=(budget_seconds, False))
            cls._await(tmp_path / "waiter.started")
            ticket = m.Infra.GateTicket.model_validate_json(
                TestsFlextInfraGateAdmission._ticket_of(tmp_path, waiter).read_bytes()
            )
            admitted = tm.not_none(ticket.admitted_at)
            (tmp_path / "waiter.release").write_text("", encoding="utf-8")
            tm.that(tm.ok(waiter.wait(timeout=_WAIT_SECONDS)), eq=0)
            tm.that(
                admitted - ticket.enqueued_at >= timedelta(seconds=budget_seconds),
                eq=True,
            )
        finally:
            helper.join(timeout=_WAIT_SECONDS)

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_dead_holder_frees_its_slot_by_liveness(cls, tmp_path: Path) -> None:
        """A killed holder's slot goes to the next waiter without any TTL wait."""
        environment = cls._environment(tmp_path, "normal")
        holder = cls._gate(environment, "holder")
        cls._await(tmp_path / "holder.started")
        waiter = cls._gate(environment, "waiter")
        cls._await_waiting(tmp_path, waiter)
        tm.that((tmp_path / "waiter.started").exists(), eq=False)
        tm.ok(holder.kill())
        tm.ok(holder.wait(timeout=_WAIT_SECONDS))
        (tmp_path / "holder.release").write_text("", encoding="utf-8")
        cls._await(tmp_path / "waiter.started")
        tm.that(cls._release(tmp_path, "waiter", waiter), eq=0)

    @classmethod
    def test_live_holder_is_never_reclaimed(cls, tmp_path: Path) -> None:
        """A live owner keeps its slot even when its heartbeat is stale."""
        environment = cls._environment(tmp_path, "normal")
        queue = tmp_path / "state" / Path(*c.Infra.GATE_ADMISSION_STATE_PARTS)
        queue.mkdir(parents=True)
        stale = datetime.now(UTC) - timedelta(days=1)
        ticket = queue / f"{1:020d}{c.Infra.GATE_ADMISSION_TICKET_SUFFIX}"
        ticket.write_text(
            m.Infra.GateTicket(
                sequence=1,
                pid=os.getpid(),
                gate="stalled",
                repository=str(tmp_path),
                enqueued_at=stale,
                admitted_at=stale,
                heartbeat_at=stale,
            ).model_dump_json(),
            encoding="utf-8",
        )
        (queue / c.Infra.GATE_ADMISSION_SEQUENCE_FILE).write_text("1", encoding="utf-8")
        liveness = queue / f"{ticket.name}{c.Infra.GATE_ADMISSION_LIVENESS_SUFFIX}"
        lock = os.open(liveness, os.O_RDWR | os.O_CREAT | os.O_CLOEXEC, 0o600)
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        waiter_root = tmp_path / "waiter-root"
        waiter_root.mkdir()
        waiter = cls._gate(environment, "waiter", root=waiter_root)
        try:
            cls._await_waiting(tmp_path, waiter)
            policy = FlextInfraConfig.fetch_global().Infra.gate_admission
            time.sleep(policy.poll_seconds + 0.5)
            tm.that(ticket.exists(), eq=True)
            tm.that((waiter_root / "waiter.started").exists(), eq=False)
        finally:
            os.close(lock)
        cls._await(waiter_root / "waiter.started", waiter)
        tm.that(cls._release(waiter_root, "waiter", waiter), eq=0)
        tm.that("released ticket 1" in waiter.stderr, eq=True)

    @classmethod
    def test_nested_gate_runs_under_its_ancestor_ticket(cls, tmp_path: Path) -> None:
        """A gate started inside an admitted gate never queues behind itself."""
        environment = cls._environment(tmp_path, "normal")
        gate = cls._gate(
            environment,
            "outer",
            TestsFlextInfraGateAdmissionHolder.Mode.NESTED,
        )
        cls._await(tmp_path / "outer.started")
        tm.that(cls._release(tmp_path, "outer", gate), eq=0)
        tm.that((tmp_path / "outer.nested").exists(), eq=True)
        admission = FlextInfraConfig.fetch_global().Infra.codegen.make.admission
        tm.that(
            {path.stem for path in tmp_path.glob("*.light")},
            eq={admission.light_test_verb},
        )
        tm.that(
            {path.stem for path in tmp_path.glob("*.inherited")},
            eq={c.Infra.VERB_TEST, c.Infra.VERB_TEST_FULL, c.Infra.VERB_TEST_HARNESS},
        )

    @classmethod
    def _assert_snapshot_admits_with_one_warning(
        cls,
        tmp_path: Path,
        environment: dict[str, str],
        snapshot: Path,
        capfd: FlextInfraTestRunner.nodes.CaptureFixture[str],
    ) -> None:
        """One holder samples the snapshot; a second process stays silent."""
        first = cls._gate(environment, "first")
        cls._await(tmp_path / "first.started")
        tm.that(cls._release(tmp_path, "first", first), eq=0)
        tm.that(first.stderr.count(f"host pressure snapshot {snapshot}"), eq=1)
        # The marker is the owner's cross-process record: this process reads
        # the same file and must not warn again (no second holder needed).
        queue = tmp_path / "state" / Path(*c.Infra.GATE_ADMISSION_STATE_PARTS)
        pressure = c.Infra.GATE_ADMISSION_PRESSURE_FILE_ENV
        saved = {key: os.environ.get(key) for key in {*environment, pressure}}
        os.environ.update(environment)
        if pressure not in environment:
            os.environ.pop(pressure, None)
        FlextInfraConfig.reset_for_testing()
        try:
            capfd.readouterr()
            tm.that(u.Infra.gate_admission_hot(queue) is None, eq=True)
        finally:
            for key, value in saved.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value
            FlextInfraConfig.reset_for_testing()
        captured = capfd.readouterr()
        tm.that(
            f"host pressure snapshot {snapshot}" in captured.out + captured.err,
            eq=False,
        )

    @classmethod
    def _succeed(cls, tmp_path: Path, environment: dict[str, str]) -> None:
        """Run one full-weight gate to success, opening its repeat window."""
        (tmp_path / "check.started").unlink(missing_ok=True)
        gate = cls._gate(environment, "check", policy=(3600, True))
        cls._await(tmp_path / "check.started")
        tm.that(cls._release(tmp_path, "check", gate), eq=0)
        (tmp_path / "check.release").unlink()

    @classmethod
    def test_success_refuses_its_repeat_inside_the_window(cls, tmp_path: Path) -> None:
        """A second full-weight run inside the window fails before it queues."""
        environment = cls._environment(tmp_path, None)
        cls._succeed(tmp_path, environment)
        (tmp_path / "check.started").unlink()
        repeated = cls._gate(environment, "check", policy=(3600, True))
        tm.that(
            tm.ok(repeated.wait(timeout=_WAIT_SECONDS)),
            eq=c.Infra.GATE_ADMISSION_REFUSED_EXIT_CODE,
        )
        tm.that((tmp_path / "check.started").exists(), eq=False)
        window = FlextInfraConfig.fetch_global().Infra.gate_admission.repeat.check
        tm.that(window.lighter in repeated.stderr, eq=True)
        tm.that("never a pass" in repeated.stderr, eq=True)

    @classmethod
    def test_failed_run_never_opens_a_repeat_window(cls, tmp_path: Path) -> None:
        """Only a success is recorded; the corrected run is always admitted."""
        environment = cls._environment(tmp_path, None)
        failing = cls._gate(
            environment,
            "check",
            TestsFlextInfraGateAdmissionHolder.Mode.FAIL,
            policy=(3600, True),
        )
        cls._await(tmp_path / "check.started")
        tm.that(
            cls._release(tmp_path, "check", failing),
            eq=TestsFlextInfraGateAdmissionHolder.FAILURE_STATUS,
        )
        (tmp_path / "check.release").unlink()
        cls._succeed(tmp_path, environment)

    @classmethod
    def test_ci_runner_and_pre_push_hook_are_not_repeat_limited(
        cls, tmp_path: Path
    ) -> None:
        """The CI token and prek's pre-push stage run inside an open window."""
        environment = cls._environment(tmp_path, None)
        lane = tmp_path / "lane-check"
        # This process opens the window: a third holder would only add its start-up.
        with cls._waiting_here(environment):
            with u.Infra.gate_admitted("check", lane, None) as ticket:
                u.Infra.gate_repeat_record(ticket)
            window = FlextInfraConfig.fetch_global().Infra.gate_admission.repeat.check
            with pytest.raises(SystemExit):
                u.Infra.gate_repeat_refuse("check", lane, window)
        ci = FlextInfraConfig.fetch_global().Infra.codegen.make.ci
        cls._succeed(tmp_path, {**environment, ci.variable: ci.value})
        cls._succeed(
            tmp_path,
            {
                **environment,
                c.Infra.GATE_REPEAT_HOOK_STAGE_ENV: (
                    c.Infra.GATE_REPEAT_EXEMPT_HOOK_STAGE
                ),
            },
        )

    class TestsFlextInfraGateAdmissionConvergence:
        """Prove full-gate exclusivity, converging-check queueing and gate naming."""

        @staticmethod
        @FlextInfraTestRunner.nodes.mark.slow
        def test_full_gate_holder_admits_no_second_gate(tmp_path: Path) -> None:
            """A full gate runs alone: the next process of the lane is refused."""
            environment = TestsFlextInfraGateAdmission._environment(tmp_path, None)
            with TestsFlextInfraGateAdmission._waiting_here(environment):
                with u.Infra.gate_admitted(c.Infra.VERB_CHECK_FULL, tmp_path, None):
                    normal = TestsFlextInfraGateAdmission._gate_in(
                        environment, c.Infra.VERB_CHECK, tmp_path
                    )
                    tm.that(tm.ok(normal.wait(timeout=_WAIT_SECONDS)) != 0, eq=True)
                    tm.that("a second enqueue is refused" in normal.stderr, eq=True)
                    tm.that(
                        (tmp_path / f"{c.Infra.VERB_CHECK}.started").exists(), eq=False
                    )
                with u.Infra.gate_admitted(
                    c.Infra.VERB_CHECK, tmp_path, None
                ) as admitted:
                    tm.that(admitted.gate, eq=c.Infra.VERB_CHECK)

        @staticmethod
        @FlextInfraTestRunner.nodes.mark.parametrize(
            ("selection", "expected"),
            [
                (True, c.Infra.GATE_ADMISSION_MODIFICATION),
                (False, c.Infra.GATE_ADMISSION_MODIFICATION_FULL),
            ],
        )
        def test_mod_gate_name_follows_the_selection(
            *, selection: bool, expected: str
        ) -> None:
            """A selected mod admits as ``mod``; an unselected one as ``mod-full``."""
            tm.that(u.Infra.gate_admission_mod_gate(selection=selection), eq=expected)

        @staticmethod
        def test_check_gate_name_is_distinct_per_weight_and_convergence() -> None:
            """Each (complete, converge) pair maps to its own gate constant."""
            names = {
                (complete, converge): u.Infra.gate_admission_check_gate(
                    complete=complete, converge=converge
                )
                for complete in (False, True)
                for converge in (False, True)
            }
            tm.that(
                names,
                eq={
                    (False, False): c.Infra.VERB_CHECK,
                    (False, True): c.Infra.GATE_ADMISSION_CHECK_CONVERGING,
                    (True, False): c.Infra.VERB_CHECK_FULL,
                    (True, True): c.Infra.GATE_ADMISSION_CHECK_FULL_CONVERGING,
                },
            )
            tm.that(len(set(names.values())), eq=len(names))

        @staticmethod
        def test_converging_check_budget_adds_the_declared_convergence_budget() -> None:
            """Converging adds exactly ``converge.budget_seconds`` to the same gates."""
            gates, grace = 90, 7
            plain = u.Infra.gate_admission_check_budget(gates, grace, converge=False)
            converging = u.Infra.gate_admission_check_budget(
                gates, grace, converge=True
            )
            extra = FlextInfraConfig.fetch_global().Infra.gate_admission.converge
            tm.that(
                converging.budget_seconds,
                eq=plain.budget_seconds + extra.budget_seconds,
            )
            tm.that(converging.grace_seconds, eq=plain.grace_seconds)

        @staticmethod
        @FlextInfraTestRunner.nodes.mark.slow
        def test_recorded_mod_full_refuses_under_the_route_gate_name(
            tmp_path: Path,
        ) -> None:
            """The name the mod route derives is the one recorded and then refused."""
            environment = TestsFlextInfraGateAdmission._environment(tmp_path, None)
            name = u.Infra.gate_admission_mod_gate(selection=False)
            first = TestsFlextInfraGateAdmission._gate(
                environment, name, policy=(3600, True)
            )
            TestsFlextInfraGateAdmission._await(tmp_path / f"{name}.started", first)
            tm.that(TestsFlextInfraGateAdmission._release(tmp_path, name, first), eq=0)
            (tmp_path / f"{name}.started").unlink()
            repeated = TestsFlextInfraGateAdmission._gate(
                environment, name, policy=(3600, True)
            )
            tm.that(
                tm.ok(repeated.wait(timeout=_WAIT_SECONDS)),
                eq=c.Infra.GATE_ADMISSION_REFUSED_EXIT_CODE,
            )
            tm.that((tmp_path / f"{name}.started").exists(), eq=False)

        @staticmethod
        @FlextInfraTestRunner.nodes.mark.slow
        def test_converging_checks_serialize_per_host(tmp_path: Path) -> None:
            """Converging checks run one at a time on the host, any workspace."""
            environment = TestsFlextInfraGateAdmission._environment(tmp_path, "normal")
            gate = c.Infra.GATE_ADMISSION_CHECK_CONVERGING
            first_root, other_root = tmp_path / "first", tmp_path / "other"
            first_root.mkdir()
            other_root.mkdir()
            processes = {
                first_root: TestsFlextInfraGateAdmission._gate_in(
                    environment, gate, first_root
                )
            }
            try:
                TestsFlextInfraGateAdmission._await(
                    first_root / f"{gate}.started", processes[first_root]
                )
                processes[other_root] = TestsFlextInfraGateAdmission._gate_in(
                    environment, gate, other_root
                )
                TestsFlextInfraGateAdmission._await_waiting(
                    tmp_path, processes[other_root]
                )
                tm.that((other_root / f"{gate}.started").exists(), eq=False)
                (first_root / f"{gate}.release").write_text("", encoding="utf-8")
                TestsFlextInfraGateAdmission._await(
                    other_root / f"{gate}.started", processes[other_root]
                )
            finally:
                for root, process in processes.items():
                    if process.poll() is None:
                        (root / f"{gate}.release").write_text("", encoding="utf-8")
                    tm.ok(process.wait(timeout=_WAIT_SECONDS))

    class TestsFlextInfraGateAdmissionSnapshot:
        """Prove an expired, missing or undeclared snapshot admits with one WARNING."""

        @staticmethod
        @FlextInfraTestRunner.nodes.mark.slow
        def test_expired_pressure_snapshot_admits_with_one_warning(
            tmp_path: Path, capfd: FlextInfraTestRunner.nodes.CaptureFixture[str]
        ) -> None:
            """An expired snapshot never blocks: it admits at the declared capacity."""
            environment = TestsFlextInfraGateAdmission._environment(tmp_path, "high")
            snapshot = Path(environment[c.Infra.GATE_ADMISSION_PRESSURE_FILE_ENV])
            snapshot.write_text(
                json.dumps({
                    "level": "high",
                    "observed_at": (datetime.now(UTC) - timedelta(hours=2)).isoformat(),
                    "valid_seconds": 60,
                }),
                encoding="utf-8",
            )
            TestsFlextInfraGateAdmission._assert_snapshot_admits_with_one_warning(
                tmp_path, environment, snapshot, capfd
            )

        @staticmethod
        @FlextInfraTestRunner.nodes.mark.slow
        def test_missing_pressure_snapshot_admits_with_one_warning(
            tmp_path: Path, capfd: FlextInfraTestRunner.nodes.CaptureFixture[str]
        ) -> None:
            """A declared snapshot that does not exist never blocks either."""
            environment = TestsFlextInfraGateAdmission._environment(tmp_path, "high")
            snapshot = Path(environment[c.Infra.GATE_ADMISSION_PRESSURE_FILE_ENV])
            snapshot.unlink()
            TestsFlextInfraGateAdmission._assert_snapshot_admits_with_one_warning(
                tmp_path, environment, snapshot, capfd
            )

        @staticmethod
        @FlextInfraTestRunner.nodes.mark.slow
        def test_undeclared_snapshot_resolves_from_the_typed_config(
            tmp_path: Path, capfd: FlextInfraTestRunner.nodes.CaptureFixture[str]
        ) -> None:
            """Without the override variable the declared path is read, warned once."""
            environment = TestsFlextInfraGateAdmission._environment(tmp_path, None)
            declared = FlextInfraConfig.fetch_global().Infra.codegen.make.admission
            snapshot = tmp_path / "state" / declared.pressure_file
            TestsFlextInfraGateAdmission._assert_snapshot_admits_with_one_warning(
                tmp_path, environment, snapshot, capfd
            )

    class TestsFlextInfraGateAdmissionExpiry:
        """Prove a hung holder is expired once, however its heartbeat behaves."""

        @staticmethod
        def _await_condition(check: Callable[[], bool], what: str) -> None:
            """Poll until ``check`` holds, failing with ``what`` after the wait."""
            deadline = time.monotonic() + _WAIT_SECONDS
            while not check():
                tm.that(time.monotonic() < deadline, eq=True, msg=f"never held: {what}")
                time.sleep(0.2)

        @staticmethod
        def _polling_environment(root: Path) -> dict[str, str]:
            """Declare a fixed one-second poll, so expiry never waits on backoff.

            Returns:
                The environment of every gate process in the case.

            """
            return {
                **TestsFlextInfraGateAdmission._environment(root, None),
                **TestsFlextInfraGateAdmissionHolder.declare_pressure(
                    root, 0.0, poll_seconds=1
                ),
            }

        @classmethod
        @FlextInfraTestRunner.nodes.mark.slow
        def test_hung_main_thread_with_a_live_heartbeat_is_expired(
            cls, tmp_path: Path
        ) -> None:
            """A holder whose main thread ignores its deadline is expired and killed.

            The holder's heartbeat thread keeps running, but it stops renewing at
            the ticket's deadline; the next waiter then expires the holder and
            takes its slot.
            """
            environment = cls._polling_environment(tmp_path)
            hung = TestsFlextInfraGateAdmission._gate(
                environment,
                "hung",
                TestsFlextInfraGateAdmissionHolder.Mode.HANG,
                policy=(2, False),
            )
            TestsFlextInfraGateAdmission._await(tmp_path / "hung.started", hung)
            # The next waiter is this process: a second holder would only add its
            # own start-up to the case.
            with (
                TestsFlextInfraGateAdmission._waiting_here(environment),
                u.Infra.gate_admitted(
                    "second", tmp_path / "second-root", None
                ) as second,
            ):
                tm.that(second.admitted_at, none=False)
                tm.that(tm.ok(hung.wait(timeout=_WAIT_SECONDS)) != 0, eq=True)

        @staticmethod
        def _freeze_past_budget(
            holder: p.Cli.ManagedProcess, ticket: Path, budget: int
        ) -> None:
            """Stop a real holder and age its lease past the budget.

            The queue lock is held meanwhile, so the holder never stops with the
            lock taken and no reader is halfway through the ticket.
            """
            with (ticket.parent / c.Infra.GATE_ADMISSION_QUEUE_LOCK).open("a") as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                os.kill(holder.pid, signal.SIGSTOP)
                record = m.Infra.GateTicket.model_validate_json(ticket.read_bytes())
                aged = record.heartbeat_at - timedelta(seconds=budget + 1)
                ticket.write_text(
                    record.model_copy(update={"heartbeat_at": aged}).model_dump_json(),
                    encoding="utf-8",
                )

        @classmethod
        @FlextInfraTestRunner.nodes.mark.slow
        def test_a_late_heartbeat_never_earns_a_second_expiry_signal(
            cls, tmp_path: Path
        ) -> None:
            """A real holder whose lease outlives its budget is signalled only once.

            The holder is stopped (its heartbeat thread with it) once a waiter
            queues, its lease is aged past the budget in the ticket, and it is
            continued after the waiter expires it: the late heartbeat renews the
            lease and keeps ``expired_at``. Stopped and aged again, the holder
            earns no second signal.
            The holder's own deadline timer signals first, before the freeze.
            """
            environment = cls._polling_environment(tmp_path)
            queue = tmp_path / "state" / Path(*c.Infra.GATE_ADMISSION_STATE_PARTS)
            # The late renewal must land before the deadline (budget plus grace),
            # so the case never spends the budget waiting for the lease to age.
            budget = 10
            holder = TestsFlextInfraGateAdmission._gate(
                environment,
                "late",
                TestsFlextInfraGateAdmissionHolder.Mode.COUNT,
                policy=(budget, False),
            )
            TestsFlextInfraGateAdmission._await(tmp_path / "late.armed", holder)
            ticket = next(queue.glob(f"*{c.Infra.GATE_ADMISSION_TICKET_SUFFIX}"))

            def record() -> p.Infra.GateTicket:
                return m.Infra.GateTicket.model_validate_json(ticket.read_bytes())

            second_root = tmp_path / "second-root"
            second_root.mkdir()
            second = TestsFlextInfraGateAdmission._gate(
                environment, "second", root=second_root
            )
            alarms = tmp_path / "late.alarms"
            try:
                cls._await_condition(
                    lambda: (
                        alarms.exists() and alarms.read_text(encoding="utf-8") == "x"
                    ),
                    "the holder's own deadline signal",
                )
                TestsFlextInfraGateAdmission._await_waiting(tmp_path, second)
                cls._freeze_past_budget(holder, ticket, budget)
                cls._await_condition(lambda: record().expired_at is not None, "expiry")
                expired_at = record().expired_at
                os.kill(holder.pid, signal.SIGCONT)
                cls._await_condition(
                    lambda: alarms.read_text(encoding="utf-8") == "xx",
                    "the waiter's signal",
                )
                cls._await_condition(
                    lambda: (
                        expired_at is not None and record().heartbeat_at > expired_at
                    ),
                    "late heartbeat",
                )
                tm.that(record().expired_at, eq=expired_at)
                cls._freeze_past_budget(holder, ticket, budget)
                # Longer than one poll: a waiter sweep read the aged lease again.
                time.sleep(1.5)
                os.kill(holder.pid, signal.SIGCONT)
                # A signal sent while the holder was stopped is delivered now.
                time.sleep(0.5)
                tm.that(alarms.read_text(encoding="utf-8"), eq="xx")
                tm.that(record().expired_at, eq=expired_at)
            finally:
                os.kill(holder.pid, signal.SIGCONT)
                tm.that(
                    TestsFlextInfraGateAdmission._release(tmp_path, "late", holder),
                    eq=0,
                )
                tm.that(
                    TestsFlextInfraGateAdmission._release(
                        second_root, "second", second
                    ),
                    eq=0,
                )

    class TestsFlextInfraGateAdmissionOwnership:
        """Prove the queue is obeyed: the wait has no deadline of its own."""

        @classmethod
        @FlextInfraTestRunner.nodes.mark.slow
        def test_the_route_budget_is_armed_only_after_admission(
            cls, tmp_path: Path
        ) -> None:
            """Queue time never consumes the budget the route arms at admission."""
            environment = TestsFlextInfraGateAdmission._environment(tmp_path, "normal")
            queue = tmp_path / "state" / Path(*c.Infra.GATE_ADMISSION_STATE_PARTS)
            queue.mkdir(parents=True)
            lock = TestsFlextInfraGateAdmissionHolder.plant(
                queue, 1, c.Infra.VERB_CHECK, repository=tmp_path / "blocker"
            )
            budget_seconds = 60

            def release() -> None:
                # Close the blocker only after the waiter queued: its wait is real.
                deadline = time.monotonic() + _WAIT_SECONDS
                while (
                    len(TestsFlextInfraGateAdmission._tickets(tmp_path))
                    < _QUEUED_WITH_BLOCKER
                    and time.monotonic() < deadline
                ):
                    time.sleep(0.05)
                time.sleep(0.5)
                os.close(lock)

            helper = threading.Thread(target=release, daemon=True)
            helper.start()
            waiter = TestsFlextInfraGateAdmission._gate(
                environment, "waiter", policy=(budget_seconds, False)
            )
            try:
                TestsFlextInfraGateAdmission._await(tmp_path / "waiter.started")
                ticket = m.Infra.GateTicket.model_validate_json(
                    TestsFlextInfraGateAdmission._ticket_of(
                        tmp_path, waiter
                    ).read_bytes()
                )
                admitted = tm.not_none(ticket.admitted_at)
                deadline = tm.not_none(ticket.deadline_at)
                # The blocker outlived the first poll: the wait was real.
                tm.that(admitted - ticket.enqueued_at >= timedelta(seconds=1), eq=True)
                tm.that(
                    deadline - admitted,
                    eq=timedelta(seconds=budget_seconds + 1),
                )
            finally:
                helper.join(timeout=_WAIT_SECONDS)
                tm.that(
                    TestsFlextInfraGateAdmission._release(tmp_path, "waiter", waiter),
                    eq=0,
                )

        @classmethod
        @FlextInfraTestRunner.nodes.mark.slow
        def test_a_process_outside_the_owner_ancestry_obeys_the_queue(
            cls, tmp_path: Path
        ) -> None:
            """A process that is neither the owner nor its descendant enqueues."""
            environment = TestsFlextInfraGateAdmission._environment(tmp_path, "normal")
            owner = TestsFlextInfraGateAdmission._gate(environment, "owner")
            TestsFlextInfraGateAdmission._await(tmp_path / "owner.started")
            owner_ticket = TestsFlextInfraGateAdmission._ticket_of(tmp_path, owner)
            background_root = tmp_path / "background"
            background_root.mkdir()
            background = tm.ok(
                u.Cli.process_start(
                    [
                        sys.executable,
                        "-m",
                        "tests.fixtures.gate_admission_holder",
                        "background",
                        str(background_root),
                        TestsFlextInfraGateAdmissionHolder.Mode.HOLD,
                        "3600",
                        "--repository",
                        str(background_root),
                    ],
                    cwd=Path.cwd(),
                    start_new_session=True,
                    options=m.Cli.ProcessOptions(
                        env={
                            **environment,
                            c.Infra.GATE_ADMISSION_TICKET_ENV: str(owner_ticket),
                        },
                    ),
                )
            )
            try:
                TestsFlextInfraGateAdmission._await_waiting(tmp_path, background)
                tm.that((background_root / "background.started").exists(), eq=False)
                tm.that(len(TestsFlextInfraGateAdmission._tickets(tmp_path)), eq=2)
                tm.that(
                    TestsFlextInfraGateAdmission._release(tmp_path, "owner", owner),
                    eq=0,
                )
                TestsFlextInfraGateAdmission._await(
                    background_root / "background.started"
                )
                (background_root / "background.release").write_text(
                    "", encoding="utf-8"
                )
                tm.that(tm.ok(background.wait(timeout=_WAIT_SECONDS)), eq=0)
            finally:
                if background.poll() is None:
                    tm.ok(background.kill())
                    tm.ok(background.wait(timeout=_WAIT_SECONDS))

        @classmethod
        @FlextInfraTestRunner.nodes.mark.slow
        def test_a_descendant_in_a_new_session_inherits_its_ancestor_ticket(
            cls, tmp_path: Path
        ) -> None:
            """Ancestry decides inheritance: a setsid child stays covered."""
            environment = TestsFlextInfraGateAdmission._environment(tmp_path, "normal")
            queue = tmp_path / "state" / Path(*c.Infra.GATE_ADMISSION_STATE_PARTS)
            queue.mkdir(parents=True)
            now = datetime.now(UTC)
            ticket = queue / f"{1:020d}{c.Infra.GATE_ADMISSION_TICKET_SUFFIX}"
            ticket.write_text(
                m.Infra.GateTicket(
                    sequence=1,
                    pid=os.getpid(),
                    gate="suite",
                    repository=str(tmp_path),
                    enqueued_at=now,
                    admitted_at=now,
                    heartbeat_at=now,
                ).model_dump_json(),
                encoding="utf-8",
            )
            (queue / c.Infra.GATE_ADMISSION_SEQUENCE_FILE).write_text(
                "1", encoding="utf-8"
            )
            lock = os.open(
                queue / f"{ticket.name}{c.Infra.GATE_ADMISSION_LIVENESS_SUFFIX}",
                os.O_RDWR | os.O_CREAT | os.O_CLOEXEC,
                0o600,
            )
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            ci = FlextInfraConfig.fetch_global().Infra.codegen.make.ci
            try:
                child = tm.ok(
                    u.Cli.process_start(
                        [
                            sys.executable,
                            "-m",
                            "tests.fixtures.gate_admission_holder",
                            "descendant",
                            str(tmp_path),
                            TestsFlextInfraGateAdmissionHolder.Mode.HOLD,
                            "3600",
                        ],
                        cwd=Path.cwd(),
                        start_new_session=True,
                        options=m.Cli.ProcessOptions(
                            env={
                                **environment,
                                c.Infra.GATE_ADMISSION_TICKET_ENV: str(ticket),
                            },
                            remove_env_keys=[
                                ci.variable,
                                ci.remote_variable,
                                c.Infra.GATE_REPEAT_HOOK_STAGE_ENV,
                            ],
                        ),
                    )
                )
                try:
                    # The same repository as the ticket: a lost cover refuses here.
                    TestsFlextInfraGateAdmission._await(
                        tmp_path / "descendant.started", child
                    )
                    (tmp_path / "descendant.release").write_text("", encoding="utf-8")
                    tm.that(tm.ok(child.wait(timeout=_WAIT_SECONDS)), eq=0)
                finally:
                    if child.poll() is None:
                        tm.ok(child.kill())
                        tm.ok(child.wait(timeout=_WAIT_SECONDS))
            finally:
                os.close(lock)
