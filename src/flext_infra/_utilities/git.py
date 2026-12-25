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
    from typing import BinaryIO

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

        The receipt is refused, and nothing is signed, unless it is a clean gate
        receipt that started and ended clean on ``tree``. The signature is an
        ``ssh-keygen -Y sign`` envelope in the dedicated gate-receipt namespace,
        made with the key ``user.signingkey`` declares, exactly as Git signs.

        Returns:
            The signed receipt document, or the failure that refused the
            receipt, the signing identity or the signature.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitAttestation as Part,
        )

        return Part.gate_receipt_sign(lane, receipt, tree)

    @staticmethod
    def gate_receipts_verify(
        documents: Sequence[p.Infra.GateReceiptDocument],
        tree: str,
        *,
        allowed_signers: Path,
        target: tuple[str, str],
        gates: tuple[str, ...] = c.Infra.GATE_ATTESTATION_REQUIRED_GATES,
    ) -> p.Result[tuple[p.Infra.GateReceiptDocument, ...]]:
        """Prove every gate of one tree, repository and commit from signed receipts.

        Each document must carry a receipt whose bytes match its digest, whose
        ``ssh-keygen -Y verify`` signature in the gate-receipt namespace comes
        from a principal of ``allowed_signers``, and which is a clean receipt of
        ``tree`` naming ``target``'s repository and commit before and after the
        run.

        Returns:
            One proving document per gate in ``gates`` order, or a failure
            naming the tree, every gate without proof and every rejected
            document.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitAttestation as Part,
        )

        return Part.gate_receipts_verify(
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
            The retained pre-execution capture record, or the Git failure.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitAttestation as Part,
        )

        return Part.git_begin_gate_capture(request, inputs=inputs)

    @staticmethod
    def git_capture_gate(
        request: p.Infra.GateCaptureRequest,
        *,
        inputs: p.Infra.CodegenInputs,
        load_inputs: Callable[[Path], p.Result[p.Infra.CodegenInputs]],
        read_runtime_identity: Callable[[Sequence[str]], p.Result[str]],
    ) -> p.Result[p.Infra.GateCaptureReport]:
        """Execute the original checker once and retain its native evidence.

        Optional measurement profiles that checker through the shared CLI owner,
        preserving the same arguments, outcome and invocation directory.

        Returns:
            The resulting ``p.Result[p.Infra.GateCaptureReport]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitAttestation as Part,
        )

        return Part.git_capture_gate(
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
            The resulting ``p.Result[tuple[p.Infra.GateReportEvidence, ...]]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitAttestation as Part,
        )

        return Part.git_capture_report_bindings(root, paths)

    @staticmethod
    def git_finish_gate_capture(
        request: p.Infra.GateCaptureFinishRequest,
        *,
        inputs: p.Result[p.Infra.CodegenInputs],
    ) -> p.Result[p.Infra.GateCaptureReport]:
        """Publish original native facts without rerunning or accepting the stage.

        Returns:
            The retained capture report or its first failure.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitAttestation as Part,
        )

        return Part.git_finish_gate_capture(request, inputs=inputs)

    @staticmethod
    def git_revision_tree(lane: Path, revision: str) -> p.Result[str]:
        """Resolve one revision to the tree object it names.

        Returns:
            The tree sha, or the native Git failure.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitAttestation as Part,
        )

        return Part.git_revision_tree(lane, revision)

    @staticmethod
    def git_signing_identity(
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[p.Infra.GitSigningIdentityReport]:
        """Read only native signing references and their effective provenance.

        No signing/default-key command, key file or credential helper is invoked.

        Returns:
            Declared public metadata and each native configuration query outcome.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitAttestation as Part,
        )

        return Part.git_signing_identity(request)


class _FlextInfraUtilitiesGitMutationScope:
    """Calls to ``FlextInfraUtilitiesGitMutationScope``."""

    @staticmethod
    def git_mutation_scope(
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[p.Infra.GitMutationScope]:
        """Reject malformed declared Git roots; marker-free roots remain file scopes.

        Returns:
            The resulting ``p.Result[p.Infra.GitMutationScope]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitMutationScope as Part,
        )

        return Part.git_mutation_scope(request)

    @staticmethod
    def mutation_lock_path(root: Path) -> p.Result[Path]:
        """Locate the file-change lease shared by short writers of ``root``.

        The lease lives in Git storage, or in the state directory outside Git,
        so it never dirties the working tree. It covers one atomic file effect,
        never a whole operation: concurrent sessions plan and run gates freely.

        Returns:
            The lease path, or the scope classification failure.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitMutationScope as Part,
        )

        return Part.mutation_lock_path(root)


class _FlextInfraUtilitiesGitPhysicalScope:
    """Calls to ``FlextInfraUtilitiesGitPhysicalScope``."""

    @staticmethod
    def lock_path(root: Path) -> Path:
        """Derive the canonical lock from the same authenticated physical scope.

        Returns:
            The shared mutation lock inside Git storage or the scope state owner.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitPhysicalScope as Part,
        )

        return Part.lock_path(root)

    @staticmethod
    def scope_paths(root: Path) -> tuple[Path, Path | None]:
        """Authenticate the declared scope and its nearest Git storage directory.

        Returns:
            The physical scope root and its Git directory when one is declared.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitPhysicalScope as Part,
        )

        return Part.scope_paths(root)


class _FlextInfraUtilitiesGitRemote:
    """Calls to ``FlextInfraUtilitiesGitRemote``."""

    @staticmethod
    def canonical_origin_remote(url: str) -> str:
        """Return one transport-stable repository identity for a remote URL.

        Returns:
            One transport-stable repository identity for a remote URL.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitRemote as Part

        return Part.canonical_origin_remote(url)

    @staticmethod
    def redact_origin_remote(url: str) -> str:
        """Remove credentials and sensitive query values from a remote URL.

        Returns:
            The resulting ``str``.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitRemote as Part

        return Part.redact_origin_remote(url)


class _FlextInfraUtilitiesGitRepo:
    """Calls to ``FlextInfraUtilitiesGitRepo``."""

    @staticmethod
    def refresh_binary() -> p.Result[bool]:
        """Point GitPython at the absolute path of the canonical git binary.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitRepo as Part

        return Part.refresh_binary()


