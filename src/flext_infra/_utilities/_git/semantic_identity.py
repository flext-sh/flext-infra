"""Canonical Git responsibility mixin for ``u.Infra``.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import re
from pathlib import Path

import flext_infra
from flext_infra._utilities import _git
from flext_infra._utilities._git import FlextInfraUtilitiesGitRepo


class FlextInfraUtilitiesGitSemanticIdentity(FlextInfraUtilitiesGitRepo):
    """Own semantic identity operations."""

    @staticmethod
    def git_shell_checkout_walk() -> str:
        """Emit Bash for checkout discovery without bootstrapping Python in hooks.

        The caller defines _flext_visit_checkout and _flext_visit_primary.
        Only ambient Git variables require the local environment probe.

        Returns:
            A script leaving the physical checkout and outer primary paths.

        """
        return """_flext_scrub=()
if [[ -n "${!GIT_*}" ]]; then
while IFS= read -r _flext_name; do
    case "${_flext_name}" in
        GIT_CONFIG|GIT_CONFIG_PARAMETERS|GIT_CONFIG_COUNT) ;;
        *) _flext_scrub+=("${_flext_name}") ;;
    esac
done < <(command git rev-parse --local-env-vars)
fi
_flext_git() (
    unset "${_flext_scrub[@]}"
    command git "$@"
)
# One rev-parse answers a checkout: common directory, Git directory,
# superproject when present, then top level. Outside a work tree the
# top level fails after the directories are printed.
_flext_facts() {
    local _flext_out _flext_status=0
    _flext_out="$(_flext_git -C "$1" rev-parse --path-format=absolute \
        --git-common-dir --absolute-git-dir --show-superproject-working-tree \
        --show-toplevel)" || _flext_status=$?
    _flext_fact=()
    [ -z "${_flext_out}" ] || mapfile -t _flext_fact <<<"${_flext_out}"
    return "${_flext_status}"
}
# Resolve the physical checkout before walking its parents.
_flext_runtime_checkout="${PWD}"
_flext_known=0
if _flext_facts "${PWD}" 2>/dev/null; then
    _flext_runtime_checkout="${_flext_fact[-1]}"
    _flext_known=1
fi
_flext_common=""
if [ "${#_flext_fact[@]}" -gt 1 ]; then
    _flext_common="${_flext_fact[0]}"
fi
_flext_runtime_checkout="$(cd "${_flext_runtime_checkout}" && pwd -P)"
_flext_visit_checkout "${_flext_runtime_checkout}"
# Resolve each primary checkout before following its enclosing superproject.
_flext_tracker_project="${_flext_runtime_checkout}"
if [ -n "${_flext_common}" ]; then
    while :; do
        # A checkout whose Git directory is its common directory is its own
        # primary checkout, so the facts already read answer for it.
        if [[ "${_flext_known}" = 1 &&
              "${_flext_fact[1]}" = "${_flext_common}" &&
              ( "${_flext_common}" = "${_flext_fact[-1]}/.git" ||
                ( "${_flext_common}" != */.git &&
                  "${_flext_tracker_project}" = "${_flext_fact[-1]}" ) ) ]]; then
            _flext_tracker_project="${_flext_fact[-1]}"
        else
            if _flext_tree="$(_flext_git --git-dir="${_flext_common}" config \
                --path --get core.worktree)"; then
                _flext_tracker_project="$(
                    cd -P -- "${_flext_common}" && cd -P -- "${_flext_tree}" &&
                        pwd -P
                )" || return $?
            else
                _flext_status=$?
                [ "${_flext_status}" = 1 ] || return "${_flext_status}"
                if [[ "${_flext_common}" = */.git ]]; then
                    _flext_tracker_project="${_flext_common%/.git}"
                fi
            fi
            if ! _flext_facts "${_flext_tracker_project}" &&
               [ "${#_flext_fact[@]}" -lt 3 ]; then
                echo "ai-hub: tracker checkout has a different Git identity" >&2
                return 1
            fi
        fi
        _flext_anchor="${_flext_fact[0]}"
        if [[ ! -e "${_flext_tracker_project}/.git" ||
              ! "${_flext_anchor}" -ef "${_flext_common}" ]]; then
            echo "ai-hub: tracker checkout has a different Git identity" >&2
            return 1
        fi
        _flext_visit_primary "${_flext_tracker_project}"
        _flext_parent=""
        if [ "${#_flext_fact[@]}" -gt 3 ]; then
            _flext_parent="${_flext_fact[2]}"
        fi
        [ -n "${_flext_parent}" ] || break
        _flext_tracker_project="${_flext_parent}"
        _flext_facts "${_flext_parent}" || return $?
        _flext_known=1
        _flext_common="${_flext_fact[0]}"
    done
