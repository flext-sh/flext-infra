"""Shared codemod fixtures.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from tests import FlextInfraTestRunner


@FlextInfraTestRunner.nodes.fixture(autouse=True)
def _own_gate_admission(isolated_gate_admission: None) -> None:
    """Keep every ``refactor mod`` run of these tests out of the host queue."""