class _FlextInfraUtilitiesGitRequirementSource:
    """Calls to ``FlextInfraUtilitiesGitRequirementSource``."""

    @staticmethod
    def canonical_https_url(url: str) -> p.Result[str]:
        """Canonicalize one Git remote URL to its HTTPS form, fail loud.

        Returns:
            The resulting ``p.Result[str]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitRequirementSource as Part,
        )

        return Part.canonical_https_url(url)

    @staticmethod
    def declared_git_source(requirement: str) -> p.Result[tuple[str, str]]:
        """Parse one requirement's declared direct Git source.

        Returns ``(canonical_url, ref)`` for a requirement that declares
        ``name @ git+URL@REF``, or the empty pair when the requirement declares
        no direct source at all. The declaration owns the dependency's URL and
        ref: canonicalization normalizes the transport scheme (``ssh://``,
        SCP-style, ``http``) to ``https`` and never invents an organization,
        host, or ref. A declared source that is
        not a Git URL, or a Git URL without a ref, fails loudly. Whether a
        commit ref is admissible for a particular operation is the caller's
        decision (``ref_is_commit``).

        Returns:
            The resulting ``p.Result[tuple[str, str]]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitRequirementSource as Part,
        )

        return Part.declared_git_source(requirement)

    @staticmethod
    def ref_is_commit(ref: str) -> bool:
        """Whether one Git ref names a commit rather than an integration line.

        Classification does not decide source policy. Conformance preserves
        authored refs, while integration-line detection requires a branch
        selector rather than a commit.

        Returns:
            The resulting ``bool``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitRequirementSource as Part,
        )

        return Part.ref_is_commit(ref)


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

        Outside a Git worktree every file on disk is a candidate. Patterns match the
        POSIX path relative to ``root``; an empty ``includes`` selects every file.

        Returns:
            The resulting ``p.Result[Sequence[Path]]``.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitScope as Part

        return Part.git_files_matching(root, includes=includes, excludes=excludes)

    @staticmethod
    def git_repo_root(scope_root: str) -> str | None:
        """Return the enclosing Git worktree root, or ``None`` outside any worktree.

        Only the canonical three-way work-tree probe may classify a path as
        outside Git; a genuine probe or open failure raises instead of being
        reported as absence. Git is a required dependency of this scope probe;
        unavailable executables must fail rather than hide tracked-file scope.

        Returns:
            The enclosing Git worktree root, or ``None`` outside any worktree.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitScope as Part

        return Part.git_repo_root(scope_root)

    @staticmethod
    def git_scope_facts() -> p.Infra.GitScopeFacts:
        """Open the Git scope facts one read-only invocation shares.

        Returns:
            Facts that read each repository once, on first request.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitScope as Part

        return Part.git_scope_facts()

    @staticmethod
    def git_source_scope_paths(scope_root: Path) -> tuple[Path, ...] | None:
        """Inventory tracked and unpublished source paths without following links.

        Args:
            scope_root: The root path of the scope to inventory.

        Returns:
            A tuple of tracked and unpublished source paths under the scope, or ``None``
              if Git is inactive.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitScope as Part

        return Part.git_source_scope_paths(scope_root)

    @staticmethod
    def git_tracked_repo_relative_paths(repo_root: str) -> Sequence[str]:
        """Return literal index and dirty paths, preserving every filename byte.

        Porcelain v1 with NUL termination disables filename quoting. Disabling
        rename detection yields one path per record, including both sides of
        a rename as independent deletion/addition entries. Native Git errors
        escape instead of returning an incomplete inventory.

        Returns:
            Literal index and dirty paths, preserving every filename byte.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitScope as Part

        return Part.git_tracked_repo_relative_paths(repo_root)

    @staticmethod
    def git_tracked_scope_paths(scope_root: Path) -> Sequence[Path] | None:
        """Return tracked files under one scope as absolute paths when Git is active.

        Returns:
            Tracked files under one scope as absolute paths when Git is active.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitScope as Part

        return Part.git_tracked_scope_paths(scope_root)

    @staticmethod
    def git_tracked_scope_relative_paths(scope_root: str) -> Sequence[str] | None:
        """Return tracked paths relative to ``scope_root``; ``None`` outside Git.

        The index and status union is the sole tracked authority: a git-ignored
        scope directory may still carry force-staged tracked files, so
        check_ignore must never veto the result.

        Returns:
            Current tracked paths relative to ``scope_root`` or ``None`` outside Git.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitScope as Part

        return Part.git_tracked_scope_relative_paths(scope_root)

    @staticmethod
    def git_tracked_top_level_dir_names(scope_root: Path) -> frozenset[str] | None:
        """Return tracked top-level directory names under one scope when Git is active.

        Returns:
            Tracked top-level directory names under one scope when Git is active.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitScope as Part

        return Part.git_tracked_top_level_dir_names(scope_root)

    @staticmethod
    def scope_relative_paths(
        scope_root: str,
        repo_root: str,
        repo_relative_paths: Sequence[str],
    ) -> Sequence[str]:
        """Project repository-relative tracked paths onto one scope.

        The Git index and porcelain status identify paths relative to the
        repository root. Callers join the result onto ``scope_root``, so this
        function strips the scope's path components. Returned paths remain
        literal and scope-relative.

        Returns:
            The tracked paths under ``scope_root``, relative to it.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitScope as Part

        return Part.scope_relative_paths(scope_root, repo_root, repo_relative_paths)


class _FlextInfraUtilitiesGitSemanticIdentity:
    """Calls to ``FlextInfraUtilitiesGitSemanticIdentity``."""

    @staticmethod
    def exact_worktree_git_dir(requested: Path) -> p.Result[Path]:
        """Authenticate an exact checkout's control directory, not its inventory.

        HEAD and registered topology establish ownership. Mutable status, remotes
        and child inventories belong to ``git_identity``, not control storage.

        Returns:
            The authenticated Git directory, or the causal topology failure.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticIdentity as Part,
        )

        return Part.exact_worktree_git_dir(requested)

    @staticmethod
    def exact_worktree_root(
        requested: Path,
    ) -> p.Result[p.Infra.GitIdentityReport]:
        """Reject Git parent discovery and unregistered nesting under a root.

        Promoted from the Mise workspace planner (`flext-infra` `init` needed
        the identical exact-root contract): the requested path must be the
        resolved repository root itself, and — unless it is a genuine linked
        worktree or a real Git submodule — no ancestor directory may itself be
        a separate Git repository. An unregistered nested ``.git`` (a plain
        ``git init`` under an existing checkout) satisfies "requested == root"
        on its own but is never the exact worktree root callers intend.

        Returns:
            The resulting ``p.Result[p.Infra.GitIdentityReport]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticIdentity as Part,
        )

        return Part.exact_worktree_root(requested)

    @staticmethod
    def git_identity(
        request: p.Infra.GitRepoRequest,
        *,
        include_status: bool = True,
        include_topology: bool = True,
    ) -> p.Result[p.Infra.GitIdentityReport]:
        """Return consolidated Git identity for one repository path.

        One call replaces 6+ separate queries. Implemented over GitPython
        native OO API. A consumer that reads only topology facts (root, branch,
        remotes, superproject) elects ``include_status=False`` and the
        working-tree scan is never executed; the report then carries no
        porcelain and is not dirty by that unread scan. Every consumer that
        judges the working tree keeps the default and its exact evidence.
        A consumer that reads only root, HEAD and dirty elects
        ``include_topology=False``: primary-worktree resolution, remotes,
        superproject and gitlink scans never run, and the report then carries
        ``primary_root`` equal to ``repo_root``, no branch, no remotes and no
        submodule facts.

        Returns:
            Consolidated Git identity for one repository path.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticIdentity as Part,
        )

        return Part.git_identity(
            request, include_status=include_status, include_topology=include_topology
        )

    @staticmethod
    def git_is_inside_work_tree(
        request: p.Infra.GitRepoRequest,
        *,
        search_parent_directories: bool = True,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Return whether ``repo_root`` sits inside a Git work tree.

        Three-way contract mirroring ``rev-parse --is-inside-work-tree``:
        ``ok(False)`` when no repository owns the path (the expected
        non-error case), ``fail`` only on genuine probe errors.
        Disable parent discovery when testing a prospective repository root.

        Returns:
            Whether ``repo_root`` sits inside a Git work tree.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticIdentity as Part,
        )

        return Part.git_is_inside_work_tree(
            request, search_parent_directories=search_parent_directories
        )

    @staticmethod
    def git_shell_checkout_walk() -> str:
        """Emit Bash for checkout discovery without bootstrapping Python in hooks.

        The caller defines _flext_visit_checkout and _flext_visit_primary.
        Only ambient Git variables require the local environment probe.
        Source the script or run it with ``bash -e``: a refusal returns from
        its top level.

        Returns:
            A script leaving the physical checkout and outer primary paths.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticIdentity as Part,
        )

        return Part.git_shell_checkout_walk()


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

        Git objects are immutable, so the content is returned by name without
        a physical source state. A directory absent from the revision is the typed
        empty mapping; an unreadable repository or object fails loud.
        The default is HEAD; an explicit revision never selects another object
        after a resolution failure.

        Returns:
            The resulting ``p.Result[Mapping[str, bytes]]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticIndex as Part,
        )

        return Part.git_committed_directory_blobs(
            repo_root, relative_dir, revision=revision
        )

    @staticmethod
    def git_head_numstat(
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[p.Infra.GitNumstatReport]:
        """Capture HEAD subject and ``HEAD~1..HEAD`` numstat.

        Returns:
            The resulting ``p.Result[p.Infra.GitNumstatReport]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticIndex as Part,
        )

        return Part.git_head_numstat(request)

    @staticmethod
    def git_index_gitlink_paths(repository_root: Path) -> p.Result[Sequence[str]]:
        """Return every path the index records as a gitlink (mode ``160000``).

        Git records a directory that contains its own ``.git`` as a gitlink the
        moment it is staged, with no warning and no ``.gitmodules`` entry. The
        index is therefore the only place that knows the complete set; reading
        it is how a caller compares what is recorded against what the
        repository declares.

        Returns:
            Every path the index records as a gitlink (mode ``160000``).

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticIndex as Part,
        )

        return Part.git_index_gitlink_paths(repository_root)

    @staticmethod
    def git_staged_gitlink_oid(
        request: p.Infra.GitRefRequest,
    ) -> p.Result[p.Infra.GitOidReport]:
        """Return the gitlink OID the index records for one submodule path.

        The ``ls-files --stage`` entry is validated structurally: gitlink
        mode, normal stage, and an exact path match.

        Returns:
            The gitlink OID the index records for one submodule path.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticIndex as Part,
        )

        return Part.git_staged_gitlink_oid(request)

    @staticmethod
    def git_update_index_gitlink(
        request: p.Infra.GitUpdateIndexGitlinkRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Stage one gitlink (mode 160000) into the index.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticIndex as Part,
        )

        return Part.git_update_index_gitlink(request)


