"""GitPython repository helpers for the private git facet.

Only ``FlextInfraUtilitiesGitRepo`` lives here. Semantic operations use
GitPython's object-oriented API (``Repo``, ``IndexFile``, ``Remote``,
``BaseIndexEntry``) or the ``repo.git.<cmd>(args)`` proxy directly;
``Git(path).execute(tuple)`` with manual cast/protocol is eliminated.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import shutil
from contextvars import ContextVar
from pathlib import Path
from typing import TYPE_CHECKING

import flext_infra
from flext_infra import p
from flext_infra._utilities import _git

if TYPE_CHECKING:
    from typing import ClassVar


class FlextInfraUtilitiesGitRepo:
    """Git repository opener with GitPython native OO API."""

    @staticmethod
    def git_command_failed(
        error: BaseException | None, *, status: int | None = None
    ) -> bool:
        """Identify a native Git command failure, optionally by exit status.

        Returns:
            Whether the retained exception matches the requested Git outcome.

        """
        return isinstance(error, _git.FlextInfraGitNative.git.GitCommandError) and (
            status is None or error.status == status
        )

    _private_ref_exclusions: ClassVar[tuple[str, ...]] = (
        "--exclude=refs/bisect/*",
        "--exclude=refs/rewritten/*",
        "--exclude=refs/worktree/*",
    )
    _publication_index: ClassVar[ContextVar[p.Infra.GitIndexScope | None]] = ContextVar(
        "flext_infra_git_publication_index", default=None
    )

    @classmethod
    def _git_index_path(cls, root: Path) -> Path:
        scope = cls._publication_index.get()
        repo = cls._repo(root)
        if scope is None:
            return Path(repo.index.path)
        if Path(repo.working_dir).resolve() != scope.repo_root:
            msg = f"index write is outside the admitted publication repository: {root}"
            raise ValueError(msg)
        return scope.index_file

    @staticmethod
    def _reflog_commits(
        repo: _git.FlextInfraGitNative.git.Repo, reference: str
    ) -> set[str]:
        return set(FlextInfraUtilitiesGitRepo._ordered_reflog(repo.git, reference))

    @staticmethod
    def git_reflog_commits(root: Path, reference: str) -> p.Result[tuple[str, ...]]:
        """Read distinct old and new commits in file order.

        Returns:
            Commit identifiers, or a failure for inaccessible records.

        """
        try:
            commits = FlextInfraUtilitiesGitRepo._ordered_reflog(
                _git.FlextInfraGitNative.git.Git(root), reference
            )
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
            IndexError,
        ) as exc:
            return flext_infra.r[tuple[str, ...]].fail_op(
                f"read reflog {reference}", exc
            )
        return flext_infra.r[tuple[str, ...]].ok(commits)

    @staticmethod
    def _ordered_reflog(
        git: _git.FlextInfraGitNative.git.Git, reference: str
    ) -> tuple[str, ...]:
        path = Path(
            git.rev_parse("--path-format=absolute", "--git-path", f"logs/{reference}")
        )
        try:
            with path.open("rb") as stream:
                return tuple(
                    dict.fromkeys(
                        oid
                        for entry in map(
                            _git.FlextInfraGitNative.git.RefLogEntry.from_line, stream
                        )
                        for oid in (entry.oldhexsha, entry.newhexsha)
                        if int(oid, 16)
                    )
                )
        except FileNotFoundError:
            if git.reflog("show", "--format=%H", reference):
                raise
            return ()

    @classmethod
    def _unretained_commits(
        cls, repo: _git.FlextInfraGitNative.git.Repo, candidates: str
    ) -> str:
        """Return a candidate unreachable from this surviving store's shared refs."""
        # --all would include detached HEAD and per-worktree refs that disappear.
        with _git.FlextInfraUtilitiesGitWorktreeIO.git_stdin(
            candidates.encode(flext_infra.c.DEFAULT_ENCODING)
        ) as stream:
            return repo.git.rev_list(
                "-1",
                "--stdin",
                "--not",
                *cls._private_ref_exclusions,
                "--glob=refs/*",
                "--",
                istream=stream,
            )

    @staticmethod
    def _registered_worktree_entries(
        porcelain: str,
    ) -> tuple[p.Infra.GitWorktreeEntry, ...]:
        """Parse one ``worktree list --porcelain`` document into typed entries.

        Returns:
            The resulting ``tuple[p.Infra.GitWorktreeEntry, ...],``.

        """
        entries: list[p.Infra.GitWorktreeEntry] = []
        path: Path | None = None
        head: str | None = None
        branch: str | None = None
        detached = False
        bare = False
        locked = False
        prunable: str | None = None
        for line in (*porcelain.splitlines(), ""):
            if line.startswith("worktree "):
                path = (
                    Path(line.removeprefix("worktree ").strip()).expanduser().resolve()
                )
            elif line.startswith("HEAD "):
                head = line.removeprefix("HEAD ").strip() or None
            elif line.startswith("branch refs/heads/"):
                branch = line.removeprefix("branch refs/heads/").strip() or None
            elif line == "detached":
                detached = True
            elif line == "bare":
                bare = True
            elif line == "locked" or line.startswith("locked "):
                locked = True
            elif line == "prunable" or line.startswith("prunable "):
                prunable = line.removeprefix("prunable").strip()
            elif not line and path is not None:
                entries.append(
                    flext_infra.m.Infra.GitWorktreeEntry(
                        path=path,
                        head=head,
                        branch=branch,
                        detached=detached,
                        bare=bare,
                        locked=locked,
                        prunable=prunable,
                    ),
                )
                path = None
                head = None
                branch = None
                detached = False
                bare = False
                locked = False
                prunable = None
        return tuple(entries)

    @classmethod
    def _worktree_registry(
        cls,
        repo: _git.FlextInfraGitNative.git.Repo,
        porcelain: str,
    ) -> tuple[p.Infra.GitWorktreeEntry, ...]:
        """Bind a storage-only primary row to Git-proven checkout identity.

        Returns:
            Typed registry entries with the primary checkout authenticated by Git.

        Raises:
            ValueError: If shared storage cannot be bound to a real primary checkout.
            GitCommandError: If the common-config probe fails outside the tolerated
                negative exit status.

        """
        entries = cls._registered_worktree_entries(porcelain)
        # One native rev-parse answers both storage facts of this checkout.
        common_dir, git_dir = cls._rev_parse_paths(
            repo,
            flext_infra.c.Infra.GIT_REV_PARSE_ABSOLUTE_PATHS,
            "--git-common-dir",
            "--git-dir",
        )
        if not entries:
            msg = "Git worktree registry is empty"
            raise ValueError(msg)
        if entries[0].bare or entries[0].path != common_dir:
            return entries
        primary_repo = repo
        configured_primary: Path | None = None
        if git_dir != common_dir:
            try:
                configured = repo.git.config(
                    "--file",
                    str(common_dir / "config"),
                    "--path",
                    "--get",
                    "core.worktree",
                    kill_after_timeout=flext_infra.settings.Infra.git_command_timeout_seconds,
                ).strip()
            except _git.FlextInfraGitNative.git.GitCommandError as exc:
                if exc.status != flext_infra.c.Infra.GIT_EXIT_NEGATIVE:
                    raise
                msg = (
                    "primary checkout is unproven for storage-only registry row: "
                    f"{common_dir}; common config declares no core.worktree"
                )
                raise ValueError(msg) from exc
            if not configured:
                msg = (
                    "primary checkout is unproven for storage-only registry row: "
                    f"{common_dir}; common config declares an empty core.worktree"
                )
                raise ValueError(msg)
            configured_primary = cls._primary_from_config(
                common_dir, configured
            ).unwrap()
            primary_repo = cls._repo(configured_primary)
        # The primary checkout's own facts come from one native rev-parse.
        inside_output, *primary_paths = primary_repo.git.rev_parse(
            "--is-inside-work-tree",
            "--show-toplevel",
            flext_infra.c.Infra.GIT_REV_PARSE_ABSOLUTE_PATHS,
            "--git-dir",
            "--git-common-dir",
            kill_after_timeout=flext_infra.settings.Infra.git_command_timeout_seconds,
        ).splitlines()
        checkout, primary_git_dir, primary_common_dir = (
            Path(line.strip()).resolve() for line in primary_paths
        )
        primary_backpointer = Path(
            repo.git.rev_parse(
                "--resolve-git-dir",
                str(checkout / flext_infra.c.Infra.GIT_DIR),
                kill_after_timeout=flext_infra.settings.Infra.git_command_timeout_seconds,
            ).strip(),
        ).resolve()
        if cls._primary_storage_facts_disagree(
            primary_repo=primary_repo,
            common_dir=common_dir,
            checkout=checkout,
            primary_git_dir=primary_git_dir,
            primary_common_dir=primary_common_dir,
        ) or cls._primary_binding_disagrees(
            inside_work_tree=inside_output.strip()
            == flext_infra.c.ParserBooleanToken.TRUE,
            common_dir=common_dir,
            primary_backpointer=primary_backpointer,
            checkout=checkout,
            configured_primary=configured_primary,
        ):
            msg = f"Git checkout identity disagrees with shared storage: {common_dir}"
            raise ValueError(msg)
        return (entries[0].model_copy(update={"path": checkout}), *entries[1:])

    @staticmethod
    def _primary_storage_facts_disagree(
        primary_repo: _git.FlextInfraGitNative.git.Repo,
        common_dir: Path,
        checkout: Path,
        primary_git_dir: Path,
        primary_common_dir: Path,
    ) -> bool:
        """Whether the primary checkout's own facts contradict shared storage.

        Returns:
            Whether the working tree, its Git dir, or the common dir disagree
            with the shared storage the registry row was read from.

        """
        return (
            primary_repo.working_tree_dir is None
            or checkout == common_dir
            or Path(primary_repo.working_tree_dir).resolve() != checkout
            or primary_git_dir != common_dir
            or primary_common_dir != common_dir
        )

    @staticmethod
    def _rev_parse_paths(
        repo: _git.FlextInfraGitNative.git.Repo, *queries: str
    ) -> tuple[Path, ...]:
        """Answer several path queries with one native ``git rev-parse``.

        Returns:
            One resolved path per query that prints a line, in argument order.

        """
        return tuple(
            Path(line.strip()).resolve()
            for line in repo.git.rev_parse(
                *queries,
                kill_after_timeout=flext_infra.settings.Infra.git_command_timeout_seconds,
            ).splitlines()
        )

    @staticmethod
    def _primary_binding_disagrees(
        *,
        inside_work_tree: bool,
        common_dir: Path,
        primary_backpointer: Path,
        checkout: Path,
        configured_primary: Path | None,
    ) -> bool:
        """Whether the worktree backpointer or configured primary contradict it.

        Returns:
            Whether the ``gitdir`` backpointer, the configured ``core.worktree``
            checkout, or the inside-work-tree probe disprove the primary.

        """
        return (
            primary_backpointer != common_dir
            or (configured_primary is not None and checkout != configured_primary)
            or not inside_work_tree
        )

    @classmethod
    def refresh_binary(cls) -> p.Result[bool]:
        """Point GitPython at the absolute path of the canonical git binary.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        # Git.refresh resolves relative names against cwd; always pass an absolute path.
        resolved = shutil.which(flext_infra.c.Infra.GIT)
        if resolved is None:
            return flext_infra.r[bool].fail(
                f"git executable not found on PATH: {flext_infra.c.Infra.GIT}"
            )
        # Refreshing runs `git version`; a binary GitPython already proved is
        # not spawned again on every repository open.
        if resolved == _git.FlextInfraGitNative.git.Git.GIT_PYTHON_GIT_EXECUTABLE:
            return flext_infra.r[bool].ok(value=True)
        try:
            _git.FlextInfraGitNative.git.Git.refresh(resolved)
        except (FileNotFoundError, OSError) as exc:
            return flext_infra.r[bool].fail(
                f"git binary refresh failed: {exc}", exception=exc
            )
        return flext_infra.r[bool].ok(value=True)

    @classmethod
    def _open_repo(cls, repo_root: Path) -> p.Result[_git.FlextInfraGitNative.git.Repo]:
        """Open the non-bare worktree repository containing ``repo_root``.

        The path may name the checkout root, a directory inside it, or a file
        inside it; the repository is the one that contains it. Callers depend
        on that -- ``git_is_work_tree`` and ``git_semantic_identity`` already
        open with the same contract, and one of them documents it as "the same
        nested-path contract as git_open_repo" -- but this opener had lost it,
        so every nested path failed with "cannot open git repository".

        Returns:
            The resulting ``p.Result[Repo]``.

        """
        resolved = repo_root.expanduser().resolve()
        try:
            refreshed = cls.refresh_binary()
            if refreshed.failure:
                return flext_infra.r[_git.FlextInfraGitNative.git.Repo].from_failure(
                    refreshed
                )
            repo = _git.FlextInfraGitNative.git.Repo(
                resolved, search_parent_directories=True
            )
        except (
            _git.FlextInfraGitNative.git.GitCommandNotFound,
            ImportError,
            _git.FlextInfraGitNative.git.InvalidGitRepositoryError,
            _git.FlextInfraGitNative.git.NoSuchPathError,
            OSError,
            ValueError,
        ) as exc:
            return flext_infra.r[_git.FlextInfraGitNative.git.Repo].fail(
                f"cannot open git repository at {resolved}: {exc}"
            )
        if repo.bare or repo.working_tree_dir is None:
            return flext_infra.r[_git.FlextInfraGitNative.git.Repo].fail(
                f"bare or worktree-less repository at {resolved}"
            )
        scope = cls._publication_index.get()
        if scope is not None:
            repo.git.update_environment(
                GIT_OPTIONAL_LOCKS=flext_infra.c.ParserBooleanToken.ZERO
            )
            if Path(repo.working_tree_dir).resolve() == scope.repo_root:
                repo.git.update_environment(GIT_INDEX_FILE=str(scope.index_file))
        return flext_infra.r[_git.FlextInfraGitNative.git.Repo].ok(repo)

    @classmethod
    def _repo(cls, repo_root: Path) -> _git.FlextInfraGitNative.git.Repo:
        """Open a repo and unwrap, raising on failure.

        This is the canonical helper for semantic methods that prefer
        try/except → ``r[...].fail()`` over ``Result`` chaining.

        Returns:
            The resulting ``Repo``.

        Raises:
            OSError: If ``opened.failure``.

        """
        opened = cls._open_repo(repo_root)
        if opened.failure:
            raise OSError(opened.error or "failed to open git repository")
        return opened.value

    @classmethod
    def _primary_from_config(
        cls,
        common_dir: Path,
        configured_output: str,
    ) -> p.Result[Path]:
        """Resolve the primary root from an explicit ``core.worktree`` setting.

        Returns:
            The resulting ``p.Result[Path]``.

        """
        configured = Path(configured_output)
        primary_root = (
            configured if configured.is_absolute() else common_dir / configured
        ).resolve()
        return flext_infra.r[Path].ok(primary_root)

    @classmethod
    def _primary_from_registry(
        cls,
        repo: _git.FlextInfraGitNative.git.Repo,
        common_dir: Path,
        repository_path: Path,
    ) -> p.Result[Path]:
        """Resolve the primary root from Git's worktree registry for shared storage.

        Returns:
            The resulting ``p.Result[Path]``.

        """
        try:
            git_dir = Path(
                repo.git.rev_parse(
                    flext_infra.c.Infra.GIT_REV_PARSE_ABSOLUTE_PATHS,
                    "--git-dir",
                    kill_after_timeout=flext_infra.settings.Infra.git_command_timeout_seconds,
                ).strip(),
            ).resolve()
            caller_root = Path(
                repo.git.rev_parse(
                    "--show-toplevel",
                    kill_after_timeout=flext_infra.settings.Infra.git_command_timeout_seconds,
                ).strip(),
            ).resolve()
            entries = (
                ()
                if git_dir == common_dir
                else cls._registered_worktree_entries(
                    repo.git.worktree(
                        flext_infra.c.Action.LIST,
                        "--porcelain",
                        kill_after_timeout=flext_infra.settings.Infra.git_command_timeout_seconds,
                    ),
                )
            )
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[Path].fail(str(exc), exception=exc)
        # Git lists the main worktree first. Bare shared storage has no main
        # checkout, so each registered worktree is its own primary.
        # A composed submodule with core.worktree unset makes Git record
        # the shared module storage (.git/modules/<name>) as the main
        # entry's path — that directory is not a checkout, so it is
        # bare-equivalent and a registered caller is its own primary.
        if git_dir == common_dir:
            return flext_infra.r[Path].ok(caller_root)
        if not entries:
            return flext_infra.r[Path].fail(
                f"Git worktree registry is empty for {repository_path}",
            )
        if not entries[0].bare and not entries[0].path.is_relative_to(common_dir):
            return flext_infra.r[Path].ok(entries[0].path)
        if caller_root in {entry.path for entry in entries}:
            return flext_infra.r[Path].ok(caller_root)
        return flext_infra.r[Path].fail(
            f"current worktree is absent from Git's canonical registry: {caller_root}",
        )

    @staticmethod
    def _validated_primary_root(
        primary_root: Path,
        repo: _git.FlextInfraGitNative.git.Repo,
    ) -> p.Result[Path]:
        """Validate the primary root using its already open Git handle.

        Returns:
            The exact root or the native validation failure.

        """
        try:
            resolved_top = Path(
                repo.git.rev_parse(
                    "--show-toplevel",
                    kill_after_timeout=flext_infra.settings.Infra.git_command_timeout_seconds,
                ).strip(),
            ).resolve()
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[Path].fail(
                f"invalid primary worktree: {primary_root}: {exc}",
                exception=exc,
            )
        if resolved_top != primary_root:
            return flext_infra.r[Path].fail(
                f"Git primary worktree mismatch: {primary_root} != {resolved_top}",
            )
        return flext_infra.r[Path].ok(primary_root)

    @classmethod
    def _git_primary_worktree_root_path(
        cls, repository_path: Path, repo: _git.FlextInfraGitNative.git.Repo
    ) -> p.Result[Path]:
        """Resolve primary topology on the caller's repository handle.

        Returns:
            The validated primary root or a Git failure.

        """
        try:
            common_dir = Path(repo.common_dir).resolve()
            configured_output = repo.git.config(
                "--path",
                "--get",
                "core.worktree",
                with_exceptions=False,
                kill_after_timeout=flext_infra.settings.Infra.git_command_timeout_seconds,
            ).strip()
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[Path].fail(str(exc), exception=exc)
        except (OSError, ValueError) as exc:
            return flext_infra.r[Path].fail(
                f"failed to resolve primary worktree: {exc}",
                exception=exc,
            )

        if configured_output:
            primary = cls._primary_from_config(common_dir, configured_output)
        elif common_dir.name == flext_infra.c.Infra.GIT_DIR:
            primary = flext_infra.r[Path].ok(common_dir.parent)
        else:
            primary = cls._primary_from_registry(repo, common_dir, repository_path)
        if primary.failure:
            return primary
        if primary.value == Path(repo.working_dir).resolve():
            return cls._validated_primary_root(primary.value, repo)
        opened = cls._open_repo(primary.value)
        if opened.failure:
            return flext_infra.r[Path].fail(
                f"invalid primary worktree: {primary.value}: {opened.error}",
            )
        with opened.value as other:
            return cls._validated_primary_root(primary.value, other)


__all__: list[str] = ["FlextInfraUtilitiesGitRepo"]
