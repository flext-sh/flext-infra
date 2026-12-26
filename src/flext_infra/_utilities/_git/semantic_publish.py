"""Canonical Git responsibility mixin for ``u.Infra``.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path

from flext_cli import u
from git import GitCommandError, Repo

from flext_infra import c, m, p, r
from flext_infra._utilities import FlextInfraUtilitiesBase
from flext_infra._utilities._git import FlextInfraUtilitiesGitRepo


class FlextInfraUtilitiesGitSemanticPublish(FlextInfraUtilitiesGitRepo):
    """Own semantic publish operations."""

    @classmethod
    def git_merge_no_edit(
        cls,
        request: p.Infra.GitCommitishRequest,
        *,
        prepare_only: bool = False,
    ) -> p.Result[p.Infra.GitTextReport]:
        """Merge ``commitish`` into HEAD with ``--no-ff``.

        With ``prepare_only``, native Git leaves the merge open for validation
        before the commit. Conflicts remain in the selected worktree and retain
        Git's failure. An already-merged commitish leaves no merge to conclude.

        Returns:
            The resulting ``p.Result[p.Infra.GitTextReport]``.

        """
        try:
            repo = cls._repo(request.repo_root)
            text = repo.git.merge(
                "--no-ff", "--no-edit", request.commitish, no_commit=prepare_only
            )
        except GitCommandError as exc:
            return r[p.Infra.GitTextReport].fail(str(exc), exception=exc)
        except (OSError, ValueError) as exc:
            return r[p.Infra.GitTextReport].fail(
                f"merge failed for {request.commitish}: {exc}",
                exception=exc,
            )
        return r[p.Infra.GitTextReport].ok(m.Infra.GitTextReport(text=text))

    @classmethod
    def git_conflicted_paths(
        cls,
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[tuple[str, ...]]:
        """List the unmerged paths of an open merge.

        Returns:
            The conflicted paths, empty when nothing is unmerged.

        """
        try:
            listed = cls._repo(request.repo_root).git.diff(
                "--name-only",
                "--diff-filter=U",
                "-z",
            )
        except GitCommandError as exc:
            return r[tuple[str, ...]].fail(str(exc), exception=exc)
        except (OSError, ValueError) as exc:
            return r[tuple[str, ...]].fail(
                f"failed to list conflicted paths: {exc}",
                exception=exc,
            )
        return r[tuple[str, ...]].ok(tuple(path for path in listed.split("\0") if path))

    @classmethod
    def git_merge_incoming_paths(
        cls,
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[tuple[str, ...]]:
        """List the paths an open merge brings from its merged-in side.

        The merged-in side changed these paths since its merge base with
        ``HEAD`` (``HEAD...MERGE_HEAD``). A moved file counts on both sides: the
        merge also removes it from where it was.

        Returns:
            The merged-in paths, empty when no merge is in progress.

        """
        try:
            repo = cls._repo(request.repo_root)
            marker = Path(repo.working_dir) / repo.git.rev_parse(
                "--git-path",
                "MERGE_HEAD",
            )
            if not marker.is_file():
                return r[tuple[str, ...]].ok(())
            listed = repo.git.diff(
                "--name-only",
                "--no-renames",
                "-z",
                "HEAD...MERGE_HEAD",
                "--",
            )
        except GitCommandError as exc:
            return r[tuple[str, ...]].fail(str(exc), exception=exc)
        except (OSError, ValueError) as exc:
            return r[tuple[str, ...]].fail(
                f"failed to list merged-in paths: {exc}",
                exception=exc,
            )
        return r[tuple[str, ...]].ok(tuple(path for path in listed.split("\0") if path))

    @classmethod
    def git_merge_abort(
        cls,
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Abort the open merge, restoring the pre-merge worktree and index.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        try:
            cls._repo(request.repo_root).git.merge("--abort")
        except GitCommandError as exc:
            return r[p.Infra.GitBoolReport].fail(str(exc), exception=exc)
        except (OSError, ValueError) as exc:
            return r[p.Infra.GitBoolReport].fail(
                f"merge abort failed: {exc}",
                exception=exc,
            )
        return r[p.Infra.GitBoolReport].ok(m.Infra.GitBoolReport(value=True))

    @classmethod
    def git_checkout_theirs(
        cls,
        request: p.Infra.GitPathsRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Take the merged-in side of conflicted ``paths`` in the worktree.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        try:
            cls._repo(request.repo_root).git.checkout(
                "--theirs",
                "--",
                *request.paths,
            )
        except GitCommandError as exc:
            return r[p.Infra.GitBoolReport].fail(str(exc), exception=exc)
        except (OSError, ValueError) as exc:
            return r[p.Infra.GitBoolReport].fail(
                f"failed to take the merged-in side: {exc}",
                exception=exc,
            )
        return r[p.Infra.GitBoolReport].ok(m.Infra.GitBoolReport(value=True))

    @classmethod
    def git_merge_conclude(
        cls,
        request: p.Infra.GitPathsRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Stage ``paths`` as they stand and commit the open merge.

        The commit keeps ``MERGE_HEAD`` as its second parent, so the merge is
        recorded as a merge, never squashed into a single-parent commit. A
        conflicted gitlink stages the member checkout's current HEAD.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        try:
            git = cls._repo(request.repo_root).git
            if request.paths:
                git.add("--", *request.paths)
            git.commit("--no-edit")
        except GitCommandError as exc:
            return r[p.Infra.GitBoolReport].fail(str(exc), exception=exc)
        except (OSError, ValueError) as exc:
            return r[p.Infra.GitBoolReport].fail(
                f"failed to conclude the merge: {exc}",
                exception=exc,
            )
        return r[p.Infra.GitBoolReport].ok(m.Infra.GitBoolReport(value=True))

    @classmethod
    def _branch_witnesses(
        cls, repo: Repo, reference: str, locked: dict[str, str] | None = None
    ) -> dict[str, str]:
        """Elect independent direct refs containing the tip and both reflog endpoints.

        Returns:
            The resulting ``dict[str, str]``.

        Raises:
            ValueError: If commit requires a surviving ref.

        """
        candidates = cls._reflog_commits(repo, reference)
        candidates.add(repo.git.rev_parse("--verify", reference))
        witnesses: dict[str, str] = {}
        for oid in repo.git.merge_base("--independent", *candidates).split():
            lines = repo.git.for_each_ref(
                f"--contains={oid}",
                f"--exclude={reference}",
                *cls._private_ref_exclusions,
                "--format=%(if)%(symref)%(then)%(else)%(refname) %(objectname)%(end)",
                *(locked or ("refs/",)),
            )
            for line in lines.splitlines():
                name, _, tip = line.partition(" ")
                if name and (locked is None or locked.get(name) == tip):
                    witnesses[name] = tip
                    break
            else:
                message = f"commit requires a surviving ref: {oid} in {reference}"
                raise ValueError(message)
        return witnesses

    @classmethod
    def _require_unchecked_branch(cls, repo: Repo, reference: str) -> None:
        """Check the branch is direct and unused by the registered worktrees.

        Raises:
            ValueError: If branch retirement requires a direct ref; or if branch.

        """
        listed = repo.git.for_each_ref("--format=%(refname) %(symref)", reference)
        if listed.startswith(f"{reference} refs/"):
            message = f"branch retirement requires a direct ref: {reference}"
            raise ValueError(message)
        branch = reference.removeprefix(c.Infra.GIT_REFS_HEADS)
        entries = cls._registered_worktree_entries(
            repo.git.worktree(c.Action.LIST, "--porcelain")
        )
        for entry in entries:
            if entry.branch == branch:
                message = f"branch {reference} is checked out at {entry.path}"
                raise ValueError(message)

    @classmethod
    def _delete_retained_branch(
        cls, repo: Repo, reference: str, expected_oid: str
    ) -> None:
        """Recheck the recovery proof while native Git holds the target and witnesses.

        Raises:
            ValueError: If Git did not prepare retirement of.

        """
        repo.git.update_environment(GIT_NO_REPLACE_OBJECTS="1")
        cls._require_unchecked_branch(repo, reference)
        witnesses = cls._branch_witnesses(repo, reference)
        expected = repo.git.rev_parse("--verify", "--end-of-options", expected_oid)
        checks = "".join(f"verify {ref}\0{oid}\0" for ref, oid in witnesses.items())
        commands = f"start\0{checks}delete {reference}\0{expected}\0prepare\0"
        child_fd, writer_fd = os.pipe()
        with (
            os.fdopen(writer_fd, "wb") as stream,
            FlextInfraUtilitiesBase.bounded_pool(1) as reader,
        ):
            with os.fdopen(child_fd, "rb") as source:
                transaction = repo.git.update_ref(
                    "--no-deref", "--stdin", "-z", istream=source, as_process=True
                )
            with transaction.proc as process:
                # An installed reference-transaction hook can emit more than a pipe
                # buffer before Git acknowledges prepare.
                diagnostics = reader.submit(process.stderr.read)
                with stream:
                    stream.write(commands.encode(c.DEFAULT_ENCODING))
                    stream.flush()
                    replies = (process.stdout.readline(), process.stdout.readline())
                    prepared = replies == (b"start: ok\n", b"prepare: ok\n")
                    if prepared:
                        cls._branch_witnesses(repo, reference, witnesses)
                        cls._require_unchecked_branch(repo, reference)
                        stream.write(b"commit\0")
                transaction.wait(stderr=diagnostics.result())
                if not prepared:
                    message = f"Git did not prepare retirement of {reference}"
                    raise ValueError(message)

    @classmethod
    def git_delete_ref(
        cls,
        request: p.Infra.GitDeleteRefRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """CAS-delete a ref when it still points at ``expected_oid``.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        try:
            with cls._repo(request.repo_root) as repo:
                if request.reference.startswith(c.Infra.GIT_REFS_HEADS):
                    cls._delete_retained_branch(
                        repo, request.reference, request.expected_oid
                    )
                else:
                    repo.git.update_ref("-d", request.reference, request.expected_oid)
        except GitCommandError as exc:
            return r[p.Infra.GitBoolReport].fail(str(exc), exception=exc)
        except (OSError, ValueError) as exc:
            return r[p.Infra.GitBoolReport].fail(
                f"failed to delete ref {request.reference}: {exc}",
                exception=exc,
            )
        return r[p.Infra.GitBoolReport].ok(m.Infra.GitBoolReport(value=True))

    @classmethod
    def _fetched(
        cls, repo_root: Path, remote: str, fetch: Callable[[Repo], object]
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Run ``fetch`` in the turn of the repository, whatever worktree asks.

        Worktrees share ``refs/remotes``: Git refuses to write a reference that
        another fetch moved after this one read it.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        try:
            repo = cls._repo(repo_root)
            lock = Path(repo.common_dir) / c.Infra.GIT_FETCH_LOCK_NAME
            with u.Cli.file_changes_lock(lock):
                fetch(repo)
        except GitCommandError as exc:
            return r[p.Infra.GitBoolReport].fail(str(exc), exception=exc)
        except (OSError, ValueError, IndexError, AssertionError) as exc:
            return r[p.Infra.GitBoolReport].fail(
                f"failed to fetch {remote}: {exc}",
                exception=exc,
            )
        return r[p.Infra.GitBoolReport].ok(m.Infra.GitBoolReport(value=True))

    @classmethod
    def git_fetch_origin(
        cls,
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Fetch from origin.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        remote = c.Infra.GIT_DEFAULT_REMOTE
        return cls._fetched(
            request.repo_root, remote, lambda repo: repo.remotes[remote].fetch()
        )

    @classmethod
    def git_push_upstream(
        cls,
        request: p.Infra.GitPushRequest,
    ) -> p.Result[p.Infra.GitTextReport]:
        """Push ``source`` to ``remote`` as ``refs/heads/<branch>`` with ``-u``.

        Never forced: a remote branch that diverged rejects the push.

        Returns:
            The resulting ``p.Result[p.Infra.GitTextReport]``.

        """
        try:
            repo = cls._repo(request.repo_root)
            text = repo.git.push(
                "-u",
                request.remote,
                f"{request.source}:{c.Infra.GIT_REFS_HEADS}{request.branch}",
                no_verify=request.no_verify,
            )
        except GitCommandError as exc:
            return r[p.Infra.GitTextReport].fail(str(exc), exception=exc)
        except (OSError, ValueError) as exc:
            return r[p.Infra.GitTextReport].fail(
                f"failed to push {request.branch}: {exc}",
                exception=exc,
            )
        return r[p.Infra.GitTextReport].ok(m.Infra.GitTextReport(text=text))

    @classmethod
    def git_remote_url(
        cls,
        request: p.Infra.GitRemoteUrlRequest,
    ) -> p.Result[p.Infra.GitTextReport]:
        """Resolve ``remote get-url <remote>`` as a text report.

        Returns:
            The resulting ``p.Result[p.Infra.GitTextReport]``.

        """
        try:
            repo = cls._repo(request.repo_root)
            url = repo.remotes[request.remote].url
        except GitCommandError as exc:
            return r[p.Infra.GitTextReport].fail(str(exc), exception=exc)
        except (OSError, ValueError, IndexError, AssertionError) as exc:
            return r[p.Infra.GitTextReport].fail(
                f"failed to resolve remote URL: {exc}",
                exception=exc,
            )
        return r[p.Infra.GitTextReport].ok(m.Infra.GitTextReport(text=url))

    @classmethod
    def git_fetch_remote(
        cls,
        request: p.Infra.GitRemoteRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Fetch one named remote, pruning remote-tracking refs it deleted.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        return cls._fetched(
            request.repo_root,
            request.remote,
            lambda repo: repo.git.fetch("--prune", request.remote),
        )

    @classmethod
    def git_fetch_remote_branch(
        cls,
        request: p.Infra.GitRemoteBranchRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Fetch one branch of one named remote; a branch it lacks is a failure.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        return cls._fetched(
            request.repo_root,
            request.remote,
            lambda repo: repo.git.fetch(request.remote, request.branch),
        )

    @classmethod
    def git_delete_remote_branch(
        cls,
        request: p.Infra.GitRemoteBranchRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Delete one remote branch, leased on ``expected_oid`` when given.

        The lease makes the deletion a compare-and-swap: a remote tip that
        moved since it was observed rejects the deletion.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        if request.expected_oid is None:
            return r[p.Infra.GitBoolReport].fail(
                "remote branch retirement requires its observed object identity",
            )
        ref = f"{c.Infra.GIT_REFS_HEADS}{request.branch}"
        lease = (f"--force-with-lease={ref}:{request.expected_oid}",)
        try:
            repo = cls._repo(request.repo_root)
            repo.git.push(*lease, request.remote, f":{ref}")
        except GitCommandError as exc:
            return r[p.Infra.GitBoolReport].fail(str(exc), exception=exc)
        except (OSError, ValueError) as exc:
            return r[p.Infra.GitBoolReport].fail(
                f"failed to delete remote branch {request.branch}: {exc}",
                exception=exc,
            )
        return r[p.Infra.GitBoolReport].ok(m.Infra.GitBoolReport(value=True))

    @classmethod
    def git_merge_ff_only(
        cls,
        request: p.Infra.GitCommitishRequest,
    ) -> p.Result[p.Infra.GitTextReport]:
        """Fast-forward HEAD to ``commitish``; anything else is refused.

        Returns:
            The resulting ``p.Result[p.Infra.GitTextReport]``.

        """
        try:
            repo = cls._repo(request.repo_root)
            text = repo.git.merge("--ff-only", request.commitish)
        except GitCommandError as exc:
            return r[p.Infra.GitTextReport].fail(str(exc), exception=exc)
        except (OSError, ValueError) as exc:
            return r[p.Infra.GitTextReport].fail(
                f"fast-forward failed for {request.commitish}: {exc}",
                exception=exc,
            )
        return r[p.Infra.GitTextReport].ok(m.Infra.GitTextReport(text=text))

    @classmethod
    def git_create_branch(
        cls,
        request: p.Infra.GitBranchCreateRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Create a new branch at ``start``; an existing name is refused.

        With ``switch`` the worktree moves onto the new branch and carries
        its uncommitted changes along.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        try:
            repo = cls._repo(request.repo_root)
            if request.switch:
                repo.git.switch("--create", request.branch, request.start)
            else:
                repo.git.branch(request.branch, request.start)
        except GitCommandError as exc:
            return r[p.Infra.GitBoolReport].fail(str(exc), exception=exc)
        except (OSError, ValueError) as exc:
            return r[p.Infra.GitBoolReport].fail(
                f"failed to create branch {request.branch}: {exc}",
                exception=exc,
            )
        return r[p.Infra.GitBoolReport].ok(m.Infra.GitBoolReport(value=True))

    @classmethod
    def git_switch_branch(
        cls,
        request: p.Infra.GitBranchRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Switch the worktree to an existing branch; local changes block it.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        try:
            repo = cls._repo(request.repo_root)
            repo.git.switch(request.branch)
        except GitCommandError as exc:
            return r[p.Infra.GitBoolReport].fail(str(exc), exception=exc)
        except (OSError, ValueError) as exc:
            return r[p.Infra.GitBoolReport].fail(
                f"failed to switch to {request.branch}: {exc}",
                exception=exc,
            )
        return r[p.Infra.GitBoolReport].ok(m.Infra.GitBoolReport(value=True))


__all__: list[str] = ["FlextInfraUtilitiesGitSemanticPublish"]
