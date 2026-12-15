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
    from flext_infra import p, t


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
            checkpoint: p.Infra.GitWorktreeStateCheckpoint,
            remote: str,
        ) -> p.Result[p.Infra.GitWorktreeCheckpointPublication]: ...

        def verify_worktree_checkpoint_publication(
            self,
            checkpoint: p.Infra.GitWorktreeStateCheckpoint,
            publication: p.Infra.GitWorktreeCheckpointPublication,
        ) -> p.Result[bool]: ...

        def apply_worktree_checkpoint(
            self,
            checkpoint: p.Infra.GitWorktreeStateCheckpoint,
            destination_root: Path,
        ) -> p.Result[bool]: ...

        def snapshot_worktree_state(
            self,
            request: p.Infra.GitWorktreeStateRequest,
        ) -> p.Result[p.Infra.GitWorktreeStateSnapshot]: ...

        def verify_worktree_state(
            self,
            snapshot: p.Infra.GitWorktreeStateSnapshot,
            destination_root: Path,
        ) -> p.Result[bool]: ...

        def verify_worktree_checkpoint_commit(
            self,
            checkpoint: p.Infra.GitWorktreeStateCheckpoint,
            destination_root: Path,
            saved_commit: str,
        ) -> p.Result[bool]: ...

        def cleanup_worktree_state(
            self,
            checkpoint: p.Infra.GitWorktreeStateCheckpoint,
            destination_root: Path,
            saved_commit: str,
            *,
            publication: p.Infra.GitWorktreeCheckpointPublication,
        ) -> p.Result[bool]: ...

        def cleanup_retained_worktree(
            self,
            checkpoint: p.Infra.GitWorktreeStateCheckpoint,
            destination_root: Path,
            saved_commit: str,
            *,
            publication: p.Infra.GitWorktreeCheckpointPublication,
        ) -> p.Result[bool]:
            """Preflight retirement before authenticated source cleanup."""
            ...

        def checkpoint_worktree_state(
            self,
            snapshot: p.Infra.GitWorktreeStateSnapshot,
            checkpoint_ref: str,
        ) -> p.Result[p.Infra.GitWorktreeStateCheckpoint]: ...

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

        def status(self, repo_root: Path) -> p.Result[p.Infra.GitStatusReport]: ...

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
        ) -> p.Result[p.Infra.GitOidReport]: ...

        def remote_url(
            self,
            request: p.Infra.GitRemoteUrlRequest,
        ) -> p.Result[p.Infra.GitTextReport]: ...

        def remote_branch_oid(
            self,
            request: p.Infra.GitRemoteBranchRequest,
        ) -> p.Result[p.Infra.GitTextReport]: ...

        def has_staged_changes(
            self,
            request: p.Infra.GitRepoRequest,
        ) -> p.Result[p.Infra.GitBoolReport]: ...

        def ref_heads(
            self,
            request: p.Infra.GitRefHeadsRequest,
        ) -> p.Result[p.Infra.GitRefHeadsReport]: ...

        def stash_oids(
            self,
            request: p.Infra.GitRepoRequest,
        ) -> p.Result[p.Infra.GitOidListReport]: ...

        def merge_is_noop(
            self,
            request: p.Infra.GitMergeProbeRequest,
        ) -> p.Result[p.Infra.GitBoolReport]: ...

        def merge_incoming_paths(
            self,
            request: p.Infra.GitRepoRequest,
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

        def identity(self, repo_root: Path) -> p.Result[p.Infra.GitIdentityReport]: ...

        def list_worktrees(
            self,
            request: p.Infra.GitRepoRequest,
        ) -> p.Result[p.Infra.GitWorktreeListReport]: ...

        def last_activity(
            self,
            request: p.Infra.GitRepoRequest,
        ) -> p.Result[p.Infra.GitTimestampReport]: ...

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
            request: p.Infra.GitRepoRequest,
        ) -> p.Result[p.Infra.GitBoolReport]: ...

        def submodule_update(
            self,
            request: p.Infra.GitRefRequest,
        ) -> p.Result[p.Infra.GitBoolReport]: ...

        def conflicted_paths(
            self,
            request: p.Infra.GitRepoRequest,
        ) -> p.Result[tuple[str, ...]]: ...

        def merge_abort(
            self,
            request: p.Infra.GitRepoRequest,
        ) -> p.Result[p.Infra.GitBoolReport]: ...

        def checkout_theirs(
            self,
            request: p.Infra.GitPathsRequest,
        ) -> p.Result[p.Infra.GitBoolReport]: ...

        def merge_conclude(
            self,
            request: p.Infra.GitPathsRequest,
        ) -> p.Result[p.Infra.GitBoolReport]: ...

        def fetch_remote(
            self,
            request: p.Infra.GitRemoteRequest,
        ) -> p.Result[p.Infra.GitBoolReport]: ...

        def stash_drop(
            self,
            request: p.Infra.GitStashDropRequest,
        ) -> p.Result[p.Infra.GitBoolReport]: ...

        def merge_ff_only(
            self,
            request: p.Infra.GitCommitishRequest,
        ) -> p.Result[p.Infra.GitTextReport]: ...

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
            request: p.Infra.GitCommitishRequest,
        ) -> p.Result[p.Infra.GitTextReport]: ...

        def push_upstream(
            self,
            request: p.Infra.GitPushRequest,
        ) -> p.Result[p.Infra.GitTextReport]: ...

        def switch_branch(
            self,
            request: p.Infra.GitBranchRequest,
        ) -> p.Result[p.Infra.GitBoolReport]: ...

        def delete_remote_branch(
            self,
            request: p.Infra.GitRemoteBranchRequest,
        ) -> p.Result[p.Infra.GitBoolReport]: ...

        def create_branch(
            self,
            request: p.Infra.GitBranchCreateRequest,
        ) -> p.Result[p.Infra.GitBoolReport]: ...

        def add_paths(
            self,
            request: p.Infra.GitPathsRequest,
        ) -> p.Result[p.Infra.GitBoolReport]: ...

        def commit(
            self,
            request: p.Infra.GitCommitRequest,
        ) -> p.Result[p.Infra.GitOidReport]: ...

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
        ) -> p.Result[tuple[p.Infra.GitIgnoredRetirementReceipt, ...]]: ...

        def delete_ref(
            self,
            repo_root: Path,
            reference: str,
            expected_oid: str,
        ) -> p.Result[bool]: ...
