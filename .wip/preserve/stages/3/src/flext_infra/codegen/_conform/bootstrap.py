"""Conform service root: validated request state and toolchain policy.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import MutableMapping
from pathlib import Path
from typing import Annotated, assert_never
from warnings import deprecated

from flext_infra import FlextInfraPromoted, c, m, p, s, u


class FlextInfraCodegenConformBootstrap(s[p.Infra.CodegenResult]):
    """Root of the conform chain: request state and toolchain policy projections.

    This is the only orchestrator for Make/toolchain/source conformance.
    Rendering stays in flext-cli; Git-source TOML policy and attached detection
    are composed from their source-owned Codegen and workspace services.
    """

    state: Annotated[
        m.Infra.CodegenConformState,
        m.Field(
            description="Mutable request-local data owned by one conform invocation.",
        ),
    ] = m.Field(default_factory=m.Infra.CodegenConformState, validate_default=True)

    @staticmethod
    @deprecated(
        "compat: FlextInfraCodegenConform.link_mode -> u.Infra.link_mode; "
        "fix: call u.Infra.link_mode(repository, toolchain)"
    )
    def link_mode(
        repository: p.Infra.RepositoryRef, toolchain: p.Infra.ToolchainSpec
    ) -> str:
        """Pass through to the utility that owns the link mode.

        Returns:
            The declared link mode.

        """
        return u.Infra.link_mode(repository, toolchain)

    @staticmethod
    def _discover_script_verbs(
        repository_root: Path,
        script_dispatch: p.Infra.ScriptDispatchSpec,
    ) -> tuple[p.Infra.MakeVerbSpec, ...]:
        """Discover every verb and alias the declared command headers name.

        The promoted registry the dispatcher builds over the declared
        ``script_dispatch`` roots is the only source: a verb declared only in
        headers, or owned by another declared root, still gets its target.

        Returns:
            One verb spec per registered verb and alias, in name order.

        """
        registry = FlextInfraPromoted.discover(
            script_roots=tuple(
                repository_root / root for root in script_dispatch.roots
            ),
        )
        names = {
            name
            for verb in registry.verbs()
            for name in (verb, *registry.aliases_for(verb))
        }
        return tuple(
            m.Infra.MakeVerbSpec(name=name, description=f"Script command: {name}")
            for name in sorted(names)
        )

    def _declared_environment_imports(
        self,
        target: p.Infra.RepositoryConformTarget,
        workspace: p.Infra.WorkspaceSpec,
    ) -> tuple[tuple[str, Path], ...]:
        """Resolve diagnostic package identities from their declared projects.

        Paths stay relative to the target root so the rendered Makefile is
        environment-independent: an absolute root would embed the generating
        checkout's path and drift against CI's different workspace path.

        Returns:
            Package names and project roots relative to the target root, without
            guessing distribution names.

        Raises:
            ValueError: If the initial project declaration or a package namespace
                is unresolved.

        """
        roots: list[tuple[str, Path]] = []
        if target.repository.package:
            if (
                target.project is None
                and self.state.initial_workspace is not None
                and target.repository.name
                == self.state.initial_workspace.repository.name
                and not (target.root / c.PYPROJECT_FILENAME).exists()
            ):
                msg = f"scaffold environment has no project metadata: {target.root}"
                raise ValueError(msg)
            # The target root is the repository being conformed. At plan time a
            # scaffold's pyproject is planned, not yet on disk, so the declared
            # ProjectSpec owns the import name; reading the pyproject here failed
            # on the not-yet-materialized file. The declared name and the disk
            # resolution of a conformed repository are the same identity.
            declared_name = (
                target.project.package_name if target.project is not None else ""
            )
            roots.append(
                (declared_name or u.Infra.project_package_name(target.root), Path()),
            )
        if target.make_profile is c.Infra.MakeProfile.WORKSPACE:
            roots.extend(
                (
                    u.Infra.project_package_name(target.root / member.path),
                    member.path,
                )
                for member in workspace.subprojects
                if member.package
            )
        imports = tuple(roots)
        if any(not name for name, _root in imports):
            msg = f"declared package namespace is unresolved: {target.root}"
            raise ValueError(msg)
        return imports

    @staticmethod
    def _merge_extra_verbs(
        declared: tuple[p.Infra.MakeVerbSpec, ...],
        discovered: tuple[p.Infra.MakeVerbSpec, ...],
        canonical_names: frozenset[str],
    ) -> tuple[p.Infra.MakeVerbSpec, ...]:
        """Union declared and discovered script verbs deduplicated by name.

        Why: object-level dedup never converges because declared
        verbs carry their canonical config descriptions while discoveries carry
        ``Script command: <name>``, so every verb entered ``extra_verbs`` twice
        and the generated Makefile emitted colliding ``_builtin-<verb>``
        recipes. The declared config verb is the writable authority and wins;
        a discovery is dropped when it would shadow a canonical ``make.verbs``
        builtin, whose native ``_builtin-<verb>`` implementation is the only
        owner of that name in the generated Makefile.

        Returns:
            The resulting ``tuple[p.Infra.MakeVerbSpec, ...],``.

        Raises:
            ValueError: If config extra_verbs declares canonical verb.

        """
        merged: MutableMapping[str, p.Infra.MakeVerbSpec] = {}
        for verb in discovered:
            if verb.name in canonical_names:
                continue
            merged.setdefault(verb.name, verb)
        for verb in declared:
            if verb.name in canonical_names:
                msg = (
                    f"config extra_verbs declares canonical verb {verb.name!r}; "
                    "extra verbs must never shadow canonical make.verbs builtins"
                )
                raise ValueError(msg)
            merged[verb.name] = verb
        return tuple(merged.values())

    @classmethod
    def surface_contract(
        cls,
        surface: c.Infra.CodegenConformSurface,
        *,
        codegen: p.Infra.CodegenConfigSpec,
    ) -> p.Infra.CodegenConformSurfaceContract:
        """Resolve one admitted surface into its conformance contract.

        Args:
            surface: The declared conformance surface.
            codegen: The codegen configuration owning managed destinations.

        Returns:
            The contract owned by the declared conformance surface.

        """
        match surface:
            case c.Infra.CodegenConformSurface.ALL:
                contract = m.Infra.CodegenConformSurfaceContract(complete_governed=True)
            case (
                c.Infra.CodegenConformSurface.LAZY_INIT
                | c.Infra.CodegenConformSurface.FACADES
            ):
                contract = m.Infra.CodegenConformSurfaceContract(
                    delegates=False,
                    pyproject=False,
                    templates=False,
                    custom=False,
                )
            case c.Infra.CodegenConformSurface.PYPROJECT:
                # Metadata must bootstrap before the consumer's imports exist.
                # Complete generation owns source-derived analyzer settings.
                contract = m.Infra.CodegenConformSurfaceContract(
                    destinations=cls._pyproject_destinations(codegen),
                    delegates=False,
                    templates=False,
                    tooling=False,
                    custom=False,
                )
            case c.Infra.CodegenConformSurface.EDITOR:
                contract = m.Infra.CodegenConformSurfaceContract(
                    destinations=cls._editor_destinations(codegen),
                    delegates=False,
                    pyproject=False,
                    templates=False,
                    tooling=False,
                    custom=False,
                )
            case c.Infra.CodegenConformSurface.DEPENDENCIES:
                # Dependency changes publish the same native declaration as
                # PYPROJECT; UV owns its resolution after publication.
                contract = m.Infra.CodegenConformSurfaceContract(
                    destinations=cls._pyproject_destinations(codegen),
                    delegates=False,
                    custom=False,
                )
            case (
                c.Infra.CodegenConformSurface.MAKEFILE
                | c.Infra.CodegenConformSurface.DOCS_CONFIG
            ):
                # Bootstrap admission includes every declared artifact dependency
                # needed by the recovered Makefile's native lifecycle.
                contract = m.Infra.CodegenConformSurfaceContract(
                    destinations=(
                        codegen.templates.artifact_closure(
                            c.Infra.MAKEFILE_BOOTSTRAP_DESTINATIONS
                        )
                        if surface is c.Infra.CodegenConformSurface.MAKEFILE
                        else frozenset({
                            (
                                Path(c.Infra.DIR_DOCS) / c.Infra.DOCS_CONFIG_FILENAME
                            ).as_posix()
                        })
                    ),
                    pyproject=False,
                    custom=False,
                )
            case c.Infra.CodegenConformSurface.WORKFLOWS:
                # The commit and push hooks are the local half of the same
                # workflow contract the CI projections carry.
                contract = m.Infra.CodegenConformSurfaceContract(
                    destinations=frozenset(
                        entry.destination
                        for entry in codegen.templates.entries
                        if Path(entry.destination).is_relative_to(
                            c.Infra.GITHUB_WORKFLOWS_RELATIVE_PATH,
                        )
                        or entry.destination == c.Infra.PRE_COMMIT_CONFIG_FILENAME
                    ),
                    delegates=False,
                    pyproject=False,
                    tooling=False,
                    custom=False,
                )
            case (
                c.Infra.CodegenConformSurface.ENVRC
                | c.Infra.CodegenConformSurface.GITIGNORE
                | c.Infra.CodegenConformSurface.MISE_CONFIG
                | c.Infra.CodegenConformSurface.MARKDOWN
            ):
                # One self-owned template file each; no facades or codemods.
                contract = m.Infra.CodegenConformSurfaceContract(
                    destinations=frozenset({
                        {
                            c.Infra.CodegenConformSurface.ENVRC: c.Infra.ENVRC_FILENAME,
                            c.Infra.CodegenConformSurface.GITIGNORE: c.Infra.GITIGNORE,
                            c.Infra.CodegenConformSurface.MISE_CONFIG: (
                                c.Infra.MISE_TOML_FILENAME
                            ),
                            c.Infra.CodegenConformSurface.MARKDOWN: (
                                c.Infra.MARKDOWN_CONFIG_FILENAME
                            ),
                        }[surface]
                    }),
                    delegates=False,
                    pyproject=False,
                    custom=False,
                )
            case _:
                assert_never(surface)
        return contract

    @staticmethod
    def _editor_destinations(
        codegen: p.Infra.CodegenConfigSpec,
    ) -> frozenset[str]:
        """Select the existing owners of editor, analyzer and ignore projections.

        The qlty smells configuration is an analyzer projection like the
        pyproject tool tables, so this surface refreshes it too.

        Returns:
            The governed paths published by the editor surface.

        """
        return frozenset({
            c.PYPROJECT_FILENAME,
            c.Infra.GITIGNORE,
            (
                Path(c.Infra.QLTY_CONFIG_DIRNAME) / c.Infra.QLTY_CONFIG_FILENAME
            ).as_posix(),
            *(
                item.path.as_posix()
                for item in codegen.managed_file_specs
                if item.owner == c.Infra.CODEGEN_OWNER_VSCODE
            ),
        })

    @staticmethod
    def _pyproject_destinations(
        codegen: p.Infra.CodegenConfigSpec,
    ) -> frozenset[str]:
        """Collect the managed pyproject destinations.

        Args:
            codegen: The codegen configuration owning the root pyproject.

        Returns:
            The declared native pyproject paths as POSIX strings.

        """
        return frozenset(
            path.as_posix()
            for path in (item.path for item in codegen.managed_file_specs)
            if path == Path(c.PYPROJECT_FILENAME)
        )


__all__: list[str] = ["FlextInfraCodegenConformBootstrap"]
