"""Recover exact remote checkpoints through the native Git owner.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import shlex
from pathlib import Path

import flext_infra
from tests import m, p, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraGitFetchWorktreeCheckpoint:
    """Authenticate remote state before creating any local checkpoint reference."""

    @staticmethod
    def _published_checkpoint(
        parent: Path,
    ) -> tuple[
        p.Infra.GitWorktreeStateCheckpoint,
        p.Infra.GitWorktreeCheckpointPublication,
    ]:
        source = u.Tests.git_repository(parent)
        (source / "README.md").write_bytes(b"staged\n")
        u.Tests.git_run(source, "add", "README.md")
        (source / "README.md").write_bytes(b"working\x00\xff")
        snapshot = tm.ok(
            u.Infra.git_snapshot_worktree_state(
                m.Infra.GitWorktreeStateRequest(
                    repo_root=source, paths=(Path("README.md"),)
                )
            )
        )
        checkpoint = tm.ok(
            u.Infra.git_checkpoint_worktree_state(snapshot, "refs/captures/recovery")
        )
        remote = parent / "remote.git"
        u.Tests.git_run(source, "init", "--bare", str(remote))
        u.Tests.git_run(source, "remote", "add", "checkpoint-remote", str(remote))
        publication = tm.ok(
            u.Infra.git_publish_worktree_checkpoint(checkpoint, "checkpoint-remote")
        )
        u.Tests.git_run(
            source,
            "update-ref",
            "-d",
            checkpoint.checkpoint_ref,
            checkpoint.worktree_commit,
        )
        return checkpoint, publication

    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "discard_objects", [False, True]
    )
    def test_fetch_retains_the_original_oid_without_touching_dirty_layers(
        self, tmp_path: Path, *, discard_objects: bool
    ) -> None:
        checkpoint, publication = self._published_checkpoint(tmp_path)
        source = checkpoint.snapshot.repo_root
        if discard_objects:
            u.Tests.git_run(source, "reflog", "expire", "--expire=now", "--all")
            u.Tests.git_run(source, "gc", "--prune=now")
        index_path = Path(
            u.Tests.git_capture(source, "rev-parse", "--git-path", "index")
        )
        if not index_path.is_absolute():
            index_path = source / index_path
        index = index_path.read_bytes()

        refs = u.Tests.git_capture(source, "show-ref")
        observed = tm.ok(
            u.Infra.git_read_worktree_checkpoint_publication(
                source, checkpoint.checkpoint_ref, publication.remote_name
            )
        )
        tm.that(observed, eq=publication)
        tm.that(u.Tests.git_capture(source, "show-ref"), eq=refs)
        tm.that(index_path.read_bytes(), eq=index)
        tm.that((source / "README.md").read_bytes(), eq=b"working\x00\xff")

        recovered = tm.ok(
            u.Infra.git_fetch_worktree_checkpoint(checkpoint.snapshot, observed)
        )

        tm.that(recovered, eq=checkpoint)
        tm.that(
            u.Tests.git_capture(source, "rev-parse", checkpoint.checkpoint_ref),
            eq=checkpoint.worktree_commit,
        )
        tm.that(index_path.read_bytes(), eq=index)
        tm.that((source / "README.md").read_bytes(), eq=b"working\x00\xff")
        tm.ok(
            u.Infra.git_verify_worktree_checkpoint_publication(recovered, publication)
        )

    def test_an_equivalent_remote_spelling_keeps_the_checkpoint(
        self, tmp_path: Path
    ) -> None:
        """The endpoint identity, not its spelling, is the publication contract."""
        checkpoint, publication = self._published_checkpoint(tmp_path)
        recovered = tm.ok(
            u.Infra.git_fetch_worktree_checkpoint(checkpoint.snapshot, publication)
        )
        aliased = m.Infra.GitWorktreeCheckpointPublication(
            remote_name=publication.remote_name,
            remote_url=f"file://{publication.remote_url}",
            checkpoint_ref=publication.checkpoint_ref,
            checkpoint_oid=publication.checkpoint_oid,
        )
        tm.ok(u.Infra.git_verify_worktree_checkpoint_publication(recovered, aliased))

    def test_a_different_remote_still_refuses_the_checkpoint(
        self, tmp_path: Path
    ) -> None:
        """An endpoint of another repository is a changed endpoint."""
        checkpoint, publication = self._published_checkpoint(tmp_path)
        recovered = tm.ok(
            u.Infra.git_fetch_worktree_checkpoint(checkpoint.snapshot, publication)
        )
        other = m.Infra.GitWorktreeCheckpointPublication(
            remote_name=publication.remote_name,
            remote_url=f"{publication.remote_url}-other",
            checkpoint_ref=publication.checkpoint_ref,
            checkpoint_oid=publication.checkpoint_oid,
        )
        tm.fail(
            u.Infra.git_verify_worktree_checkpoint_publication(recovered, other),
            has="checkpoint remote endpoint changed",
        )

    def test_remote_movement_during_fetch_returns_a_typed_refusal(
        self, tmp_path: Path
    ) -> None:
        """A real transport changing its ref cannot leak a missing-object exception."""
        checkpoint, publication = self._published_checkpoint(tmp_path)
        source = checkpoint.snapshot.repo_root
        u.Tests.git_run(source, "reflog", "expire", "--expire=now", "--all")
        u.Tests.git_run(source, "gc", "--prune=now")
        counter = tmp_path / "connections"
        counter.write_text("0\n", encoding="utf-8")
        upload = tmp_path / "upload-checkpoint"
        upload.write_text(
            "#!/bin/sh\nset -eu\n"
            f"counter={shlex.quote(str(counter))}\n"
            f"remote={shlex.quote(publication.remote_url)}\n"
            f"reference={shlex.quote(publication.checkpoint_ref)}\n"
            f"head={shlex.quote(checkpoint.snapshot.head)}\n"
            'count=$(cat "$counter")\n'
            "count=$((count + 1))\n"
            'printf "%s\\n" "$count" > "$counter"\n'
            'if [ "$count" -eq 2 ]; then\n'
            '  git --git-dir="$remote" update-ref "$reference" "$head"\n'
            "fi\n"
            'exec git upload-pack "$@"\n',
            encoding="utf-8",
        )
        upload.chmod(0o755)
        u.Tests.git_run(
            source,
            "config",
            "remote.checkpoint-remote.uploadpack",
            shlex.quote(str(upload)),
        )
        refs = u.Tests.git_capture(source, "show-ref")
        index_path = Path(
            u.Tests.git_capture(source, "rev-parse", "--git-path", "index")
        )
        if not index_path.is_absolute():
            index_path = source / index_path
        index = index_path.read_bytes()

        result = u.Infra.git_fetch_worktree_checkpoint(checkpoint.snapshot, publication)

        tm.fail(result, has="rev-parse")
        tm.that(counter.read_text(encoding="utf-8"), eq="2\n")
        tm.that(u.Tests.git_capture(source, "show-ref"), eq=refs)
        tm.that(index_path.read_bytes(), eq=index)
        tm.that((source / "README.md").read_bytes(), eq=b"working\x00\xff")

    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("conflict", "message"),
        [
            ("remote_head", "incompatible parent topology"),
            ("local_ref", "local checkpoint reference belongs"),
            ("source_change", "source changed since the capture"),
            ("branch_ref", "dedicated non-branch Git reference"),
        ],
    )
    def test_fetch_refuses_unproven_state_without_creating_or_overwriting_refs(
        self, tmp_path: Path, conflict: str, message: str
    ) -> None:
        checkpoint, publication = self._published_checkpoint(tmp_path)
        source = checkpoint.snapshot.repo_root
        if conflict == "remote_head":
            u.Tests.git_run(
                Path(publication.remote_url),
                "update-ref",
                checkpoint.checkpoint_ref,
                checkpoint.snapshot.head,
            )
            u.Tests.git_run(
                source,
                "config",
                "remote.checkpoint-remote.fetch",
                "+refs/captures/*:refs/captures/*",
            )
            publication = m.Infra.GitWorktreeCheckpointPublication(
                remote_name=publication.remote_name,
                remote_url=publication.remote_url,
                checkpoint_ref=publication.checkpoint_ref,
                checkpoint_oid=checkpoint.snapshot.head,
            )
        elif conflict == "local_ref":
            u.Tests.git_run(
                source,
                "update-ref",
                checkpoint.checkpoint_ref,
                checkpoint.snapshot.head,
            )
        elif conflict == "source_change":
            (source / "README.md").write_bytes(b"newer\n")
        else:
            publication = m.Infra.GitWorktreeCheckpointPublication(
                remote_name=publication.remote_name,
                remote_url=publication.remote_url,
                checkpoint_ref="refs/heads/forbidden",
                checkpoint_oid=publication.checkpoint_oid,
            )
        refs = u.Tests.git_capture(source, "show-ref")
        index_path = Path(
            u.Tests.git_capture(source, "rev-parse", "--git-path", "index")
        )
        if not index_path.is_absolute():
            index_path = source / index_path
        index = index_path.read_bytes()
        working = (source / "README.md").read_bytes()

        result = u.Infra.git_fetch_worktree_checkpoint(checkpoint.snapshot, publication)

        tm.fail(result, has=message)
        tm.that(u.Tests.git_capture(source, "show-ref"), eq=refs)
        tm.that(index_path.read_bytes(), eq=index)
        tm.that((source / "README.md").read_bytes(), eq=working)

    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("conflict", "message"),
        [
            ("absent", "exactly one checkpoint"),
            ("branch_ref", "dedicated non-branch Git reference"),
            ("credentials", "must not embed credentials"),
            ("push_endpoint", "one identical fetch and push endpoint"),
        ],
    )
    def test_read_refuses_unproven_publications_without_changing_local_state(
        self, tmp_path: Path, conflict: str, message: str
    ) -> None:
        """Remote identity failures preserve every local layer and reference."""
        checkpoint, publication = self._published_checkpoint(tmp_path)
        source = checkpoint.snapshot.repo_root
        reference = checkpoint.checkpoint_ref
        if conflict == "absent":
            u.Tests.git_run(Path(publication.remote_url), "update-ref", "-d", reference)
        elif conflict == "branch_ref":
            reference = "refs/heads/forbidden"
        elif conflict == "credentials":
            u.Tests.git_run(
                source,
                "remote",
                "set-url",
                publication.remote_name,
                "https://fixture:placeholder@example.invalid/fixture.git",
            )
        else:
            u.Tests.git_run(
                source,
                "remote",
                "set-url",
                "--push",
                publication.remote_name,
                str(tmp_path / "different.git"),
            )
        refs = u.Tests.git_capture(source, "show-ref")
        index_path = Path(
            u.Tests.git_capture(source, "rev-parse", "--git-path", "index")
        )
        if not index_path.is_absolute():
            index_path = source / index_path
        index = index_path.read_bytes()

        result = u.Infra.git_read_worktree_checkpoint_publication(
            source, reference, publication.remote_name
        )

        tm.fail(result, has=message)
        tm.that(u.Tests.git_capture(source, "show-ref"), eq=refs)
        tm.that(index_path.read_bytes(), eq=index)
        tm.that((source / "README.md").read_bytes(), eq=b"working\x00\xff")
