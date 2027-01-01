"""Canonical Git responsibility mixin for ``u.Infra``.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from git import GitCommandError, Repo

from flext_infra import m, p, r
from flext_infra._utilities._git import FlextInfraUtilitiesGitRepo


class FlextInfraUtilitiesGitSemanticWorktree(FlextInfraUtilitiesGitRepo):
    """Own semantic worktree operations."""

    @classmethod
    def git_add_lane_worktree(
        cls,
        request: p.Infra.GitWorktreeAddRequest,
    ) -> p.Result[p.Infra.GitTextReport]:
        """Add a development lane worktree for an existing or new branch.

        Returns:
            The resulting ``p.Result[p.Infra.GitTextReport]``.

        """
        try:
            repo = cls._repo(request.repo_root)
            text = cls._git_add_worktree_args(repo, request)
        except GitCommandError as exc:
            return r[p.Infra.GitTextReport].fail(str(exc), exception=exc)
        except (OSError, ValueError) as exc:
            return r[p.Infra.GitTextReport].fail(
                f"failed to add worktree for {request.branch}: {exc}",
                exception=exc,
            )
        return r[p.Infra.GitTextReport].ok(m.Infra.GitTextReport(text=text))

    @staticmethod
    def _git_add_worktree_args(
        repo: Repo,
        request: p.Infra.GitWorktreeAddRequest,
    ) -> str:
        """Select and execute the correct ``git worktree add`` variant.

        Returns:
            The resulting ``str``.

        """
        if request.local_branch_exists:
            return str(repo.git.worktree("add", str(request.lane), request.branch))
        if request.track_remote:
            return str(
                repo.git.worktree(
                    "add",
                    "--track",
                    "-b",
                    request.branch,
                    str(request.lane),
                    f"origin/{request.branch}",
                ),
            )
        return str(
            repo.git.worktree(
                "add",
                "-b",
                request.branch,
                str(request.lane),
                request.base,
            ),
        )


__all__: list[str] = ["FlextInfraUtilitiesGitSemanticWorktree"]
