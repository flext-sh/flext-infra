"""Structural contracts for the installed receipt recorder.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Protocol, runtime_checkable

from tests import FlextInfraProtocols


class TestsFlextInfraProtocolsReceipts:
    """Own the observable contract of the pytest recording session."""

    @runtime_checkable
    class ConfigReceiptRecorder(Protocol):
        """Observations exposed by the installed pytest plugin while bound."""

        @property
        def by_test(self) -> Mapping[str, set[str]]:
            """Config paths read by each test."""
            ...

        @property
        def retained(self) -> tuple[FlextInfraProtocols.BaseModel, ...]:
            """Config roots kept alive during recording."""
            ...

        def pytest_runtest_logstart(self, nodeid: str) -> None:
            """Attribute subsequent reads to the given test."""
            ...

        def pytest_runtest_logfinish(self) -> None:
            """Stop attributing reads to the current test."""
            ...


__all__ = ["TestsFlextInfraProtocolsReceipts"]
