"""Public durable checkpoint application and guarded source cleanup.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import flext_infra
from flext_infra._utilities import _git
from flext_infra._utilities._git import (
    FlextInfraUtilitiesGitStatePublication,
    FlextInfraUtilitiesGitStateTransition,
)

if TYPE_CHECKING:
    from flext_infra import p


class FlextInfraUtilitiesGitStateCapture(
    FlextInfraUtilitiesGitStatePublication,
    FlextInfraUtilitiesGitStateTransition,
):
    """Use the existing Git-root writer leases and physical file preconditions."""

    @classmethod
    def _state_apply(
        cls,
        checkpoint: p.Infra.GitWorktreeStateCheckpoint,
        destination_root: Path,
    ) -> None:
        snapshot = checkpoint.snapshot
        if destination_root.resolve() == snapshot.repo_root:
            msg = "capture destination must differ from its original source"
            raise ValueError(msg)
        with cls.state_leases((snapshot.repo_root, destination_root)):
            cls._state_validate_checkpoint(checkpoint)
            baseline = cls._state_preflight_transition(
                snapshot,
                destination_root,
                cleanup=False,
            )
            cls._state_materialize(snapshot, destination_root, baseline, cleanup=False)
            actual = cls._state_snapshot(
                flext_infra.m.Infra.GitWorktreeStateRequest(
                    repo_root=destination_root,
                    paths=snapshot.paths,
                ),
            )
            if (
                actual.index_entries != snapshot.index_entries
                or actual.files != snapshot.files
            ):
                msg = "checkpoint materialization did not preserve both layers"
                raise ValueError(msg)

    @classmethod
    def git_apply_worktree_checkpoint(
        cls,
        checkpoint: p.Infra.GitWorktreeStateCheckpoint,
        destination_root: Path,
    ) -> p.Result[bool]:
        """Apply only retained bytes, resuming proven partial prior effects.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        try:
            cls._state_apply(checkpoint, destination_root)
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return flext_infra.r[bool].fail(str(exc), exception=exc)
        return flext_infra.r[bool].ok(value=True)

    @classmethod
    def _state_cleanup(
        cls,
        checkpoint: p.Infra.GitWorktreeStateCheckpoint,
        destination_root: Path,
        saved_commit: str,
        publication: p.Infra.GitWorktreeCheckpointPublication,
        retirement: p.Infra.GitWorktreeRetirementRequest | None,
    ) -> p.Result[bool]:
        snapshot = checkpoint.snapshot
        if destination_root.resolve() == snapshot.repo_root:
            msg = "cleanup requires an independently saved destination"
            raise ValueError(msg)
        roots: tuple[Path, ...] = (snapshot.repo_root, destination_root)
        if retirement is not None:
            roots += (retirement.source_root,)
        with cls.state_leases(roots):
            cls._state_verify_publication(checkpoint, publication)
            cls._state_verify_saved(checkpoint, destination_root, saved_commit)
            baseline = cls._state_preflight_transition(
                snapshot,
                snapshot.repo_root,
                cleanup=True,
            )
            if retirement is not None:
                removal = _git.FlextInfraUtilitiesGitWorktreeRemoval
                preflight = removal.git_preflight_worktree_removal(
                    retirement.source_root,
                    snapshot.repo_root,
                    accept_retained_ignored=retirement.accept_retained_ignored,
                    declared_ignored=retirement.declared_ignored,
                    allow_dirty_root=snapshot.paths,
                )
                if preflight.failure:
                    return flext_infra.r[bool].from_failure(preflight)
            cls._state_materialize(snapshot, snapshot.repo_root, baseline, cleanup=True)
            observed = cls._state_snapshot(
                flext_infra.m.Infra.GitWorktreeStateRequest(
                    repo_root=snapshot.repo_root,
                    paths=snapshot.paths,
                ),
            )
            files = tuple(
                flext_infra.m.Infra.GitWorktreeIndexEntry(
                    path=file.path,
                    mode=file.mode,
                    oid=file.oid,
                )
                for file in observed.files
            )
            if observed.index_entries != baseline or files != baseline:
                msg = "source cleanup did not restore the captured HEAD scope"
                raise ValueError(msg)
        return flext_infra.r[bool].ok(value=True)

    @classmethod
    def git_cleanup_worktree_state(
        cls,
        checkpoint: p.Infra.GitWorktreeStateCheckpoint,
        destination_root: Path,
        saved_commit: str,
        *,
        publication: p.Infra.GitWorktreeCheckpointPublication,
        retirement: p.Infra.GitWorktreeRetirementRequest | None = None,
    ) -> p.Result[bool]:
        """Restore owned source entries after live retention and selected retirement.

        Retirement rechecks registration, locks, ignored bytes and unowned dirt
        inside the cleanup lease before any source effect. It never authorizes
        deletion itself or changes ordinary scoped capture cleanup.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        try:
            return cls._state_cleanup(
                checkpoint, destination_root, saved_commit, publication, retirement
            )
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return flext_infra.r[bool].fail(str(exc), exception=exc)


__all__: list[str] = ["FlextInfraUtilitiesGitStateCapture"]
