"""Tests for FlextInfraCodegenFixer workspace-level operations.

Validates project exclusion, empty src handling, and files_modified tracking.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

import flext_infra
from flext_infra.codegen import FlextInfraCodegenFixer
from tests import c, p, tm, u


class TestsFlextInfraCodegenAutofixWorkspace:
    """Test suite for FlextInfraCodegenFixer workspace-level operations."""

    @staticmethod
    def _project_info(
        project: Path,
        *,
        package_name: str = "test_proj",
    ) -> p.Infra.ProjectInfo:
        return u.Tests.create_project_info(
            project,
            name=project.name,
            package_name=package_name,
        )

    @staticmethod
    def _governed_project(tmp_path: Path, files: Mapping[str, str]) -> Path:
        """Provision source that can pass the full candidate lint gate.

        Returns:
            The resulting ``Path``.

        """
        sources = {
            "typings.py": (
                "from flext_core import FlextTypes\n\n\n"
                "class TestProjTypes(FlextTypes):\n"
                '    """Types published by the fixture."""\n\n\n'
                "t = TestProjTypes\n"
                '__all__: list[str] = ["TestProjTypes", "t"]\n'
            ),
            "constants.py": (
                "from flext_core import FlextConstants\n\n\n"
                "class TestProjConstants(FlextConstants):\n"
                '    """Constants published by the fixture."""\n\n\n'
                "c = TestProjConstants\n"
                '__all__: list[str] = ["TestProjConstants", "c"]\n'
            ),
            **files,
        }
        project = u.Tests.create_codegen_project(
            tmp_path=tmp_path, name="test-proj", pkg_name="test_proj", files=sources
        )
        manifest = project / c.PYPROJECT_FILENAME
        manifest.write_text(
            manifest.read_text(encoding=c.DEFAULT_ENCODING)
            + u.Tests.ruff_policy_toml(),
            encoding=c.DEFAULT_ENCODING,
        )
        package = project / c.Infra.DEFAULT_SRC_DIR / "test_proj"
        for name, source in sources.items():
            path = package / name
            notice = u.Infra.copyright_notice(package, module=path)
            path.write_text(
                f'"""{path.stem.capitalize()} fixture.\n\n{notice}\n"""\n\n'
                f"from __future__ import annotations\n\n{source}",
                encoding=c.DEFAULT_ENCODING,
            )
        return project

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_project_without_pyproject_excluded_from_run(
        self, tmp_path: Path, session_runtime: p.Tests.SessionRuntime
    ) -> None:
        """Test project without pyproject excluded from run."""
        external_project = tmp_path / "external-project"
        external_project.mkdir()
        (external_project / "Makefile").touch()
        (external_project / c.GIT_DIR_NAME).mkdir()
        pkg = external_project / "src" / "external_project"
        pkg.mkdir(parents=True)
        (pkg / "__init__.py").touch()
        (pkg / "typings.py").write_text("pass\n")
        (pkg / "constants.py").write_text("pass\n")
        (pkg / "base.py").write_text("import typing\nT = typing.TypeVar('T')\n")
        managed_project = self._governed_project(
            tmp_path,
            {
                "base.py": "class TestProjBase:\n"
                '    """Base for the governed fixture."""\n\n\n'
                '__all__: list[str] = ["TestProjBase"]\n',
            },
        )
        u.Tests.declare_workspace_projects(tmp_path, (managed_project.name,))
        u.Tests.seed_workspace_root(tmp_path)
        tm.ok(
            u.Tests.create_python_environment(
                managed_project,
                dependency_projects=u.Tests.python_dependency_projects(
                    managed_project, session_runtime=session_runtime
                ),
                session_runtime=session_runtime,
            ),
        )
        u.Tests.provision_checkout(managed_project)
        fixer = FlextInfraCodegenFixer(repository_root=tmp_path)
        results = fixer.fix_workspace()
        project_names = [res.project for res in results]
        tm.ok("external-project" not in project_names)
        tm.that(project_names, has="test-proj")

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_project_without_src_returns_empty(self, tmp_path: Path) -> None:
        """Test project without src returns empty."""
        project = tmp_path / "no-src-proj"
        project.mkdir()
        (project / "Makefile").touch()
        (project / c.PYPROJECT_FILENAME).write_text("[project]\nname='no-src-proj'\n")
        (project / c.GIT_DIR_NAME).mkdir()
        fixer = FlextInfraCodegenFixer(repository_root=tmp_path)
        [result] = fixer.fix_workspace(
            projects=[self._project_info(project, package_name="")],
        )
        tm.that(result.project, eq="no-src-proj")
        tm.that(result.violations_fixed, empty=True)
        tm.that(result.violations_skipped, empty=True)
        tm.that(result.files_modified, empty=True)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_files_modified_tracks_affected_files(
        self, tmp_path: Path, session_runtime: p.Tests.SessionRuntime
    ) -> None:
        """Test files modified tracks affected files."""
        project = self._governed_project(
            tmp_path,
            {
                "base.py": "from typing import Final\n\nMAX_RETRIES: Final = 3\n\n\n"
                "class TestProjBase:\n"
                '    """Base that starts with an unrelocated constant."""\n\n\n'
                '__all__: list[str] = ["MAX_RETRIES", "TestProjBase"]\n',
                "constants.py": 'class TestProjConstants:\n    """Constant owner."""\n',
            },
        )
        u.Tests.declare_workspace_projects(tmp_path, (project.name,))
        u.Tests.seed_workspace_root(tmp_path)
        tm.ok(
            u.Tests.create_python_environment(
                project,
                dependency_projects=u.Tests.python_dependency_projects(
                    project, session_runtime=session_runtime
                ),
                session_runtime=session_runtime,
            ),
        )
        u.Tests.provision_checkout(project)
        fixer = FlextInfraCodegenFixer(repository_root=tmp_path)
        [result] = fixer.fix_workspace(projects=[self._project_info(project)])
        modified_paths = tuple(Path(path) for path in result.files_modified)
        tm.that(modified_paths, length_gte=1)
        tm.that(all(path.is_file() for path in modified_paths), where=bool)
        tm.that(any(path.name == "constants.py" for path in modified_paths), where=bool)
        tm.fail(any(path.name == "__init__.py" for path in modified_paths))