fi
unset _flext_common _flext_tree _flext_status _flext_known
unset _flext_anchor _flext_parent _flext_fact _flext_scrub _flext_name
unset -f _flext_git _flext_facts
"""

    @staticmethod
    def git_has_marker(root: Path, *, pointer: bool | None = None) -> bool:
        """Check the exact marker without opening a repository or following gitdir.

        Returns:
            Presence, optionally restricted to a marker file or directory.

        """
        marker = root / ".git"
        if pointer is None:
            return marker.exists()
        return marker.is_file() if pointer else marker.is_dir()

    @classmethod
    def git_nearest_marker(
        cls, start: Path, *, limit: int | None = None, stop: Path | None = None
    ) -> Path | None:
        """Walk lexical parents within an optional exclusive boundary.

        Returns:
            The first checkout with a marker, including an unreadable checkout.

        """
        current = start
        while current != stop and (limit is None or limit > 0):
            if cls.git_has_marker(current):
                return current
            parent = current.parent
            if current == parent:
                break
            current = parent
            if limit is not None:
                limit -= 1
        return None

    @classmethod
    def git_inventory_fingerprint(
        cls,
        root: Path,
        branch: str | None,
        integration: str | None,
        *,
        project_inputs: tuple[str, ...] = (),
    ) -> tuple[tuple[int, int] | None, ...] | None:
        """Observe checkout, shared refs and caller-selected project inputs once.

        Returns:
            Ordered timestamps and sizes, or None for an absent control directory.

        """
        directories = cls.git_inventory_dirs(root)
        if directories is None:
            return None
        private, common = directories
        refs = common / "refs"
        remotes = refs / "remotes"
        files = [
            private / "HEAD",
            private / "index",
            private / "FETCH_HEAD",
            common / "packed-refs",
            common / "config",
            common.parent / ".gitmodules",
            remotes / "origin" / "HEAD",
            remotes / "upstream",
            remotes / "upstream" / "HEAD",
        ]
        if private != common:
            files.extend((common / "FETCH_HEAD", private / "commondir", root / ".git"))
        files.extend(common.parent / name for name in project_inputs)
        if branch is not None:
            files.append(refs / "heads" / branch)
        if integration is not None:
            files.append(remotes / "origin" / integration)
        stamps: list[tuple[int, int] | None] = []
        for file in files:
            try:
                info = file.stat()
            except FileNotFoundError:
                stamps.append(None)
            else:
                stamps.append((info.st_mtime_ns, info.st_size))
        return tuple(stamps)

    @staticmethod
    def git_worktree_pointer(root: Path) -> Path | None:
        """Read a linked checkout marker without opening its object database.

        Returns:
            The resolved target or None for a missing or invalid marker.

        """
        marker = root / ".git"
        if not marker.is_file():
            return None
        try:
            prefix, _, value = marker.read_text(encoding="utf-8").partition(":")
        except (OSError, UnicodeError):
            return None
        if prefix != "gitdir" or not value.strip():
            return None
        return (root / value.strip()).resolve()

    @classmethod
    def git_control_directory(cls, root: Path) -> Path | None:
        """Locate the exact marker for inventory reads, without parent discovery.

        Returns:
            The checkout directory or None when there is no marker.

        """
        marker = root / ".git"
        return marker if marker.is_dir() else cls.git_worktree_pointer(root)

    @classmethod
    def git_inventory_dirs(cls, root: Path) -> tuple[Path, Path] | None:
        """Locate checkout and shared state for a cache fingerprint.

        Returns:
            The private and common directories or None for a dead marker.

        """
        directory = cls.git_control_directory(root)
        if directory is None or not directory.is_dir():
            return None
        try:
            common = (directory / "commondir").read_text(encoding="utf-8").strip()
        except FileNotFoundError:
            return directory, directory
        return directory, (directory / common).resolve()

    @classmethod
    def git_inventory_branch(cls, root: Path) -> str:
        """Read the symbolic branch without spawning Git or scanning the index.

        Returns:
            The short branch name or an empty string for detached HEAD.

        """
        directory = cls.git_control_directory(root)
        if directory is None:
            return ""
        try:
            head = (directory / "HEAD").read_text(encoding="utf-8").strip()
        except FileNotFoundError:
            return ""
        prefix = "ref: refs/heads/"
        return head.removeprefix(prefix) if head.startswith(prefix) else ""

    @classmethod
    def git_checkout_is_live(cls, root: Path) -> bool:
        """Require an exact checkout marker with a live HEAD.

        Returns:
            Whether the exact checkout still has a HEAD file.

        """
        directory = cls.git_control_directory(root.expanduser().resolve())
        return directory is not None and (directory / "HEAD").is_file()

    @classmethod
    def git_registered_pointer(cls, root: Path) -> bool:
        """Identify a worktree registry pointer, including a pruned lane.

        Returns:
            Whether the marker points into the worktrees registry.

        """
        directory = cls.git_worktree_pointer(root)
        return directory is not None and directory.parent.name == "worktrees"

    @staticmethod
    def git_remote_head(
        root: Path, remote: str, *, live: bool
    ) -> flext_infra.p.Result[str]:
        """Read a remote's advertised or local tracking HEAD.

        Returns:
            Branch name, empty only if the local tracking HEAD is absent.

        """
        git = _git.FlextInfraGitNative.git.Git(root)
        timeout = flext_infra.settings.Infra.git_command_timeout_seconds
        prefix = f"refs/remotes/{remote}/"
        try:
            if live:
                output = git.ls_remote(
                    "--symref", "--", remote, "HEAD", kill_after_timeout=timeout
                )
                return FlextInfraUtilitiesGitSemanticIdentity._remote_head_name(
                    output, remote, root
                )
            ref = git.symbolic_ref(
                "--quiet", f"{prefix}HEAD", kill_after_timeout=timeout
            )
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            if not live and exc.status == 1:
                return flext_infra.r[str].ok("")
            return flext_infra.r[str].fail(str(exc), exception=exc)
        except (OSError, ValueError) as exc:
            return flext_infra.r[str].fail_op("git remote HEAD", exc)
        if not ref.startswith(prefix):
            return flext_infra.r[str].fail(f"unexpected symbolic ref: {ref}")
        return flext_infra.r[str].ok(ref.removeprefix(prefix))

    @staticmethod
    def _remote_head_name(
        output: object, remote: str, root: Path
    ) -> flext_infra.p.Result[str]:
        if not isinstance(output, str):
            return flext_infra.r[str].fail("git ls-remote did not return text")
        for row in output.splitlines():
            ref, _, name = row.partition("\t")
            if name == "HEAD" and ref.startswith("ref: refs/heads/"):
                return flext_infra.r[str].ok(ref.removeprefix("ref: refs/heads/"))
        return flext_infra.r[str].fail(f"{remote} publishes no default branch: {root}")

    @staticmethod
    def git_contribution(root: Path, upstream: str) -> flext_infra.p.Result[int]:
        """Count commits whose patch the upstream lacks.

        Returns:
            Number of non-equivalent patches reachable from HEAD.

        """
        try:
            rows = _git.FlextInfraGitNative.git.Git(root).cherry(
                upstream,
                "HEAD",
                kill_after_timeout=flext_infra.settings.Infra.git_command_timeout_seconds,
            )
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return flext_infra.r[int].fail_op("git cherry", exc)
        return flext_infra.r[int].ok(
            sum(row.startswith("+") for row in rows.splitlines())
        )

    @staticmethod
    def git_remote_branch_oid(
        request: flext_infra.p.Infra.GitRemoteBranchRequest,
        *,
        timeout: int | None = None,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitTextReport]:
        """Ask the remote itself for one branch tip; empty text means absent.

        Unlike a remote-tracking ref this is the live remote state, so it
        proves a publication rather than remembering one.

        Returns:
            The resulting ``p.Result[p.Infra.GitTextReport]``.

        """
        try:
            text = _git.FlextInfraGitNative.git.Git(request.repo_root).ls_remote(
                "--heads",
                "--",
                request.remote,
                f"refs/heads/{request.branch}",
                kill_after_timeout=timeout
                or flext_infra.settings.Infra.git_command_timeout_seconds,
            )
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[flext_infra.p.Infra.GitTextReport].fail(
                str(exc), exception=exc
            )
        except (OSError, ValueError) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitTextReport].fail(
                f"failed to query {request.remote} for {request.branch}: {exc}",
                exception=exc,
            )
        if not isinstance(text, str):
            return flext_infra.r[flext_infra.p.Infra.GitTextReport].fail(
                "git ls-remote did not return text"
            )
        oid, _, ref = text.partition("\t")
        if text and (
            ref != f"refs/heads/{request.branch}"
            or re.fullmatch(r"[0-9a-f]{40,64}", oid) is None
        ):
            return flext_infra.r[flext_infra.p.Infra.GitTextReport].fail(
                f"git ls-remote returned no unique refs/heads/{request.branch}"
            )
        return flext_infra.r[flext_infra.p.Infra.GitTextReport].ok(
            flext_infra.m.Infra.GitTextReport(text=oid)
        )

    @classmethod
    def git_identity(
        cls,
        request: flext_infra.p.Infra.GitRepoRequest,
        *,
        include_status: bool = True,
        include_topology: bool = True,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitIdentityReport]:
        """Return consolidated Git identity for one repository path.

        One call replaces 6+ separate queries. Implemented over GitPython
        native OO API. A consumer that reads only topology facts (root, branch,
        remotes, superproject) elects ``include_status=False`` and the
        working-tree scan is never executed; the report then carries no
        porcelain and is not dirty by that unread scan. Every consumer that
        judges the working tree keeps the default and its exact evidence.
        A consumer that reads only root, HEAD and dirty elects
        ``include_topology=False``: primary-worktree resolution, remotes,
        superproject and gitlink scans never run, and the report then carries
        ``primary_root`` equal to ``repo_root``, no branch, no remotes and no
        submodule facts.

        Returns:
            Consolidated Git identity for one repository path.

        """
        opened = cls._open_repo(request.repo_root)
        if opened.failure:
            return flext_infra.r[flext_infra.p.Infra.GitIdentityReport].from_failure(
                opened
            )
        try:
            with opened.value as repo:
                primary_root = None
                if include_topology:
                    primary = cls._git_primary_worktree_root_path(
                        request.repo_root, repo
                    )
                    if primary.failure:
                        return flext_infra.r[
                            flext_infra.p.Infra.GitIdentityReport
                        ].from_failure(primary)
                    primary_root = primary.value
                report = cls._collect_identity_facts(
                    repo,
                    primary_root=primary_root,
                    requested_path=request.repo_root,
                    include_status=include_status,
                )
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return flext_infra.r[flext_infra.p.Infra.GitIdentityReport].fail(
                str(exc), exception=exc
            )
        except (OSError, ValueError) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitIdentityReport].fail(
                f"failed to resolve Git identity: {exc}",
                exception=exc,
            )
        return flext_infra.r[flext_infra.p.Infra.GitIdentityReport].ok(report)

    @classmethod
    def repository_cache_namespace(cls, path: Path) -> flext_infra.p.Result[str]:
        """Return the checkout-independent identity of ``path`` inside its repository.

        The identity is the canonical origin remote (shared by every clone and
        every linked worktree), or the Git common directory when the repository
        has no origin (shared by every linked worktree), joined with the path
        relative to the repository root. A directory outside every Git
        repository is its own identity: its physical path. Unlike
        ``git_identity`` this probes names only and never runs ``git status``.

        Returns:
            The identity text, or the failure of a genuine Git probe error.

        """
        resolved = path.expanduser().resolve(strict=True)
        inside = cls.git_is_inside_work_tree(
            flext_infra.m.Infra.GitRepoRequest(repo_root=resolved)
        )
        if inside.failure:
            return flext_infra.r[str].from_failure(inside)
        if not inside.value.value:
            return flext_infra.r[str].ok(str(resolved))
        try:
            with cls._repo(resolved) as repo:
                toplevel = Path(
                    repo.working_tree_dir or str(repo.working_dir)
                ).resolve()
                origin = next(
                    (
                        remote.url
                        for remote in repo.remotes
                        if remote.name == flext_infra.c.Infra.GIT_DEFAULT_REMOTE
                    ),
                    None,
                )
                identity = (
                    _git.FlextInfraUtilitiesGitRemote.canonical_origin_remote(origin)
                    if origin
                    else str(Path(repo.common_dir).resolve())
                )
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            _git.FlextInfraGitNative.git.GitCommandNotFound,
            OSError,
            ValueError,
        ) as exc:
            return flext_infra.r[str].fail(
                f"failed to resolve repository cache namespace: {exc}",
                exception=exc,
            )
        return flext_infra.r[str].ok(
            f"{identity}\0{resolved.relative_to(toplevel).as_posix()}"
        )

    @staticmethod
    def _git_head_is_unborn(repo: _git.FlextInfraGitNative.git.Repo) -> bool:
        """Distinguish an absent symbolic branch from broken refs or objects.

        Returns:
            The resulting ``bool``.

        Raises:
            GitCommandError: If ``status``.
            TypeError: If symbolic-ref returned a non-text reference.

        """
        if repo.head.is_valid():
            return False
        branch_ref = repo.git.symbolic_ref(
            "--quiet",
            "HEAD",
            kill_after_timeout=flext_infra.settings.Infra.git_command_timeout_seconds,
        )
        if not isinstance(branch_ref, str):
            msg = "symbolic-ref returned a non-text reference"
            raise TypeError(msg)
        status, stdout, stderr = repo.git.show_ref(
            "--exists",
            branch_ref,
            with_extended_output=True,
            with_exceptions=False,
            kill_after_timeout=flext_infra.settings.Infra.git_command_timeout_seconds,
        )
        if status == flext_infra.c.Infra.GIT_REF_MISSING_EXIT_CODE:
            return branch_ref.startswith(flext_infra.c.Infra.GIT_REFS_HEADS)
        if status:
            raise _git.FlextInfraGitNative.git.GitCommandError(
                ["git", "show-ref", "--exists", branch_ref],
                status,
                stderr=stderr,
                stdout=stdout,
            )
        return False

    @classmethod
    def exact_worktree_root(
        cls,
        requested: Path,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitIdentityReport]:
        """Reject Git parent discovery and unregistered nesting under a root.

        Promoted from the Mise workspace planner (`flext-infra` `init` needed
        the identical exact-root contract): the requested path must be the
        resolved repository root itself, and — unless it is a genuine linked
        worktree or a real Git submodule — no ancestor directory may itself be
        a separate Git repository. An unregistered nested ``.git`` (a plain
        ``git init`` under an existing checkout) satisfies "requested == root"
        on its own but is never the exact worktree root callers intend.

        Returns:
            The resulting ``p.Result[p.Infra.GitIdentityReport]``.

        """
        control = cls.exact_worktree_git_dir(requested)
        if control.failure:
            return flext_infra.r[flext_infra.p.Infra.GitIdentityReport].from_failure(
                control
            )
        return cls.git_identity(flext_infra.m.Infra.GitRepoRequest(repo_root=requested))

    @classmethod
    def exact_worktree_git_dir(cls, requested: Path) -> flext_infra.p.Result[Path]:
        """Authenticate an exact checkout's control directory, not its inventory.

        HEAD and registered topology establish ownership. Mutable status, remotes
        and child inventories belong to ``git_identity``, not control storage.

        Returns:
            The authenticated Git directory, or the causal topology failure.

        """
        opened = cls._open_repo(requested)
        if opened.failure:
            return flext_infra.r[Path].from_failure(opened)
        try:
            with opened.value as repo:
                return cls._exact_worktree_control(repo, requested)
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            _git.FlextInfraGitNative.git.GitCommandNotFound,
            OSError,
            ValueError,
        ) as exc:
            return flext_infra.r[Path].fail(
                f"failed to resolve exact Git worktree control directory: {exc}",
                exception=exc,
            )

    @classmethod
    def _exact_worktree_control(
        cls, repo: _git.FlextInfraGitNative.git.Repo, requested: Path
    ) -> flext_infra.p.Result[Path]:
        """Resolve authenticated control storage on the owned open handle.

        Returns:
            The control directory after exact-root and nesting validation.

        """
        # Missing symbolic branches have no commit object. Existing refs still
        # resolve their object here so corruption retains its native failure.
        if not cls._git_head_is_unborn(repo):
            _ = repo.head.commit.hexsha
        working_tree = Path(repo.git.rev_parse("--show-toplevel")).resolve()
        if working_tree != requested:
            return flext_infra.r[Path].fail(
                "Git request is not the exact Git worktree root: "
                f"requested={requested} resolved={working_tree}",
            )
        primary = cls._git_primary_worktree_root_path(requested, repo)
        if primary.failure:
            return flext_infra.r[Path].from_failure(primary)
        git_dir = Path(repo.git_dir).resolve()
        superproject, _attached = cls._superproject_root(
            repo, primary_root=primary.value, working_tree=working_tree
        )
        if superproject is not None or git_dir != Path(repo.common_dir).resolve():
            return flext_infra.r[Path].ok(git_dir)
        parent = requested.parent
        if parent != requested:
            try:
                outer = _git.FlextInfraGitNative.git.Repo(
                    parent, search_parent_directories=True
                )
            except (
                _git.FlextInfraGitNative.git.InvalidGitRepositoryError,
                _git.FlextInfraGitNative.git.NoSuchPathError,
            ):
                return flext_infra.r[Path].ok(git_dir)
            with outer:
                outer_root = outer.git.rev_parse("--show-toplevel").strip()
                return flext_infra.r[Path].fail(
                    "Git request is nested inside another Git repository and is "
                    "not a registered submodule or linked worktree: "
                    f"requested={requested} outer={outer_root}",
                )
        return flext_infra.r[Path].ok(git_dir)

    @classmethod
    def git_is_inside_work_tree(
        cls,
        request: flext_infra.p.Infra.GitRepoRequest,
        *,
        search_parent_directories: bool = True,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.GitBoolReport]:
        """Return whether ``repo_root`` sits inside a Git work tree.

        Three-way contract mirroring ``rev-parse --is-inside-work-tree``:
        ``ok(False)`` when no repository owns the path (the expected
        non-error case), ``fail`` only on genuine probe errors.
        Disable parent discovery when testing a prospective repository root.

        Returns:
            Whether ``repo_root`` sits inside a Git work tree.

        """
        refreshed = FlextInfraUtilitiesGitRepo.refresh_binary()
        if refreshed.failure:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].from_failure(
                refreshed
            )
        resolved = request.repo_root.expanduser().resolve()
        try:
            # Why: same nested-path contract as git_open_repo.
            repo = _git.FlextInfraGitNative.git.Repo(
                resolved, search_parent_directories=search_parent_directories
            )
        except _git.FlextInfraGitNative.git.InvalidGitRepositoryError:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].ok(
                flext_infra.m.Infra.GitBoolReport(value=False)
            )
        except _git.FlextInfraGitNative.git.NoSuchPathError:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].ok(
                flext_infra.m.Infra.GitBoolReport(value=False)
            )
        except (
            _git.FlextInfraGitNative.git.GitCommandNotFound,
            OSError,
            ValueError,
        ) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                f"failed to probe Git work tree: {exc}",
                exception=exc,
            )
        # GitPython pins a `git cat-file` child per open handle: the probe owns
        # its handle, so it is released before the report leaves the boundary.
        try:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].ok(
                flext_infra.m.Infra.GitBoolReport(
                    value=_git.FlextInfraGitNative.git.Git(resolved).rev_parse(
                        "--is-inside-work-tree"
                    )
                    == "true",
                ),
            )
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            _git.FlextInfraGitNative.git.GitCommandNotFound,
            OSError,
            ValueError,
        ) as exc:
            return flext_infra.r[flext_infra.p.Infra.GitBoolReport].fail(
                f"failed to probe Git work tree: {exc}",
                exception=exc,
            )
        finally:
            repo.close()

    @classmethod
    def _redacted_remotes(
        cls, repo: _git.FlextInfraGitNative.git.Repo
    ) -> tuple[str | None, str | None]:
        """Return the redacted origin and upstream remote URLs.

        Returns:
            The resulting ``(origin, upstream)`` redacted remote URL pair.

        """
        remotes = {remote.name: remote.url for remote in repo.remotes}
        origin = remotes.get("origin")
        upstream = remotes.get("upstream")
        return (
            _git.FlextInfraUtilitiesGitRemote.redact_origin_remote(origin)
            if origin
            else None,
            _git.FlextInfraUtilitiesGitRemote.redact_origin_remote(upstream)
            if upstream
            else None,
        )

    @classmethod
    def _superproject_root(
        cls,
        repo: _git.FlextInfraGitNative.git.Repo,
        *,
        primary_root: Path,
        working_tree: Path,
    ) -> tuple[Path | None, bool]:
        """Resolve the superproject working tree, probing the primary handle.

        Git reports a superproject for the working tree it checks out as a
        gitlink. A linked worktree of a submodule repository reports none: its
        superproject comes from the primary checkout, and it is attached only
        when Git says so for the working tree itself, never because its
        directory happens to sit below the superproject.

        Returns:
            The superproject root, and whether Git attaches this working tree.

        """
        raw_super = repo.git.rev_parse(
            "--show-superproject-working-tree",
            kill_after_timeout=flext_infra.settings.Infra.git_command_timeout_seconds,
        ).strip()
        if raw_super:
            return Path(raw_super).resolve(), True
        if primary_root == working_tree:
            return None, False
        primary_repo = cls._repo(primary_root)
        try:
            raw_super = primary_repo.git.rev_parse(
                "--show-superproject-working-tree",
                kill_after_timeout=flext_infra.settings.Infra.git_command_timeout_seconds,
            ).strip()
        finally:
            # The secondary handle is only opened for this one probe; every
            # open GitPython handle pins a `git cat-file` child.
            primary_repo.close()
        return (Path(raw_super).resolve() if raw_super else None), False

    @staticmethod
    def _has_gitlink_stages(repo: _git.FlextInfraGitNative.git.Repo) -> bool:
        """Report whether the index stages any gitlink (submodule) entry.

        Returns:
            The resulting ``bool``.

        """
        staged_entries = repo.git.ls_files(
            "--stage",
            kill_after_timeout=flext_infra.settings.Infra.git_command_timeout_seconds,
        )
        return any(
            line.startswith(f"{flext_infra.c.Infra.GIT_GITLINK_MODE_TEXT} ")
            for line in staged_entries.splitlines()
        )

    @classmethod
    def _collect_identity_facts(
        cls,
        repo: _git.FlextInfraGitNative.git.Repo,
        *,
        primary_root: Path | None,
        requested_path: Path | None = None,
        include_status: bool = True,
    ) -> flext_infra.p.Infra.GitIdentityReport:
        """Collect GitPython-native identity facts into one report.

        The working-tree scan is the dominant cost of this call and only its
        dirty verdict consumers read. ``include_status=False`` skips it for the
        topology-only readers and reports no porcelain. ``primary_root=None``
        is the topology-free read: root, HEAD and dirty only.

        Returns:
            The resulting ``m.Infra.GitIdentityReport``.

        """
        head_oid = None if cls._git_head_is_unborn(repo) else repo.head.commit.hexsha
        working_tree = Path(repo.working_tree_dir or str(repo.working_dir)).resolve()
        git_dir = Path(repo.git_dir).resolve()
        common_dir = Path(repo.common_dir).resolve()
        porcelain = ""
        if include_status:
            with repo.git.custom_environment(
                GIT_OPTIONAL_LOCKS=flext_infra.c.ParserBooleanToken.ZERO
            ):
                porcelain = repo.git.status(
                    "--porcelain",
                    "--untracked-files=all",
                    kill_after_timeout=flext_infra.settings.Infra.git_command_timeout_seconds,
                )
        if primary_root is None:
            return flext_infra.m.Infra.GitIdentityReport(
                repo_root=working_tree,
                primary_root=working_tree,
                head_oid=head_oid,
                porcelain=porcelain,
                dirty=bool(porcelain.strip()),
                git_dir=git_dir,
                common_dir=common_dir,
                requested_path=requested_path,
                is_worktree=git_dir != common_dir,
            )
        branch = None if repo.head.is_detached else repo.active_branch.name
        origin_remote, upstream_remote = cls._redacted_remotes(repo)
        superproject, is_attached_submodule = cls._superproject_root(
            repo,
            primary_root=primary_root,
            working_tree=working_tree,
        )

        is_worktree = git_dir != common_dir
        # Gitlink modes live in the index, never in `status --porcelain` (which
        # emits XY status codes and paths, never file modes). Reading them from
        # the porcelain text made has_submodules unconditionally False, so a
        # real submodule superproject was never recognized as one.
        has_submodules = cls._has_gitlink_stages(repo)
        # Why: git rev-parse --show-superproject-
        # working-tree already means "this working tree is a submodule".
        # Requiring .git to be a gitfile excluded absorbed/converted submodules
        # whose .git is a real directory, so is_submodule stayed False and
        # consumers demoted them to unmanaged.
        is_submodule = superproject is not None

        return flext_infra.m.Infra.GitIdentityReport(
            repo_root=working_tree,
            primary_root=primary_root,
            head_oid=head_oid,
            porcelain=porcelain,
            dirty=bool(porcelain.strip()),
            git_dir=git_dir,
            common_dir=common_dir,
            branch=branch,
            origin_remote=origin_remote,
            upstream_remote=upstream_remote,
            is_inside_work_tree=True,
            superproject_root=superproject,
            requested_path=requested_path,
            is_worktree=is_worktree,
            is_submodule=is_submodule,
            is_attached_submodule=is_attached_submodule,
            has_submodules=has_submodules,
        )


__all__: list[str] = ["FlextInfraUtilitiesGitSemanticIdentity"]
