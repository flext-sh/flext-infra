"""Canonical Git responsibility mixin for ``u.Infra``.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from importlib.util import source_from_cache
from pathlib import Path

from git import GitCommandError, Repo

from flext_infra import c, p, r
from flext_infra._utilities._git import (
    FlextInfraUtilitiesGitRepo,
    FlextInfraUtilitiesGitWorktreeIO,
)


class FlextInfraUtilitiesGitWorktreeRemoval(FlextInfraUtilitiesGitRepo):
    """Own worktree removal operations."""

    @staticmethod
    def _unpreserved_ignored(repo: Repo, root: Path) -> str | None:
        """Find ignored bytes outside an authenticated producer cache.

        Returns:
            The first path requiring preservation, or None when all regenerate.

        """
        paths = repo.git.ls_files("--others", "--ignored", "--exclude-standard", "-z")
        ignored = tuple(filter(None, paths.split("\0")))
        # A Cache Directory Tag declares that its producer can regenerate the
        # contents. Only the standard signature in a physical tag authenticates it.
        signature = b"Signature: 8a477f597d28d172789f06886806bc55"
        caches: set[Path] = set()
        for raw in ignored:
            tag = root / raw
            if tag.name != "CACHEDIR.TAG" or tag.parent == root or tag.is_symlink():
                continue
            if tag.is_file():
                with tag.open("rb") as contents:
                    if contents.read(len(signature)) == signature:
                        caches.add(tag.parent)
        for raw in ignored:
            path = root / raw
            if raw.endswith("/") or c.Infra.REPORTS_DIR_NAME in Path(raw).parts:
                return raw  # Independent repositories and evidence survive retirement.
            if path.suffix == ".pyc":
                if (
                    not path.is_symlink()
                    and path.parent.name == c.Infra.DUNDER_PYCACHE
                    and Path(source_from_cache(str(path))).is_file()
                ):
                    continue
                return raw
            if caches.intersection(path.parents):
                continue
            return raw
        return None

    @staticmethod
    def _unretained_commits(repo: Repo, candidates: str) -> str:
        """Return a candidate unreachable from this surviving store's shared refs."""
        # --all would include detached HEAD and per-worktree refs that disappear.
        with FlextInfraUtilitiesGitWorktreeIO.git_stdin(
            candidates.encode(c.DEFAULT_ENCODING)
        ) as stream:
            return repo.git.rev_list(
                "-1",
                "--stdin",
                "--not",
                "--exclude=refs/bisect/*",
                "--exclude=refs/rewritten/*",
                "--exclude=refs/worktree/*",
                "--glob=refs/*",
                "--",
                istream=stream,
            )

    @classmethod
    def _unretained_head(cls, repo: Repo) -> str:
        """Check the lane's HEAD, its moves and Git's worktree-private refs.

        Returns:
            The resulting ``str``.

        """
        history = repo.git.reflog("show", "--format=%H", c.Infra.GIT_HEAD)
        visited = set(history.splitlines())
        # Expiration can leave the old side of a transition as the only copy.
        visited.update(
            entry.oldhexsha for entry in repo.head.log() if int(entry.oldhexsha, 16)
        )
        tips = repo.git.rev_list(
            "--no-walk=unsorted",
            c.Infra.GIT_HEAD,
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
        repo: Repo,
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
        if not (peer_root / c.Infra.GIT_DIR).exists():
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
    ) -> p.Result[Repo]:
        try:
            repo = cls._repo(source_root)
            entry = next(
                (
                    item
                    for item in cls._registered_worktree_entries(
                        repo.git.worktree(c.Action.LIST, "--porcelain"),
                    )
                    if item.path == worktree_root.resolve()
                ),
                None,
            )
        except GitCommandError as exc:
            return r[Repo].fail(str(exc), exception=exc)
        except (OSError, ValueError) as exc:
            return r[Repo].fail(
                f"failed to inspect clean worktree: {exc}",
                exception=exc,
            )
        if entry is None or entry.locked:
            reason = "unregistered" if entry is None else "locked"
            return r[Repo].fail(f"{reason} worktree: {worktree_root}")
        clean = cls._verify_worktree_clean(source_root, worktree_root)
        if clean.failure:
            return r[Repo].from_failure(clean)
        return r[Repo].ok(repo)

    @classmethod
    def _verify_worktree_clean(
        cls, source_root: Path, worktree_root: Path
    ) -> p.Result[bool]:
        """Inspect working bytes and nested repositories without index refresh.

        Returns:
            Cleanliness or the original inspection diagnostic.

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
        for relative in (*reversed(tuple(filter(None, members.split("\0")))), ""):
            root = worktree_root / relative
            with (
                cls._repo(root) as repo,
                repo.git.custom_environment(
                    GIT_OPTIONAL_LOCKS=c.ParserBooleanToken.ZERO
                ),
            ):
                if repo.git.status(
                    "--porcelain",
                    "--untracked-files=all",
                    "--ignore-submodules=none",
                ):
                    scope = "nested submodule" if relative else "worktree"
                    return r[bool].fail(f"dirty {scope}: {root}")
                ignored = cls._unpreserved_ignored(repo, root)
                if ignored:
                    return r[bool].fail(
                        f"ignored file requires preservation: {root / ignored}"
                    )
                exclusive = (
                    cls._unretained_submodule(
                        repo, source_root / relative, removed_roots
                    )
                    if relative
                    else cls._unretained_head(repo)
                )
                if exclusive:
                    return r[bool].fail(
                        f"commit requires a surviving ref: {exclusive} in {root}"
                    )
        return r[bool].ok(value=True)

    @classmethod
    def git_remove_clean_worktree(
        cls,
        source_root: Path,
        worktree_root: Path,
    ) -> p.Result[bool]:
        """Remove the selected worktree once it is registered, unlocked and clean.

        Git refuses to remove a worktree that contains submodules unless
        forced; the preflight has already proven it and every nested
        submodule clean, so only such a superproject worktree is forced.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        try:
            preflight = cls._preflight_clean_worktree(source_root, worktree_root)
            if preflight.failure:
                return r[bool].from_failure(preflight)
            force = ("--force",) if (worktree_root / ".gitmodules").is_file() else ()
            preflight.value.git.worktree("remove", *force, str(worktree_root))
        except GitCommandError as exc:
            return r[bool].fail(str(exc), exception=exc)
        except (OSError, ValueError) as exc:
            return r[bool].fail(
                f"failed to remove clean worktree: {exc}",
                exception=exc,
            )
        return r[bool].ok(value=True)


__all__: list[str] = ["FlextInfraUtilitiesGitWorktreeRemoval"]
