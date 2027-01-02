# AUTO-GENERATED FILE — Regenerate with: make check
"""Public Git utilities facet for ``u.Infra`` (composed into utilities FLEXT).

Private GitPython parts live under ``_utilities/_git/``. Consumers use
``from flext_infra import u`` only — never import this module or ``_git``.

The composing owner imports its bases from their declaring lazy package.
It does not resolve them through the aggregate utilities facade.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_infra import c

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence
    from contextlib import AbstractContextManager
    from pathlib import Path

    from flext_infra import p


class _FlextInfraUtilitiesGitAttestation:
    """Calls to ``FlextInfraUtilitiesGitAttestation``."""

    @staticmethod
    def gate_receipt_sign(
        lane: Path,
        receipt: Path,
        tree: str,
    ) -> p.Result[p.Infra.GateReceiptDocument]:
        """Sign the exact bytes of one clean receipt with the native SSH signing key.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitAttestation

        part = FlextInfraUtilitiesGitAttestation
        return part.gate_receipt_sign(lane, receipt, tree)

    @staticmethod
    def gate_receipts_verify(
        documents: Sequence[p.Infra.GateReceiptDocument],
        tree: str | None,
        *,
        allowed_signers: Path,
        target: p.Infra.GitCommitishRequest,
        gates: tuple[str, ...] = c.Infra.GATE_ATTESTATION_REQUIRED_GATES,
    ) -> p.Result[tuple[p.Infra.GateReceiptDocument, ...]]:
        """Prove every gate of one tree, repository and commit from signed receipts.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitAttestation

        part = FlextInfraUtilitiesGitAttestation
        return part.gate_receipts_verify(
            documents, tree, allowed_signers=allowed_signers, target=target, gates=gates
        )

    @staticmethod
    def git_begin_gate_capture(
        request: p.Infra.GateCaptureBeginRequest,
        *,
        inputs: p.Infra.CodegenInputs,
    ) -> p.Result[p.Infra.GateCaptureStart]:
        """Inspect the candidate before its original producer executes.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitAttestation

        part = FlextInfraUtilitiesGitAttestation
        return part.git_begin_gate_capture(request, inputs=inputs)

    @staticmethod
    def git_capture_gate(
        request: p.Infra.GateCaptureRequest,
        *,
        inputs: p.Infra.CodegenInputs,
        load_inputs: Callable[[Path], p.Result[p.Infra.CodegenInputs]],
        read_runtime_identity: Callable[[Sequence[str]], p.Result[str]],
    ) -> p.Result[p.Infra.GateCaptureReport]:
        """Execute the original checker once and retain its native evidence.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitAttestation

        part = FlextInfraUtilitiesGitAttestation
        return part.git_capture_gate(
            request,
            inputs=inputs,
            load_inputs=load_inputs,
            read_runtime_identity=read_runtime_identity,
        )

    @staticmethod
    def git_capture_report_bindings(
        root: Path,
        paths: tuple[tuple[Path, c.Infra.GateEvidenceReportKind], ...],
    ) -> p.Result[tuple[p.Infra.GateReportEvidence, ...]]:
        """Capture producer-owned report bytes through the atomic read owner.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitAttestation

        part = FlextInfraUtilitiesGitAttestation
        return part.git_capture_report_bindings(root, paths)

    @staticmethod
    def git_finish_gate_capture(
        request: p.Infra.GateCaptureFinishRequest,
        *,
        inputs: p.Result[p.Infra.CodegenInputs],
    ) -> p.Result[p.Infra.GateCaptureReport]:
        """Publish original native facts without rerunning or accepting the stage.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitAttestation

        part = FlextInfraUtilitiesGitAttestation
        return part.git_finish_gate_capture(request, inputs=inputs)

    @staticmethod
    def git_revision_tree(lane: Path, revision: str) -> p.Result[str]:
        """Resolve one revision to the tree object it names.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitAttestation

        part = FlextInfraUtilitiesGitAttestation
        return part.git_revision_tree(lane, revision)

    @staticmethod
    def git_signing_identity(
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[p.Infra.GitSigningIdentityReport]:
        """Read only native signing references and their effective provenance.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitAttestation

        part = FlextInfraUtilitiesGitAttestation
        return part.git_signing_identity(request)


class _FlextInfraUtilitiesGitMutationScope:
    """Calls to ``FlextInfraUtilitiesGitMutationScope``."""

    @staticmethod
    def git_mutation_scope(
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[p.Infra.GitMutationScope]:
        """Reject malformed declared Git roots; marker-free roots remain file scopes.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitMutationScope

        part = FlextInfraUtilitiesGitMutationScope
        return part.git_mutation_scope(request)

    @staticmethod
    def mutation_lock_path(root: Path) -> p.Result[Path]:
        """Locate the file-change lease shared by short writers of ``root``.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitMutationScope

        part = FlextInfraUtilitiesGitMutationScope
        return part.mutation_lock_path(root)


class _FlextInfraUtilitiesGitRepo:
    """Calls to ``FlextInfraUtilitiesGitRepo``."""

    @staticmethod
    def refresh_binary() -> p.Result[bool]:
        """Point GitPython at the absolute path of the canonical git binary.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitRepo

        part = FlextInfraUtilitiesGitRepo
        return part.refresh_binary()


class _FlextInfraUtilitiesGitRequirementSource:
    """Calls to ``FlextInfraUtilitiesGitRequirementSource``."""

    @staticmethod
    def canonical_https_url(url: str) -> p.Result[str]:
        """Canonicalize one Git remote URL to its HTTPS form, fail loud.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitRequirementSource

        part = FlextInfraUtilitiesGitRequirementSource
        return part.canonical_https_url(url)

    @staticmethod
    def declared_git_source(requirement: str) -> p.Result[tuple[str, str]]:
        """Parse one requirement's declared direct Git source.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitRequirementSource

        part = FlextInfraUtilitiesGitRequirementSource
        return part.declared_git_source(requirement)

    @staticmethod
    def ref_is_commit(ref: str) -> bool:
        """Whether one Git ref names a commit rather than an integration line.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitRequirementSource

        part = FlextInfraUtilitiesGitRequirementSource
        return part.ref_is_commit(ref)


class _FlextInfraUtilitiesGitScope:
    """Calls to ``FlextInfraUtilitiesGitScope``."""

    @staticmethod
    def git_files_matching(
        root: Path,
        *,
        includes: Sequence[str],
        excludes: Sequence[str] = (),
    ) -> p.Result[Sequence[Path]]:
        """Select Git-visible files under ``root``: tracked, untracked, never ignored.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitScope

        part = FlextInfraUtilitiesGitScope
        return part.git_files_matching(root, includes=includes, excludes=excludes)

    @staticmethod
    def git_repo_root(scope_root: str) -> str | None:
        """Return the enclosing Git worktree root, or ``None`` outside any worktree.

        The part documents the rest.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitScope

        part = FlextInfraUtilitiesGitScope
        return part.git_repo_root(scope_root)

    @staticmethod
    def git_scope_facts() -> p.Infra.GitScopeFacts:
        """Open the Git scope facts one read-only invocation shares.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitScope

        part = FlextInfraUtilitiesGitScope
        return part.git_scope_facts()

    @staticmethod
    def git_source_scope_paths(scope_root: Path) -> tuple[Path, ...] | None:
        """Inventory tracked and unpublished source paths without following links.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitScope

        part = FlextInfraUtilitiesGitScope
        return part.git_source_scope_paths(scope_root)

    @staticmethod
    def git_tracked_repo_relative_paths(repo_root: str) -> Sequence[str]:
        """Return literal index and dirty paths, preserving every filename byte.

        The part documents the rest.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitScope

        part = FlextInfraUtilitiesGitScope
        return part.git_tracked_repo_relative_paths(repo_root)

    @staticmethod
    def git_tracked_scope_paths(scope_root: Path) -> Sequence[Path] | None:
        """Return tracked files under one scope as absolute paths when Git is active.

        The part documents the rest.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitScope

        part = FlextInfraUtilitiesGitScope
        return part.git_tracked_scope_paths(scope_root)

    @staticmethod
    def git_tracked_scope_relative_paths(scope_root: str) -> Sequence[str] | None:
        """Return tracked paths relative to ``scope_root``; ``None`` outside Git.

        The part documents the rest.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitScope

        part = FlextInfraUtilitiesGitScope
        return part.git_tracked_scope_relative_paths(scope_root)

    @staticmethod
    def git_tracked_top_level_dir_names(scope_root: Path) -> frozenset[str] | None:
        """Return tracked top-level directory names under one scope when Git is active.

        The part documents the rest.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitScope

        part = FlextInfraUtilitiesGitScope
        return part.git_tracked_top_level_dir_names(scope_root)

    @staticmethod
    def scope_relative_paths(
        scope_root: str,
        repo_root: str,
        repo_relative_paths: Sequence[str],
    ) -> Sequence[str]:
        """Project repository-relative tracked paths onto one scope.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitScope

        part = FlextInfraUtilitiesGitScope
        return part.scope_relative_paths(scope_root, repo_root, repo_relative_paths)


class _FlextInfraUtilitiesGitSemanticIdentity:
    """Calls to ``FlextInfraUtilitiesGitSemanticIdentity``."""

    @staticmethod
    def exact_worktree_git_dir(requested: Path) -> p.Result[Path]:
        """Authenticate an exact checkout's control directory, not its inventory.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticIdentity

        part = FlextInfraUtilitiesGitSemanticIdentity
        return part.exact_worktree_git_dir(requested)

    @staticmethod
    def exact_worktree_root(
        requested: Path,
        *,
        include_status: bool = False,
    ) -> p.Result[p.Infra.GitIdentityReport]:
        """Reject Git parent discovery and unregistered nesting under a root.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticIdentity

        part = FlextInfraUtilitiesGitSemanticIdentity
        return part.exact_worktree_root(requested, include_status=include_status)

    @staticmethod
    def git_identity(
        request: p.Infra.GitRepoRequest,
        *,
        include_status: bool = True,
        include_topology: bool = True,
    ) -> p.Result[p.Infra.GitIdentityReport]:
        """Return consolidated Git identity for one repository path.

        The part documents the rest.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticIdentity

        part = FlextInfraUtilitiesGitSemanticIdentity
        return part.git_identity(
            request, include_status=include_status, include_topology=include_topology
        )

    @staticmethod
    def git_is_inside_work_tree(
        request: p.Infra.GitRepoRequest,
        *,
        search_parent_directories: bool = True,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Return whether ``repo_root`` sits inside a Git work tree.

        The part documents the rest.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticIdentity

        part = FlextInfraUtilitiesGitSemanticIdentity
        return part.git_is_inside_work_tree(
            request, search_parent_directories=search_parent_directories
        )

    @staticmethod
    def git_shell_checkout_walk() -> str:
        """Emit Bash for checkout discovery without bootstrapping Python in hooks.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticIdentity

        part = FlextInfraUtilitiesGitSemanticIdentity
        return part.git_shell_checkout_walk()


class _FlextInfraUtilitiesGitSemanticIndex:
    """Calls to ``FlextInfraUtilitiesGitSemanticIndex``."""

    @staticmethod
    def git_committed_directory_blobs(
        repo_root: Path,
        relative_dir: str,
        *,
        revision: str = c.Infra.GIT_HEAD,
    ) -> p.Result[Mapping[str, bytes]]:
        """Read every blob directly under ``relative_dir`` at a native revision.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticIndex

        part = FlextInfraUtilitiesGitSemanticIndex
        return part.git_committed_directory_blobs(
            repo_root, relative_dir, revision=revision
        )

    @staticmethod
    def git_head_numstat(
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[p.Infra.GitNumstatReport]:
        """Capture HEAD subject and ``HEAD~1..HEAD`` numstat.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticIndex

        part = FlextInfraUtilitiesGitSemanticIndex
        return part.git_head_numstat(request)

    @staticmethod
    def git_index_gitlink_paths(repository_root: Path) -> p.Result[Sequence[str]]:
        """Return every path the index records as a gitlink (mode ``160000``).

        The part documents the rest.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticIndex

        part = FlextInfraUtilitiesGitSemanticIndex
        return part.git_index_gitlink_paths(repository_root)

    @staticmethod
    def git_staged_gitlink_oid(
        request: p.Infra.GitRefRequest,
    ) -> p.Result[p.Infra.GitOidReport]:
        """Return the gitlink OID the index records for one submodule path.

        The part documents the rest.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticIndex

        part = FlextInfraUtilitiesGitSemanticIndex
        return part.git_staged_gitlink_oid(request)

    @staticmethod
    def git_update_index_gitlink(
        request: p.Infra.GitUpdateIndexGitlinkRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Stage one gitlink (mode 160000) into the index.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticIndex

        part = FlextInfraUtilitiesGitSemanticIndex
        return part.git_update_index_gitlink(request)


class _FlextInfraUtilitiesGitSemanticLane:
    """Calls to ``FlextInfraUtilitiesGitSemanticLane``."""

    @staticmethod
    def git_lane_trailer(
        request: p.Infra.GitRemoteBranchRequest,
        base: str,
        key: str,
        *,
        refresh: bool = True,
    ) -> p.Result[str]:
        """Read the newest ``key`` trailer among what the lane adds to ``base``.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticLane

        part = FlextInfraUtilitiesGitSemanticLane
        return part.git_lane_trailer(request, base, key, refresh=refresh)

    @staticmethod
    def git_publish_lane(
        request: p.Infra.GitLaneRequest,
        produce: Callable[[], p.Result[bool]],
        *,
        replay: Mapping[str, Callable[[bytes], p.Result[bytes]]] | None = None,
    ) -> p.Result[bool]:
        """Carry what ``produce`` writes from ``base`` to a pull request on ``branch``.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticLane

        part = FlextInfraUtilitiesGitSemanticLane
        return part.git_publish_lane(request, produce, replay=replay)


class _FlextInfraUtilitiesGitSemanticPaths:
    """Calls to ``FlextInfraUtilitiesGitSemanticPaths``."""

    @staticmethod
    def git_add_paths(
        request: p.Infra.GitPathsRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Stage multiple paths, including deletions, via ``git add --force --all``.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticPaths

        part = FlextInfraUtilitiesGitSemanticPaths
        return part.git_add_paths(request)

    @staticmethod
    def git_base_declares_projection(root: Path, path: str) -> p.Result[bool]:
        """Read whether the incoming side of a conflict declares itself whole.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticPaths

        part = FlextInfraUtilitiesGitSemanticPaths
        return part.git_base_declares_projection(root, path)

    @staticmethod
    def git_capture_index_file(
        request: p.Infra.GitRelativePathRequest,
    ) -> p.Result[p.Infra.GitIndexFileState]:
        """Read one stage-zero entry and its immutable blob without staging.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticPaths

        part = FlextInfraUtilitiesGitSemanticPaths
        return part.git_capture_index_file(request)

    @staticmethod
    def git_command_interrupted(error: BaseException | None, signum: int) -> bool:
        """Return whether Git was terminated by the specified signal."""
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticPaths

        part = FlextInfraUtilitiesGitSemanticPaths
        return part.git_command_interrupted(error, signum)

    @staticmethod
    def git_commit(
        request: p.Infra.GitCommitRequest,
    ) -> p.Result[p.Infra.GitOidReport]:
        """Commit the staged tree with the requested Git hook policy.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticPaths

        part = FlextInfraUtilitiesGitSemanticPaths
        return part.git_commit(request)

    @staticmethod
    def git_init(
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Initialize a new Git repository at ``repo_root``.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticPaths

        part = FlextInfraUtilitiesGitSemanticPaths
        return part.git_init(request)

    @staticmethod
    def git_is_ignored(
        request: p.Infra.GitRelativePathRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Check ignore rules against the current index, including linked worktrees.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticPaths

        part = FlextInfraUtilitiesGitSemanticPaths
        return part.git_is_ignored(request)

    @staticmethod
    def git_is_tracked(
        request: p.Infra.GitRelativePathRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Return whether a relative path is git-tracked.

        The part documents the rest.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticPaths

        part = FlextInfraUtilitiesGitSemanticPaths
        return part.git_is_tracked(request)

    @staticmethod
    def git_mv_path(
        request: p.Infra.GitPathPairRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Move a tracked path with ``git mv``.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticPaths

        part = FlextInfraUtilitiesGitSemanticPaths
        return part.git_mv_path(request)

    @staticmethod
    def git_path_has_history(
        request: p.Infra.GitRelativePathRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Report whether any native repository ref contains the declared path.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticPaths

        part = FlextInfraUtilitiesGitSemanticPaths
        return part.git_path_has_history(request)

    @staticmethod
    def git_restore_paths(
        request: p.Infra.GitCheckoutPathsRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Restore tracked paths from the index, or reset them to HEAD.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticPaths

        part = FlextInfraUtilitiesGitSemanticPaths
        return part.git_restore_paths(request)

    @staticmethod
    def git_retire_index_file(
        request: p.Infra.GitIndexRetirementRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Retire an exact entry after reading it under Git's native write lock.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticPaths

        part = FlextInfraUtilitiesGitSemanticPaths
        return part.git_retire_index_file(request)

    @staticmethod
    def git_tracked_inventory(
        root: Path,
    ) -> p.Result[tuple[tuple[p.Infra.GitWorktreeIndexEntry, ...], frozenset[str]]]:
        """Read tracked entries and classify text in the same checkout scope.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticPaths

        part = FlextInfraUtilitiesGitSemanticPaths
        return part.git_tracked_inventory(root)

    @staticmethod
    def git_verify_replay(
        root: Path,
        path: str,
        render: Callable[[bytes], p.Result[bytes]],
    ) -> p.Result[bool]:
        """Verify a deterministic lane edit before accepting the incoming file.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticPaths

        part = FlextInfraUtilitiesGitSemanticPaths
        return part.git_verify_replay(root, path, render)


class _FlextInfraUtilitiesGitSemanticPublish:
    """Calls to ``FlextInfraUtilitiesGitSemanticPublish``."""

    @staticmethod
    def git_adopt_merge_candidate(
        request: p.Infra.GitMergeAdoptionRequest,
    ) -> p.Result[p.Infra.GitOidReport]:
        """Publish a qualified merge while preserving unrelated staged work.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticPublish

        part = FlextInfraUtilitiesGitSemanticPublish
        return part.git_adopt_merge_candidate(request)

    @staticmethod
    def git_checkout_theirs(
        request: p.Infra.GitPathsRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Take the merged-in side of conflicted ``paths`` in the worktree.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticPublish

        part = FlextInfraUtilitiesGitSemanticPublish
        return part.git_checkout_theirs(request)

    @staticmethod
    def git_conflicted_paths(
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[tuple[str, ...]]:
        """List the unmerged paths of an open merge.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticPublish

        part = FlextInfraUtilitiesGitSemanticPublish
        return part.git_conflicted_paths(request)

    @staticmethod
    def git_create_branch(
        request: p.Infra.GitBranchCreateRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Create a new branch at ``start``; an existing name is refused.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticPublish

        part = FlextInfraUtilitiesGitSemanticPublish
        return part.git_create_branch(request)

    @staticmethod
    def git_delete_ref(
        request: p.Infra.GitDeleteRefRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """CAS-delete a ref when it still points at ``expected_oid``.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticPublish

        part = FlextInfraUtilitiesGitSemanticPublish
        return part.git_delete_ref(request)

    @staticmethod
    def git_delete_remote_branch(
        request: p.Infra.GitRemoteBranchRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Delete one remote branch, leased on ``expected_oid`` when given.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticPublish

        part = FlextInfraUtilitiesGitSemanticPublish
        return part.git_delete_remote_branch(request)

    @staticmethod
    def git_fetch_origin(
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Fetch from origin.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticPublish

        part = FlextInfraUtilitiesGitSemanticPublish
        return part.git_fetch_origin(request)

    @staticmethod
    def git_fetch_remote(
        request: p.Infra.GitRemoteRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Fetch one named remote, pruning remote-tracking refs it deleted.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticPublish

        part = FlextInfraUtilitiesGitSemanticPublish
        return part.git_fetch_remote(request)

    @staticmethod
    def git_fetch_remote_branch(
        request: p.Infra.GitRemoteBranchRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Fetch one branch of one named remote; a branch it lacks is a failure.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticPublish

        part = FlextInfraUtilitiesGitSemanticPublish
        return part.git_fetch_remote_branch(request)

    @staticmethod
    def git_merge_abort(
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Abort the open merge, restoring the pre-merge worktree and index.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticPublish

        part = FlextInfraUtilitiesGitSemanticPublish
        return part.git_merge_abort(request)

    @staticmethod
    def git_merge_conclude(
        request: p.Infra.GitPathsRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Stage ``paths`` as they stand and commit the open merge.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticPublish

        part = FlextInfraUtilitiesGitSemanticPublish
        return part.git_merge_conclude(request)

    @staticmethod
    def git_merge_ff_only(
        request: p.Infra.GitCommitishRequest,
    ) -> p.Result[p.Infra.GitTextReport]:
        """Fast-forward HEAD to ``commitish``; anything else is refused.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticPublish

        part = FlextInfraUtilitiesGitSemanticPublish
        return part.git_merge_ff_only(request)

    @staticmethod
    def git_merge_incoming_paths(
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[tuple[str, ...]]:
        """List the paths an open merge brings from its merged-in side.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticPublish

        part = FlextInfraUtilitiesGitSemanticPublish
        return part.git_merge_incoming_paths(request)

    @staticmethod
    def git_merge_no_edit(
        request: p.Infra.GitCommitishRequest,
        *,
        prepare_only: bool = False,
    ) -> p.Result[p.Infra.GitTextReport]:
        """Merge ``commitish`` into HEAD with ``--no-ff``.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticPublish

        part = FlextInfraUtilitiesGitSemanticPublish
        return part.git_merge_no_edit(request, prepare_only=prepare_only)

    @staticmethod
    def git_push_upstream(
        request: p.Infra.GitPushRequest,
    ) -> p.Result[p.Infra.GitTextReport]:
        """Push ``source`` to ``remote`` as ``refs/heads/<branch>`` with ``-u``.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticPublish

        part = FlextInfraUtilitiesGitSemanticPublish
        return part.git_push_upstream(request)

    @staticmethod
    def git_remote_url(
        request: p.Infra.GitRemoteUrlRequest,
    ) -> p.Result[p.Infra.GitTextReport]:
        """Resolve ``remote get-url <remote>`` as a text report.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticPublish

        part = FlextInfraUtilitiesGitSemanticPublish
        return part.git_remote_url(request)

    @staticmethod
    def git_switch_branch(
        request: p.Infra.GitBranchRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Switch the worktree to an existing branch; local changes block it.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticPublish

        part = FlextInfraUtilitiesGitSemanticPublish
        return part.git_switch_branch(request)


class _FlextInfraUtilitiesGitSemanticRefs:
    """Calls to ``FlextInfraUtilitiesGitSemanticRefs``."""

    @staticmethod
    def git_check_branch_format(
        request: p.Infra.GitBranchRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Validate a branch name with ``git check-ref-format --branch``.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticRefs

        part = FlextInfraUtilitiesGitSemanticRefs
        return part.git_check_branch_format(request)

    @staticmethod
    def git_current_branch(
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[p.Infra.GitTextReport]:
        """Resolve the current non-detached branch name.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticRefs

        part = FlextInfraUtilitiesGitSemanticRefs
        return part.git_current_branch(request)

    @staticmethod
    def git_is_ancestor(
        request: p.Infra.GitAncestryRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Return whether ``ancestor`` is an ancestor of ``descendant``.

        The part documents the rest.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticRefs

        part = FlextInfraUtilitiesGitSemanticRefs
        return part.git_is_ancestor(request)

    @staticmethod
    def git_last_activity(
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[p.Infra.GitTimestampReport]:
        """Newest of the HEAD commit time and this worktree's last HEAD move.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticRefs

        part = FlextInfraUtilitiesGitSemanticRefs
        return part.git_last_activity(request)

    @staticmethod
    def git_list_worktrees(
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[p.Infra.GitWorktreeListReport]:
        """Read Git's canonical worktree registry, parsed once for every consumer.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticRefs

        part = FlextInfraUtilitiesGitSemanticRefs
        return part.git_list_worktrees(request)

    @staticmethod
    def git_merge_is_noop(
        request: p.Infra.GitMergeProbeRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Whether merging ``commitish`` into ``base`` leaves its tree unchanged.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticRefs

        part = FlextInfraUtilitiesGitSemanticRefs
        return part.git_merge_is_noop(request)

    @staticmethod
    def git_ref_exists(
        request: p.Infra.GitRefRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Return whether an exact Git ref exists (exit 0/1 only).

        The part documents the rest.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticRefs

        part = FlextInfraUtilitiesGitSemanticRefs
        return part.git_ref_exists(request)

    @staticmethod
    def git_ref_heads(
        request: p.Infra.GitRefHeadsRequest,
    ) -> p.Result[p.Infra.GitRefHeadsReport]:
        """Map every ref below ``namespace`` to its tip oid.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticRefs

        part = FlextInfraUtilitiesGitSemanticRefs
        return part.git_ref_heads(request)

    @staticmethod
    def git_ref_last_activity(
        request: p.Infra.GitCommitishRequest,
    ) -> p.Result[p.Infra.GitTimestampReport]:
        """Read the newest commit/ref movement for one explicit reference.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticRefs

        part = FlextInfraUtilitiesGitSemanticRefs
        return part.git_ref_last_activity(request)

    @staticmethod
    def git_remote_branch_oid(
        request: p.Infra.GitRemoteBranchRequest,
    ) -> p.Result[p.Infra.GitTextReport]:
        """Ask the remote itself for one branch tip; empty text means absent.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticRefs

        part = FlextInfraUtilitiesGitSemanticRefs
        return part.git_remote_branch_oid(request)

    @staticmethod
    def git_resolve_commit(
        request: p.Infra.GitCommitishRequest,
    ) -> p.Result[p.Infra.GitOidReport]:
        """Resolve a commit-ish to its commit oid, failing on a non-commit name.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticRefs

        part = FlextInfraUtilitiesGitSemanticRefs
        return part.git_resolve_commit(request)

    @staticmethod
    def git_rev_parse(
        request: p.Infra.GitCommitishRequest,
    ) -> p.Result[p.Infra.GitOidReport]:
        """Resolve an arbitrary rev-parse argument to stripped text oid.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticRefs

        part = FlextInfraUtilitiesGitSemanticRefs
        return part.git_rev_parse(request)

    @staticmethod
    def git_show_toplevel(
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[p.Infra.GitRootReport]:
        """Report the resolved top-level directory of the request's worktree.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticRefs

        part = FlextInfraUtilitiesGitSemanticRefs
        return part.git_show_toplevel(request)

    @staticmethod
    def git_stash_drop(
        request: p.Infra.GitStashDropRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Drop exactly the stash entry whose commit is ``oid``.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticRefs

        part = FlextInfraUtilitiesGitSemanticRefs
        return part.git_stash_drop(request)

    @staticmethod
    def git_stash_oids(
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[p.Infra.GitOidListReport]:
        """List the stash commits, newest (``stash@{0}``) first.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticRefs

        part = FlextInfraUtilitiesGitSemanticRefs
        return part.git_stash_oids(request)

    @staticmethod
    def git_superproject_working_tree(
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[p.Infra.GitTextReport]:
        """Capture ``rev-parse --show-superproject-working-tree`` stdout.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticRefs

        part = FlextInfraUtilitiesGitSemanticRefs
        return part.git_superproject_working_tree(request)


class _FlextInfraUtilitiesGitSemanticSubmodule:
    """Calls to ``FlextInfraUtilitiesGitSemanticSubmodule``."""

    @staticmethod
    def flext_back_edges(
        superproject_root: Path,
    ) -> p.Result[tuple[p.Infra.DependencyEdgeSpec, ...]]:
        """Derive the dependency-group edges that close a member cycle.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticSubmodule

        part = FlextInfraUtilitiesGitSemanticSubmodule
        return part.flext_back_edges(superproject_root)

    @staticmethod
    def git_submodule_init(
        request: p.Infra.GitRefRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Initialize one declared submodule at its recorded gitlink.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticSubmodule

        part = FlextInfraUtilitiesGitSemanticSubmodule
        return part.git_submodule_init(request)

    @staticmethod
    def recorded_member_sources(
        superproject_root: Path,
    ) -> p.Result[tuple[p.Infra.DependencyCommitSourceSpec, ...]]:
        """Return each governed member's committed gitlink as a commit source.

        The part documents the rest.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticSubmodule

        part = FlextInfraUtilitiesGitSemanticSubmodule
        return part.recorded_member_sources(superproject_root)


class _FlextInfraUtilitiesGitSemanticWorktree:
    """Calls to ``FlextInfraUtilitiesGitSemanticWorktree``."""

    @staticmethod
    def git_add_lane_worktree(
        request: p.Infra.GitWorktreeAddRequest,
    ) -> p.Result[p.Infra.GitTextReport]:
        """Add a development lane worktree for an existing or new branch.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitSemanticWorktree

        part = FlextInfraUtilitiesGitSemanticWorktree
        return part.git_add_lane_worktree(request)


class _FlextInfraUtilitiesGitStateCapture:
    """Calls to ``FlextInfraUtilitiesGitStateCapture``."""

    @staticmethod
    def git_apply_worktree_checkpoint(
        checkpoint: p.Infra.GitWorktreeStateCheckpoint,
        destination_root: Path,
    ) -> p.Result[bool]:
        """Apply only retained bytes, resuming proven partial prior effects.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitStateCapture

        part = FlextInfraUtilitiesGitStateCapture
        return part.git_apply_worktree_checkpoint(checkpoint, destination_root)

    @staticmethod
    def git_cleanup_worktree_state(
        checkpoint: p.Infra.GitWorktreeStateCheckpoint,
        destination_root: Path,
        saved_commit: str,
        *,
        publication: p.Infra.GitWorktreeCheckpointPublication,
        retirement: p.Infra.GitWorktreeRetirementRequest | None = None,
    ) -> p.Result[bool]:
        """Restore owned source entries after live retention and selected retirement.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitStateCapture

        part = FlextInfraUtilitiesGitStateCapture
        return part.git_cleanup_worktree_state(
            checkpoint,
            destination_root,
            saved_commit,
            publication=publication,
            retirement=retirement,
        )


class _FlextInfraUtilitiesGitStateCheckpoint:
    """Calls to ``FlextInfraUtilitiesGitStateCheckpoint``."""

    @staticmethod
    def git_checkpoint_worktree_state(
        snapshot: p.Infra.GitWorktreeStateSnapshot,
        checkpoint_ref: str,
    ) -> p.Result[p.Infra.GitWorktreeStateCheckpoint]:
        """Create a dedicated checkpoint, or verify an identical prior receipt.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitStateCheckpoint

        part = FlextInfraUtilitiesGitStateCheckpoint
        return part.git_checkpoint_worktree_state(snapshot, checkpoint_ref)

    @staticmethod
    def git_verify_worktree_checkpoint_commit(
        checkpoint: p.Infra.GitWorktreeStateCheckpoint,
        destination_root: Path,
        saved_commit: str,
    ) -> p.Result[bool]:
        """Verify original retention and an independently saved descendant.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitStateCheckpoint

        part = FlextInfraUtilitiesGitStateCheckpoint
        return part.git_verify_worktree_checkpoint_commit(
            checkpoint, destination_root, saved_commit
        )

    @staticmethod
    def state_leases(roots: Sequence[Path]) -> AbstractContextManager[None]:
        """Hold the mutation lock of every repository while the block runs.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitStateCheckpoint

        part = FlextInfraUtilitiesGitStateCheckpoint
        return part.state_leases(roots)


class _FlextInfraUtilitiesGitStatePublication:
    """Calls to ``FlextInfraUtilitiesGitStatePublication``."""

    @staticmethod
    def git_alternate_object_directory(directory: Path) -> str:
        """Encode one Git alternate without splitting a path at list separators.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitStatePublication

        part = FlextInfraUtilitiesGitStatePublication
        return part.git_alternate_object_directory(directory)

    @staticmethod
    def git_create_checkpoint_branch(
        checkpoint: p.Infra.GitWorktreeStateCheckpoint,
        publication: p.Infra.GitWorktreeCheckpointPublication,
        branch: str,
    ) -> p.Result[bool]:
        """Create an immutable recovery alias, never switch or carry unknown WIP.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitStatePublication

        part = FlextInfraUtilitiesGitStatePublication
        return part.git_create_checkpoint_branch(checkpoint, publication, branch)

    @staticmethod
    def git_delete_checkpoint_branch(
        checkpoint: p.Infra.GitWorktreeStateCheckpoint,
        publication: p.Infra.GitWorktreeCheckpointPublication,
        branch: str,
        expected_oid: str,
    ) -> p.Result[bool]:
        """CAS-delete a remote alias while its independent checkpoint stays live.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitStatePublication

        part = FlextInfraUtilitiesGitStatePublication
        return part.git_delete_checkpoint_branch(
            checkpoint, publication, branch, expected_oid
        )

    @staticmethod
    def git_fetch_worktree_checkpoint(
        snapshot: p.Infra.GitWorktreeStateSnapshot,
        publication: p.Infra.GitWorktreeCheckpointPublication,
    ) -> p.Result[p.Infra.GitWorktreeStateCheckpoint]:
        """Recover a retained checkpoint ref after proving its exact captured content.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitStatePublication

        part = FlextInfraUtilitiesGitStatePublication
        return part.git_fetch_worktree_checkpoint(snapshot, publication)

    @staticmethod
    def git_publish_checkpoint_branch(
        checkpoint: p.Infra.GitWorktreeStateCheckpoint,
        publication: p.Infra.GitWorktreeCheckpointPublication,
        branch: str,
    ) -> p.Result[bool]:
        """Publish only an alias of the independently retained checkpoint.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitStatePublication

        part = FlextInfraUtilitiesGitStatePublication
        return part.git_publish_checkpoint_branch(checkpoint, publication, branch)

    @staticmethod
    def git_publish_worktree_checkpoint(
        checkpoint: p.Infra.GitWorktreeStateCheckpoint,
        remote: str,
    ) -> p.Result[p.Infra.GitWorktreeCheckpointPublication]:
        """Publish once by ordinary atomic push and return its exact remote proof.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitStatePublication

        part = FlextInfraUtilitiesGitStatePublication
        return part.git_publish_worktree_checkpoint(checkpoint, remote)

    @staticmethod
    def git_read_worktree_checkpoint_publication(
        repo_root: Path,
        reference: str,
        remote: str,
    ) -> p.Result[p.Infra.GitWorktreeCheckpointPublication]:
        """Read the exact checkpoint advertisement from its credential-free endpoint.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitStatePublication

        part = FlextInfraUtilitiesGitStatePublication
        return part.git_read_worktree_checkpoint_publication(
            repo_root, reference, remote
        )

    @staticmethod
    def git_reissue_worktree_checkpoint(
        checkpoint: p.Infra.GitWorktreeStateCheckpoint,
    ) -> p.Result[p.Infra.GitWorktreeStateCheckpoint]:
        """Retain a legacy capture's exact layers under the public message.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitStatePublication

        part = FlextInfraUtilitiesGitStatePublication
        return part.git_reissue_worktree_checkpoint(checkpoint)

    @staticmethod
    def git_verify_checkpoint_history(
        repo_root: Path,
        revision: str,
        *,
        borrowed: Path | None = None,
    ) -> p.Result[bool]:
        """Check all visible ancestors of an exact commit for private snapshots.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitStatePublication

        part = FlextInfraUtilitiesGitStatePublication
        return part.git_verify_checkpoint_history(
            repo_root, revision, borrowed=borrowed
        )

    @staticmethod
    def git_verify_worktree_checkpoint_publication(
        checkpoint: p.Infra.GitWorktreeStateCheckpoint,
        publication: p.Infra.GitWorktreeCheckpointPublication,
    ) -> p.Result[bool]:
        """Revalidate endpoint identity and retained remote reference without writes.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitStatePublication

        part = FlextInfraUtilitiesGitStatePublication
        return part.git_verify_worktree_checkpoint_publication(checkpoint, publication)


class _FlextInfraUtilitiesGitStateSnapshot:
    """Calls to ``FlextInfraUtilitiesGitStateSnapshot``."""

    @staticmethod
    def git_snapshot_worktree_state(
        request: p.Infra.GitWorktreeStateRequest,
    ) -> p.Result[p.Infra.GitWorktreeStateSnapshot]:
        """Measure owned index entries and raw files, without writing Git objects.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitStateSnapshot

        part = FlextInfraUtilitiesGitStateSnapshot
        return part.git_snapshot_worktree_state(request)

    @staticmethod
    def git_verify_worktree_state(
        snapshot: p.Infra.GitWorktreeStateSnapshot,
        destination_root: Path,
    ) -> p.Result[bool]:
        """Return false for layer differences, fail on foreign identity or read errors.

        The part documents the rest.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitStateSnapshot

        part = FlextInfraUtilitiesGitStateSnapshot
        return part.git_verify_worktree_state(snapshot, destination_root)

    @staticmethod
    def state_expected_head(
        snapshot: p.Infra.GitWorktreeStateSnapshot,
        root: Path,
    ) -> str:
        """Return the commit ``root`` must stand on for this capture.

        The part documents the rest.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitStateSnapshot

        part = FlextInfraUtilitiesGitStateSnapshot
        return part.state_expected_head(snapshot, root)

    @staticmethod
    def state_index_entries(output: str) -> tuple[p.Infra.GitWorktreeIndexEntry, ...]:
        """Parse the NUL-delimited stage listing shared by capture and scans.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitStateSnapshot

        part = FlextInfraUtilitiesGitStateSnapshot
        return part.state_index_entries(output)

    @staticmethod
    def state_snapshot_index(
        root: Path,
        paths: Sequence[Path],
        *,
        index_file: Path | None = None,
    ) -> tuple[p.Infra.GitWorktreeIndexEntry, ...]:
        """Read the exact stage-zero index entries for the requested paths.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitStateSnapshot

        part = FlextInfraUtilitiesGitStateSnapshot
        return part.state_snapshot_index(root, paths, index_file=index_file)


class _FlextInfraUtilitiesGitStateTrees:
    """Calls to ``FlextInfraUtilitiesGitStateTrees``."""

    @staticmethod
    def state_index_update(
        root: Path,
        removed: Sequence[Path],
        entries: Sequence[p.Infra.GitWorktreeIndexEntry],
        *,
        index_file: Path | None = None,
    ) -> None:
        """Apply removals and additions to the index selected by ``index_file``."""
        from flext_infra._utilities._git import FlextInfraUtilitiesGitStateTrees

        part = FlextInfraUtilitiesGitStateTrees
        part.state_index_update(root, removed, entries, index_file=index_file)

    @staticmethod
    def state_publication_index(
        root: Path,
        base: str,
        paths: Sequence[Path],
        entries: Sequence[p.Infra.GitWorktreeIndexEntry],
    ) -> AbstractContextManager[Path]:
        """Select an isolated index containing only the explicit scoped effects.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitStateTrees

        part = FlextInfraUtilitiesGitStateTrees
        return part.state_publication_index(root, base, paths, entries)


class _FlextInfraUtilitiesGitWorktreeDiscovery:
    """Calls to ``FlextInfraUtilitiesGitWorktreeDiscovery``."""

    @staticmethod
    def git_remote_identity(url: str) -> str:
        """Normalize remotes to owner/repo identity across HTTPS, SSH, and aliases.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitWorktreeDiscovery

        part = FlextInfraUtilitiesGitWorktreeDiscovery
        return part.git_remote_identity(url)

    @staticmethod
    def git_submodule_paths(repository_root: Path) -> p.Result[Sequence[Path]]:
        """Resolve every initialized recursive submodule path.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitWorktreeDiscovery

        part = FlextInfraUtilitiesGitWorktreeDiscovery
        return part.git_submodule_paths(repository_root)


class _FlextInfraUtilitiesGitWorktreeFacts:
    """Calls to ``FlextInfraUtilitiesGitWorktreeFacts``."""

    @staticmethod
    def collect_worktree_facts(
        query: p.Infra.WorktreeFactsQuery,
    ) -> tuple[tuple[p.Infra.WorktreeFact, ...], tuple[p.Infra.PruneAction, ...]]:
        """Measure every registered worktree and plan stale-deps pruning.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitWorktreeFacts

        part = FlextInfraUtilitiesGitWorktreeFacts
        return part.collect_worktree_facts(query)

    @staticmethod
    def git_registered_worktrees_fs(
        repository_root: Path,
    ) -> tuple[tuple[Path, str], ...]:
        """Resolve registered worktrees from ``.git/worktrees`` without Git.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitWorktreeFacts

        part = FlextInfraUtilitiesGitWorktreeFacts
        return part.git_registered_worktrees_fs(repository_root)

    @staticmethod
    def worktrees_report(
        query: p.Infra.WorktreeFactsQuery,
        *,
        mode: str = "manual",
        apply: bool = False,
    ) -> p.Infra.WorktreesReport:
        """Assemble the facts report and its plan-only stale-deps actions.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitWorktreeFacts

        part = FlextInfraUtilitiesGitWorktreeFacts
        return part.worktrees_report(query, mode=mode, apply=apply)


class _FlextInfraUtilitiesGitWorktreeMaterialization:
    """Calls to ``FlextInfraUtilitiesGitWorktreeMaterialization``."""

    @staticmethod
    def git_copy_worktree_state(
        source_root: Path,
        worktree_root: Path,
        *,
        excluded: Sequence[Path] = (),
    ) -> p.Result[bool]:
        """Copy both Git layers to a pristine sibling worktree at the same HEAD.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitWorktreeMaterialization,
        )

        part = FlextInfraUtilitiesGitWorktreeMaterialization
        return part.git_copy_worktree_state(
            source_root, worktree_root, excluded=excluded
        )


class _FlextInfraUtilitiesGitWorktreeRemoval:
    """Calls to ``FlextInfraUtilitiesGitWorktreeRemoval``."""

    @staticmethod
    def git_preflight_worktree_removal(
        source_root: Path,
        worktree_root: Path,
        *,
        accept_retained_ignored: bool | tuple[Path, ...] = False,
        declared_ignored: Callable[[str], bool] | None = None,
        allow_dirty_root: bool | tuple[Path, ...] = False,
    ) -> p.Result[tuple[p.Infra.GitIgnoredRetirementReceipt, ...]]:
        """Inspect retirement guards without changing files, index or registration.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitWorktreeRemoval

        part = FlextInfraUtilitiesGitWorktreeRemoval
        return part.git_preflight_worktree_removal(
            source_root,
            worktree_root,
            accept_retained_ignored=accept_retained_ignored,
            declared_ignored=declared_ignored,
            allow_dirty_root=allow_dirty_root,
        )

    @staticmethod
    def git_remove_clean_worktree(
        source_root: Path,
        worktree_root: Path,
        *,
        accept_retained_ignored: bool | tuple[Path, ...] = False,
        declared_ignored: Callable[[str], bool] | None = None,
    ) -> p.Result[tuple[p.Infra.GitIgnoredRetirementReceipt, ...]]:
        """Remove the selected worktree once it is registered, unlocked and clean.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitWorktreeRemoval

        part = FlextInfraUtilitiesGitWorktreeRemoval
        return part.git_remove_clean_worktree(
            source_root,
            worktree_root,
            accept_retained_ignored=accept_retained_ignored,
            declared_ignored=declared_ignored,
        )


class _FlextInfraUtilitiesGitWorktreeRoots:
    """Calls to ``FlextInfraUtilitiesGitWorktreeRoots``."""

    @staticmethod
    def git_primary_worktree_root(
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[p.Infra.GitPrimaryRootReport]:
        """Resolve the primary worktree from Git's canonical storage topology.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitWorktreeRoots

        part = FlextInfraUtilitiesGitWorktreeRoots
        return part.git_primary_worktree_root(request)

    @staticmethod
    def git_repository_root(
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[p.Infra.GitRootReport]:
        """Resolve the superproject root or the repository's own top level.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitWorktreeRoots

        part = FlextInfraUtilitiesGitWorktreeRoots
        return part.git_repository_root(request)

    @staticmethod
    def git_require_submodule_contract(
        declaration: p.Infra.GitSubmoduleDeclaration,
    ) -> p.Result[p.Infra.GitSubmoduleDeclaration]:
        """Require URL and branch on an already elected native declaration.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitWorktreeRoots

        part = FlextInfraUtilitiesGitWorktreeRoots
        return part.git_require_submodule_contract(declaration)

    @staticmethod
    def git_submodule_declaration(
        request: p.Infra.GitSubmoduleContractRequest,
    ) -> p.Result[p.Infra.GitSubmoduleDeclaration]:
        """Return the one declaration of a path that carries URL and branch.

        The part documents the rest.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitWorktreeRoots

        part = FlextInfraUtilitiesGitWorktreeRoots
        return part.git_submodule_declaration(request)

    @staticmethod
    def git_submodule_declarations(
        repository_root: Path,
        *,
        source_project: p.Infra.RopeProject | None = None,
    ) -> p.Result[tuple[p.Infra.GitSubmoduleDeclaration, ...]]:
        """Parse the repository's ``.gitmodules`` through ``git config -f``.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitWorktreeRoots

        part = FlextInfraUtilitiesGitWorktreeRoots
        return part.git_submodule_declarations(
            repository_root, source_project=source_project
        )


class _FlextInfraUtilitiesGitWorktreeStatus:
    """Calls to ``FlextInfraUtilitiesGitWorktreeStatus``."""

    @staticmethod
    def git_changed_paths(
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[Sequence[Path]]:
        """Return literal staged, unstaged, and untracked paths without resolving links.

        The part documents the rest.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitWorktreeStatus

        part = FlextInfraUtilitiesGitWorktreeStatus
        return part.git_changed_paths(request)

    @staticmethod
    def git_has_staged_changes(
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Return whether the index carries changes staged for the next commit.

        The part documents the rest.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitWorktreeStatus

        part = FlextInfraUtilitiesGitWorktreeStatus
        return part.git_has_staged_changes(request)

    @staticmethod
    def git_range_changed_paths(
        request: p.Infra.GitRepoRequest,
        base: str,
        commitish: str,
    ) -> p.Result[tuple[str, ...]]:
        """Return the paths one commit range adds over its merge base.

        The part documents the rest.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitWorktreeStatus

        part = FlextInfraUtilitiesGitWorktreeStatus
        return part.git_range_changed_paths(request, base, commitish)

    @staticmethod
    def git_repository_head(
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[p.Infra.GitOidReport]:
        """Capture the current repository HEAD as a typed oid report.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitWorktreeStatus

        part = FlextInfraUtilitiesGitWorktreeStatus
        return part.git_repository_head(request)

    @staticmethod
    def git_status(
        request: p.Infra.GitStatusRequest,
    ) -> p.Result[p.Infra.GitStatusReport]:
        """Capture porcelain status for one repository.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitWorktreeStatus

        part = FlextInfraUtilitiesGitWorktreeStatus
        return part.git_status(request)

    @staticmethod
    def git_worktree_counts(
        repo_root: Path,
        integration_branch: str = c.Infra.GIT_MAIN,
    ) -> tuple[int | None, int | None]:
        """Read worktree changes and upstream divergence without refreshing the index.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitWorktreeStatus

        part = FlextInfraUtilitiesGitWorktreeStatus
        return part.git_worktree_counts(repo_root, integration_branch)


class _FlextInfraUtilitiesGitignore:
    """Calls to ``FlextInfraUtilitiesGitignore``."""

    @staticmethod
    def codegen_artifact_source(
        codegen: p.Infra.CodegenConfigSpec,
        entry: p.Infra.TemplateEntrySpec,
    ) -> Path:
        """Resolve a declared source inside its explicit package or template root.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitignore

        part = FlextInfraUtilitiesGitignore
        return part.codegen_artifact_source(codegen, entry)

    @staticmethod
    def codegen_template_sources(codegen: p.Infra.CodegenConfigSpec) -> frozenset[Path]:
        """Resolve only manifest-declared template inputs, never output suffixes.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitignore

        part = FlextInfraUtilitiesGitignore
        return part.codegen_template_sources(codegen)

    @staticmethod
    def codegen_templates_root(codegen: p.Infra.CodegenConfigSpec) -> Path:
        """Return the resolved template root of the installed flext-infra package.

        The part documents the rest.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitignore

        part = FlextInfraUtilitiesGitignore
        return part.codegen_templates_root(codegen)

    @staticmethod
    def gitignore_runtime_suffix(codegen: p.Infra.CodegenConfigSpec) -> p.Result[str]:
        """Render the final tracking policy from the same typed section owner.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitignore

        part = FlextInfraUtilitiesGitignore
        return part.gitignore_runtime_suffix(codegen)

    @staticmethod
    def gitignore_sections(
        codegen: p.Infra.CodegenConfigSpec,
        *,
        profile: c.Infra.MakeProfile,
        project_name: str | None = None,
        workspace: p.Infra.WorkspaceSpec | None = None,
        project_patterns: Sequence[str] = (),
    ) -> tuple[p.Infra.ScaffoldGitignoreSectionSpec, ...]:
        """Derive the ordered ``.gitignore`` sections for one project.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitignore

        part = FlextInfraUtilitiesGitignore
        return part.gitignore_sections(
            codegen,
            profile=profile,
            project_name=project_name,
            workspace=workspace,
            project_patterns=project_patterns,
        )

    @staticmethod
    def preserve_project_gitignore_blocks(
        rendered: str,
        project_dir: Path,
        blocks: tuple[p.Infra.ProjectGitignorePreservedBlock, ...],
        *,
        runtime_suffix: str = "",
    ) -> p.Result[str]:
        """Compose declared external blocks without taking ownership of their lines.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitignore

        part = FlextInfraUtilitiesGitignore
        return part.preserve_project_gitignore_blocks(
            rendered, project_dir, blocks, runtime_suffix=runtime_suffix
        )

    @staticmethod
    def render_project_gitignore(
        codegen: p.Infra.CodegenConfigSpec,
        *,
        profile: c.Infra.MakeProfile,
        project_name: str,
        workspace: p.Infra.WorkspaceSpec | None = None,
        project_dir: Path | None = None,
    ) -> p.Result[str]:
        """Render the canonical ``.gitignore`` for one named project.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitignore

        part = FlextInfraUtilitiesGitignore
        return part.render_project_gitignore(
            codegen,
            profile=profile,
            project_name=project_name,
            workspace=workspace,
            project_dir=project_dir,
        )


class FlextInfraUtilitiesGit(
    _FlextInfraUtilitiesGitAttestation,
    _FlextInfraUtilitiesGitMutationScope,
    _FlextInfraUtilitiesGitRepo,
    _FlextInfraUtilitiesGitRequirementSource,
    _FlextInfraUtilitiesGitScope,
    _FlextInfraUtilitiesGitSemanticIdentity,
    _FlextInfraUtilitiesGitSemanticIndex,
    _FlextInfraUtilitiesGitSemanticLane,
    _FlextInfraUtilitiesGitSemanticPaths,
    _FlextInfraUtilitiesGitSemanticPublish,
    _FlextInfraUtilitiesGitSemanticRefs,
    _FlextInfraUtilitiesGitSemanticSubmodule,
    _FlextInfraUtilitiesGitSemanticWorktree,
    _FlextInfraUtilitiesGitStateCapture,
    _FlextInfraUtilitiesGitStateCheckpoint,
    _FlextInfraUtilitiesGitStatePublication,
    _FlextInfraUtilitiesGitStateSnapshot,
    _FlextInfraUtilitiesGitStateTrees,
    _FlextInfraUtilitiesGitWorktreeDiscovery,
    _FlextInfraUtilitiesGitWorktreeFacts,
    _FlextInfraUtilitiesGitWorktreeMaterialization,
    _FlextInfraUtilitiesGitWorktreeRemoval,
    _FlextInfraUtilitiesGitWorktreeRoots,
    _FlextInfraUtilitiesGitWorktreeStatus,
    _FlextInfraUtilitiesGitignore,
):
    """Publish every Git operation of flext-infra as a call to its part.

    A part inherits only the parts whose protected helpers it calls and reaches
    another part's public operation through this owner, so the parts stay
    shallow and load only when one of their operations is called.
    """


__all__: list[str] = ["FlextInfraUtilitiesGit"]
