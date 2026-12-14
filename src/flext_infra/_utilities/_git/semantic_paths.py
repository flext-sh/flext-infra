"""Canonical Git responsibility mixin for ``u.Infra``.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
import re
from pathlib import Path

from flext_cli import u

import flext_infra
from flext_infra._utilities import _git
from flext_infra._utilities._git import FlextInfraUtilitiesGitStateFiles


class FlextInfraUtilitiesGitSemanticPaths(FlextInfraUtilitiesGitStateFiles):
    """Own semantic paths operations."""

    @staticmethod
    def git_blob_at(
        root: Path, ref: str, path: str, *, timeout: int
    ) -> flext_infra.p.Result[bytes]:
        """Read a blob without decoding or removing a final newline.

        Returns:
            Exact object bytes or the native failure.

        """
        try:
            payload = _git.FlextInfraGitNative.git.Git(root).cat_file(
                "blob",
                f"{ref}:{path}",
                stdout_as_string=False,
                strip_newline_in_stdout=False,
                kill_after_timeout=timeout,
            )
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return flext_infra.r[bytes].fail_op("git cat-file", exc)
        return flext_infra.r[bytes].ok(payload)

    @staticmethod
    def git_tree_mode(
        root: Path, ref: str, path: str, *, timeout: int
    ) -> flext_infra.p.Result[str]:
        """Read one literal tree entry's mode.

        Returns:
            Octal mode or empty text when absent.

        """
        try:
            output = _git.FlextInfraGitNative.git.Git(root).ls_tree(
                ref, "--", f":(literal){path}", kill_after_timeout=timeout
            )
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return flext_infra.r[str].fail_op("git ls-tree", exc)
        return flext_infra.r[str].ok(output.partition(" ")[0])

    @classmethod
    def git_capture_index_file(
        cls,
        request: flext_infra.p.Infra.GitRelativePathRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitIndexFileState]:
        """Read one stage-zero entry and its immutable blob without staging.

        Returns:
            The exact preimage, or typed absence for an untracked file.

        """
        result_type = flext_infra.r[flext_infra.p.Infra.GitIndexFileState]
        try:
            captured = cls._capture_index_state(request)
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
            AssertionError,
        ) as exc:
            return result_type.fail_op("capture managed artifact index entry", exc)
        return result_type.ok(captured)

    @classmethod
    def _capture_index_state(
        cls,
        request: flext_infra.p.Infra.GitRelativePathRequest,
    ) -> flext_infra.p.Infra.GitIndexFileState:
        """Read the stage-zero entry and blob, or absence for an untracked path.

        Returns:
            The captured index entry with its immutable blob content.

        Raises:
            ValueError: If the index artifact has unresolved stages.

        """
        entries = _git.FlextInfraUtilitiesGitStateSnapshot.state_snapshot_index(
            request.repo_root,
            (Path(request.relative_path),),
        )
        if not entries:
            return flext_infra.m.Infra.GitIndexFileState.model_validate({
                "entry": None,
                "content": None,
            })
        if len(entries) != 1:
            msg = f"index artifact has unresolved stages: {request.relative_path}"
            raise ValueError(msg)
        entry = entries[0]
        return flext_infra.m.Infra.GitIndexFileState.model_validate({
            "entry": entry,
            "content": cls._state_blob_payload(request.repo_root, entry.oid),
        })

    @classmethod
    def git_retire_index_file(
        cls,
        request: flext_infra.p.Infra.GitIndexRetirementRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitBoolReport]:
        """Retire an exact entry after reading it under Git's native write lock.

        Only the index lock's unpublished replacement is discarded on failure.
        No working file or previously published index generation is restored.

        Returns:
            A receipt after the captured path alone leaves the index.

        """
        try:
            return cls._retire_index_locked(request)
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
            AssertionError,
        ) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail_op(
                "retire managed artifact index entry",
                exc,
            )

    @classmethod
    def _retire_index_locked(
        cls,
        request: flext_infra.p.Infra.GitIndexRetirementRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitBoolReport]:
        """Replace the locked index projection with the exact retired entry set.

        Returns:
            A receipt once the captured path alone leaves the index.

        Raises:
            TypeError: If the native index lock returns an invalid descriptor.
            ValueError: If the path is absolute/traversing, the entry changed
                after planning, or the locked index has no captured bytes.

        """
        result_type = flext_infra.r[flext_infra.p.Infra.GitBoolReport]
        relative = cls._retirable_relative_path(request)
        index_path = cls._git_index_path(request.repo_root)
        entries = _git.FlextInfraUtilitiesGitStateSnapshot.state_snapshot_index(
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
        lock = _git.FlextInfraGitNative.util.LockedFD(index_path)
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
        return result_type.ok(flext_infra.m.Infra.GitBoolReport(value=True))

    @staticmethod
    def _retirable_relative_path(
        request: flext_infra.p.Infra.GitIndexRetirementRequest,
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
        request: flext_infra.p.Infra.GitIndexRetirementRequest,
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
        _git.FlextInfraUtilitiesGitStateTrees.state_index_update(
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
        request: flext_infra.p.Infra.GitRepoRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitBoolReport]:
        """Initialize a new Git repository at ``repo_root``.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        try:
            _git.FlextInfraGitNative.git.Repo.init(request.repo_root).close()
        except (
            OSError,
            ValueError,
            _git.FlextInfraGitNative.git.InvalidGitRepositoryError,
        ) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                f"git init failed: {exc}",
                exception=exc,
            )
        return flext_infra.r[flext_infra.p.Infra.GitBoolReport].ok(
            flext_infra.m.Infra.GitBoolReport(value=True)
        )

    @classmethod
    def git_checkout_restore(
        cls,
        request: flext_infra.p.Infra.GitRepoRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitBoolReport]:
        """Restore tracked paths via ``git checkout -- .``.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        try:
            repo = cls._repo(request.repo_root)
            repo.git.checkout("--", ".")
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                str(exc), exception=exc
            )
        except (OSError, ValueError) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                f"git checkout restore failed: {exc}",
                exception=exc,
            )
        return flext_infra.r[flext_infra.p.Infra.GitBoolReport].ok(
            flext_infra.m.Infra.GitBoolReport(value=True)
        )

    @classmethod
    def git_mv_path(
        cls,
        request: flext_infra.p.Infra.GitPathPairRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitBoolReport]:
        """Move a tracked path with ``git mv``.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        try:
            repo = cls._repo(request.repo_root)
            repo.index.move([request.source, request.target])
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                str(exc), exception=exc
            )
        except (OSError, ValueError) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                f"git mv failed: {exc}", exception=exc
            )
        return flext_infra.r[flext_infra.p.Infra.GitBoolReport].ok(
            flext_infra.m.Infra.GitBoolReport(value=True)
        )

    @classmethod
    def git_rm_cached(
        cls,
        request: flext_infra.p.Infra.GitRelativePathRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitBoolReport]:
        """Untrack a path with ``git rm --cached``.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        try:
            repo = cls._repo(request.repo_root)
            repo.index.remove([request.relative_path], cached=True, r=True, f=True)
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                str(exc), exception=exc
            )
        except (OSError, ValueError) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                f"git rm --cached failed: {exc}",
                exception=exc,
            )
        return flext_infra.r[flext_infra.p.Infra.GitBoolReport].ok(
            flext_infra.m.Infra.GitBoolReport(value=True)
        )

    @classmethod
    def git_rm_path(
        cls,
        request: flext_infra.p.Infra.GitRelativePathRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitBoolReport]:
        """Remove a tracked path with ``git rm``.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        try:
            repo = cls._repo(request.repo_root)
            repo.index.remove([request.relative_path], cached=False, r=True, f=True)
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                str(exc), exception=exc
            )
        except (OSError, ValueError) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                f"git rm failed: {exc}", exception=exc
            )
        return flext_infra.r[flext_infra.p.Infra.GitBoolReport].ok(
            flext_infra.m.Infra.GitBoolReport(value=True)
        )

    @staticmethod
    def git_config_values(
        repo_root: Path, keys: tuple[str, ...], *, local: bool = False
    ) -> flext_infra.p.Result[dict[str, str]]:
        """Read the requested Git settings in one NUL-delimited query.

        Returns:
            Last values keyed by the requested spelling, omitting unset keys.

        """
        names: dict[str, str] = {}
        for key in keys:
            section, _, rest = key.partition(".")
            subsection, dot, variable = rest.rpartition(".")
            names[f"{section.lower()}.{subsection}{dot}{variable.lower()}"] = key
        if not names:
            return flext_infra.r[dict[str, str]].ok({})
        pattern = "|".join(map(re.escape, names))
        scope = ("--local",) if local else ()
        try:
            records = _git.FlextInfraGitNative.git.Git(repo_root).config(
                *scope,
                "--null",
                "--get-regexp",
                f"^({pattern})$",
                kill_after_timeout=flext_infra.settings.Infra.git_command_timeout_seconds,
            )
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            if exc.status == 1 and not exc.stdout and not exc.stderr:
                return flext_infra.r[dict[str, str]].ok({})
            return flext_infra.r[dict[str, str]].fail(str(exc), exception=exc)
        except (OSError, ValueError) as exc:
            return flext_infra.r[dict[str, str]].fail(str(exc), exception=exc)
        fields: dict[str, str] = {}
        for record in records.split("\0"):
            name, _, value = record.partition("\n")
            if name in names:
                fields[names[name]] = value
        return flext_infra.r[dict[str, str]].ok(fields)

    @classmethod
    def git_local_author(cls, repo_root: Path) -> flext_infra.p.Result[tuple[str, str]]:
        """Read both checkout-local author fields in one Git invocation.

        Returns:
            Last configured name and email, empty when unset.

        """
        return cls.git_config_values(
            repo_root, ("user.name", "user.email"), local=True
        ).map(
            lambda values: (
                values.get("user.name", "").strip(),
                values.get("user.email", "").strip(),
            )
        )

    @staticmethod
    def git_exclude_path(
        repo_root: Path, *, timeout: int
    ) -> flext_infra.p.Result[Path]:
        """Ask Git for the common exclude file, including linked worktrees.

        Returns:
            Absolute exclude path or the Git failure.

        """
        try:
            path = _git.FlextInfraGitNative.git.Git(repo_root).rev_parse(
                "--path-format=absolute",
                "--git-path",
                "info/exclude",
                kill_after_timeout=timeout,
            )
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return flext_infra.r[Path].fail(str(exc), exception=exc)
        if not path:
            return flext_infra.r[Path].fail(
                f"git resolved no info/exclude for {repo_root}"
            )
        return flext_infra.r[Path].ok(Path(path))

    @staticmethod
    def git_tracked_paths(
        repo_root: Path,
        paths: tuple[Path, ...],
        *,
        timeout: int,
    ) -> flext_infra.p.Result[frozenset[Path]]:
        """Match literal files and directories against the index in one read.

        Returns:
            Requested paths with at least one tracked entry.

        """
        if not paths:
            return flext_infra.r[frozenset[Path]].ok(frozenset())
        try:
            requested = {path.relative_to(repo_root) for path in paths}
            listed = _git.FlextInfraGitNative.git.Git(repo_root).ls_files(
                "-z",
                "--",
                *(f":(literal){path.as_posix()}" for path in requested),
                kill_after_timeout=timeout,
            )
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return flext_infra.r[frozenset[Path]].fail(str(exc), exception=exc)
        matched: set[Path] = set()
        for name in listed.split("\0"):
            if name:
                item = Path(name)
                matched.update(requested.intersection((item, *item.parents)))
        return flext_infra.r[frozenset[Path]].ok(
            frozenset(repo_root / path for path in matched)
        )

    @classmethod
    def git_is_ignored(
        cls,
        request: flext_infra.p.Infra.GitRelativePathRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitBoolReport]:
        """Check the path against Git ignore rules.

        Returns:
            The ignore decision or the original fatal probe failure.

        """
        try:
            _git.FlextInfraGitNative.git.Git(request.repo_root).check_ignore(
                "-q",
                "--",
                request.relative_path,
                kill_after_timeout=flext_infra.settings.Infra.git_command_timeout_seconds,
            )
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            if exc.status != 1:
                return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                    str(exc), exception=exc
                )
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].ok(
                flext_infra.m.Infra.GitBoolReport(value=False)
            )
        except (OSError, ValueError) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                str(exc), exception=exc
            )
        return flext_infra.r[flext_infra.p.Infra.GitBoolReport].ok(
            flext_infra.m.Infra.GitBoolReport(value=True)
        )

    @classmethod
    def git_is_tracked(
        cls,
        request: flext_infra.p.Infra.GitRelativePathRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitBoolReport]:
        """Return whether a relative path is git-tracked.

        Returns:
            Whether a relative path is git-tracked.

        """
        try:
            with cls._repo(request.repo_root) as repo:
                listed = repo.git.ls_files("-z", "--", request.relative_path)
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                f"failed to check tracked status: {exc}",
                exception=exc,
            )
        return flext_infra.r[flext_infra.p.Infra.GitBoolReport].ok(
            flext_infra.m.Infra.GitBoolReport(value=bool(listed.strip())),
        )

    @classmethod
    def git_path_has_history(
        cls,
        request: flext_infra.p.Infra.GitRelativePathRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitBoolReport]:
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
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                f"failed to inspect path history: {exc}",
                exception=exc,
            )
        return flext_infra.r[flext_infra.p.Infra.GitBoolReport].ok(
            flext_infra.m.Infra.GitBoolReport(value=present),
        )

    @classmethod
    def git_add_paths(
        cls,
        request: flext_infra.p.Infra.GitPathsRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitBoolReport]:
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
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                str(exc), exception=exc
            )
        except (OSError, ValueError) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                f"git add failed: {exc}",
                exception=exc,
            )
        return flext_infra.r[flext_infra.p.Infra.GitBoolReport].ok(
            flext_infra.m.Infra.GitBoolReport(value=True)
        )

    @classmethod
    def git_restore_paths(
        cls,
        request: flext_infra.p.Infra.GitCheckoutPathsRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitBoolReport]:
        """Restore tracked paths via ``git checkout --``.

        Returns:
            The resulting ``p.Result[p.Infra.GitBoolReport]``.

        """
        try:
            repo = cls._repo(request.repo_root)
            if request.paths:
                repo.index.checkout(paths=list(request.paths), force=True)
            else:
                repo.git.checkout("--", ".")
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                str(exc), exception=exc
            )
        except (OSError, ValueError) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                f"git restore failed: {exc}",
                exception=exc,
            )
        return flext_infra.r[flext_infra.p.Infra.GitBoolReport].ok(
            flext_infra.m.Infra.GitBoolReport(value=True)
        )

    @classmethod
    def git_commit_selected(
        cls,
        root: Path,
        paths: tuple[Path, ...],
        *,
        base: str,
        message: str,
        timeout: int,
    ) -> flext_infra.p.Result[str]:
        """Commit only the selected paths through native hooks and prove the tree.

        Returns:
            The committed object id when HEAD, its parent and tree match the
            prepared candidate. An ambiguous result is never retried.

        """
        result = flext_infra.r[str]
        if not paths or any(
            not path.parts
            or path.is_absolute()
            or ".." in path.parts
            or flext_infra.c.GIT_DIR_NAME in path.parts
            for path in paths
        ):
            return result.fail("scoped commit requires repository-relative files")
        try:
            return cls._commit_selected(root, paths, base, message, timeout)
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return result.fail_op("scoped Git commit", exc)

    @classmethod
    def _commit_selected(
        cls, root: Path, paths: tuple[Path, ...], base: str, message: str, timeout: int
    ) -> flext_infra.p.Result[str]:
        git = _git.FlextInfraGitNative.git.Git(root)
        specs = tuple(f":(literal){path}" for path in paths)
        result = flext_infra.r[str]
        trees = _git.FlextInfraUtilitiesGitStateTrees
        with (
            trees.state_publication_index(root, base, (), ()) as index,
            git.custom_environment(GIT_INDEX_FILE=str(index)),
        ):
            git.add("--force", "--all", "--", *specs, kill_after_timeout=timeout)
            expected = git.write_tree(kill_after_timeout=timeout)
        untracked = _git.FlextInfraUtilitiesGitWorktreeStatus.git_untracked_paths(
            root, paths=paths, timeout=timeout
        )
        if untracked.failure:
            return result.from_failure(untracked)
        new = frozenset(untracked.value)
        if new:
            git.add(
                "--intent-to-add",
                "--",
                *(f":(literal){path}" for path in paths if path in new),
                kill_after_timeout=timeout,
            )
        output = git(c=("core.abbrev=no", "color.ui=false")).commit(
            "--only",
            "--cleanup=verbatim",
            "-m",
            message,
            "--",
            *specs,
            env={
                "LC_ALL": os.environ.get("LC_ALL", ""),
                "LANGUAGE": os.environ.get("LANGUAGE", ""),
            },
            kill_after_timeout=timeout,
        )
        oid = cls._commit_output_oid(output)
        if not oid:
            return result.fail("scoped Git commit did not report one exact OID")
        actual = git.rev_parse(
            "HEAD", f"{oid}^1", f"{oid}^{{tree}}", kill_after_timeout=timeout
        )
        if actual.splitlines() != [oid, base, expected]:
            return result.fail(
                "scoped commit differs from its verified HEAD, parent or tree"
            )
        return result.ok(oid)

    @classmethod
    def git_commit(
        cls,
        request: flext_infra.p.Infra.GitCommitRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitOidReport]:
        """Create a commit with the staged tree, gated by the repository hooks.

        Returns:
            The resulting ``p.Result[p.Infra.GitOidReport]``.

        """
        try:
            return cls._commit_with_hooks(cls._repo(request.repo_root), request.message)
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[flext_infra.p.Infra.GitOidReport].fail(
                str(exc), exception=exc
            )
        except (OSError, ValueError) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitOidReport].fail(
                f"git commit failed: {exc}",
                exception=exc,
            )

    @classmethod
    def _commit_with_hooks(
        cls, repo: _git.FlextInfraGitNative.git.Repo, message: str
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitOidReport]:
        """Commit with native hooks and verify the returned commit identity.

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
            message,
            env={
                "LC_ALL": os.environ.get("LC_ALL", ""),
                "LANGUAGE": os.environ.get("LANGUAGE", ""),
            },
        )
        oid = cls._commit_output_oid(output)
        if not oid:
            return flext_infra.r[flext_infra.p.Infra.GitOidReport].fail(
                "native Git committed but did not report a full object ID"
            )
        commit = repo.commit(oid)
        parent = commit.parents[0].hexsha if commit.parents else None
        if (
            parent != expected_parent
            or cls._commit_head_reference(repo) != expected_ref
            or repo.head.commit.hexsha != oid
        ):
            return flext_infra.r[flext_infra.p.Infra.GitOidReport].fail(
                f"native Git committed {oid} but the elected HEAD or parent changed"
            )
        return flext_infra.r[flext_infra.p.Infra.GitOidReport].ok(
            flext_infra.m.Infra.GitOidReport(oid=oid)
        )

    @staticmethod
    def _commit_head_reference(repo: _git.FlextInfraGitNative.git.Repo) -> str:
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
                if oid != token and flext_infra.c.Infra.GIT_COMMIT_OID_RE.fullmatch(
                    oid
                ):
                    candidates.append(oid)
                    break
        return candidates[0] if len(candidates) == 1 else ""


__all__: list[str] = ["FlextInfraUtilitiesGitSemanticPaths"]
