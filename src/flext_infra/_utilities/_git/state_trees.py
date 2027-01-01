"""Isolated-index tree operations for scoped durable Git captures.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import tempfile
from collections.abc import Generator, Sequence
from contextlib import contextmanager
from pathlib import Path

from flext_cli import u

from flext_infra import c, m, p
from flext_infra._utilities._git import (
    FlextInfraUtilitiesGitStateSnapshot,
    FlextInfraUtilitiesGitWorktreeIO,
)


class FlextInfraUtilitiesGitStateTrees(FlextInfraUtilitiesGitStateSnapshot):
    """Read and assemble checkpoint trees without touching a real index."""

    @classmethod
    def _state_tree_entries(
        cls,
        root: Path,
        commit: str,
        paths: Sequence[Path],
        *,
        no_replace: bool = False,
    ) -> tuple[p.Infra.GitWorktreeIndexEntry, ...]:
        if not paths:
            return ()
        repo = cls._repo(root)
        with (
            tempfile.TemporaryDirectory(dir=repo.common_dir) as staging,
            repo.git.custom_environment(
                GIT_INDEX_FILE=str(Path(staging) / "index"),
                GIT_NO_REPLACE_OBJECTS="1" if no_replace else None,
            ),
        ):
            repo.git.read_tree(commit)
            raw = repo.git.ls_files("--stage", "-z", "--", *cls._state_pathspecs(paths))
        entries: list[p.Infra.GitWorktreeIndexEntry] = []
        for row in raw.split("\0"):
            if row:
                metadata, path = row.split("\t", 1)
                mode, oid, _stage = metadata.split()
                entries.append(
                    m.Infra.GitWorktreeIndexEntry(path=Path(path), mode=mode, oid=oid),
                )
        return tuple(entries)

    @classmethod
    def state_index_update(
        cls,
        root: Path,
        removed: Sequence[Path],
        entries: Sequence[p.Infra.GitWorktreeIndexEntry],
        *,
        index_file: Path | None = None,
    ) -> None:
        """Apply removals and additions to the index selected by ``index_file``."""
        repo = cls._repo(root)
        with repo.git.custom_environment(
            GIT_INDEX_FILE=str(index_file) if index_file else None,
        ):
            if removed or entries:
                absent_oid = c.ParserBooleanToken.ZERO * len(repo.head.commit.hexsha)
                removals = "".join(
                    f"0 {absent_oid}\t{path.as_posix()}\0" for path in removed
                )
                additions = "".join(
                    f"{entry.mode} {entry.oid}\t{entry.path.as_posix()}\0"
                    for entry in entries
                )
                payload = (removals + additions).encode("utf-8", "surrogateescape")
                with FlextInfraUtilitiesGitWorktreeIO.git_stdin(payload) as stream:
                    repo.git.update_index("-z", "--index-info", istream=stream)

    @classmethod
    @contextmanager
    def state_publication_index(
        cls,
        root: Path,
        base: str,
        paths: Sequence[Path],
        entries: Sequence[p.Infra.GitWorktreeIndexEntry],
    ) -> Generator[Path]:
        """Select an isolated index containing only the explicit scoped effects.

        Yields:
            The native index path for the caller's explicit Git environment.

        """
        repo = cls._repo(root)
        with tempfile.TemporaryDirectory(dir=repo.common_dir) as staging:
            index_path = Path(staging) / "index"
            with repo.git.custom_environment(GIT_INDEX_FILE=str(index_path)):
                repo.git.read_tree(base)
                removed = (
                    tuple(
                        Path(path)
                        for path in repo.git.ls_files(
                            "-z",
                            "--",
                            *cls._state_pathspecs(paths),
                        ).split("\0")
                        if path
                    )
                    if paths
                    else ()
                )
                cls.state_index_update(
                    root,
                    removed,
                    entries,
                    index_file=index_path,
                )
                yield index_path

    @classmethod
    def _state_tree(
        cls,
        snapshot: p.Infra.GitWorktreeStateSnapshot,
        entries: Sequence[p.Infra.GitWorktreeIndexEntry],
    ) -> str:
        """Write the captured tree through the same isolated-index owner.

        Returns:
            The native Git object identifier without conversion.

        Raises:
            TypeError: If write-tree returned a non-text object identifier.

        """
        repo = cls._repo(snapshot.repo_root)
        with (
            cls.state_publication_index(
                snapshot.repo_root, snapshot.head, snapshot.paths, entries
            ) as index_path,
            repo.git.custom_environment(GIT_INDEX_FILE=str(index_path)),
        ):
            oid = repo.git.write_tree()
        if not isinstance(oid, str):
            msg = "write-tree returned a non-text object identifier"
            raise TypeError(msg)
        return oid

    @classmethod
    def _state_working_entries(
        cls,
        snapshot: p.Infra.GitWorktreeStateSnapshot,
    ) -> tuple[p.Infra.GitWorktreeIndexEntry, ...]:
        return tuple(
            m.Infra.GitWorktreeIndexEntry(path=file.path, mode=file.mode, oid=file.oid)
            for file in snapshot.files
        )

    @staticmethod
    def _state_checkpoint_message(snapshot: p.Infra.GitWorktreeStateSnapshot) -> str:
        digest = u.Cli.sha256_content(snapshot.model_dump_json())
        return f"{c.Infra.GIT_CHECKPOINT_PUBLIC_FORMAT}{digest}"

    @classmethod
    def _state_validate_checkpoint_content(
        cls,
        checkpoint: p.Infra.GitWorktreeStateCheckpoint,
    ) -> None:
        snapshot = checkpoint.snapshot
        repo = cls._repo(snapshot.repo_root)
        if Path(repo.common_dir).resolve() != snapshot.common_dir:
            msg = "checkpoint repository identity changed"
            raise ValueError(msg)
        commit = repo.commit(checkpoint.worktree_commit)
        if tuple(parent.hexsha for parent in commit.parents) != (
            snapshot.head,
            checkpoint.index_commit,
            *snapshot.retained_commits,
        ):
            msg = "checkpoint parents do not preserve both recorded layers"
            raise ValueError(msg)
        recorded = commit.message
        if recorded != cls._state_checkpoint_message(snapshot):
            msg = "checkpoint metadata does not match its snapshot"
            try:
                legacy = m.Infra.GitWorktreeStateSnapshot.model_validate_json(
                    recorded, strict=True
                )
            except ValueError as exc:
                raise ValueError(msg) from exc
            if legacy != snapshot:
                raise ValueError(msg)
        for oid, expected in (
            (checkpoint.index_commit, snapshot.index_entries),
            (checkpoint.worktree_commit, cls._state_working_entries(snapshot)),
        ):
            if (
                cls._state_tree_entries(snapshot.repo_root, oid, snapshot.paths)
                != expected
            ):
                msg = "checkpoint tree does not match its captured entries"
                raise ValueError(msg)

    @classmethod
    def _state_validate_checkpoint(
        cls,
        checkpoint: p.Infra.GitWorktreeStateCheckpoint,
    ) -> None:
        cls._state_validate_checkpoint_content(checkpoint)
        repo = cls._repo(checkpoint.snapshot.repo_root)
        if (
            repo.git.rev_parse("--verify", checkpoint.checkpoint_ref)
            != checkpoint.worktree_commit
        ):
            msg = "checkpoint reference does not point at the recorded commit"
            raise ValueError(msg)


__all__: list[str] = ["FlextInfraUtilitiesGitStateTrees"]
