"""Runtime owner election for flext-infra utilities.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from flext_infra import c, config, m, p, r, settings
from flext_infra._utilities import (
    FlextInfraUtilitiesMiseBinary,
    FlextInfraUtilitiesProcess,
    FlextInfraUtilitiesProjectRoot,
)
from flext_infra._utilities._git import (
    FlextInfraUtilitiesGitMutationScope,
    FlextInfraUtilitiesGitSemanticRefs,
    FlextInfraUtilitiesGitWorktreeRoots,
)


class FlextInfraUtilitiesRuntimeOwner(FlextInfraUtilitiesProjectRoot):
    """Elect the physical runtime owner from Git attachment and native UV scope."""

    @classmethod
    def runtime_owner_root(cls, project_root: Path) -> p.Result[Path]:
        """Resolve the common native runtime owner without suppressing failures.

        Returns:
            The elected physical root or the original discovery failure.

        """
        identity = FlextInfraUtilitiesGitSemanticRefs.git_show_toplevel(
            m.Infra.GitRepoRequest(repo_root=project_root),
        )
        if identity.failure:
            return r[Path].from_failure(identity)
        git_root = identity.value.repository_root.resolve()
        submitted = project_root.expanduser().resolve()
        project = cls.nearest_project_root(git_root, submitted) or git_root
        return cls._local_runtime_root(project, git_root)

    @classmethod
    def runtime_environment_dir(
        cls,
        project_root: Path,
        *,
        runtime_root: Path | None = None,
    ) -> Path:
        """Resolve the checkout's Python environment.

        A declared ``runtime_root`` (the generated Makefile's ``RUNTIME_ROOT``)
        owns the environment. Undeclared, the owner derives it: a subproject
        checked out inside a workspace uses the workspace environment; a
        standalone checkout or a linked Git worktree owns its own physical
        environment inside the checkout, exactly as the generated Makefile and
        ``.envrc`` resolve it. No environment is shared between checkouts.

        Returns:
            The resulting ``Path``.

        """
        if runtime_root is None:
            runtime_root = cls.runtime_owner_root(project_root).unwrap()
        return runtime_root.resolve() / c.Infra.ENVIRONMENT_DIRECTORY

    @classmethod
    def codemod_tool_resolution(cls, name: str) -> p.Result[Path]:
        """Resolve one declared tool from the invocation's own runtime owner.

        Consumer scratch directories (staged previews, which live under the
        primary checkout's Git directory for a linked worktree) never own the
        invocation's runtime tools, so the owner is the runtime environment of
        the current invocation. The runner, the cascade and the scan-cache key
        all resolve through this one owner, so the keyed binary is the run one.

        Returns:
            The absolute managed executable, never a PATH shim, or the failure.

        """
        owner_root = cls.runtime_environment_dir(
            Path.cwd(),
            runtime_root=settings.fetch_global().Infra.runtime_root,
        ).parent
        return FlextInfraUtilitiesMiseBinary.managed_mise_binary(name, owner_root)

    @classmethod
    def codemod_tool_binary(cls, name: str) -> Path:
        """Resolve one declared tool from the invocation's own runtime owner.

        Returns:
            The absolute managed executable, never a PATH shim.

        """
        return cls.codemod_tool_resolution(name).unwrap()

    @classmethod
    def _local_runtime_root(cls, project_root: Path, git_root: Path) -> p.Result[Path]:
        """Elect the physical runtime from Git attachment and native UV scope.

        Returns:
            The declared runtime owner or the original discovery failure.

        """
        runtime = FlextInfraUtilitiesGitWorktreeRoots.git_repository_root(
            m.Infra.GitRepoRequest(repo_root=project_root)
        )
        if runtime.failure:
            return r[Path].from_failure(runtime)
        attached = runtime.value.repository_root.resolve()
        if attached != git_root and (attached / c.PYPROJECT_FILENAME).is_file():
            declarations = (
                FlextInfraUtilitiesGitWorktreeRoots.git_submodule_declarations(attached)
            )
            if declarations.failure:
                return r[Path].from_failure(declarations)
            if not any(
                (attached / member.path).resolve() == git_root
                for member in declarations.value
            ):
                return r[Path].fail(
                    f"attached runtime has no original member declaration: {git_root}"
                )
            return r[Path].ok(attached)
        scope = cls._native_resolution_scope(project_root, git_root)
        if scope.failure:
            return r[Path].from_failure(scope)
        return (
            cls._native_resolution_owner(project_root, scope.value)
            if scope.value != project_root
            else r[Path].ok(project_root)
        )

    @classmethod
    def _native_resolution_scope(
        cls, project_root: Path, git_root: Path
    ) -> p.Result[Path]:
        """Authenticate a Python ancestor before requiring its native reader.

        Returns:
            The native discovery scope or the original ownership failure.

        """
        enclosing = next(
            (
                parent
                for parent in project_root.parents
                if (project_root == git_root or parent.is_relative_to(git_root))
                and (parent / c.PYPROJECT_FILENAME).is_file()
            ),
            None,
        )
        if enclosing is None:
            return r[Path].ok(project_root)
        return cls._enclosing_git_scope(project_root, enclosing)

    @staticmethod
    def _enclosing_git_scope(project_root: Path, enclosing: Path) -> p.Result[Path]:
        """Reconcile an enclosing manifest with its authenticated Git ownership.

        Returns:
            The containing Git scope or the original ownership failure.

        """
        result_type = r[Path]
        ownership = FlextInfraUtilitiesGitMutationScope.git_mutation_scope(
            m.Infra.GitRepoRequest(repo_root=enclosing),
        )
        if ownership.failure:
            return result_type.from_failure(ownership)
        if ownership.value.git_dir is None:
            return result_type.ok(project_root)
        identity = FlextInfraUtilitiesGitSemanticRefs.git_show_toplevel(
            m.Infra.GitRepoRequest(repo_root=enclosing),
        )
        if identity.failure:
            return result_type.from_failure(identity)
        scope = identity.value.repository_root.resolve()
        if not project_root.is_relative_to(scope):
            return result_type.fail(
                "native association is outside its containing Git repository",
            )
        return result_type.ok(
            scope if (scope / c.PYPROJECT_FILENAME).is_file() else enclosing,
        )

    @staticmethod
    def _native_resolution_owner(
        project_root: Path, reader_root: Path
    ) -> p.Result[Path]:
        """Let project-declared UV resolve membership and native exclusions.

        The enclosing Git scope bounds the native answer before it owns any
        runtime. The project's nearest manifest supplies the reader, including
        workspace members whose only manifest belongs to the root.

        Returns:
            The authenticated native owner or the original discovery failure.

        """
        result_type = r[Path]
        identity = FlextInfraUtilitiesGitSemanticRefs.git_show_toplevel(
            m.Infra.GitRepoRequest(repo_root=reader_root),
        )
        if identity.failure:
            return result_type.from_failure(identity)
        git_root = identity.value.repository_root.resolve()
        binary = FlextInfraUtilitiesMiseBinary.managed_mise_binary(
            c.Infra.UV, project_root
        )
        if binary.failure:
            return result_type.from_failure(binary)
        discovered = FlextInfraUtilitiesProcess.native_probe(
            (str(binary.value), "workspace", "dir", "--project", str(project_root)),
            m.Cli.RunRequest(
                check=False,
                cwd=project_root,
                timeout=c.Infra.TIMEOUT_SHORT,
                env={"MISE_AUTO_INSTALL": c.ParserBooleanToken.ZERO},
                remove_env_keys=config.Infra.codegen.make.native_environment_unset,
            ),
        )
        if discovered.failure:
            return result_type.from_failure(discovered)
        owner = Path(discovered.value.stdout.strip())
        if (
            not owner.is_absolute()
            or not owner.is_dir()
            or not owner.resolve().is_relative_to(git_root)
            or not project_root.is_relative_to(owner.resolve())
        ):
            return result_type.fail(
                f"native UV workspace owner leaves the project's Git boundary: {owner}",
            )
        return result_type.ok(owner.resolve())


__all__: list[str] = ["FlextInfraUtilitiesRuntimeOwner"]
