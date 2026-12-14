"""Test detector init behavior.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import flext_infra
from flext_infra.deps import FlextInfraDependencyDetectionService
from tests import c, m, tm, u

# Real detector discovery dominates this module; measured up to 2.12 s at
# load5 38 against the 2 s ordinary budget (flext-0eqr6).
pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraDepsDetectorInit:
    """Test flext infra deps detector init behavior."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_detect_command_normalizes_public_fields(tmp_path: Path) -> None:
        """Verify detect command normalizes public fields."""
        output_path = tmp_path / "out.json"
        params = m.Infra.DetectCommand(
            repository_root=tmp_path,
            apply=False,
            no_pip_check=True,
            output_format="json",
            output=str(output_path),
            quiet=True,
            no_fail=True,
        )
        tm.that(params.repository_root, eq=tmp_path.resolve())
        tm.ok(params.no_pip_check)
        tm.ok(params.dry_run)
        tm.that(params.output_format, eq="json")
        tm.that(str(params.output_path), eq=str(output_path.resolve()))
        tm.ok(params.quiet)
        tm.ok(params.no_fail)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "members",
        [(), ("flext-a",), ("flext-a", "flext-b", "flext-c")],
    )
    def test_detect_command_discovers_its_complete_declared_scope(
        tmp_path: Path, members: Sequence[str]
    ) -> None:
        """Standalone and workspace detection discover every declared project."""
        workspace = u.Tests.create_docs_workspace(tmp_path, project_names=members)
        u.Tests.write_package_init(
            workspace
            / c.Infra.DEFAULT_SRC_DIR
            / u.Infra.project_package_name(workspace),
            '"""Dependency detection fixture package."""\n',
        )
        params = m.Infra.DetectCommand(repository_root=workspace)
        projects = tm.ok(
            FlextInfraDependencyDetectionService.discover_project_paths(
                params.repository_root,
            ),
        )
        tm.that(
            projects,
            eq=sorted((workspace, *(workspace / member for member in members))),
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_detect_command_excludes_undeclared_neighbor_projects(
        tmp_path: Path,
    ) -> None:
        """A complete declared scope does not adopt an unrelated local checkout."""
        workspace = u.Tests.create_docs_workspace(
            tmp_path,
            project_names=("flext-a",),
        )
        u.Tests.write_package_init(
            workspace
            / c.Infra.DEFAULT_SRC_DIR
            / u.Infra.project_package_name(workspace),
            '"""Dependency detection fixture package."""\n',
        )
        unlisted = u.Tests.mk_project(workspace, "unlisted", with_src=True)
        params = m.Infra.DetectCommand(repository_root=workspace)
        projects = tm.ok(
            FlextInfraDependencyDetectionService.discover_project_paths(
                params.repository_root,
            ),
        )
        tm.that(projects, eq=sorted((workspace, workspace / "flext-a")))
        tm.fail(unlisted in projects)
