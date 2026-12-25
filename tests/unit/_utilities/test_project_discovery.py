"""Python source discovery owned by Git's checkout inventory.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_infra import FlextInfraTestRunner
from tests import c, m, tm, u

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraUtilitiesProjectDiscovery:
    """Discovery decides candidates from one inventory at the checked root."""

    @staticmethod
    def test_linked_worktree_is_never_a_project_root(tmp_path: Path) -> None:
        """A second checkout of one repository is not a project of its own."""
        workspace = tmp_path / "workspace"
        workspace.mkdir()
        u.Tests.initialize_git_repo(workspace)
        member = workspace / "member"
        member.mkdir()
        (member / c.PYPROJECT_FILENAME).write_text(
            '[project]\nname = "member"\nversion = "0.1.0"\n',
            encoding=c.DEFAULT_ENCODING,
        )
        u.Tests.initialize_git_repo(member)
        lane = u.Tests.git_linked_lane(workspace, member, "lane")
        tm.that((lane / c.PYPROJECT_FILENAME).is_file(), eq=True)
        plain = workspace / "plain"
        plain.mkdir()
        (plain / c.PYPROJECT_FILENAME).write_text(
            '[project]\nname = "plain"\nversion = "0.1.0"\n',
            encoding=c.DEFAULT_ENCODING,
        )

        tm.that(
            u.Infra.discover_rope_project_roots(workspace),
            eq=(workspace.resolve(), member.resolve(), plain.resolve()),
        )

    @staticmethod
    def test_python_discovery_reads_one_git_inventory_under_a_ceiling(
        tmp_path: Path,
        monkeypatch: FlextInfraTestRunner.nodes.MonkeyPatch,
    ) -> None:
        """A ceiling-bounded checkout never probes Git below its root."""
        tm.ok(
            u.Cli.run(["git", "init", "-q"], m.Cli.RunRequest(cwd=tmp_path)).map(
                lambda _: True
            )
        )
        (tmp_path / ".gitignore").write_text("/ignored/\n", encoding="utf-8")
        for name in ("owned", "ignored"):
            (tmp_path / name).mkdir()
            (tmp_path / name / "module.py").write_text("VALUE = 1\n", encoding="utf-8")
        monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))

        discovered = u.Infra.discover_python_dirs(
            tmp_path,
            workspace_excluded_top_dirs=frozenset(),
        )

        tm.that(discovered, eq=["owned"])