class _FlextInfraUtilitiesGitSemanticLane:
    """Calls to ``FlextInfraUtilitiesGitSemanticLane``."""

    @staticmethod
    def git_publish_lane(
        request: p.Infra.GitLaneRequest,
        produce: Callable[[], p.Result[bool]],
        *,
        replay: Mapping[str, Callable[[bytes], p.Result[bytes]]] | None = None,
    ) -> p.Result[bool]:
        """Carry what ``produce`` writes from ``base`` to a pull request on ``branch``.

        The checkout must be clean on ``base``, so every path the status lists
        after ``produce`` was produced by it; exactly those paths are committed
        under ``subject``, the lane is pushed, and its pull request is opened or
        updated. A rerun continues the open lane (local or remote), merges
        ``base`` in, reproduces identical bytes and commits nothing. A lane
        that carries nothing beyond ``base`` publishes nothing: the checkout
        returns to ``base``, the empty lane branch is removed, and the result
        is ``False``.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticLane as Part,
        )

        return Part.git_publish_lane(request, produce, replay=replay)


class _FlextInfraUtilitiesGitSemanticPaths:
    """Calls to ``FlextInfraUtilitiesGitSemanticPaths``."""

    @staticmethod
    def git_add_paths(
        request: p.Infra.GitPathsRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Stage multiple paths, including deletions, via ``git add --force --all``.

        Callers stage exactly the paths their own operation proved it produced
        or removed. ``--all`` stages a tracked path's deletion as well as its
        modification, so a retirement is never left unstaged; ``--force`` is
        required because generated artifacts may also match ``.gitignore``
        projections, and ignore rules must never silently drop a proven path
        from the commit.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticPaths as Part,
        )

        return Part.git_add_paths(request)

    @staticmethod
    def git_base_declares_projection(root: Path, path: str) -> p.Result[bool]:
        """Read whether the incoming side of a conflict declares itself whole.

        The header of the file is the ownership record every governed
        repository carries, so the decision needs no path list beside it.

        Returns:
            Whether the base's version is a regular file that generation
            reproduces whole.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticPaths as Part,
        )

        return Part.git_base_declares_projection(root, path)

    @staticmethod
    def git_capture_index_file(
        request: p.Infra.GitRelativePathRequest,
    ) -> p.Result[p.Infra.GitIndexFileState]:
        """Read one stage-zero entry and its immutable blob without staging.

        Returns:
            The exact preimage, or typed absence for an untracked file.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticPaths as Part,
        )

        return Part.git_capture_index_file(request)

    @staticmethod
    def git_command_interrupted(error: BaseException | None, signum: int) -> bool:
        """Return whether Git was terminated by the specified signal."""
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticPaths as Part,
        )

        return Part.git_command_interrupted(error, signum)

    @staticmethod
    def git_commit(
        request: p.Infra.GitCommitRequest,
    ) -> p.Result[p.Infra.GitOidReport]:
        """Commit the staged tree with the requested Git hook policy.

        Returns:
            The resulting ``p.Result[p.Infra.GitOidReport]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticPaths as Part,
        )

        return Part.git_commit(request)

    @staticmethod
    def git_init(
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Initialize a new Git repository at ``repo_root``.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticPaths as Part,
        )

        return Part.git_init(request)

    @staticmethod
    def git_is_ignored(
        request: p.Infra.GitRelativePathRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Check ignore rules against the current index, including linked worktrees.

        Returns:
            A negative answer only for exit one. Fatal probes propagate.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticPaths as Part,
        )

        return Part.git_is_ignored(request)

    @staticmethod
    def git_is_tracked(
        request: p.Infra.GitRelativePathRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Return whether a relative path is git-tracked.

        Returns:
            Whether a relative path is git-tracked.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticPaths as Part,
        )

        return Part.git_is_tracked(request)

    @staticmethod
    def git_mv_path(
        request: p.Infra.GitPathPairRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Move a tracked path with ``git mv``.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticPaths as Part,
        )

        return Part.git_mv_path(request)

    @staticmethod
    def git_path_has_history(
        request: p.Infra.GitRelativePathRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Report whether any native repository ref contains the declared path.

        Returns:
            The native history observation, or its original Git failure.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticPaths as Part,
        )

        return Part.git_path_has_history(request)

    @staticmethod
    def git_restore_paths(
        request: p.Infra.GitCheckoutPathsRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Restore tracked paths from the index, or reset them to HEAD.

        ``staged`` selects the discard generation: the index and the worktree
        both return to HEAD, so a change already staged cannot survive as
        residue. Without it only the worktree is restored from the index.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticPaths as Part,
        )

        return Part.git_restore_paths(request)

    @staticmethod
    def git_retire_index_file(
        request: p.Infra.GitIndexRetirementRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Retire an exact entry after reading it under Git's native write lock.

        Only the index lock's unpublished replacement is discarded on failure.
        No working file or previously published index generation is restored.

        Returns:
            A receipt after the captured path alone leaves the index.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticPaths as Part,
        )

        return Part.git_retire_index_file(request)

    @staticmethod
    def git_tracked_inventory(
        root: Path,
    ) -> p.Result[tuple[tuple[p.Infra.GitWorktreeIndexEntry, ...], frozenset[str]]]:
        """Read tracked entries and classify text in the same checkout scope.

        Returns:
            Stage-zero entries and nonempty text paths relative to the caller.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticPaths as Part,
        )

        return Part.git_tracked_inventory(root)

    @staticmethod
    def git_verify_replay(
        root: Path,
        path: str,
        render: Callable[[bytes], p.Result[bytes]],
    ) -> p.Result[bool]:
        """Verify a deterministic lane edit before accepting the incoming file.

        Returns:
            Whether the lane is exactly reproducible and the base is renderable.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticPaths as Part,
        )

        return Part.git_verify_replay(root, path, render)


