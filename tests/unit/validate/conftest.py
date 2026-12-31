"""Fixtures shared by the runner validation tests.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import flext_infra
from tests import t, u


@flext_infra.FlextInfraTestRunner.nodes.fixture(autouse=True)
def two_cpu_run(monkeypatch: t.Tests.MonkeyPatch) -> None:
    """Pin the process CPUs to the 2 an agent suite run holds (ADR-032).

    The runner caps xdist by the process CPU count, so a distributed fixture
    stays distributed whatever CPU count the verb that runs this suite exports
    (1 under make check or lints, 2 under make tests).
    """
    monkeypatch.setattr(u.Infra, "process_cpus", staticmethod(lambda: 2))
