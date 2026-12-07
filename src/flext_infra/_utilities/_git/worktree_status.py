"""Canonical Git responsibility mixin for ``u.Infra``.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from git import GitCommandError, Repo

from flext_infra import c, m, p, r
from flext_infra._utilities._git import FlextInfraUtilitiesGitRepo


class FlextInfraUtilitiesGitWorktreeStatus(FlextInfraUtilitiesGitRepo):
    """Own worktree status operations."""

    @classmethod
    def _administrative_worktrees(cls, repo: Repo, repo_path: Path) -> set[str]:
        registered = {
            entry.path
            for entry in cls._registered_worktree_entries(
                repo.git.worktree(c.Action.LIST, "--porcelain"),
            )
        }
        return {
            path.relative_to(repo_path).as_posix().rstrip("/")
            for path in registered
            if path != repo_path and path.is_relative_to(repo_path)
        }

    @classmethod
    def _lifecycle_porcelain(cls, repo: Repo, repo_path: Path, porcelain: str) -> str:
        administrative = cls._administrative_worktrees(repo, repo_path)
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
    def git_diff(
        cls,
        request: p.Infra.GitDiffRequest,
    ) -> p.Result[p.Infra.GitDiffReport]:
        """Read one repository's native diff without changing anything.

        Without ``request.base`` the diff covers tracked changes against
        ``HEAD``; with it, the range ``base...HEAD``. The no-base form fails in a
        repository without commits (``HEAD`` is unresolved). Untracked paths
        (registered nested worktrees excluded, as in ``git_status``) are
        reported separately because ``git diff`` never includes them.

        Returns:
            The resulting ``p.Result[p.Infra.GitDiffReport]``.

        """
        repo_path = request.repo_root.expanduser().resolve()
        target = f"{request.base}...HEAD" if request.base else "HEAD"
        arguments = (
            "--no-color",
            "--no-ext-diff",
            "--no-textconv",
            *(("--stat",) if request.stat else ()),
            "--end-of-options",
            target,
            "--",
        )
        try:
            repo = cls._repo(repo_path)
            with repo.git.custom_environment(
                GIT_OPTIONAL_LOCKS=c.ParserBooleanToken.ZERO
            ):
                text = repo.git.diff(*arguments, strip_newline_in_stdout=False)
                administrative = cls._administrative_worktrees(repo, repo_path)
                untracked = tuple(
                    path
                    for path in repo.untracked_files
                    if path.rstrip("/") not in administrative
                )
        except GitCommandError as exc:
            return r[p.Infra.GitDiffReport].fail(str(exc), exception=exc)
        except (OSError, ValueError) as exc:
            return r[p.Infra.GitDiffReport].fail(
                f"git diff failed: {exc}",
                exception=exc,
            )
        return r[p.Infra.GitDiffReport].ok(
            m.Infra.GitDiffReport(
                repo_root=repo_path,
                base=request.base,
                text=text,
                untracked=untracked,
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
        branch superseded by ancestry yields no path.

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
