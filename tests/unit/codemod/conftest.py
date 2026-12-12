"""Session setup shared by the codemod tests.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import pytest

from tests import tm, u


@pytest.fixture(scope="session")
def codemod_target_environment_observed() -> None:
    """Observe this checkout's runtime environment once per worker.

    The codemod rule plan probes the target repository's interpreter once per
    environment and process (an isolated ``python -I`` that scans the installed
    distributions, about 0.65 s unloaded). Only the codemod tests plan against
    this checkout's environment, so only they pay it here, in session setup
    (governed by the suite deadline) rather than in their first test call. An
    unprovisioned environment fails loudly, as the probe itself does.
    """
    tm.ok(u.Infra.codemod_target_environment(Path(__file__).resolve().parents[3]))


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Bind the environment observation to the codemod tests only."""
    scope = Path(__file__).resolve().parent
    for item in items:
        if (
            isinstance(item, pytest.Function)
            and item.path.resolve().is_relative_to(scope)
            and "codemod_target_environment_observed" not in item.fixturenames
        ):
            item.fixturenames[:0] = ["codemod_target_environment_observed"]
