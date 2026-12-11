"""Codegen test configuration: shared gate-admission isolation fixture.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import pytest


@pytest.fixture
def isolated_gate_admission(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Point the per-host admission queue at the test's own state root.

    Generation routes queue through ``$XDG_STATE_HOME/flext/gate-admission``.
    A test that runs a real generation route requests this fixture so it never
    waits on other sessions' holders of the host queue.
    """
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "gate-state"))
