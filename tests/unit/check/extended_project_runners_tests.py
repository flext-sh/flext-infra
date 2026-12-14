"""Public runner tests for ``FlextInfraWorkspaceChecker``.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import flext_infra
from flext_infra.check import FlextInfraWorkspaceChecker
from tests import tm, u

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraExtendedProjectRunners:
    """Exercise runner behavior through the public checker API only."""

    # Why (suite budget): full-suite xdist can stall durable atomic report writes
    # beyond the default case timeout while the nested checker publishes reports.
    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_run_projects_records_requested_gates(
        analyzer_ready_package: Path,
    ) -> None:
        """Test run projects records requested gates."""
        root = analyzer_ready_package.parent
        checker = FlextInfraWorkspaceChecker(repository_root=root)
        result = checker.run_projects(
            [analyzer_ready_package.name],
            ["lint", "pyrefly"],
            u.Tests.gate_context(root, root / "reports"),
        )

        tm.ok(result)
        # 'format' is not a check gate: 73887691 gave each tool one owner and
        # moved ruff format to the 'fmt' verb, so the check registry carries
        # lint/pyrefly and never reports a format gate here.
        tm.ok({"lint", "pyrefly"} <= set(result.value[0].gates))
        tm.fail("format" in set(result.value[0].gates))

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "gate_method", ["lint", "format"]
    )
    def test_public_method_returns_gate_result(
        gate_method: str,
        analyzer_ready_package: Path,
    ) -> None:
        """Test public method returns gate result."""
        root = analyzer_ready_package.parent
        checker = FlextInfraWorkspaceChecker(repository_root=root)
        result = (
            checker.lint(analyzer_ready_package)
            if gate_method == "lint"
            else checker.format(analyzer_ready_package)
        )

        tm.ok(result)
        tm.that(result.value.gate, eq=gate_method)


@flext_infra.FlextInfraTestRunner.nodes.fixture
def analyzer_ready_package(real_python_package: Path) -> Path:
    """Prepare the target-owned runtime that the checker invokes.

    Returns:
        The attached package with native analyzer executables.

    """
    u.Tests.provision_checkout(real_python_package)
    return real_python_package
