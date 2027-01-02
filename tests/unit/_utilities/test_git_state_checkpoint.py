"""Durable WIP capture through public Git boundaries and real repositories.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from tests import FlextInfraTestRunner, c, m, p, tm, u

pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraGitStateCheckpoint:
    """Checkpoints retain original staging while saved candidates evolve."""

    @staticmethod
    def _publish(
        parent: Path,
        checkpoint: p.Infra.GitWorktreeStateCheckpoint,
    ) -> p.Infra.GitWorktreeCheckpointPublication:
        source = checkpoint.snapshot.repo_root
        remote = parent / "checkpoint-remote.git"
        u.Tests.git_run(source, "init", "--bare", str(remote))
        u.Tests.git_run(source, "remote", "add", "checkpoint-remote", str(remote))
        return tm.ok(
            u.Infra.git_publish_worktree_checkpoint(checkpoint, "checkpoint-remote"),
        )

    @staticmethod
    def _blob_text(root: Path, revision: str) -> str:
        execution = tm.ok(
            u.Cli.run(
                ["git", "show", revision], m.Cli.RunRequest(check=False, cwd=root)
            )
        )
        tm.ok(u.Cli.process_succeeded(execution.outcome))
        return execution.stdout

    @staticmethod
    def _capture(parent: Path) -> p.Infra.GitWorktreeStateCheckpoint:
        source = u.Tests.git_repository(parent)
        tracked = source / "README.md"
        tracked.write_text("baseline\n", encoding="utf-8")
        u.Tests.git_run(source, "add", "README.md")
        u.Tests.git_run(source, "commit", "-m", "tracked checkpoint baseline")
        tracked.write_bytes(b"staged\n")
        u.Tests.git_run(source, "add", "README.md")
        tracked.write_bytes(b"working\x00\xff")
        tracked.chmod(0o600)
        (source / "added.txt").write_text("staged addition\n", encoding="utf-8")
        u.Tests.git_run(source, "add", "added.txt")
        (source / "untracked").symlink_to("README.md")
        snapshot = tm.ok(
            u.Infra.git_snapshot_worktree_state(
                m.Infra.GitWorktreeStateRequest(
                    repo_root=source,
                    paths=(Path("README.md"), Path("added.txt"), Path("untracked")),
                ),
            ),
        )
        return tm.ok(
            u.Infra.git_checkpoint_worktree_state(
                snapshot,
                "refs/captures/test/original",
            ),
        )

    @staticmethod
    def _lane(
        parent: Path,
        checkpoint: p.Infra.GitWorktreeStateCheckpoint,
    ) -> Path:
        lane = parent / "lane"
        u.Tests.git_run(
            checkpoint.snapshot.repo_root,
            "worktree",
            "add",
            "--detach",
            str(lane),
        )
        return lane

    def test_capture_reapply_save_cleanup_and_gc(self, tmp_path: Path) -> None:
        checkpoint = self._capture(tmp_path)
        source = checkpoint.snapshot.repo_root
        lane = self._lane(tmp_path, checkpoint)
        (lane / "README.md").chmod(0o640)
        tm.that(
            tm.ok(u.Infra.git_verify_worktree_state(checkpoint.snapshot, lane)),
            eq=False,
        )
        tm.ok(u.Infra.git_apply_worktree_checkpoint(checkpoint, lane))
        tm.that((lane / "README.md").stat().st_mode & 0o777, eq=0o600)
        tm.ok(u.Infra.git_apply_worktree_checkpoint(checkpoint, lane))
        tm.that(
            tm.ok(u.Infra.git_verify_worktree_state(checkpoint.snapshot, lane)),
            eq=True,
        )
        (lane / "README.md").write_text(
            "intentionally evolved candidate\n",
            encoding="utf-8",
        )
        u.Tests.git_run(lane, "add", "README.md", "added.txt", "untracked")
        u.Tests.git_run(lane, "commit", "-m", "save evolved candidate")
        saved = u.Tests.git_capture(lane, "rev-parse", "HEAD").strip()

        publication = self._publish(tmp_path, checkpoint)
        tm.ok(
            u.Infra.git_cleanup_worktree_state(
                checkpoint,
                lane,
                saved,
                publication=publication,
            ),
        )
        tm.ok(
            u.Infra.git_cleanup_worktree_state(
                checkpoint,
                lane,
                saved,
                publication=publication,
            ),
        )
        tm.that(u.Tests.git_capture(source, "status", "--porcelain=v1"), eq="")
        tm.that((source / "README.md").stat().st_mode & 0o777, eq=0o600)
        u.Tests.git_run(source, "reflog", "expire", "--expire=now", "--all")
        u.Tests.git_run(source, "gc", "--prune=now")
        tm.that(
            self._blob_text(source, f"{checkpoint.index_commit}:README.md"),
            eq="staged\n",
        )
        tm.ok(u.Infra.git_verify_worktree_checkpoint_commit(checkpoint, lane, saved))

    def test_checkpoint_rejects_source_change_and_ref_reuse(
        self,
        tmp_path: Path,
    ) -> None:
        checkpoint = self._capture(tmp_path)
        tm.that(
            tm.ok(
                u.Infra.git_checkpoint_worktree_state(
                    checkpoint.snapshot,
                    checkpoint.checkpoint_ref,
                ),
            ),
            eq=checkpoint,
        )
        source = checkpoint.snapshot.repo_root
        (source / "README.md").write_text("new concurrent change\n", encoding="utf-8")

        changed = u.Infra.git_checkpoint_worktree_state(
            checkpoint.snapshot,
            "refs/captures/test/changed",
        )

        tm.ok(changed.failure)
        snapshot = tm.ok(
            u.Infra.git_snapshot_worktree_state(
                m.Infra.GitWorktreeStateRequest(
                    repo_root=source,
                    paths=checkpoint.snapshot.paths,
                ),
            ),
        )
        conflict = u.Infra.git_checkpoint_worktree_state(
            snapshot,
            checkpoint.checkpoint_ref,
        )
        tm.ok(conflict.failure)
        tm.that(
            u.Tests.git_capture(
                source,
                "rev-parse",
                checkpoint.checkpoint_ref,
            ).strip(),
            eq=checkpoint.worktree_commit,
        )

    def test_cleanup_rejects_concurrent_source_changes_before_effects(
        self,
        tmp_path: Path,
    ) -> None:
        checkpoint = self._capture(tmp_path)
        source = checkpoint.snapshot.repo_root
        lane = self._lane(tmp_path, checkpoint)
        tm.ok(u.Infra.git_apply_worktree_checkpoint(checkpoint, lane))
        u.Tests.git_run(lane, "add", "README.md", "added.txt", "untracked")
        u.Tests.git_run(lane, "commit", "-m", "saved")
        saved = u.Tests.git_capture(lane, "rev-parse", "HEAD").strip()
        (source / "README.md").write_text("new concurrent change\n", encoding="utf-8")
        before = u.Tests.git_capture(source, "status", "--porcelain=v1")

        publication = self._publish(tmp_path, checkpoint)
        result = u.Infra.git_cleanup_worktree_state(
            checkpoint,
            lane,
            saved,
            publication=publication,
        )

        tm.ok(result.failure)
        tm.that(u.Tests.git_capture(source, "status", "--porcelain=v1"), eq=before)
        tm.that((source / "README.md").read_text(), eq="new concurrent change\n")
        tm.ok((source / "added.txt").exists())

    def test_checkpoint_binds_the_local_receipt_without_publishing_it(
        self, tmp_path: Path
    ) -> None:
        checkpoint = self._capture(tmp_path)
        snapshot = checkpoint.snapshot
        message = u.Tests.git_capture(
            snapshot.repo_root, "show", "-s", "--format=%B", checkpoint.worktree_commit
        ).strip()
        tm.that(message, lacks=str(snapshot.repo_root))
        tm.that(message, lacks=str(snapshot.common_dir))
        digest = u.Cli.sha256_content(snapshot.model_dump_json())
        tm.that(c.Infra.GIT_CHECKPOINT_PUBLIC_FORMAT, eq="FLEXT checkpoint v1 sha256:")
        tm.that(message, eq=f"{c.Infra.GIT_CHECKPOINT_PUBLIC_FORMAT}{digest}")
        sibling = self._lane(tmp_path, checkpoint)
        receipt = m.Infra.GitWorktreeStateCheckpoint.model_validate(checkpoint)
        moved = receipt.snapshot.model_copy(update={"repo_root": sibling})
        other = receipt.model_copy(update={"snapshot": moved})
        tm.fail(
            u.Infra.git_publish_worktree_checkpoint(other, "archive"),
            has="metadata does not match",
        )

    def _historical_checkpoint(
        self,
        tmp_path: Path,
        *,
        version: str = "complete",
        capture: p.Infra.GitWorktreeStateCheckpoint | None = None,
    ) -> p.Infra.GitWorktreeStateCheckpoint:
        checkpoint = capture or self._capture(tmp_path)
        snapshot = checkpoint.snapshot
        source = snapshot.repo_root
        message = tmp_path / "receipt.json"
        excluded = {"base", "branch"} if version == "pre-branch" else {"base"}
        payload = snapshot.model_dump_json(
            exclude=None if version == "complete" else excluded
        )
        if version == "escaped":
            payload = " \n" + payload.replace('"repo_root":', '"repo\\u005froot":\n')
        message.write_text(payload, encoding="utf-8")
        inline = version in {"pre-branch", "pre-base-m"}
        args = ("-m", payload) if inline else ("-F", str(message))
        reference = "refs/captures/test/historical"
        oid = u.Tests.git_capture(
            source,
            "commit-tree",
            f"{checkpoint.worktree_commit}^{{tree}}",
            "-p",
            snapshot.head,
            "-p",
            checkpoint.index_commit,
            *args,
        ).strip()
        u.Tests.git_run(source, "update-ref", reference, oid)
        return m.Infra.GitWorktreeStateCheckpoint(
            snapshot=m.Infra.GitWorktreeStateSnapshot.model_validate(snapshot),
            checkpoint_ref=reference,
            index_commit=checkpoint.index_commit,
            worktree_commit=oid,
        )

    @staticmethod
    def _verify_private_recovery(
        tmp_path: Path, legacy: p.Infra.GitWorktreeStateCheckpoint
    ) -> None:
        snapshot = legacy.snapshot
        source = snapshot.repo_root
        reference = legacy.checkpoint_ref
        oid = legacy.worktree_commit
        remote = tmp_path / "historical.git"
        u.Tests.git_run(source, "init", "--bare", str(remote))
        u.Tests.git_run(source, "remote", "add", "archive", str(remote))
        refused = u.Infra.git_publish_worktree_checkpoint(legacy, "archive")
        tm.fail(refused, has="legacy checkpoint")
        tm.that(refused.error or "", lacks=str(source))
        tm.that(u.Tests.git_capture(remote, "for-each-ref").strip(), eq="")

        # Reproduce an archive retained before the message format changed.
        u.Tests.git_run(remote, "fetch", str(source), f"{reference}:{reference}")
        publication = tm.ok(
            u.Infra.git_read_worktree_checkpoint_publication(
                source, reference, "archive"
            )
        )
        u.Tests.git_run(source, "update-ref", "-d", reference, oid)
        tm.that(
            tm.ok(u.Infra.git_fetch_worktree_checkpoint(snapshot, publication)),
            eq=legacy,
        )
        tm.ok(u.Infra.git_create_checkpoint_branch(legacy, publication, "recover"))
        tm.fail(
            u.Infra.git_publish_checkpoint_branch(legacy, publication, "recover"),
            has="legacy checkpoint",
        )
        tm.that(
            u.Tests.git_capture(remote, "for-each-ref", "refs/heads").strip(), eq=""
        )

    @FlextInfraTestRunner.nodes.mark.parametrize(
        "version", ["complete", "pre-base", "pre-base-m", "escaped"]
    )
    def test_legacy_checkpoint_remains_recoverable_but_cannot_be_exported(
        self, tmp_path: Path, version: str
    ) -> None:
        legacy = self._historical_checkpoint(tmp_path, version=version)
        recovered = u.Infra.git_checkpoint_worktree_state(
            legacy.snapshot, legacy.checkpoint_ref
        )
        tm.that(tm.ok(recovered), eq=legacy)
        self._verify_private_recovery(tmp_path, legacy)

    def test_reissued_legacy_checkpoint_publishes_the_same_capture(
        self, tmp_path: Path
    ) -> None:
        """A capture taken before the public message keeps its work publishable.

        Why (aihub-lqn84): every lane opened before the format changed holds a
        legacy capture, so its first save could not publish anything.
        """
        legacy = self._historical_checkpoint(tmp_path)
        source = legacy.snapshot.repo_root
        (source / "README.md").write_text("later work\n", encoding="utf-8")

        public = tm.ok(u.Infra.git_reissue_worktree_checkpoint(legacy))

        def layers(oid: str) -> str:
            return u.Tests.git_capture(source, "show", "-s", "--format=%T %P", oid)

        tm.that(layers(public.worktree_commit), eq=layers(legacy.worktree_commit))
        tm.that(public.snapshot, eq=legacy.snapshot)
        tm.that(public.checkpoint_ref != legacy.checkpoint_ref, eq=True)
        retained = u.Tests.git_capture(source, "rev-parse", legacy.checkpoint_ref)
        tm.that(retained.strip(), eq=legacy.worktree_commit)
        for again in (legacy, public):
            tm.that(tm.ok(u.Infra.git_reissue_worktree_checkpoint(again)), eq=public)
        publication = self._publish(tmp_path, public)
        tm.that(publication.checkpoint_oid, eq=public.worktree_commit)

    @FlextInfraTestRunner.nodes.mark.parametrize("ancestry", ["public", "private"])
    def test_reissued_empty_capture_still_answers_for_its_ancestry(
        self, tmp_path: Path, ancestry: str
    ) -> None:
        """A lane opened without changes holds a legacy capture with no paths."""
        earlier = self._historical_checkpoint(tmp_path)
        source = earlier.snapshot.repo_root
        if ancestry == "private":
            u.Tests.git_run(source, "update-ref", "HEAD", earlier.worktree_commit)
        snapshot = tm.ok(
            u.Infra.git_snapshot_worktree_state(
                m.Infra.GitWorktreeStateRequest(repo_root=source, paths=())
            )
        )
        empty = tm.ok(
            u.Infra.git_checkpoint_worktree_state(snapshot, "refs/captures/test/empty")
        )
        legacy = self._historical_checkpoint(tmp_path, capture=empty)
        reissued = tm.ok(u.Infra.git_reissue_worktree_checkpoint(legacy))
        tm.that(reissued.worktree_commit != legacy.worktree_commit, eq=True)
        if ancestry == "public":
            publication = self._publish(tmp_path, reissued)
            tm.that(publication.checkpoint_oid, eq=reissued.worktree_commit)
            return
        remote = tmp_path / "empty.git"
        u.Tests.git_run(source, "init", "--bare", str(remote))
        u.Tests.git_run(source, "remote", "add", "archive", str(remote))
        tm.fail(
            u.Infra.git_publish_worktree_checkpoint(reissued, "archive"),
            has="legacy checkpoint",
        )

    def test_legacy_snapshot_requires_an_explicit_branch(self, tmp_path: Path) -> None:
        legacy = self._historical_checkpoint(tmp_path, version="pre-branch")
        for result in (
            u.Infra.git_checkpoint_worktree_state(
                legacy.snapshot, legacy.checkpoint_ref
            ),
            u.Infra.git_publish_worktree_checkpoint(legacy, "archive"),
        ):
            tm.fail(result, has="metadata does not match")
            tm.that(result.error or "", lacks=str(legacy.snapshot.repo_root))

    @staticmethod
    def test_history_requires_full_sha256_commit_ids(tmp_path: Path) -> None:
        root = tmp_path / "sha256"
        u.Tests.git_run(tmp_path, "init", "--object-format=sha256", str(root))
        u.Tests.git_run(
            root,
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.org",
            "commit",
            "--allow-empty",
            "-m",
            "initial",
        )
        oid = u.Tests.git_capture(root, "rev-parse", "HEAD").strip()
        tm.that(len(oid), eq=64)
        tm.ok(u.Infra.git_verify_checkpoint_history(root, oid))
        tm.fail(u.Infra.git_verify_checkpoint_history(root, oid[:40]))

    def test_public_history_checks_borrowed_objects(self, tmp_path: Path) -> None:
        legacy = self._historical_checkpoint(tmp_path, version="escaped")
        source = legacy.snapshot.repo_root
        remote = tmp_path / "publisher"
        u.Tests.git_run(source, "init", str(remote))
        objects = legacy.snapshot.common_dir / "objects"
        verify = u.Infra.git_verify_checkpoint_history
        tm.fail(verify(remote, "HEAD", borrowed=objects))
        tm.fail(verify(remote, legacy.snapshot.head))
        tm.ok(verify(remote, legacy.snapshot.head, borrowed=objects))
        linked = tmp_path / 'données:"a\\b"'
        linked.symlink_to(objects, target_is_directory=True)
        tm.that(
            u.Infra.git_alternate_object_directory(Path('données:"a\\b"')),
            eq=r'"données:\"a\\b\""',
        )
        tm.ok(verify(remote, legacy.snapshot.head, borrowed=linked))
        tm.fail(
            verify(remote, legacy.worktree_commit, borrowed=objects),
            has="legacy checkpoint",
        )

    @FlextInfraTestRunner.nodes.mark.parametrize(
        "via", ["retained", "indirect", "head", "index"]
    )
    def test_publish_refuses_private_ancestry(self, tmp_path: Path, via: str) -> None:
        version = "escaped" if via == "indirect" else "complete"
        legacy = self._historical_checkpoint(tmp_path, version=version)
        source = legacy.snapshot.repo_root
        parent = legacy.worktree_commit
        if via == "indirect":
            parent = u.Tests.git_capture(
                source, "commit-tree", f"{parent}^{{tree}}", "-p", parent, "-m", "child"
            ).strip()
        if via == "head":
            u.Tests.git_run(source, "update-ref", "HEAD", parent, legacy.snapshot.head)
        retained = (parent,) if via in {"retained", "indirect"} else ()
        snapshot = tm.ok(
            u.Infra.git_snapshot_worktree_state(
                m.Infra.GitWorktreeStateRequest(
                    repo_root=source,
                    paths=(),
                    retained_commits=retained,
                )
            )
        )
        reference = "refs/captures/test/current"
        current = tm.ok(u.Infra.git_checkpoint_worktree_state(snapshot, reference))
        if via == "index":
            message = tmp_path / "digest"
            digest = u.Cli.sha256_content(snapshot.model_dump_json())
            message.write_text(f"FLEXT checkpoint v1 sha256:{digest}", encoding="utf-8")
            oid = u.Tests.git_capture(
                source,
                "commit-tree",
                f"{current.worktree_commit}^{{tree}}",
                "-p",
                snapshot.head,
                "-p",
                parent,
                "-F",
                str(message),
            ).strip()
            u.Tests.git_run(
                source, "update-ref", reference, oid, current.worktree_commit
            )
            current = tm.ok(u.Infra.git_checkpoint_worktree_state(snapshot, reference))
        self._verify_private_recovery(tmp_path, current)

    @FlextInfraTestRunner.nodes.mark.parametrize(
        "case",
        [
            "integrated",
            "unseen-tip",
            "integrated-legacy-tip",
            "side-branch",
            "detached",
            "newer",
            "unreadable",
            "split-endpoint",
        ],
    )
    def test_publish_judges_private_ancestry_by_the_remote_default_branch(
        self, tmp_path: Path, case: str
    ) -> None:
        """Ancestry the destination already integrated exposes nothing new.

        Why (aihub-lqn84): one legacy checkpoint integrated long ago made every
        later capture of that repository unpublishable.
        """
        legacy = self._historical_checkpoint(tmp_path)
        source = legacy.snapshot.repo_root
        oid = legacy.worktree_commit
        remote = tmp_path / "integrated.git"
        u.Tests.git_run(source, "init", "--bare", str(remote))
        u.Tests.git_run(source, "remote", "add", "archive", str(remote))
        u.Tests.git_run(remote, "symbolic-ref", "HEAD", "refs/heads/trunk")
        published = legacy.snapshot.head if case == "newer" else oid
        u.Tests.git_run(source, "push", "archive", f"{published}:refs/heads/trunk")
        if case == "side-branch":
            u.Tests.git_run(source, "push", "archive", f"{oid}:refs/heads/side")
            u.Tests.git_run(
                remote, "update-ref", "refs/heads/trunk", legacy.snapshot.head
            )
        if case == "detached":
            u.Tests.git_run(remote, "update-ref", "--no-deref", "HEAD", oid)
        if case == "unseen-tip":
            u.Tests.git_run(tmp_path, "clone", "--branch", "trunk", str(remote), "peer")
            u.Tests.git_run(
                tmp_path / "peer",
                "-c",
                "user.name=Test",
                "-c",
                "user.email=test@example.org",
                "commit",
                "--allow-empty",
                "-m",
                "integrated after the last local fetch",
            )
            u.Tests.git_run(tmp_path / "peer", "push", "origin", "HEAD:trunk")
        u.Tests.git_run(source, "update-ref", "HEAD", oid, legacy.snapshot.head)
        snapshot = tm.ok(
            u.Infra.git_snapshot_worktree_state(
                m.Infra.GitWorktreeStateRequest(repo_root=source, paths=())
            )
        )
        current = tm.ok(
            u.Infra.git_checkpoint_worktree_state(snapshot, "refs/captures/test/now")
        )
        if case == "integrated-legacy-tip":
            current = legacy
        refusal = "legacy checkpoint"
        if case == "unreadable":
            remote.rename(tmp_path / "moved.git")
            refusal = "ls-remote --symref"
        if case == "split-endpoint":
            # The read would fail here, so only an earlier check names the cause.
            missing = str(tmp_path / "missing.git")
            u.Tests.git_run(source, "remote", "set-url", "archive", missing)
            u.Tests.git_run(
                source, "remote", "set-url", "--push", "archive", str(remote)
            )
            refusal = "one identical fetch and push endpoint"

        references = u.Tests.git_capture(source, "for-each-ref")
        fetched = legacy.snapshot.common_dir / "FETCH_HEAD"
        tm.that(fetched.exists(), eq=False)

        result = u.Infra.git_publish_worktree_checkpoint(current, "archive")

        tm.that(u.Tests.git_capture(source, "for-each-ref"), eq=references)
        tm.that(fetched.exists(), eq=False)
        if case in {"integrated", "unseen-tip"}:
            publication = tm.ok(result)
            tm.ok(u.Infra.git_create_checkpoint_branch(current, publication, "again"))
            tm.ok(u.Infra.git_publish_checkpoint_branch(current, publication, "again"))
            return
        tm.fail(result, has=refusal)
        if case != "unreadable":
            tm.that(
                u.Tests.git_capture(remote, "for-each-ref", "refs/captures").strip(),
                eq="",
            )

    def test_publish_accepts_a_documented_path_example(self, tmp_path: Path) -> None:
        source = u.Tests.git_repository(tmp_path)
        u.Tests.git_run(
            source, "commit", "--allow-empty", "-m", '{"repo_root":"/example"}'
        )
        snapshot = tm.ok(
            u.Infra.git_snapshot_worktree_state(
                m.Infra.GitWorktreeStateRequest(repo_root=source, paths=())
            )
        )
        checkpoint = tm.ok(
            u.Infra.git_checkpoint_worktree_state(snapshot, "refs/captures/test/docs")
        )
        publication = self._publish(tmp_path, checkpoint)
        tm.ok(u.Infra.git_create_checkpoint_branch(checkpoint, publication, "docs"))
        tm.ok(u.Infra.git_publish_checkpoint_branch(checkpoint, publication, "docs"))

    def test_checkpoint_pushes_never_follow_annotated_tags(
        self, tmp_path: Path
    ) -> None:
        checkpoint = self._capture(tmp_path)
        source = checkpoint.snapshot.repo_root
        remote = tmp_path / "checkpoint-remote.git"
        u.Tests.git_run(source, "config", "push.followTags", "true")
        u.Tests.git_run(source, "tag", "-a", "local-only", "-m", "private", "HEAD")
        publication = self._publish(tmp_path, checkpoint)
        tm.that(u.Tests.git_capture(remote, "tag", "--list").strip(), eq="")
        tm.ok(u.Infra.git_create_checkpoint_branch(checkpoint, publication, "recover"))
        tm.ok(u.Infra.git_publish_checkpoint_branch(checkpoint, publication, "recover"))
        tm.that(u.Tests.git_capture(remote, "tag", "--list").strip(), eq="")
        tm.ok(
            u.Infra.git_delete_checkpoint_branch(
                checkpoint, publication, "recover", checkpoint.worktree_commit
            )
        )
        tm.that(
            u.Tests.git_capture(remote, "for-each-ref", "--format=%(refname)").strip(),
            eq=checkpoint.checkpoint_ref,
        )
        tm.that(u.Tests.git_capture(source, "tag", "--list").strip(), eq="local-only")

    def test_publish_retains_both_layers_on_remote(self, tmp_path: Path) -> None:
        checkpoint = self._capture(tmp_path)
        source = checkpoint.snapshot.repo_root
        remote = tmp_path / "remote.git"
        u.Tests.git_run(source, "init", "--bare", str(remote))
        u.Tests.git_run(source, "remote", "add", "capture-remote", str(remote))

        tm.ok(u.Infra.git_publish_worktree_checkpoint(checkpoint, "capture-remote"))
        tm.ok(u.Infra.git_publish_worktree_checkpoint(checkpoint, "capture-remote"))

        tm.that(
            u.Tests.git_capture(
                source,
                "ls-remote",
                "--refs",
                "capture-remote",
                checkpoint.checkpoint_ref,
            ).strip(),
            eq=f"{checkpoint.worktree_commit}\t{checkpoint.checkpoint_ref}",
        )
        tm.that(
            self._blob_text(remote, f"{checkpoint.index_commit}:README.md"),
            eq="staged\n",
        )

    @staticmethod
    def _source_behind_a_base(parent: Path, *, base_file: str) -> Path:
        """Commit a baseline, then a ``base`` branch one commit ahead of HEAD.

        Returns:
            The source checkout, left on its original branch.

        """
        source = u.Tests.git_repository(parent)
        (source / "README.md").write_text("baseline\n", encoding="utf-8")
        u.Tests.git_run(source, "add", "README.md")
        u.Tests.git_run(source, "commit", "-m", "baseline")
        u.Tests.git_run(source, "switch", "-q", "-c", "base")
        (source / base_file).write_text("integration tip\n", encoding="utf-8")
        u.Tests.git_run(source, "add", base_file)
        u.Tests.git_run(source, "commit", "-m", "integration tip")
        u.Tests.git_run(source, "switch", "-q", "-")
        return source

    def test_capture_materializes_onto_a_declared_base(self, tmp_path: Path) -> None:
        """A destination on the declared base carries only the claimed paths.

        Why (flext-lmqph): a capture bound to the source HEAD forced every
        lane onto the primary's stale branch instead of the integration tip.
        """
        source = self._source_behind_a_base(tmp_path, base_file="tip.txt")
        head = u.Tests.git_capture(source, "rev-parse", "HEAD").strip()
        (source / "README.md").write_text("claimed\n", encoding="utf-8")
        (source / "new.txt").write_text("claimed addition\n", encoding="utf-8")
        snapshot = tm.ok(
            u.Infra.git_snapshot_worktree_state(
                m.Infra.GitWorktreeStateRequest(
                    repo_root=source,
                    paths=(Path("README.md"), Path("new.txt")),
                    base="base",
                ),
            ),
        )
        base = u.Tests.git_capture(source, "rev-parse", "base").strip()
        tm.that((snapshot.head, snapshot.base), eq=(head, base))
        checkpoint = tm.ok(
            u.Infra.git_checkpoint_worktree_state(snapshot, "refs/captures/test/base"),
        )
        lane = tmp_path / "lane"
        u.Tests.git_run(source, "worktree", "add", "--detach", str(lane), base)

        tm.ok(u.Infra.git_apply_worktree_checkpoint(checkpoint, lane))

        tm.that(tm.ok(u.Infra.git_verify_worktree_state(snapshot, lane)), eq=True)
        tm.that(tm.ok(u.Infra.git_verify_worktree_state(snapshot, source)), eq=True)
        tm.that((lane / "README.md").read_text(encoding="utf-8"), eq="claimed\n")
        tm.that((lane / "tip.txt").read_text(encoding="utf-8"), eq="integration tip\n")
        u.Tests.git_run(lane, "add", "README.md", "new.txt")
        u.Tests.git_run(lane, "commit", "-m", "save claim on the base")
        saved = u.Tests.git_capture(lane, "rev-parse", "HEAD").strip()
        tm.ok(u.Infra.git_verify_worktree_checkpoint_commit(checkpoint, lane, saved))
        tm.ok(
            u.Infra.git_cleanup_worktree_state(
                checkpoint,
                lane,
                saved,
                publication=self._publish(tmp_path, checkpoint),
            ),
        )
        tm.that(u.Tests.git_capture(source, "status", "--porcelain=v1"), eq="")
        tm.that(u.Tests.git_capture(source, "rev-parse", "HEAD").strip(), eq=head)

    def test_declared_base_refuses_a_claimed_path_it_changed(
        self,
        tmp_path: Path,
    ) -> None:
        """A claimed path the base changed fails loudly, naming the path."""
        source = self._source_behind_a_base(tmp_path, base_file="README.md")
        (source / "README.md").write_text("claimed\n", encoding="utf-8")

        refused = u.Infra.git_snapshot_worktree_state(
            m.Infra.GitWorktreeStateRequest(
                repo_root=source,
                paths=(Path("README.md"),),
                base="base",
            ),
        )

        tm.ok(refused.failure)
        tm.that(
            refused.error,
            eq="claimed paths conflict with the declared base base: README.md",
        )
        unknown = u.Infra.git_snapshot_worktree_state(
            m.Infra.GitWorktreeStateRequest(
                repo_root=source,
                paths=(Path("README.md"),),
                base="origin/absent",
            ),
        )
        tm.ok(unknown.failure)
        tm.that("origin/absent" in (unknown.error or ""), eq=True)

    @staticmethod
    def test_empty_scope_is_explicit_and_intent_to_add_is_rejected(
        tmp_path: Path,
    ) -> None:
        source = u.Tests.git_repository(tmp_path)
        (source / "pending.txt").write_text("pending\n", encoding="utf-8")
        u.Tests.git_run(source, "add", "--intent-to-add", "pending.txt")
        empty = tm.ok(
            u.Infra.git_snapshot_worktree_state(
                m.Infra.GitWorktreeStateRequest(repo_root=source, paths=()),
            ),
        )
        tm.that(empty.files, eq=())
        tm.that(empty.index_entries, eq=())
        rejected = u.Infra.git_snapshot_worktree_state(
            m.Infra.GitWorktreeStateRequest(
                repo_root=source,
                paths=(Path("pending.txt"),),
            ),
        )
        tm.ok(rejected.failure)

    @staticmethod
    def _diverge_remote(checkpoint: p.Infra.GitWorktreeStateCheckpoint) -> str:
        """Force-move the published remote ref to an unrelated capture.

        Returns:
            The resulting ``str``.

        """
        source = checkpoint.snapshot.repo_root
        tree = u.Tests.git_capture(
            source,
            "rev-parse",
            f"{checkpoint.worktree_commit}^{{tree}}",
        ).strip()
        divergent = u.Tests.git_capture(
            source,
            "commit-tree",
            tree,
            "-p",
            checkpoint.snapshot.head,
            "-m",
            "unrelated capture",
        ).strip()
        u.Tests.git_run(
            source,
            "push",
            "--force",
            "checkpoint-remote",
            f"{divergent}:{checkpoint.checkpoint_ref}",
        )
        return divergent

    @staticmethod
    def _remote_advertisement(
        checkpoint: p.Infra.GitWorktreeStateCheckpoint,
    ) -> str:
        return u.Tests.git_capture(
            checkpoint.snapshot.repo_root,
            "ls-remote",
            "--refs",
            "checkpoint-remote",
            checkpoint.checkpoint_ref,
        ).strip()

    def test_publish_refuses_a_remote_ref_owned_by_another_capture(
        self,
        tmp_path: Path,
    ) -> None:
        """A remote checkpoint ref is never overwritten by a foreign capture."""
        checkpoint = self._capture(tmp_path)
        self._publish(tmp_path, checkpoint)
        divergent = self._diverge_remote(checkpoint)

        republished = u.Infra.git_publish_worktree_checkpoint(
            checkpoint,
            "checkpoint-remote",
        )

        tm.ok(republished.failure)
        tm.that(
            self._remote_advertisement(checkpoint),
            eq=f"{divergent}\t{checkpoint.checkpoint_ref}",
        )

    def test_verify_fails_once_the_remote_stops_advertising_the_checkpoint(
        self,
        tmp_path: Path,
    ) -> None:
        """A remote ref moved off the checkpoint proves nothing and fails closed."""
        checkpoint = self._capture(tmp_path)
        publication = self._publish(tmp_path, checkpoint)
        self._diverge_remote(checkpoint)

        verified = u.Infra.git_verify_worktree_checkpoint_publication(
            checkpoint,
            publication,
        )

        tm.ok(verified.failure)
