"""Initialized recursive submodule paths read from the index gitlinks.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from flext_infra import FlextInfraTestRunner
from tests import tm, u

pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraGitSubmodulePaths:
    """Report the facts ``git submodule status --recursive`` reports, cheaply.

    The fixture is a real superproject: an initialized member that owns a
    nested member, and a declared member that was deinitialized. Git's own
    ``submodule status --recursive`` is the oracle for which paths exist and
    which of them are initialized.
    """

    @staticmethod
    def _workspace(tmp_path: Path) -> Path:
        """Build a superproject with nested and uninitialized members.

        Returns:
            The superproject root.

        """
        sources = tmp_path / "sources"
        leaf = u.Tests.git_repository(sources, "leaf")
        member = u.Tests.git_repository(sources, "member")
        u.Tests.git_add_submodule(member, leaf, "nested")
        dormant = u.Tests.git_repository(sources, "dormant")
        root = u.Tests.git_repository(tmp_path, "workspace")
        u.Tests.git_add_submodule(root, member, "member")
        u.Tests.git_add_submodule(root, dormant, "dormant")
        u.Tests.git_update_submodules(root)
        _ = u.Tests.git_run(root, "submodule", "deinit", "--force", "dormant")
        return root

    @staticmethod
    def _native_initialized_paths(root: Path) -> tuple[Path, ...]:
        """Read Git's own recursive status and keep the initialized paths.

        Returns:
            Every reported path whose checkout carries ``.git``.

        """
        status = u.Tests.git_capture(root, "submodule", "status", "--recursive")
        reported = (Path(line[1:].split()[1]) for line in status.splitlines())
        return tuple(path for path in reported if (root / path / ".git").exists())

    def test_paths_match_git_recursive_status(self, tmp_path: Path) -> None:
        """Nested members are found; deinitialized members are not reported."""
        root = self._workspace(tmp_path)

        paths = tm.ok(u.Infra.git_submodule_paths(root))

        tm.that(paths, eq=(Path("member"), Path("member/nested")))
        tm.that(
            set(paths),
            eq=set(self._native_initialized_paths(root)),
        )

    def test_paths_are_ordered_by_depth_then_text(self, tmp_path: Path) -> None:
        """Ordering is the canonical depth-then-text path order."""
        root = self._workspace(tmp_path)

        paths = tm.ok(u.Infra.git_submodule_paths(root))

        tm.that(
            paths,
            eq=tuple(sorted(paths, key=u.Infra.path_depth_then_text)),
        )

    @staticmethod
    def test_plain_repository_has_no_submodules(tmp_path: Path) -> None:
        """A repository without gitlinks reports none."""
        plain = u.Tests.git_repository(tmp_path, "plain")

        tm.that(tm.ok(u.Infra.git_submodule_paths(plain)), eq=())

    @staticmethod
    def test_unmapped_gitlink_fails_like_git(tmp_path: Path) -> None:
        """A gitlink without a ``.gitmodules`` mapping fails closed."""
        root = u.Tests.git_repository(tmp_path, "workspace")
        _ = u.Tests.git_repository(root, "embedded")
        _ = u.Tests.git_run(root, "add", "embedded")

        tm.fail(u.Infra.git_submodule_paths(root), has="embedded")
