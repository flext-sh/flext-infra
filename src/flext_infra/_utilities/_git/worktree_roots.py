"""Canonical Git responsibility mixin for ``u.Infra``.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping, MutableMapping
from pathlib import Path
from tempfile import TemporaryFile
from typing import TYPE_CHECKING

from flext_cli import u

import flext_infra
from flext_infra import c, p
from flext_infra._utilities import _git
from flext_infra._utilities._git import FlextInfraUtilitiesGitRepo

if TYPE_CHECKING:
    from collections.abc import Sequence


class FlextInfraUtilitiesGitWorktreeRoots(FlextInfraUtilitiesGitRepo):
    """Own worktree roots and the superproject's ``.gitmodules`` declarations."""

    @classmethod
    def git_repository_root(
        cls,
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[p.Infra.GitRootReport]:
        """Resolve the superproject root or the repository's own top level.

        Returns:
            The resulting ``p.Result[p.Infra.GitRootReport]``.

        """
        root = cls._git_repository_root_path(request.repo_root)
        if root.failure:
            return flext_infra.r[p.Infra.GitRootReport].from_failure(root)
        return flext_infra.r[p.Infra.GitRootReport].ok(
            flext_infra.m.Infra.GitRootReport(repository_root=root.value),
        )

    @classmethod
    def git_primary_worktree_root(
        cls,
        request: p.Infra.GitRepoRequest,
    ) -> p.Result[p.Infra.GitPrimaryRootReport]:
        """Resolve the primary worktree from Git's canonical storage topology.

        Returns:
            The resulting ``p.Result[p.Infra.GitPrimaryRootReport]``.

        """
        opened = cls._open_repo(request.repo_root)
        if opened.failure:
            return flext_infra.r[p.Infra.GitPrimaryRootReport].from_failure(opened)
        with opened.value as repo:
            primary = cls._git_primary_worktree_root_path(request.repo_root, repo)
        if primary.failure:
            return flext_infra.r[p.Infra.GitPrimaryRootReport].from_failure(primary)
        return flext_infra.r[p.Infra.GitPrimaryRootReport].ok(
            flext_infra.m.Infra.GitPrimaryRootReport(primary_root=primary.value),
        )

    @classmethod
    def _git_repository_root_path(cls, repository_path: Path) -> p.Result[Path]:
        """Private Path-based workspace/superproject resolver.

        ``rev-parse --show-superproject-working-tree`` exits 0 and prints
        nothing when the checkout is not a submodule; that empty answer selects
        the checkout's own top level. Every Git failure is a failure.

        Returns:
            The resulting ``p.Result[Path]``.

        """
        opened = cls._open_repo(repository_path)
        if opened.failure:
            return flext_infra.r[Path].from_failure(opened)
        repo = opened.value
        try:
            superproject = repo.git.rev_parse(
                "--show-superproject-working-tree",
            ).strip()
            root = superproject or repo.git.rev_parse("--show-toplevel").strip()
        except (
            _git.FlextInfraGitNative.git.GitCommandError,
            OSError,
            ValueError,
        ) as exc:
            return flext_infra.r[Path].fail(
                f"failed to resolve repository root: {exc}",
                exception=exc,
            )
        return flext_infra.r[Path].ok(Path(root).resolve())

    @classmethod
    def git_submodule_declarations(
        cls,
        repository_root: Path,
        *,
        source_project: p.Infra.RopeProject | None = None,
    ) -> p.Result[tuple[p.Infra.GitSubmoduleDeclaration, ...]]:
        """Parse the repository's ``.gitmodules`` through ``git config -f``.

        Git itself reads the file, so its syntax is Git's. A missing file is
        a standalone repository (no members). A non-regular file, a malformed
        file, a repeated key, a section without a path, and an absolute,
        empty, escaping or duplicated path fail closed.

        Returns:
            Every declared submodule in declaration order.

        """
        result = flext_infra.r[tuple[p.Infra.GitSubmoduleDeclaration, ...]]
        sections = cls._gitmodules_sections(
            repository_root, source_project=source_project
        )
        if sections.failure:
            return result.from_failure(sections)
        declarations: list[p.Infra.GitSubmoduleDeclaration] = []
        for section, values in sections.value.items():
            raw_path = values.get(c.Infra.GITMODULE_PATH_KEY, "")
            relative = Path(raw_path)
            invalid_path = (
                relative.is_absolute() or not relative.parts or ".." in relative.parts
            )
            if invalid_path or any(item.path == relative for item in declarations):
                return result.fail(
                    f"invalid Git submodule path in {section}: {raw_path!r}"
                    if invalid_path
                    else f"duplicate Git submodule path: {raw_path}",
                )
            flag = values.get(c.Infra.GITMODULE_MANAGED_KEY)
            managed: bool | None = None
            if flag is not None:
                try:
                    normalized = cls._gitmodules_config(
                        repository_root,
                        (
                            "--type=bool",
                            "--get",
                            f"{section}.{c.Infra.GITMODULE_MANAGED_KEY}",
                        ),
                        source_project=source_project,
                    ).strip()
                except (_git.FlextInfraGitNative.git.GitCommandError, OSError) as exc:
                    return result.fail(
                        f"invalid Git submodule management declaration: {exc}",
                        exception=exc,
                    )
                if normalized not in {
                    c.ParserBooleanToken.TRUE,
                    c.ParserBooleanToken.FALSE,
                }:
                    error = ValueError(
                        "Git returned a noncanonical management boolean",
                    )
                    return result.fail(str(error), exception=error)
                managed = normalized == c.ParserBooleanToken.TRUE
            raw_layer = values.get(c.Infra.GITMODULE_LAYER_KEY)
            layer: c.Infra.MemberArchitectureLayer | None = None
            if raw_layer is not None:
                try:
                    layer = c.Infra.MemberArchitectureLayer(raw_layer)
                except ValueError:
                    return result.fail(
                        f"invalid Git submodule layer declaration in {section}: "
                        f"{raw_layer!r}",
                    )
            declarations.append(
                flext_infra.m.Infra.GitSubmoduleDeclaration(
                    path=relative,
                    url=values.get(c.Infra.GITMODULE_URL_KEY, ""),
                    branch=values.get(c.Infra.GITMODULE_BRANCH_KEY, ""),
                    managed=managed,
                    layer=layer,
                ),
            )
        return result.ok(tuple(declarations))

    @classmethod
    def _gitmodules_sections(
        cls,
        repository_root: Path,
        *,
        source_project: p.Infra.RopeProject | None = None,
    ) -> p.Result[Mapping[str, Mapping[str, str]]]:
        """Group every ``submodule.*`` key Git reads from ``.gitmodules``.

        Returns:
            Section name to its keys; empty when the file is absent.

        """
        result = flext_infra.r[Mapping[str, Mapping[str, str]]]
        gitmodules = repository_root / c.Infra.GITMODULES
        if not (
            gitmodules.exists()
            if source_project is None
            else source_project.source_query(gitmodules, "exists")
        ):
            return result.ok({})
        if not (
            gitmodules.is_file()
            if source_project is None
            else source_project.source_query(gitmodules, "isfile")
        ):
            return result.fail(
                f"Git submodule manifest is not a regular file: {gitmodules}",
            )
        try:
            listing = cls._gitmodules_config(
                repository_root,
                ("--null", "--list"),
                source_project=source_project,
            )
        except (_git.FlextInfraGitNative.git.GitCommandError, OSError) as exc:
            return result.fail(
                f"failed to read Git submodule declarations: {exc}",
                exception=exc,
            )
        sections: MutableMapping[str, MutableMapping[str, str]] = {}
        for entry in filter(None, listing.split("\0")):
            key, _, value = entry.partition("\n")
            section, _, variable = key.rpartition(".")
            if not section.startswith(c.Infra.GITMODULE_SECTION_PREFIX):
                continue
            values = sections.setdefault(section, {})
            if variable in values:
                return result.fail(f"Git submodule key is declared twice: {key}")
            values[variable] = value.strip()
        return result.ok(sections)

    @staticmethod
    def _gitmodules_config(
        repository_root: Path,
        arguments: Sequence[str],
        *,
        source_project: p.Infra.RopeProject | None = None,
    ) -> str:
        """Keep Git's parser while feeding the authenticated original descriptor.

        Returns:
            Git's parsed output for the requested ``.gitmodules`` arguments.

        """
        if source_project is None:
            return u.type_adapter(str).validate_python(
                _git.FlextInfraGitNative.git.Git(repository_root).config(
                    "--file",
                    str(repository_root / c.Infra.GITMODULES),
                    *arguments,
                ),
                strict=True,
            )
        content = source_project.source_text(repository_root / c.Infra.GITMODULES)
        with TemporaryFile() as source:
            source.write(content.encode(c.DEFAULT_ENCODING))
            source.seek(0)
            return u.type_adapter(str).validate_python(
                _git.FlextInfraGitNative.git.Git(repository_root).config(
                    "--file", "-", *arguments, istream=source
                ),
                strict=True,
            )

    @classmethod
    def git_submodule_declaration(
        cls,
        request: p.Infra.GitSubmoduleContractRequest,
    ) -> p.Result[p.Infra.GitSubmoduleDeclaration]:
        """Return the one declaration of a path that carries URL and branch.

        After native path election, reuse the declaration owner's contract
        validation without enumerating the repository a second time.

        Returns:
            The declaration; a missing path, URL or branch fails closed.

        """
        result = flext_infra.r[p.Infra.GitSubmoduleDeclaration]
        declared = cls.git_submodule_declarations(request.repo_root)
        if declared.failure:
            return result.from_failure(declared)
        declaration = next(
            (
                item
                for item in declared.value
                if item.path.as_posix() == request.member_path
            ),
            None,
        )
        if declaration is None:
            return result.fail(
                f"Git submodule path must be declared exactly once: "
                f"{request.member_path}",
            )
        return cls.git_require_submodule_contract(declaration)

    @staticmethod
    def git_require_submodule_contract(
        declaration: p.Infra.GitSubmoduleDeclaration,
    ) -> p.Result[p.Infra.GitSubmoduleDeclaration]:
        """Require URL and branch on an already elected native declaration.

        Returns:
            The same declaration, or its original missing URL or branch failure.

        """
        result = flext_infra.r[p.Infra.GitSubmoduleDeclaration]
        if not declaration.url:
            return result.fail(
                f"Git submodule URL is missing: {declaration.path.as_posix()}",
            )
        if not declaration.branch:
            return result.fail(
                f"Git submodule branch is missing: {declaration.path.as_posix()}",
            )
        return result.ok(declaration)


__all__: list[str] = ["FlextInfraUtilitiesGitWorktreeRoots"]
