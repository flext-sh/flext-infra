"""Tests for FlextInfraCodegenVersionFile.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import flext_infra
from flext_infra.codegen import FlextInfraCodegenVersionFile
from tests import c, tm, u

if TYPE_CHECKING:
    from pathlib import Path

_WORKSPACE_PYPROJECT = """\
[project]
name = "{workspace_name}"
version = "{project_version}"

[tool.uv.workspace]
members = [{members}]
"""

_PROJECT_PYPROJECT = """\
[project]
name = "{project_name}"
version = "{project_version}"
"""


class TestsFlextInfraCodegenVersionFile:
    """Tests for ``FlextInfraCodegenVersionFile``."""

    @staticmethod
    def _create_workspace(
        tmp_path: Path,
        project_name: str,
    ) -> tuple[Path, Path, Path]:
        """Create minimal workspace/project/package structure.

        Returns:
            The resulting ``tuple[Path, Path, Path]``.

        """
        ws = tmp_path / "workspace"
        ws.mkdir()
        (ws / c.PYPROJECT_FILENAME).write_text(
            _WORKSPACE_PYPROJECT.format(
                workspace_name=c.Tests.WORKSPACE_PROJECT_NAME,
                project_version=c.Tests.RELEASE_VERSION_BASE,
                members=f'"{project_name}"',
            ),
            encoding="utf-8",
        )
        proj = ws / project_name
        proj.mkdir()
        (proj / c.PYPROJECT_FILENAME).write_text(
            _PROJECT_PYPROJECT.format(
                project_name=project_name,
                project_version=c.Tests.RELEASE_VERSION_BASE,
            ),
            encoding="utf-8",
        )
        pkg_name = project_name.replace("-", "_")
        pkg = proj / "src" / pkg_name
        pkg.mkdir(parents=True)
        (pkg / "__init__.py").write_text("", encoding="utf-8")
        u.Tests.initialize_git_repo(proj)
        u.Tests.declare_workspace_projects(ws, (project_name,))
        return ws, proj, pkg

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_generates_version_file_for_project(self, tmp_path: Path) -> None:
        """Test generates version file for project."""
        ws, _proj, pkg = self._create_workspace(tmp_path, c.Tests.DEMO_PROJECT_NAME)
        svc = FlextInfraCodegenVersionFile.model_validate({"repository_root": ws})

        result = svc.execute()

        tm.ok(result)
        version_file = pkg / "version.py"
        tm.ok(version_file.exists())

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_generated_file_contains_class_name(self, tmp_path: Path) -> None:
        """Test generated file contains class name."""
        ws, _proj, pkg = self._create_workspace(tmp_path, c.Tests.DEMO_PROJECT_NAME)
        svc = FlextInfraCodegenVersionFile.model_validate({"repository_root": ws})

        svc.execute()

        version_file = pkg / "version.py"
        content = version_file.read_text(encoding="utf-8")
        tm.that(content, has="DemoProjectVersion")

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_generated_file_inherits_flext_version(self, tmp_path: Path) -> None:
        """Test generated file inherits flext version."""
        ws, _proj, pkg = self._create_workspace(tmp_path, c.Tests.DEMO_PROJECT_NAME)
        svc = FlextInfraCodegenVersionFile.model_validate({"repository_root": ws})

        svc.execute()

        content = (pkg / "version.py").read_text(encoding="utf-8")
        tm.that(content, has="FlextVersion")

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_check_only_does_not_write_file(self, tmp_path: Path) -> None:
        """Test check only does not write file."""
        ws, _proj, pkg = self._create_workspace(tmp_path, c.Tests.DEMO_PROJECT_NAME)
        svc = FlextInfraCodegenVersionFile.model_validate({
            "repository_root": ws,
            "check_only": True,
        })

        svc.execute()

        tm.ok(not (pkg / "version.py").exists())

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_dry_run_does_not_write_file(self, tmp_path: Path) -> None:
        """Test dry run does not write file."""
        ws, _proj, pkg = self._create_workspace(tmp_path, c.Tests.DEMO_PROJECT_NAME)
        svc = FlextInfraCodegenVersionFile.model_validate({
            "repository_root": ws,
            "dry_run": True,
        })

        svc.execute()

        tm.ok(not (pkg / "version.py").exists())

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_idempotent_when_file_already_correct(self, tmp_path: Path) -> None:
        """Test idempotent when file already correct."""
        ws, _proj, pkg = self._create_workspace(tmp_path, c.Tests.DEMO_PROJECT_NAME)
        svc = FlextInfraCodegenVersionFile.model_validate({"repository_root": ws})

        svc.execute()
        first_content = (pkg / "version.py").read_text(encoding="utf-8")
        svc.execute()
        second_content = (pkg / "version.py").read_text(encoding="utf-8")

        tm.that(first_content, eq=second_content)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_project_filter_only_generates_for_matching_project(
        tmp_path: Path,
    ) -> None:
        # Create workspace with two projects
        """Test project filter only generates for matching project."""
        ws = tmp_path / "workspace"
        ws.mkdir()
        (ws / c.PYPROJECT_FILENAME).write_text(
            _WORKSPACE_PYPROJECT.format(
                workspace_name=c.Tests.WORKSPACE_PROJECT_NAME,
                project_version=c.Tests.RELEASE_VERSION_BASE,
                members=", ".join(
                    f'"{project_name}"'
                    for project_name in c.Tests.PROJECT_MEMBERS_BY_SCENARIO["filtered"]
                ),
            ),
            encoding="utf-8",
        )
        for name in c.Tests.PROJECT_MEMBERS_BY_SCENARIO["filtered"]:
            proj = ws / name
            proj.mkdir()
            (proj / c.PYPROJECT_FILENAME).write_text(
                _PROJECT_PYPROJECT.format(
                    project_name=name,
                    project_version=c.Tests.RELEASE_VERSION_BASE,
                ),
                encoding="utf-8",
            )
            pkg = proj / "src" / name.replace("-", "_")
            pkg.mkdir(parents=True)
            (pkg / "__init__.py").write_text("", encoding="utf-8")
            u.Tests.initialize_git_repo(proj)
        u.Tests.declare_workspace_projects(
            ws,
            c.Tests.PROJECT_MEMBERS_BY_SCENARIO["filtered"],
        )
        svc = FlextInfraCodegenVersionFile.model_validate({
            "repository_root": ws,
            "project_filter": c.Tests.PROJECT_A_NAME,
        })

        svc.execute()

        tm.that(
            (
                ws
                / c.Tests.PROJECT_A_NAME
                / "src"
                / c.Tests.PROJECT_A_NAME.replace("-", "_")
                / "version.py"
            ).exists(),
            eq=True,
        )
        tm.that(
            not (
                ws
                / c.Tests.PROJECT_B_NAME
                / "src"
                / c.Tests.PROJECT_B_NAME.replace("-", "_")
                / "version.py"
            ).exists(),
            eq=True,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_skips_project_without_src_pkg_dir(tmp_path: Path) -> None:
        """Test skips project without src pkg dir."""
        ws = tmp_path / "workspace"
        ws.mkdir()
        (ws / c.PYPROJECT_FILENAME).write_text(
            _WORKSPACE_PYPROJECT.format(
                workspace_name=c.Tests.WORKSPACE_PROJECT_NAME,
                project_version=c.Tests.RELEASE_VERSION_BASE,
                members=", ".join(
                    f'"{project_name}"'
                    for project_name in c.Tests.PROJECT_MEMBERS_BY_SCENARIO[
                        "missing_src"
                    ]
                ),
            ),
            encoding="utf-8",
        )
        no_src = ws / c.Tests.PROJECT_NO_SRC_NAME
        no_src.mkdir()
        (no_src / c.PYPROJECT_FILENAME).write_text(
            _PROJECT_PYPROJECT.format(
                project_name=c.Tests.PROJECT_NO_SRC_NAME,
                project_version=c.Tests.RELEASE_VERSION_BASE,
            ),
            encoding="utf-8",
        )
        u.Tests.declare_workspace_projects(ws, (c.Tests.PROJECT_NO_SRC_NAME,))
        u.Tests.initialize_git_repo(no_src)
        [project_info] = tm.ok(u.Infra.discover_projects(ws))
        tm.that(project_info.path, eq=no_src)
        tm.fail(project_info.has_src)
        svc = FlextInfraCodegenVersionFile.model_validate({"repository_root": ws})

        result = svc.execute()

        tm.ok(result)
