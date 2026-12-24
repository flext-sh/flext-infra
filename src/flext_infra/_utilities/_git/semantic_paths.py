"""Canonical Git responsibility mixin for ``u.Infra``.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path

from flext_cli import u
from git import GitCommandError, InvalidGitRepositoryError, Repo
from gitdb.util import LockedFD

from flext_infra import c, m, p, r, settings
from flext_infra._utilities._git import (
    FlextInfraUtilitiesGitStateFiles,
    FlextInfraUtilitiesGitStateSnapshot,
    FlextInfraUtilitiesGitStateTrees,
)


class FlextInfraUtilitiesGitSemanticPaths(FlextInfraUtilitiesGitStateFiles):
    """Own semantic paths operations."""

    @staticmethod
    def git_command_interrupted(error: BaseException | None, signum: int) -> bool:
        """Return whether Git was terminated by the specified signal."""
        return isinstance(error, GitCommandError) and error.status == -signum

    @staticmethod
    def git_tracked_inventory(
        root: Path,
    ) -> p.Result[tuple[tuple[p.Infra.GitWorktreeIndexEntry, ...], frozenset[str]]]:
        """Read tracked entries and classify text in the same checkout scope.

        Returns:
            Stage-zero entries and nonempty text paths relative to the caller.

        """
        result = r[tuple[tuple[p.Infra.GitWorktreeIndexEntry, ...], frozenset[str]]]
        request = m.Cli.RunRequest(
            cwd=root,
            check=False,
            timeout=settings.Infra.git_command_timeout_seconds,
            remove_env_keys=c.Infra.GIT_REPOSITORY_ENV_KEYS,
        )
        listing = u.Cli.run([c.Infra.GIT, "ls-files", "--stage", "-z"], request)
        if listing.failure:
            return result.from_failure(listing)
        index = listing.value
        if not u.Cli.process_succeeded(index.outcome) or index.stderr.strip():
            return result.fail(
                f"git ls-files inventory failed (exit "
                f"{index.outcome.raw_return_code}): "
                f"{index.stderr.strip() or index.stdout.strip()}"
            )
        try:
            entries = FlextInfraUtilitiesGitStateSnapshot.state_index_entries(
                index.stdout
            )
        except ValueError as exc:
            return result.fail(str(exc), exception=exc)
        if not entries:
            return result.ok((entries, frozenset()))
        classified = FlextInfraUtilitiesGitSemanticPaths._nonempty_text_paths(request)
        if classified.failure:
            return result.from_failure(classified)
        return result.ok((entries, classified.value))

    @staticmethod
    def _nonempty_text_paths(request: m.Cli.RunRequest) -> p.Result[frozenset[str]]:
        """Classify nonempty text paths in the same checkout scope.

        Returns:
            The nonempty text paths, or the classification failure.

        """
        classified = u.Cli.run(
            [c.Infra.GIT, "grep", "--threads=1", "-I", "-l", "-z", "-e", "", "--"],
            request,
        )
        if classified.failure:
            return r[frozenset[str]].from_failure(classified)
        grep = classified.value
        outcome = grep.outcome
        if (
            outcome.timed_out
            or outcome.forwarded_signal is not None
            or outcome.raw_return_code not in {0, 1}
            or grep.stderr.strip()
        ):
            return r[frozenset[str]].fail(
                f"git grep text classification failed (exit "
                f"{outcome.raw_return_code}): "
                f"{grep.stderr.strip() or grep.stdout.strip()}"
            )
        return r[frozenset[str]].ok(frozenset(grep.stdout.split("\0")) - {""})

    @classmethod
    def git_verify_replay(
        cls,
        root: Path,
        path: str,
        render: Callable[[bytes], p.Result[bytes]],
    ) -> p.Result[bool]:
        """Verify a deterministic lane edit before accepting the incoming file.

        Returns:
            Whether the lane is exactly reproducible and the base is renderable.

        """
        try:
            entries = cls._repo(root).index.entries
            stages: list[bytes] = []
            for stage in (1, 2, 3):
                item = entries.get((path, stage))
                if item is None or item.mode != c.Infra.GIT_MODE_FILE:
                    return r[bool].ok(value=False)
                stages.append(cls._state_blob_payload(root, item.hexsha))
        except (GitCommandError, OSError, TypeError, ValueError, AssertionError) as exc:
            return r[bool].fail_op("read conflicted index stages", exc)
        ancestor, lane, base = stages
        expected = render(ancestor)
        if expected.failure:
            return r[bool].from_failure(expected)
        if expected.value != lane:
            return r[bool].ok(value=False)
        return render(base).map(lambda _: True)

    @classmethod
    def git_base_declares_projection(cls, root: Path, path: str) -> p.Result[bool]:
        """Read whether the incoming side of a conflict declares itself whole.

        The header of the file is the ownership record every governed
        repository carries, so the decision needs no path list beside it.

        Returns:
            Whether the base's version carries the ``full`` policy.

        """
        try:
            item = cls._repo(root).index.entries.get((path, 3))
            if item is None or item.mode != c.Infra.GIT_MODE_FILE:
                return r[bool].ok(value=False)
            header = c.Infra.GENERATED_HEADER_RE.match(
                cls._state_blob_payload(root, item.hexsha)
            )
        except (GitCommandError, OSError, TypeError, ValueError, AssertionError) as exc:
            return r[bool].fail_op("read the incoming side of a conflict", exc)
        return r[bool].ok(
            value=header is not None
            and header["policy"] == c.Infra.MANAGED_FILE_POLICY_FULL.encode()
        )

    @classmethod
    def git_capture_index_file(
        cls,
        request: p.Infra.GitRelativePathRequest,
    ) -> p.Result[p.Infra.GitIndexFileState]:
        """Read one stage-zero entry and its immutable blob without staging.

        Returns:
            The exact preimage, or typed absence for an untracked file.

        """
        result_type = r[p.Infra.GitIndexFileState]
        try:
            captured = cls._capture_index_state(request)
        except (GitCommandError, OSError, ValueError, AssertionError) as exc:
            return result_type.fail_op("capture managed artifact index entry", exc)
        return result_type.ok(captured)

    @classmethod
    def _capture_index_state(
        cls,
        request: p.Infra.GitRelativePathRequest,
    ) -> p.Infra.GitIndexFileState:
        """Read the stage-zero entry and blob, or absence for an untracked path.

        Returns:
            The captured index entry with its immutable blob content.

        Raises:
            ValueError: If the index artifact has unresolved stages.

        """
        entries = FlextInfraUtilitiesGitStateSnapshot.state_snapshot_index(
            request.repo_root,
            (Path(request.relative_path),),
        )
        if not entries:
            return m.Infra.GitIndexFileState.model_validate({
                "entry": None,
                "content": None,
            })
        if len(entries) != 1:
            msg = f"index artifact has unresolved stages: {request.relative_path}"
            raise ValueError(msg)
        entry = entries[0]
        return m.Infra.GitIndexFileState.model_validate({
            "entry": entry,
            "content": cls._state_blob_payload(request.repo_root, entry.oid),
        })

    @classmethod
    def git_retire_index_file(
        cls,
        request: p.Infra.GitIndexRetirementRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Retire an exact entry after reading it under Git's native write lock.

        Only the index lock's unpublished replacement is discarded on failure.
        No working file or previously published index generation is restored.

        Returns:
            A receipt after the captured path alone leaves the index.

        """
        try:
            return cls._retire_index_locked(request)
        except (GitCommandError, OSError, ValueError, AssertionError) as exc:
            return r[p.Infra.GitBoolReport].fail_op(
                "retire managed artifact index entry",
                exc,
            )

    @classmethod
    def _retire_index_locked(
        cls,
        request: p.Infra.GitIndexRetirementRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Replace the locked index projection with the exact retired entry set.

        Returns:
            A receipt once the captured path alone leaves the index.

        Raises:
            TypeError: If the native index lock returns an invalid descriptor.
            ValueError: If the path is absolute/traversing, the entry changed
                after planning, or the locked index has no captured bytes.

        """
        result_type = r[p.Infra.GitBoolReport]
        relative = cls._retirable_relative_path(request)
        index_path = cls._git_index_path(request.repo_root)
        entries = FlextInfraUtilitiesGitStateSnapshot.state_snapshot_index(
            request.repo_root,
            (relative,),
        )
        if len(entries) != 1 or entries[0] != request.entry:
            msg = f"index artifact changed after planning: {relative}"
            raise ValueError(msg)
        captured = u.Cli.atomic_read_binary_file_state(index_path, required=True)
        if captured.failure:
            return result_type.from_failure(captured)
        if captured.value.content is None:
            msg = "the locked index has no captured bytes"
            raise ValueError(msg)
        lock = LockedFD(index_path)
        committed = False
        try:
            descriptor = lock.open(write=True, stream=False)
            if type(descriptor) is not int:
                msg = "the index lock did not return a raw file descriptor"
                raise TypeError(msg)
            FlextInfraUtilitiesGitSemanticPaths._write_index_replacement(
                request,
                index_path,
                descriptor,
                captured.value.content,
            )
            lock.commit()
            committed = True
        finally:
            if not committed:
                lock.rollback()
        return result_type.ok(m.Infra.GitBoolReport(value=True))

    @staticmethod
    def _retirable_relative_path(
        request: p.Infra.GitIndexRetirementRequest,
    ) -> Path:
        """Return the index-relative path, rejecting absolute or traversing input.

        Returns:
            The validated repository-relative index path.

        Raises:
            ValueError: If the path is absolute or escapes the repository.

        """
        relative = request.entry.path
        if relative.is_absolute() or ".." in relative.parts:
            msg = f"index artifact path must be relative: {relative}"
            raise ValueError(msg)
        return relative

    @staticmethod
    def _write_index_replacement(
        request: p.Infra.GitIndexRetirementRequest,
        index_path: Path,
        descriptor: int,
        content: bytes,
    ) -> None:
        """Persist the verified preimage and re-stage the retirement in the lock.

        Args:
            request: The validated retirement request.
            index_path: The index file whose lock projection is rewritten.
            descriptor: The open write descriptor of the index lock.
            content: The verified preimage bytes to persist.

        """
        with os.fdopen(descriptor, "wb", closefd=False) as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        lock_path = index_path.with_name(f"{index_path.name}.lock")
        FlextInfraUtilitiesGitStateTrees.state_index_update(
            request.repo_root,
            (request.entry.path,),
            (),
            index_file=lock_path,
        )
        with lock_path.open("rb") as produced:
            os.fsync(produced.fileno())

    @classmethod
    def git_init(
        cls,
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Initialize a new Git repository at ``repo_root``.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        try:
            Repo.init(request.repo_root).close()
        except (OSError, ValueError, InvalidGitRepositoryError) as exc:
            return r[p.Infra.GitBoolReport].fail(
                f"git init failed: {exc}",
                exception=exc,
            )
        return r[p.Infra.GitBoolReport].ok(m.Infra.GitBoolReport(value=True))

    @classmethod
    def git_checkout_restore(
        cls,
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Restore tracked paths via ``git checkout -- .``.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        try:
            repo = cls._repo(request.repo_root)
            repo.git.checkout("--", ".")
        except GitCommandError as exc:
            return r[p.Infra.GitBoolReport].fail(str(exc), exception=exc)
        except (OSError, ValueError) as exc:
            return r[p.Infra.GitBoolReport].fail(
                f"git checkout restore failed: {exc}",
                exception=exc,
            )
        return r[p.Infra.GitBoolReport].ok(m.Infra.GitBoolReport(value=True))

    @classmethod
    def git_mv_path(
        cls,
        request: p.Infra.GitPathPairRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Move a tracked path with ``git mv``.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        try:
            repo = cls._repo(request.repo_root)
            repo.index.move([request.source, request.target])
        except GitCommandError as exc:
            return r[p.Infra.GitBoolReport].fail(str(exc), exception=exc)
        except (OSError, ValueError) as exc:
            return r[p.Infra.GitBoolReport].fail(f"git mv failed: {exc}", exception=exc)
        return r[p.Infra.GitBoolReport].ok(m.Infra.GitBoolReport(value=True))

    @classmethod
    def git_rm_cached(
        cls,
        request: p.Infra.GitRelativePathRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Untrack a path with ``git rm --cached``.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        try:
            repo = cls._repo(request.repo_root)
            repo.index.remove([request.relative_path], cached=True, r=True, f=True)
        except GitCommandError as exc:
            return r[p.Infra.GitBoolReport].fail(str(exc), exception=exc)
        except (OSError, ValueError) as exc:
            return r[p.Infra.GitBoolReport].fail(
                f"git rm --cached failed: {exc}",
                exception=exc,
            )
        return r[p.Infra.GitBoolReport].ok(m.Infra.GitBoolReport(value=True))

    @classmethod
    def git_rm_path(
        cls,
        request: p.Infra.GitRelativePathRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Remove a tracked path with ``git rm``.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        try:
            repo = cls._repo(request.repo_root)
            repo.index.remove([request.relative_path], cached=False, r=True, f=True)
        except GitCommandError as exc:
            return r[p.Infra.GitBoolReport].fail(str(exc), exception=exc)
        except (OSError, ValueError) as exc:
            return r[p.Infra.GitBoolReport].fail(f"git rm failed: {exc}", exception=exc)
        return r[p.Infra.GitBoolReport].ok(m.Infra.GitBoolReport(value=True))

    @classmethod
    def git_is_tracked(
        cls,
        request: p.Infra.GitRelativePathRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Return whether a relative path is git-tracked.

        Returns:
            Whether a relative path is git-tracked.

        """
        try:
            with cls._repo(request.repo_root) as repo:
                listed = repo.git.ls_files(
                    "-z",
                    "--",
                    request.relative_path,
                    kill_after_timeout=settings.Infra.git_command_timeout_seconds,
                )
        except (GitCommandError, OSError, ValueError) as exc:
            return r[p.Infra.GitBoolReport].fail(
                f"failed to check tracked status: {exc}",
                exception=exc,
            )
        return r[p.Infra.GitBoolReport].ok(
            m.Infra.GitBoolReport(value=bool(listed.strip())),
        )

    @classmethod
    def git_is_ignored(
        cls,
        request: p.Infra.GitRelativePathRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Check ignore rules against the current index, including linked worktrees.

        Returns:
            A negative answer only for exit one. Fatal probes propagate.

        """
        try:
            with cls._repo(request.repo_root) as repo:
                status, _, error = repo.git.check_ignore(
                    "-q",
                    "--",
                    request.relative_path,
                    with_extended_output=True,
                    with_exceptions=False,
                    kill_after_timeout=settings.Infra.git_command_timeout_seconds,
                )
        except (GitCommandError, OSError, ValueError) as exc:
            return r[p.Infra.GitBoolReport].fail(str(exc), exception=exc)
        if status not in {0, 1}:
            return r[p.Infra.GitBoolReport].fail(
                f"git check-ignore exited {status}: {error}"
            )
        return r[p.Infra.GitBoolReport].ok(m.Infra.GitBoolReport(value=status == 0))

    @classmethod
    def git_path_has_history(
        cls,
        request: p.Infra.GitRelativePathRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Report whether any native repository ref contains the declared path.

        Returns:
            The native history observation, or its original Git failure.

        """
        try:
            with cls._repo(request.repo_root) as repo:
                history = repo.iter_commits(
                    "--all",
                    paths=request.relative_path,
                    max_count=1,
                )
                present = next(history, None) is not None
        except (GitCommandError, OSError, ValueError) as exc:
            return r[p.Infra.GitBoolReport].fail(
                f"failed to inspect path history: {exc}",
                exception=exc,
            )
        return r[p.Infra.GitBoolReport].ok(
            m.Infra.GitBoolReport(value=present),
        )

    @classmethod
    def git_add_paths(
        cls,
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
        try:
            repo = cls._repo(request.repo_root)
            repo.git.add("--force", "--all", "--", *request.paths)
        except GitCommandError as exc:
            return r[p.Infra.GitBoolReport].fail(str(exc), exception=exc)
        except (OSError, ValueError) as exc:
            return r[p.Infra.GitBoolReport].fail(
                f"git add failed: {exc}",
                exception=exc,
            )
        return r[p.Infra.GitBoolReport].ok(m.Infra.GitBoolReport(value=True))

    @classmethod
    def git_restore_paths(
        cls,
        request: p.Infra.GitCheckoutPathsRequest,
    ) -> p.Result[p.Infra.GitBoolReport]:
        """Restore tracked paths from the index, or reset them to HEAD.

        ``staged`` selects the discard generation: the index and the worktree
        both return to HEAD, so a change already staged cannot survive as
        residue. Without it only the worktree is restored from the index.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        try:
            repo = cls._repo(request.repo_root)
            cls._restore_paths(repo, request)
        except GitCommandError as exc:
            return r[p.Infra.GitBoolReport].fail(str(exc), exception=exc)
        except (OSError, ValueError) as exc:
            return r[p.Infra.GitBoolReport].fail(
                f"git restore failed: {exc}",
                exception=exc,
            )
        return r[p.Infra.GitBoolReport].ok(m.Infra.GitBoolReport(value=True))

    @staticmethod
    def _restore_paths(
        repo: Repo,
        request: p.Infra.GitCheckoutPathsRequest,
    ) -> None:
        """Apply the requested restore generation to one repository.

        Args:
            repo: The opened repository.
            request: The paths and the requested generation.

        """
        if request.staged:
            repo.git.restore(
                "--source=HEAD",
                "--staged",
                "--worktree",
                "--",
                *(request.paths or (".",)),
            )
        elif request.paths:
            repo.index.checkout(paths=list(request.paths), force=True)
        else:
            repo.git.checkout("--", ".")

    @classmethod
    def git_commit(
        cls,
        request: p.Infra.GitCommitRequest,
    ) -> p.Result[p.Infra.GitOidReport]:
        """Commit the staged tree with the requested Git hook policy.

        Returns:
            The resulting ``p.Result[p.Infra.GitOidReport]``.

        """
        try:
            return cls._commit_staged(cls._repo(request.repo_root), request)
        except GitCommandError as exc:
            return r[p.Infra.GitOidReport].fail(str(exc), exception=exc)
        except (OSError, ValueError) as exc:
            return r[p.Infra.GitOidReport].fail(
                f"git commit failed: {exc}",
                exception=exc,
            )

    @classmethod
    def _commit_staged(
        cls, repo: Repo, request: p.Infra.GitCommitRequest
    ) -> p.Result[p.Infra.GitOidReport]:
        """Commit through Git and verify the returned commit identity.

        Returns:
            The committed object identity or an explicit verification failure.

        """
        expected_ref = cls._commit_head_reference(repo)
        expected_parent = repo.head.commit.hexsha if repo.head.is_valid() else None
        # GitPython forces LC_ALL=C and LANGUAGE=C on every git child; the
        # hooks it runs get the caller's own values back (inline env is applied
        # last). An empty LC_ALL is ignored, so LANG and LC_* still apply.
        output = repo.git(c=("core.abbrev=no", "color.ui=false")).commit(
            "--allow-empty",
            "--cleanup=verbatim",
            "-m",
            request.message,
            no_verify=request.no_verify,
            env={
                "LC_ALL": os.environ.get("LC_ALL", ""),
                "LANGUAGE": os.environ.get("LANGUAGE", ""),
            },
        )
        oid = cls._commit_output_oid(output)
        if not oid:
            return r[p.Infra.GitOidReport].fail(
                "native Git committed but did not report a full object ID"
            )
        commit = repo.commit(oid)
        parent = commit.parents[0].hexsha if commit.parents else None
        if (
            parent != expected_parent
            or cls._commit_head_reference(repo) != expected_ref
            or repo.head.commit.hexsha != oid
        ):
            return r[p.Infra.GitOidReport].fail(
                f"native Git committed {oid} but the elected HEAD or parent changed"
            )
        return r[p.Infra.GitOidReport].ok(m.Infra.GitOidReport(oid=oid))

    @staticmethod
    def _commit_head_reference(repo: Repo) -> str:
        reference = (
            repo.head.path if repo.head.is_detached else repo.head.reference.path
        )
        return str(reference)

    @staticmethod
    def _commit_output_oid(output: str) -> str:
        # Git prints the object it wrote, even after the post-commit hook.
        candidates: list[str] = []
        for line in output.splitlines():
            if not line.startswith("["):
                continue
            for token in line.split():
                oid = token.removesuffix("]")
                if oid != token and c.Infra.GIT_COMMIT_OID_RE.fullmatch(oid):
                    candidates.append(oid)
                    break
        return candidates[0] if len(candidates) == 1 else ""


__all__: list[str] = ["FlextInfraUtilitiesGitSemanticPaths"]
