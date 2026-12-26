"""Adopt a qualified merge without replacing unrelated staged work.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import stat
import tempfile
from pathlib import Path

from flext_cli import u
from git import GitCommandError, Repo

from flext_infra import c, m, p, r
from flext_infra._utilities._git import (
    FlextInfraUtilitiesGitStateCheckpoint,
    FlextInfraUtilitiesGitWorktreeIO,
)


class FlextInfraUtilitiesGitMergeAdoption(FlextInfraUtilitiesGitStateCheckpoint):
    """Move the source ref, index and merge state through recoverable steps."""

    @classmethod
    def adopt(
        cls, request: p.Infra.GitMergeAdoptionRequest
    ) -> p.Result[p.Infra.GitOidReport]:
        """Adopt a caller-qualified commit in the already opened source merge.

        The caller verifies the hook evidence and the scope of the resolved
        paths. Git elects the candidate parents and tree, protects the real
        index, updates the expected ref and closes the merge. An adoption
        receipt lets the same request complete an interrupted publication.
        A newer candidate second parent must descend from the exact physical
        source MERGE_HEAD, which remains the guarded merge marker.

        Returns:
            The exact adopted commit, or the first failure and recovery state.

        """
        try:
            expected = m.Infra.GitMergeAdoptionRequest.model_validate(
                request, from_attributes=True
            )
            with (
                cls.state_leases((expected.repo_root,)),
                cls._repo(expected.repo_root) as repo,
            ):
                repo.git.update_environment(GIT_NO_REPLACE_OBJECTS="1")
                cls._verify_candidate(repo, expected)
                return cls._adopt(repo, expected)
        except (GitCommandError, OSError, ValueError) as exc:
            return r[p.Infra.GitOidReport].fail_op("adopt merge candidate", exc)

    @staticmethod
    def _verify_candidate(repo: Repo, request: p.Infra.GitMergeAdoptionRequest) -> None:
        merge_head = request.candidate_merge_head or request.expected_merge_head
        ids = (
            request.candidate_oid,
            request.expected_head,
            request.expected_merge_head,
            request.expected_tree,
            merge_head,
        )
        if any(not c.Infra.GIT_COMMIT_OID_RE.fullmatch(oid) for oid in ids):
            msg = "merge adoption requires full Git object IDs"
            raise ValueError(msg)
        oid = repo.git.rev_parse(
            "--verify", "--end-of-options", f"{request.candidate_oid}^{{commit}}"
        )
        commit = repo.commit(oid)
        parents = tuple(parent.hexsha for parent in commit.parents)
        if (
            oid != request.candidate_oid
            or commit.tree.hexsha != request.expected_tree
            or parents != (request.expected_head, merge_head)
        ):
            msg = "merge candidate does not match the elected tree and parents"
            raise ValueError(msg)
        if merge_head != request.expected_merge_head:
            source_merge_head = repo.git.rev_parse(
                "--verify",
                "--end-of-options",
                f"{request.expected_merge_head}^{{commit}}",
            )
            if not repo.is_ancestor(repo.commit(source_merge_head), commit.parents[1]):
                msg = "candidate merge head does not descend from the source MERGE_HEAD"
                raise ValueError(msg)

    @classmethod
    def _adopt(
        cls, repo: Repo, request: m.Infra.GitMergeAdoptionRequest
    ) -> p.Result[p.Infra.GitOidReport]:
        metadata = Path(repo.git_dir)
        receipt_path = metadata / (
            f"{c.Infra.GIT_MERGE_ADOPTION_RECEIPT_PREFIX}{request.candidate_oid}.json"
        )
        index = Path(repo.index.path)
        publication = cls._publish_index(repo, request, index, receipt_path)
        return publication.map(
            lambda _: m.Infra.GitOidReport(oid=request.candidate_oid)
        )

    @classmethod
    def _publish_index(
        cls,
        repo: Repo,
        request: m.Infra.GitMergeAdoptionRequest,
        index: Path,
        receipt_path: Path,
    ) -> p.Result[p.Infra.GitMergeAdoptionReceipt]:
        try:
            with FlextInfraUtilitiesGitWorktreeIO.hold_index(index):
                return (
                    u.Cli
                    .atomic_read_binary_file_state(index, required=True)
                    .flat_map(
                        lambda original: cls._publish_locked(
                            repo, request, receipt_path, original
                        )
                    )
                    .map_error(
                        lambda error: f"merge adoption receipt {receipt_path}: {error}"
                    )
                )
        except (GitCommandError, OSError, ValueError) as exc:
            return r.fail_op(f"hold source index with receipt {receipt_path}", exc)

    @classmethod
    def _publish_locked(
        cls,
        repo: Repo,
        request: m.Infra.GitMergeAdoptionRequest,
        receipt_path: Path,
        original: p.Cli.AtomicFileState,
    ) -> p.Result[p.Infra.GitMergeAdoptionReceipt]:
        body, mode = original.content, original.mode
        if body is None or mode is None:
            msg = "source index has no regular file preimage"
            raise ValueError(msg)
        receipt = cls._read_receipt(receipt_path, request)
        resumed, ready = cls._require_generation(
            repo, request, receipt, (u.Cli.sha256_bytes(body), mode)
        )
        if ready and receipt is not None:
            replacement, planned = body, r.ok(receipt)
        else:
            replacement = cls._project_index(repo, request, body)
            planned = cls._record_projection(
                request, receipt, receipt_path, (u.Cli.sha256_bytes(replacement), mode)
            )
            if planned.failure:
                return r.from_failure(planned)
        if not resumed:
            cls._advance_reference(repo, request)
        return cls._finish_adoption(repo, planned.value, original, replacement)

    @classmethod
    def _finish_adoption(
        cls,
        repo: Repo,
        receipt: p.Infra.GitMergeAdoptionReceipt,
        original: p.Cli.AtomicFileState,
        replacement: bytes,
    ) -> p.Result[p.Infra.GitMergeAdoptionReceipt]:
        request = receipt.request

        def publish() -> p.Result[p.Infra.GitMergeAdoptionReceipt]:
            cls._require_reference(repo, request)
            cls._merge_open(Path(repo.git_dir), request.expected_merge_head)
            if replacement != original.content:
                wrote = u.Cli.atomic_write_binary_file_guarded(
                    original, replacement, permission_mode=receipt.index_mode
                )
                if wrote.failure:
                    return r.from_failure(wrote).map_error(
                        lambda error: f"publish the merge index: {error}"
                    )
            cls._quit_merge(repo, receipt)
            return r.ok(receipt)

        return FlextInfraUtilitiesGitWorktreeIO.commit_ref_transaction(
            repo, f"verify HEAD\0{request.candidate_oid}\0", publish, no_deref=False
        )

    @classmethod
    def _require_generation(
        cls,
        repo: Repo,
        request: p.Infra.GitMergeAdoptionRequest,
        receipt: p.Infra.GitMergeAdoptionReceipt | None,
        generation: tuple[str, int],
    ) -> tuple[bool, bool]:
        cls._require_reference(repo, request)
        current_head = repo.head.commit.hexsha
        current_index, mode = generation
        resumed = receipt is not None and current_head == request.candidate_oid
        ready = (
            resumed
            and receipt is not None
            and current_index == receipt.replacement_index_sha256
        )
        if not ready and current_index != request.expected_index_sha256:
            msg = "source index changed since merge adoption was planned"
            raise ValueError(msg)
        if receipt is not None and receipt.index_mode != mode:
            msg = "source index mode changed after the adoption receipt"
            raise ValueError(msg)
        if not resumed and current_head != request.expected_head:
            msg = "source HEAD changed since merge adoption was planned"
            raise ValueError(msg)
        if not (
            cls._merge_open(Path(repo.git_dir), request.expected_merge_head) or ready
        ):
            msg = "source merge is no longer open"
            raise ValueError(msg)
        return resumed, ready

    @staticmethod
    def _record_projection(
        request: m.Infra.GitMergeAdoptionRequest,
        receipt: p.Infra.GitMergeAdoptionReceipt | None,
        path: Path,
        generation: tuple[str, int],
    ) -> p.Result[p.Infra.GitMergeAdoptionReceipt]:
        replacement, mode = generation
        if receipt is not None:
            if receipt.replacement_index_sha256 != replacement:
                msg = "recomputed index differs from the merge adoption receipt"
                raise ValueError(msg)
            return r.ok(receipt)
        proposed = m.Infra.GitMergeAdoptionReceipt(
            request=request, replacement_index_sha256=replacement, index_mode=mode
        )
        return u.Cli.atomic_write_text_file(path, proposed.model_dump_json()).map(
            lambda _: proposed
        )

    @staticmethod
    def _require_reference(
        repo: Repo, request: p.Infra.GitMergeAdoptionRequest
    ) -> None:
        expected = request.expected_reference
        if (
            not expected.startswith(c.Infra.GIT_REFS_HEADS)
            or repo.git.symbolic_ref("HEAD") != expected
        ):
            msg = "symbolic source reference changed since merge adoption was planned"
            raise ValueError(msg)

    @classmethod
    def _quit_merge(cls, repo: Repo, receipt: p.Infra.GitMergeAdoptionReceipt) -> None:
        index = Path(repo.index.path)
        cls._require_published(repo, receipt.request, index, receipt)
        try:
            repo.git.merge("--quit")
        except GitCommandError as exc:
            msg = f"close native merge: {exc}"
            raise ValueError(msg) from exc
        cls._require_published(repo, receipt.request, index, receipt)

    @classmethod
    def _require_published(
        cls,
        repo: Repo,
        request: p.Infra.GitMergeAdoptionRequest,
        index: Path,
        receipt: p.Infra.GitMergeAdoptionReceipt,
    ) -> None:
        cls._require_reference(repo, request)
        if (
            repo.head.commit.hexsha != request.candidate_oid
            or u.Cli.sha256_file(index) != receipt.replacement_index_sha256
            or stat.S_IMODE(index.stat().st_mode) != receipt.index_mode
        ):
            msg = "published merge ref or index changed during cleanup"
            raise ValueError(msg)

    @classmethod
    def _advance_reference(
        cls, repo: Repo, request: p.Infra.GitMergeAdoptionRequest
    ) -> None:
        def verify() -> None:
            cls._require_reference(repo, request)
            if repo.head.commit.hexsha != request.expected_head or not cls._merge_open(
                Path(repo.git_dir), request.expected_merge_head
            ):
                msg = "prepared source HEAD or merge changed before adoption"
                raise ValueError(msg)

        FlextInfraUtilitiesGitWorktreeIO.commit_ref_transaction(
            repo,
            f"update HEAD\0{request.candidate_oid}\0{request.expected_head}\0",
            verify,
            no_deref=False,
        )

    @staticmethod
    def _read_receipt(
        path: Path, request: m.Infra.GitMergeAdoptionRequest
    ) -> p.Infra.GitMergeAdoptionReceipt | None:
        if not path.is_file():
            return None
        receipt = m.Infra.GitMergeAdoptionReceipt.model_validate_json(path.read_bytes())
        if receipt.request.model_dump(mode="json") != request.model_dump(mode="json"):
            msg = "merge adoption receipt belongs to different source state"
            raise ValueError(msg)
        return receipt

    @staticmethod
    def _merge_open(metadata: Path, merge_head: str) -> bool:
        marker = metadata / "MERGE_HEAD"
        if (metadata / "MERGE_AUTOSTASH").exists():
            msg = "merge adoption cannot retire an active autostash"
            raise ValueError(msg)
        if not marker.is_file():
            return False
        if marker.read_text(encoding=c.DEFAULT_ENCODING).splitlines() != [merge_head]:
            msg = "source MERGE_HEAD changed since merge adoption was planned"
            raise ValueError(msg)
        return True

    @classmethod
    def _project_index(
        cls, repo: Repo, request: p.Infra.GitMergeAdoptionRequest, body: bytes
    ) -> bytes:
        unmerged = {
            row.partition("\t")[2]
            for row in repo.git.ls_files("--unmerged", "-z").split("\0")
            if row
        }
        if unmerged - set(request.paths):
            msg = "merge contains unowned conflict resolutions"
            raise ValueError(msg)
        paths = tuple(Path(path) for path in request.paths)
        if not paths:
            return body
        entries = cls._state_tree_entries(
            request.repo_root, request.expected_tree, paths, no_replace=True
        )
        if any(entry.path not in paths for entry in entries):
            msg = "merge candidate resolution includes undeclared index paths"
            raise ValueError(msg)
        resolved = tuple(path for path in paths if path.as_posix() not in unmerged)
        if resolved and cls.state_snapshot_index(request.repo_root, resolved) != tuple(
            entry for entry in entries if entry.path in resolved
        ):
            msg = "declared merge resolution would replace a stage-zero index entry"
            raise ValueError(msg)
        pending = tuple(path for path in paths if path.as_posix() in unmerged)
        with tempfile.TemporaryDirectory(dir=repo.git_dir) as scratch:
            candidate = Path(scratch) / c.Infra.GIT_INDEX_NAME
            candidate.write_bytes(body)
            cls.state_index_update(
                request.repo_root,
                pending,
                tuple(entry for entry in entries if entry.path in pending),
                index_file=candidate,
            )
            with repo.git.custom_environment(GIT_INDEX_FILE=str(candidate)):
                changed = repo.git.diff(
                    "--name-only", "-z", "--", *cls._state_pathspecs(paths)
                )
                if changed:
                    msg = "working resolution differs from the qualified merge tree"
                    raise ValueError(msg)
            return candidate.read_bytes()


__all__: list[str] = ["FlextInfraUtilitiesGitMergeAdoption"]
