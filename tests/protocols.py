# AUTO-GENERATED FILE — Regenerate with: make check
"""Protocol definitions for FLEXT infra tests.

Provides TestsFlextInfraProtocols, extending TestsFlextProtocols with
infra-specific protocol definitions for infrastructure testing.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable

from flext_tests import p as flext_tests_p

from flext_infra import FlextInfraProtocols
from tests._protocols import (
    TestsFlextInfraProtocolsBase,
    TestsFlextInfraProtocolsReceipts,
    TestsFlextInfraProtocolsSemanticCutover,
)


class TestsFlextInfraProtocols(FlextInfraProtocols):
    """Protocol definitions for FLEXT infra tests."""

    class Tests(
        flext_tests_p.Tests,
        TestsFlextInfraProtocolsBase,
        TestsFlextInfraProtocolsSemanticCutover,
        TestsFlextInfraProtocolsReceipts,
    ):
        """Tests use inherited flext-tests and production protocols."""

        @runtime_checkable
        class PytestProfileContext(Protocol):
            """Declared runner inputs consumed by the real profiling launcher."""

            @property
            def repository_root(self) -> Path:
                """Root directory of the repository being profiled."""
                ...

            @property
            def target(self) -> Path:
                """Selected test target within the repository."""
                ...

            @property
            def target_selection(self) -> tuple[str, ...]:
                """Explicit test entries, when a selected run is requested."""
                ...

            @property
            def reports(self) -> Path:
                """Destination directory for profiling reports."""
                ...

            @property
            def testmon_db(self) -> Path | None:
                """Incremental database, absent for modes that do not use Testmon."""
                ...

            @property
            def started_at_monotonic(self) -> float:
                """Monotonic timestamp at the beginning of the profiling run."""
                ...

        @runtime_checkable
        class NativeConsumer(Protocol):
            """Run an actual isolated Python consumer with explicit source inputs."""

            def __call__(
                self, code: str, *arguments: str, cwd: Path | None = None
            ) -> None:
                """Assert successful real execution, preserving its causal output."""
                ...


p = TestsFlextInfraProtocols

__all__: list[str] = ["TestsFlextInfraProtocols", "p"]
