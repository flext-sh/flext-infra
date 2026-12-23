"""Canonical Git responsibility mixin for ``u.Infra``.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from git import GitCommandError, Repo

from flext_infra import c, m, p, r, settings
from flext_infra._utilities._git import FlextInfraUtilitiesGitRepo


class FlextInfraUtilitiesGitWorktreeStatus(FlextInfraUtilitiesGitRepo):
    """Own worktree status operations."""

    @classmethod
    def git_worktree_counts(
        cls,
        repo_root: Path,
        integration_branch: str = c.Infra.GIT_MAIN,
    ) -> tuple[int | None, int | None]:
        """Read worktree changes and upstream divergence without refreshing the index.

        Returns:
            Dirty entries and commits ahead. Unknown counts never imply zero.

        """
        try:
            with (
                cls._repo(repo_root) as repo,
                repo.git.custom_environment(
                    GIT_OPTIONAL_LOCKS=c.ParserBooleanToken.ZERO
                ),
            ):
                status = repo.git.status(
                    "--porcelain=v2",
                    "--branch",
                    "--ahead-behind",
                    kill_after_timeout=settings.Infra.git_command_timeout_seconds,
                )
                return cls._dirty_count(status), cls._ahead(
                    repo, status, integration_branch
                )
        except (GitCommandError, OSError, ValueError):
            return None, None

    @classmethod
    def _ahead(cls, repo: Repo, status: str, integration_branch: str) -> int | None:
        """Count unpublished commits against the upstream, else the origin's line.

        Returns:
            The count, or nothing when neither baseline exists.

        """
        ahead = cls._ahead_from_status(status)
        if ahead is not None:
            return ahead
        try:
            return int(
                repo.git.rev_list(
                    "--count",
                    f"refs/remotes/{c.Infra.GIT_ORIGIN}/{integration_branch}..HEAD",
                    "--",
                    kill_after_timeout=settings.Infra.git_command_timeout_seconds,
                )
            )
        except GitCommandError:
            return None

    @staticmethod
    def _ahead_from_status(status: str) -> int | None:
        """Read the ahead count a branch header declares, if any.

        Returns:
            The declared ahead count, or None when the header omits it.

        """
        for line in status.splitlines():
            if line.startswith("# branch.ab +"):
                return int(line.split()[2])
        return None

    @staticmethod
    def _dirty_count(status: str) -> int:
        """Count the changed entries of a porcelain v2 status.

        Returns:
            The number of non-header entries.

        """
        return sum(
            1 for line in status.splitlines() if line and not line.startswith("# ")
        )

    @staticmethod
    def _observe_counts(
        repo: Repo,
        integration_branch: str,
        observed: dict[str, int],
    ) -> None:
        """Record the dirty entry count and commits ahead in ``observed``."""
        timeout = settings.Infra.git_command_timeout_seconds
        status = repo.git.status(
            "--porcelain=v2",
            "--branch",
            "--ahead-behind",
            kill_after_timeout=timeout,
        )
        observed["dirty"] = 0
        for line in status.splitlines():
            if line.startswith("# branch.ab +"):
                observed["ahead"] = int(line.split()[2])
            elif line and not line.startswith("# "):
                observed["dirty"] += 1
        if "ahead" not in observed:
            observed["ahead"] = int(
                repo.git.rev_list(
                    "--count",
                    f"refs/remotes/{c.Infra.GIT_ORIGIN}/{integration_branch}..HEAD",
                    "--",
                    kill_after_timeout=timeout,
                )
            )

    @classmethod
    def _lifecycle_porcelain(cls, repo: Repo, repo_path: Path, porcelain: str) -> str:
        registered = {
            entry.path
            for entry in cls._registered_worktree_entries(
                repo.git.worktree(c.Action.LIST, "--porcelain"),
            )
        }
        administrative = {
            path.relative_to(repo_path).as_posix().rstrip("/")
            for path in registered
            if path != repo_path and path.is_relative_to(repo_path)
        }
        retained: list[str] = []
        for line in porcelain.splitlines():
            candidate = (
                line[c.Infra.GIT_PORCELAIN_PATH_OFFSET :].rstrip("/")
                if len(line) > c.Infra.GIT_PORCELAIN_PATH_OFFSET
                else ""
            )
            if line.startswith("?? ") and candidate in administrative:
                continue
            retained.append(line)
        return "\n".join(retained)

    @classmethod
    def git_status(
        cls,
        request: p.Infra.GitStatusRequest,
    ) -> p.Result[p.Infra.GitStatusReport]:
        """Capture porcelain status for one repository.

        The report carries the lifecycle porcelain (registered nested worktrees
        excluded) so ``dirty`` and every consumer reading ``porcelain`` grade
        the same lines; administrative worktrees are never repository change.

        Returns:
            The resulting ``p.Result[p.Infra.GitStatusReport]``.

        """
        repo_path = request.repo_root.expanduser().resolve()
        try:
            repo = cls._repo(repo_path)
            with repo.git.custom_environment(
                GIT_OPTIONAL_LOCKS=c.ParserBooleanToken.ZERO
            ):
                lifecycle = cls._lifecycle_porcelain(
                    repo,
                    repo_path,
                    repo.git.status("--porcelain", "--untracked-files=all"),
                )
        except GitCommandError as exc:
            return r[p.Infra.GitStatusReport].fail(str(exc), exception=exc)
        except (OSError, ValueError) as exc:
            return r[p.Infra.GitStatusReport].fail(
                f"git status failed: {exc}",
                exception=exc,
            )
        return r[p.Infra.GitStatusReport].ok(
            m.Infra.GitStatusReport(
                repo_root=repo_path,
                porcelain=lifecycle,
                dirty=bool(lifecycle.strip()),
            ),
        )

    @classmethod
    def git_repository_head(
        cls,
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[p.Infra.GitOidReport]:
        """Capture the current repository HEAD as a typed oid report.

        Returns:
            The resulting ``p.Result[p.Infra.GitOidReport]``.

        """
        oid = cls._git_head_oid(request.repo_root)
        if oid.failure:
            return r[p.Infra.GitOidReport].from_failure(oid)
        return r[p.Infra.GitOidReport].ok(m.Infra.GitOidReport(oid=oid.value))

    @classmethod
    def git_changed_paths(
        cls,
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[Sequence[Path]]:
        """Return literal staged, unstaged, and untracked paths without resolving links.

        Returns:
            Every existing staged, unstaged, or untracked path in one repo.

        """
        repo_path = request.repo_root.expanduser().resolve()
        try:
            repo = cls._repo(repo_path)
            changed = tuple(
                name
                for name in repo.git.diff("--name-only", "-z", "HEAD", "--").split("\0")
                if name
            )
            relative_paths = tuple(dict.fromkeys((*changed, *repo.untracked_files)))
        except GitCommandError as exc:
            return r[Sequence[Path]].fail(str(exc), exception=exc)
        except (OSError, ValueError) as exc:
            return r[Sequence[Path]].fail(
                f"git changed paths failed: {exc}",
                exception=exc,
            )
        return r[Sequence[Path]].ok(
            tuple(
                path
                for relative_path in relative_paths
                if (path := repo_path / relative_path).is_symlink() or path.is_file()
            ),
        )

    @classmethod
    def git_range_changed_paths(
        cls,
        request: p.Infra.GitRepoRequest,
        base: str,
        commitish: str,
    ) -> p.Result[tuple[str, ...]]:
        """Return the paths one commit range adds over its merge base.

        The comparison is ``base...commitish``, so a checkout measured against
        its integration tip reports only the paths its own commits add: a
        branch superseded by ancestry yields no path. A move is a removal and an
        addition, so both of its paths are reported.

        Returns:
            The resulting ``p.Result[tuple[str, ...]]``.

        """
        repo_path = request.repo_root.expanduser().resolve()
        try:
            repo = cls._repo(repo_path)
            changed = tuple(
                name
                for name in repo.git.diff(
                    "--name-only",
                    "--no-renames",
                    "-z",
                    f"{base}...{commitish}",
                    "--",
                ).split("\0")
                if name
            )
        except GitCommandError as exc:
            return r[tuple[str, ...]].fail(str(exc), exception=exc)
        except (OSError, ValueError) as exc:
            return r[tuple[str, ...]].fail(
                f"git range changed paths failed: {exc}",
                exception=exc,
            )
        return r[tuple[str, ...]].ok(changed)

    @classmethod
    def _git_head_oid(cls, repo_root: Path) -> p.Result[str]:
        """Private Path-based HEAD oid resolver for facet-internal callers.

        Returns:
            The resulting ``p.Result[str]``.

        """
        opened = cls._open_repo(repo_root)
        if opened.failure:
            return r[str].from_failure(opened)
        try:
            with opened.value as repo:
                return r[str].ok(repo.head.commit.hexsha)
        except (ValueError, TypeError, OSError) as exc:
            return r[str].fail(f"failed to resolve HEAD: {exc}", exception=exc)

    @classmethod
    def git_has_staged_changes(
        cls,
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Return whether the index carries changes staged for the next commit.

        ``git diff --cached --quiet`` exits 0 with nothing staged and 1 with a
        staged delta; every other exit is the failure it is. Callers that must
        choose between committing and a NOOP consume this instead of probing
        the raw command themselves.

        Returns:
            Whether the index carries changes staged for the next commit.

        """
        repo_path = request.repo_root.expanduser().resolve()
        try:
            repo = cls._repo(repo_path)
            status, _out, _err = repo.git.diff(
                "--cached",
                "--quiet",
                with_extended_output=True,
                with_exceptions=False,
            )
        except GitCommandError as exc:
            return r[p.Infra.GitBoolReport].fail(str(exc), exception=exc)
        except (OSError, ValueError) as exc:
            return r[p.Infra.GitBoolReport].fail(
                f"failed to inspect staged state: {exc}",
                exception=exc,
            )
        if status == 0:
            return r[p.Infra.GitBoolReport].ok(m.Infra.GitBoolReport(value=False))
        if status == 1:
            return r[p.Infra.GitBoolReport].ok(m.Infra.GitBoolReport(value=True))
        return r[p.Infra.GitBoolReport].fail(
            f"git diff --cached --quiet exited {status}: {repo_path}",
        )


__all__: list[str] = ["FlextInfraUtilitiesGitWorktreeStatus"]
