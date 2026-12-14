"""Strict worktree versus physical file-scope classification for writers.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import flext_infra
from flext_infra._utilities import _git

if TYPE_CHECKING:
    from pathlib import Path

    from flext_infra import p


class FlextInfraUtilitiesGitMutationScope:
    """Classify absent Git ownership before opening any declared Git marker."""

    @classmethod
    def git_mutation_scope(
        cls,
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[p.Infra.GitMutationScope]:
        """Reject malformed declared Git roots; marker-free roots remain file scopes.

        Returns:
            The resulting ``p.Result[p.Infra.GitMutationScope]``.

        """
        try:
            root, git_dir = _git.FlextInfraUtilitiesGitPhysicalScope.scope_paths(
                request.repo_root
            )
        except (_git.FlextInfraGitNative.git.GitError, OSError, ValueError) as exc:
            return flext_infra.r.fail(str(exc), exception=exc)
        return flext_infra.r.ok(
            flext_infra.m.Infra.GitMutationScope(root=root, git_dir=git_dir)
        )

    @classmethod
    def mutation_lock_path(cls, root: Path) -> p.Result[Path]:
        """Locate the file-change lease shared by short writers of ``root``.

        The lease lives in Git storage, or in the state directory outside Git,
        so it never dirties the working tree. It covers one atomic file effect,
        never a whole operation: concurrent sessions plan and run gates freely.

        Returns:
            The lease path, or the scope classification failure.

        """
        try:
            lock_path = _git.FlextInfraUtilitiesGitPhysicalScope.lock_path(root)
        except (_git.FlextInfraGitNative.git.GitError, OSError, ValueError) as exc:
            return flext_infra.r.fail(str(exc), exception=exc)
        return flext_infra.r.ok(lock_path)


__all__: list[str] = ["FlextInfraUtilitiesGitMutationScope"]
