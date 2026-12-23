"""Tests for FlextInfraDocBuilder — core build and scope tests.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING

from flext_infra import FlextInfraTestRunner
from flext_infra.docs import FlextInfraDocBuilder
from tests import m, p, tm, u

# Real docs-builder work dominates this module; measured up to 2.08 s at
# load5 55 against the 2 s ordinary budget (flext-0eqr6).
pytestmark = FlextInfraTestRunner.nodes.mark.slow

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraBuilder:
    """Core build invocation tests."""

    @FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def builder() -> FlextInfraDocBuilder:
        """Provide the public documentation builder service.

        Returns:
            The resulting ``FlextInfraDocBuilder``.

        """
        return FlextInfraDocBuilder()

    @staticmethod
    def test_build_with_valid_scope_returns_success(
        builder: FlextInfraDocBuilder,
        tmp_path: Path,
    ) -> None:
        """Test build with valid scope returns success."""
        reports: Sequence[p.Infra.DocsPhaseReport] = tm.ok(builder.build(tmp_path))
        tm.that(len(reports), gte=0)

    @staticmethod
    def test_build_report_frozen() -> None:
        """Test BuildReport is frozen (immutable)."""
        tm.that(m.Infra.DocsPhaseReport.model_config.get("frozen"), eq=True)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "kwargs",
        [
            {"projects": ["test-project"]},
            {"projects": ["proj1", "proj2"]},
            {"output_dir": "custom_output"},
        ],
    )
    def test_build_with_option_variants(
        builder: FlextInfraDocBuilder,
        tmp_path: Path,
        kwargs: Mapping[str, str | Sequence[str]],
    ) -> None:
        """Build runs with each option variant and returns a railway result."""
        if "output_dir" in kwargs:
            match kwargs["output_dir"]:
                case str() as output_dir:
                    workspace = u.Tests.create_docs_workspace(tmp_path)
                    reports = tm.ok(
                        builder.build(workspace, output_dir=output_dir),
                    )
                    tm.that([report.scope for report in reports], eq=["workspace"])
                    tm.ok((workspace / output_dir / "build-report.md").exists())
                case invalid:
                    FlextInfraTestRunner.nodes.fail(
                        f"invalid output_dir test case: {invalid!r}"
                    )
        else:
            match kwargs.get("projects"):
                case list() as projects:
                    workspace = u.Tests.create_docs_workspace(
                        tmp_path,
                        project_names=projects,
                    )
                    reports = tm.ok(builder.build(workspace, projects=projects))
                    tm.that(
                        [report.scope for report in reports], eq=["root", *projects]
                    )
                case invalid_projects:
                    FlextInfraTestRunner.nodes.fail(
                        f"invalid projects test case: {invalid_projects!r}"
                    )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize("status", ["OK", "FAIL", "SKIP"])
    def test_build_report_result_field_values(
        status: str,
        tmp_path: Path,
    ) -> None:
        """Test BuildReport result field accepts valid values."""
        report = m.Infra.DocsPhaseReport(
            phase="build",
            scope="test",
            result=status,
            reason="Test reason",
            site_dir=str(tmp_path / "site"),
        )
        tm.that(report.result, eq=status)

    @staticmethod
    def test_build_report_site_dir_field() -> None:
        """Test BuildReport site_dir field."""
        report = m.Infra.DocsPhaseReport(
            phase="build",
            scope="test",
            result="OK",
            reason="Build successful",
            site_dir="/path/to/site",
        )
        tm.that(report.site_dir, eq="/path/to/site")

    @staticmethod
    def test_build_with_multiple_projects_returns_list(
        builder: FlextInfraDocBuilder,
        tmp_path: Path,
    ) -> None:
        """Test build with multiple projects returns list of reports."""
        projects = ("proj1", "proj2")
        workspace = u.Tests.create_docs_workspace(tmp_path, project_names=projects)

        reports = tm.ok(builder.build(workspace, projects=projects))

        tm.that([report.scope for report in reports], eq=["root", *projects])