class _FlextInfraUtilitiesGitSemanticPublish:
    """Calls to ``FlextInfraUtilitiesGitSemanticPublish``."""

    @staticmethod
    def git_checkout_theirs(
        request: p.Infra.GitPathsRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Take the merged-in side of conflicted ``paths`` in the worktree.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticPublish as Part,
        )

        return Part.git_checkout_theirs(request)

    @staticmethod
    def git_conflicted_paths(
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[tuple[str, ...]]:
        """List the unmerged paths of an open merge.

        Returns:
            The conflicted paths, empty when nothing is unmerged.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticPublish as Part,
        )

        return Part.git_conflicted_paths(request)

    @staticmethod
    def git_create_branch(
        request: p.Infra.GitBranchCreateRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Create a new branch at ``start``; an existing name is refused.

        With ``switch`` the worktree moves onto the new branch and carries
        its uncommitted changes along.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticPublish as Part,
        )

        return Part.git_create_branch(request)

    @staticmethod
    def git_delete_ref(
        request: p.Infra.GitDeleteRefRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """CAS-delete a ref when it still points at ``expected_oid``.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticPublish as Part,
        )

        return Part.git_delete_ref(request)

    @staticmethod
    def git_delete_remote_branch(
        request: p.Infra.GitRemoteBranchRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Delete one remote branch, leased on ``expected_oid`` when given.

        The lease makes the deletion a compare-and-swap: a remote tip that
        moved since it was observed rejects the deletion.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticPublish as Part,
        )

        return Part.git_delete_remote_branch(request)

    @staticmethod
    def git_fetch_origin(
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Fetch from origin.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticPublish as Part,
        )

        return Part.git_fetch_origin(request)

    @staticmethod
    def git_fetch_remote(
        request: p.Infra.GitRemoteRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Fetch one named remote, pruning remote-tracking refs it deleted.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticPublish as Part,
        )

        return Part.git_fetch_remote(request)

    @staticmethod
    def git_merge_abort(
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Abort the open merge, restoring the pre-merge worktree and index.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticPublish as Part,
        )

        return Part.git_merge_abort(request)

    @staticmethod
    def git_merge_conclude(
        request: p.Infra.GitPathsRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Stage ``paths`` as they stand and commit the open merge.

        The commit keeps ``MERGE_HEAD`` as its second parent, so the merge is
        recorded as a merge, never squashed into a single-parent commit. A
        conflicted gitlink stages the member checkout's current HEAD.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticPublish as Part,
        )

        return Part.git_merge_conclude(request)

    @staticmethod
    def git_merge_ff_only(
        request: p.Infra.GitCommitishRequest,
    ) -> p.Result[p.Infra.GitTextReport]:
        """Fast-forward HEAD to ``commitish``; anything else is refused.

        Returns:
            The resulting ``p.Result[p.Infra.GitTextReport]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticPublish as Part,
        )

        return Part.git_merge_ff_only(request)

    @staticmethod
    def git_merge_incoming_paths(
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[tuple[str, ...]]:
        """List the paths an open merge brings from its merged-in side.

        The merged-in side changed these paths since its merge base with
        ``HEAD`` (``HEAD...MERGE_HEAD``). A moved file counts on both sides: the
        merge also removes it from where it was.

        Returns:
            The merged-in paths, empty when no merge is in progress.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticPublish as Part,
        )

        return Part.git_merge_incoming_paths(request)

    @staticmethod
    def git_merge_no_edit(
        request: p.Infra.GitCommitishRequest,
    ) -> p.Result[p.Infra.GitTextReport]:
        """Merge ``commitish`` into HEAD with an explicit merge commit.

        Returns:
            The resulting ``p.Result[p.Infra.GitTextReport]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticPublish as Part,
        )

        return Part.git_merge_no_edit(request)

    @staticmethod
    def git_push_upstream(
        request: p.Infra.GitPushRequest,
    ) -> p.Result[p.Infra.GitTextReport]:
        """Push ``source`` to ``remote`` as ``refs/heads/<branch>`` with ``-u``.

        Never forced: a remote branch that diverged rejects the push.

        Returns:
            The resulting ``p.Result[p.Infra.GitTextReport]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticPublish as Part,
        )

        return Part.git_push_upstream(request)

    @staticmethod
    def git_remote_url(
        request: p.Infra.GitRemoteUrlRequest,
    ) -> p.Result[p.Infra.GitTextReport]:
        """Resolve ``remote get-url <remote>`` as a text report.

        Returns:
            The resulting ``p.Result[p.Infra.GitTextReport]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticPublish as Part,
        )

        return Part.git_remote_url(request)

    @staticmethod
    def git_switch_branch(
        request: p.Infra.GitBranchRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Switch the worktree to an existing branch; local changes block it.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticPublish as Part,
        )

        return Part.git_switch_branch(request)


class _FlextInfraUtilitiesGitSemanticRefs:
    """Calls to ``FlextInfraUtilitiesGitSemanticRefs``."""

    @staticmethod
    def git_check_branch_format(
        request: p.Infra.GitBranchRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Validate a branch name with ``git check-ref-format --branch``.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticRefs as Part,
        )

        return Part.git_check_branch_format(request)

    @staticmethod
    def git_current_branch(
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[p.Infra.GitTextReport]:
        """Resolve the current non-detached branch name.

        Returns:
            The resulting ``p.Result[p.Infra.GitTextReport]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticRefs as Part,
        )

        return Part.git_current_branch(request)

    @staticmethod
    def git_is_ancestor(
        request: p.Infra.GitAncestryRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Return whether ``ancestor`` is an ancestor of ``descendant``.

        One owner proves ancestry for any pair. ``descendant`` defaults to
        ``HEAD``, so the HEAD-bound proof existing consumers relied on is a
        use of this verb, not a separate one.

        Returns:
            Whether ``ancestor`` is an ancestor of ``descendant``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticRefs as Part,
        )

        return Part.git_is_ancestor(request)

    @staticmethod
    def git_last_activity(
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[p.Infra.GitTimestampReport]:
        """Newest of the HEAD commit time and this worktree's last HEAD move.

        The HEAD reflog is per worktree, so checkouts, commits, resets and
        rebases in one linked worktree never age or refresh another.

        Returns:
            The resulting ``p.Result[p.Infra.GitTimestampReport]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticRefs as Part,
        )

        return Part.git_last_activity(request)

    @staticmethod
    def git_list_worktrees(
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[p.Infra.GitWorktreeListReport]:
        """Read Git's canonical worktree registry, parsed once for every consumer.

        Returns:
            The resulting ``p.Result[p.Infra.GitWorktreeListReport]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticRefs as Part,
        )

        return Part.git_list_worktrees(request)

    @staticmethod
    def git_merge_is_noop(
        request: p.Infra.GitMergeProbeRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Whether merging ``commitish`` into ``base`` leaves its tree unchanged.

        This proves a squash- or rebase-merged branch is already contained in
        ``base`` without touching the index or worktree; a conflicting merge
        is not a no-op.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticRefs as Part,
        )

        return Part.git_merge_is_noop(request)

    @staticmethod
    def git_ref_exists(
        request: p.Infra.GitRefRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Return whether an exact Git ref exists (exit 0/1 only).

        Returns:
            Whether an exact Git ref exists (exit 0/1 only).

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticRefs as Part,
        )

        return Part.git_ref_exists(request)

    @staticmethod
    def git_ref_heads(
        request: p.Infra.GitRefHeadsRequest,
    ) -> p.Result[p.Infra.GitRefHeadsReport]:
        """Map every ref below ``namespace`` to its tip oid.

        Names are relative to the namespace; the symbolic remote ``HEAD`` is
        an alias of another listed ref and is left out.

        Returns:
            The resulting ``p.Result[p.Infra.GitRefHeadsReport]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticRefs as Part,
        )

        return Part.git_ref_heads(request)

    @staticmethod
    def git_ref_last_activity(
        request: p.Infra.GitCommitishRequest,
    ) -> p.Result[p.Infra.GitTimestampReport]:
        """Read the newest commit/ref movement for one explicit reference.

        Returns:
            Activity evidence, never an ownership or abandonment decision.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticRefs as Part,
        )

        return Part.git_ref_last_activity(request)

    @staticmethod
    def git_remote_branch_oid(
        request: p.Infra.GitRemoteBranchRequest,
    ) -> p.Result[p.Infra.GitTextReport]:
        """Ask the remote itself for one branch tip; empty text means absent.

        Unlike a remote-tracking ref this is the live remote state, so it
        proves a publication rather than remembering one.

        Returns:
            The resulting ``p.Result[p.Infra.GitTextReport]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticRefs as Part,
        )

        return Part.git_remote_branch_oid(request)

    @staticmethod
    def git_resolve_commit(
        request: p.Infra.GitCommitishRequest,
    ) -> p.Result[p.Infra.GitOidReport]:
        """Resolve a commit-ish to its commit oid, failing on a non-commit name.

        Returns:
            The resulting ``p.Result[p.Infra.GitOidReport]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticRefs as Part,
        )

        return Part.git_resolve_commit(request)

    @staticmethod
    def git_rev_parse(
        request: p.Infra.GitCommitishRequest,
    ) -> p.Result[p.Infra.GitOidReport]:
        """Resolve an arbitrary rev-parse argument to stripped text oid.

        Returns:
            The resulting ``p.Result[p.Infra.GitOidReport]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticRefs as Part,
        )

        return Part.git_rev_parse(request)

    @staticmethod
    def git_show_toplevel(
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[p.Infra.GitRootReport]:
        """Report the resolved top-level directory of the request's worktree.

        Returns:
            The resulting ``p.Result[p.Infra.GitRootReport]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticRefs as Part,
        )

        return Part.git_show_toplevel(request)

    @staticmethod
    def git_stash_drop(
        request: p.Infra.GitStashDropRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Drop exactly the stash entry whose commit is ``oid``.

        Stash indexes shift on every drop, so the entry is located by its
        commit; an oid no longer stashed is a failure, never a guess.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticRefs as Part,
        )

        return Part.git_stash_drop(request)

    @staticmethod
    def git_stash_oids(
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[p.Infra.GitOidListReport]:
        """List the stash commits, newest (``stash@{0}``) first.

        Returns:
            The resulting ``p.Result[p.Infra.GitOidListReport]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticRefs as Part,
        )

        return Part.git_stash_oids(request)

    @staticmethod
    def git_superproject_working_tree(
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[p.Infra.GitTextReport]:
        """Capture ``rev-parse --show-superproject-working-tree`` stdout.

        Returns:
            The resulting ``p.Result[p.Infra.GitTextReport]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticRefs as Part,
        )

        return Part.git_superproject_working_tree(request)


