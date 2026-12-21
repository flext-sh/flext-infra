"""A timed-out suite publishes its outcome before its orphan is reaped.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ctypes
import os
import signal
import sys
import time
from pathlib import Path

import flext_infra
from flext_infra import config
from tests import m, t, tm, u


class TestsFlextInfraPytestRunnerCleanupOutcome:
    """The runner preserves timeout evidence across process cleanup."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.skipif(
        sys.platform != "linux", reason="prctl child subreaper"
    )
    def test_timed_out_suite_with_an_unreaped_member_keeps_its_receipt(
        cached_runner_project: Path,
        capfd: t.Tests.CaptureFixture[str],
    ) -> None:
        """A suite whose cleanup leaves a member behind still records its outcome.

        Suite startup leaves a same-group child that ignores the soft signals, and
        the suite clock is nearly spent, so the deadline kills the suite.
        The subreaper leaves the orphan unreaped until the runner returns.
        Under ADR-039 an exited member holds no execution, so the timeout
        must survive without a spurious cleanup failure.
        """
        cache = config.Infra.codegen.make.testmon_cache
        runner = u.Tests.PytestRunner.runner_for(cached_runner_project)
        policy = runner.pytest_policy()
        pid_file = cached_runner_project.parent / "orphan.pid"
        # Keep the fixture's ordinary inventory. The suite deadline can stop
        # item dispatch before a slow item ever starts.
        (cached_runner_project / "conftest.py").write_text(
            "import signal, subprocess, sys, time\n\n"
            "def pytest_sessionstart(session) -> None:\n"
            "    if session.config.option.collectonly:\n"
            "        return\n"
            "    signal.signal(signal.SIGINT, signal.SIG_IGN)\n"
            "    signal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
            "    child = subprocess.Popen([sys.executable, '-c', "
            "'import signal,time;signal.signal(signal.SIGTERM,signal.SIG_IGN);"
            "signal.signal(signal.SIGINT,signal.SIG_IGN);time.sleep(60)'])\n"
            f"    open({str(pid_file)!r}, 'w').write(str(child.pid))\n"
            "    time.sleep(60)\n",
            encoding="utf-8",
        )
        runner = runner.model_copy(
            update={
                "started_at_monotonic": time.monotonic()
                - (policy.run_timeout_seconds - policy.termination_grace_seconds - 10),
            },
        )
        prctl = ctypes.CDLL(None, use_errno=True).prctl
        set_child_subreaper, get_child_subreaper = 36, 37
        previous = ctypes.c_int(0)
        tm.that(prctl(get_child_subreaper, ctypes.byref(previous), 0, 0, 0), eq=0)
        tm.that(prctl(set_child_subreaper, 1, 0, 0, 0), eq=0)
        child_status = None
        try:
            exit_code = tm.ok(runner.execute())
        finally:
            tm.that(prctl(set_child_subreaper, previous.value, 0, 0, 0), eq=0)
            if pid_file.is_file():
                child_pid = int(pid_file.read_text(encoding="utf-8"))
                _, child_status = os.waitpid(child_pid, 0)

        tm.that(
            os.waitstatus_to_exitcode(tm.not_none(child_status)), eq=-signal.SIGKILL
        )
        tm.that(exit_code, ne=0)
        reports_root = cached_runner_project / cache.reports_directory
        (receipt,) = reports_root.glob("*/suite-outcome.json")
        outcome = m.Cli.ProcessOutcome.model_validate_json(
            tm.ok(u.Cli.files_read_text(receipt)),
        )
        tm.ok(outcome.timed_out)
        tm.that(outcome.raw_return_code, eq=-signal.SIGKILL)
        tm.that(
            capfd.readouterr().err,
            has=f"raw_return_code={outcome.raw_return_code} timed_out=True",
            lacks="pytest suite process cleanup:",
        )
