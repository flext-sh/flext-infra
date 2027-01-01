"""Retirement admission at the public checkpoint cleanup boundary.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from tests import FlextInfraTestRunner, c, m, p, tm, u

pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraGitStateRetirement:
    """Refuse retirement before changing any captured live layer."""

    @staticmethod
    def _capture(
        parent: Path, *, primary: bool = False
    ) -> tuple[
        p.Infra.GitWorktreeStateCheckpoint,
        Path,
        str,
        p.Infra.GitWorktreeCheckpointPublication,
    ]:
        repository = u.Tests.git_repository(parent)
        (repository / "README.md").write_bytes(b"baseline\n")
        (repository / "outside.txt").write_bytes(b"outside baseline\n")
        u.Tests.git_run(repository, "add", "README.md", "outside.txt")
        u.Tests.git_run(repository, "commit", "-m", "retirement baseline")
        (repository / ".git" / "info" / "exclude").write_text(
            ".env\nderived.bin\n", encoding="utf-8"
        )
        lane = u.Tests.git_linked_lane(parent, repository, "retirement-lane")
        source, destination = (repository, lane) if primary else (lane, repository)
        (source / "README.md").write_bytes(b"staged\n")
        (source / "added.txt").write_bytes(b"staged addition\n")
        u.Tests.git_run(source, "add", "README.md", "added.txt")
        (source / "README.md").write_bytes(b"working\n")
        (source / "untracked.txt").write_bytes(b"untracked\n")
        snapshot = tm.ok(
            u.Infra.git_snapshot_worktree_state(
                m.Infra.GitWorktreeStateRequest(
                    repo_root=source,
                    paths=(
                        Path("README.md"),
                        Path("added.txt"),
                        Path("untracked.txt"),
                    ),
                )
            )
        )
        checkpoint = tm.ok(
            u.Infra.git_checkpoint_worktree_state(
                snapshot, "refs/captures/test/retirement"
            )
        )
        tm.ok(u.Infra.git_apply_worktree_checkpoint(checkpoint, destination))
        u.Tests.git_run(destination, "add", "README.md", "added.txt", "untracked.txt")
        u.Tests.git_run(destination, "commit", "-m", "save retained source")
        saved = u.Tests.git_capture(destination, "rev-parse", "HEAD")
        u.Tests.configure_local_origin(repository, parent / "remote")
        publication = tm.ok(
            u.Infra.git_publish_worktree_checkpoint(checkpoint, c.Infra.GIT_ORIGIN)
        )
        return checkpoint, destination, saved, publication

    @staticmethod
    def _index(root: Path) -> bytes:
        path = root / u.Tests.git_capture(root, "rev-parse", "--git-path", "index")
        return path.read_bytes()

    @classmethod
    def _assert_preserved(
        cls, checkpoint: p.Infra.GitWorktreeStateCheckpoint, index: bytes
    ) -> None:
        source = checkpoint.snapshot.repo_root
        tm.that(cls._index(source), eq=index)
        tm.that(
            tm.ok(u.Infra.git_verify_worktree_state(checkpoint.snapshot, source)),
            eq=True,
        )
        tm.that(u.Tests.git_capture(source, "show", ":README.md"), eq="staged")
        tm.that((source / "README.md").read_bytes(), eq=b"working\n")
        tm.that((source / "added.txt").read_bytes(), eq=b"staged addition\n")
        tm.that((source / "untracked.txt").read_bytes(), eq=b"untracked\n")
        tm.that(
            u.Tests.git_capture(source, "rev-parse", "HEAD"),
            eq=checkpoint.snapshot.head,
        )

    def test_cleanup_rechecks_ignored_bytes_created_after_public_preflight(
        self, tmp_path: Path
    ) -> None:
        checkpoint, destination, saved, publication = self._capture(tmp_path)
        source = checkpoint.snapshot.repo_root
        retirement = m.Infra.GitWorktreeRetirementRequest(source_root=destination)
        index = self._index(source)
        marker = (source / ".git").read_bytes()
        registry = u.Tests.git_capture(destination, "worktree", "list", "--porcelain")
        metadata = u.Tests.git_capture(
            source, "show", "-s", "--format=%B", checkpoint.worktree_commit
        )

        with u.Infra.state_leases((source, destination)):
            tm.ok(
                u.Infra.git_preflight_worktree_removal(
                    destination, source, allow_dirty_root=True
                )
            )
            (source / ".env").write_bytes(b"dummy private bytes\n")
            refused = u.Infra.git_cleanup_worktree_state(
                checkpoint,
                destination,
                saved,
                publication=publication,
                retirement=retirement,
            )

        tm.fail(refused, has="ignored files require preservation")
        self._assert_preserved(checkpoint, index)
        tm.that((source / ".env").read_bytes(), eq=b"dummy private bytes\n")
        tm.that((source / ".git").read_bytes(), eq=marker)
        tm.that(
            u.Tests.git_capture(destination, "worktree", "list", "--porcelain"),
            eq=registry,
        )
        tm.that(
            u.Tests.git_capture(source, "rev-parse", checkpoint.checkpoint_ref),
            eq=checkpoint.worktree_commit,
        )
        tm.that(
            u.Tests.git_capture(
                source, "show", "-s", "--format=%B", checkpoint.worktree_commit
            ),
            eq=metadata,
        )
        tm.that(
            u.Tests.git_capture(
                source,
                "ls-remote",
                "--refs",
                publication.remote_name,
                checkpoint.checkpoint_ref,
            ),
            eq=f"{checkpoint.worktree_commit}\t{checkpoint.checkpoint_ref}",
        )

    @FlextInfraTestRunner.nodes.mark.parametrize(
        "layer", ["staged", "unstaged", "untracked"]
    )
    def test_cleanup_retirement_refuses_changes_outside_the_capture(
        self, tmp_path: Path, layer: str
    ) -> None:
        checkpoint, destination, saved, publication = self._capture(tmp_path)
        source = checkpoint.snapshot.repo_root
        tm.ok(
            u.Infra.git_preflight_worktree_removal(
                destination, source, allow_dirty_root=True
            )
        )
        path = source / ("new.txt" if layer == "untracked" else "outside.txt")
        path.write_bytes(b"concurrent outside work\n")
        if layer == "staged":
            u.Tests.git_run(source, "add", path.name)
        index = self._index(source)

        refused = u.Infra.git_cleanup_worktree_state(
            checkpoint,
            destination,
            saved,
            publication=publication,
            retirement=m.Infra.GitWorktreeRetirementRequest(source_root=destination),
        )

        tm.fail(refused, has="dirty worktree")
        self._assert_preserved(checkpoint, index)
        tm.that(path.read_bytes(), eq=b"concurrent outside work\n")

    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("kind", "message"),
        [
            ("primary", "not a linked worktree"),
            ("locked", "locked worktree"),
            ("unregistered", "unregistered worktree"),
        ],
    )
    def test_cleanup_retirement_rechecks_registration_before_effects(
        self, tmp_path: Path, kind: str, message: str
    ) -> None:
        checkpoint, destination, saved, publication = self._capture(
            tmp_path, primary=kind == "primary"
        )
        source = checkpoint.snapshot.repo_root
        registry_root = destination
        if kind == "locked":
            tm.ok(
                u.Infra.git_preflight_worktree_removal(
                    destination, source, allow_dirty_root=True
                )
            )
            u.Tests.git_run(destination, "worktree", "lock", str(source))
        elif kind == "unregistered":
            registry_root = u.Tests.git_repository(tmp_path, "foreign")
        index = self._index(source)
        registry = u.Tests.git_capture(destination, "worktree", "list", "--porcelain")

        refused = u.Infra.git_cleanup_worktree_state(
            checkpoint,
            destination,
            saved,
            publication=publication,
            retirement=m.Infra.GitWorktreeRetirementRequest(source_root=registry_root),
        )

        tm.fail(refused, has=message)
        self._assert_preserved(checkpoint, index)
        tm.that(
            u.Tests.git_capture(destination, "worktree", "list", "--porcelain"),
            eq=registry,
        )

    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("location", "message"),
        [
            ("local", "checkpoint reference does not point at the recorded commit"),
            ("remote", "remote no longer advertises the retained checkpoint"),
        ],
    )
    def test_cleanup_retirement_keeps_checkpoint_oid_preconditions(
        self, tmp_path: Path, location: str, message: str
    ) -> None:
        checkpoint, destination, saved, publication = self._capture(tmp_path)
        source = checkpoint.snapshot.repo_root
        reference_root = source if location == "local" else Path(publication.remote_url)
        u.Tests.git_run(
            reference_root,
            "update-ref",
            checkpoint.checkpoint_ref,
            checkpoint.snapshot.head,
            checkpoint.worktree_commit,
        )
        index = self._index(source)

        refused = u.Infra.git_cleanup_worktree_state(
            checkpoint,
            destination,
            saved,
            publication=publication,
            retirement=m.Infra.GitWorktreeRetirementRequest(source_root=destination),
        )

        tm.fail(refused, has=message)
        self._assert_preserved(checkpoint, index)
        tm.that(
            u.Tests.git_capture(reference_root, "rev-parse", checkpoint.checkpoint_ref),
            eq=checkpoint.snapshot.head,
        )

    @staticmethod
    def _derived_path(path: str) -> bool:
        return path == "derived.bin"

    @FlextInfraTestRunner.nodes.mark.parametrize(
        "preservation", ["declared", "retained", "archived"]
    )
    def test_cleanup_consumes_the_same_policy_as_final_removal(
        self, tmp_path: Path, preservation: str
    ) -> None:
        checkpoint, destination, saved, publication = self._capture(tmp_path)
        source = checkpoint.snapshot.repo_root
        (source / "derived.bin").write_bytes(b"derived fixture\n")
        archive = tmp_path / "archive"
        archive.mkdir()
        if preservation != "declared":
            peer = destination if preservation == "retained" else archive
            (peer / "derived.bin").write_bytes(b"derived fixture\n")
        retirement = m.Infra.GitWorktreeRetirementRequest(
            source_root=destination,
            accept_retained_ignored=(archive,)
            if preservation == "archived"
            else preservation == "retained",
            declared_ignored=self._derived_path if preservation == "declared" else None,
        )

        tm.ok(
            u.Infra.git_cleanup_worktree_state(
                checkpoint,
                destination,
                saved,
                publication=publication,
                retirement=retirement,
            )
        )
        tm.that(u.Tests.git_capture(source, "status", "--porcelain"), eq="")
        tm.ok(
            u.Infra.git_remove_clean_worktree(
                destination,
                source,
                accept_retained_ignored=retirement.accept_retained_ignored,
                declared_ignored=retirement.declared_ignored,
            )
        )

        tm.that(source.exists(), eq=False)
        tm.that(
            u.Tests.git_capture(destination, "rev-parse", checkpoint.checkpoint_ref),
            eq=checkpoint.worktree_commit,
        )
        tm.that(
            u.Tests.git_capture(
                destination, "show", f"{checkpoint.index_commit}:README.md"
            ),
            eq="staged",
        )
        if preservation == "retained":
            tm.that((destination / "derived.bin").read_bytes(), eq=b"derived fixture\n")

    def test_scoped_capture_cleanup_still_accepts_a_primary_with_private_bytes(
        self, tmp_path: Path
    ) -> None:
        checkpoint, destination, saved, publication = self._capture(
            tmp_path, primary=True
        )
        source = checkpoint.snapshot.repo_root
        (source / ".env").write_bytes(b"dummy private bytes\n")

        tm.ok(
            u.Infra.git_cleanup_worktree_state(
                checkpoint, destination, saved, publication=publication
            )
        )

        tm.that((source / "README.md").read_bytes(), eq=b"baseline\n")
        tm.that((source / ".env").read_bytes(), eq=b"dummy private bytes\n")
        tm.that((source / "added.txt").exists(), eq=False)
        tm.that((source / "untracked.txt").exists(), eq=False)