class _FlextInfraUtilitiesGitSemanticSubmodule:
    """Calls to ``FlextInfraUtilitiesGitSemanticSubmodule``."""

    @staticmethod
    def flext_back_edges(
        superproject_root: Path,
    ) -> p.Result[tuple[p.Infra.DependencyEdgeSpec, ...]]:
        """Derive the dependency-group edges that close a member cycle.

        A back edge is a dependency-group requirement ``X -> Y`` between
        members where ``X`` is already in ``Y``'s runtime closure. Removing
        every back edge must leave an acyclic graph; a cycle the rule cannot
        break (a runtime cycle, or a group-only cycle) fails loudly.

        Returns:
            Every back edge, sorted by dependent then dependency.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticSubmodule as Part,
        )

        return Part.flext_back_edges(superproject_root)

    @staticmethod
    def git_submodule_init(
        request: p.Infra.GitRefRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Initialize one declared submodule at its recorded gitlink.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticSubmodule as Part,
        )

        return Part.git_submodule_init(request)

    @staticmethod
    def recorded_member_sources(
        superproject_root: Path,
    ) -> p.Result[tuple[p.Infra.DependencyCommitSourceSpec, ...]]:
        """Return each governed member's committed gitlink as a commit source.

        The commit is the superproject ``HEAD`` tree entry (the recorded
        position), never the index or the member checkout. The distribution
        is the member's own PEP 621 name and the URL its ``.gitmodules`` URL.

        Returns:
            One commit source per governed Python member.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticSubmodule as Part,
        )

        return Part.recorded_member_sources(superproject_root)


class _FlextInfraUtilitiesGitSemanticWorktree:
    """Calls to ``FlextInfraUtilitiesGitSemanticWorktree``."""

    @staticmethod
    def git_add_lane_worktree(
        request: p.Infra.GitWorktreeAddRequest,
    ) -> p.Result[p.Infra.GitTextReport]:
        """Add a development lane worktree for an existing or new branch.

        Returns:
            The resulting ``p.Result[p.Infra.GitTextReport]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitSemanticWorktree as Part,
        )

        return Part.git_add_lane_worktree(request)


class _FlextInfraUtilitiesGitStateCapture:
    """Calls to ``FlextInfraUtilitiesGitStateCapture``."""

    @staticmethod
    def git_apply_worktree_checkpoint(
        checkpoint: p.Infra.GitWorktreeStateCheckpoint,
        destination_root: Path,
    ) -> p.Result[bool]:
        """Apply only retained bytes, resuming proven partial prior effects.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitStateCapture as Part,
        )

        return Part.git_apply_worktree_checkpoint(checkpoint, destination_root)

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

        Retirement rechecks registration, locks, ignored bytes and unowned dirt
        inside the cleanup lease before any source effect. It never authorizes
        deletion itself or changes ordinary scoped capture cleanup.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitStateCapture as Part,
        )

        return Part.git_cleanup_worktree_state(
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
            The resulting ``p.Result[p.Infra.GitWorktreeStateCheckpoint]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitStateCheckpoint as Part,
        )

        return Part.git_checkpoint_worktree_state(snapshot, checkpoint_ref)

    @staticmethod
    def git_verify_worktree_checkpoint_commit(
        checkpoint: p.Infra.GitWorktreeStateCheckpoint,
        destination_root: Path,
        saved_commit: str,
    ) -> p.Result[bool]:
        """Verify original retention and an independently saved descendant.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitStateCheckpoint as Part,
        )

        return Part.git_verify_worktree_checkpoint_commit(
            checkpoint, destination_root, saved_commit
        )

    @staticmethod
    def state_leases(roots: Sequence[Path]) -> AbstractContextManager[None]:
        """Hold the mutation lock of every repository while the block runs.

        Locks open in one order, so two holders never wait for each other.

        Returns:
            Control, with every lock held.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitStateCheckpoint as Part,
        )

        return Part.state_leases(roots)


