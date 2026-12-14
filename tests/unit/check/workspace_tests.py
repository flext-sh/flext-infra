"""Tests for FlextInfraWorkspaceChecker service.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import TYPE_CHECKING

import flext_infra
from flext_infra import FlextInfraCli
from flext_infra.check import FlextInfraWorkspaceChecker
from tests import c, m, r, tm, u

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraWorkspaceChecker:
    """Test suite for FlextInfraWorkspaceChecker."""

    pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.usefixtures(
        "_clear_make_ci_token"
    )

    @flext_infra.FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def _clear_make_ci_token() -> Iterator[None]:
        with u.Tests.env_vars_context(vars_to_clear=(c.Infra.PYTEST_ENV_CI,)):
            yield

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_init_creates_instance(
        tmp_path: Path,
    ) -> None:
        """Test that checker initializes with default workspace root."""
        checker = FlextInfraWorkspaceChecker(
            repository_root=tmp_path,
        )
        tm.that(checker, none=False)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_init_with_custom_repository_root(
        tmp_path: Path,
    ) -> None:
        """Test that checker accepts custom workspace root."""
        checker = FlextInfraWorkspaceChecker(
            repository_root=tmp_path,
        )
        tm.that(checker, none=False)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_execute_returns_failure(
        tmp_path: Path,
    ) -> None:
        """Test that execute() returns failure with helpful message."""
        checker = FlextInfraWorkspaceChecker(
            repository_root=tmp_path,
        )
        result = checker.execute()
        tm.fail(result)
        tm.that(result.error, is_=str)
        tm.that(result.error, is_=str)
        tm.that(result.error, has="Use execute_command() directly")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_cli_returns_error_without_discovered_projects(
        tmp_path: Path,
    ) -> None:
        """Test that check run fails when a workspace has no projects."""
        exit_code = FlextInfraCli.infra_main([
            "check",
            "run",
            "--repository-root",
            str(tmp_path),
        ])
        tm.that(exit_code, eq=1)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_cli_requires_explicit_member_selection(tmp_path: Path) -> None:
        """An omitted selection checks only the repository root."""
        project_dir = u.Tests.mk_project(
            tmp_path,
            "flext-core",
            pyproject=(
                '[project]\nname = "flext-core"\nversion = "0.1.0"\n'
                "[tool.hatch.build.targets.wheel]\n"
                'packages = ["src/flext_core"]\n'
            ),
            with_src=True,
        )
        package_dir = project_dir / "src" / "flext_core"
        package_dir.mkdir(parents=True, exist_ok=True)
        (package_dir / "__init__.py").write_text(
            '"""Fixture package."""\n',
            encoding="utf-8",
        )
        (package_dir / "module.py").write_text(
            '"""Fixture module."""\n\nvalue = 1\n',
            encoding="utf-8",
        )
        u.Tests.declare_workspace_projects(tmp_path, (project_dir.name,))
        init_result = u.Cli.run(
            [c.Infra.GIT, "init"], m.Cli.RunRequest(check=False, cwd=tmp_path)
        )
        add_result = u.Cli.run(
            [c.Infra.GIT, "add", "flext-core"],
            m.Cli.RunRequest(check=False, cwd=tmp_path),
        )
        tm.ok(init_result)
        tm.ok(add_result)

        implicit_exit_code = FlextInfraCli.infra_main([
            "check",
            "run",
            "--repository-root",
            str(tmp_path),
            "--gates",
            "lint",
        ])
        tm.that(implicit_exit_code, eq=1)
        selected_exit_code = FlextInfraCli.infra_main([
            "check",
            "run",
            "--repository-root",
            str(tmp_path),
            "--projects",
            project_dir.name,
            "--gates",
            "lint",
        ])
        tm.that(selected_exit_code, eq=0)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_resolve_gates_with_valid_gates(tmp_path: Path) -> None:
        """Test that resolve_gates normalizes valid gate names."""
        result = FlextInfraWorkspaceChecker(repository_root=tmp_path).resolve_gates([
            "lint",
            "pyrefly",
            "format",
        ])
        tm.ok(result, eq=["lint", "pyrefly", "format"])

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_resolve_gates_rejects_a_repeated_gate(tmp_path: Path) -> None:
        """A gate named twice is an operator mistake, not something to absorb.

        Silently collapsing the repeat would run exactly the gates the
        operator asked for while hiding that the request did not say what
        they thought it said.
        """
        result = FlextInfraWorkspaceChecker(repository_root=tmp_path).resolve_gates([
            "lint",
            "lint",
            "format",
        ])
        tm.fail(result)
        tm.that(result.error, has="duplicate gate 'lint'")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_resolve_gates_with_invalid_gate(tmp_path: Path) -> None:
        """Test that resolve_gates fails on invalid gate name."""
        result = FlextInfraWorkspaceChecker(repository_root=tmp_path).resolve_gates([
            "invalid_gate",
        ])
        tm.fail(result)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_run_projects_creates_reports_dir(
        tmp_path: Path,
    ) -> None:
        """Test that run_projects creates reports directory if missing."""
        checker = FlextInfraWorkspaceChecker(
            repository_root=tmp_path,
        )
        project_dir = u.Tests.mk_project(
            tmp_path,
            "p1",
            pyproject='[project]\nname = "p1"\nversion = "0.1.0"\n',
            with_src=True,
        )
        (project_dir / "src" / "test.py").write_text("value = 1\n", encoding="utf-8")
        reports_dir = tmp_path / "reports"
        result = checker.run_projects(
            ["p1"], ["lint"], u.Tests.gate_context(tmp_path, reports_dir)
        )
        tm.ok(result)
        tm.ok(reports_dir.exists())

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_lint_returns_gate_result(
        tmp_path: Path,
    ) -> None:
        """Test that lint() returns a GateResult."""
        project_dir = u.Tests.mk_project(
            tmp_path,
            "p1",
            pyproject='[project]\nname = "p1"\nversion = "0.1.0"\n',
            with_src=True,
        )
        (project_dir / "src" / "probe.py").write_text("VALUE = 1\n", encoding="utf-8")
        checker = FlextInfraWorkspaceChecker(
            repository_root=tmp_path,
        )
        result = checker.lint(project_dir)
        tm.that(result, is_=r)
        tm.ok(result)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_format_returns_gate_result(
        tmp_path: Path,
    ) -> None:
        """Test that format() returns a GateResult."""
        checker = FlextInfraWorkspaceChecker(
            repository_root=tmp_path,
        )
        project_dir = u.Tests.mk_project(
            tmp_path,
            "p1",
            pyproject='[project]\nname = "p1"\nversion = "0.1.0"\n',
            with_src=True,
        )
        result = checker.format(project_dir)
        tm.that(result, is_=r)
        tm.ok(result)
