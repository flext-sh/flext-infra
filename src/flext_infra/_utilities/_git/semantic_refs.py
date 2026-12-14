"""Canonical Git responsibility mixin for ``u.Infra``.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from flext_cli import u

import flext_infra
from flext_infra._utilities import _git
from flext_infra._utilities._git import FlextInfraUtilitiesGitRepo


class FlextInfraUtilitiesGitSemanticRefs(FlextInfraUtilitiesGitRepo):
    """Own semantic refs operations."""

    @staticmethod
    def git_merge_base(
        root: Path, left: str, right: str, *, timeout: int | None = None
    ) -> flext_infra.p.Result[str]:
        """Return the common ancestor or an empty value for unrelated histories."""
        try:
            status, output, error = _git.FlextInfraGitNative.git.Git(root).merge_base(
                left,
                right,
                with_extended_output=True,
                with_exceptions=False,
                kill_after_timeout=(
                    timeout
                    if timeout is not None
                    else flext_infra.settings.Infra.git_command_timeout_seconds
                ),
            )
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return flext_infra.r[str].fail_op("git merge-base", exc)
        if status and not (status == 1 and not output.strip()):
            return flext_infra.r[str].fail(error or "merge-base failed")
        return flext_infra.r[str].ok(output.strip())

    @staticmethod
    def git_commits_between(
        root: Path, base: str, tip: str
    ) -> flext_infra.p.Result[tuple[tuple[str, str], ...]]:
        """List commits present at the tip but absent at the base.

        Returns:
            Commit identifiers and subjects, newest first.

        """
        try:
            output = _git.FlextInfraGitNative.git.Git(root).log(
                "--format=%H%x1f%s",
                "--end-of-options",
                f"{base}..{tip}",
                "--",
                kill_after_timeout=flext_infra.settings.Infra.git_command_timeout_seconds,
            )
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return flext_infra.r[tuple[tuple[str, str], ...]].fail_op("git log", exc)
        return flext_infra.r[tuple[tuple[str, str], ...]].ok(
            tuple(
                (oid, subject)
                for oid, _, subject in (
                    row.partition("\x1f") for row in output.splitlines()
                )
            )
        )

    @staticmethod
    def git_object_oid(
        request: flext_infra.p.Infra.GitCommitishRequest, *, timeout: int | None = None
    ) -> flext_infra.p.Result[str]:
        """Resolve an object, returning empty text when absent.

        Returns:
            The verified identifier or the original Git failure.

        """
        try:
            oid = _git.FlextInfraGitNative.git.Git(request.repo_root).rev_parse(
                "--verify",
                "--quiet",
                "--end-of-options",
                request.commitish,
                kill_after_timeout=(
                    timeout
                    if timeout is not None
                    else flext_infra.settings.Infra.git_command_timeout_seconds
                ),
            )
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            if exc.status == 1:
                return flext_infra.r[str].ok("")
            return flext_infra.r[str].fail(str(exc), exception=exc)
        except (OSError, ValueError) as exc:
            return flext_infra.r[str].fail_op("resolve git object", exc)
        return flext_infra.r[str].ok(oid)

    @staticmethod
    def _missing_endpoint(
        git: _git.FlextInfraGitNative.git.Git, left: str, right: str
    ) -> bool:
        for ref in (left, right):
            status, _, _ = git.rev_parse(
                "--verify",
                "--quiet",
                "--end-of-options",
                ref,
                with_extended_output=True,
                with_exceptions=False,
                kill_after_timeout=flext_infra.settings.Infra.git_command_timeout_seconds,
            )
            if status:
                return status == 1
        return False

    @classmethod
    def git_divergence(
        cls, root: Path, local: str, upstream: str
    ) -> flext_infra.p.Result[tuple[int | None, int | None]]:
        """Read both counts from one traversal of the symmetric difference.

        Returns:
            Ahead and behind, both unknown for absent refs or an unborn HEAD.

        """
        counts = tuple[int | None, int | None]
        git = _git.FlextInfraGitNative.git.Git(root)
        try:
            status, output, error = git.rev_list(
                "--left-right",
                "--count",
                "--end-of-options",
                f"{local}...{upstream}",
                "--",
                with_extended_output=True,
                with_exceptions=False,
                kill_after_timeout=flext_infra.settings.Infra.git_command_timeout_seconds,
            )
            if status:
                if cls._missing_endpoint(git, local, upstream):
                    return flext_infra.r[counts].ok((None, None))
                return flext_infra.r[counts].fail(error or "rev-list probe failed")
            ahead, behind = output.split()
            return flext_infra.r[counts].ok((int(ahead), int(behind)))
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return flext_infra.r[counts].fail_op("git divergence", exc)

    @classmethod
    def git_unpublished_commits(
        cls, root: Path, local: str, upstream: str
    ) -> flext_infra.p.Result[tuple[str, ...]]:
        """Read short commit names and subjects from one local-only log.

        Returns:
            One line per unpublished commit, empty for absent refs.

        """
        git = _git.FlextInfraGitNative.git.Git(root)
        try:
            status, output, error = git.log(
                "--format=%h %s",
                "--end-of-options",
                f"{upstream}..{local}",
                "--",
                with_extended_output=True,
                with_exceptions=False,
                kill_after_timeout=flext_infra.settings.Infra.git_command_timeout_seconds,
            )
            if status:
                if cls._missing_endpoint(git, local, upstream):
                    return flext_infra.r[tuple[str, ...]].ok(())
                return flext_infra.r[tuple[str, ...]].fail(error or "git log failed")
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return flext_infra.r[tuple[str, ...]].fail_op("git log", exc)
        return flext_infra.r[tuple[str, ...]].ok(tuple(output.splitlines()))

    @classmethod
    def git_list_worktrees(
        cls,
        request: flext_infra.p.Infra.GitRepoRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitWorktreeListReport]:
        """Read Git's canonical worktree registry, parsed once for every consumer.

        Returns:
            The resulting ``p.Result[p.Infra.GitWorktreeListReport]``.

        """
        repo_root = request.repo_root.expanduser().resolve()
        try:
            repo = cls._repo(repo_root)
            porcelain = repo.git.worktree(flext_infra.c.Action.LIST, "--porcelain")
            entries = cls._worktree_registry(repo, porcelain)
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[flext_infra.p.Infra.GitWorktreeListReport].fail(
                str(exc), exception=exc
            )
        except (OSError, ValueError) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitWorktreeListReport].fail(
                f"failed to list Git worktrees: {exc}",
                exception=exc,
            )
        for entry in entries:
            if entry.prunable is not None:
                u.fetch_logger(__name__).warning(
                    "stale_worktree_registration",
                    path=str(entry.path),
                    reason=entry.prunable,
                )
        return flext_infra.r[flext_infra.p.Infra.GitWorktreeListReport].ok(
            flext_infra.m.Infra.GitWorktreeListReport.model_validate({
                "root": (repo_root),
                "entries": (entries),
                "porcelain": (porcelain),
            }),
        )

    @classmethod
    def git_check_branch_format(
        cls,
        request: flext_infra.p.Infra.GitBranchRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitBoolReport]:
        """Validate a branch name with ``git check-ref-format --branch``.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        try:
            repo = cls._repo(request.repo_root)
            repo.git.check_ref_format("--branch", request.branch)
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            # check-ref-format documents exit 1 for an invalid name; any other
            # status is a real failure.
            if exc.status == flext_infra.c.Infra.GIT_EXIT_NEGATIVE:
                return flext_infra.r[flext_infra.p.Infra.GitBoolReport].ok(
                    flext_infra.m.Infra.GitBoolReport(value=False)
                )
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                f"failed to validate branch name: {exc}",
                exception=exc,
            )
        except (OSError, ValueError) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                f"failed to validate branch name: {exc}",
                exception=exc,
            )
        return flext_infra.r[flext_infra.p.Infra.GitBoolReport].ok(
            flext_infra.m.Infra.GitBoolReport(value=True)
        )

    @classmethod
    def git_ref_exists(
        cls,
        request: flext_infra.p.Infra.GitRefRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitBoolReport]:
        """Return whether an exact Git ref exists (exit 0/1 only).

        Returns:
            Whether an exact Git ref exists (exit 0/1 only).

        """
        try:
            repo = cls._repo(request.repo_root)
            repo.git.show_ref("--verify", "--quiet", request.reference)
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            # show-ref documents exit 1 for a missing ref; any other status is
            # a real failure.
            if exc.status == flext_infra.c.Infra.GIT_EXIT_NEGATIVE:
                return flext_infra.r[flext_infra.p.Infra.GitBoolReport].ok(
                    flext_infra.m.Infra.GitBoolReport(value=False)
                )
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                f"failed to inspect Git ref: {exc}",
                exception=exc,
            )
        except (OSError, ValueError) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                f"failed to inspect Git ref: {exc}",
                exception=exc,
            )
        return flext_infra.r[flext_infra.p.Infra.GitBoolReport].ok(
            flext_infra.m.Infra.GitBoolReport(value=True)
        )

    @classmethod
    def git_superproject_working_tree(
        cls,
        request: flext_infra.p.Infra.GitRepoRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitTextReport]:
        """Capture ``rev-parse --show-superproject-working-tree`` stdout.

        Returns:
            The resulting ``p.Result[p.Infra.GitTextReport]``.

        """
        try:
            repo = cls._repo(request.repo_root)
            text = repo.git.rev_parse("--show-superproject-working-tree")
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[flext_infra.p.Infra.GitTextReport].fail(
                str(exc), exception=exc
            )
        except (OSError, ValueError) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitTextReport].fail(
                f"failed to resolve superproject working tree: {exc}",
                exception=exc,
            )
        return flext_infra.r[flext_infra.p.Infra.GitTextReport].ok(
            flext_infra.m.Infra.GitTextReport(text=text)
        )

    @classmethod
    def git_show_toplevel(
        cls,
        request: flext_infra.p.Infra.GitRepoRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitRootReport]:
        """Report the resolved top-level directory of the request's worktree.

        Returns:
            The resulting ``p.Result[p.Infra.GitRootReport]``.

        """
        opened = cls._open_repo(request.repo_root)
        if opened.failure:
            return flext_infra.r[flext_infra.p.Infra.GitRootReport].from_failure(opened)
        repo = opened.value
        try:
            root = (
                Path(repo.working_tree_dir).resolve() if repo.working_tree_dir else None
            )
            if root is None:
                return flext_infra.r[flext_infra.p.Infra.GitRootReport].fail(
                    "failed to resolve Git top level: working tree is None",
                )
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[flext_infra.p.Infra.GitRootReport].fail(
                str(exc), exception=exc
            )
        except (OSError, ValueError) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitRootReport].fail(
                f"failed to resolve Git top level: {exc}",
                exception=exc,
            )
        return flext_infra.r[flext_infra.p.Infra.GitRootReport].ok(
            flext_infra.m.Infra.GitRootReport(repository_root=root)
        )

    @classmethod
    def git_current_branch(
        cls,
        request: flext_infra.p.Infra.GitRepoRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitTextReport]:
        """Resolve the current non-detached branch name.

        Returns:
            The resulting ``p.Result[p.Infra.GitTextReport]``.

        """
        try:
            repo = cls._repo(request.repo_root)
            branch = repo.active_branch.name
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[flext_infra.p.Infra.GitTextReport].fail(
                str(exc), exception=exc
            )
        except (TypeError, OSError, ValueError) as exc:
            # active_branch raises TypeError on detached HEAD.
            return flext_infra.r[flext_infra.p.Infra.GitTextReport].fail(
                f"head branch is required from a detached HEAD: {exc}",
                exception=exc,
            )
        return flext_infra.r[flext_infra.p.Infra.GitTextReport].ok(
            flext_infra.m.Infra.GitTextReport(text=branch)
        )

    @classmethod
    def git_resolve_commit(
        cls,
        request: flext_infra.p.Infra.GitCommitishRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitOidReport]:
        """Resolve a commit-ish to its commit oid, failing on a non-commit name.

        Returns:
            The resulting ``p.Result[p.Infra.GitOidReport]``.

        """
        try:
            repo = cls._repo(request.repo_root)
            oid = repo.commit(request.commitish).hexsha
        except (
            _git.FlextInfraGitNative.git.BadName,
            _git.FlextInfraGitNative.git.GitCommandError,
        ) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitOidReport].fail(
                str(exc), exception=exc
            )
        except (OSError, ValueError) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitOidReport].fail(
                f"cannot resolve commitish: {exc}",
                exception=exc,
            )
        return flext_infra.r[flext_infra.p.Infra.GitOidReport].ok(
            flext_infra.m.Infra.GitOidReport(oid=oid)
        )

    @classmethod
    def git_is_ancestor(
        cls,
        request: flext_infra.p.Infra.GitAncestryRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitBoolReport]:
        """Return whether ``ancestor`` is an ancestor of ``descendant``.

        One owner proves ancestry for any pair. ``descendant`` defaults to
        ``HEAD``, so the HEAD-bound proof existing consumers relied on is a
        use of this verb, not a separate one.

        Returns:
            Whether ``ancestor`` is an ancestor of ``descendant``.

        """
        try:
            repo = cls._repo(request.repo_root)
            result = repo.is_ancestor(
                repo.commit(request.ancestor),
                repo.commit(request.descendant),
            )
        except (
            _git.FlextInfraGitNative.git.BadName,
            _git.FlextInfraGitNative.git.GitCommandError,
        ) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                str(exc), exception=exc
            )
        except (OSError, ValueError) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                f"failed to inspect ancestry: {exc}",
                exception=exc,
            )
        return flext_infra.r[flext_infra.p.Infra.GitBoolReport].ok(
            flext_infra.m.Infra.GitBoolReport(value=result)
        )

    @classmethod
    def git_rev_parse(
        cls,
        request: flext_infra.p.Infra.GitCommitishRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitOidReport]:
        """Resolve an arbitrary rev-parse argument to stripped text oid.

        Returns:
            The resulting ``p.Result[p.Infra.GitOidReport]``.

        """
        try:
            repo = cls._repo(request.repo_root)
            oid = repo.git.rev_parse(request.commitish).strip()
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[flext_infra.p.Infra.GitOidReport].fail(
                str(exc), exception=exc
            )
        except (OSError, ValueError) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitOidReport].fail(
                f"rev-parse failed for {request.commitish}: {exc}",
                exception=exc,
            )
        return flext_infra.r[flext_infra.p.Infra.GitOidReport].ok(
            flext_infra.m.Infra.GitOidReport(oid=oid)
        )

    @classmethod
    def git_ref_heads(
        cls,
        request: flext_infra.p.Infra.GitRefHeadsRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitRefHeadsReport]:
        """Map every ref below ``namespace`` to its tip oid.

        Names are relative to the namespace; the symbolic remote ``HEAD`` is
        an alias of another listed ref and is left out.

        Returns:
            The resulting ``p.Result[p.Infra.GitRefHeadsReport]``.

        """
        prefix = f"{request.namespace.rstrip('/')}/"
        try:
            repo = cls._repo(request.repo_root)
            text = repo.git.for_each_ref("--format=%(refname)%00%(objectname)", prefix)
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[flext_infra.p.Infra.GitRefHeadsReport].fail(
                str(exc), exception=exc
            )
        except (OSError, ValueError) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitRefHeadsReport].fail(
                f"failed to list refs below {request.namespace}: {exc}",
                exception=exc,
            )
        heads = {
            name.removeprefix(prefix): oid
            for name, _, oid in (line.partition("\0") for line in text.splitlines())
            if name.removeprefix(prefix) != flext_infra.c.Infra.GIT_HEAD
        }
        return flext_infra.r[flext_infra.p.Infra.GitRefHeadsReport].ok(
            flext_infra.m.Infra.GitRefHeadsReport(heads=heads)
        )

    @classmethod
    def git_stash_oids(
        cls,
        request: flext_infra.p.Infra.GitRepoRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitOidListReport]:
        """List the stash commits, newest (``stash@{0}``) first.

        Returns:
            The resulting ``p.Result[p.Infra.GitOidListReport]``.

        """
        try:
            repo = cls._repo(request.repo_root)
            text = repo.git.stash(flext_infra.c.Action.LIST, "--format=%H")
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[flext_infra.p.Infra.GitOidListReport].fail(
                str(exc), exception=exc
            )
        except (OSError, ValueError) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitOidListReport].fail(
                f"failed to list stash entries: {exc}",
                exception=exc,
            )
        return flext_infra.r[flext_infra.p.Infra.GitOidListReport].ok(
            flext_infra.m.Infra.GitOidListReport(oids=tuple(text.split())),
        )

    @classmethod
    def git_stash_drop(
        cls,
        request: flext_infra.p.Infra.GitStashDropRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitBoolReport]:
        """Drop exactly the stash entry whose commit is ``oid``.

        Stash indexes shift on every drop, so the entry is located by its
        commit; an oid no longer stashed is a failure, never a guess.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        listed = cls.git_stash_oids(
            flext_infra.m.Infra.GitRepoRequest(repo_root=request.repo_root)
        )
        if listed.failure:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].from_failure(listed)
        if request.oid not in listed.value.oids:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                f"stash entry {request.oid} not found"
            )
        index = listed.value.oids.index(request.oid)
        try:
            cls._repo(request.repo_root).git.stash("drop", f"stash@{{{index}}}")
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                str(exc), exception=exc
            )
        except (OSError, ValueError) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                f"failed to drop stash {request.oid}: {exc}",
                exception=exc,
            )
        return flext_infra.r[flext_infra.p.Infra.GitBoolReport].ok(
            flext_infra.m.Infra.GitBoolReport(value=True)
        )

    @classmethod
    def git_merge_is_noop(
        cls,
        request: flext_infra.p.Infra.GitMergeProbeRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitBoolReport]:
        """Whether merging ``commitish`` into ``base`` leaves its tree unchanged.

        This proves a squash- or rebase-merged branch is already contained in
        ``base`` without touching the index or worktree; a conflicting merge
        is not a no-op.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        try:
            repo = cls._repo(request.repo_root)
            merged = repo.git.merge_tree(
                "--write-tree",
                request.base,
                request.commitish,
            ).splitlines()[0]
            base_tree = repo.git.rev_parse(f"{request.base}^{{tree}}").strip()
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            if exc.status == flext_infra.c.Infra.GIT_EXIT_NEGATIVE:
                return flext_infra.r[flext_infra.p.Infra.GitBoolReport].ok(
                    flext_infra.m.Infra.GitBoolReport(value=False)
                )
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                str(exc), exception=exc
            )
        except (OSError, ValueError, IndexError) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                f"merge probe failed for {request.commitish}: {exc}",
                exception=exc,
            )
        return flext_infra.r[flext_infra.p.Infra.GitBoolReport].ok(
            flext_infra.m.Infra.GitBoolReport(value=merged.strip() == base_tree),
        )

    @classmethod
    def git_last_activity(
        cls,
        request: flext_infra.p.Infra.GitRepoRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitTimestampReport]:
        """Newest of the HEAD commit time and this worktree's last HEAD move.

        The HEAD reflog is per worktree, so checkouts, commits, resets and
        rebases in one linked worktree never age or refresh another.

        Returns:
            The resulting ``p.Result[p.Infra.GitTimestampReport]``.

        """
        return cls.git_ref_last_activity(
            flext_infra.m.Infra.GitCommitishRequest(
                repo_root=request.repo_root, commitish="HEAD"
            ),
        )

    @classmethod
    def git_ref_last_activity(
        cls,
        request: flext_infra.p.Infra.GitCommitishRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitTimestampReport]:
        """Read the newest commit/ref movement for one explicit reference.

        Returns:
            Activity evidence, never an ownership or abandonment decision.

        """
        try:
            repo = cls._repo(request.repo_root)
            committed = int(
                repo.git.log("-1", "--format=%ct", request.commitish).strip(),
            )
            moved = repo.git.log(
                "--walk-reflogs",
                "-1",
                "--date=unix",
                "--format=%gd",
                request.commitish,
            ).strip()
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[flext_infra.p.Infra.GitTimestampReport].fail(
                str(exc), exception=exc
            )
        except (OSError, ValueError) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitTimestampReport].fail(
                f"failed to read last activity: {exc}",
                exception=exc,
            )
        stamp = moved.partition("@{")[2].rstrip("}")
        latest = max(committed, int(stamp)) if stamp.isdigit() else committed
        return flext_infra.r[flext_infra.p.Infra.GitTimestampReport].ok(
            flext_infra.m.Infra.GitTimestampReport(epoch_seconds=latest),
        )


__all__: list[str] = ["FlextInfraUtilitiesGitSemanticRefs"]
