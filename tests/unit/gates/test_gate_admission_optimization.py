"""Proof of the admission path's CPU and I/O cuts (flext-lat8r).

Every case starts real holder processes (``tests.fixtures.gate_admission_holder``)
against a queue inside ``tmp_path``. Only the public ``u.Infra`` owner is used.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import pytest

import flext_infra
from tests import FlextInfraConfig, c, m, p, tm, u
from tests.fixtures import TestsFlextInfraGateAdmissionHolder

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow

_WAIT_SECONDS = 180.0


class TestsFlextInfraGateAdmissionOptimization:
    """Prove one queued process per lane and the batch queue without a deadline."""

    @staticmethod
    def _environment(tmp_path: Path) -> dict[str, str]:
        """Build the environment of one holder process.

        Returns:
            The state home, the Mise state and the declared zero host load.

        """
        state_home = Path(
            os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")
        )
        return {
            "XDG_STATE_HOME": str(tmp_path / "state"),
            "MISE_STATE_DIR": os.environ.get(
                "MISE_STATE_DIR", str(state_home / "mise")
            ),
            **TestsFlextInfraGateAdmissionHolder.declare_load(tmp_path, 0.0),
        }

    @staticmethod
    def _short_admission_wait(environment: dict[str, str]) -> dict[str, str]:
        """Lower the declared batch admission wait to one second.

        Returns:
            The environment with the lowered wait.

        """
        key = next(key for key in environment if key.endswith("Infra"))
        delta = json.loads(environment[key])
        delta.setdefault("execution_budget", {})["admission_wait_seconds"] = 1
        return {**environment, key: json.dumps(delta)}

    @classmethod
    def _gate(
        cls, environment: dict[str, str], name: str, root: Path
    ) -> p.Cli.ManagedProcess:
        """Start one holder that admits itself for ``root`` and waits for release.

        Returns:
            The running holder process.

        """
        ci = FlextInfraConfig.fetch_global().Infra.codegen.make.ci
        root.mkdir(parents=True, exist_ok=True)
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
                        )
                        if key not in environment
                    ],
                ),
            )
        )

    @staticmethod
    def _await(path: Path, process: p.Cli.ManagedProcess) -> None:
        deadline = time.monotonic() + _WAIT_SECONDS
        while not path.exists():
            if process.poll() is not None:
                status = tm.ok(process.wait(timeout=_WAIT_SECONDS))
                if not path.exists():
                    pytest.fail(
                        f"{path} never appeared (exit {status}): {process.stderr}"
                    )
            tm.that(time.monotonic() < deadline, eq=True, msg=f"never appeared: {path}")
            time.sleep(0.2)

    @staticmethod
    def _release(root: Path, name: str, process: p.Cli.ManagedProcess) -> int:
        (root / f"{name}.release").write_text("", encoding="utf-8")
        return tm.ok(process.wait(timeout=_WAIT_SECONDS))

    def test_second_gate_of_the_same_lane_is_refused(self, tmp_path: Path) -> None:
        """One queued process per lane, whatever the gate."""
        environment = self._environment(tmp_path)
        first = self._gate(environment, "check", tmp_path)
        self._await(tmp_path / "check.started", first)
        second = self._gate(environment, "tests", tmp_path)
        status = tm.ok(second.wait(timeout=_WAIT_SECONDS))
        tm.that(status != 0, eq=True)
        tm.that("one queued process per lane" in (second.stderr or ""), eq=True)
        tm.that(self._release(tmp_path, "check", first), eq=0)

    def test_batch_waiter_outlives_the_declared_admission_wait(
        self, tmp_path: Path
    ) -> None:
        """Queue time is not a failure: the waiter starts after the holder leaves."""
        environment = self._short_admission_wait(self._environment(tmp_path))
        holder = self._gate(environment, "check", tmp_path)
        self._await(tmp_path / "check.started", holder)
        lane = tmp_path / "second-lane"
        waiter = self._gate(environment, "tests", lane)
        time.sleep(2.5)
        tm.that((lane / "tests.started").exists(), eq=False)
        tm.that(waiter.poll() is None, eq=True)
        tm.that(self._release(tmp_path, "check", holder), eq=0)
        self._await(lane / "tests.started", waiter)
        tm.that(self._release(lane, "tests", waiter), eq=0)
