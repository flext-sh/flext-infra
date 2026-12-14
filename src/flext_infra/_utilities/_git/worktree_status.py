"""Canonical Git responsibility mixin for ``u.Infra``.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from itertools import batched
from pathlib import Path

import flext_infra
from flext_infra._utilities import _git
from flext_infra._utilities._git import FlextInfraUtilitiesGitRepo


class FlextInfraUtilitiesGitWorktreeStatus(FlextInfraUtilitiesGitRepo):
    """Own worktree status operations."""

    @staticmethod
    def git_staged_paths(
        root: Path, *, timeout: int, paths: tuple[Path, ...] = ()
    ) -> flext_infra.p.Result[tuple[Path, ...]]:
        """Read staged paths without losing rename sources or special filenames.

        Returns:
            Repository-relative paths in Git order, or the native failure.

        """
        result = flext_infra.r[tuple[Path, ...]]
        try:
            rows = _git.FlextInfraGitNative.git.Git(root).diff(
                "--cached",
                "--name-only",
                "--no-renames",
                "--ignore-submodules=none",
                "-z",
                "--",
                *(f":(literal){path.as_posix()}" for path in paths),
                kill_after_timeout=timeout,
            )
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return result.fail_op("git diff --cached", exc)
        return result.ok(tuple(Path(row) for row in rows.split("\0") if row))

    @classmethod
    def git_modified_patches(
        cls, root: Path, paths: tuple[Path, ...], *, timeout: int
    ) -> flext_infra.p.Result[dict[Path, tuple[str, bool]]]:
        """Pair in-place patches with index membership in two reads per batch.

        Returns:
            Literal paths with their complete patch and staged flag. A malformed
            or incomplete stream fails before any path can receive another patch.

        """
        result = flext_infra.r[dict[Path, tuple[str, bool]]]
        try:
            return cls._modified_patches(root, paths, timeout)
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return result.fail_op("git diff --raw --patch", exc)

    @classmethod
    def _modified_patches(
        cls, root: Path, paths: tuple[Path, ...], timeout: int
    ) -> flext_infra.p.Result[dict[Path, tuple[str, bool]]]:
        result = flext_infra.r[dict[Path, tuple[str, bool]]]
        patches: dict[Path, tuple[str, bool]] = {}
        git = _git.FlextInfraGitNative.git.Git(root)
        for batch in batched(paths, 128, strict=False):
            raw = git.diff(
                "--raw",
                "--patch",
                "-z",
                "--no-renames",
                "--diff-filter=M",
                "--no-color",
                "--no-ext-diff",
                "--no-textconv",
                "--src-prefix=a/",
                "--dst-prefix=b/",
                "HEAD",
                "--",
                *(f":(literal){path.as_posix()}" for path in batch),
                kill_after_timeout=timeout,
                strip_newline_in_stdout=False,
            )
            if not raw:
                continue
            metadata, separator, body = raw.partition("\0\0")
            rows = metadata.split("\0")
            if not separator or len(rows) % 2 or not body.startswith("diff --git "):
                return result.fail("incomplete git diff --raw --patch stream")
            names = tuple(Path(name) for name in rows[1::2])
            if not set(names).issubset(batch) or len(set(names)) != len(names):
                return result.fail("unexpected paths in git diff --raw --patch")
            staged = cls.git_staged_paths(root, paths=names, timeout=timeout)
            if staged.failure:
                return result.from_failure(staged)
            indexed = frozenset(staged.value)
            parts = re.split(r"(?m)^(?=diff --git )", body)[1:]
            for path, patch in zip(names, parts, strict=True):
                patches[path] = patch, path in indexed
        return result.ok(patches)

    @staticmethod
    def git_worktree_changes(
        root: Path,
        *,
        timeout: int,
        include_ignored: tuple[Path, ...] = (),
        unstaged: bool = False,
        intent_only: bool = False,
    ) -> flext_infra.p.Result[tuple[tuple[str, Path], ...]]:
        """Report literal changes, excluding dirt inside child repositories.

        Returns:
            Ordered, unique paths. A rename includes both sides unless only
            pending worktree changes were requested.

        """
        result = flext_infra.r[tuple[tuple[str, Path], ...]]
        git = _git.FlextInfraGitNative.git.Git(root)
        scope = (
            ("--ignored=matching", "--", *(f":(literal){p}" for p in include_ignored))
            if include_ignored else ()
        )
        try:
            with git.custom_environment(
                GIT_OPTIONAL_LOCKS=flext_infra.c.ParserBooleanToken.ZERO
            ):
                raw = git.status(
                    "--porcelain", "-z", "--untracked-files=all",
                    "--ignore-submodules=dirty", *scope, kill_after_timeout=timeout,
                )
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return result.fail_op("git status --porcelain", exc)
        changes: dict[Path, str] = {}
        fields = iter(raw.split("\0"))
        for row in fields:
            if not row:
                continue
            status = row[:2]
            if not row[3:] or row[2] != " ":
                return result.fail("malformed Git porcelain entry")
            original = ""
            if "R" in status or "C" in status:
                original = next(fields, "")
                if not original:
                    return result.fail("missing Git rename or copy source")
            if (unstaged and status[1] == " ") or (intent_only and status != " A"):
                continue
            letter = "??" if status == "??" else (status[0].strip() or status[1])
            changes.setdefault(Path(row[3:]), letter)
            if original and not unstaged:
                changes.setdefault(Path(original), "D")
        return result.ok(tuple((code, path) for path, code in changes.items()))

    @staticmethod
    def git_untracked_paths(
        root: Path, *, timeout: int, paths: tuple[Path, ...] = ()
    ) -> flext_infra.p.Result[tuple[Path, ...]]:
        """List non-ignored untracked files, optionally limited to literal paths.

        Returns:
            Relative paths or the native lookup failure.

        """
        result = flext_infra.r[tuple[Path, ...]]
        try:
            rows = _git.FlextInfraGitNative.git.Git(root).ls_files(
                "--others",
                "--exclude-standard",
                "-z",
                "--",
                *(f":(literal){path}" for path in paths),
                kill_after_timeout=timeout,
            )
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return result.fail_op("git ls-files --others", exc)
        return result.ok(tuple(Path(row) for row in rows.split("\0") if row))

    @staticmethod
    def git_check_resolution(
        root: Path, paths: tuple[str, ...], *, timeout: int
    ) -> flext_infra.p.Result[bool]:
        """Check conflict resolutions against the current side before staging.

        Returns:
            Success or the native conflict-marker diagnostic.

        """
        try:
            _git.FlextInfraGitNative.git.Git(root).diff(
                "--ours",
                "--check",
                "--",
                *(f":(literal){path}" for path in paths),
                kill_after_timeout=timeout,
            )
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return flext_infra.r[bool].fail_op("git diff --ours --check", exc)
        return flext_infra.r[bool].ok(value=True)

    @staticmethod
    def git_worktree_counts(
        worktree_root: Path,
        integration_branch: str = "main",
    ) -> tuple[int | None, int | None]:
        """Probe both retirement facts in one status call when upstream exists.

        Returns:
            Dirty entries and commits ahead, or None for unknown facts.

        """
        git = _git.FlextInfraGitNative.git.Git(worktree_root)
        timeout = flext_infra.settings.Infra.git_command_timeout_seconds
        try:
            with git.custom_environment(
                GIT_OPTIONAL_LOCKS=flext_infra.c.ParserBooleanToken.ZERO
            ):
                status = git.status(
                    "--porcelain=v2",
                    "--branch",
                    "--ahead-behind",
                    kill_after_timeout=timeout,
                )
        except (_git.FlextInfraGitNative.git.GitCommandError, OSError, ValueError):
            return None, None
        dirty = 0
        ahead = None
        for line in status.splitlines():
            if line.startswith("# branch.ab +"):
                count = line.removeprefix("# branch.ab +").partition(" ")[0]
                if count.isdecimal():
                    ahead = int(count)
            elif line and not line.startswith("# "):
                dirty += 1
        if ahead is not None:
            return dirty, ahead
        try:
            count = git.rev_list(
                "--count",
                f"origin/{integration_branch}..HEAD",
                kill_after_timeout=timeout,
            )
        except (_git.FlextInfraGitNative.git.GitCommandError, OSError, ValueError):
            return dirty, None
        return dirty, int(count) if count.isdecimal() else None

    @classmethod
    def _lifecycle_porcelain(
        cls, repo: _git.FlextInfraGitNative.git.Repo, repo_path: Path, porcelain: str
    ) -> str:
        if not porcelain.startswith("?? ") and "\n?? " not in porcelain:
            return porcelain
        registered = {
            entry.path
            for entry in cls._registered_worktree_entries(
                repo.git.worktree(flext_infra.c.Action.LIST, "--porcelain"),
            )
        }
        administrative = {
            path.relative_to(repo_path).as_posix().rstrip("/")
            for path in registered
            if path != repo_path and path.is_relative_to(repo_path)
        }
        retained: list[str] = []
        for line in porcelain.splitlines():
            candidate = (
                line[flext_infra.c.Infra.GIT_PORCELAIN_PATH_OFFSET :].rstrip("/")
                if len(line) > flext_infra.c.Infra.GIT_PORCELAIN_PATH_OFFSET
                else ""
            )
            if line.startswith("?? ") and candidate in administrative:
                continue
            retained.append(line)
        return "\n".join(retained)

    @classmethod
    def git_status(
        cls,
        request: flext_infra.p.Infra.GitStatusRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitStatusReport]:
        """Capture porcelain status for one repository.

        The report carries the lifecycle porcelain (registered nested worktrees
        excluded) so ``dirty`` and every consumer reading ``porcelain`` grade
        the same lines; administrative worktrees are never repository change.

        Returns:
            The resulting ``p.Result[p.Infra.GitStatusReport]``.

        """
        repo_path = request.repo_root.expanduser().resolve()
        try:
            repo = cls._repo(repo_path)
            with repo.git.custom_environment(
                GIT_OPTIONAL_LOCKS=flext_infra.c.ParserBooleanToken.ZERO
            ):
                lifecycle = cls._lifecycle_porcelain(
                    repo,
                    repo_path,
                    repo.git.status("--porcelain", "--untracked-files=all"),
                )
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[flext_infra.p.Infra.GitStatusReport].fail(
                str(exc), exception=exc
            )
        except (OSError, ValueError) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitStatusReport].fail(
                f"git status failed: {exc}",
                exception=exc,
            )
        return flext_infra.r[flext_infra.p.Infra.GitStatusReport].ok(
            flext_infra.m.Infra.GitStatusReport(
                repo_root=repo_path,
                porcelain=lifecycle,
                dirty=bool(lifecycle.strip()),
            ),
        )

    @classmethod
    def git_repository_head(
        cls,
        request: flext_infra.p.Infra.GitRepoRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitOidReport]:
        """Capture the current repository HEAD as a typed oid report.

        Returns:
            The resulting ``p.Result[p.Infra.GitOidReport]``.

        """
        oid = cls._git_head_oid(request.repo_root)
        if oid.failure:
            return flext_infra.r[flext_infra.p.Infra.GitOidReport].from_failure(oid)
        return flext_infra.r[flext_infra.p.Infra.GitOidReport].ok(
            flext_infra.m.Infra.GitOidReport(oid=oid.value)
        )

    @classmethod
    def git_changed_paths(
        cls,
        request: flext_infra.p.Infra.GitRepoRequest,
    ) -> flext_infra.p.Result[Sequence[Path]]:
        """Return literal staged, unstaged, and untracked paths without resolving links.

        Returns:
            Every existing staged, unstaged, or untracked path in one repo.

        """
        repo_path = request.repo_root.expanduser().resolve()
        try:
            repo = cls._repo(repo_path)
            changed = tuple(
                name
                for name in repo.git.diff("--name-only", "-z", "HEAD", "--").split("\0")
                if name
            )
            relative_paths = tuple(dict.fromkeys((*changed, *repo.untracked_files)))
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[Sequence[Path]].fail(str(exc), exception=exc)
        except (OSError, ValueError) as exc:
            return flext_infra.r[Sequence[Path]].fail(
                f"git changed paths failed: {exc}",
                exception=exc,
            )
        return flext_infra.r[Sequence[Path]].ok(
            tuple(
                path
                for relative_path in relative_paths
                if (path := repo_path / relative_path).is_symlink() or path.is_file()
            ),
        )

    @staticmethod
    def git_history_touches_paths(
        root: Path, base: str, head: str, paths: Sequence[Path], *, timeout: int
    ) -> flext_infra.p.Result[bool]:
        """Stop on the first commit affecting a literal path in the range.

        Returns:
            Whether any selected path occurred in the full history.

        """
        if not paths:
            return flext_infra.r[bool].ok(value=False)
        try:
            output = _git.FlextInfraGitNative.git.Git(root).rev_list(
                "--max-count=1",
                "--full-history",
                f"{base}..{head}",
                "--",
                *(f":(literal){path.as_posix()}" for path in paths),
                kill_after_timeout=timeout,
            )
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return flext_infra.r[bool].fail_op("git rev-list", exc)
        return flext_infra.r[bool].ok(value=bool(output))

    @staticmethod
    def git_history_paths(
        root: Path, base: str, head: str, *, timeout: int
    ) -> flext_infra.p.Result[frozenset[str]]:
        """Read all changed paths, including edits reverted before the tip.

        Returns:
            Literal paths touched by commits in the requested range.

        """
        try:
            output = _git.FlextInfraGitNative.git.Git(root).log(
                "--format=",
                "--name-only",
                "--diff-merges=combined",
                "--ignore-submodules=none",
                "--no-renames",
                "-z",
                f"{base}..{head}",
                "--",
                kill_after_timeout=timeout,
            )
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return flext_infra.r[frozenset[str]].fail_op("git history paths", exc)
        return flext_infra.r[frozenset[str]].ok(frozenset(output.split("\0")) - {""})

    @staticmethod
    def git_worktree_has_changes(
        repo_root: Path, *, timeout: int, path: str | None = None
    ) -> flext_infra.p.Result[bool]:
        """Detect changes without enumerating whole untracked trees.

        Returns:
            Whether the checkout or a submodule has changes.

        """
        git = _git.FlextInfraGitNative.git.Git(repo_root)
        try:
            with git.custom_environment(
                GIT_OPTIONAL_LOCKS=flext_infra.c.ParserBooleanToken.ZERO
            ):
                status = git.status(
                    "--porcelain",
                    "--untracked-files=normal",
                    *(
                        ("--ignore-submodules=none",)
                        if path is None
                        else ("--", f":(literal){path}")
                    ),
                    kill_after_timeout=timeout,
                )
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return flext_infra.r[bool].fail(str(exc), exception=exc)
        return flext_infra.r[bool].ok(value=bool(status))

    @staticmethod
    def git_range_changed_paths(
        request: flext_infra.p.Infra.GitRepoRequest,
        base: str,
        commitish: str,
        *,
        delivery_from_merge_base: bool | None = None,
        timeout: int | None = None,
    ) -> flext_infra.p.Result[tuple[str, ...]]:
        """Return the paths one commit range adds over its merge base.

        Compare from the merge base by default. Delivery includes submodule
        changes and both sides of renames regardless of local preferences.

        Returns:
            The resulting ``p.Result[tuple[str, ...]]``.

        """
        repo_path = request.repo_root.expanduser().resolve()
        try:
            endpoints = (
                (base, commitish)
                if delivery_from_merge_base is False
                else (f"{base}...{commitish}",)
            )
            flags = (
                ("--ignore-submodules=none", "--no-renames", "--no-ext-diff")
                if delivery_from_merge_base is not None
                else ()
            )
            output = _git.FlextInfraGitNative.git.Git(repo_path).diff(
                "--name-only",
                "-z",
                *flags,
                *endpoints,
                "--",
                kill_after_timeout=timeout,
            )
            changed = tuple(name for name in output.split("\0") if name)
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[tuple[str, ...]].fail(str(exc), exception=exc)
        except (OSError, ValueError) as exc:
            return flext_infra.r[tuple[str, ...]].fail(
                f"git range changed paths failed: {exc}",
                exception=exc,
            )
        return flext_infra.r[tuple[str, ...]].ok(changed)

    @classmethod
    def _git_head_oid(cls, repo_root: Path) -> flext_infra.p.Result[str]:
        """Private Path-based HEAD oid resolver for facet-internal callers.

        Returns:
            The resulting ``p.Result[str]``.

        """
        opened = cls._open_repo(repo_root)
        if opened.failure:
            return flext_infra.r[str].from_failure(opened)
        try:
            with opened.value as repo:
                return flext_infra.r[str].ok(repo.head.commit.hexsha)
        except (ValueError, TypeError, OSError) as exc:
            return flext_infra.r[str].fail(
                f"failed to resolve HEAD: {exc}", exception=exc
            )

    @classmethod
    def git_has_staged_changes(
        cls,
        request: flext_infra.p.Infra.GitRepoRequest,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitBoolReport]:
        """Return whether the index carries changes staged for the next commit.

        ``git diff --cached --quiet`` exits 0 with nothing staged and 1 with a
        staged delta; every other exit is the failure it is. Callers that must
        choose between committing and a NOOP consume this instead of probing
        the raw command themselves.

        Returns:
            Whether the index carries changes staged for the next commit.

        """
        repo_path = request.repo_root.expanduser().resolve()
        try:
            repo = cls._repo(repo_path)
            status, _out, _err = repo.git.diff(
                "--cached",
                "--quiet",
                with_extended_output=True,
                with_exceptions=False,
            )
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                str(exc), exception=exc
            )
        except (OSError, ValueError) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                f"failed to inspect staged state: {exc}",
                exception=exc,
            )
        if status == 0:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].ok(
                flext_infra.m.Infra.GitBoolReport(value=False)
            )
        if status == 1:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].ok(
                flext_infra.m.Infra.GitBoolReport(value=True)
            )
        return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
            f"git diff --cached --quiet exited {status}: {repo_path}",
        )


__all__: list[str] = ["FlextInfraUtilitiesGitWorktreeStatus"]
