"""Public Git utilities facet for ``u.Infra`` (composed into utilities FLEXT).

Private GitPython parts live under ``_utilities/_git/``. Consumers use
``from flext_infra import u`` only — never import this module or ``_git``.

The composing owner imports its bases from their declaring lazy package.
It does not resolve them through the aggregate utilities facade.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import flext_infra
from flext_infra._utilities._git import (
    FlextInfraUtilitiesGitAttestation,
    FlextInfraUtilitiesGitMutationScope,
    FlextInfraUtilitiesGitRequirementSource,
    FlextInfraUtilitiesGitScope,
    FlextInfraUtilitiesGitSemanticIdentity,
    FlextInfraUtilitiesGitSemanticIndex,
    FlextInfraUtilitiesGitSemanticLane,
    FlextInfraUtilitiesGitSemanticPaths,
    FlextInfraUtilitiesGitSemanticPublish,
    FlextInfraUtilitiesGitSemanticRefs,
    FlextInfraUtilitiesGitSemanticSubmodule,
    FlextInfraUtilitiesGitSemanticWorktree,
    FlextInfraUtilitiesGitStateCapture,
    FlextInfraUtilitiesGitWorktree,
)

if TYPE_CHECKING:
    from flext_infra import p


class FlextInfraUtilitiesGit(
    FlextInfraUtilitiesGitRequirementSource,
    FlextInfraUtilitiesGitMutationScope,
    FlextInfraUtilitiesGitWorktree,
    FlextInfraUtilitiesGitAttestation,
    FlextInfraUtilitiesGitScope,
    FlextInfraUtilitiesGitSemanticSubmodule,
    FlextInfraUtilitiesGitStateCapture,
    FlextInfraUtilitiesGitSemanticIdentity,
    FlextInfraUtilitiesGitSemanticIndex,
    FlextInfraUtilitiesGitSemanticLane,
    FlextInfraUtilitiesGitSemanticPaths,
    FlextInfraUtilitiesGitSemanticPublish,
    FlextInfraUtilitiesGitSemanticRefs,
    FlextInfraUtilitiesGitSemanticWorktree,
):
    """Canonical Git owner for flext-infra: every Git part composed flat.

    A part inherits only the parts whose protected helpers it calls and reaches
    another part's public operation through that owner, so the parts stay
    shallow and only this owner composes them all.
    """

    class GitPortDefaults:
        """Supply the timeout shared by native Git port methods."""

        @staticmethod
        def git_port_timeout() -> int:
            """Resolve the configured timeout when an operation needs it.

            Returns:
                Maximum duration of a native command, in seconds.

            """
            return flext_infra.settings.Infra.git_command_timeout_seconds

    class GitWorktreeOps(GitPortDefaults):
        """Worktree lifecycle mutations through ``u.Infra`` (Git adapter part)."""

        @staticmethod
        def changed_paths(
            repo_root: Path,
            base: str,
            commitish: str,
        ) -> p.Result[tuple[str, ...]]:
            """List the paths one commit range adds over its merge base.

            The range is ``base...commitish``: the paths changed on the
            commitish side since its merge base with the base, so an ancestor
            commitish yields no path and a diverged one yields only its own
            work. The pinned FLEXT Infra Git owner answers the range, never a
            local command here.

            Why (measured 2026-11-23): the integration tip declared this member
            on ``GitFactsPort`` while no adapter part provided it, so
            ``isinstance`` against the runtime-checkable ``GitPort`` failed and
            every governed workspace refused the MCP bridge with a pydantic
            protocol error.

            Returns:
                The resulting ``p.Result[tuple[str, ...]]``.

            """
            return FlextInfraUtilitiesGit.git_range_changed_paths(
                flext_infra.m.Infra.GitRepoRequest(repo_root=repo_root),
                base,
                commitish,
            )

        @classmethod
        def worktree_has_changes(cls, repo_root: Path) -> p.Result[bool]:
            """Detect pending changes even with submodule ignores configured.

            Returns:
                Whether Git reported pending changes.

            """
            return FlextInfraUtilitiesGit.git_worktree_has_changes(
                repo_root,
                timeout=cls.git_port_timeout(),
            )

        @classmethod
        def delivery_range_paths(
            cls,
            repo_root: Path,
            base: str,
            commitish: str,
            *,
            from_merge_base: bool = True,
        ) -> p.Result[tuple[str, ...]]:
            """List changed paths independent of local diff preferences.

            Returns:
                The changed paths relative to the repository root.

            """
            return FlextInfraUtilitiesGit.git_range_changed_paths(
                flext_infra.m.Infra.GitRepoRequest(repo_root=repo_root),
                base,
                commitish,
                delivery_from_merge_base=from_merge_base,
                timeout=cls.git_port_timeout(),
            )

        @staticmethod
        def delete_ref(
            repo_root: Path,
            reference: str,
            expected_oid: str,
        ) -> p.Result[bool]:
            """Compare-and-swap delete one reference at its expected oid.

            Returns:
                The resulting ``p.Result[bool]``.

            """
            deleted = FlextInfraUtilitiesGit.git_delete_ref(
                flext_infra.m.Infra.GitDeleteRefRequest(
                    repo_root=repo_root,
                    reference=reference,
                    expected_oid=expected_oid,
                ),
            )
            if deleted.failure:
                return flext_infra.r[bool].from_failure(deleted)
            return flext_infra.r[bool].ok(deleted.value.value)

        @staticmethod
        def add_lane_worktree(
            repo_root: Path,
            lane: Path,
            branch: str,
            base: str,
            *,
            local_branch_exists: bool = False,
        ) -> p.Result[bool]:
            """Create one lane worktree on a fresh branch from a base.

            Returns:
                The resulting ``p.Result[bool]``.

            """
            added = FlextInfraUtilitiesGit.git_add_lane_worktree(
                flext_infra.m.Infra.GitWorktreeAddRequest(
                    repo_root=repo_root,
                    lane=lane,
                    branch=branch,
                    base=base,
                    local_branch_exists=local_branch_exists,
                ),
            )
            if added.failure:
                return flext_infra.r[bool].from_failure(added)
            return flext_infra.r[bool].ok(value=True)

        @staticmethod
        def check_branch_format(repo_root: Path, branch: str) -> p.Result[bool]:
            """Validate one branch name's format.

            Returns:
                The resulting ``p.Result[bool]``.

            """
            checked = FlextInfraUtilitiesGit.git_check_branch_format(
                flext_infra.m.Infra.GitBranchRequest(
                    repo_root=repo_root, branch=branch
                ),
            )
            if checked.failure:
                return flext_infra.r[bool].from_failure(checked)
            return flext_infra.r[bool].ok(checked.value.value)

        @staticmethod
        def snapshot_worktree_state(
            request: p.Infra.GitWorktreeStateRequest,
        ) -> p.Result[p.Infra.GitWorktreeStateSnapshot]:
            """Capture one scoped, authenticated worktree state snapshot.

            Returns:
                The resulting ``p.Result[p.Infra.GitWorktreeStateSnapshot]``.

            """
            return FlextInfraUtilitiesGit.git_snapshot_worktree_state(request)

        @staticmethod
        def checkpoint_worktree_state(
            snapshot: p.Infra.GitWorktreeStateSnapshot,
            checkpoint_ref: str,
        ) -> p.Result[p.Infra.GitWorktreeStateCheckpoint]:
            """Make one snapshot durably reachable behind a dedicated ref.

            Returns:
                The resulting ``p.Result[p.Infra.GitWorktreeStateCheckpoint]``.

            """
            return FlextInfraUtilitiesGit.git_checkpoint_worktree_state(
                snapshot, checkpoint_ref
            )

        @staticmethod
        def verify_worktree_checkpoint_commit(
            checkpoint: p.Infra.GitWorktreeStateCheckpoint,
            destination_root: Path,
            saved_commit: str,
        ) -> p.Result[bool]:
            """Prove original retention and one saved descendant.

            Returns:
                The resulting ``p.Result[bool]``.

            """
            return FlextInfraUtilitiesGit.git_verify_worktree_checkpoint_commit(
                checkpoint,
                destination_root,
                saved_commit,
            )

        @staticmethod
        def publish_worktree_checkpoint(
            checkpoint: p.Infra.GitWorktreeStateCheckpoint,
            remote: str,
        ) -> p.Result[p.Infra.GitWorktreeCheckpointPublication]:
            """Publish one checkpoint by atomic push with its exact proof.

            Returns:
                The resulting ``p.Result[p.Infra.GitWorktreeCheckpointPublication]``.

            """
            return FlextInfraUtilitiesGit.git_publish_worktree_checkpoint(
                checkpoint, remote
            )

        @staticmethod
        def verify_worktree_checkpoint_publication(
            checkpoint: p.Infra.GitWorktreeStateCheckpoint,
            publication: p.Infra.GitWorktreeCheckpointPublication,
        ) -> p.Result[bool]:
            """Revalidate endpoint identity and the retained remote ref.

            Returns:
                The resulting ``p.Result[bool]``.

            """
            return FlextInfraUtilitiesGit.git_verify_worktree_checkpoint_publication(
                checkpoint,
                publication,
            )

        @classmethod
        def patch_applies(
            cls,
            repo_root: Path,
            diff: str,
            *,
            reverse: bool,
        ) -> p.Result[bool]:
            """Prove one patch applies (or reverse-applies) cleanly, changing nothing.

            Returns:
                ``True`` when the patch applies; the Git refusal otherwise.

            """
            return FlextInfraUtilitiesGit.git_apply_worktree_patch(
                repo_root,
                diff.encode(flext_infra.c.DEFAULT_ENCODING),
                reverse=reverse,
                check=True,
                timeout=cls.git_port_timeout(),
            )

        @classmethod
        def apply_patch(
            cls,
            repo_root: Path,
            diff: str,
            *,
            reverse: bool,
        ) -> p.Result[bool]:
            """Apply (or reverse-apply) one patch to the working tree only.

            Returns:
                ``True`` once Git applied the patch.

            """
            return FlextInfraUtilitiesGit.git_apply_worktree_patch(
                repo_root,
                diff.encode(flext_infra.c.DEFAULT_ENCODING),
                reverse=reverse,
                check=False,
                timeout=cls.git_port_timeout(),
            )

        @classmethod
        def discard_paths(
            cls, repo_root: Path, paths: tuple[Path, ...]
        ) -> p.Result[bool]:
            """Return each listed path to its indexed bytes; delete untracked ones.

            Returns:
                ``True`` once every listed path is discarded.

            """
            if any(path.is_absolute() or ".." in path.parts for path in paths):
                return flext_infra.r[bool].fail(
                    "Discard paths must be checkout-relative"
                )
            listed = FlextInfraUtilitiesGit.git_tracked_paths(
                repo_root,
                tuple(repo_root / path for path in paths),
                timeout=cls.git_port_timeout(),
            )
            if listed.failure:
                return flext_infra.r[bool].from_failure(listed)
            tracked: list[str] = []
            for path in paths:
                if repo_root / path in listed.value:
                    tracked.append(path.as_posix())
                else:
                    (repo_root / path).unlink(missing_ok=True)
            if not tracked:
                return flext_infra.r[bool].ok(value=True)
            return FlextInfraUtilitiesGit.git_restore_paths(
                flext_infra.m.Infra.GitCheckoutPathsRequest(
                    repo_root=repo_root,
                    paths=tuple(tracked),
                ),
            ).map(lambda report: report.value)

        @staticmethod
        def verify_worktree_state(
            snapshot: p.Infra.GitWorktreeStateSnapshot,
            destination_root: Path,
        ) -> p.Result[bool]:
            """Report whether one destination still matches the snapshot.

            Returns:
                The resulting ``p.Result[bool]``.

            """
            return FlextInfraUtilitiesGit.git_verify_worktree_state(
                snapshot, destination_root
            )

        @staticmethod
        def apply_worktree_checkpoint(
            checkpoint: p.Infra.GitWorktreeStateCheckpoint,
            destination_root: Path,
        ) -> p.Result[bool]:
            """Apply one checkpoint's captured state into a destination.

            Returns:
                The resulting ``p.Result[bool]``.

            """
            return FlextInfraUtilitiesGit.git_apply_worktree_checkpoint(
                checkpoint, destination_root
            )

        @staticmethod
        def cleanup_worktree_state(
            checkpoint: p.Infra.GitWorktreeStateCheckpoint,
            destination_root: Path,
            saved_commit: str,
            *,
            publication: p.Infra.GitWorktreeCheckpointPublication,
        ) -> p.Result[bool]:
            """Retire one checkpointed source after publication proof.

            Returns:
                The resulting ``p.Result[bool]``.

            """
            return FlextInfraUtilitiesGit.git_cleanup_worktree_state(
                checkpoint,
                destination_root,
                saved_commit,
                publication=publication,
            )

        @staticmethod
        def declared_submodule_paths(
            repository_root: Path,
        ) -> p.Result[flext_infra.t.SequenceOf[Path]]:
            """Read one repository's declared submodule paths.

            Returns:
                The resulting ``p.Result[t.SequenceOf[Path]]``.

            """
            # Ownership includes declared members before they are initialized.
            declared = FlextInfraUtilitiesGit.git_submodule_declarations(
                repository_root
            )
            if declared.failure:
                return flext_infra.r[flext_infra.t.SequenceOf[Path]].from_failure(
                    declared
                )
            return flext_infra.r[flext_infra.t.SequenceOf[Path]].ok(
                tuple(item.path for item in declared.value),
            )

    class GitFacts:
        """Read-only Git facts through ``u.Infra`` (Git adapter part)."""

        @staticmethod
        def identity(repo_root: Path) -> p.Result[p.Infra.GitIdentityReport]:
            """Resolve one repository's typed Git identity.

            Returns:
                The resulting ``p.Result[p.Infra.GitIdentityReport]``.

            """
            return FlextInfraUtilitiesGit.git_identity(
                flext_infra.m.Infra.GitRepoRequest(repo_root=repo_root)
            )

        @staticmethod
        def status(repo_root: Path) -> p.Result[p.Infra.GitStatusReport]:
            """Read one repository's typed porcelain status.

            Returns:
                The resulting ``p.Result[p.Infra.GitStatusReport]``.

            """
            return FlextInfraUtilitiesGit.git_status(
                flext_infra.m.Infra.GitStatusRequest(repo_root=repo_root)
            )

        @staticmethod
        def ref_exists(repo_root: Path, reference: str) -> p.Result[bool]:
            """Report whether one Git reference exists.

            Returns:
                The resulting ``p.Result[bool]``.

            """
            exists = FlextInfraUtilitiesGit.git_ref_exists(
                flext_infra.m.Infra.GitRefRequest(
                    repo_root=repo_root, reference=reference
                ),
            )
            if exists.failure:
                return flext_infra.r[bool].from_failure(exists)
            return flext_infra.r[bool].ok(exists.value.value)

        @staticmethod
        def resolve_commit(
            repo_root: Path,
            commitish: str,
        ) -> p.Result[p.Infra.GitOidReport]:
            """Resolve one commit-ish to its commit oid.

            Returns:
                The resulting ``p.Result[p.Infra.GitOidReport]``.

            """
            return FlextInfraUtilitiesGit.git_rev_parse(
                flext_infra.m.Infra.GitCommitishRequest(
                    repo_root=repo_root, commitish=f"{commitish}^{{commit}}"
                ),
            )

        @staticmethod
        def is_ancestor(
            repo_root: Path,
            ancestor: str,
            descendant: str,
        ) -> p.Result[bool]:
            """Report whether one commit is an ancestor of another.

            Returns:
                The resulting ``p.Result[bool]``.

            """
            ancestry = FlextInfraUtilitiesGit.git_is_ancestor(
                flext_infra.m.Infra.GitAncestryRequest(
                    repo_root=repo_root,
                    ancestor=ancestor,
                    descendant=descendant,
                ),
            )
            if ancestry.failure:
                return flext_infra.r[bool].from_failure(ancestry)
            return flext_infra.r[bool].ok(ancestry.value.value)

        @staticmethod
        def remote_identity(remote: str) -> str:
            """Resolve one remote URL's canonical identity text.

            Returns:
                The resulting ``str``.

            """
            return FlextInfraUtilitiesGit.git_remote_identity(remote)

        @staticmethod
        def remote_url(
            request: p.Infra.GitRemoteUrlRequest,
        ) -> p.Result[p.Infra.GitTextReport]:
            """Read one repository's configured remote URL.

            Returns:
                The resulting ``p.Result[p.Infra.GitTextReport]``.

            """
            return FlextInfraUtilitiesGit.git_remote_url(request)

        @staticmethod
        def fetch_origin(
            request: p.Infra.GitRepoRequest,
        ) -> p.Result[p.Infra.GitBoolReport]:
            """Fetch one repository's origin refs.

            Returns:
                The resulting ``p.Result[p.Infra.GitBoolReport]``.

            """
            return FlextInfraUtilitiesGit.git_fetch_origin(request)

        @staticmethod
        def list_worktrees(
            request: p.Infra.GitRepoRequest,
        ) -> p.Result[p.Infra.GitWorktreeListReport]:
            """Read one repository's registered worktrees.

            Returns:
                The resulting ``p.Result[p.Infra.GitWorktreeListReport]``.

            """
            return FlextInfraUtilitiesGit.git_list_worktrees(request)

        @staticmethod
        def submodule_paths(
            repository_root: Path,
        ) -> p.Result[flext_infra.t.SequenceOf[Path]]:
            """Read one repository's initialized submodule paths, recursively.

            Returns:
                The resulting ``p.Result[t.SequenceOf[Path]]``.

            """
            return FlextInfraUtilitiesGit.git_submodule_paths(repository_root)

        @staticmethod
        def fetch_remote(
            request: p.Infra.GitRemoteRequest,
        ) -> p.Result[p.Infra.GitBoolReport]:
            """Fetch one named remote with pruning.

            Returns:
                The resulting ``p.Result[p.Infra.GitBoolReport]``.

            """
            return FlextInfraUtilitiesGit.git_fetch_remote(request)

        @staticmethod
        def ref_heads(
            request: p.Infra.GitRefHeadsRequest,
        ) -> p.Result[p.Infra.GitRefHeadsReport]:
            """Map every ref below one namespace to its tip.

            Returns:
                The resulting ``p.Result[p.Infra.GitRefHeadsReport]``.

            """
            return FlextInfraUtilitiesGit.git_ref_heads(request)

        @staticmethod
        def stash_oids(
            request: p.Infra.GitRepoRequest,
        ) -> p.Result[p.Infra.GitOidListReport]:
            """List the stash commits, newest first.

            Returns:
                The resulting ``p.Result[p.Infra.GitOidListReport]``.

            """
            return FlextInfraUtilitiesGit.git_stash_oids(request)

        @staticmethod
        def stash_drop(
            request: p.Infra.GitStashDropRequest,
        ) -> p.Result[p.Infra.GitBoolReport]:
            """Drop exactly one stash entry by commit.

            Returns:
                The resulting ``p.Result[p.Infra.GitBoolReport]``.

            """
            return FlextInfraUtilitiesGit.git_stash_drop(request)

        @staticmethod
        def remote_branch_oid(
            request: p.Infra.GitRemoteBranchRequest,
        ) -> p.Result[p.Infra.GitTextReport]:
            """Read one live remote branch tip; empty when absent.

            Returns:
                The resulting ``p.Result[p.Infra.GitTextReport]``.

            """
            return FlextInfraUtilitiesGit.git_remote_branch_oid(request)

        @staticmethod
        def merge_is_noop(
            request: p.Infra.GitMergeProbeRequest,
        ) -> p.Result[p.Infra.GitBoolReport]:
            """Whether a merge would leave the base tree unchanged.

            Returns:
                The resulting ``p.Result[p.Infra.GitBoolReport]``.

            """
            return FlextInfraUtilitiesGit.git_merge_is_noop(request)

        @staticmethod
        def merge_incoming_paths(
            request: p.Infra.GitRepoRequest,
        ) -> p.Result[tuple[str, ...]]:
            """List the paths an open merge brings from its merged-in side.

            Returns:
                The merged-in paths, empty when no merge is in progress.

            """
            return FlextInfraUtilitiesGit.git_merge_incoming_paths(request)

        @staticmethod
        def merge_ff_only(
            request: p.Infra.GitCommitishRequest,
        ) -> p.Result[p.Infra.GitTextReport]:
            """Fast-forward HEAD only.

            Returns:
                The resulting ``p.Result[p.Infra.GitTextReport]``.

            """
            return FlextInfraUtilitiesGit.git_merge_ff_only(request)

        @staticmethod
        def merge_no_edit(
            request: p.Infra.GitCommitishRequest,
        ) -> p.Result[p.Infra.GitTextReport]:
            """Merge ``commitish`` into HEAD with an explicit merge commit.

            Returns:
                The resulting ``p.Result[p.Infra.GitTextReport]``.

            """
            return FlextInfraUtilitiesGit.git_merge_no_edit(request)

        @staticmethod
        def last_activity(
            request: p.Infra.GitRepoRequest,
        ) -> p.Result[p.Infra.GitTimestampReport]:
            """Newest HEAD commit or HEAD move of one worktree.

            Returns:
                The resulting ``p.Result[p.Infra.GitTimestampReport]``.

            """
            return FlextInfraUtilitiesGit.git_last_activity(request)

    class GitHistory(GitPortDefaults):
        """Read-only Git history facts: published default, merge-base, log, blob."""

        @classmethod
        def blob_at(cls, repo_root: Path, ref: str, path: str) -> p.Result[bytes]:
            """Read the exact bytes one path holds at one ref.

            Returns:
                The blob bytes, or the failure when the ref holds no such path.

            """
            return FlextInfraUtilitiesGit.git_blob_at(
                repo_root,
                ref,
                path,
                timeout=cls.git_port_timeout(),
            )

        @classmethod
        def tree_mode(cls, repo_root: Path, ref: str, path: str) -> p.Result[str]:
            """Read the Git file mode one path holds at one ref.

            Returns:
                The octal mode (``100644``, ``100755``, ``120000``...), ``""``
                when the ref holds no such path, or the probe failure.

            """
            return FlextInfraUtilitiesGit.git_tree_mode(
                repo_root,
                ref,
                path,
                timeout=cls.git_port_timeout(),
            )

        @staticmethod
        def published_default_branch(repo_root: Path, remote: str) -> p.Result[str]:
            """Read the default branch one remote publishes, from the remote itself.

            Returns:
                The published default branch name, or the probe failure.

            """
            return FlextInfraUtilitiesGit.git_remote_head(repo_root, remote, live=True)

        @staticmethod
        def merge_base(repo_root: Path, left: str, right: str) -> p.Result[str]:
            """Read the merge-base of two commits; empty when histories share none.

            Returns:
                The merge-base oid, ``""`` for unrelated histories, or the failure.

            """
            return FlextInfraUtilitiesGit.git_merge_base(repo_root, left, right)

        @staticmethod
        def reflog_commits(
            repo_root: Path,
            reference: str,
        ) -> p.Result[tuple[str, ...]]:
            """List both sides of every move one reference's reflog records.

            The pinned Git owner retires a branch only while every commit its
            reflog holds survives in another ref; the sweep reads the same
            entries so it can preserve them first. Git resolves the log path,
            so a linked worktree reads the shared storage, and an absent log is
            an empty history, never a failure.

            Returns:
                The distinct old and new commits of the reflog, in file order.

            """
            return FlextInfraUtilitiesGit.git_reflog_commits(repo_root, reference)

        @staticmethod
        def commits_between(
            repo_root: Path, base: str, tip: str
        ) -> p.Result[tuple[tuple[str, str], ...]]:
            """List ``(oid, subject)`` of the commits ``tip`` has beyond ``base``.

            Returns:
                The commits newest first, or the failure.

            """
            return FlextInfraUtilitiesGit.git_commits_between(repo_root, base, tip)

    class GitIndexOps(GitPortDefaults):
        """Index and branch publication operations (Git adapter part)."""

        @staticmethod
        def submodule_update(
            request: p.Infra.GitRefRequest,
        ) -> p.Result[p.Infra.GitBoolReport]:
            """Check one declared member out at its recorded gitlink.

            Returns:
                The resulting ``p.Result[p.Infra.GitBoolReport]``.

            """
            return FlextInfraUtilitiesGit.git_submodule_init(request)

        @staticmethod
        def conflicted_paths(
            request: p.Infra.GitRepoRequest,
        ) -> p.Result[tuple[str, ...]]:
            """List the unmerged paths of an open merge.

            Returns:
                The resulting ``p.Result[tuple[str, ...]]``.

            """
            return FlextInfraUtilitiesGit.git_conflicted_paths(request)

        @staticmethod
        def merge_abort(
            request: p.Infra.GitRepoRequest,
        ) -> p.Result[p.Infra.GitBoolReport]:
            """Abort the open merge, restoring the pre-merge state.

            Returns:
                The resulting ``p.Result[p.Infra.GitBoolReport]``.

            """
            return FlextInfraUtilitiesGit.git_merge_abort(request)

        @staticmethod
        def checkout_theirs(
            request: p.Infra.GitPathsRequest,
        ) -> p.Result[p.Infra.GitBoolReport]:
            """Take the merged-in side of conflicted paths.

            Returns:
                The resulting ``p.Result[p.Infra.GitBoolReport]``.

            """
            return FlextInfraUtilitiesGit.git_checkout_theirs(request)

        @staticmethod
        def merge_conclude(
            request: p.Infra.GitPathsRequest,
        ) -> p.Result[p.Infra.GitBoolReport]:
            """Stage paths as they stand and commit the open merge.

            Returns:
                The resulting ``p.Result[p.Infra.GitBoolReport]``.

            """
            return FlextInfraUtilitiesGit.git_merge_conclude(request)

        @staticmethod
        def add_paths(
            request: p.Infra.GitPathsRequest,
        ) -> p.Result[p.Infra.GitBoolReport]:
            """Stage exact paths into one repository's index.

            Returns:
                The resulting ``p.Result[p.Infra.GitBoolReport]``.

            """
            return FlextInfraUtilitiesGit.git_add_paths(request)

        @staticmethod
        def has_staged_changes(
            request: p.Infra.GitRepoRequest,
        ) -> p.Result[p.Infra.GitBoolReport]:
            """Report whether one repository's index holds staged changes.

            Returns:
                The resulting ``p.Result[p.Infra.GitBoolReport]``.

            """
            return FlextInfraUtilitiesGit.git_has_staged_changes(request)

        @staticmethod
        def commit(
            request: p.Infra.GitCommitRequest,
        ) -> p.Result[p.Infra.GitOidReport]:
            """Create one commit from the staged index.

            Returns:
                The resulting ``p.Result[p.Infra.GitOidReport]``.

            """
            return FlextInfraUtilitiesGit.git_commit(request)

        @classmethod
        def commit_tree(
            cls,
            repo_root: Path,
            tree: str,
            parents: tuple[str, ...],
            message: str,
        ) -> p.Result[str]:
            """Create a commit object for one tree and parents; no ref moves.

            Returns:
                The new commit oid, or the Git failure.

            """
            return FlextInfraUtilitiesGit.git_commit_tree(
                repo_root,
                tree,
                parents,
                message,
                timeout=cls.git_port_timeout(),
            )

        @staticmethod
        def push_upstream(
            request: p.Infra.GitPushRequest,
        ) -> p.Result[p.Infra.GitTextReport]:
            """Push one branch to its upstream remote.

            Returns:
                The resulting ``p.Result[p.Infra.GitTextReport]``.

            """
            return FlextInfraUtilitiesGit.git_push_upstream(request)

        @staticmethod
        def create_branch(
            request: p.Infra.GitBranchCreateRequest,
        ) -> p.Result[p.Infra.GitBoolReport]:
            """Create one branch, optionally switching to it.

            Returns:
                The resulting ``p.Result[p.Infra.GitBoolReport]``.

            """
            return FlextInfraUtilitiesGit.git_create_branch(request)

        @staticmethod
        def switch_branch(
            request: p.Infra.GitBranchRequest,
        ) -> p.Result[p.Infra.GitBoolReport]:
            """Switch the worktree to an existing branch.

            Returns:
                The resulting ``p.Result[p.Infra.GitBoolReport]``.

            """
            return FlextInfraUtilitiesGit.git_switch_branch(request)

        @staticmethod
        def delete_remote_branch(
            request: p.Infra.GitRemoteBranchRequest,
        ) -> p.Result[p.Infra.GitBoolReport]:
            """Delete one remote branch leased on its observed tip.

            Returns:
                The resulting ``p.Result[p.Infra.GitBoolReport]``.

            """
            return FlextInfraUtilitiesGit.git_delete_remote_branch(request)

    @staticmethod
    def git_attribute_pattern(path: str) -> str:
        """Encode one literal path with Git's glob escaping and C quoting.

        Returns:
            The resulting ``str``.

        """
        literal = (
            path
            .replace("\\", "\\\\")
            .replace("*", "\\*")
            .replace("?", "\\?")
            .replace("[", "\\[")
        )
        quoted = "".join(
            chr(byte)
            if chr(byte).isascii()
            and chr(byte).isprintable()
            and chr(byte) not in {'"', "\\"}
            else f"\\{byte:03o}"
            for byte in literal.encode("utf-8")
        )
        return f'"{quoted}"'


__all__: list[str] = ["FlextInfraUtilitiesGit"]
