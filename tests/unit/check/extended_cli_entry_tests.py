"""Public CLI entry tests for workspace check commands.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra import FlextInfraCli
from tests import c, tm, u

# Real check-pipeline entry work dominates this module; measured up to 2.31 s
# at load5 38 against the 2 s ordinary budget (flext-0eqr6).
pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraExtendedCliEntry:
    """Tests for the check CLI entry points."""

    @flext_infra.FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def cli_workspace(tmp_path: Path) -> Path:
        """Prepare the real checkout and its registered member.

        Returns:
            The prepared workspace root.

        """
        workspace = tmp_path / "workspace"
        workspace.mkdir(parents=True, exist_ok=True)
        # The check elects its runtime from Git: the workspace is a checkout
        # and its member a registered submodule, as in a real workspace.
        u.Tests.initialize_git_repo(workspace)
        _ = u.Tests.mk_project(
            workspace,
            "p1",
            pyproject='[project]\nname = "p1"\nversion = "0.1.0"\n',
            with_src=True,
        )
        (workspace / "p1/src/p1/__init__.py").write_text(
            '"""Test package."""\n',
            encoding="utf-8",
        )
        member = workspace / "p1"
        u.Tests.initialize_git_repo(
            member,
            origin_url=u.Tests.WorktreeFixture.governed_repository_url("p1"),
        )
        u.Tests.WorktreeFixture.attach_submodule(
            workspace,
            member,
            distribution="p1",
            relative_path="p1",
        )
        return workspace

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_empty_workspace_errors(tmp_path: Path) -> None:
        """Test empty workspace errors."""
        tm.that(
            FlextInfraCli.infra_main([
                "check",
                "run",
                "--repository-root",
                str(tmp_path),
            ]),
            eq=1,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_run_without_projects_evaluates_only_the_repository(
        cli_workspace: Path,
    ) -> None:
        """An omitted --projects is the repository itself, never its members.

        The declared member carries a syntax error that a member scan would
        report, so a green run proves the root evaluated only itself.
        """
        workspace = cli_workspace
        (workspace / c.PYPROJECT_FILENAME).write_text(
            '[project]\nname = "workspace"\nversion = "0.1.0"\n',
            encoding="utf-8",
        )
        package = workspace / "src" / "workspace"
        package.mkdir(parents=True)
        (package / "__init__.py").write_text('"""Root package."""\n', encoding="utf-8")
        (workspace / "p1" / "src" / "broken.py").write_text(
            "def broken(:\n",
            encoding="utf-8",
        )
        tm.that(
            FlextInfraCli.infra_main([
                "check",
                "run",
                "--repository-root",
                str(workspace),
                "--gates",
                "lint",
            ]),
            eq=0,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_with_projects_success(cli_workspace: Path) -> None:
        """A real lint run succeeds for the explicitly selected workspace member."""
        workspace = cli_workspace
        tm.that(
            FlextInfraCli.infra_main([
                "check",
                "run",
                "--repository-root",
                str(workspace),
                "--projects",
                "p1",
                "--gates",
                "lint",
            ]),
            eq=0,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_with_projects_failure(cli_workspace: Path) -> None:
        """Test with projects failure."""
        workspace = cli_workspace
        broken_file = workspace / "p1" / "src" / "broken.py"
        broken_file.write_text("def broken(:\n", encoding="utf-8")
        tm.that(
            FlextInfraCli.infra_main([
                "check",
                "run",
                "--repository-root",
                str(workspace),
                "--projects",
                "p1",
                "--gates",
                "lint",
            ]),
            eq=1,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_check_main_routes_real_help() -> None:
        """Test check main routes real help."""
        tm.that(FlextInfraCli.infra_main(["check", "run", "--help"]), eq=0)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_fix_pyrefly_config_routes_real_help() -> None:
        """Test fix pyrefly config routes real help."""
        tm.that(
            FlextInfraCli.infra_main(["check", "fix-pyrefly-settings", "--help"]), eq=0
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_run_cli_anchors_relative_reports_dir_at_repository_root(
        tmp_path: Path,
        cli_workspace: Path,
    ) -> None:
        """A relative ``--reports-dir`` never lands under the caller's cwd."""
        workspace = cli_workspace
        caller = tmp_path / "caller"
        caller.mkdir(parents=True, exist_ok=True)
        relative_reports = Path("reports/check")
        with tm.scope(cwd=str(caller)):
            exit_code = FlextInfraCli.infra_main([
                "check",
                "run",
                "--repository-root",
                str(workspace),
                "--gates",
                "lint",
                "--projects",
                "p1",
                "--reports-dir",
                str(relative_reports),
            ])
        tm.that(exit_code, eq=0)
        (report_path,) = (workspace / relative_reports).glob(
            f"*/{c.Infra.CHECK_REPORT_MARKDOWN_FILENAME}",
        )
        tm.ok(u.Infra.check_report_findings(workspace, reports_dir=report_path.parent))
        tm.ok(report_path.is_file())
        tm.fail((caller / relative_reports).exists())
