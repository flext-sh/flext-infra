"""Public u.Infra branch, stash, remote and merge-probe owners against real Git.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from tests import FlextInfraTestRunner, c, m, p, t, tm, u

pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraGitSweepSemantics:
    """Prove the preservation primitives through the public facade."""

    @staticmethod
    def _published(tmp_path: Path) -> tuple[Path, str]:
        """Seed a member whose superproject declares its published integration.

        The integration line is the ``branch`` the composing superproject's
        ``.gitmodules`` declares for the member (operator ruling
        2026-10-08-exterminate-workspace-yaml; bead flext-o2wbm).

        Returns:
            The member repository root and its integration branch.

        """
        superproject = u.Tests.git_repository(tmp_path, "superproject")
        repository = u.Tests.git_repository(superproject, "member")
        remote = u.Tests.configure_local_origin(repository, tmp_path / "remote")
        integration = u.Tests.integration_branch(repository)
        _ = u.Tests.git_run(repository, "switch", integration)
        u.Tests.git_run(repository, "push", c.Infra.GIT_ORIGIN, integration)
        u.Tests.git_run(
            superproject,
            "-c",
            "protocol.file.allow=always",
            "submodule",
            "add",
            "-b",
            integration,
            str(remote),
            repository.name,
        )
        u.Tests.git_run(superproject, "commit", "-m", "test: declare member line")
        return repository, integration

    @staticmethod
    def _retained(
        repository: Path,
    ) -> tuple[
        p.Infra.GitWorktreeStateCheckpoint, p.Infra.GitWorktreeCheckpointPublication
    ]:
        """Capture and publish actual index/working layers through their owner.

        Returns:
            Real retained state and its independently verified live publication.

        """
        snapshot = tm.ok(
            u.Infra.git_snapshot_worktree_state(
                m.Infra.GitWorktreeStateRequest(
                    repo_root=repository,
                    paths=(Path("README.md"), Path("dirty.txt")),
                ),
            )
        )
        checkpoint = tm.ok(
            u.Infra.git_checkpoint_worktree_state(
                snapshot,
                "refs/checkpoints/fixture-state",
            )
        )
        publication = tm.ok(
            u.Infra.git_publish_worktree_checkpoint(
                checkpoint,
                c.Infra.GIT_ORIGIN,
            )
        )
        return checkpoint, publication

    @staticmethod
    def _commit_file(repository: Path, name: str, text: str) -> str:
        """Commit one file and return the new HEAD oid.

        Returns:
            The resulting ``str``.

        """
        (repository / name).write_text(text, encoding="utf-8")
        u.Tests.commit_git_changes(repository, f"add {name}")
        return u.Tests.git_capture(repository, "rev-parse", c.Infra.GIT_HEAD)

    def test_ref_heads_lists_local_and_remote_tracking_tips(
        self,
        tmp_path: Path,
    ) -> None:
        """Local and remote-tracking namespaces map names to tips, without HEAD."""
        repository, integration = self._published(tmp_path)
        tm.ok(u.Infra.git_fetch_remote(m.Infra.GitRemoteRequest(repo_root=repository)))
        head = u.Tests.git_capture(repository, "rev-parse", c.Infra.GIT_HEAD)

        local = tm.ok(
            u.Infra.git_ref_heads(
                m.Infra.GitRefHeadsRequest(
                    repo_root=repository,
                    namespace="refs/heads",
                ),
            ),
        )
        remote = tm.ok(
            u.Infra.git_ref_heads(
                m.Infra.GitRefHeadsRequest(
                    repo_root=repository,
                    namespace=f"refs/remotes/{c.Infra.GIT_ORIGIN}",
                ),
            ),
        )

        tm.that(local.heads[integration], eq=head)
        tm.that(remote.heads[integration], eq=head)
        tm.fail(c.Infra.GIT_HEAD in remote.heads)

    def test_fetches_of_two_worktrees_take_turns_on_a_moving_branch(
        self,
        tmp_path: Path,
    ) -> None:
        """A second fetch cannot move a ref that the first one is about to write.

        The first fetch has read its refs and waits for the end of its transport
        while the remote branch moves and the other worktree fetches. The wait
        ends by itself, because the second fetch has to wait for its turn.
        """
        repository, integration = self._published(tmp_path)
        worktree = tmp_path / "linked"
        u.Tests.git_run(repository, "worktree", "add", "--detach", str(worktree))
        other = tmp_path / "other"
        remote = u.Tests.git_capture(
            repository, "remote", "get-url", c.Infra.GIT_ORIGIN
        )
        u.Tests.git_run(tmp_path, "clone", remote, str(other))
        _ = self._commit_file(other, "first.txt", "first\n")
        u.Tests.git_run(other, "push", c.Infra.GIT_ORIGIN, integration)
        waiting, released = tmp_path / "waiting", tmp_path / "released"
        transport = tmp_path / "upload-pack"
        transport.write_text(
            '#!/bin/sh\ngit-upload-pack "$@"\nstatus=$?\n'
            f"mkdir '{waiting}' 2>/dev/null || exit $status\n"
            "for _ in 1 2 3 4 5 6 7 8 9 10; do\n"
            f"    [ -e '{released}' ] && break\n    sleep 0.2\ndone\nexit $status\n",
            encoding="utf-8",
        )
        transport.chmod(0o755)
        u.Tests.git_run(
            repository, "config", "remote.origin.uploadpack", str(transport)
        )

        with ThreadPoolExecutor(max_workers=1) as pool:
            first = pool.submit(
                u.Infra.git_fetch_origin, m.Infra.GitRepoRequest(repo_root=repository)
            )
            while not (waiting.exists() or first.done()):
                time.sleep(0.01)
            moved = self._commit_file(other, "second.txt", "second\n")
            u.Tests.git_run(other, "push", c.Infra.GIT_ORIGIN, integration)
            second = u.Infra.git_fetch_remote(
                m.Infra.GitRemoteRequest(repo_root=worktree)
            )
            released.touch()

            tm.ok(first.result())
        tm.ok(second)
        tracked = f"refs/remotes/{c.Infra.GIT_ORIGIN}/{integration}"
        tm.that(u.Tests.git_capture(repository, "rev-parse", tracked), eq=moved)

    def test_a_fetch_error_reaches_the_caller(self, tmp_path: Path) -> None:
        """An unreachable remote fails with the text of Git, from every fetch."""
        repository, integration = self._published(tmp_path)
        branch = m.Infra.GitRemoteBranchRequest(
            repo_root=repository, branch=integration
        )
        tm.ok(u.Infra.git_fetch_remote_branch(branch))
        absent = tmp_path / "absent.git"
        u.Tests.git_run(repository, "remote", "set-url", "origin", str(absent))

        for fetched in (
            u.Infra.git_fetch_origin(m.Infra.GitRepoRequest(repo_root=repository)),
            u.Infra.git_fetch_remote(m.Infra.GitRemoteRequest(repo_root=repository)),
            u.Infra.git_fetch_remote_branch(branch),
        ):
            tm.fail(fetched, has=str(absent))

    def test_a_remote_without_fetch_rules_is_a_failure(self, tmp_path: Path) -> None:
        """Git alone would fetch ``HEAD`` only and leave every tracking ref stale."""
        repository, _ = self._published(tmp_path)
        u.Tests.git_run(repository, "config", "--unset-all", "remote.origin.fetch")

        tm.fail(
            u.Infra.git_fetch_origin(m.Infra.GitRepoRequest(repo_root=repository)),
            has="failed to fetch origin",
        )

    def test_legacy_stash_ref_does_not_block_durable_recovery(
        self, tmp_path: Path
    ) -> None:
        """An incident ref is retained; recovery uses no stash operation."""
        repository, _ = self._published(tmp_path)
        (repository / "dirty.txt").write_text("retained\n", encoding="utf-8")
        checkpoint, publication = self._retained(repository)
        u.Tests.git_run(
            repository,
            "update-ref",
            "--create-reflog",
            "refs/stash",
            checkpoint.worktree_commit,
        )
        tm.ok(
            u.Infra.git_verify_worktree_checkpoint_publication(checkpoint, publication)
        )
        tm.ok(u.Infra.git_create_checkpoint_branch(checkpoint, publication, "recovery"))
        tm.that(
            u.Tests.git_capture(repository, "rev-parse", "refs/stash"),
            eq=checkpoint.worktree_commit,
        )

    @staticmethod
    def test_checkpoint_branch_keeps_the_checkout_and_refuses_duplicates(
        tmp_path: Path,
    ) -> None:
        """A published recovery alias leaves the checkout in place; a repeat fails."""
        repository, _ = TestsFlextInfraGitSweepSemantics._published(tmp_path)
        readme = repository / "README.md"
        readme.write_text("index layer\n", encoding="utf-8")
        u.Tests.git_run(repository, "add", "--", readme.name)
        readme.write_text("working layer\n", encoding="utf-8")
        (repository / "dirty.txt").write_text("kept\n", encoding="utf-8")
        checkpoint, publication = TestsFlextInfraGitSweepSemantics._retained(repository)
        index = repository / u.Tests.git_capture(
            repository,
            "rev-parse",
            "--git-path",
            "index",
        )
        before = index.read_bytes()
        original = tm.ok(
            u.Infra.git_current_branch(m.Infra.GitRepoRequest(repo_root=repository))
        ).text
        tm.ok(u.Infra.git_create_checkpoint_branch(checkpoint, publication, "preserve"))
        duplicate = u.Infra.git_create_checkpoint_branch(
            checkpoint, publication, "preserve"
        )
        branch = tm.ok(
            u.Infra.git_current_branch(m.Infra.GitRepoRequest(repo_root=repository)),
        )

        tm.that(branch.text, eq=original)
        tm.that(index.read_bytes(), eq=before)
        tm.that(readme.read_text(encoding="utf-8"), eq="working layer\n")
        tm.that((repository / "dirty.txt").read_text(encoding="utf-8"), eq="kept\n")
        tm.ok(duplicate.failure)
        tm.that(
            u.Tests.git_capture(repository, "rev-parse", "refs/heads/preserve"),
            eq=checkpoint.worktree_commit,
        )

    @staticmethod
    def test_switch_branch_moves_to_an_existing_branch(tmp_path: Path) -> None:
        """Switching lands on an existing branch; an unknown one fails."""
        repository = u.Tests.git_repository(tmp_path)
        _ = u.Tests.git_run(repository, "branch", "existing")

        tm.ok(
            u.Infra.git_switch_branch(
                m.Infra.GitBranchRequest(repo_root=repository, branch="existing"),
            ),
        )
        unknown = u.Infra.git_switch_branch(
            m.Infra.GitBranchRequest(repo_root=repository, branch="unknown"),
        )
        branch = tm.ok(
            u.Infra.git_current_branch(m.Infra.GitRepoRequest(repo_root=repository)),
        )

        tm.that(branch.text, eq="existing")
        tm.ok(unknown.failure)

    def test_push_source_is_proven_by_the_live_remote_and_deleted_on_lease(
        self,
        tmp_path: Path,
    ) -> None:
        """A retained recovery alias is published and removed only on its lease."""
        repository, _ = self._published(tmp_path)
        (repository / "dirty.txt").write_text("retained\n", encoding="utf-8")
        checkpoint, publication = self._retained(repository)
        tm.ok(u.Infra.git_create_checkpoint_branch(checkpoint, publication, "lane"))
        oid = u.Tests.git_capture(repository, "rev-parse", "refs/heads/lane")
        remote = m.Infra.GitRemoteBranchRequest(repo_root=repository, branch="lane")

        absent = tm.ok(u.Infra.git_remote_branch_oid(remote))
        tm.ok(u.Infra.git_publish_checkpoint_branch(checkpoint, publication, "lane"))
        published = tm.ok(u.Infra.git_remote_branch_oid(remote))
        stale = u.Infra.git_delete_checkpoint_branch(
            checkpoint, publication, "lane", c.ParserBooleanToken.ZERO * len(oid)
        )
        tm.ok(
            u.Infra.git_delete_checkpoint_branch(checkpoint, publication, "lane", oid),
        )
        deleted = tm.ok(u.Infra.git_remote_branch_oid(remote))

        tm.that(absent.text, eq="")
        tm.that(published.text, eq=oid)
        tm.ok(stale.failure)
        tm.that(deleted.text, eq="")
        tm.ok(
            u.Infra.git_verify_worktree_checkpoint_publication(checkpoint, publication)
        )

    @FlextInfraTestRunner.nodes.mark.parametrize(
        "changed", ["source", "receipt", "remote"]
    )
    def test_recovery_alias_refuses_changed_evidence_without_source_effects(
        self,
        tmp_path: Path,
        changed: str,
    ) -> None:
        """No name or caller receipt substitutes for live capture and retention."""
        repository, _ = self._published(tmp_path)
        dirty = repository / "dirty.txt"
        dirty.write_text("captured\n", encoding="utf-8")
        checkpoint, publication = self._retained(repository)
        if changed == "source":
            dirty.write_text("new WIP\n", encoding="utf-8")
        elif changed == "receipt":
            publication = publication.model_copy(
                update={
                    "checkpoint_oid": checkpoint.snapshot.head,
                }
            )
        else:
            u.Tests.git_run(
                repository,
                "push",
                c.Infra.GIT_ORIGIN,
                f":{checkpoint.checkpoint_ref}",
            )
        index = repository / u.Tests.git_capture(
            repository,
            "rev-parse",
            "--git-path",
            "index",
        )
        before = index.read_bytes()
        content = dirty.read_bytes()
        refs = u.Tests.git_capture(repository, "show-ref")
        head = u.Tests.git_capture(repository, "rev-parse", "HEAD")

        tm.fail(
            u.Infra.git_create_checkpoint_branch(checkpoint, publication, "recovery")
        )

        tm.that(index.read_bytes(), eq=before)
        tm.that(dirty.read_bytes(), eq=content)
        tm.that(u.Tests.git_capture(repository, "show-ref"), eq=refs)
        tm.that(u.Tests.git_capture(repository, "rev-parse", "HEAD"), eq=head)

    def test_merge_probe_detects_squash_merged_and_pending_work(
        self,
        tmp_path: Path,
    ) -> None:
        """A squash-merged branch is a no-op merge; new work is not."""
        repository, integration = self._published(tmp_path)
        _ = u.Tests.git_run(repository, "switch", "--create", "squashed")
        _ = self._commit_file(repository, "feature.txt", "feature\n")
        _ = u.Tests.git_run(repository, "switch", integration)
        _ = u.Tests.git_run(repository, "merge", "--squash", "squashed")
        u.Tests.commit_git_changes(repository, "squash feature")
        _ = u.Tests.git_run(repository, "switch", "--create", "pending")
        _ = self._commit_file(repository, "pending.txt", "pending\n")

        squashed = tm.ok(
            u.Infra.git_merge_is_noop(
                m.Infra.GitMergeProbeRequest(
                    repo_root=repository,
                    base=integration,
                    commitish="squashed",
                ),
            ),
        )
        pending = tm.ok(
            u.Infra.git_merge_is_noop(
                m.Infra.GitMergeProbeRequest(
                    repo_root=repository,
                    base=integration,
                    commitish="pending",
                ),
            ),
        )

        tm.ok(squashed.value)
        tm.fail(pending.value)

    def test_merge_ff_only_advances_and_refuses_divergence(
        self,
        tmp_path: Path,
    ) -> None:
        """Fast-forward succeeds on a descendant and fails on a diverged line."""
        repository, integration = self._published(tmp_path)
        _ = u.Tests.git_run(repository, "switch", "--create", "ahead")
        ahead = self._commit_file(repository, "ahead.txt", "ahead\n")
        _ = u.Tests.git_run(repository, "switch", integration)

        tm.ok(
            u.Infra.git_merge_ff_only(
                m.Infra.GitCommitishRequest(repo_root=repository, commitish="ahead"),
            ),
        )
        head = u.Tests.git_capture(repository, "rev-parse", c.Infra.GIT_HEAD)
        _ = self._commit_file(repository, "local.txt", "local\n")
        _ = u.Tests.git_run(repository, "switch", "ahead")
        _ = self._commit_file(repository, "other.txt", "other\n")
        _ = u.Tests.git_run(repository, "switch", integration)
        diverged = u.Infra.git_merge_ff_only(
            m.Infra.GitCommitishRequest(repo_root=repository, commitish="ahead"),
        )

        tm.that(head, eq=ahead)
        tm.ok(diverged.failure)

    @staticmethod
    def test_last_activity_is_not_older_than_the_head_commit(tmp_path: Path) -> None:
        """Last activity covers at least the HEAD commit time."""
        repository = u.Tests.git_repository(tmp_path)
        committed = int(
            u.Tests.git_capture(repository, "log", "-1", "--format=%ct"),
        )

        activity = tm.ok(
            u.Infra.git_last_activity(m.Infra.GitRepoRequest(repo_root=repository)),
        )

        tm.ok(activity.epoch_seconds >= committed)

    @staticmethod
    def _install_pre_commit_hook(repository: Path, script: str) -> None:
        """Install ``script`` as the repository's executable pre-commit hook."""
        hook = repository / c.GIT_DIR_NAME / "hooks" / "pre-commit"
        hook.parent.mkdir(parents=True, exist_ok=True)
        hook.write_text(script, encoding="utf-8")
        hook.chmod(0o755)

    @classmethod
    @FlextInfraTestRunner.nodes.mark.parametrize("category", ["LANG", "LC_CTYPE"])
    def test_commit_hook_runs_under_the_caller_locale(
        cls, tmp_path: Path, monkeypatch: t.Tests.MonkeyPatch, category: str
    ) -> None:
        """The pre-commit hook sees the caller's locale, not GitPython's C."""
        for name in ("LC_ALL", "LANG", "LC_CTYPE", "LANGUAGE"):
            monkeypatch.delenv(name, raising=False)
        monkeypatch.setenv(category, "C.UTF-8")
        repository = u.Tests.git_repository(tmp_path)
        cls._install_pre_commit_hook(
            repository,
            '#!/bin/sh\ntest -z "$LC_ALL" && test -z "$LANGUAGE" && '
            f'test "${category}" = C.UTF-8 || '
            "{ printf '%s\\n' \"locale $LC_ALL $LANGUAGE\" >&2; exit 1; }\n",
        )
        (repository / "locale.txt").write_text("utf-8\n", encoding="utf-8")
        _ = u.Tests.git_run(repository, "add", "locale.txt")

        tm.ok(
            u.Infra.git_commit(
                m.Infra.GitCommitRequest(repo_root=repository, message="locale"),
            ),
        )

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("linked", [False, True])
    def test_commit_rejected_by_a_hook_is_a_failure(
        cls, tmp_path: Path, *, linked: bool
    ) -> None:
        """A rejecting pre-commit hook yields a failed result, never an exception."""
        repository = u.Tests.git_repository(tmp_path)
        cls._install_pre_commit_hook(
            repository,
            "#!/bin/sh\nprintf '%s\\n' 'refused by the common Git hook' >&2\nexit 73\n",
        )
        worktree = repository
        if linked:
            worktree = tmp_path / "linked"
            _ = u.Tests.git_run(
                repository, "worktree", "add", "-b", "linked]", str(worktree)
            )
        (worktree / "gated.txt").write_text("gated\n", encoding="utf-8")
        _ = u.Tests.git_run(worktree, "add", "gated.txt")
        head = u.Tests.git_capture(worktree, "rev-parse", c.Infra.GIT_HEAD)

        gated = u.Infra.git_commit(
            m.Infra.GitCommitRequest(repo_root=worktree, message="gated"),
        )

        tm.fail(gated, has="refused by the common Git hook")
        tm.that(
            u.Tests.git_capture(worktree, "rev-parse", c.Infra.GIT_HEAD),
            eq=head,
        )
        tm.that(
            u.Tests.git_capture(worktree, "diff", "--cached", "--name-only"),
            eq="gated.txt",
        )
        cls._install_pre_commit_hook(
            repository,
            "#!/bin/sh\nprintf '%s\\n' 'hook output'\n"
            "printf '%s\\n' qualified > gated.txt\ngit add -- gated.txt\n",
        )
        committed = tm.ok(
            u.Infra.git_commit(
                m.Infra.GitCommitRequest(
                    repo_root=worktree, message=f"gated {head}] with hook"
                ),
            ),
        )
        tm.that(
            committed.oid,
            eq=u.Tests.git_capture(worktree, "rev-parse", c.Infra.GIT_HEAD),
        )
        tm.that(
            u.Tests.git_capture(worktree, "show", f"{committed.oid}:gated.txt"),
            eq="qualified",
        )
