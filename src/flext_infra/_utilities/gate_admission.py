"""Host-wide FIFO admission for heavy gates (FLEXT ADR-032).

Every heavy gate on one host joins one queue under the user's state home.
A ticket's owner holds an exclusive liveness lock for its whole life, so a
dead owner frees its slot the moment any waiter looks, and a live owner is
never reclaimed while its heartbeat, renewed for the whole declared budget,
is younger than that budget; an older heartbeat marks a hung owner, which a
waiter expires and sweeps. Admission is FIFO within a workspace within each admission
class: ``batch`` (every route but the commit hook's) and ``interactive`` (the
commit hook's commit-stage check and its tests), each with its own declared
capacity, so batch convergence never occupies a commit-hook slot and a batch
route never takes one (ADR-032 amendment 2026-12-11). A second commit borrows the
batch slot while no batch gate runs or waits and the host reports current normal
pressure, so the host total never grows (operator decision 2027-01-02). Above the
CPU or disk pressure ceiling, the first eligible batch waiter may start only when no
batch run is admitted and the host-budget owner reports current normal pressure.
High or critical pressure holds all batch work, except that a batch gate past its
overdue wait starts between two commits unless pressure is critical. One commit
takes one turn: its passed check keeps the interactive slot for its tests.
Commit hooks are exempt from the
hot-host wait and still honor their class and workspace limits (ADR-032
amendment 2026-12-12). A waiter obeys the queue with no deadline of its own
(operator order 2026-12-18): the run budget is armed only after admission, so
queue time never consumes it and a background verb waits in the queue instead
of dying on it. One lane holds at most one live ticket, whatever its gate, and a
process inherits an ancestor's ticket only while that owner covers it (ADR-032
amendment 2026-12-18). An
expired or missing pressure snapshot never makes the host hot: it logs one
WARNING per snapshot, except on a CI runner, which has no host-budget owner
and does not consult the snapshot (ADR-032 amendment 2026-12-12).
A full-weight run that succeeded in a checkout is refused before it queues
while its declared repeat window is open.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import hashlib
import os
import signal
import threading
import time
from collections.abc import Generator, Iterable, Sequence
from contextlib import contextmanager, suppress
from datetime import UTC, datetime, timedelta
from pathlib import Path

from flext_cli import u

from flext_infra import c, config, m, p, settings
from flext_infra._utilities import (
    FlextInfraUtilitiesBase,
    FlextInfraUtilitiesMiseBinary,
    FlextInfraUtilitiesProjectDiscovery,
)

if os.name != "nt":
    import fcntl


class FlextInfraUtilitiesGateAdmission:
    """Admit heavy gates through one per-host FIFO queue."""

    @staticmethod
    def gate_admission_root() -> Path:
        """Derive the per-user, per-host queue directory.

        Returns:
            The versioned queue directory below the platform state root.

        """
        return settings.platform_state_root().joinpath(
            *c.Infra.GATE_ADMISSION_STATE_PARTS
        )

    @classmethod
    def gate_admission_hot(
        cls, root: Path, *, idle: bool = False, overdue: bool = False
    ) -> str | None:
        """Name why the host is too hot to admit a run, or ``None`` when it is not.

        The host is hot while the kernel's CPU or disk pressure is above its
        execution budget ceiling, or while the published host-pressure level,
        which carries the memory limit, is not normal. The snapshot is the
        declared ``make.admission.pressure_file`` under the state home;
        ``FLEXT_GATE_ADMISSION_PRESSURE_FILE`` only overrides that path.
        A current normal snapshot allows the caller to start one gate
        on a hot host while ``idle`` holds: no batch run is admitted for a batch
        gate, no run at all for an interactive one. Without that evidence the
        CPU and disk ceilings still apply.
        For an ``overdue`` gate only a current critical snapshot, or a resource
        above its ceiling without a current snapshot, is hot.
        Projected pre-commit hooks remain subject to capacity and workspace
        conflicts even when exempt from pressure checks (2026-12-12).
        An expired or missing snapshot never blocks (operator decision
        2026-12-10): it logs one WARNING per snapshot (path and mtime,
        recorded in ``root``), never with an exception traceback. A CI runner
        has no host-budget owner: without an explicit snapshot override the
        snapshot is not consulted there, so its absence logs nothing (ADR-032
        amendment 2026-12-12); the CPU and disk ceilings still apply. An invalid
        source or snapshot fails loud (see ``_host_snapshot``).

        Returns:
            The reason the host is hot, or ``None``.

        """
        hot_resource = FlextInfraUtilitiesBase.host_hot_resource()
        snapshot = cls._host_snapshot(root)
        if snapshot is None:
            return hot_resource
        current = datetime.now(UTC) >= snapshot.observed_at
        if (
            overdue
            and current
            and snapshot.level is not c.Infra.HostPressureLevel.CRITICAL
        ):
            return None
        if snapshot.level is c.Infra.HostPressureLevel.NORMAL:
            return None if idle and current else hot_resource
        return f"host pressure {snapshot.level}"

    @classmethod
    def _host_snapshot(cls, root: Path) -> m.Infra.HostPressureSnapshot | None:
        """Read the published host pressure while it is valid.

        Returns:
            The snapshot, or ``None`` when it is missing or expired (warned once)
            and on a CI runner without an explicit snapshot override.

        Raises:
            ValueError: If the declared source is not an absolute path, or if
                the snapshot exists but is corrupt or half-written.

        """
        override = u.Cli.process_env().get(c.Infra.GATE_ADMISSION_PRESSURE_FILE_ENV)
        if override is None and cls._ci_runner():
            return None
        if override is None:
            path = (
                settings.platform_state_root()
                / config.Infra.codegen.make.admission.pressure_file
            )
        else:
            path = Path(override)
            if not override.strip() or not path.is_absolute():
                name = c.Infra.GATE_ADMISSION_PRESSURE_FILE_ENV
                msg = f"{name} must be an absolute path"
                raise ValueError(msg)
        try:
            stamp = path.stat().st_mtime_ns
            raw = path.read_bytes()
        except FileNotFoundError:
            stamp, raw = 0, None
        # Warned outside the handler: the log pipeline attaches an active
        # exception as a traceback, and an absence is a state, not an error.
        if raw is None:
            cls._warn_once(
                root, f"{path} {stamp}", f"host pressure snapshot {path} is missing"
            )
            return None
        try:
            snapshot = m.Infra.HostPressureSnapshot.model_validate_json(raw)
        except m.ValidationError as error:
            msg = f"host pressure snapshot {path} is not valid: {error}"
            raise ValueError(msg) from error
        age = (datetime.now(UTC) - snapshot.observed_at).total_seconds()
        if age > snapshot.valid_seconds:
            cls._warn_once(
                root,
                f"{path} {stamp}",
                f"host pressure snapshot {path} is {age:.0f}s old, "
                f"valid for {snapshot.valid_seconds}s",
            )
            return None
        return snapshot

    @staticmethod
    def _warn_once(root: Path, key: str, message: str) -> None:
        """Warn once per snapshot: the last warned ``path mtime`` lives in ``root``."""
        marker = root / c.Infra.GATE_ADMISSION_WARNED_FILE
        if marker.is_file() and marker.read_text(encoding=c.DEFAULT_ENCODING) == key:
            return
        u.Cli.atomic_write_text_file(marker, key).unwrap()
        u.warning(f"gate admission: {message}; admitting without it")

    @staticmethod
    def gate_admission_class() -> c.Infra.GateAdmissionClass:
        """Read the admission class the invoking verb declares.

        The generated commit hook passes the declared
        ``make.admission.hook_admission`` variable on each of its rows; every
        other caller leaves it unset and is batch (ADR-032 amendment
        2026-12-11 item 3).

        Returns:
            The declared class, ``batch`` when the variable is unset.

        Raises:
            ValueError: If the variable names no declared class.

        """
        marker = config.Infra.codegen.make.admission.hook_admission
        value = FlextInfraUtilitiesBase.env_value(
            marker.variable, c.Infra.GateAdmissionClass.BATCH
        )
        try:
            return c.Infra.GateAdmissionClass(value)
        except ValueError as error:
            msg = f"{marker.variable}={value!r} names no admission class"
            raise ValueError(msg) from error

    @staticmethod
    def gate_admission_ticket_class(gate: str) -> c.Infra.GateAdmissionClass:
        """Classify one queued ticket by its gate name.

        Returns:
            ``interactive`` for the commit hook's gates, otherwise ``batch``.

        """
        if gate in c.Infra.GATE_ADMISSION_INTERACTIVE_GATES:
            return c.Infra.GateAdmissionClass.INTERACTIVE
        return c.Infra.GateAdmissionClass.BATCH

    @classmethod
    def gate_admission_commit_gate(cls, gate: str) -> str:
        """Elect the interactive form of a gate the commit hook runs.

        Under the hook marker the commit-stage check (``check``: primary,
        no convergence) and the incremental tests (``tests``) admit as their
        interactive forms; every other gate keeps its batch name, and
        ``gate_admitted`` refuses a batch gate under the marker.

        Returns:
            The interactive form under the marker, otherwise ``gate``.

        """
        if cls.gate_admission_class() is c.Infra.GateAdmissionClass.BATCH:
            return gate
        return c.Infra.GATE_ADMISSION_INTERACTIVE_FORMS.get(gate, gate)

    @staticmethod
    def gate_admission_mod_gate(*, selection: bool) -> str:
        """Name the admission gate of one ``make mod`` run.

        Returns:
            ``mod`` for a RULES selection, otherwise ``mod-full``.

        """
        if selection:
            return c.Infra.GATE_ADMISSION_MODIFICATION
        return c.Infra.GATE_ADMISSION_MODIFICATION_FULL

    @staticmethod
    def gate_admission_check_gate(*, complete: bool, converge: bool) -> str:
        """Name the admission gate of one ``make check`` run.

        A converging check writes the workspace, so its gate is a mutating one.

        Returns:
            ``check``, ``check-converge``, ``check-full`` or
            ``check-full-converge``.

        """
        return {
            (True, True): c.Infra.GATE_ADMISSION_CHECK_FULL_CONVERGING,
            (True, False): c.Infra.VERB_CHECK_FULL,
            (False, True): c.Infra.GATE_ADMISSION_CHECK_CONVERGING,
            (False, False): c.Infra.VERB_CHECK,
        }[complete, converge]

    @staticmethod
    def gate_admission_check_budget(
        gates_seconds: int, grace_seconds: int, *, converge: bool
    ) -> m.Infra.RouteBudgetSpec:
        """Budget one check from its gates plus, when converging, its convergence.

        Returns:
            The gate seconds and both grace reserves, plus the declared
            ``converge`` budget when the check converges first.

        """
        extra = config.Infra.gate_admission.converge.budget_seconds if converge else 0
        return m.Infra.RouteBudgetSpec(
            budget_seconds=gates_seconds + 2 * grace_seconds + extra,
            grace_seconds=grace_seconds,
        )

    @staticmethod
    def gate_admission_suite_budget(
        execution_mode: c.Infra.PytestExecutionMode,
        policies: Sequence[p.Infra.PytestConfig],
        *,
        selected: bool = False,
    ) -> m.Infra.RouteBudgetSpec | None:
        """Budget one test run from its native per-project suite clock.

        An unselected full run owns no suite clock. A declared selection
        executes under each elected project's ordinary suite clock.

        Returns:
            The sum of the suite clocks plus the longest termination reserve,
            or no deadline for an unselected full run.

        """
        if not policies or (
            execution_mode is c.Infra.PytestExecutionMode.FULL and not selected
        ):
            return None
        harness = execution_mode is c.Infra.PytestExecutionMode.HARNESS and not selected
        suite = sum(
            policy.harness_run_timeout_seconds
            if harness
            else policy.run_timeout_seconds
            for policy in policies
        )
        grace = max(policy.termination_grace_seconds for policy in policies)
        return m.Infra.RouteBudgetSpec(
            budget_seconds=suite + grace,
            grace_seconds=grace,
        )

    @classmethod
    @contextmanager
    def gate_admitted_tests(
        cls,
        verb: str,
        repository: Path,
        budget: p.Infra.RouteBudgetSpec | None,
        *,
        selection: bool,
    ) -> Generator[p.Infra.GateTicket | None]:
        """Run an explicit test selection without a ticket or a hot-host wait.

        A selection of the declared light verb never enters either admission
        class and never inherits an ancestor's ticket (ADR-032 amendment
        2026-12-12, light verbs never wait for a hot host).

        Yields:
            No ticket for a light run, otherwise the ordinary gate ticket.

        """
        if selection and verb == config.Infra.codegen.make.admission.light_test_verb:
            parent = os.environ.pop(c.Infra.GATE_ADMISSION_TICKET_ENV, None)
            try:
                yield None
            finally:
                if parent is not None:
                    os.environ[c.Infra.GATE_ADMISSION_TICKET_ENV] = parent
            return
        with cls.gate_admitted(
            cls.gate_admission_commit_gate(verb), repository, budget
        ) as ticket:
            yield ticket

    @classmethod
    @contextmanager
    def gate_admitted(
        cls,
        gate: str,
        repository: Path,
        budget: p.Infra.RouteBudgetSpec | None,
    ) -> Generator[p.Infra.GateTicket]:
        """Admit one heavy route, then bound it by its budget from admission on.

        The gate's admission class (``gate_admission_ticket_class``) selects
        its capacity and FIFO. The queue wait has no deadline: a queued route
        obeys the queue until it is admitted. A holder
        whose heartbeat is older than its run budget is hung: it is expired
        and swept (``_sweep``).

        The queue wait never counts against the budget: the flext-cli process
        deadline is armed only once the route is admitted, and on expiry the
        process supervisor stops the owned children and the route exits with
        the timeout status; a route without a budget keeps the deadline of its
        native runner. A process started inside an admitted gate inherits
        its ancestor's ticket through ``FLEXT_GATE_ADMISSION_TICKET`` only
        while that owner covers it, runs inside its ancestor's deadline and
        never queues again; a detached or background process enqueues
        normally and obeys the queue (ADR-032 amendment 2026-12-18). A ticket
        that vanishes under its owner fails the admission; an admitted route
        whose lease renewal fails expires that same deadline with the first
        cause.

        Yields:
            The admitted ticket; its path is exported to every child process.

        """
        inherited = u.Cli.process_env().get(c.Infra.GATE_ADMISSION_TICKET_ENV)
        if inherited is not None:
            ancestor = cls._inherited_ticket(Path(inherited))
            if ancestor is not None:
                yield ancestor
                return
        cls._refuse_batch_under_hook(gate)
        cls._preflight_toolchain()
        root = cls.gate_admission_root()
        root.mkdir(parents=True, exist_ok=True)
        ticket, liveness = cls._enqueue(root, gate, repository, budget)
        reclaimed = threading.Event()
        armed = threading.Event()
        stop = threading.Event()
        renewals: list[BaseException] = []

        def refresh() -> None:
            interval = cls._heartbeat_interval(budget)
            while not stop.wait(interval):
                try:
                    renewed = cls._renew(root, ticket, reclaimed)
                except BaseException as failure:
                    renewals.append(failure)
                    if armed.is_set():
                        u.Cli.process_deadline_expire()
                    else:
                        reclaimed.set()
                    raise
                if reclaimed.is_set() or not renewed:
                    break
            if reclaimed.is_set() and armed.is_set():
                u.Cli.error(f"gate admission ticket {ticket.name} was reclaimed")
                u.Cli.process_deadline_expire()

        heartbeat = threading.Thread(
            target=refresh, name=f"gate-admission-{ticket.stem}", daemon=True
        )
        heartbeat.start()
        try:
            admitted = cls._await_admission(root, ticket, (reclaimed, renewals))
            os.environ[c.Infra.GATE_ADMISSION_TICKET_ENV] = str(ticket)
            with u.Cli.process_deadline_scope(
                None
                if budget is None
                else m.Cli.ProcessDeadline(
                    expires_at_monotonic=time.monotonic() + budget.budget_seconds,
                    termination_grace_seconds=budget.grace_seconds,
                )
            ):
                armed.set()
                yield admitted
        finally:
            os.environ.pop(c.Infra.GATE_ADMISSION_TICKET_ENV, None)
            stop.set()
            heartbeat.join()
            with cls._queue_lock(root):
                ticket.unlink(missing_ok=True)
            cls._liveness_path(ticket).unlink(missing_ok=True)
            os.close(liveness)

    @staticmethod
    def _preflight_toolchain() -> None:
        """Fail before queueing when a declared tool cannot be resolved.

        ADR-032 "Fail early": a heavy route validates what it can decide
        without running a tool before it takes a slot. Every executable a
        route runs is declared by the toolchain owner and resolved from the
        invocation's tool-owning runtime, the same root the native runners
        use, so each declared tool must resolve to its pinned install first.

        Raises:
            FileNotFoundError: At the first declared tool that does not resolve.

        """
        owner_root = FlextInfraUtilitiesProjectDiscovery.runtime_environment_dir(
            Path.cwd(),
            runtime_root=settings.fetch_global().Infra.runtime_root,
        ).parent
        resolved = FlextInfraUtilitiesMiseBinary.resolve_declared_tools(owner_root)
        if resolved.failure:
            msg = (
                "preflight: declared toolchain does not resolve before queueing: "
                f"{resolved.error}"
            )
            raise FileNotFoundError(msg)

    @classmethod
    def gate_repeat_refuse(
        cls,
        gate: str,
        repository: Path,
        window: p.Infra.GateRepeatWindow,
        selection: Sequence[str] = (),
    ) -> None:
        """Refuse a full-weight run that already succeeded inside its window.

        Runs before the gate queues. CI runners and the pre-push hook are not
        limited, and only successes are recorded, so a failed run never opens
        a window.

        Raises:
            SystemExit: With the refusal status while the window is open; a
                refusal is a failure, never a pass.

        """
        if cls._repeat_exempt():
            return
        root = cls.gate_admission_root()
        root.mkdir(parents=True, exist_ok=True)
        with cls._queue_lock(root):
            earlier = [
                record
                for record in cls._ledger(root, repository)
                if record.gate == gate and record.selection == tuple(selection)
            ]
        if not earlier:
            return
        elapsed = (datetime.now(UTC) - earlier[-1].finished_at).total_seconds()
        if elapsed >= window.window_seconds:
            return
        scope = "".join(f" {item}" for item in selection)
        u.Cli.emit_raw(
            f"gate admission: refused {gate}{scope} in {repository}: the same "
            f"full-weight run succeeded at "
            f"{earlier[-1].finished_at.isoformat(timespec='seconds')} "
            f"({elapsed:.0f}s ago); its repeat window is "
            f"{window.window_seconds}s, {window.window_seconds - elapsed:.0f}s "
            f"left.\nRun the lighter form instead: {window.lighter}\n"
            "This refusal is a failure, never a pass (FLEXT ADR-032).\n",
            error=True,
        )
        raise SystemExit(c.Infra.GATE_ADMISSION_REFUSED_EXIT_CODE)

    @classmethod
    def gate_repeat_record(
        cls,
        ticket: p.Infra.GateTicket,
        selection: Sequence[str] = (),
    ) -> None:
        """Record a successful full-weight run for repeat limiting.

        Only successes are recorded. The record is written to the repeat ledger
        for the ticket's gate and selection, so a subsequent run inside the
        window will be refused.

        """
        root = cls.gate_admission_root()
        root.mkdir(parents=True, exist_ok=True)
        now = datetime.now(UTC)
        record = m.Infra.GateRunRecord(
            gate=ticket.gate,
            status="success",
            selection=tuple(selection),
            repository=ticket.repository,
            admitted_at=ticket.admitted_at or now,
            finished_at=now,
        )
        ledger = cls._ledger_path(root, Path(ticket.repository))
        with cls._queue_lock(root):
            kept = [
                earlier
                for earlier in cls._ledger(root, Path(ticket.repository))
                if earlier.gate != ticket.gate or earlier.selection != tuple(selection)
            ]
            ledger.parent.mkdir(exist_ok=True)
            u.Cli.atomic_write_text_file(
                ledger,
                "".join(f"{entry.model_dump_json()}\n" for entry in (*kept, record)),
                durability=c.Cli.WriteDurability.SCRATCH,
            ).unwrap()

    @staticmethod
    def _ci_runner() -> bool:
        """Report whether this gate runs on a CI runner.

        A CI runner is a dedicated host with no host-budget owner.

        Returns:
            ``True`` for the declared CI token or a remote runner.

        """
        env = u.Cli.process_env()
        ci = config.Infra.codegen.make.ci
        return (
            env.get(ci.variable) == ci.value
            or env.get(ci.remote_variable) == ci.remote_value
        )

    @classmethod
    def _repeat_exempt(cls) -> bool:
        """Report whether a CI runner or the pre-push hook runs this gate.

        Returns:
            ``True`` on a CI runner or in prek's pre-push stage.

        """
        return cls._ci_runner() or (
            u.Cli.process_env().get(c.Infra.GATE_REPEAT_HOOK_STAGE_ENV)
            == c.Infra.GATE_REPEAT_EXEMPT_HOOK_STAGE
        )

    @staticmethod
    def _ledger_path(root: Path, repository: Path) -> Path:
        digest = hashlib.sha256(str(repository.resolve()).encode()).hexdigest()
        return (
            root
            / c.Infra.GATE_ADMISSION_HISTORY_DIR
            / f"{digest[:16]}{c.Infra.GATE_ADMISSION_HISTORY_SUFFIX}"
        )

    @classmethod
    def _ledger(cls, root: Path, repository: Path) -> list[m.Infra.GateRunRecord]:
        """Read a checkout's repeat ledger; must run under the queue lock.

        Returns:
            The recorded successes, oldest first.

        """
        ledger = cls._ledger_path(root, repository)
        if not ledger.is_file():
            return []
        return [
            m.Infra.GateRunRecord.model_validate_json(line)
            for line in ledger.read_text(encoding=c.DEFAULT_ENCODING).splitlines()
            if line.strip()
        ]

    @classmethod
    def _covers(cls, owner_pid: int) -> bool:
        """Whether ``owner_pid`` is this process or one of its ancestors.

        A process that was reparented away from the ticket's owner (a detached
        job, a daemon) is no longer covered: it enqueues normally and obeys
        the queue as its own run (ADR-032 amendment 2026-12-18, item 3).

        Returns:
            ``True`` for the process itself or any ancestor in ``/proc``.

        """
        current = os.getpid()
        while True:
            if current == owner_pid:
                return True
            if current <= 1:
                return False
            try:
                current = cls._parent(current)
            except (FileNotFoundError, ProcessLookupError):
                return False

    @staticmethod
    def _parent(pid: int) -> int:
        """Read the parent of ``pid`` from ``/proc``.

        Returns:
            The parent process id.

        """
        stat = Path(c.Infra.PROC_ROOT, str(pid), "stat").read_text(
            encoding=c.DEFAULT_ENCODING
        )
        return int(stat.rsplit(")", 1)[1].split()[c.Infra.PROC_STAT_PPID_INDEX])

    @classmethod
    def gate_turn_keep(cls, ticket: p.Infra.GateTicket) -> None:
        """Keep a passed commit check's turn for the tests of the same commit.

        The hook runs its check and its tests as two processes of one runner:
        the nearest ancestor outside the hook stage the runner exports. The turn
        belongs to that runner, so it ends with the commit when the hook stops
        before its tests. Runs while ``ticket`` still holds its slot, so no
        other commit enters in between. Any other gate keeps no turn, and neither
        does a check whose runner is gone: a process whose parent is in another
        session, unless it leads its own, was adopted, so that parent is not
        taken for the runner. A runner may give each hook its own session.

        """
        if ticket.gate != c.Infra.GATE_ADMISSION_CHECK_COMMIT:
            return
        marker = f"{c.Infra.GATE_REPEAT_HOOK_STAGE_ENV}=".encode()
        runner = os.getpid()
        while any(
            entry.startswith(marker)
            for entry in Path(c.Infra.PROC_ROOT, str(runner), "environ")
            .read_bytes()
            .split(b"\0")
        ):
            parent = cls._parent(runner)
            if parent <= 1 or os.getsid(runner) not in {runner, os.getsid(parent)}:
                return
            runner = parent
        if runner == os.getpid():
            return
        root = cls.gate_admission_root()
        with cls._queue_lock(root):
            cls._reserve_turn(
                root,
                m.Infra.GateTicket(
                    sequence=ticket.sequence,
                    pid=runner,
                    gate=c.Infra.GATE_ADMISSION_TESTS_COMMIT,
                    repository=ticket.repository,
                    enqueued_at=ticket.enqueued_at,
                    heartbeat_at=ticket.heartbeat_at,
                ),
            )

    @staticmethod
    def _turn_path(root: Path, sequence: int) -> Path:
        return root / f"{sequence:020d}{c.Infra.GATE_ADMISSION_TURN_SUFFIX}"

    @classmethod
    def _reserve_turn(cls, root: Path, owner: m.Infra.GateTicket) -> None:
        """Reserve or renew a turn for ``owner.pid``; must run under the queue lock.

        The turn records the gate it is reserved for and ends at ``deadline_at``.
        """
        now = datetime.now(UTC)
        turn = owner.model_copy(
            update={
                "admitted_at": now,
                "deadline_at": now
                + timedelta(seconds=config.Infra.gate_admission.turn_seconds),
                "start_ticks": cls._read_start_ticks(owner.pid),
            }
        )
        u.Cli.atomic_write_text_file(
            cls._turn_path(root, owner.sequence), turn.model_dump_json()
        ).unwrap()

    @classmethod
    def _turns(
        cls,
        root: Path,
        kind: c.Infra.GateAdmissionClass,
        live: dict[Path, m.Infra.GateTicket],
    ) -> tuple[Path, ...]:
        """Drop spent turns and let the live ones hold slots in ``live``.

        Another commit's turn is a holder for every waiter, as its tests are
        about to run, except that a commit ignores the turns kept after its own:
        two commits never wait for each other. Another batch gate's reservation
        holds only the interactive slot, and never against a commit that owns
        its turn. Must run under the queue lock.

        Returns:
            The turns this process may use.

        """
        own: list[Path] = []
        commits: dict[Path, m.Infra.GateTicket] = {}
        reservations: dict[Path, m.Infra.GateTicket] = {}
        for path in sorted(root.glob(f"*{c.Infra.GATE_ADMISSION_TURN_SUFFIX}")):
            turn = cls._read(path)
            if (
                turn.deadline_at is None
                or datetime.now(UTC) >= turn.deadline_at
                or cls._process_start_ticks(turn.pid) != turn.start_ticks
            ):
                path.unlink()
            elif cls._covers(turn.pid):
                own.append(path)
            elif turn.gate == c.Infra.GATE_ADMISSION_TESTS_COMMIT:
                commits[path] = turn
            else:
                reservations[path] = turn.model_copy(
                    update={"gate": c.Infra.GATE_ADMISSION_CHECK_COMMIT}
                )
        if kind is c.Infra.GateAdmissionClass.INTERACTIVE:
            if own:
                # Turn names sort by sequence, so the oldest turn runs first.
                commits = {
                    path: turn for path, turn in commits.items() if path < own[0]
                }
            else:
                live.update(reservations)
        live.update(commits)
        return tuple(own)

    @classmethod
    def _inherited_ticket(cls, ticket: Path) -> m.Infra.GateTicket | None:
        """Accept an ancestor's ticket only while it covers this process.

        A process inherits the ticket only while the ticket's owner is this
        process or a real ancestor of it; a detached or background process
        enqueues normally and obeys the queue instead (ADR-032 amendment
        2026-12-18, item 3).

        Returns:
            The inherited ticket, or ``None`` when this process must queue.

        Raises:
            RuntimeError: If the owner covers this process and the ticket is
                missing, waiting or dead.

        """
        with cls._queue_lock(ticket.parent):
            if not ticket.is_file():
                msg = f"inherited gate admission ticket is gone: {ticket}"
                raise RuntimeError(msg)
            record = cls._read(ticket)
            if not cls._covers(record.pid):
                return None
            if record.admitted_at is None or not cls._alive(ticket):
                msg = f"inherited gate admission ticket is not admitted: {ticket}"
                raise RuntimeError(msg)
        return record

    @classmethod
    def _enqueue(
        cls,
        root: Path,
        gate: str,
        repository: Path,
        budget: p.Infra.RouteBudgetSpec | None,
    ) -> tuple[Path, int]:
        """Append one ticket owned by this process to the queue.

        The ticket records the run budget, the owner's start time and its
        process group so a waiter can tell a hung holder, never signal a reused
        pid and never kill a group other than the one the owner ran in. The
        owner keeps its terminal session, so interactive Ctrl-C still reaches
        its group.

        A second enqueue for the same repository while any live ticket exists
        is refused at once, naming that ticket: one queued process per lane,
        whatever its gate (ADR-032 amendment 2026-12-10; operator order
        2026-12-18). A lane is the checkout root the route names, compared by
        its resolved path: a workspace root and a member checkout below it are
        distinct lanes, and only a mutating gate's workspace conflict
        serializes them.

        Returns:
            The ticket path and its held liveness lock.

        Raises:
            RuntimeError: If a live ticket of the same repository exists, or
                the gate admission liveness lock is already held.

        """
        with cls._queue_lock(root):
            duplicate = next(
                (
                    record
                    for record in cls._sweep(root).values()
                    if Path(record.repository).resolve() == repository.resolve()
                ),
                None,
            )
            if duplicate is not None:
                suffix = c.Infra.GATE_ADMISSION_TICKET_SUFFIX
                msg = (
                    f"gate admission: {duplicate.gate} for {repository} already "
                    f"has live ticket {duplicate.sequence:020d}{suffix} "
                    f"({cls._holder_label(duplicate)}); one queued process per "
                    "lane, a second enqueue is refused"
                )
                raise RuntimeError(msg)
            counter = root / c.Infra.GATE_ADMISSION_SEQUENCE_FILE
            sequence = (
                int(counter.read_text(encoding=c.DEFAULT_ENCODING))
                if counter.is_file()
                else 0
            ) + 1
            u.Cli.atomic_write_text_file(counter, str(sequence)).unwrap()
            ticket = root / f"{sequence:020d}{c.Infra.GATE_ADMISSION_TICKET_SUFFIX}"
            liveness = cls._try_lock(cls._liveness_path(ticket))
            if liveness is None:
                msg = f"gate admission liveness lock is already held: {ticket}"
                raise RuntimeError(msg)
            now = datetime.now(UTC)
            cls._write(
                ticket,
                m.Infra.GateTicket(
                    sequence=sequence,
                    pid=os.getpid(),
                    gate=gate,
                    repository=str(repository),
                    enqueued_at=now,
                    heartbeat_at=now,
                    budget_seconds=None if budget is None else budget.budget_seconds,
                    grace_seconds=None if budget is None else budget.grace_seconds,
                    start_ticks=cls._read_start_ticks(os.getpid()),
                    process_group=os.getpgrp(),
                ),
            )
        return ticket, liveness

    @classmethod
    def _await_admission(
        cls,
        root: Path,
        ticket: Path,
        lease: tuple[threading.Event, list[BaseException]],
    ) -> m.Infra.GateTicket:
        """Wait in FIFO order until a slot is free for this ticket.

        ``lease`` is the owner's heartbeat state: the reclaimed event and the
        renewal failures. The wait has no deadline: a queued route obeys the
        queue until it is admitted, and the admitted route's own budget bounds
        its execution. Polling backs off up to ``poll_seconds_max`` while the
        queue state does not change.

        Returns:
            The admitted ticket.

        """
        policy = config.Infra.gate_admission
        delay = policy.poll_seconds
        reported = ""
        while True:
            with cls._queue_lock(root):
                cls._verify_lease(ticket, *lease)
                live = cls._sweep(root, own=ticket)
                mine = live[ticket]
                kind = cls.gate_admission_ticket_class(mine.gate)
                turns = cls._turns(root, kind, live)
                holders, waiting = cls._class_queue(live.values(), kind)
                # Workspace conflicts read every holder, whatever its class.
                admitted = cls._admitted_records(live.values())
                blocked = next(
                    (
                        record
                        for record in admitted
                        if cls._workspace_conflict(mine, record)
                    ),
                    None,
                )
                # A commit that owns its turn enters ahead of its class's FIFO.
                turn_owner = (
                    bool(turns) and kind is c.Infra.GateAdmissionClass.INTERACTIVE
                )
                first = (
                    turn_owner or cls._may_pass_blocked_waiters(mine, waiting, admitted)
                ) and cls._slot_free(
                    root, tuple(live.values()), kind, turn_owner=turn_owner
                )
                # Sample pressure only when this ticket could take a slot.
                hot = (
                    cls.gate_admission_hot(
                        root,
                        idle=not (
                            holders
                            if kind is c.Infra.GateAdmissionClass.BATCH
                            else admitted
                        ),
                    )
                    if first
                    and blocked is None
                    and u.Cli.process_env().get(c.Infra.GATE_REPEAT_HOOK_STAGE_ENV)
                    != c.Infra.SETUP_PRE_COMMIT_STAGE
                    else None
                )
                if kind is c.Infra.GateAdmissionClass.BATCH and (
                    hot is not None or blocked is not None or not first
                ):
                    hot = cls._overdue_gap(
                        root, mine, hot, first=first, occupied=bool(admitted)
                    )
                if first and blocked is None and hot is None:
                    for turn in turns:
                        turn.unlink()
                    if reported:
                        u.Cli.emit_raw(
                            f"gate admission: {mine.gate} admitted\n", error=True
                        )
                    return cls._grant(ticket, mine)
            state = (
                f"gate admission: {mine.gate} waiting, position "
                f"{[record.sequence for record in waiting].index(mine.sequence) + 1} "
                f"in the {kind} class, capacity {cls._class_capacity(kind)}, "
                "holders: "
                # A batch gate may wait only for commits that borrowed its slot.
                + ", ".join(
                    cls._holder_label(record)
                    for record in holders or (() if first else admitted)
                )
                + ("" if hot is None else f"; {hot}")
                + (
                    ""
                    if blocked is None
                    else f"; workspace conflict with {cls._holder_label(blocked)}"
                )
            )
            if state != reported:
                u.Cli.emit_raw(f"{state}\n", error=True)
                reported = state
                # Any progress resets the interval; a quiet queue backs off.
                delay = policy.poll_seconds
            time.sleep(delay)
            delay = min(delay * 2, policy.poll_seconds_max)

    @classmethod
    def _overdue_gap(
        cls,
        root: Path,
        mine: m.Infra.GateTicket,
        hot: str | None,
        *,
        first: bool,
        occupied: bool,
    ) -> str | None:
        """Let the first batch gate, once it waited too long, start between commits.

        While a run holds a slot, or a commit still owes its tests, the gate
        reserves the next turn, so the commit after that one waits for it. The
        reservation is dropped when the gate is no longer first or pressure
        becomes critical. Must run under the queue lock.

        Returns:
            ``None`` when the gate starts now, otherwise the reason it waits.

        """
        waited = (datetime.now(UTC) - mine.enqueued_at).total_seconds()
        periods = int(waited // config.Infra.gate_admission.overdue_seconds)
        overdue = (
            first and periods > 0 and cls.gate_admission_hot(root, overdue=True) is None
        )
        if overdue and not occupied:
            return None
        # Owners that predate turns ignore them and may take the gap, so the
        # gate reserves only every other period: commits are never held longer.
        if overdue and periods % 2:
            cls._reserve_turn(root, mine)
        else:
            cls._turn_path(root, mine.sequence).unlink(missing_ok=True)
        return hot

    @staticmethod
    def _verify_lease(
        ticket: Path, reclaimed: threading.Event, renewals: list[BaseException]
    ) -> None:
        """Require a live ticket under the queue lock.

        Raises:
            RuntimeError: Renewal failed or the ticket disappeared.

        """
        if renewals:
            msg = f"gate admission lease renewal failed: {renewals[0]}"
            raise RuntimeError(msg) from renewals[0]
        if reclaimed.is_set() or not ticket.is_file():
            msg = f"gate admission ticket {ticket.name} was reclaimed"
            raise RuntimeError(msg)

    @staticmethod
    def _admitted_records(
        records: Iterable[m.Infra.GateTicket],
    ) -> tuple[m.Infra.GateTicket, ...]:
        """Select the records already admitted in the scanned queue.

        Returns:
            The admitted tickets, in scan order.

        """
        return tuple(record for record in records if record.admitted_at)

    @classmethod
    def _grant(cls, ticket: Path, mine: m.Infra.GateTicket) -> m.Infra.GateTicket:
        """Record the admission of a waiter; must run under the queue lock.

        Returns:
            The admitted ticket, its deadline armed from now.

        """
        now = datetime.now(UTC)
        granted = mine.model_copy(
            update={
                "admitted_at": now,
                "heartbeat_at": now,
                "deadline_at": None
                if mine.budget_seconds is None
                else now
                + timedelta(seconds=mine.budget_seconds + (mine.grace_seconds or 0)),
            }
        )
        cls._write(ticket, granted)
        return granted

    @classmethod
    def _refuse_batch_under_hook(cls, gate: str) -> None:
        """Refuse batch traffic inside the commit hook's interactive context.

        Raises:
            ValueError: If the commit hook's marker is set for a batch gate:
                batch traffic never takes an interactive slot.

        """
        if (
            cls.gate_admission_class() is c.Infra.GateAdmissionClass.INTERACTIVE
            and cls.gate_admission_ticket_class(gate)
            is not c.Infra.GateAdmissionClass.INTERACTIVE
        ):
            variable = config.Infra.codegen.make.admission.hook_admission.variable
            msg = (
                f"gate {gate} is batch traffic and cannot take an interactive "
                f"admission slot; only the commit hook's commit-stage check and "
                f"tests run under {variable}"
            )
            raise ValueError(msg)

    @classmethod
    def _class_queue(
        cls,
        live: Iterable[m.Infra.GateTicket],
        kind: c.Infra.GateAdmissionClass,
    ) -> tuple[list[m.Infra.GateTicket], list[m.Infra.GateTicket]]:
        """Split the live tickets of one admission class.

        Each class has its own slots and FIFO.

        Returns:
            The class's admitted holders and its waiters in FIFO order.

        """
        mine = [
            record
            for record in live
            if cls.gate_admission_ticket_class(record.gate) is kind
        ]
        return (
            [record for record in mine if record.admitted_at],
            sorted(
                (record for record in mine if record.admitted_at is None),
                key=lambda record: record.sequence,
            ),
        )

    @staticmethod
    def _class_capacity(kind: c.Infra.GateAdmissionClass) -> int:
        """Read the declared capacity of one admission class.

        Returns:
            ``interactive.capacity`` for the interactive class, else ``capacity``.

        """
        spec = config.Infra.gate_admission
        if kind is c.Infra.GateAdmissionClass.INTERACTIVE:
            return spec.interactive.capacity
        return spec.capacity

    @classmethod
    def _slot_free(
        cls,
        root: Path,
        live: Sequence[m.Infra.GateTicket],
        kind: c.Infra.GateAdmissionClass,
        *,
        turn_owner: bool,
    ) -> bool:
        """Report whether one more run of a class fits the host.

        A commit beyond its own class capacity borrows an idle batch slot: no
        batch gate runs or waits, the CPU and disk are below their ceilings and a
        current host reading is normal. Without that reading it borrows nothing.
        The tests of a commit that kept its turn need only the normal reading. The
        runs of both classes never exceed the sum of their capacities, so a batch
        gate waits while its slot is borrowed. Must run under the queue lock.

        Returns:
            ``True`` while a slot of the class, or a borrowed one, is free.

        """
        interactive = c.Infra.GateAdmissionClass.INTERACTIVE
        batch = c.Infra.GateAdmissionClass.BATCH
        holders, _ = cls._class_queue(live, kind)
        host_free = len(cls._admitted_records(live)) < cls._class_capacity(
            batch
        ) + cls._class_capacity(interactive)
        if len(holders) < cls._class_capacity(kind):
            return host_free or kind is interactive
        if kind is batch or not host_free:
            return False
        if not turn_owner and (
            any(cls._class_queue(live, batch))
            or FlextInfraUtilitiesBase.host_hot_resource() is not None
        ):
            return False
        snapshot = cls._host_snapshot(root)
        return (
            snapshot is not None
            and snapshot.level is c.Infra.HostPressureLevel.NORMAL
            and datetime.now(UTC) >= snapshot.observed_at
        )

    @classmethod
    def _may_pass_blocked_waiters(
        cls,
        mine: m.Infra.GateTicket,
        waiting: Sequence[m.Infra.GateTicket],
        admitted: Sequence[m.Infra.GateTicket],
    ) -> bool:
        """Allow an unrelated waiter past an earlier workspace conflict.

        Returns:
            True when every earlier waiter in this class remains blocked
            and its workspace does not conflict with this waiter.

        """
        earlier: list[m.Infra.GateTicket] = []
        for record in waiting:
            if record.sequence == mine.sequence:
                return True
            if cls._workspace_conflict(mine, record) or not (
                any(cls._workspace_conflict(record, holder) for holder in admitted)
                or any(cls._workspace_conflict(record, other) for other in earlier)
            ):
                return False
            earlier.append(record)
        return False

    @staticmethod
    def _workspace_overlap(left: str, right: str) -> bool:
        """Whether two ticket repositories are the same checkout or nested.

        Returns:
            True for the same path or a parent/child relationship.

        """
        first = Path(left).resolve()
        second = Path(right).resolve()
        return (
            first == second
            or first.is_relative_to(second)
            or second.is_relative_to(first)
        )

    @classmethod
    def _workspace_conflict(
        cls,
        mine: m.Infra.GateTicket,
        holder: m.Infra.GateTicket,
    ) -> bool:
        """Whether admitting ``mine`` beside ``holder`` would race mutations.

        A generation or modification route writes the workspace; another heavy
        route on the same checkout or a member of it cannot run beside it.
        Two read-only routes, or routes on unrelated workspaces, stay
        concurrent under the declared capacity.

        Returns:
            True when either gate mutates and their repositories overlap.

        """
        mutating = c.Infra.GATE_ADMISSION_MUTATING_GATES
        if mine.gate not in mutating and holder.gate not in mutating:
            return False
        return cls._workspace_overlap(mine.repository, holder.repository)

    @classmethod
    def _sweep(
        cls, root: Path, *, own: Path | None = None
    ) -> dict[Path, m.Infra.GateTicket]:
        """Drop dead owners' tickets; return every remaining live ticket.

        The liveness lock is the only ownership proof: a ticket whose lock no
        process holds is released, and a live owner keeps its slot while its
        heartbeat is younger than its run budget. An admitted owner whose
        heartbeat is older than its run budget is hung: it is expired (see
        ``_expire_hung``) and its ticket is released by the sweep that finds its
        lock free. Lock files no flock holds, and no ticket owns, are deleted.
        Must run under the queue lock.

        Returns:
            Live tickets keyed by path, including the caller's own.

        """
        entries = tuple(root.iterdir())
        suffix = c.Infra.GATE_ADMISSION_TICKET_SUFFIX
        tickets = {path for path in entries if path.name.endswith(suffix)}
        live: dict[Path, m.Infra.GateTicket] = {}
        for ticket in sorted(tickets):
            record = cls._read(ticket)
            if ticket == own:
                live[ticket] = record
                continue
            if cls._alive(ticket):
                cls._expire_hung(ticket, record)
                live[ticket] = record
                continue
            ticket.unlink()
            cls._liveness_path(ticket).unlink(missing_ok=True)
            u.Cli.emit_raw(
                f"gate admission: released ticket {record.sequence} "
                f"({record.gate} pid {record.pid} {record.repository}): "
                "its owner no longer holds the liveness lock\n",
                error=True,
            )
        cls._sweep_orphans(entries, tickets)
        return live

    @staticmethod
    def _holder_label(record: m.Infra.GateTicket) -> str:
        """Name a holder by its gate, owner process and checkout.

        Returns:
            ``<gate> pid <pid> <repository>``.

        """
        return f"{record.gate} pid {record.pid} {record.repository}"

    @classmethod
    def _process_start_ticks(cls, pid: int) -> int | None:
        """Read a process start time (field 22 of ``/proc/<pid>/stat``).

        Returns:
            The start time in clock ticks since boot, or ``None`` when the
            process does not exist (``FileNotFoundError`` or
            ``ProcessLookupError``); any other ``OSError`` propagates.

        """
        try:
            return cls._read_start_ticks(pid)
        except (FileNotFoundError, ProcessLookupError):
            return None

    @staticmethod
    def _read_start_ticks(pid: int) -> int:
        """Read field 22 of ``/proc/<pid>/stat``, raising when it is unreadable.

        Returns:
            The start time in clock ticks since boot.

        """
        stat = Path(c.Infra.PROC_ROOT, str(pid), "stat").read_text(
            encoding=c.DEFAULT_ENCODING
        )
        # Field 2 (comm) may hold spaces and parentheses: split after the last
        # ")" so the remaining fields start at field 3.
        return int(stat.rsplit(")", 1)[1].split()[c.Infra.PROC_STAT_START_INDEX])

    @classmethod
    def _pidfd(cls, pid: int, ticks: int | None) -> int | None:
        """Pin a process by pidfd only while it still has the given start time.

        The descriptor is opened first and the start time checked after, so a
        pid reused in between is rejected and the pinned process is the one
        verified.

        Returns:
            The pidfd, or ``None`` when the process is gone or is not the one
            that started at ``ticks``.

        """
        try:
            descriptor = os.pidfd_open(pid)
        except ProcessLookupError:
            return None
        if ticks is None or cls._process_start_ticks(pid) != ticks:
            os.close(descriptor)
            return None
        return descriptor

    @classmethod
    def _descendants(cls, pid: int) -> list[tuple[int, int]]:
        """Collect a process's descendants with their start times.

        Returns:
            ``(pid, start ticks)`` of every descendant found through
            ``/proc/<pid>/task/*/children``.

        """
        found: list[tuple[int, int]] = []
        pending = [pid]
        while pending:
            parent = pending.pop()
            for children in Path(c.Infra.PROC_ROOT, str(parent), "task").glob(
                "*/children"
            ):
                try:
                    text = children.read_text(encoding=c.DEFAULT_ENCODING)
                except (FileNotFoundError, ProcessLookupError):
                    continue
                for child in (int(item) for item in text.split()):
                    ticks = cls._process_start_ticks(child)
                    if ticks is not None:
                        found.append((child, ticks))
                        pending.append(child)
        return found

    @classmethod
    def _expire_hung(cls, ticket: Path, record: m.Infra.GateTicket) -> None:
        """Expire an admitted holder that outlived its run budget.

        A live owner stops by its ticket's ``deadline_at`` (run budget plus
        reserve) and renews its lease only up to it, so a holder past the
        deadline, or whose heartbeat is older than its run budget, no longer
        runs. Under the queue lock the first waiter that finds it hung records
        ``expired_at`` in the ticket and sends ``SIGALRM`` (the signal
        ``process_deadline_expire`` arms) to the owner alone; no later waiter
        signals again. Once the termination reserve has passed since
        ``expired_at``, a single ``SIGKILL`` goes to the holder (see
        ``_kill_holder``): ``killed_at`` is recorded in the ticket first, so a
        holder that survives it (a zombie, an uninterruptible process) is never
        killed a second time. A ``/proc`` read that fails for any reason other
        than the process being gone propagates with its cause. Every signal
        goes through a pidfd pinned after the pid's start time matched the one
        recorded at enqueue, so a reused pid is never signalled; a mismatch is
        logged once, recorded in the ticket as ``mismatch_at``. Passing
        ``deadline_at`` alone expires the holder even while its heartbeat is
        young: that is intended, because a live owner stops by its own deadline
        before ``deadline_at``. A holder without a declared budget keeps the
        deadline of its native runner.
        Must run under the queue lock.

        """
        if (
            record.admitted_at is None
            or record.budget_seconds is None
            or record.pid == os.getpid()
        ):
            return
        now = datetime.now(UTC)
        age = (now - record.heartbeat_at).total_seconds()
        overdue = record.deadline_at is not None and now > record.deadline_at
        if not overdue and age <= record.budget_seconds:
            return
        label = cls._holder_label(record)
        holder = cls._pidfd(record.pid, record.start_ticks)
        if holder is None:
            if (
                record.mismatch_at is None
                and cls._process_start_ticks(record.pid) is not None
            ):
                u.Cli.emit_raw(
                    f"gate admission: holder {label} looks hung but its pid does "
                    "not match the recorded process start time; not signalling it\n",
                    error=True,
                )
                cls._write(ticket, record.model_copy(update={"mismatch_at": now}))
            return
        try:
            if record.expired_at is None:
                u.Cli.emit_raw(
                    f"gate admission: holder {label} is hung: its heartbeat is "
                    f"{age:.0f}s old, its run budget {record.budget_seconds}s; "
                    "expiring its deadline\n",
                    error=True,
                )
                cls._write(ticket, record.model_copy(update={"expired_at": now}))
                with suppress(ProcessLookupError):
                    signal.pidfd_send_signal(holder, signal.SIGALRM)
            elif record.killed_at is None and (
                now - record.expired_at
            ).total_seconds() > (record.grace_seconds or 0):
                cls._write(ticket, record.model_copy(update={"killed_at": now}))
                cls._kill_holder(record, label, holder)
        finally:
            os.close(holder)

    @classmethod
    def _group_members(cls, group: int) -> list[tuple[int, int]]:
        """Collect the processes of a process group with their start times.

        Returns:
            ``(pid, start ticks)`` of every process whose group is ``group``,
            read from ``/proc/<pid>/stat``.

        """
        found: list[tuple[int, int]] = []
        for entry in Path(c.Infra.PROC_ROOT).iterdir():
            if not entry.name.isdecimal():
                continue
            try:
                stat = (entry / "stat").read_text(encoding=c.DEFAULT_ENCODING)
            except (FileNotFoundError, ProcessLookupError):
                continue
            fields = stat.rsplit(")", 1)[1].split()
            if int(fields[c.Infra.PROC_STAT_GROUP_INDEX]) == group:
                found.append((
                    int(entry.name),
                    int(fields[c.Infra.PROC_STAT_START_INDEX]),
                ))
        return found

    @classmethod
    def _kill_holder(cls, record: m.Infra.GateTicket, label: str, holder: int) -> None:
        """Send the single SIGKILL to a holder that ignored its expired deadline.

        ``holder`` is the pidfd pinned after its start time matched. A holder
        that leads its own process group (the group it recorded is its pid,
        and neither its group nor its session is this process's) loses every
        member of the group. Otherwise its group is shared with unrelated
        processes: only the holder and its descendants are killed. Every
        target is pinned by a pidfd after its start time was read, so the signal
        goes to that process and never to a pid reused in between.

        """
        group_led = False
        with suppress(ProcessLookupError):
            group = os.getpgid(record.pid)
            group_led = (
                record.process_group == record.pid
                and group == record.pid
                and group != os.getpgid(0)
                and os.getsid(record.pid) != os.getsid(0)
            )
        found = (
            cls._group_members(record.pid)
            if group_led
            else cls._descendants(record.pid)
        )
        targets = [
            descriptor
            for pid, ticks in found
            if pid != record.pid and (descriptor := cls._pidfd(pid, ticks)) is not None
        ]
        scope = (
            "killing its process group"
            if group_led
            else "shares its process group; killing it and "
            f"{len(targets)} descendant process(es) only"
        )
        u.Cli.emit_raw(
            f"gate admission: holder {label} ignored its expired deadline; {scope}\n",
            error=True,
        )
        # Every pidfd is pinned above; the signals go leaves first.
        for descriptor in (*reversed(targets), holder):
            with suppress(ProcessLookupError):
                signal.pidfd_send_signal(descriptor, signal.SIGKILL)
        for descriptor in targets:
            os.close(descriptor)

    @classmethod
    def _sweep_orphans(cls, entries: Sequence[Path], tickets: set[Path]) -> None:
        """Delete lock files that no ticket owns and no flock holds."""
        liveness = c.Infra.GATE_ADMISSION_LIVENESS_SUFFIX
        suffix = f"{c.Infra.GATE_ADMISSION_TICKET_SUFFIX}{liveness}"
        candidates = (
            path
            for path in entries
            if path.name.endswith(suffix)
            and path.with_name(path.name.removesuffix(liveness)) not in tickets
        )
        for orphan in candidates:
            probe = cls._try_lock(orphan)
            if probe is None:
                continue
            orphan.unlink(missing_ok=True)
            os.close(probe)

    @classmethod
    def _renew(cls, root: Path, ticket: Path, reclaimed: threading.Event) -> bool:
        """Refresh one live ticket's heartbeat under the queue lock.

        A vanished ticket marks ``reclaimed``; the owner then expires its
        deadline instead of running without an admitted slot. The lease is
        renewed only up to the ticket's ``deadline_at`` (run budget plus
        reserve): an owner still running past it stops renewing, so a hung
        main thread cannot keep its slot alive through the heartbeat thread.

        Returns:
            ``True`` while the lease may keep renewing, ``False`` once the
            ticket vanished or its deadline passed.

        """
        with cls._queue_lock(root):
            if not ticket.is_file():
                reclaimed.set()
                return False
            record = cls._read(ticket)
            now = datetime.now(UTC)
            if record.deadline_at is not None and now >= record.deadline_at:
                return False
            cls._write(
                ticket,
                record.model_copy(update={"heartbeat_at": now}),
            )
            return True

    @staticmethod
    def _heartbeat_interval(budget: p.Infra.RouteBudgetSpec | None) -> float:
        """Derive the lease renewal interval from the declared route budget.

        A live owner renews its lease for its whole declared budget: the
        configured ``heartbeat_seconds`` is the ceiling and a declared
        fraction of the budget guarantees several renewals before the
        deadline. A route without a budget renews at the ceiling.

        Returns:
            The renewal interval in seconds.

        """
        ceiling = config.Infra.gate_admission.heartbeat_seconds
        if budget is None:
            return float(ceiling)
        return float(
            max(
                1,
                min(
                    ceiling,
                    budget.budget_seconds // c.Infra.GATE_ADMISSION_HEARTBEAT_DIVISOR,
                ),
            )
        )

    @staticmethod
    def _alive(ticket: Path) -> bool:
        """Probe whether a ticket's owner still holds its liveness lock.

        Returns:
            ``True`` while another process (or thread) holds the lock.

        """
        probe = FlextInfraUtilitiesGateAdmission._try_lock(
            FlextInfraUtilitiesGateAdmission._liveness_path(ticket)
        )
        if probe is None:
            return True
        os.close(probe)
        return False

    @staticmethod
    def _try_lock(path: Path) -> int | None:
        """Take an exclusive non-blocking ``flock`` on a close-on-exec descriptor.

        Returns:
            The locked descriptor, or ``None`` while another descriptor holds it.

        """
        descriptor = os.open(path, os.O_RDWR | os.O_CREAT | os.O_CLOEXEC, 0o600)
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            os.close(descriptor)
            return None
        return descriptor

    @staticmethod
    def _liveness_path(ticket: Path) -> Path:
        return ticket.with_name(
            f"{ticket.name}{c.Infra.GATE_ADMISSION_LIVENESS_SUFFIX}"
        )

    @staticmethod
    @contextmanager
    def _queue_lock(root: Path) -> Generator[None]:
        descriptor = os.open(
            root / c.Infra.GATE_ADMISSION_QUEUE_LOCK,
            os.O_RDWR | os.O_CREAT | os.O_CLOEXEC,
            0o600,
        )
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX)
            yield
        finally:
            os.close(descriptor)

    @staticmethod
    def _read(ticket: Path) -> m.Infra.GateTicket:
        return m.Infra.GateTicket.model_validate_json(ticket.read_bytes())

    @staticmethod
    def _write(ticket: Path, record: m.Infra.GateTicket) -> None:
        u.Cli.atomic_write_text_file(
            ticket,
            record.model_dump_json(),
            durability=c.Cli.WriteDurability.SCRATCH,
        ).unwrap()


__all__: list[str] = ["FlextInfraUtilitiesGateAdmission"]
