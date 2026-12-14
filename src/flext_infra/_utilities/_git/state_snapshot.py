"""Read scoped index and exact working bytes without changing the source.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
import stat
from itertools import batched
from pathlib import Path
from typing import TYPE_CHECKING

import flext_infra
from flext_infra import p
from flext_infra._utilities import _git
from flext_infra._utilities._git import FlextInfraUtilitiesGitRepo

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence


class FlextInfraUtilitiesGitStateSnapshot(FlextInfraUtilitiesGitRepo):
    """Canonical scoped state discovery for capture, verification and cleanup."""

    @classmethod
    def git_equivalent_paths(
        cls,
        request: p.Infra.GitWorktreeStateRequest,
        *,
        tip: str,
        generated: Mapping[Path, bytes],
        timeout: int,
    ) -> p.Result[dict[Path, str]]:
        """Find regular files with no unique staged work and a proven source.

        Generated files still require the index and HEAD mode checks. Other
        files must equal the tip on a path unchanged between base and HEAD.

        Returns:
            Worktree object ids in input order, or the first probe failure.

        """
        root, paths, base = request.repo_root, request.paths, request.base
        result = flext_infra.r[dict[Path, str]]
        matched: dict[Path, str] = {}
        try:
            if not paths:
                return result.ok(matched)
            cls._state_pathspecs(paths)
            candidates = tuple(
                path
                for path in dict.fromkeys(paths)
                if (path in generated or (base and tip))
                and not (root / path).is_symlink()
                and (root / path).is_file()
            )
            # Bound argv even with long checkout-relative filenames.
            for batch in batched(candidates, 128, strict=False):
                matched.update(
                    cls._equivalent_batch(
                        flext_infra.m.Infra.GitWorktreeStateRequest(
                            repo_root=root, paths=batch, base=base
                        ),
                        tip=tip,
                        generated=generated,
                        timeout=timeout,
                    )
                )
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return result.fail_op("git worktree equivalence", exc)
        return result.ok(matched)

    @classmethod
    def git_head_gitlink(cls, root: Path, path: Path, *, timeout: int) -> p.Result[str]:
        """Read a gitlink from HEAD even when the index is conflicted.

        Returns:
            The recorded object id or an empty string for a non-gitlink.

        """
        try:
            row = _git.FlextInfraGitNative.git.Git(root).ls_tree(
                "-z",
                "HEAD",
                "--",
                *cls._state_pathspecs((path,)),
                kill_after_timeout=timeout,
            )
            oid = (
                row.partition("\t")[0].split()[-1] if row.startswith("160000 ") else ""
            )
            return flext_infra.r[str].ok(oid)
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return flext_infra.r[str].fail_op("git HEAD gitlink", exc)

    @classmethod
    def git_absorb_equivalent_paths(
        cls, root: Path, classified: Mapping[Path, str], *, tip: str,
        worktree: bool, timeout: int,
    ) -> p.Result[bool]:
        """Recheck classified bytes and preserve intervening index or filesystem edits.

        Returns:
            Success after restoring only the revalidated paths.

        """
        try:
            return cls._absorb_paths(
                root, classified, tip, worktree=worktree, timeout=timeout
            )
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return flext_infra.r[bool].fail_op("git restore equivalent paths", exc)

    @classmethod
    def _absorb_paths(
        cls,
        root: Path,
        classified: Mapping[Path, str],
        tip: str,
        *,
        worktree: bool,
        timeout: int,
    ) -> p.Result[bool]:
        git = _git.FlextInfraGitNative.git.Git(root)
        for group in batched(classified, 128, strict=False):
            cls._state_pathspecs(group)
            paths = tuple(
                path
                for path in group
                if not (root / path).is_symlink() and (root / path).is_file()
            )
            if not paths:
                continue
            sides = cls._equivalent_batch(
                flext_infra.m.Infra.GitWorktreeStateRequest(
                    repo_root=root, paths=paths
                ),
                tip=tip,
                timeout=timeout,
                classified=classified,
            )
            untracked = tuple(path for path, side in sides.items() if side != "HEAD")
            tracked = tuple(path for path, side in sides.items() if side == "HEAD")
            if untracked:
                git.rm(
                    "-q",
                    "--cached",
                    "--ignore-unmatch",
                    "--",
                    *cls._state_pathspecs(untracked),
                    kill_after_timeout=timeout,
                )
                for path in untracked:
                    if worktree and sides[path] == "tip":
                        (root / path).unlink(missing_ok=True)
            if tracked:
                git.restore(
                    "--source=HEAD",
                    "--staged",
                    *(("--worktree",) if worktree else ()),
                    "--",
                    *cls._state_pathspecs(tracked),
                    kill_after_timeout=timeout,
                )
        return flext_infra.r[bool].ok(value=True)

    @classmethod
    def git_prepare_hook(
        cls, root: Path, path: Path, blob: str, *, tip: str, timeout: int,
    ) -> p.Result[tuple[str, ...]]:
        """Align a validated hook with HEAD and pin recovery to its original tip.

        Returns:
            Recovery arguments or a refusal when the target changed.

        """
        result = flext_infra.r[tuple[str, ...]]
        try:
            return cls._prepare_hook(root, path, blob, tip, timeout)
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return result.fail_op("git prepare hook", exc)

    @classmethod
    def _prepare_hook(
        cls, root: Path, path: Path, blob: str, tip: str, timeout: int
    ) -> p.Result[tuple[str, ...]]:
        result = flext_infra.r[tuple[str, ...]]
        specs = cls._state_pathspecs((path,))
        git = _git.FlextInfraGitNative.git.Git(root)
        if not tip:
            return result.fail("hook configuration tip changed")
        held = git.ls_tree("-z", tip, "--", *specs, kill_after_timeout=timeout)
        if not held.partition("\t")[0].endswith(f" {blob}"):
            return result.fail("hook configuration tip changed")
        sides = cls._equivalent_batch(
            flext_infra.m.Infra.GitWorktreeStateRequest(repo_root=root, paths=(path,)),
            tip=tip,
            timeout=timeout,
            classified={path: blob},
        )
        if sides.get(path) not in {"HEAD", "tip"}:
            return result.fail("hook configuration changed before commit")
        index = git.ls_files("-s", "-z", "--", *specs, kill_after_timeout=timeout)
        flags = (
            *(("--staged",) if index.partition("\t")[0].endswith(f" {blob} 0") else ()),
            *(("--worktree",) if sides[path] == "HEAD" else ()),
        )
        if not flags:
            return result.ok(())
        git.restore("--source=HEAD", *flags, "--", *specs, kill_after_timeout=timeout)
        return result.ok((f"--source={tip}", *flags))

    @classmethod
    def git_restore_hook(
        cls, root: Path, path: Path, restore: tuple[str, ...], *, timeout: int,
    ) -> p.Result[bool]:
        """Restore a pinned config without overwriting edits made by hooks.

        Returns:
            Success or the reason the file could not be restored.

        """
        if not restore:
            return flext_infra.r[bool].ok(value=True)
        source = restore[0].removeprefix("--source=")
        if (
            not restore[0].startswith("--source=")
            or len(source) not in {40, 64}
            or any(char not in "0123456789abcdef" for char in source)
            or restore[1:]
            not in {("--worktree",), ("--staged",), ("--staged", "--worktree")}
        ):
            return flext_infra.r[bool].fail("invalid hook restore request")
        try:
            return cls._restore_hook(root, path, restore, timeout)
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return flext_infra.r[bool].fail_op("git restore hook", exc)

    @classmethod
    def _restore_hook(
        cls, root: Path, path: Path, restore: tuple[str, ...], timeout: int
    ) -> p.Result[bool]:
        git = _git.FlextInfraGitNative.git.Git(root)
        specs = cls._state_pathspecs((path,))
        changed = git.status(
            "--porcelain", "-z", "--", *specs, kill_after_timeout=timeout
        )
        if changed and not ("--worktree" not in restore and changed == f"?? {path}\0"):
            if "--staged" in restore and not git.diff(
                "--cached", "--name-only", "--", *specs, kill_after_timeout=timeout
            ):
                git.restore(
                    restore[0], "--staged", "--", *specs, kill_after_timeout=timeout
                )
            return flext_infra.r[bool].fail(
                "hook configuration changed during commit, kept edits"
            )
        git.restore(*restore, "--", *specs, kill_after_timeout=timeout)
        return flext_infra.r[bool].ok(value=True)

    @classmethod
    def _equivalent_batch(
        cls,
        request: p.Infra.GitWorktreeStateRequest,
        *,
        tip: str,
        generated: Mapping[Path, bytes] | None = None,
        timeout: int,
        classified: Mapping[Path, str] | None = None,
    ) -> dict[Path, str]:
        root, paths, base = request.repo_root, request.paths, request.base
        git = _git.FlextInfraGitNative.git.Git(root)
        generated = generated or {}
        names = tuple(path.as_posix() for path in paths)
        specs = tuple(f":(literal){name}" for name in names)
        hashes = git.hash_object("--", *names, kill_after_timeout=timeout)
        staged = git.ls_files("-s", "-z", "--", *specs, kill_after_timeout=timeout)
        index = cls._staged_modes(staged)

        def entries(ref: str) -> dict[Path, tuple[str, str]]:
            rows = git.ls_tree("-z", ref, "--", *specs, kill_after_timeout=timeout)
            found: dict[Path, tuple[str, str]] = {}
            for row in rows.split("\0"):
                if row:
                    metadata, filename = row.split("\t", 1)
                    mode, _kind, oid = metadata.split()
                    found[Path(filename)] = mode, oid
            return found

        head = entries("HEAD")
        compare = any(path not in generated for path in paths)
        upstream = entries(tip) if compare and tip else {}
        ancestor = entries(base) if compare and base and classified is None else {}
        safe = {
            path: (mode, oid)
            for path, oid in zip(paths, hashes.splitlines(), strict=True)
            if (
                mode := cls._eligible_mode(
                    root / path, oid, head.get(path), index.get(path)
                )
            )
        }
        if classified is not None:
            return cls._restore_sides(safe, classified, head, upstream)
        return {
            path: oid
            for path, (mode, oid) in safe.items()
            if (
                (root / path).read_bytes() == generated[path]
                if path in generated
                else head.get(path) == ancestor.get(path)
                and upstream.get(path) == (mode, oid)
            )
        }

    @staticmethod
    def _staged_modes(staged: str) -> dict[Path, tuple[str, str, str]]:
        index: dict[Path, tuple[str, str, str]] = {}
        for row in staged.split("\0"):
            if row:
                metadata, filename = row.split("\t", 1)
                mode, oid, stage = metadata.split()
                index[Path(filename)] = mode, oid, stage
        return index

    @staticmethod
    def _eligible_mode(
        file: Path,
        oid: str,
        prior: tuple[str, str] | None,
        entry: tuple[str, str, str] | None,
    ) -> str:
        info = file.lstat()
        if not stat.S_ISREG(info.st_mode):
            return ""
        mode = "100755" if info.st_mode & stat.S_IXUSR else "100644"
        if prior and prior[0] != mode:
            return ""
        if entry is None:
            return "" if prior else mode
        if entry == (mode, oid, "0") or (prior and entry == (*prior, "0")):
            return mode
        return ""

    @staticmethod
    def _restore_sides(
        safe: Mapping[Path, tuple[str, str]],
        classified: Mapping[Path, str],
        head: Mapping[Path, tuple[str, str]],
        upstream: Mapping[Path, tuple[str, str]],
    ) -> dict[Path, str]:
        matched: dict[Path, str] = {}
        for path, (mode, oid) in safe.items():
            held = upstream.get(path)
            if classified[path] != oid or (held and held[0] != mode):
                continue
            if path in head:
                matched[path] = "HEAD"
            elif not held:
                matched[path] = "index"
            elif held[1] == oid:
                matched[path] = "tip"
        return matched

    @staticmethod
    def _index_entries(raw: str) -> tuple[p.Infra.GitWorktreeIndexEntry, ...]:
        entries: list[p.Infra.GitWorktreeIndexEntry] = []
        for row in raw.split("\0"):
            if not row:
                continue
            metadata, _, path = row.partition("\t")
            mode, oid, stage = metadata.split()
            if not path or stage != flext_infra.c.ParserBooleanToken.ZERO:
                msg = f"{path}: unresolved git index stage {stage}"
                raise ValueError(msg)
            if mode not in {"100644", "100755", "120000", "160000"}:
                msg = f"{path}: unsupported tracked file mode {mode}"
                raise ValueError(msg)
            entries.append(
                flext_infra.m.Infra.GitWorktreeIndexEntry(
                    path=Path(path), mode=mode, oid=oid
                ),
            )
        return tuple(entries)

    @classmethod
    def git_index_entries(
        cls, root: Path
    ) -> p.Result[tuple[p.Infra.GitWorktreeIndexEntry, ...]]:
        """Read the complete stage-zero inventory without filtering index flags.

        Returns:
            Typed entries or the Git diagnostic when inventory is incomplete.

        """
        try:
            status, output, error = _git.FlextInfraGitNative.git.Git(root).ls_files(
                "--stage",
                "-z",
                with_extended_output=True,
                with_exceptions=False,
                kill_after_timeout=flext_infra.settings.Infra.git_command_timeout_seconds,
            )
            if status or error.strip():
                return flext_infra.r[tuple[p.Infra.GitWorktreeIndexEntry, ...]].fail(
                    f"git ls-files inventory failed (exit {status}): {error or output}",
                )
            entries = cls._index_entries(output)
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return flext_infra.r[tuple[p.Infra.GitWorktreeIndexEntry, ...]].fail_op(
                "git ls-files inventory", exc
            )
        return flext_infra.r[tuple[p.Infra.GitWorktreeIndexEntry, ...]].ok(entries)

    @staticmethod
    def _state_pathspecs(paths: Sequence[Path]) -> tuple[str, ...]:
        if not paths or any(
            path.is_absolute()
            or ".." in path.parts
            or flext_infra.c.GIT_DIR_NAME in path.parts
            for path in paths
        ):
            msg = "capture requires nonempty literal repository-relative paths"
            raise ValueError(msg)
        return tuple(f":(top,literal){path.as_posix()}" for path in paths)

    @staticmethod
    def _state_file_bytes(path: Path) -> bytes:
        return os.fsencode(path.readlink()) if path.is_symlink() else path.read_bytes()

    @classmethod
    def _state_file(cls, root: Path, relative: Path) -> p.Infra.GitWorktreeFileState:
        (state,) = cls._state_files(root, (relative,))
        return state

    @classmethod
    def _state_files(
        cls,
        root: Path,
        relatives: Sequence[Path],
    ) -> tuple[p.Infra.GitWorktreeFileState, ...]:
        """Measure raw working bytes, hashing every regular file in one process.

        Regular files go through one unfiltered ``hash-object --stdin-paths``
        batch (the same raw-byte object id ``--stdin`` yields); a symlink's
        object is its link text, so it is hashed alone.

        Returns:
            One file state per requested path, in request order.

        Raises:
            ValueError: If a path traverses a symlink or is not a regular file
                or symlink, or Git returns a different number of object ids.

        """
        modes: list[tuple[Path, int]] = []
        for relative in relatives:
            if any((root / parent).is_symlink() for parent in relative.parents):
                msg = f"capture path traverses a symlink: {relative}"
                raise ValueError(msg)
            mode = (root / relative).lstat().st_mode
            if not (stat.S_ISLNK(mode) or stat.S_ISREG(mode)):
                msg = f"capture requires a regular file or symlink: {relative}"
                raise ValueError(msg)
            modes.append((relative, mode))
        repo = cls._repo(root)
        regular = [relative for relative, mode in modes if stat.S_ISREG(mode)]
        oids: dict[Path, str] = {}
        if regular:
            with _git.FlextInfraUtilitiesGitWorktreeIO.git_stdin(
                "".join(f"{path.as_posix()}\n" for path in regular).encode(
                    flext_infra.c.DEFAULT_ENCODING,
                ),
            ) as stream:
                batch = repo.git.hash_object(
                    "--no-filters",
                    "--stdin-paths",
                    istream=stream,
                ).splitlines()
            if len(batch) != len(regular):
                msg = "hash-object returned a different number of object ids"
                raise ValueError(msg)
            oids.update(zip(regular, batch, strict=True))
        states: list[p.Infra.GitWorktreeFileState] = []
        for relative, mode in modes:
            if stat.S_ISLNK(mode):
                with _git.FlextInfraUtilitiesGitWorktreeIO.git_stdin(
                    cls._state_file_bytes(root / relative),
                ) as stream:
                    oids[relative] = repo.git.hash_object("--stdin", istream=stream)
                git_mode = "120000"
            else:
                git_mode = "100755" if mode & stat.S_IXUSR else "100644"
            states.append(
                flext_infra.m.Infra.GitWorktreeFileState(
                    path=relative,
                    mode=git_mode,
                    permissions=stat.S_IMODE(mode),
                    oid=oids[relative],
                ),
            )
        return tuple(states)

    @classmethod
    def state_snapshot_index(
        cls,
        root: Path,
        paths: Sequence[Path],
        *,
        index_file: Path | None = None,
    ) -> tuple[p.Infra.GitWorktreeIndexEntry, ...]:
        """Read the exact stage-zero index entries for the requested paths.

        Returns:
            The resolved index entries for the requested pathspecs.

        Raises:
            ValueError: If an entry carries assume-unchanged/skip-worktree
                flags or is not resolved to stage zero.

        """
        repo = cls._repo(root)
        if index_file is not None:
            repo.git.update_environment(GIT_INDEX_FILE=str(index_file))
        pathspecs = cls._state_pathspecs(paths)
        for row in repo.git.ls_files("-v", "-z", "--", *pathspecs).split("\0"):
            if row and (row[0].islower() or row[0] == "S"):
                msg = (
                    "capture requires index entries without assume-unchanged "
                    "or skip-worktree flags"
                )
                raise ValueError(msg)
        entries = cls._index_entries(
            repo.git.ls_files("--stage", "-z", "--", *pathspecs)
        )
        intent_views = tuple(
            repo.git.diff("--cached", "--name-only", visibility, "--", *pathspecs)
            for visibility in ("--ita-visible-in-index", "--ita-invisible-in-index")
        )
        if intent_views[0] != intent_views[1]:
            msg = "capture requires intent-to-add entries to be explicitly staged first"
            raise ValueError(msg)
        return entries

    @classmethod
    def _state_head_entries(
        cls,
        root: Path,
        paths: Sequence[Path],
    ) -> tuple[p.Infra.GitWorktreeIndexEntry, ...]:
        # Git selects the owned paths through literal pathspecs: one tree walk,
        # never a per-entry scan of every owned path and its parents.
        rows = (
            cls._repo(root).git.ls_tree(
                "-r",
                "--full-tree",
                "-z",
                "HEAD",
                "--",
                *(f":(literal){path.as_posix()}" for path in paths),
            )
            if paths
            else ""
        )
        entries: list[p.Infra.GitWorktreeIndexEntry] = []
        for row in rows.split("\0"):
            if not row:
                continue
            metadata, raw_path = row.split("\t", 1)
            mode, _kind, oid = metadata.split()
            entries.append(
                flext_infra.m.Infra.GitWorktreeIndexEntry(
                    path=Path(raw_path), mode=mode, oid=oid
                ),
            )
        return tuple(entries)

    @classmethod
    def _state_require_nested_captured(cls, root: Path, path: Path) -> None:
        """Require an undeclared nested repository to be independently captured.

        It is independently captured when nothing is dirty or untracked and its
        HEAD is reachable from a remote-tracking ref of its own origin; the parent
        capture then leaves it out entirely.

        Raises:
            ValueError: If the nested repository requires independent capture.

        """
        nested = cls._repo(root)
        if (
            not nested.head.is_valid()
            or nested.is_dirty(untracked_files=True)
            or nested.git.rev_list(
                "-1",
                "HEAD",
                "--not",
                f"--remotes={flext_infra.c.Infra.GIT_ORIGIN}",
            )
        ):
            msg = f"nested repository requires independent capture: {path}"
            raise ValueError(msg)

    @classmethod
    def _state_snapshot_files(
        cls,
        root: Path,
        paths: Sequence[Path],
        entries: Sequence[p.Infra.GitWorktreeIndexEntry],
    ) -> tuple[p.Infra.GitWorktreeFileState, ...]:
        repo = cls._repo(root)
        pathspecs = cls._state_pathspecs(paths)
        raw_paths = repo.git.ls_files(
            "--cached",
            "--others",
            "--exclude-standard",
            "-z",
            "--",
            *pathspecs,
        )
        head_paths = repo.git.ls_files(
            "--cached",
            "--with-tree=HEAD",
            "-z",
            "--",
            *pathspecs,
        )
        candidates = sorted(
            {
                Path(path)
                for path in (raw_paths + "\0" + head_paths).split("\0")
                if path
            },
            key=Path.as_posix,
        )
        gitlinks = {
            entry.path: entry.oid
            for entry in (*cls._state_head_entries(root, paths), *entries)
            if entry.mode == flext_infra.c.Infra.GIT_GITLINK_MODE_TEXT
        }
        indexed_gitlinks = {
            entry.path
            for entry in entries
            if entry.mode == flext_infra.c.Infra.GIT_GITLINK_MODE_TEXT
        }
        for path in (*paths, *candidates):
            for parent in path.parents:
                if (root / parent).is_symlink() and parent not in candidates:
                    msg = f"snapshot scope traverses an unowned symlink: {path}"
                    raise ValueError(msg)
        files: list[p.Infra.GitWorktreeFileState] = []
        measured: list[Path] = []
        for path in candidates:
            candidate = root / path
            if any((root / parent).is_symlink() for parent in path.parents):
                continue
            if path in gitlinks and (
                (candidate / flext_infra.c.GIT_DIR_NAME).exists()
                or path in indexed_gitlinks
            ):
                files.append(
                    flext_infra.m.Infra.GitWorktreeFileState(
                        path=path,
                        mode=flext_infra.c.Infra.GIT_GITLINK_MODE_TEXT,
                        permissions=0,
                        oid=cls._repo(candidate).head.commit.hexsha
                        if (candidate / flext_infra.c.GIT_DIR_NAME).exists()
                        else gitlinks[path],
                    ),
                )
            elif candidate.is_dir() and not candidate.is_symlink():
                if (candidate / flext_infra.c.GIT_DIR_NAME).exists():
                    cls._state_require_nested_captured(candidate, path)
                # A former HEAD file can now be a directory; its descendants
                # are separate ls-files entries and the old file is absent.
            elif candidate.exists() or candidate.is_symlink():
                measured.append(path)
        files.extend(cls._state_files(root, measured))
        return tuple(sorted(files, key=lambda state: state.path.as_posix()))

    @classmethod
    def _state_declared_base(
        cls,
        root: Path,
        head: str,
        request: p.Infra.GitWorktreeStateRequest,
    ) -> str | None:
        """Resolve the declared base and refuse a claimed path the base changed.

        The claimed paths are materialized onto the base whole; a path that
        differs between the source HEAD and the base would silently drop the
        base's change, so the capture fails naming every such path.

        Returns:
            The resolved base commit, or ``None`` when no base is declared.

        Raises:
            ValueError: If a claimed path differs between HEAD and the base.

        """
        if request.base is None:
            return None
        repo = cls._repo(root)
        # rev-parse fails as a GitCommandError naming an unknown base; the
        # object lookup would raise outside the snapshot's typed failures.
        base = repo.git.rev_parse("--verify", f"{request.base}^{{commit}}")
        if request.paths and base != head:
            changed = tuple(
                path
                for path in repo.git.diff(
                    "--name-only",
                    "-z",
                    head,
                    base,
                    "--",
                    *cls._state_pathspecs(request.paths),
                ).split("\0")
                if path
            )
            if changed:
                msg = (
                    "claimed paths conflict with the declared base "
                    f"{request.base}: {', '.join(changed)}"
                )
                raise ValueError(msg)
        return base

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
        if root.resolve() == snapshot.repo_root:
            return snapshot.head
        return snapshot.base or snapshot.head

    @classmethod
    def _state_snapshot(
        cls,
        request: p.Infra.GitWorktreeStateRequest,
    ) -> p.Infra.GitWorktreeStateSnapshot:
        root = request.repo_root.resolve()
        repo = cls._repo(root)
        if Path(repo.working_tree_dir or "").resolve() != root:
            msg = "snapshot requires the repository root"
            raise ValueError(msg)
        entries = cls.state_snapshot_index(root, request.paths) if request.paths else ()
        files = (
            cls._state_snapshot_files(root, request.paths, entries)
            if request.paths
            else ()
        )
        head = repo.head.commit.hexsha
        base = cls._state_declared_base(root, head, request)
        retained = tuple(
            sorted(
                {repo.commit(oid).hexsha for oid in request.retained_commits} - {head},
            ),
        )
        return flext_infra.m.Infra.GitWorktreeStateSnapshot.model_validate({
            "repo_root": (root),
            "common_dir": (Path(repo.common_dir).resolve()),
            "head": (head),
            "base": (base),
            "branch": (None if repo.head.is_detached else repo.active_branch.name),
            "retained_commits": (retained),
            "paths": (tuple(request.paths)),
            "head_entries": (cls._state_head_entries(root, request.paths)),
            "index_entries": (entries),
            "files": (files),
        })

    @classmethod
    def git_snapshot_worktree_state(
        cls,
        request: p.Infra.GitWorktreeStateRequest,
    ) -> p.Result[p.Infra.GitWorktreeStateSnapshot]:
        """Measure owned index entries and raw files, without writing Git objects.

        Returns:
            The resulting ``p.Result[p.Infra.GitWorktreeStateSnapshot]``.

        """
        try:
            snapshot = cls._state_snapshot(request)
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return flext_infra.r[p.Infra.GitWorktreeStateSnapshot].fail(
                str(exc), exception=exc
            )
        return flext_infra.r[p.Infra.GitWorktreeStateSnapshot].ok(snapshot)

    @classmethod
    def git_verify_worktree_state(
        cls,
        snapshot: p.Infra.GitWorktreeStateSnapshot,
        destination_root: Path,
    ) -> p.Result[bool]:
        """Return false for layer differences, fail on foreign identity or read errors.

        Returns:
            False for layer differences, fail on foreign identity or read errors.

        """
        observed = cls.git_snapshot_worktree_state(
            flext_infra.m.Infra.GitWorktreeStateRequest(
                repo_root=destination_root,
                paths=snapshot.paths,
            ),
        )
        if observed.failure:
            return flext_infra.r[bool].from_failure(observed)
        actual = observed.value
        if actual.common_dir != snapshot.common_dir or actual.head != (
            cls.state_expected_head(snapshot, destination_root)
        ):
            return flext_infra.r[bool].fail(
                "captured repository identity or HEAD does not match"
            )
        return flext_infra.r[bool].ok(
            actual.index_entries == snapshot.index_entries
            and actual.files == snapshot.files,
        )


__all__: list[str] = ["FlextInfraUtilitiesGitStateSnapshot"]
