"""Canonical Git responsibility mixin for ``u.Infra``.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from git import GitCommandError, Repo

from flext_infra import c, m, p, r
from flext_infra._utilities._git import FlextInfraUtilitiesGitRepo


class FlextInfraUtilitiesGitWorktreeRemoval(FlextInfraUtilitiesGitRepo):
    """Own worktree removal operations."""

    @staticmethod
    def _ignored_receipt(repo: Repo, root: Path) -> p.Infra.GitIgnoredRetirementReceipt:
        """Classify every ignored path as regenerable or requiring preservation.

        Returns:
            The balanced receipt; it refuses construction if any path is unclassified.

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
        bytecode = cache = 0
        preserved: list[str] = []
        for raw in ignored:
            path = root / raw
            if raw.endswith("/") or c.Infra.REPORTS_DIR_NAME in Path(raw).parts:
                preserved.append(raw)  # Independent repositories and evidence.
            elif path.suffix == ".pyc":
                if (
                    not path.is_symlink()
                    and path.parent.name == c.Infra.DUNDER_PYCACHE
                    # The module name precedes the first dot in every PEP 3147
                    # and pytest assertion-rewrite cache name.
                    and path.parent.parent.joinpath(
                        f"{path.name.partition('.')[0]}.py",
                    ).is_file()
                ):
                    bytecode += 1
                else:
                    preserved.append(raw)
            elif caches.intersection(path.parents):
                cache += 1
            else:
                preserved.append(raw)
        return m.Infra.GitIgnoredRetirementReceipt(
            root=root,
            ignored=len(ignored),
            regenerable_bytecode=bytecode,
            regenerable_cache=cache,
            preserved=tuple(preserved),
        )

    @classmethod
    def _unretained_head(cls, repo: Repo) -> str:
        """Check the lane's HEAD, its moves and Git's worktree-private refs.

        Returns:
            The resulting ``str``.

        """
        visited = cls._reflog_commits(repo, c.Infra.GIT_HEAD)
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
        return r[Repo].ok(repo)

    @classmethod
    def _verify_worktree_clean(
        cls, source_root: Path, worktree_root: Path
    ) -> p.Result[tuple[p.Infra.GitIgnoredRetirementReceipt, ...]]:
        """Inspect working bytes and nested repositories without index refresh.

        Returns:
            One balanced ignored-path receipt per checkout, its blockers in
            ``preserved``, or the diagnostic.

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
                    return r[tuple[p.Infra.GitIgnoredRetirementReceipt, ...]].fail(
                        f"dirty {scope}: {root}"
                    )
                receipts.append(cls._ignored_receipt(repo, root))
                if any(receipt.preserved for receipt in receipts):
                    continue  # Retirement is refused; list every checkout's blockers.
                exclusive = (
                    cls._unretained_submodule(
                        repo, source_root / relative, removed_roots
                    )
                    if relative
                    else cls._unretained_head(repo)
                )
                if exclusive:
                    return r[tuple[p.Infra.GitIgnoredRetirementReceipt, ...]].fail(
                        f"commit requires a surviving ref: {exclusive} in {root}"
                    )
        return r[tuple[p.Infra.GitIgnoredRetirementReceipt, ...]].ok(tuple(receipts))

    @classmethod
    def git_worktree_retirement_receipts(
        cls,
        source_root: Path,
        worktree_root: Path,
    ) -> p.Result[tuple[p.Infra.GitIgnoredRetirementReceipt, ...]]:
        """Classify the selected worktree's retirement without changing anything.

        Runs the preflight and classification that ``git_remove_clean_worktree``
        applies, reading Git state only.

        Returns:
            One balanced receipt per checkout; a non-empty ``preserved`` lists
            the ignored paths that block retirement until preserved.

        """
        receipts = r[tuple[p.Infra.GitIgnoredRetirementReceipt, ...]]
        try:
            preflight = cls._preflight_clean_worktree(source_root, worktree_root)
            if preflight.failure:
                return receipts.from_failure(preflight)
            return cls._verify_worktree_clean(source_root, worktree_root)
        except GitCommandError as exc:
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
    ) -> p.Result[tuple[p.Infra.GitIgnoredRetirementReceipt, ...]]:
        """Remove the selected worktree once it is registered, unlocked and clean.

        Git refuses to remove a worktree that contains submodules unless
        forced; the preflight has already proven it and every nested
        submodule clean, so only such a superproject worktree is forced.

        Returns:
            One balanced receipt per removed checkout: every ignored path was
            either proven regenerable and counted, or retirement was refused.

        """
        receipts = r[tuple[p.Infra.GitIgnoredRetirementReceipt, ...]]
        clean = cls.git_worktree_retirement_receipts(source_root, worktree_root)
        if clean.failure:
            return clean
        blockers = [
            str(receipt.root / raw)
            for receipt in clean.value
            for raw in receipt.preserved
        ]
        if blockers:
            ignored = sum(receipt.ignored for receipt in clean.value)
            return receipts.fail(
                f"{len(blockers)} of {ignored} ignored files require "
                f"preservation: {', '.join(blockers)}"
            )
        try:
            with cls._repo(source_root) as repo:
                repo.git.worktree(
                    "remove",
                    *(
                        ("--force",)
                        if (worktree_root / ".gitmodules").is_file()
                        else ()
                    ),
                    str(worktree_root),
                )
        except GitCommandError as exc:
            return receipts.fail(str(exc), exception=exc)
        except (OSError, ValueError) as exc:
            return receipts.fail(
                f"failed to remove clean worktree: {exc}",
                exception=exc,
            )
        return clean


__all__: list[str] = ["FlextInfraUtilitiesGitWorktreeRemoval"]
