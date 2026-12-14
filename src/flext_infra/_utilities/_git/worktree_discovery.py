"""Canonical Git responsibility mixin for ``u.Infra``.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import MutableSequence, Sequence
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import urlparse

import flext_infra
from flext_infra import _constants, _utilities
from flext_infra._utilities import _git
from flext_infra._utilities._git import FlextInfraUtilitiesGitRepo

if TYPE_CHECKING:
    from flext_infra import p


class FlextInfraUtilitiesGitWorktreeDiscovery(FlextInfraUtilitiesGitRepo):
    """Own worktree discovery operations."""

    @staticmethod
    def git_remote_identity(url: str) -> str:
        """Normalize remotes to owner/repo identity across HTTPS, SSH, and aliases.

        CI deploy-key init rewrites private member ``origin`` to an SSH URL that
        may use a Host alias (for example ``git@charts-github:org/repo.git``)
        while the workspace manifest and ``.gitmodules`` keep HTTPS on
        ``github.com``. Compare the repository path only so gen does not
        false-fail after a successful private checkout.

        Returns:
            The resulting ``str``.

        """
        value = url.strip()
        remote_path = ""
        if value.startswith("git@"):
            host_path = value.removeprefix("git@")
            if ":" in host_path:
                _host, remote_path = host_path.split(":", 1)
        else:
            parsed = urlparse(value)
            if parsed.scheme in {"http", "https", "ssh"} and parsed.netloc:
                remote_path = parsed.path.lstrip("/")
            else:
                remote_path = value
        remote_path = remote_path.rstrip("/").removesuffix(
            _constants.FlextInfraConstantsCodegenProject.GIT_URL_SUFFIX
        )
        parts = [part for part in remote_path.split("/") if part]
        match parts:
            case [*_, owner, repo]:
                return f"{owner}/{repo}".lower()
            case _:
                return remote_path.lower()

    @classmethod
    def git_submodule_paths(cls, repository_root: Path) -> p.Result[Sequence[Path]]:
        """Resolve every initialized recursive submodule path.

        The index gitlinks (mode ``160000``) are read with one ``ls-files``
        per visited repository and mapped through ``.gitmodules`` exactly as
        ``git submodule status`` maps them: an unmapped gitlink fails. A path
        is reported when its checkout carries ``.git`` (initialized); Git
        descends only into initialized, unconflicted submodules that declare
        their own ``.gitmodules``. ``git submodule status --recursive`` spawned
        a helper, ``git status`` and ``git describe`` per member only to print
        paths, which cost 85 processes on the FLEXT superproject.

        Returns:
            The resulting ``p.Result[Sequence[Path]]``.

        """
        paths: MutableSequence[Path] = []
        pending: MutableSequence[Path] = [Path()]
        while pending:
            prefix = pending.pop()
            gitlinks = cls._initialized_gitlinks(repository_root / prefix)
            if gitlinks.failure:
                return flext_infra.r[Sequence[Path]].from_failure(gitlinks)
            for relative_path, conflicted in gitlinks.value:
                checkout = repository_root / prefix / relative_path
                paths.append(prefix / relative_path)
                if (
                    not conflicted
                    and (checkout / flext_infra.c.Infra.GITMODULES).is_file()
                ):
                    pending.append(prefix / relative_path)
        return flext_infra.r[Sequence[Path]].ok(
            tuple(
                sorted(
                    paths, key=(_utilities.FlextInfraUtilitiesBase).path_depth_then_text
                )
            ),
        )

    @classmethod
    def _initialized_gitlinks(
        cls,
        repository: Path,
    ) -> p.Result[Sequence[tuple[Path, bool]]]:
        """Read one repository's initialized gitlinks and their conflict flag.

        Returns:
            Each initialized gitlink path with whether its index entry is
            conflicted, in index order.

        """
        result = flext_infra.r[Sequence[tuple[Path, bool]]]
        try:
            repo = cls._repo(repository)
            staged = repo.git.ls_files("--stage", "-z")
        except _git.FlextInfraGitNative.git.GitCommandError as exc:
            return result.fail(str(exc), exception=exc)
        except (OSError, ValueError) as exc:
            return result.fail(
                f"failed to discover Git submodules: {exc}",
                exception=exc,
            )
        gitlinks: dict[str, bool] = {}
        for record in filter(None, staged.split("\0")):
            meta, _, path_text = record.partition("\t")
            mode, _oid, stage = meta.split()
            if mode == flext_infra.c.Infra.GIT_GITLINK_MODE_TEXT:
                gitlinks[path_text] = gitlinks.get(path_text, False) or (
                    int(stage) != flext_infra.c.Infra.GIT_STAGE_NORMAL
                )
        if not gitlinks:
            return result.ok(())
        listing = ""
        if (repository / flext_infra.c.Infra.GITMODULES).is_file():
            try:
                listing = repo.git.config(
                    "--file",
                    str(repository / flext_infra.c.Infra.GITMODULES),
                    "--null",
                    "--get-regexp",
                    r"^submodule\..*\.path$",
                    with_exceptions=False,
                )
            except (_git.FlextInfraGitNative.git.GitCommandError, OSError) as exc:
                return result.fail(str(exc), exception=exc)
        mapped = {
            entry.partition("\n")[2].strip() for entry in listing.split("\0") if entry
        }
        unmapped = next((path for path in gitlinks if path not in mapped), None)
        if unmapped is not None:
            return result.fail(
                f"no submodule mapping found in .gitmodules for path "
                f"'{unmapped}' in {repository}",
            )
        return result.ok(
            tuple(
                (Path(path), conflicted)
                for path, conflicted in gitlinks.items()
                if (repository / path / flext_infra.c.Infra.GIT_DIR).exists()
            ),
        )


__all__: list[str] = ["FlextInfraUtilitiesGitWorktreeDiscovery"]
