"""Real-checker regressions for every project-owned Python target.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import flext_infra
from flext_infra.gates import (
    FlextInfraGates,
    FlextInfraGatesPyrefly,
    FlextInfraGatesRuffLint,
)
from tests import c, m, tm, u

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraOwnedPythonCoverage:
    """Native checks include all owned roots without importing entrypoints."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "relative_path", ["infra/probe.py", "automation/probe.py", "entry.py"]
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "gate_class",
        [
            FlextInfraGatesRuffLint,
            FlextInfraGatesPyrefly,
        ],
    )
    def test_nonstandard_python_targets_report_real_findings(
        real_python_package: Path,
        relative_path: str,
        gate_class: type[FlextInfraGates],
    ) -> None:
        """A clean conventional root cannot hide a defect in another owned target."""
        project = real_python_package
        u.Tests.provision_checkout(project)
        pyproject = project / c.PYPROJECT_FILENAME
        pyproject.write_text(
            pyproject.read_text(encoding="utf-8")
            + '\n[tool.pyrefly]\nproject-includes = ["src"]\n',
            encoding="utf-8",
        )
        reports = project / ".reports"
        reports.mkdir()
        source = project / relative_path
        source.parent.mkdir(parents=True, exist_ok=True)
        source.write_text("value = missing_name\n", encoding="utf-8")

        result = gate_class(project).check(
            project,
            m.Infra.GateContext(repository_root=project, reports_dir=reports),
        )

        tm.fail(result.result.passed)
        tm.that(
            any(issue.file.endswith(relative_path) for issue in result.issues),
            truth=True,
        )
