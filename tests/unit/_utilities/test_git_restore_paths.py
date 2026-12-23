"""Public u.Infra Git restore generation: index restoration or HEAD discard.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from flext_infra import FlextInfraTestRunner
from tests import m, tm, u

# Real Git subprocesses dominate this module (flext-0eqr6 budget class).
pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraGitRestorePaths:
    """The staged flag decides how far one discard reaches."""

    @staticmethod
    def _staged_and_working(repository: Path) -> Path:
        """Leave one file staged and then changed again in the worktree.

        Returns:
            The tracked path carrying both generations.

        """
        tracked = repository / "README.md"
        tracked.write_text("staged\n", encoding="utf-8")
        u.Tests.git_run(repository, "add", tracked.name)
        tracked.write_text("worktree\n", encoding="utf-8")
        return tracked

    @staticmethod
    def test_default_restores_only_the_worktree_from_the_index(
        real_git_repo: Path,
    ) -> None:
        """The indexed generation survives when staged is not requested."""
        tracked = TestsFlextInfraGitRestorePaths._staged_and_working(real_git_repo)

        tm.ok(
            u.Infra.git_restore_paths(
                m.Infra.GitCheckoutPathsRequest(
                    repo_root=real_git_repo,
                    paths=(tracked.name,),
                )
            )
        )

        tm.that(tracked.read_text(encoding="utf-8"), eq="staged\n")
        tm.that(
            u.Tests.git_capture(real_git_repo, "status", "--porcelain").strip(),
            eq=f"M  {tracked.name}",
        )

    @staticmethod
    def test_staged_discards_the_index_and_the_worktree_to_head(
        real_git_repo: Path,
    ) -> None:
        """A checkpoint discard clears the staged and the working generation."""
        tracked = TestsFlextInfraGitRestorePaths._staged_and_working(real_git_repo)

        tm.ok(
            u.Infra.git_restore_paths(
                m.Infra.GitCheckoutPathsRequest(
                    repo_root=real_git_repo,
                    paths=(tracked.name,),
                    staged=True,
                )
            )
        )

        tm.that(tracked.read_text(encoding="utf-8"), eq="# Test Repository\n")
        tm.that(
            u.Tests.git_capture(real_git_repo, "status", "--porcelain").strip(),
            eq="",
        )
