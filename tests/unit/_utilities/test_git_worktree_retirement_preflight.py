"""Read-only retirement preflight through the public Git owner.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from flext_infra import FlextInfraTestRunner
from tests import tm, u

pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraGitWorktreeRetirementPreflight:
    """Keep both dirty layers intact until every retirement guard has passed."""

    @staticmethod
    def test_preflight_preserves_dirty_layers_after_ignored_refusal(
        tmp_path: Path,
    ) -> None:
        repository = u.Tests.git_repository(tmp_path)
        exclude = repository / ".git" / "info" / "exclude"
        exclude.write_text(".env\n", encoding="utf-8")
        lane = u.Tests.git_linked_lane(tmp_path, repository, "private-lane")
        (lane / "README.md").write_bytes(b"staged\n")
        u.Tests.git_run(lane, "add", "README.md")
        (lane / "README.md").write_bytes(b"working\n")
        (lane / "untracked.txt").write_bytes(b"untracked\n")
        (lane / ".env").write_bytes(b"private\n")
        index_path = Path(u.Tests.git_capture(lane, "rev-parse", "--git-path", "index"))
        index = index_path.read_bytes()

        result = u.Infra.git_preflight_worktree_removal(
            repository, lane, allow_dirty_root=True
        )

        tm.fail(result, has="ignored files require preservation")
        tm.that(index_path.read_bytes(), eq=index)
        tm.that((lane / "README.md").read_bytes(), eq=b"working\n")
        tm.that((lane / "untracked.txt").read_bytes(), eq=b"untracked\n")
        tm.that((lane / ".env").read_bytes(), eq=b"private\n")
        tm.that(
            str(lane) in u.Tests.git_capture(repository, "worktree", "list"), truth=True
        )

    @staticmethod
    def test_preflight_accepts_regenerable_cache_without_discarding_dirty_state(
        tmp_path: Path,
    ) -> None:
        repository = u.Tests.git_repository(tmp_path)
        exclude = repository / ".git" / "info" / "exclude"
        exclude.write_text("cache/\n", encoding="utf-8")
        lane = u.Tests.git_linked_lane(tmp_path, repository, "cache-lane")
        cache = lane / "cache"
        cache.mkdir()
        (cache / "CACHEDIR.TAG").write_bytes(
            b"Signature: 8a477f597d28d172789f06886806bc55\n"
        )
        (cache / "index").write_bytes(b"derived\n")
        (lane / "README.md").write_bytes(b"staged\n")
        u.Tests.git_run(lane, "add", "README.md")
        (lane / "README.md").write_bytes(b"working\n")
        (lane / "untracked.txt").write_bytes(b"untracked\n")
        index_path = Path(u.Tests.git_capture(lane, "rev-parse", "--git-path", "index"))
        index = index_path.read_bytes()

        tm.fail(
            u.Infra.git_preflight_worktree_removal(repository, lane),
            has="dirty worktree",
        )
        receipts = tm.ok(
            u.Infra.git_preflight_worktree_removal(
                repository, lane, allow_dirty_root=True
            )
        )

        tm.that(len(receipts), eq=1)
        tm.that(receipts[0].regenerable_cache, eq=2)
        tm.that(receipts[0].preserved, eq=())
        tm.fail(
            u.Infra.git_remove_clean_worktree(repository, lane), has="dirty worktree"
        )
        tm.that(index_path.read_bytes(), eq=index)
        tm.that((lane / "README.md").read_bytes(), eq=b"working\n")
        tm.that((lane / "untracked.txt").read_bytes(), eq=b"untracked\n")
        tm.that((cache / "index").read_bytes(), eq=b"derived\n")
        tm.that(lane.is_dir(), truth=True)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("kind", "message"),
        [
            ("primary", "not a linked worktree"),
            ("locked", "locked worktree"),
            ("unregistered", "unregistered worktree"),
        ],
    )
    def test_preflight_refuses_unremovable_roots(
        tmp_path: Path, kind: str, message: str
    ) -> None:
        repository = u.Tests.git_repository(tmp_path)
        if kind == "primary":
            lane = repository
        elif kind == "locked":
            lane = u.Tests.git_linked_lane(tmp_path, repository, "locked-lane")
            u.Tests.git_run(repository, "worktree", "lock", str(lane))
        else:
            lane = tmp_path / "unregistered"
            lane.mkdir()
        (lane / "untracked.txt").write_bytes(b"preserved\n")

        result = u.Infra.git_preflight_worktree_removal(
            repository, lane, allow_dirty_root=True
        )

        tm.fail(result, has=message)
        tm.that((lane / "untracked.txt").read_bytes(), eq=b"preserved\n")

    @staticmethod
    def test_preflight_refuses_a_commit_without_a_surviving_ref(
        tmp_path: Path,
    ) -> None:
        repository = u.Tests.git_repository(tmp_path)
        lane = u.Tests.git_linked_lane(tmp_path, repository, "detached-lane")
        u.Tests.git_run(lane, "switch", "--detach")
        u.Tests.git_run(lane, "commit", "--allow-empty", "-m", "worktree-only commit")
        tip = u.Tests.git_capture(lane, "rev-parse", "HEAD")
        (lane / "README.md").write_bytes(b"working\n")

        result = u.Infra.git_preflight_worktree_removal(
            repository, lane, allow_dirty_root=True
        )

        tm.fail(result, has="commit requires a surviving ref")
        tm.that(u.Tests.git_capture(lane, "rev-parse", "HEAD"), eq=tip)
        tm.that((lane / "README.md").read_bytes(), eq=b"working\n")

    @staticmethod
    def test_preflight_reports_a_member_commit_absent_from_the_peer_store(
        git_submodule_lane: tuple[Path, Path],
    ) -> None:
        repository, lane = git_submodule_lane
        member = lane / "member"
        u.Tests.git_run(member, "config", "user.email", "fixture@example.invalid")
        u.Tests.git_run(member, "config", "user.name", "Fixture Owner")
        hidden = u.Tests.git_capture(
            member,
            "commit-tree",
            "HEAD^{tree}",
            "-p",
            "HEAD",
            "-m",
            "member commit only this lane store holds",
        )
        u.Tests.git_run(member, "update-ref", "refs/remotes/origin/hidden", hidden)

        result = u.Infra.git_preflight_worktree_removal(repository, lane)

        tm.fail(result, has="commit requires a surviving ref")
        tm.that(
            str(lane) in u.Tests.git_capture(repository, "worktree", "list"), truth=True
        )
