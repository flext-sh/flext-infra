"""Public u.Infra Git facet — read-only diff of a checkout and of a range.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from tests import c, m, tm, u


class TestsFlextInfraGitFacetDiff:
    """Exercise git_diff on real repositories."""

    @staticmethod
    def test_git_diff_reports_tracked_change_and_untracked_paths(
        real_git_repo: Path,
    ) -> None:
        """The checkout diff carries the tracked patch and lists untracked paths."""
        readme = real_git_repo / "README.md"
        readme.write_text("# Changed Repository\n", encoding=c.DEFAULT_ENCODING)
        (real_git_repo / "new.txt").write_text("new\n", encoding=c.DEFAULT_ENCODING)
        patch = u.Infra.git_diff(m.Infra.GitDiffRequest(repo_root=real_git_repo))
        tm.that(patch.success, truth=True)
        tm.that(patch.value.text, has="+# Changed Repository")
        tm.that(patch.value.untracked, eq=("new.txt",))
        tm.that(patch.value.base, eq=None)
        summary = u.Infra.git_diff(
            m.Infra.GitDiffRequest(repo_root=real_git_repo, stat=True),
        )
        tm.that(summary.success, truth=True)
        tm.that(summary.value.text, has="README.md")
        tm.that(summary.value.text, lacks="+# Changed Repository")

    @staticmethod
    def test_git_diff_range_reports_only_commits_over_the_base(
        real_git_repo: Path,
    ) -> None:
        """A base...HEAD diff carries only what the checkout's commits add."""
        base = u.Infra.git_repository_head(
            m.Infra.GitRepoRequest(repo_root=real_git_repo),
        ).value.oid
        (real_git_repo / "lane.txt").write_text("lane\n", encoding=c.DEFAULT_ENCODING)
        _ = u.Tests.git_run(real_git_repo, "add", "lane.txt")
        _ = u.Tests.git_run(real_git_repo, "commit", "-m", "lane")
        ranged = u.Infra.git_diff(
            m.Infra.GitDiffRequest(repo_root=real_git_repo, base=base),
        )
        tm.that(ranged.success, truth=True)
        tm.that(ranged.value.base, eq=base)
        tm.that(ranged.value.text, has="+lane")
        tm.that(ranged.value.text, lacks="README.md")

    @staticmethod
    def test_git_diff_unknown_base_fails_with_the_native_error(
        real_git_repo: Path,
    ) -> None:
        """An unknown base is a failure carrying Git's own message."""
        missing = u.Infra.git_diff(
            m.Infra.GitDiffRequest(repo_root=real_git_repo, base="no-such-ref"),
        )
        tm.that(missing.failure, truth=True)
        tm.that(missing.error, has="no-such-ref")

    @staticmethod
    def test_git_diff_range_stat_summarizes_instead_of_patching(
        real_git_repo: Path,
    ) -> None:
        """stat=True with a base yields the native summary of the range."""
        base = u.Infra.git_repository_head(
            m.Infra.GitRepoRequest(repo_root=real_git_repo),
        ).value.oid
        (real_git_repo / "lane.txt").write_text("lane\n", encoding=c.DEFAULT_ENCODING)
        _ = u.Tests.git_run(real_git_repo, "add", "lane.txt")
        _ = u.Tests.git_run(real_git_repo, "commit", "-m", "lane")
        summary = u.Infra.git_diff(
            m.Infra.GitDiffRequest(repo_root=real_git_repo, base=base, stat=True),
        )
        tm.that(summary.success, truth=True)
        tm.that(summary.value.text, has="lane.txt")
        tm.that(summary.value.text, lacks="+lane")

    @staticmethod
    def test_git_diff_clean_checkout_is_empty(real_git_repo: Path) -> None:
        """A clean checkout succeeds with empty text and no untracked paths."""
        clean = u.Infra.git_diff(m.Infra.GitDiffRequest(repo_root=real_git_repo))
        tm.that(clean.success, truth=True)
        tm.that(clean.value.text, eq="")
        tm.that(clean.value.untracked, eq=())

    @staticmethod
    def test_git_diff_without_base_includes_staged_change(
        real_git_repo: Path,
    ) -> None:
        """A staged-only change appears in the no-base diff."""
        (real_git_repo / "README.md").write_text(
            "# Staged\n",
            encoding=c.DEFAULT_ENCODING,
        )
        _ = u.Tests.git_run(real_git_repo, "add", "README.md")
        staged = u.Infra.git_diff(m.Infra.GitDiffRequest(repo_root=real_git_repo))
        tm.that(staged.success, truth=True)
        tm.that(staged.value.text, has="+# Staged")

    @staticmethod
    def test_git_diff_text_keeps_trailing_newline(real_git_repo: Path) -> None:
        """The native text is returned verbatim, trailing newline included."""
        (real_git_repo / "README.md").write_text(
            "# Newline\n",
            encoding=c.DEFAULT_ENCODING,
        )
        patch = u.Infra.git_diff(m.Infra.GitDiffRequest(repo_root=real_git_repo))
        tm.that(patch.success, truth=True)
        tm.that(patch.value.text.endswith("\n"), truth=True)

    @staticmethod
    def test_git_diff_rejects_option_shaped_base(real_git_repo: Path) -> None:
        """A base starting with a dash never reaches git as an option."""
        with pytest.raises(ValidationError):
            m.Infra.GitDiffRequest(repo_root=real_git_repo, base="--output=/x")
