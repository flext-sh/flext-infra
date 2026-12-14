"""Canonical Git responsibility mixin for ``u.Infra``.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
from hashlib import file_digest
from pathlib import Path
from typing import TYPE_CHECKING

import flext_infra
from flext_infra import p
from flext_infra._utilities import _git
from flext_infra._utilities._git import FlextInfraUtilitiesGitRepo

if TYPE_CHECKING:
    from collections.abc import Callable


class FlextInfraUtilitiesGitWorktreeRemoval(FlextInfraUtilitiesGitRepo):
    """Own worktree removal operations."""

    @staticmethod
    def git_remove_preserved_worktree(
        worktree_root: Path, *, timeout: int
    ) -> p.Result[tuple[p.Infra.GitIgnoredRetirementReceipt, ...]]:
        """Remove a linked checkout after the caller authorized forced retirement.

        Returns:
            No ignored-path receipts for this explicit preservation path.

        """
        receipts = tuple[p.Infra.GitIgnoredRetirementReceipt, ...]
        try:
            root = worktree_root.resolve(strict=True)
            common = _git.FlextInfraGitNative.git.Git(root).rev_parse(
                "--path-format=absolute", "--git-common-dir", kill_after_timeout=timeout
            )
            source = Path(common).resolve(strict=True)
            FlextInfraUtilitiesGitWorktreeRemoval._leave_checkout(root, source)
            _git.FlextInfraGitNative.git.Git(source).worktree(
                "remove", "--force", "--", str(root), kill_after_timeout=timeout
            )
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return flext_infra.r[receipts].fail_op("git worktree remove", exc)
        return flext_infra.r[receipts].ok(())

    @staticmethod
    def _leave_checkout(root: Path, source: Path) -> None:
        try:
            inside = Path.cwd().resolve().is_relative_to(root)
        except FileNotFoundError:
            inside = True
        if inside:
            os.chdir(source)

    @staticmethod
    def _retained_ignored(
        path: Path, peer: Path, removed_roots: tuple[Path, ...]
    ) -> bool:
        """Prove a surviving link target or a byte-identical regular file.

        Returns:
            Whether the named content already survives retirement.

        """
        surviving = path if path.is_symlink() else peer
        try:
            destination = surviving.resolve(strict=True)
        except (OSError, RuntimeError):
            return False
        if any(destination.is_relative_to(root) for root in removed_roots):
            return False
        if surviving == path:
            return True
        if peer.is_symlink() or not path.is_file() or not peer.is_file():
            return False
        if path.stat().st_size != peer.stat().st_size:
            return False
        with path.open("rb") as left, peer.open("rb") as right:
            return (
                file_digest(left, "sha256").digest()
                == file_digest(right, "sha256").digest()
            )

    @staticmethod
    def _cache_directories(root: Path, ignored: tuple[str, ...]) -> set[Path]:
        """Recognize only physical tags carrying the producer signature.

        Returns:
            The directories marked as regenerable cache.

        """
        # A Cache Directory Tag declares that its producer can regenerate the
        # contents. Only the standard signature in a physical tag authenticates it.
        signature = b"Signature: 8a477f597d28d172789f06886806bc55"
        caches: set[Path] = set()
        for raw in ignored:
            if raw.rpartition("/")[2] != "CACHEDIR.TAG":
                continue
            tag = root / raw
            if tag.parent == root or tag.is_symlink():
                continue
            if tag.is_file():
                with tag.open("rb") as contents:
                    if (
                        contents.readline(len(signature) + 2).rstrip(b"\r\n")
                        == signature
                    ):
                        caches.add(tag.parent)
        return caches

    @classmethod
    def _ignored_receipt(
        cls,
        repo: _git.FlextInfraGitNative.git.Repo,
        root: Path,
        *,
        reference: Path | None = None,
        removed_roots: tuple[Path, ...] = (),
        declared_ignored: Callable[[str], bool] | None = None,
    ) -> p.Infra.GitIgnoredRetirementReceipt:
        """Classify every ignored path as regenerable or requiring preservation.

        Returns:
            The balanced receipt; it refuses construction if any path is unclassified.

        """
        paths = repo.git.ls_files("--others", "--ignored", "--exclude-standard", "-z")
        ignored = tuple(filter(None, paths.split("\0")))
        caches = cls._cache_directories(root, ignored)
        bytecode = cache = declared = retained = 0
        preserved: list[str] = []
        for raw in ignored:
            if raw.endswith("/"):
                preserved.append(raw)  # Independent repositories are opaque.
                continue
            is_report = flext_infra.c.Infra.REPORTS_DIR_NAME in raw.split("/")
            # Opted-in physical report links require the strict surviving-target
            # proof even when a declaration covers their name or parent.
            report_link = (
                is_report and reference is not None and (root / raw).is_symlink()
            )
            if (
                not report_link
                and declared_ignored is not None
                and declared_ignored(raw)
            ):
                declared += 1
                continue
            path = root / raw
            if is_report and not report_link:
                preserved.append(raw)
            elif not is_report and path.suffix == ".pyc":
                if (
                    not path.is_symlink()
                    and path.parent.name == flext_infra.c.Infra.DUNDER_PYCACHE
                    # The module name precedes the first dot in every PEP 3147
                    # and pytest assertion-rewrite cache name.
                    and path.parent.parent.joinpath(
                        f"{path.name.partition('.')[0]}.py",
                    ).is_file()
                ):
                    bytecode += 1
                else:
                    preserved.append(raw)
            elif not is_report and caches.intersection(path.parents):
                cache += 1
            elif reference is not None and cls._retained_ignored(
                path, reference / raw, removed_roots
            ):
                retained += 1
            else:
                preserved.append(raw)
        return flext_infra.m.Infra.GitIgnoredRetirementReceipt(
            root=root,
            ignored=len(ignored),
            regenerable_bytecode=bytecode,
            regenerable_cache=cache,
            regenerable_declared=declared,
            retained_elsewhere=retained,
            preserved=tuple(preserved),
        )

    @classmethod
    def _unretained_head(cls, repo: _git.FlextInfraGitNative.git.Repo) -> str:
        """Check the lane's HEAD, its moves and Git's worktree-private refs.

        Returns:
            The resulting ``str``.

        """
        visited = cls._reflog_commits(repo, flext_infra.c.Infra.GIT_HEAD)
        tips = repo.git.rev_list(
            "--no-walk=unsorted",
            flext_infra.c.Infra.GIT_HEAD,
            "--glob=refs/bisect/*",
            "--glob=refs/rewritten/*",
            "--glob=refs/worktree/*",
            "--",
        )
        visited.update(tips.splitlines())
        return cls._unretained_commits(repo, "\n".join(visited))

    @classmethod
    def _unretained_submodule(
        cls,
        repo: _git.FlextInfraGitNative.git.Repo,
        peer_root: Path,
        removed_roots: tuple[Path, ...],
    ) -> str:
        """Prove private refs against a surviving object store and its refs.

        Returns:
            The resulting ``str``.

        Raises:
            ValueError: If no independent submodule checkout available for preservation;
                or if submodule recovery store is inside the retiring checkout.

        """
        if not (peer_root / flext_infra.c.Infra.GIT_DIR).exists():
            msg = (
                f"no independent submodule checkout available for preservation: "
                f"{peer_root}"
            )
            raise ValueError(msg)
        with cls._repo(peer_root) as peer:
            # Alternates can place objects outside the peer's own common directory.
            stores = [Path(peer.common_dir).resolve()]
            stores.extend(
                Path(line.removeprefix("alternate: ")).resolve()
                for line in peer.git.count_objects("-v").splitlines()
                if line.startswith("alternate: ")
            )
            if any(
                store.is_relative_to(root) for store in stores for root in removed_roots
            ):
                msg = (
                    f"submodule recovery store is inside the retiring checkout: "
                    f"{peer_root}"
                )
                raise ValueError(msg)
            refs = repo.git.rev_list(
                "--single-worktree", "--all", "--reflog", "--no-walk=unsorted"
            )
            return cls._unretained_commits(peer, refs)

    @classmethod
    def _preflight_clean_worktree(
        cls,
        source_root: Path,
        worktree_root: Path,
    ) -> p.Result[_git.FlextInfraGitNative.git.Repo]:
        try:
            repo = cls._repo(source_root)
            entries = cls._registered_worktree_entries(
                repo.git.worktree(flext_infra.c.Action.LIST, "--porcelain"),
            )
            entry = next(
                (item for item in entries if item.path == worktree_root.resolve()),
                None,
            )
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[_git.FlextInfraGitNative.git.Repo].fail(
                str(exc), exception=exc
            )
        except (OSError, ValueError) as exc:
            return flext_infra.r[_git.FlextInfraGitNative.git.Repo].fail(
                f"failed to inspect clean worktree: {exc}",
                exception=exc,
            )
        if entry is None or entry.locked:
            reason = "unregistered" if entry is None else "locked"
            return flext_infra.r[_git.FlextInfraGitNative.git.Repo].fail(
                f"{reason} worktree: {worktree_root}"
            )
        if entries and entry.path == entries[0].path:
            return flext_infra.r[_git.FlextInfraGitNative.git.Repo].fail(
                f"not a linked worktree: {worktree_root}"
            )
        return flext_infra.r[_git.FlextInfraGitNative.git.Repo].ok(repo)

    @classmethod
    def _verify_worktree_retirement(
        cls,
        source_root: Path,
        worktree_root: Path,
        *,
        accept_retained_ignored: bool = False,
        declared_ignored: Callable[[str], bool] | None = None,
        allow_dirty_root: bool | tuple[Path, ...] = False,
    ) -> p.Result[tuple[p.Infra.GitIgnoredRetirementReceipt, ...]]:
        """Inspect working bytes and nested repositories without index refresh.

        ``allow_dirty_root`` admits a dirty root checkout: ``True`` for any path, or
        the exact captured root paths that may be dirty.

        Returns:
            One balanced ignored-path receipt per checkout, or the diagnostic.

        """
        with cls._repo(worktree_root) as worktree_repo:
            removed_roots = (
                worktree_root.resolve(),
                Path(worktree_repo.git_dir).resolve(),
            )
            members = worktree_repo.git.submodule(
                "foreach",
                "--quiet",
                "--recursive",
                "printf '%s\\0' \"$displaypath\"",
            )
        receipts: list[p.Infra.GitIgnoredRetirementReceipt] = []
        blocker_count = 0
        sample: list[str] = []
        for relative in (*reversed(tuple(filter(None, members.split("\0")))), ""):
            root = worktree_root / relative
            with (
                cls._repo(root) as repo,
                repo.git.custom_environment(
                    GIT_OPTIONAL_LOCKS=flext_infra.c.ParserBooleanToken.ZERO
                ),
            ):
                scoped_paths = (
                    allow_dirty_root
                    if not relative and isinstance(allow_dirty_root, tuple)
                    else None
                )
                pathspecs = (
                    tuple(
                        f":(top,literal,exclude){path.as_posix()}"
                        for path in scoped_paths
                    )
                    if scoped_paths
                    else ()
                )
                dirty = repo.git.status(
                    "--porcelain",
                    "--untracked-files=all",
                    "--ignore-submodules=none",
                    "--",
                    *pathspecs,
                )
                if dirty and (
                    relative or allow_dirty_root is False or scoped_paths is not None
                ):
                    scope = "nested submodule" if relative else "worktree"
                    return flext_infra.r[
                        tuple[p.Infra.GitIgnoredRetirementReceipt, ...]
                    ].fail(f"dirty {scope}: {root}")
                receipt = cls._ignored_receipt(
                    repo,
                    root,
                    reference=source_root / relative
                    if accept_retained_ignored
                    else None,
                    removed_roots=removed_roots,
                    declared_ignored=None if relative else declared_ignored,
                )
                blocker_count += len(receipt.preserved)
                sample.extend(
                    str(root / raw)
                    for raw in receipt.preserved[
                        : flext_infra.c.Infra.IGNORED_RETIREMENT_SAMPLE_LIMIT
                        - len(sample)
                    ]
                )
                receipts.append(receipt)
                if blocker_count:
                    continue  # Retirement is refused; list every checkout's blockers.
                exclusive = (
                    cls._unretained_submodule(
                        repo, source_root / relative, removed_roots
                    )
                    if relative
                    else cls._unretained_head(repo)
                )
                if exclusive:
                    return flext_infra.r[
                        tuple[p.Infra.GitIgnoredRetirementReceipt, ...]
                    ].fail(f"commit requires a surviving ref: {exclusive} in {root}")
        if blocker_count:
            ignored = sum(receipt.ignored for receipt in receipts)
            remaining = blocker_count - len(sample)
            suffix = f" ({remaining} more)" if remaining else ""
            return flext_infra.r[tuple[p.Infra.GitIgnoredRetirementReceipt, ...]].fail(
                f"{blocker_count} of {ignored} ignored files require "
                f"preservation: {', '.join(sample)}{suffix}"
            )
        return flext_infra.r[tuple[p.Infra.GitIgnoredRetirementReceipt, ...]].ok(
            tuple(receipts)
        )

    @classmethod
    def git_preflight_worktree_removal(
        cls,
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
        receipts = flext_infra.r[tuple[p.Infra.GitIgnoredRetirementReceipt, ...]]
        try:
            registered = cls._preflight_clean_worktree(source_root, worktree_root)
            if registered.failure:
                return receipts.from_failure(registered)
            return cls._verify_worktree_retirement(
                source_root,
                worktree_root,
                accept_retained_ignored=accept_retained_ignored,
                declared_ignored=declared_ignored,
                allow_dirty_root=allow_dirty_root,
            )
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return receipts.fail(str(exc), exception=exc)
        except (OSError, ValueError) as exc:
            return receipts.fail(
                f"failed to inspect worktree retirement: {exc}",
                exception=exc,
            )

    @classmethod
    def git_remove_clean_worktree(
        cls,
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
        receipts = flext_infra.r[tuple[p.Infra.GitIgnoredRetirementReceipt, ...]]
        try:
            preflight = cls._preflight_clean_worktree(source_root, worktree_root)
            if preflight.failure:
                return receipts.from_failure(preflight)
            clean = cls._verify_worktree_retirement(
                source_root,
                worktree_root,
                accept_retained_ignored=accept_retained_ignored,
                declared_ignored=declared_ignored,
            )
            if clean.failure:
                return clean
            preflight.value.git.worktree(
                "remove",
                *(("--force",) if (worktree_root / ".gitmodules").is_file() else ()),
                str(worktree_root),
            )
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return receipts.fail(str(exc), exception=exc)
        except (OSError, ValueError) as exc:
            return receipts.fail(
                f"failed to remove clean worktree: {exc}",
                exception=exc,
            )
        return clean


__all__: list[str] = ["FlextInfraUtilitiesGitWorktreeRemoval"]