class _FlextInfraUtilitiesGitStatePublication:
    """Calls to ``FlextInfraUtilitiesGitStatePublication``."""

    @staticmethod
    def git_create_checkpoint_branch(
        checkpoint: p.Infra.GitWorktreeStateCheckpoint,
        publication: p.Infra.GitWorktreeCheckpointPublication,
        branch: str,
    ) -> p.Result[bool]:
        """Create an immutable recovery alias, never switch or carry unknown WIP.

        The live published checkpoint authenticates the captured index and raw
        working scope. The branch points to that retained commit, not HEAD or a
        caller-selected start. This is preservation only.

        Returns:
            Successful CAS creation or an unchanged-source refusal.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitStatePublication as Part,
        )

        return Part.git_create_checkpoint_branch(checkpoint, publication, branch)

    @staticmethod
    def git_delete_checkpoint_branch(
        checkpoint: p.Infra.GitWorktreeStateCheckpoint,
        publication: p.Infra.GitWorktreeCheckpointPublication,
        branch: str,
        expected_oid: str,
    ) -> p.Result[bool]:
        """CAS-delete a remote alias while its independent checkpoint stays live.

        This does not retire the checkpoint or authorize managed lane retirement.

        Returns:
            Successful alias deletion or a stale-object/retention refusal.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitStatePublication as Part,
        )

        return Part.git_delete_checkpoint_branch(
            checkpoint, publication, branch, expected_oid
        )

    @staticmethod
    def git_fetch_worktree_checkpoint(
        snapshot: p.Infra.GitWorktreeStateSnapshot,
        publication: p.Infra.GitWorktreeCheckpointPublication,
    ) -> p.Result[p.Infra.GitWorktreeStateCheckpoint]:
        """Recover a retained checkpoint ref after proving its exact captured content.

        Fetching objects leaves source files and index intact. The reference is
        created by compare-and-swap only after native checkpoint validation.
        An existing reference must already identify the retained object.

        Returns:
            The authenticated checkpoint or the original refusal.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitStatePublication as Part,
        )

        return Part.git_fetch_worktree_checkpoint(snapshot, publication)

    @staticmethod
    def git_publish_checkpoint_branch(
        checkpoint: p.Infra.GitWorktreeStateCheckpoint,
        publication: p.Infra.GitWorktreeCheckpointPublication,
        branch: str,
    ) -> p.Result[bool]:
        """Publish only an alias of the independently retained checkpoint.

        Returns:
            A live remote identity proof, without changing source bytes or index.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitStatePublication as Part,
        )

        return Part.git_publish_checkpoint_branch(checkpoint, publication, branch)

    @staticmethod
    def git_publish_worktree_checkpoint(
        checkpoint: p.Infra.GitWorktreeStateCheckpoint,
        remote: str,
    ) -> p.Result[p.Infra.GitWorktreeCheckpointPublication]:
        """Publish once by ordinary atomic push and return its exact remote proof.

        Returns:
            The resulting ``p.Result[p.Infra.GitWorktreeCheckpointPublication]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitStatePublication as Part,
        )

        return Part.git_publish_worktree_checkpoint(checkpoint, remote)

    @staticmethod
    def git_read_worktree_checkpoint_publication(
        repo_root: Path,
        reference: str,
        remote: str,
    ) -> p.Result[p.Infra.GitWorktreeCheckpointPublication]:
        """Read the exact checkpoint advertisement from its credential-free endpoint.

        The receipt records the configured endpoint and advertised identity.
        Recovery validates the captured content before publishing a local ref.
        Reading preserves local references, index entries and working bytes.

        Returns:
            The advertised publication receipt or the original refusal.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitStatePublication as Part,
        )

        return Part.git_read_worktree_checkpoint_publication(
            repo_root, reference, remote
        )

    @staticmethod
    def git_verify_worktree_checkpoint_publication(
        checkpoint: p.Infra.GitWorktreeStateCheckpoint,
        publication: p.Infra.GitWorktreeCheckpointPublication,
    ) -> p.Result[bool]:
        """Revalidate endpoint identity and retained remote reference without writes.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitStatePublication as Part,
        )

        return Part.git_verify_worktree_checkpoint_publication(checkpoint, publication)


class _FlextInfraUtilitiesGitStateSnapshot:
    """Calls to ``FlextInfraUtilitiesGitStateSnapshot``."""

    @staticmethod
    def git_snapshot_worktree_state(
        request: p.Infra.GitWorktreeStateRequest,
    ) -> p.Result[p.Infra.GitWorktreeStateSnapshot]:
        """Measure owned index entries and raw files, without writing Git objects.

        Returns:
            The resulting ``p.Result[p.Infra.GitWorktreeStateSnapshot]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitStateSnapshot as Part,
        )

        return Part.git_snapshot_worktree_state(request)

    @staticmethod
    def git_verify_worktree_state(
        snapshot: p.Infra.GitWorktreeStateSnapshot,
        destination_root: Path,
    ) -> p.Result[bool]:
        """Return false for layer differences, fail on foreign identity or read errors.

        Returns:
            False for layer differences, fail on foreign identity or read errors.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitStateSnapshot as Part,
        )

        return Part.git_verify_worktree_state(snapshot, destination_root)

    @staticmethod
    def state_expected_head(
        snapshot: p.Infra.GitWorktreeStateSnapshot,
        root: Path,
    ) -> str:
        """Return the commit ``root`` must stand on for this capture.

        The source keeps its captured HEAD; a destination stands on the
        declared base, or on the captured HEAD when no base was declared.

        Returns:
            The expected HEAD commit of ``root``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitStateSnapshot as Part,
        )

        return Part.state_expected_head(snapshot, root)

    @staticmethod
    def state_index_entries(output: str) -> tuple[p.Infra.GitWorktreeIndexEntry, ...]:
        """Parse the NUL-delimited stage listing shared by capture and scans.

        Returns:
            Entries in index order, preserving tabs and newlines in names.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitStateSnapshot as Part,
        )

        return Part.state_index_entries(output)

    @staticmethod
    def state_snapshot_index(
        root: Path,
        paths: Sequence[Path],
        *,
        index_file: Path | None = None,
    ) -> tuple[p.Infra.GitWorktreeIndexEntry, ...]:
        """Read the exact stage-zero index entries for the requested paths.

        Returns:
            The resolved index entries for the requested pathspecs.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitStateSnapshot as Part,
        )

        return Part.state_snapshot_index(root, paths, index_file=index_file)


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
        from flext_infra._utilities._git import FlextInfraUtilitiesGitStateTrees as Part

        Part.state_index_update(root, removed, entries, index_file=index_file)

    @staticmethod
    def state_publication_index(
        root: Path,
        base: str,
        paths: Sequence[Path],
        entries: Sequence[p.Infra.GitWorktreeIndexEntry],
    ) -> AbstractContextManager[Path]:
        """Select an isolated index containing only the explicit scoped effects.

        Returns:
            The native index path for the caller's explicit Git environment.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitStateTrees as Part

        return Part.state_publication_index(root, base, paths, entries)


class _FlextInfraUtilitiesGitWorktreeDiscovery:
    """Calls to ``FlextInfraUtilitiesGitWorktreeDiscovery``."""

    @staticmethod
    def git_remote_identity(url: str) -> str:
        """Normalize remotes to owner/repo identity across HTTPS, SSH, and aliases.

        CI deploy-key init rewrites private member ``origin`` to an SSH URL that
        may use a Host alias (for example ``git@charts-github:org/repo.git``)
        while the workspace manifest and ``.gitmodules`` keep HTTPS on
        ``github.com``. Compare the repository path only so gen does not
        false-fail after a successful private checkout.

        Returns:
            The resulting ``str``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitWorktreeDiscovery as Part,
        )

        return Part.git_remote_identity(url)

    @staticmethod
    def git_submodule_paths(repository_root: Path) -> p.Result[Sequence[Path]]:
        """Resolve every initialized recursive submodule path.

        The index gitlinks (mode ``160000``) are read with one ``ls-files``
        per visited repository and mapped through ``.gitmodules`` exactly as
        ``git submodule status`` maps them: an unmapped gitlink fails. A path
        is reported when its checkout carries ``.git`` (initialized); Git
        descends only into initialized, unconflicted submodules that declare
        their own ``.gitmodules``. ``git submodule status --recursive`` spawned
        a helper, ``git status`` and ``git describe`` per member only to print
        paths, which cost 85 processes on the FLEXT superproject.

        Returns:
            The resulting ``p.Result[Sequence[Path]]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitWorktreeDiscovery as Part,
        )

        return Part.git_submodule_paths(repository_root)


class _FlextInfraUtilitiesGitWorktreeFacts:
    """Calls to ``FlextInfraUtilitiesGitWorktreeFacts``."""

    @staticmethod
    def collect_worktree_facts(
        query: p.Infra.WorktreeFactsQuery,
    ) -> tuple[tuple[p.Infra.WorktreeFact, ...], tuple[p.Infra.PruneAction, ...]]:
        """Measure every registered worktree and plan stale-deps pruning.

        Correlation is optional and degrades to empty. A stale worktree is
        flagged ``retire_candidate`` and each non-symlinked deps directory
        becomes one ``contents-remove`` action owned by ``worktrees``.
        Nothing is executed here.

        Returns:
            The resulting ``tuple[tuple[p.Infra.WorktreeFact, ...],
                tuple[p.Infra.PruneAction, ...]]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitWorktreeFacts as Part,
        )

        return Part.collect_worktree_facts(query)

    @staticmethod
    def git_registered_worktrees_fs(
        repository_root: Path,
    ) -> tuple[tuple[Path, str], ...]:
        """Resolve registered worktrees from ``.git/worktrees`` without Git.

        The ``gitdir`` pointer names the worktree's own ``.git`` file, so the
        worktree root is its parent. Branch text comes from the registry HEAD;
        detached entries yield an empty branch. Broken or unreadable entries
        are report cells, not failures, skipped silently in stable sorted
        order.

        Returns:
            The resulting ``tuple[tuple[Path, str], ...]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitWorktreeFacts as Part,
        )

        return Part.git_registered_worktrees_fs(repository_root)

    @staticmethod
    def worktrees_report(
        query: p.Infra.WorktreeFactsQuery,
        *,
        mode: str = "manual",
        apply: bool = False,
    ) -> p.Infra.WorktreesReport:
        """Assemble the facts report and its plan-only stale-deps actions.

        Returns:
            The resulting ``m.Infra.WorktreesReport``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitWorktreeFacts as Part,
        )

        return Part.worktrees_report(query, mode=mode, apply=apply)


