"""Git operations and scope facts shared by FLEXT Infra consumers.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, runtime_checkable

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path


if TYPE_CHECKING:
    from flext_core import p

    from flext_infra import t
    from flext_infra._protocols import FlextInfraProtocolsGit
    from flext_infra._protocols._git import (
        FlextInfraProtocolsGitIdentity,
        FlextInfraProtocolsGitWorktreeState,
    )


class FlextInfraProtocolsGitPorts:
    """Structural Git contracts for injected repository operations."""

    @runtime_checkable
    class GitScopeFacts(Protocol):
        """Share one invocation's tracked Git scope inventory across consumers."""

        def tracked_scope_relative_paths(
            self,
            scope_root: Path,
        ) -> Sequence[str] | None: ...

    @runtime_checkable
    class GitWorktreeStatePort(Protocol):
        """Structural contract for Git worktree state operations."""

        def publish_worktree_checkpoint(
            self,
            checkpoint: FlextInfraProtocolsGitWorktreeState.GitWorktreeStateCheckpoint,
            remote: str,
        ) -> p.Result[
            FlextInfraProtocolsGitWorktreeState.GitWorktreeCheckpointPublication
        ]: ...

        def verify_worktree_checkpoint_publication(
            self,
            checkpoint: FlextInfraProtocolsGitWorktreeState.GitWorktreeStateCheckpoint,
            publication: (
                FlextInfraProtocolsGitWorktreeState.GitWorktreeCheckpointPublication
            ),
        ) -> p.Result[bool]: ...

        def apply_worktree_checkpoint(
            self,
            checkpoint: FlextInfraProtocolsGitWorktreeState.GitWorktreeStateCheckpoint,
            destination_root: Path,
        ) -> p.Result[bool]: ...

        def snapshot_worktree_state(
            self,
            request: FlextInfraProtocolsGitWorktreeState.GitWorktreeStateRequest,
        ) -> p.Result[FlextInfraProtocolsGitWorktreeState.GitWorktreeStateSnapshot]: ...

        def verify_worktree_state(
            self,
            snapshot: FlextInfraProtocolsGitWorktreeState.GitWorktreeStateSnapshot,
            destination_root: Path,
        ) -> p.Result[bool]: ...

        def verify_worktree_checkpoint_commit(
            self,
            checkpoint: FlextInfraProtocolsGitWorktreeState.GitWorktreeStateCheckpoint,
            destination_root: Path,
            saved_commit: str,
        ) -> p.Result[bool]: ...

        def cleanup_worktree_state(
            self,
            checkpoint: FlextInfraProtocolsGitWorktreeState.GitWorktreeStateCheckpoint,
            destination_root: Path,
            saved_commit: str,
            *,
            publication: (
                FlextInfraProtocolsGitWorktreeState.GitWorktreeCheckpointPublication
            ),
        ) -> p.Result[bool]: ...

        def cleanup_retained_worktree(
            self,
            checkpoint: FlextInfraProtocolsGitWorktreeState.GitWorktreeStateCheckpoint,
            destination_root: Path,
            saved_commit: str,
            *,
            publication: (
                FlextInfraProtocolsGitWorktreeState.GitWorktreeCheckpointPublication
            ),
        ) -> p.Result[bool]:
            """Preflight retirement before authenticated source cleanup."""
            ...

        def checkpoint_worktree_state(
            self,
            snapshot: FlextInfraProtocolsGitWorktreeState.GitWorktreeStateSnapshot,
            checkpoint_ref: str,
        ) -> p.Result[
            FlextInfraProtocolsGitWorktreeState.GitWorktreeStateCheckpoint
        ]: ...

        def discard_paths(
            self,
            repo_root: Path,
            paths: tuple[Path, ...],
        ) -> p.Result[bool]: ...

        def patch_applies(
            self,
            repo_root: Path,
            diff: str,
            *,
            reverse: bool,
        ) -> p.Result[bool]: ...

        def apply_patch(
            self,
            repo_root: Path,
            diff: str,
            *,
            reverse: bool,
        ) -> p.Result[bool]: ...

    @runtime_checkable
    class GitFactsPort(Protocol):
        """Read-only repository identity, refs, status and topology facts."""

        def status(
            self, repo_root: Path
        ) -> p.Result[FlextInfraProtocolsGit.GitStatusReport]: ...

        def blob_at(self, repo_root: Path, ref: str, path: str) -> p.Result[bytes]:
            """Read the exact bytes one path holds at one ref."""
            ...

        def tree_mode(self, repo_root: Path, ref: str, path: str) -> p.Result[str]:
            """Read the Git file mode one path holds at one ref; ``""`` when absent."""
            ...

        def resolve_commit(
            self,
            repo_root: Path,
            commitish: str,
        ) -> p.Result[FlextInfraProtocolsGit.GitOidReport]: ...

        def remote_url(
            self,
            request: FlextInfraProtocolsGit.GitRemoteUrlRequest,
        ) -> p.Result[FlextInfraProtocolsGit.GitTextReport]: ...

        def remote_branch_oid(
            self,
            request: FlextInfraProtocolsGit.GitRemoteBranchRequest,
        ) -> p.Result[FlextInfraProtocolsGit.GitTextReport]: ...

        def has_staged_changes(
            self,
            request: FlextInfraProtocolsGit.GitRepoRequest,
        ) -> p.Result[FlextInfraProtocolsGit.GitBoolReport]: ...

        def ref_heads(
            self,
            request: FlextInfraProtocolsGit.GitRefHeadsRequest,
        ) -> p.Result[FlextInfraProtocolsGit.GitRefHeadsReport]: ...

        def stash_oids(
            self,
            request: FlextInfraProtocolsGit.GitRepoRequest,
        ) -> p.Result[FlextInfraProtocolsGit.GitOidListReport]: ...

        def merge_is_noop(
            self,
            request: FlextInfraProtocolsGit.GitMergeProbeRequest,
        ) -> p.Result[FlextInfraProtocolsGit.GitBoolReport]: ...

        def merge_incoming_paths(
            self,
            request: FlextInfraProtocolsGit.GitRepoRequest,
        ) -> p.Result[tuple[str, ...]]: ...

        def changed_paths(
            self,
            repo_root: Path,
            base: str,
            commitish: str,
        ) -> p.Result[tuple[str, ...]]: ...

        def worktree_has_changes(self, repo_root: Path) -> p.Result[bool]:
            """Detect pending changes, including changes in submodules."""
            ...

        def delivery_range_paths(
            self,
            repo_root: Path,
            base: str,
            commitish: str,
            *,
            from_merge_base: bool = True,
        ) -> p.Result[tuple[str, ...]]:
            """List changed paths, including gitlinks and both sides of renames."""
            ...

        def identity(
            self, repo_root: Path
        ) -> p.Result[FlextInfraProtocolsGitIdentity.GitIdentityReport]: ...

        def list_worktrees(
            self,
            request: FlextInfraProtocolsGit.GitRepoRequest,
        ) -> p.Result[FlextInfraProtocolsGit.GitWorktreeListReport]: ...

        def last_activity(
            self,
            request: FlextInfraProtocolsGit.GitRepoRequest,
        ) -> p.Result[FlextInfraProtocolsGit.GitTimestampReport]: ...

        def submodule_paths(
            self, repository_root: Path
        ) -> p.Result[t.SequenceOf[Path]]: ...

        def check_branch_format(
            self, repo_root: Path, branch: str
        ) -> p.Result[bool]: ...

        def ref_exists(self, repo_root: Path, reference: str) -> p.Result[bool]: ...

        def reflog_commits(
            self,
            repo_root: Path,
            reference: str,
        ) -> p.Result[tuple[str, ...]]:
            """List both sides of every move one reference's reflog records."""
            ...

        def is_ancestor(
            self,
            repo_root: Path,
            ancestor: str,
            descendant: str,
        ) -> p.Result[bool]: ...

        def remote_identity(self, remote: str) -> str: ...

        def published_default_branch(
            self,
            repo_root: Path,
            remote: str,
        ) -> p.Result[str]: ...

        def merge_base(
            self,
            repo_root: Path,
            left: str,
            right: str,
        ) -> p.Result[str]: ...

        def commits_between(
            self,
            repo_root: Path,
            base: str,
            tip: str,
        ) -> p.Result[tuple[tuple[str, str], ...]]: ...

        def declared_submodule_paths(
            self,
            repository_root: Path,
        ) -> p.Result[t.SequenceOf[Path]]: ...

    @runtime_checkable
    class GitPort(GitFactsPort, GitWorktreeStatePort, Protocol):
        """Repository mutations composed with Git facts and worktree state."""

        def fetch_origin(
            self,
            request: FlextInfraProtocolsGit.GitRepoRequest,
        ) -> p.Result[FlextInfraProtocolsGit.GitBoolReport]: ...

        def submodule_update(
            self,
            request: FlextInfraProtocolsGit.GitRefRequest,
        ) -> p.Result[FlextInfraProtocolsGit.GitBoolReport]: ...

        def conflicted_paths(
            self,
            request: FlextInfraProtocolsGit.GitRepoRequest,
        ) -> p.Result[tuple[str, ...]]: ...

        def merge_abort(
            self,
            request: FlextInfraProtocolsGit.GitRepoRequest,
        ) -> p.Result[FlextInfraProtocolsGit.GitBoolReport]: ...

        def checkout_theirs(
            self,
            request: FlextInfraProtocolsGit.GitPathsRequest,
        ) -> p.Result[FlextInfraProtocolsGit.GitBoolReport]: ...

        def merge_conclude(
            self,
            request: FlextInfraProtocolsGit.GitPathsRequest,
        ) -> p.Result[FlextInfraProtocolsGit.GitBoolReport]: ...

        def fetch_remote(
            self,
            request: FlextInfraProtocolsGit.GitRemoteRequest,
        ) -> p.Result[FlextInfraProtocolsGit.GitBoolReport]: ...

        def stash_drop(
            self,
            request: FlextInfraProtocolsGit.GitStashDropRequest,
        ) -> p.Result[FlextInfraProtocolsGit.GitBoolReport]: ...

        def merge_ff_only(
            self,
            request: FlextInfraProtocolsGit.GitCommitishRequest,
        ) -> p.Result[FlextInfraProtocolsGit.GitTextReport]: ...

        def commit_tree(
            self,
            repo_root: Path,
            tree: str,
            parents: tuple[str, ...],
            message: str,
        ) -> p.Result[str]:
            """Create a commit object for one tree and parents; no ref moves."""
            ...

        def merge_no_edit(
            self,
            request: FlextInfraProtocolsGit.GitCommitishRequest,
        ) -> p.Result[FlextInfraProtocolsGit.GitTextReport]: ...

        def push_upstream(
            self,
            request: FlextInfraProtocolsGit.GitPushRequest,
        ) -> p.Result[FlextInfraProtocolsGit.GitTextReport]: ...

        def switch_branch(
            self,
            request: FlextInfraProtocolsGit.GitBranchRequest,
        ) -> p.Result[FlextInfraProtocolsGit.GitBoolReport]: ...

        def delete_remote_branch(
            self,
            request: FlextInfraProtocolsGit.GitRemoteBranchRequest,
        ) -> p.Result[FlextInfraProtocolsGit.GitBoolReport]: ...

        def create_branch(
            self,
            request: FlextInfraProtocolsGit.GitBranchCreateRequest,
        ) -> p.Result[FlextInfraProtocolsGit.GitBoolReport]: ...

        def add_paths(
            self,
            request: FlextInfraProtocolsGit.GitPathsRequest,
        ) -> p.Result[FlextInfraProtocolsGit.GitBoolReport]: ...

        def commit(
            self,
            request: FlextInfraProtocolsGit.GitCommitRequest,
        ) -> p.Result[FlextInfraProtocolsGit.GitOidReport]: ...

        def add_lane_worktree(
            self,
            repo_root: Path,
            lane: Path,
            branch: str,
            base: str,
            *,
            local_branch_exists: bool = False,
        ) -> p.Result[bool]: ...

        def remove_clean_worktree(
            self,
            source_root: Path,
            worktree_root: Path,
            *,
            force: bool = False,
        ) -> p.Result[
            tuple[FlextInfraProtocolsGit.GitIgnoredRetirementReceipt, ...]
        ]: ...

        def delete_ref(
            self,
            repo_root: Path,
            reference: str,
            expected_oid: str,
        ) -> p.Result[bool]: ...
