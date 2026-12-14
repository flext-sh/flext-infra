"""Canonical Git responsibility mixin for ``u.Infra``.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
from pathlib import Path

import flext_infra
from flext_infra import _utilities
from flext_infra._utilities import _git
from flext_infra._utilities._git import FlextInfraUtilitiesGitRepo


class FlextInfraUtilitiesGitSemanticPublish(FlextInfraUtilitiesGitRepo):
    """Own semantic publish operations."""

    @staticmethod
    def git_commit_tree(
        root: Path,
        tree: str,
        parents: tuple[str, ...],
        message: str,
        *,
        timeout: int,
    ) -> flext_infra.p.Result[str]:
        """Write one commit object without moving a reference.

        Returns:
            The commit identifier or the native failure.

        """
        try:
            oid = _git.FlextInfraGitNative.git.Git(root).commit_tree(
                tree,
                *(arg for parent in parents for arg in ("-p", parent)),
                "-m",
                message,
                kill_after_timeout=timeout,
            )
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return flext_infra.r[str].fail_op("git commit-tree", exc)
        return flext_infra.r[str].ok(oid)

    @classmethod
    def git_merge_no_edit(
        cls,
        request: flext_infra.p.Infra.GitCommitishRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitTextReport]:
        """Merge ``commitish`` into HEAD with an explicit merge commit.

        Returns:
            The resulting ``p.Result[p.Infra.GitTextReport]``.

        """
        try:
            repo = cls._repo(request.repo_root)
            text = repo.git.merge("--no-ff", "--no-edit", request.commitish)
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[flext_infra.p.Infra.GitTextReport].fail(
                str(exc), exception=exc
            )
        except (OSError, ValueError) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitTextReport].fail(
                f"merge failed for {request.commitish}: {exc}",
                exception=exc,
            )
        return flext_infra.r[flext_infra.p.Infra.GitTextReport].ok(
            flext_infra.m.Infra.GitTextReport(text=text)
        )

    @classmethod
    def git_conflicted_paths(
        cls,
        request: flext_infra.p.Infra.GitRepoRequest,
    ) -> flext_infra.p.Result[tuple[str, ...]]:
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
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[tuple[str, ...]].fail(str(exc), exception=exc)
        except (OSError, ValueError) as exc:
            return flext_infra.r[tuple[str, ...]].fail(
                f"failed to list conflicted paths: {exc}",
                exception=exc,
            )
        return flext_infra.r[tuple[str, ...]].ok(
            tuple(path for path in listed.split("\0") if path)
        )

    @classmethod
    def git_merge_incoming_paths(
        cls,
        request: flext_infra.p.Infra.GitRepoRequest,
    ) -> flext_infra.p.Result[tuple[str, ...]]:
        """List the paths an open merge brings from its merged-in side.

        The merged-in side changed these paths since its merge base with
        ``HEAD`` (``HEAD...MERGE_HEAD``).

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
                return flext_infra.r[tuple[str, ...]].ok(())
            listed = repo.git.diff("--name-only", "-z", "HEAD...MERGE_HEAD", "--")
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[tuple[str, ...]].fail(str(exc), exception=exc)
        except (OSError, ValueError) as exc:
            return flext_infra.r[tuple[str, ...]].fail(
                f"failed to list merged-in paths: {exc}",
                exception=exc,
            )
        return flext_infra.r[tuple[str, ...]].ok(
            tuple(path for path in listed.split("\0") if path)
        )

    @classmethod
    def git_merge_abort(
        cls,
        request: flext_infra.p.Infra.GitRepoRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitBoolReport]:
        """Abort the open merge, restoring the pre-merge worktree and index.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        try:
            cls._repo(request.repo_root).git.merge("--abort")
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                str(exc), exception=exc
            )
        except (OSError, ValueError) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                f"merge abort failed: {exc}",
                exception=exc,
            )
        return flext_infra.r[flext_infra.p.Infra.GitBoolReport].ok(
            flext_infra.m.Infra.GitBoolReport(value=True)
        )

    @classmethod
    def git_checkout_theirs(
        cls,
        request: flext_infra.p.Infra.GitPathsRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitBoolReport]:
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
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                str(exc), exception=exc
            )
        except (OSError, ValueError) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                f"failed to take the merged-in side: {exc}",
                exception=exc,
            )
        return flext_infra.r[flext_infra.p.Infra.GitBoolReport].ok(
            flext_infra.m.Infra.GitBoolReport(value=True)
        )

    @classmethod
    def git_merge_conclude(
        cls,
        request: flext_infra.p.Infra.GitPathsRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitBoolReport]:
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
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                str(exc), exception=exc
            )
        except (OSError, ValueError) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                f"failed to conclude the merge: {exc}",
                exception=exc,
            )
        return flext_infra.r[flext_infra.p.Infra.GitBoolReport].ok(
            flext_infra.m.Infra.GitBoolReport(value=True)
        )

    @classmethod
    def _branch_witnesses(
        cls,
        repo: _git.FlextInfraGitNative.git.Repo,
        reference: str,
        locked: dict[str, str] | None = None,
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
    def _require_unchecked_branch(
        cls, repo: _git.FlextInfraGitNative.git.Repo, reference: str
    ) -> None:
        """Check the branch is direct and unused by the registered worktrees.

        Raises:
            ValueError: If branch retirement requires a direct ref; or if branch.

        """
        listed = repo.git.for_each_ref("--format=%(refname) %(symref)", reference)
        if listed.startswith(f"{reference} refs/"):
            message = f"branch retirement requires a direct ref: {reference}"
            raise ValueError(message)
        branch = reference.removeprefix(flext_infra.c.Infra.GIT_REFS_HEADS)
        entries = cls._registered_worktree_entries(
            repo.git.worktree(flext_infra.c.Action.LIST, "--porcelain")
        )
        for entry in entries:
            if entry.branch == branch:
                message = f"branch {reference} is checked out at {entry.path}"
                raise ValueError(message)

    @classmethod
    def _delete_retained_branch(
        cls, repo: _git.FlextInfraGitNative.git.Repo, reference: str, expected_oid: str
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
            _utilities.FlextInfraUtilitiesBase.bounded_pool(1) as reader,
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
                    stream.write(commands.encode(flext_infra.c.DEFAULT_ENCODING))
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
        request: flext_infra.p.Infra.GitDeleteRefRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitBoolReport]:
        """CAS-delete a ref when it still points at ``expected_oid``.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        try:
            with cls._repo(request.repo_root) as repo:
                if request.reference.startswith(flext_infra.c.Infra.GIT_REFS_HEADS):
                    cls._delete_retained_branch(
                        repo, request.reference, request.expected_oid
                    )
                else:
                    repo.git.update_ref("-d", request.reference, request.expected_oid)
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                str(exc), exception=exc
            )
        except (OSError, ValueError) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                f"failed to delete ref {request.reference}: {exc}",
                exception=exc,
            )
        return flext_infra.r[flext_infra.p.Infra.GitBoolReport].ok(
            flext_infra.m.Infra.GitBoolReport(value=True)
        )

    @classmethod
    def git_fetch_origin(
        cls,
        request: flext_infra.p.Infra.GitRepoRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitBoolReport]:
        """Fetch from origin.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        try:
            repo = cls._repo(request.repo_root)
            repo.remotes[flext_infra.c.Infra.GIT_DEFAULT_REMOTE].fetch()
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                str(exc), exception=exc
            )
        except (OSError, ValueError, AssertionError) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                f"failed to fetch origin: {exc}",
                exception=exc,
            )
        return flext_infra.r[flext_infra.p.Infra.GitBoolReport].ok(
            flext_infra.m.Infra.GitBoolReport(value=True)
        )

    @classmethod
    def git_push_upstream(
        cls,
        request: flext_infra.p.Infra.GitPushRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitTextReport]:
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
                f"{request.source}:{flext_infra.c.Infra.GIT_REFS_HEADS}{request.branch}",
            )
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[flext_infra.p.Infra.GitTextReport].fail(
                str(exc), exception=exc
            )
        except (OSError, ValueError) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitTextReport].fail(
                f"failed to push {request.branch}: {exc}",
                exception=exc,
            )
        return flext_infra.r[flext_infra.p.Infra.GitTextReport].ok(
            flext_infra.m.Infra.GitTextReport(text=text)
        )

    @staticmethod
    def git_transport_overrides(
        root: Path, endpoint: str, *, timeout: int
    ) -> flext_infra.p.Result[tuple[bool, bool]]:
        """Inspect only settings that affect the selected SSH endpoint.

        Returns:
            Presence of an SSH command and a matching URL rewrite.

        """
        try:
            status, output, error = _git.FlextInfraGitNative.git.Git(root).config(
                "--null",
                "--get-regexp",
                r"^(core\.sshcommand|url\..*\.insteadof)$",
                with_extended_output=True,
                with_exceptions=False,
                kill_after_timeout=timeout,
            )
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return flext_infra.r[tuple[bool, bool]].fail_op(
                "git transport settings", exc
            )
        if status and (status != 1 or error or output):
            return flext_infra.r[tuple[bool, bool]].fail(
                error or "git config query failed"
            )
        command = rewrite = False
        for record in output.split("\0"):
            name, _, value = record.partition("\n")
            if name == "core.sshcommand":
                command = True
            elif name.endswith(".insteadof") and endpoint.startswith(value):
                rewrite = True
        return flext_infra.r[tuple[bool, bool]].ok((command, rewrite))

    @staticmethod
    def git_remote_reachable(
        root: Path, remote: str, *, timeout: int
    ) -> flext_infra.p.Result[bool]:
        """Return success when the endpoint responds, even for an empty repository."""
        try:
            _git.FlextInfraGitNative.git.Git(root).ls_remote(
                "--", remote, "HEAD", kill_after_timeout=timeout
            )
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return flext_infra.r[bool].fail_op("git ls-remote", exc)
        return flext_infra.r[bool].ok(value=True)

    @staticmethod
    def git_remote_url(
        request: flext_infra.p.Infra.GitRemoteUrlRequest,
        *,
        timeout: int | None = None,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitTextReport]:
        """Resolve ``remote get-url <remote>`` as a text report.

        Returns:
            The resulting ``p.Result[p.Infra.GitTextReport]``.

        """
        try:
            url = _git.FlextInfraGitNative.git.Git(request.repo_root).remote(
                "get-url", request.remote, kill_after_timeout=timeout
            )
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[flext_infra.p.Infra.GitTextReport].fail(
                str(exc), exception=exc
            )
        except (OSError, ValueError, IndexError, AssertionError) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitTextReport].fail(
                f"failed to resolve remote URL: {exc}",
                exception=exc,
            )
        return flext_infra.r[flext_infra.p.Infra.GitTextReport].ok(
            flext_infra.m.Infra.GitTextReport(text=url)
        )

    @classmethod
    def git_fetch_remote(
        cls,
        request: flext_infra.p.Infra.GitRemoteRequest,
        *,
        endpoint: str | None = None,
        timeout: int | None = None,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitBoolReport]:
        """Fetch one named remote, pruning remote-tracking refs it deleted.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        try:
            target = (
                ("--", request.remote)
                if endpoint is None
                else (
                    "--no-tags",
                    "--",
                    endpoint,
                    f"+refs/heads/*:refs/remotes/{request.remote}/*",
                )
            )
            _git.FlextInfraGitNative.git.Git(request.repo_root).fetch(
                "--prune", *target, kill_after_timeout=timeout
            )
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                str(exc), exception=exc
            )
        except (OSError, ValueError) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                f"failed to fetch {request.remote}: {exc}",
                exception=exc,
            )
        return flext_infra.r[flext_infra.p.Infra.GitBoolReport].ok(
            flext_infra.m.Infra.GitBoolReport(value=True)
        )

    @classmethod
    def git_delete_remote_branch(
        cls,
        request: flext_infra.p.Infra.GitRemoteBranchRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitBoolReport]:
        """Delete one remote branch, leased on ``expected_oid`` when given.

        The lease makes the deletion a compare-and-swap: a remote tip that
        moved since it was observed rejects the deletion.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        if request.expected_oid is None:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                "remote branch retirement requires its observed object identity",
            )
        ref = f"{flext_infra.c.Infra.GIT_REFS_HEADS}{request.branch}"
        lease = (f"--force-with-lease={ref}:{request.expected_oid}",)
        try:
            repo = cls._repo(request.repo_root)
            repo.git.push(*lease, request.remote, f":{ref}")
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                str(exc), exception=exc
            )
        except (OSError, ValueError) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                f"failed to delete remote branch {request.branch}: {exc}",
                exception=exc,
            )
        return flext_infra.r[flext_infra.p.Infra.GitBoolReport].ok(
            flext_infra.m.Infra.GitBoolReport(value=True)
        )

    @classmethod
    def git_merge_ff_only(
        cls,
        request: flext_infra.p.Infra.GitCommitishRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitTextReport]:
        """Fast-forward HEAD to ``commitish``; anything else is refused.

        Returns:
            The resulting ``p.Result[p.Infra.GitTextReport]``.

        """
        try:
            repo = cls._repo(request.repo_root)
            text = repo.git.merge("--ff-only", request.commitish)
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[flext_infra.p.Infra.GitTextReport].fail(
                str(exc), exception=exc
            )
        except (OSError, ValueError) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitTextReport].fail(
                f"fast-forward failed for {request.commitish}: {exc}",
                exception=exc,
            )
        return flext_infra.r[flext_infra.p.Infra.GitTextReport].ok(
            flext_infra.m.Infra.GitTextReport(text=text)
        )

    @classmethod
    def git_create_branch(
        cls,
        request: flext_infra.p.Infra.GitBranchCreateRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitBoolReport]:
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
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                str(exc), exception=exc
            )
        except (OSError, ValueError) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                f"failed to create branch {request.branch}: {exc}",
                exception=exc,
            )
        return flext_infra.r[flext_infra.p.Infra.GitBoolReport].ok(
            flext_infra.m.Infra.GitBoolReport(value=True)
        )

    @staticmethod
    def git_switch_branch(
        request: flext_infra.p.Infra.GitBranchRequest,
        *,
        ignore_other_worktrees: bool = False,
        timeout: int | None = None,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitBoolReport]:
        """Switch the worktree to an existing branch; local changes block it.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        try:
            flags = ("--ignore-other-worktrees",) if ignore_other_worktrees else ()
            _git.FlextInfraGitNative.git.Git(request.repo_root).switch(
                *flags, "--", request.branch, kill_after_timeout=timeout
            )
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                str(exc), exception=exc
            )
        except (OSError, ValueError) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                f"failed to switch to {request.branch}: {exc}",
                exception=exc,
            )
        return flext_infra.r[flext_infra.p.Infra.GitBoolReport].ok(
            flext_infra.m.Infra.GitBoolReport(value=True)
        )


__all__: list[str] = ["FlextInfraUtilitiesGitSemanticPublish"]