class _FlextInfraUtilitiesGitWorktreeIO:
    """Calls to ``FlextInfraUtilitiesGitWorktreeIO``."""

    @staticmethod
    def git_stdin(data: bytes | None) -> AbstractContextManager[BinaryIO | None]:
        """Yield a seekable stream accepted by GitPython's ``istream`` boundary.

        Returns:
            Each ``BinaryIO | None``.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitWorktreeIO as Part

        return Part.git_stdin(data)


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

        HEAD-to-worktree and HEAD-to-index patches are independent: applying the
        latter with ``--cached`` preserves partial staging without changing the
        copied working files. Both patches are checked before either is applied.
        Exclusions are literal repository-relative subtrees. Nested repositories
        retain their own worktree ownership and must be captured separately.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitWorktreeMaterialization as Part,
        )

        return Part.git_copy_worktree_state(
            source_root, worktree_root, excluded=excluded
        )


class _FlextInfraUtilitiesGitWorktreeRemoval:
    """Calls to ``FlextInfraUtilitiesGitWorktreeRemoval``."""

    @staticmethod
    def git_preflight_worktree_removal(
        source_root: Path,
        worktree_root: Path,
        *,
        accept_retained_ignored: bool = False,
        declared_ignored: Callable[[str], bool] | None = None,
        allow_dirty_root: bool | tuple[Path, ...] = False,
    ) -> p.Result[tuple[p.Infra.GitIgnoredRetirementReceipt, ...]]:
        """Inspect retirement guards without changing files, index or registration.

        A caller preparing a separately guarded dirty-state cleanup may inspect
        its root with ``allow_dirty_root``. ``True`` admits any dirty root path; the
        exact captured paths admit only that root scope, so other changes still
        refuse retirement. Nested dirty repositories, private
        ignored bytes and unretained commits still refuse retirement. This
        inspection grants no discard authority. The removal operation always
        repeats the complete clean-state checks.

        Returns:
            The balanced ignored-path receipts or the original refusal.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitWorktreeRemoval as Part,
        )

        return Part.git_preflight_worktree_removal(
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
        accept_retained_ignored: bool = False,
        declared_ignored: Callable[[str], bool] | None = None,
    ) -> p.Result[tuple[p.Infra.GitIgnoredRetirementReceipt, ...]]:
        """Remove the selected worktree once it is registered, unlocked and clean.

        Git refuses to remove a worktree that contains submodules unless
        forced; the preflight has already proven it and every nested
        submodule clean, so only such a superproject worktree is forced.
        With opt-in, identical copies and links with surviving targets are
        counted in the same read-only preflight as sources, caches and reports.
        The optional declared policy accepts ignored paths only in the root
        checkout and cannot authorize removing an independent repository.

        Returns:
            One balanced receipt per removed checkout: every ignored path was
            either proven regenerable and counted, or retirement was refused.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitWorktreeRemoval as Part,
        )

        return Part.git_remove_clean_worktree(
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
            The resulting ``p.Result[p.Infra.GitPrimaryRootReport]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitWorktreeRoots as Part,
        )

        return Part.git_primary_worktree_root(request)

    @staticmethod
    def git_repository_root(
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[p.Infra.GitRootReport]:
        """Resolve the superproject root or the repository's own top level.

        Returns:
            The resulting ``p.Result[p.Infra.GitRootReport]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitWorktreeRoots as Part,
        )

        return Part.git_repository_root(request)

    @staticmethod
    def git_require_submodule_contract(
        declaration: p.Infra.GitSubmoduleDeclaration,
    ) -> p.Result[p.Infra.GitSubmoduleDeclaration]:
        """Require URL and branch on an already elected native declaration.

        Returns:
            The same declaration, or its original missing URL or branch failure.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitWorktreeRoots as Part,
        )

        return Part.git_require_submodule_contract(declaration)

    @staticmethod
    def git_submodule_declaration(
        request: p.Infra.GitSubmoduleContractRequest,
    ) -> p.Result[p.Infra.GitSubmoduleDeclaration]:
        """Return the one declaration of a path that carries URL and branch.

        After native path election, reuse the declaration owner's contract
        validation without enumerating the repository a second time.

        Returns:
            The declaration; a missing path, URL or branch fails closed.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitWorktreeRoots as Part,
        )

        return Part.git_submodule_declaration(request)

    @staticmethod
    def git_submodule_declarations(
        repository_root: Path,
        *,
        source_project: p.Infra.RopeProject | None = None,
    ) -> p.Result[tuple[p.Infra.GitSubmoduleDeclaration, ...]]:
        """Parse the repository's ``.gitmodules`` through ``git config -f``.

        Git itself reads the file, so its syntax is Git's. A missing file is
        a standalone repository (no members). A non-regular file, a malformed
        file, a repeated key, a section without a path, and an absolute,
        empty, escaping or duplicated path fail closed.

        Returns:
            Every declared submodule in declaration order.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitWorktreeRoots as Part,
        )

        return Part.git_submodule_declarations(
            repository_root, source_project=source_project
        )


class _FlextInfraUtilitiesGitWorktreeStatus:
    """Calls to ``FlextInfraUtilitiesGitWorktreeStatus``."""

    @staticmethod
    def git_changed_paths(
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[Sequence[Path]]:
        """Return literal staged, unstaged, and untracked paths without resolving links.

        Returns:
            Every existing staged, unstaged, or untracked path in one repo.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitWorktreeStatus as Part,
        )

        return Part.git_changed_paths(request)

    @staticmethod
    def git_has_staged_changes(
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
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitWorktreeStatus as Part,
        )

        return Part.git_has_staged_changes(request)

    @staticmethod
    def git_range_changed_paths(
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
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitWorktreeStatus as Part,
        )

        return Part.git_range_changed_paths(request, base, commitish)

    @staticmethod
    def git_repository_head(
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[p.Infra.GitOidReport]:
        """Capture the current repository HEAD as a typed oid report.

        Returns:
            The resulting ``p.Result[p.Infra.GitOidReport]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitWorktreeStatus as Part,
        )

        return Part.git_repository_head(request)

    @staticmethod
    def git_status(
        request: p.Infra.GitStatusRequest,
    ) -> p.Result[p.Infra.GitStatusReport]:
        """Capture porcelain status for one repository.

        The report carries the lifecycle porcelain (registered nested worktrees
        excluded) so ``dirty`` and every consumer reading ``porcelain`` grade
        the same lines; administrative worktrees are never repository change.

        Returns:
            The resulting ``p.Result[p.Infra.GitStatusReport]``.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitWorktreeStatus as Part,
        )

        return Part.git_status(request)

    @staticmethod
    def git_worktree_counts(
        repo_root: Path,
        integration_branch: str = c.Infra.GIT_MAIN,
    ) -> tuple[int | None, int | None]:
        """Read worktree changes and upstream divergence without refreshing the index.

        Returns:
            Dirty entries and commits ahead. Unknown counts never imply zero.

        """
        from flext_infra._utilities._git import (
            FlextInfraUtilitiesGitWorktreeStatus as Part,
        )

        return Part.git_worktree_counts(repo_root, integration_branch)


