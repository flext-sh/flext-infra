"""Reachable two-layer checkpoints for operator-authorized WIP capture.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Generator, Sequence
from contextlib import ExitStack, contextmanager
from pathlib import Path

from flext_cli import u

import flext_infra
from flext_infra._utilities import _git
from flext_infra._utilities._git import (
    FlextInfraUtilitiesGitMutationScope,
    FlextInfraUtilitiesGitStateTrees,
)


class FlextInfraUtilitiesGitStateCheckpoint(FlextInfraUtilitiesGitStateTrees):
    """Keep index-only and working-byte versions reachable after a save commit."""

    @classmethod
    @contextmanager
    def state_leases(cls, roots: Sequence[Path]) -> Generator[None]:
        locks = {
            FlextInfraUtilitiesGitMutationScope.mutation_lock_path(root).unwrap()
            for root in roots
        }
        with ExitStack() as stack:
            for lock in sorted(locks):
                stack.enter_context(u.Cli.file_changes_lock(lock))
            yield

    @classmethod
    def _state_require_original(
        cls,
        snapshot: flext_infra.p.Infra.GitWorktreeStateSnapshot,
    ) -> None:
        actual = cls._state_snapshot(
            flext_infra.m.Infra.GitWorktreeStateRequest(
                repo_root=snapshot.repo_root,
                paths=snapshot.paths,
                retained_commits=snapshot.retained_commits,
                base=snapshot.base,
            ),
        )
        if actual != snapshot:
            msg = "source changed since the capture snapshot"
            raise ValueError(msg)

    @classmethod
    def _state_checkpoint_reference(cls, root: Path, checkpoint_ref: str) -> None:
        if not checkpoint_ref.startswith("refs/") or checkpoint_ref.startswith((
            flext_infra.c.Infra.GIT_REFS_HEADS,
            flext_infra.c.Infra.GIT_REFS_TAGS,
            flext_infra.c.Infra.GIT_REFS_REMOTES,
        )):
            msg = "checkpoint requires a dedicated non-branch Git reference"
            raise ValueError(msg)
        cls._repo(root).git.check_ref_format(checkpoint_ref)

    @classmethod
    def _state_checkpoint_at(
        cls,
        snapshot: flext_infra.p.Infra.GitWorktreeStateSnapshot,
        checkpoint_ref: str,
        commitish: str,
    ) -> flext_infra.p.Infra.GitWorktreeStateCheckpoint:
        repo = cls._repo(snapshot.repo_root)
        oid = repo.git.rev_parse("--verify", f"{commitish}^{{commit}}")
        commit = repo.commit(oid)
        match commit.parents:
            case [_, indexed, *_]:
                return flext_infra.m.Infra.GitWorktreeStateCheckpoint.model_validate({
                    "snapshot": snapshot,
                    "checkpoint_ref": checkpoint_ref,
                    "index_commit": indexed.hexsha,
                    "worktree_commit": commit.hexsha,
                })
            case _:
                msg = "existing checkpoint has incompatible parent topology"
                raise ValueError(msg)

    @classmethod
    def _state_checkpoint(
        cls,
        snapshot: flext_infra.p.Infra.GitWorktreeStateSnapshot,
        checkpoint_ref: str,
    ) -> flext_infra.p.Infra.GitWorktreeStateCheckpoint:

        cls._state_require_original(snapshot)
        repo = cls._repo(snapshot.repo_root)
        cls._state_checkpoint_reference(snapshot.repo_root, checkpoint_ref)
        existing = repo.git.for_each_ref(
            "--format=%(refname)",
            checkpoint_ref,
        ).splitlines()
        if checkpoint_ref in existing:
            checkpoint = cls._state_checkpoint_at(
                snapshot, checkpoint_ref, checkpoint_ref
            )
            cls._state_validate_checkpoint(checkpoint)
            return checkpoint
        for file in snapshot.files:
            if file.mode == flext_infra.c.Infra.GIT_GITLINK_MODE_TEXT:
                continue
            with _git.FlextInfraUtilitiesGitWorktreeIO.git_stdin(
                cls._state_file_bytes(snapshot.repo_root / file.path),
            ) as stream:
                oid = repo.git.hash_object("-w", "--stdin", istream=stream)
            if oid != file.oid:
                msg = f"source changed while retaining captured bytes: {file.path}"
                raise ValueError(msg)
        index_tree = cls._state_tree(snapshot, snapshot.index_entries)
        worktree_tree = cls._state_tree(snapshot, cls._state_working_entries(snapshot))
        index_commit = repo.git.commit_tree(
            index_tree,
            "-p",
            snapshot.head,
            "-m",
            "Captured index",
        )
        retained_parents = tuple(
            part for oid in snapshot.retained_commits for part in ("-p", oid)
        )
        with _git.FlextInfraUtilitiesGitWorktreeIO.git_stdin(
            snapshot.model_dump_json().encode(flext_infra.c.DEFAULT_ENCODING),
        ) as stream:
            worktree_commit = repo.git.commit_tree(
                worktree_tree,
                "-p",
                snapshot.head,
                "-p",
                index_commit,
                *retained_parents,
                "-F",
                "-",
                istream=stream,
            )
        cls._state_require_original(snapshot)
        repo.git.update_ref("--no-deref", checkpoint_ref, worktree_commit, "")
        checkpoint = flext_infra.m.Infra.GitWorktreeStateCheckpoint.model_validate({
            "snapshot": (snapshot),
            "checkpoint_ref": (checkpoint_ref),
            "index_commit": (index_commit),
            "worktree_commit": (worktree_commit),
        })
        cls._state_validate_checkpoint(checkpoint)
        return checkpoint

    @classmethod
    def git_checkpoint_worktree_state(
        cls,
        snapshot: flext_infra.p.Infra.GitWorktreeStateSnapshot,
        checkpoint_ref: str,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitWorktreeStateCheckpoint]:
        """Create a dedicated checkpoint, or verify an identical prior receipt.

        Returns:
            The resulting ``p.Result[p.Infra.GitWorktreeStateCheckpoint]``.

        """
        try:
            checkpoint = cls._state_checkpoint(snapshot, checkpoint_ref)
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitWorktreeStateCheckpoint].fail(
                str(exc), exception=exc
            )
        return flext_infra.r[flext_infra.p.Infra.GitWorktreeStateCheckpoint].ok(
            checkpoint
        )

    @classmethod
    def _state_verify_saved(
        cls,
        checkpoint: flext_infra.p.Infra.GitWorktreeStateCheckpoint,
        destination_root: Path,
        saved_commit: str,
    ) -> None:
        cls._state_validate_checkpoint(checkpoint)
        repo = cls._repo(destination_root)
        snapshot = checkpoint.snapshot
        if (
            Path(repo.common_dir).resolve() != snapshot.common_dir
            or repo.head.commit.hexsha != saved_commit
        ):
            msg = "save commit or destination repository identity does not match"
            raise ValueError(msg)
        expected_head = cls.state_expected_head(snapshot, destination_root)
        if not repo.is_ancestor(repo.commit(expected_head), repo.commit(saved_commit)):
            msg = "save commit is not descended from the captured HEAD or base"
            raise ValueError(msg)
        if snapshot.paths and repo.git.status(
            "--porcelain=v1",
            "--untracked-files=all",
            "--",
            *cls._state_pathspecs(snapshot.paths),
        ):
            msg = "destination still has unsaved changes in the captured scope"
            raise ValueError(msg)

    @classmethod
    def git_verify_worktree_checkpoint_commit(
        cls,
        checkpoint: flext_infra.p.Infra.GitWorktreeStateCheckpoint,
        destination_root: Path,
        saved_commit: str,
    ) -> flext_infra.p.Result[bool]:
        """Verify original retention and an independently saved descendant.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        try:
            cls._state_verify_saved(checkpoint, destination_root, saved_commit)
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return flext_infra.r[bool].fail(str(exc), exception=exc)
        return flext_infra.r[bool].ok(value=True)


__all__: list[str] = ["FlextInfraUtilitiesGitStateCheckpoint"]