class _FlextInfraUtilitiesGitignore:
    """Calls to ``FlextInfraUtilitiesGitignore``."""

    @staticmethod
    def codegen_artifact_source(
        codegen: p.Infra.CodegenConfigSpec,
        entry: p.Infra.TemplateEntrySpec,
    ) -> Path:
        """Resolve a declared source inside its explicit package or template root.

        Returns:
            The confined original package asset or template source path.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitignore as Part

        return Part.codegen_artifact_source(codegen, entry)

    @staticmethod
    def codegen_template_sources(codegen: p.Infra.CodegenConfigSpec) -> frozenset[Path]:
        """Resolve only manifest-declared template inputs, never output suffixes.

        Returns:
            The resulting ``frozenset[Path]``.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitignore as Part

        return Part.codegen_template_sources(codegen)

    @staticmethod
    def codegen_templates_root(codegen: p.Infra.CodegenConfigSpec) -> Path:
        """Return the resolved template root of the installed flext-infra package.

        Returns:
            The resolved template root of the installed flext-infra package.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitignore as Part

        return Part.codegen_templates_root(codegen)

    @staticmethod
    def gitignore_runtime_suffix(codegen: p.Infra.CodegenConfigSpec) -> p.Result[str]:
        """Render the final tracking policy from the same typed section owner.

        Returns:
            The exact final fragment, empty only when no local artifacts are declared.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitignore as Part

        return Part.gitignore_runtime_suffix(codegen)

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

        Single owner of the section list: the profile-filtered SSOT sections,
        the workspace-root subproject whitelist derived from the live topology,
        the layout override additions and the repository-owned patterns. Every
        renderer of ``base/gitignore.j2`` (conform planning, the layout engine,
        ``codegen new``) consumes this projection, so the layout gate can never
        demand a pattern that ``make check`` does not materialize.

        Returns:
            The resulting ``tuple[p.Infra.ScaffoldGitignoreSectionSpec, ...],``.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitignore as Part

        return Part.gitignore_sections(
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
            The resulting ``p.Result[str]``.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitignore as Part

        return Part.preserve_project_gitignore_blocks(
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

        Render the declared fleet sections, then retain any external blocks
        delegated by the project's typed config from its live ignore file.

        Returns:
            The resulting ``p.Result[str]``.

        """
        from flext_infra._utilities._git import FlextInfraUtilitiesGitignore as Part

        return Part.render_project_gitignore(
            codegen,
            profile=profile,
            project_name=project_name,
            workspace=workspace,
            project_dir=project_dir,
        )


class FlextInfraUtilitiesGit(
    _FlextInfraUtilitiesGitAttestation,
    _FlextInfraUtilitiesGitMutationScope,
    _FlextInfraUtilitiesGitPhysicalScope,
    _FlextInfraUtilitiesGitRemote,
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
    _FlextInfraUtilitiesGitWorktreeIO,
    _FlextInfraUtilitiesGitWorktreeMaterialization,
    _FlextInfraUtilitiesGitWorktreeRemoval,
    _FlextInfraUtilitiesGitWorktreeRoots,
    _FlextInfraUtilitiesGitWorktreeStatus,
    _FlextInfraUtilitiesGitignore,
):
    """Canonical Git owner for flext-infra: every Git part composed flat.

    A part inherits only the parts whose protected helpers it calls and reaches
    another part's public operation through that owner, so the parts stay
    shallow and only this owner composes them all.
    """


__all__: list[str] = ["FlextInfraUtilitiesGit"]
