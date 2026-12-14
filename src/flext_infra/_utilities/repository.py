"""Detected repository identity and integration-branch resolution utilities.

flext-infra ships no provider registry: every repository's provider identity
is detected from that repository's own declarations (its workspace manifest,
its live Git origin, and its declared dependency sources), and every branch
is detected from live Git or declared explicitly by a caller.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import re
from collections.abc import Mapping, MutableMapping, Sequence
from pathlib import Path

from flext_cli import u
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

import flext_infra
from flext_infra import _utilities, t
from flext_infra._utilities import _git, _pyproject
from flext_infra._utilities._git import FlextInfraUtilitiesGitRequirementSource


class FlextInfraUtilitiesRepository(FlextInfraUtilitiesGitRequirementSource):
    """Resolve detected identity and branch policy for one governed repository."""

    @staticmethod
    def invocation_runtime_root(project_root: Path) -> flext_infra.p.Result[Path]:
        """Elect the runtime of one invocation: declared, else the checkout's owner.

        The generated Makefile declares ``RUNTIME_ROOT``; undeclared, the
        checkout's native runtime owner is derived from Git.

        Returns:
            The declared or derived runtime root, or the discovery failure.

        """
        declared = flext_infra.settings.fetch_global().Infra.runtime_root
        if declared is not None:
            return flext_infra.r[Path].ok(declared)
        return (_utilities.FlextInfraUtilitiesProjectDiscovery).runtime_owner_root(
            project_root
        )

    @classmethod
    def rewrite_git_requirement_reference(
        cls,
        requirement: str,
        migration: flext_infra.p.Infra.GitSourceReferenceMigration,
    ) -> flext_infra.p.Result[str]:
        """Replace a selected explicit Git ref without changing requirement semantics.

        Returns:
            The resulting ``p.Result[str]``.

        """
        parsed = Requirement(requirement)
        if parsed.url is None or not parsed.url.startswith(
            flext_infra.c.Infra.GIT_URL_SCHEME_PREFIX
        ):
            return flext_infra.r[str].ok(requirement)
        source, fragment_separator, fragment = parsed.url.partition("#")
        remote, reference_separator, reference = source.rpartition("@")
        if not reference_separator or reference != migration.source_ref:
            return flext_infra.r[str].ok(requirement)
        declared = cls.declared_git_source(requirement)
        if declared.failure:
            return flext_infra.r[str].from_failure(declared)
        if not declared.value[0].startswith(migration.url_prefix):
            return flext_infra.r[str].ok(requirement)
        replacement = f"{remote}@{migration.target_ref}"
        if fragment_separator:
            replacement = f"{replacement}#{fragment}"
        return flext_infra.r[str].ok(requirement.replace(parsed.url, replacement, 1))

    @staticmethod
    def _dependency_requirement_arrays(
        payload: t.MutableJsonMapping,
    ) -> list[t.JsonValue]:
        """Collect every dependency array of the native project tables.

        Args:
            payload: Mutable parsed pyproject mapping.

        Returns:
            Every raw dependency array of project dependencies, optional
            dependencies, dependency groups and UV override and constraint
            tables.

        """
        project = u.Cli.toml_mapping_path(payload, (flext_infra.c.Infra.PROJECT,))
        if project is not None:
            requirements: list[t.JsonValue] = [
                project.get(flext_infra.c.Infra.DEPENDENCIES)
            ]
            optional = u.Cli.toml_mapping_path(project, ("optional-dependencies",))
            if optional is not None:
                requirements.extend(optional.values())
        else:
            requirements = []
        groups = u.Cli.toml_mapping_path(payload, ("dependency-groups",))
        if groups is not None:
            requirements.extend(groups.values())
        uv = u.Cli.toml_mapping_path(payload, ("tool", "uv"))
        if uv is not None:
            requirements.extend(
                uv.get(key)
                for key in ("override-dependencies", "constraint-dependencies")
            )
        return requirements

    @classmethod
    def _rewritten_requirement_arrays(
        cls,
        requirements: Sequence[t.JsonValue],
        migration: flext_infra.p.Infra.GitSourceReferenceMigration,
    ) -> flext_infra.p.Result[Sequence[str]]:
        """Rewrite every selected Git reference inside the dependency arrays.

        Args:
            requirements: Raw dependency arrays collected from the payload.
            migration: Source-reference migration to apply.

        Returns:
            The change notes of every rewritten requirement, or the first
            rewrite failure.

        """
        changes: list[str] = []
        for entries in requirements:
            if not isinstance(entries, list):
                continue
            for index, original in enumerate(entries):
                if not isinstance(original, str):
                    continue
                rewritten = cls.rewrite_git_requirement_reference(original, migration)
                if rewritten.failure:
                    return flext_infra.r[Sequence[str]].from_failure(rewritten)
                if rewritten.value != original:
                    entries[index] = rewritten.value
                    changes.append(
                        f"Git reference {migration.source_ref} -> "
                        f"{migration.target_ref}: {Requirement(original).name}"
                    )
        return flext_infra.r[Sequence[str]].ok(tuple(changes))

    @staticmethod
    def _git_source_tables(
        payload: t.MutableJsonMapping,
    ) -> list[t.MutableJsonMapping]:
        """Collect the native UV and Poetry Git source tables.

        Args:
            payload: Mutable parsed pyproject mapping.

        Returns:
            Every mutable source table that may carry Git source entries.

        """
        tables: list[t.MutableJsonMapping] = []
        uv_sources = u.Cli.toml_mapping_path(payload, ("tool", "uv", "sources"))
        if uv_sources is not None:
            tables.append(uv_sources)
        poetry = u.Cli.toml_mapping_path(payload, ("tool", "poetry"))
        if poetry is not None:
            dependencies = u.Cli.toml_mapping_path(
                poetry, (flext_infra.c.Infra.DEPENDENCIES,)
            )
            if dependencies is not None:
                tables.append(dependencies)
            poetry_groups = u.Cli.toml_mapping_path(poetry, ("group",))
            if poetry_groups is not None:
                for group in poetry_groups.values():
                    if isinstance(group, MutableMapping):
                        dependencies = u.Cli.toml_mapping_path(
                            group, (flext_infra.c.Infra.DEPENDENCIES,)
                        )
                        if dependencies is not None:
                            tables.append(dependencies)
        return tables

    @classmethod
    def _rewritten_git_source_tables(
        cls,
        tables: Sequence[t.MutableJsonMapping],
        migration: flext_infra.p.Infra.GitSourceReferenceMigration,
    ) -> flext_infra.p.Result[Sequence[str]]:
        """Rewrite every selected Git reference inside the native source tables.

        Args:
            tables: Mutable source tables collected from the payload.
            migration: Source-reference migration to apply.

        Returns:
            The change notes of every rewritten table entry, or the first
            rewrite failure.

        """
        changes: list[str] = []
        for table in tables:
            for name, value in table.items():
                for entry in value if isinstance(value, list) else (value,):
                    if not isinstance(entry, MutableMapping):
                        continue
                    rewritten = cls._rewrite_git_source_table(name, entry, migration)
                    if rewritten.failure:
                        return flext_infra.r[Sequence[str]].from_failure(rewritten)
                    changes.extend(rewritten.value)
        return flext_infra.r[Sequence[str]].ok(tuple(changes))

    @classmethod
    def rewrite_git_source_references(
        cls,
        payload: t.MutableJsonMapping,
        migration: flext_infra.p.Infra.GitSourceReferenceMigration,
    ) -> flext_infra.p.Result[Sequence[str]]:
        """Migrate only dependency arrays and native UV/Poetry Git source tables.

        Returns:
            The resulting ``p.Result[Sequence[str]]``.

        """
        rewritten_requirements = cls._rewritten_requirement_arrays(
            cls._dependency_requirement_arrays(payload),
            migration,
        )
        if rewritten_requirements.failure:
            return flext_infra.r[Sequence[str]].from_failure(rewritten_requirements)
        rewritten_tables = cls._rewritten_git_source_tables(
            cls._git_source_tables(payload),
            migration,
        )
        if rewritten_tables.failure:
            return flext_infra.r[Sequence[str]].from_failure(rewritten_tables)
        return flext_infra.r[Sequence[str]].ok(
            (*rewritten_requirements.value, *rewritten_tables.value),
        )

    @classmethod
    def _rewrite_git_source_table(
        cls,
        name: str,
        source: t.MutableJsonMapping,
        migration: flext_infra.p.Infra.GitSourceReferenceMigration,
    ) -> flext_infra.p.Result[Sequence[str]]:
        """Retain a native source table's selector type and all other fields.

        Returns:
            The resulting ``p.Result[Sequence[str]]``.

        """
        remote = source.get("git")
        if not isinstance(remote, str):
            return flext_infra.r[Sequence[str]].ok(())
        references = [key for key in ("branch", "rev", "tag") if key in source]
        if not any(source[key] == migration.source_ref for key in references):
            return flext_infra.r[Sequence[str]].ok(())
        if len(references) != 1:
            return flext_infra.r[Sequence[str]].fail(
                f"ambiguous explicit Git reference for {name}"
            )
        reference_key = references[0]
        declared = cls.declared_git_source(
            f"{name} @ {(flext_infra.c.Infra).GIT_URL_SCHEME_PREFIX}{remote}@{
                migration.source_ref
            }",
        )
        if declared.failure:
            return flext_infra.r[Sequence[str]].from_failure(declared)
        if not declared.value[0].startswith(migration.url_prefix):
            return flext_infra.r[Sequence[str]].ok(())
        source[reference_key] = migration.target_ref
        return flext_infra.r[Sequence[str]].ok((
            (
                f"Git {reference_key} {migration.source_ref} -> "
                f"{migration.target_ref}: "
                f"{name}"
            ),
        ))

    @classmethod
    def configured_repository_ref(
        cls,
        *,
        codegen: flext_infra.p.Infra.CodegenConfigSpec,
        repository_root: Path,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.RepositoryRef]:
        """Detect one reference for the infrastructure distribution.

        The URL is detected — never looked up in a catalog — from the first
        declaration the checkout carries: its own project identity (the
        checkout is the infrastructure repository, so its live Git origin
        speaks), a declared direct Git dependency source for the distribution,
        or its workspace manifest ``repository``/``members`` declaration. A
        checkout that declares none fails loudly.

        Returns:
            The resulting ``p.Result[p.Infra.RepositoryRef]``.

        """
        source = codegen.infra_repository
        distribution = source.distribution
        line = cls.flext_integration_line(
            codegen=codegen,
            repository_root=repository_root,
        )
        if line.failure:
            return flext_infra.r[flext_infra.p.Infra.RepositoryRef].from_failure(line)
        return flext_infra.r[flext_infra.p.Infra.RepositoryRef].ok(
            flext_infra.m.Infra.RepositoryRef(
                name=distribution,
                distribution=distribution,
                url=f"{line.value.base_url}/{distribution}.git",
                path=Path(distribution),
                role=flext_infra.c.Infra.MakeProfile.STANDALONE,
                provider=source.provider,
                kind=source.kind,
                codegen=flext_infra.c.Infra.CodegenKind.CONFORM,
                package=True,
                editable=True,
                read_only=False,
            ),
        )

    @classmethod
    def flext_integration_line(
        cls,
        *,
        codegen: flext_infra.p.Infra.CodegenConfigSpec,
        repository_root: Path,
        bootstrap_source: flext_infra.p.Infra.CodegenBootstrapSource | None = None,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.WorkspaceIntegrationSpec]:
        """Detect the FLEXT line (provider base URL and branch) a checkout consumes.

        The line is a fact of the exact infrastructure dependency, never of
        another distribution's ref or the consumer's own identity. Family
        distributions share a provider but may declare different refs.
        It is detected, never cataloged, from the
        first declaration the checkout carries — the infrastructure checkout's
        own origin and integration branch, a declared direct Git source for
        the distribution (URL and ref), or the owning workspace manifest's
        member entry on that workspace's integration branch. Two declared
        sources that disagree, or none at all, fail loudly.

        A fully explicit caller declaration (``declared`` carrying both
        organization and base URL) outranks detection: ``codegen new`` has no
        checkout to detect from — the caller declares the provider and
        integration branch up front, and that declaration is the line. A
        provider key plus branch alone is NOT a line (a consumer's own
        provider identity never fabricates one) and detection still runs.

        Returns:
            The resulting ``p.Result[p.Infra.WorkspaceIntegrationSpec]``.

        """
        source = codegen.infra_repository
        distribution = source.distribution
        policy_branch = codegen.branch_policy.integration_branch
        if bootstrap_source is not None:
            if (repository_root / flext_infra.c.PYPROJECT_FILENAME).exists():
                return flext_infra.r[flext_infra.p.Infra.WorkspaceIntegrationSpec].fail(
                    "bootstrap provenance cannot replace existing project sources",
                )
            canonical = cls._canonical_https_url(bootstrap_source.url)
            if canonical.failure:
                return flext_infra.r[
                    flext_infra.p.Infra.WorkspaceIntegrationSpec
                ].from_failure(canonical)
            detected = flext_infra.r[tuple[str, str]].ok((
                canonical.value,
                bootstrap_source.ref,
            ))
        else:
            detected = cls._detected_infra_source(
                repository_root=repository_root,
                distribution=distribution,
                policy_branch=policy_branch,
            )
        if detected.failure:
            return flext_infra.r[
                flext_infra.p.Infra.WorkspaceIntegrationSpec
            ].from_failure(detected)
        url, ref = detected.value
        # The detected source arrives in either canonical form (with or
        # without the .git suffix — GitHub checkouts omit it); normalize
        # before comparing so URL spelling never fails the line detection.
        normalized_url = url.removesuffix(flext_infra.c.GIT_DIR_NAME)
        suffix = f"/{distribution}"
        if not normalized_url.endswith(suffix):
            return flext_infra.r[flext_infra.p.Infra.WorkspaceIntegrationSpec].fail(
                f"infrastructure source must be the {distribution} repository: {url}",
            )
        organization, separator, _ = (
            _git.FlextInfraUtilitiesGitWorktreeDiscovery.git_remote_identity(
                url,
            ).partition("/")
        )
        if not separator:
            return flext_infra.r[flext_infra.p.Infra.WorkspaceIntegrationSpec].fail(
                f"infrastructure source must name an owner and repository: {url}",
            )
        return flext_infra.r[flext_infra.p.Infra.WorkspaceIntegrationSpec].ok(
            flext_infra.m.Infra.WorkspaceIntegrationSpec(
                provider=source.provider,
                branch=ref,
                organization=organization,
                base_url=normalized_url.removesuffix(suffix),
            ),
        )

    @classmethod
    def flext_integration_line_for_checkout(
        cls,
        *,
        codegen: flext_infra.p.Infra.CodegenConfigSpec,
        repository_root: Path,
        workspace: flext_infra.p.Infra.WorkspaceSpec,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.WorkspaceIntegrationSpec]:
        """Resolve the FLEXT line for one workspace checkout.

        The single owner of the bootstrap provenance decision every line
        consumer shares: a declared ``flext_source`` applies only while the
        checkout has no project file of its own (there would be nothing to
        bootstrap); an existing project file means the line is detected from
        the checkout itself.

        Returns:
            The resulting ``p.Result[p.Infra.WorkspaceIntegrationSpec]``.

        """
        return cls.flext_integration_line(
            codegen=codegen,
            repository_root=repository_root,
            bootstrap_source=(
                workspace.flext_source
                if not (repository_root / flext_infra.c.PYPROJECT_FILENAME).exists()
                else None
            ),
        )

    @classmethod
    def _manifest_infra_source(
        cls,
        *,
        repository_root: Path,
        distribution: str,
        policy_branch: str,
    ) -> flext_infra.p.Result[tuple[str, str]] | None:
        """Resolve the manifest-declared infrastructure source, when present.

        Returns:
            The resolved source, or ``None`` when the manifest declares none.

        """
        manifest = cls._git_declared_distribution_url(
            repository_root=repository_root,
            distribution=distribution,
        )
        if manifest.failure:
            return flext_infra.r[tuple[str, str]].from_failure(manifest)
        if not manifest.value:
            return None
        return cls.resolve_integration_branch(
            repository_root,
            policy_branch=policy_branch,
        ).map(lambda branch: (manifest.value, branch))

    @classmethod
    def _detected_infra_source(
        cls,
        *,
        repository_root: Path,
        distribution: str,
        policy_branch: str,
    ) -> flext_infra.p.Result[tuple[str, str]]:
        """Detect the infrastructure distribution's canonical URL and ref.

        Returns:
            The resulting ``p.Result[tuple[str, str]]``.

        """
        metadata = (
            _pyproject.FlextInfraUtilitiesPyprojectConform
        ).read_project_metadata_result(
            repository_root,
        )
        if metadata.success and metadata.value.project.name == distribution:
            return cls._checkout_origin_source(repository_root, policy_branch)
        configured_runtime = flext_infra.settings.Infra.runtime_root
        candidates = [repository_root / flext_infra.c.PYPROJECT_FILENAME]
        # The declared runtime root only speaks for a checkout it contains;
        # an ambient runtime of another checkout is never this line's source.
        runtime_root = (
            Path(configured_runtime).expanduser().resolve()
            if configured_runtime
            else None
        )
        if runtime_root is not None and repository_root.resolve().is_relative_to(
            runtime_root
        ):
            candidates.append(runtime_root / flext_infra.c.PYPROJECT_FILENAME)
        superproject = repository_root.parent
        if (
            superproject != repository_root
            and (superproject / flext_infra.c.Infra.GITMODULES_FILENAME).is_file()
        ):
            candidates.append(superproject / flext_infra.c.PYPROJECT_FILENAME)
        seen: set[Path] = set()
        for pyproject_path in candidates:
            resolved = pyproject_path.resolve()
            if resolved in seen or not pyproject_path.is_file():
                continue
            seen.add(resolved)
            declared = cls._declared_dependency_source(
                pyproject_path=pyproject_path,
                distribution=distribution,
                prefix=f"{distribution.partition('-')[0]}-",
                policy_branch=policy_branch,
            )
            if declared.failure or declared.value[0]:
                return declared
        manifest_root = (
            superproject
            if superproject != repository_root
            and (superproject / flext_infra.c.Infra.GITMODULES_FILENAME).is_file()
            else repository_root
        )
        manifest = cls._git_declared_distribution_url(
            repository_root=manifest_root,
            distribution=distribution,
        )
        if manifest.failure:
            return flext_infra.r[tuple[str, str]].from_failure(manifest)
        if manifest.value:
            return cls.resolve_integration_branch(
                repository_root,
                policy_branch=policy_branch,
            ).map(lambda branch: (manifest.value, branch))
        declared_line = cls._declared_flext_source(
            repository_root, distribution=distribution, policy_branch=policy_branch
        )
        if declared_line.failure or declared_line.value[0]:
            return declared_line
        return flext_infra.r[tuple[str, str]].fail(
            f"infrastructure repository {distribution} is undeclared by this "
            f"checkout: no project identity, no direct git dependency line, "
            f"no workspace manifest entry, and no manifest flext_source: "
            f"{repository_root}",
        )

    @classmethod
    def _checkout_origin_source(
        cls,
        repository_root: Path,
        policy_branch: str,
    ) -> flext_infra.p.Result[tuple[str, str]]:
        """Resolve an infrastructure checkout's published origin and branch.

        Returns:
            The validated origin URL and integration branch.

        """
        origin = _git.FlextInfraUtilitiesGitSemanticPublish.git_remote_url(
            flext_infra.m.Infra.GitRemoteUrlRequest(
                repo_root=repository_root,
                remote=flext_infra.c.Infra.GIT_DEFAULT_REMOTE,
            ),
        )
        if origin.failure or not origin.value.text.strip():
            return flext_infra.r[tuple[str, str]].fail(
                "the infrastructure checkout must publish a Git origin: "
                f"{repository_root}",
            )
        branch = cls.resolve_integration_branch(
            repository_root,
            policy_branch=policy_branch,
        )
        if branch.failure:
            return flext_infra.r[tuple[str, str]].from_failure(branch)
        return cls._canonical_https_url(origin.value.text.strip()).map(
            lambda url: (url, branch.value),
        )

    @classmethod
    def _declared_flext_source(
        cls,
        repository_root: Path,
        *,
        distribution: str,
        policy_branch: str,
    ) -> flext_infra.p.Result[tuple[str, str]]:
        """Return the own declaration's explicit dependency integration source.

        A scaffold source declares the line directly. An immutable candidate
        declares its repository while the existing branch policy owns the
        integration line; the candidate commit never becomes a branch selector.

        Returns:
            The repository's explicit dependency source, when declared.

        """
        loaded = (
            _utilities.FlextInfraUtilitiesProjectManagedArtifacts
        ).load_codegen_inputs(
            repository_root,
        )
        if loaded.failure:
            return flext_infra.r[tuple[str, str]].from_failure(loaded)
        repository = loaded.value.spec.repository
        project = repository.project
        if project is None or project.flext_source is None:
            candidates = tuple(
                candidate
                for candidate in repository.candidate_dependencies
                if canonicalize_name(candidate.distribution)
                == canonicalize_name(distribution)
            )
            if not candidates:
                return flext_infra.r[tuple[str, str]].ok(("", ""))
            return cls._canonical_https_url(candidates[0].url).map(
                lambda url: (url, policy_branch),
            )
        parsed = cls.declared_git_source(project.flext_source)
        if parsed.failure or not cls.ref_is_commit(parsed.value[1]):
            return parsed
        return flext_infra.r[tuple[str, str]].fail(
            "project.flext_source declares an integration line, never a commit "
            f"(uv.lock records it and only `make upg` moves it): "
            f"{project.flext_source}",
        )

    @classmethod
    def validate_git_remote_url(cls, url: str) -> flext_infra.p.Result[str]:
        """Return the canonical HTTPS form of one declared Git remote URL.

        A bootstrap declares its remotes before any project metadata exists,
        so an unusable URL must fail here — before a directory or Git effect —
        instead of surfacing later as a generated dependency source.

        Returns:
            The canonical HTTPS form of one declared Git remote URL.

        """
        return cls._canonical_https_url(url.strip())

    @classmethod
    def _declared_dependency_lines(
        cls,
        payload: t.JsonMapping,
        *,
        pyproject_path: Path,
        prefix: str,
    ) -> flext_infra.p.Result[MutableMapping[tuple[str, str], tuple[str, str]]]:
        """Collect the declared ``<prefix>*`` line sources of one pyproject.

        Returns:
            Sources keyed by normalized distribution and marker.

        """
        lines: MutableMapping[tuple[str, str], tuple[str, str]] = {}
        providers: set[str] = set()
        for requirement in cls._dependency_requirements(payload):
            parsed = cls._declared_requirement_line(requirement, prefix)
            if parsed.failure:
                return flext_infra.r[
                    MutableMapping[tuple[str, str], tuple[str, str]]
                ].from_failure(parsed)
            if parsed.value[0]:
                declaration = Requirement(requirement)
                key = (
                    canonicalize_name(declaration.name),
                    str(declaration.marker or ""),
                )
                providers.add(
                    parsed
                    .value[0]
                    .removesuffix(flext_infra.c.GIT_DIR_NAME)
                    .rsplit("/", 1)[0]
                )
                if len(providers) > 1 or (key in lines and lines[key] != parsed.value):
                    return flext_infra.r[
                        MutableMapping[tuple[str, str], tuple[str, str]]
                    ].fail(
                        f"{pyproject_path.name} declares conflicting "
                        f"{prefix}* line sources (one provider per family, "
                        f"one source per distribution and marker): "
                        f"{requirement}",
                    )
                lines[key] = parsed.value
        return flext_infra.r[MutableMapping[tuple[str, str], tuple[str, str]]].ok(
            lines,
        )

    @classmethod
    def _declared_workspace_source(
        cls,
        payload: t.JsonMapping,
        *,
        pyproject_path: Path,
        distribution: str,
        policy_branch: str,
    ) -> flext_infra.p.Result[tuple[str, str]]:
        """Resolve the workspace-membership source, or an empty payload.

        uv workspace membership IS a declaration: a bare-name requirement of
        the distribution backed by `[tool.uv.sources.<name>] workspace = true`
        resolves through the workspace root's manifest, and the member's
        checkout IS the provider. The superproject integration line (already
        recovered from the workspace root's own manifest by the caller's
        manifest pass) names the published source.

        Returns:
            The published source for one workspace member, or an EMPTY payload
            (never None) when no declared source exists.

        """
        tool = payload.get("tool")
        uv = tool.get("uv") if isinstance(tool, dict) else None
        raw_sources = uv.get("sources") if isinstance(uv, dict) else None
        sources: t.JsonMapping = raw_sources if isinstance(raw_sources, dict) else {}
        entry = sources.get(distribution)
        if isinstance(entry, dict) and entry.get("workspace") is True:
            for requirement in cls._dependency_requirements(payload):
                parsed = re.split(r"[\s;(\[]", requirement.strip(), maxsplit=1)[0]
                if parsed == distribution:
                    return cls.resolve_integration_branch(
                        pyproject_path.parent,
                        policy_branch=policy_branch,
                    ).map(
                        lambda branch: (
                            f"https://github.com/flext-sh/{distribution}.git",
                            branch,
                        ),
                    )
        # No declared source: absence is an EMPTY payload, never None.
        return flext_infra.r[tuple[str, str]].ok(("", ""))

    @classmethod
    def _declared_dependency_source(
        cls,
        *,
        pyproject_path: Path,
        distribution: str,
        prefix: str,
        policy_branch: str,
    ) -> flext_infra.p.Result[tuple[str, str]]:
        """Return the exact distribution source declared by the pyproject.

        Internal dependencies share a provider, not necessarily a ref.
        An explicit commit remains dependency provenance but does not name an
        integration branch. A plain (source-less) requirement names a workspace
        dependency whose URL the workspace manifest owns. Other distributions
        never supply its ref.

        Returns:
            The exact distribution's source, or its declared workspace source.

        """
        payload = (
            _pyproject.FlextInfraUtilitiesPyprojectConform
        ).declared_dependency_payload(
            pyproject_path,
            regenerate_managed_tools=True,
            source_only=True,
        )
        if payload.failure:
            return flext_infra.r[tuple[str, str]].from_failure(payload)
        lines = cls._declared_dependency_lines(
            payload.value,
            pyproject_path=pyproject_path,
            prefix=prefix,
        )
        if lines.failure:
            return flext_infra.r[tuple[str, str]].from_failure(lines)
        sources = {
            source
            for (name, _), source in lines.value.items()
            if name == canonicalize_name(distribution)
            and not cls.ref_is_commit(source[1])
        }
        if len(sources) > 1:
            return flext_infra.r[tuple[str, str]].fail(
                f"{pyproject_path.name} declares ambiguous {distribution} authority",
            )
        if sources:
            (source,) = sources
            return flext_infra.r[tuple[str, str]].ok(source)
        return cls._declared_workspace_source(
            payload.value,
            pyproject_path=pyproject_path,
            distribution=distribution,
            policy_branch=policy_branch,
        )

    @staticmethod
    def _dependency_requirements(payload: t.JsonMapping) -> list[str]:
        """Read the declared dependency groups through the shared parser.

        Returns:
            Requirement strings from all declared dependency groups.

        """
        requirements: list[str] = []
        project = payload.get(flext_infra.c.Infra.PROJECT)
        if isinstance(project, dict):
            for key in (
                flext_infra.c.Infra.DEPENDENCIES,
                flext_infra.c.Infra.OPTIONAL_DEPENDENCIES,
            ):
                requirements.extend(
                    _utilities.FlextInfraUtilitiesDependencies.raw_requirement_values(
                        project.get(key),
                    ),
                )
        requirements.extend(
            _utilities.FlextInfraUtilitiesDependencies.raw_requirement_values(
                payload.get(flext_infra.c.Infra.DEPENDENCY_GROUPS),
            ),
        )
        return requirements

    @classmethod
    def _declared_requirement_line(
        cls,
        requirement: str,
        prefix: str,
    ) -> flext_infra.p.Result[tuple[str, str]]:
        """Validate one family member's provenance before collecting its line.

        Returns:
            The declared repository URL and ref, or the empty pair for a non-line.

        """
        name = _utilities.FlextInfraUtilitiesDependencies.dep_name(requirement)
        if name is not None:
            name = canonicalize_name(name)
        if name is None or not name.startswith(prefix):
            return flext_infra.r[tuple[str, str]].ok(("", ""))
        parsed = cls.declared_git_source(requirement)
        if parsed.failure:
            return parsed
        url = parsed.value[0]
        if not url:
            return parsed
        if not url.startswith("https://"):
            return flext_infra.r[tuple[str, str]].fail(
                f"declared internal dependency provenance must be HTTPS: {requirement}",
            )
        repo_slug = url.removesuffix(flext_infra.c.GIT_DIR_NAME).rsplit("/", 1)[-1]
        if repo_slug.replace("_", "-") != name:
            return flext_infra.r[tuple[str, str]].fail(
                f"internal dependency source must be the {name} repository: "
                f"{requirement}",
            )
        return flext_infra.r[tuple[str, str]].ok(parsed.value)

    @classmethod
    def _git_declared_distribution_url(
        cls,
        *,
        repository_root: Path,
        distribution: str,
    ) -> flext_infra.p.Result[str]:
        """Resolve a composed distribution from its actual checkout.

        Returns:
            The matching native Git URL, or an empty absence payload.

        """
        result_type = flext_infra.r[str]
        declarations = (
            _git.FlextInfraUtilitiesGitWorktreeRoots
        ).git_submodule_declarations(
            repository_root,
        )
        if declarations.failure:
            return result_type.from_failure(declarations)
        for declaration in declarations.value:
            if declaration.managed is False:
                continue
            member_root = (repository_root / declaration.path).resolve()
            if not member_root.is_relative_to(repository_root.resolve()):
                error = ValueError(
                    f"subproject escapes workspace root: {declaration.path}",
                )
                return result_type.fail(str(error), exception=error)
            if not (member_root / flext_infra.c.Infra.GIT_DIR).exists():
                error = FileNotFoundError(
                    "distribution discovery requires a provisioned checkout: "
                    f"{declaration.path}",
                )
                return result_type.fail(str(error), exception=error)
            if not (member_root / flext_infra.c.PYPROJECT_FILENAME).is_file():
                continue
            metadata = (
                _pyproject.FlextInfraUtilitiesPyprojectConform
            ).read_project_metadata_result(
                member_root,
            )
            if metadata.failure:
                return result_type.from_failure(metadata)
            if metadata.value.project.name == distribution:
                return cls._canonical_https_url(declaration.url)
        return result_type.ok("")

    @staticmethod
    def repository_provider(
        repository: flext_infra.p.Infra.RepositoryRef,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.ProviderIdentitySpec]:
        """Detect the provider identity a repository declares for itself.

        The name is the key the repository's own manifest declares and the
        organization and base URL are read from that same declaration's
        canonical URL through the ``git_remote_identity`` normalizer. Nothing
        is matched against configured rows and no branch is fabricated here.

        Returns:
            The resulting ``p.Result[p.Infra.ProviderIdentitySpec]``.

        """
        url = repository.url.strip()
        organization, separator, _ = (
            _git.FlextInfraUtilitiesGitWorktreeDiscovery.git_remote_identity(
                url,
            ).partition("/")
        )
        if not separator:
            return flext_infra.r[flext_infra.p.Infra.ProviderIdentitySpec].fail(
                f"repository url must name an owner and repository: {url}",
            )
        if not url.startswith("https://"):
            return flext_infra.r[flext_infra.p.Infra.ProviderIdentitySpec].fail(
                f"provider identity requires a canonical HTTPS declaration url: {url}",
            )
        return flext_infra.r[flext_infra.p.Infra.ProviderIdentitySpec].ok(
            flext_infra.m.Infra.ProviderIdentitySpec(
                name=repository.provider,
                organization=organization,
                base_url=url.removesuffix(flext_infra.c.GIT_DIR_NAME).rsplit("/", 1)[0],
            ),
        )

    @classmethod
    def repository_page_url(
        cls, repository: flext_infra.p.Infra.RepositoryRef
    ) -> flext_infra.p.Result[str]:
        """Return the provider HTTPS page of one repository, whatever its transport.

        CI rewrites member origins to SSH deploy-key URLs, so the clone URL is
        never a page URL: the page is the declared provider base URL plus the
        repository segment of the transport-stable ``owner/repository`` identity.

        Returns:
            The provider HTTPS page of one repository, whatever its transport.

        """
        provider = cls.repository_provider(repository)
        if provider.failure:
            return flext_infra.r[str].from_failure(provider)
        owner, separator, name = (
            _git.FlextInfraUtilitiesGitWorktreeDiscovery.git_remote_identity(
                repository.url,
            ).partition("/")
        )
        if not separator or not name or owner != provider.value.organization.casefold():
            return flext_infra.r[str].fail(
                "repository URL does not identify a repository of provider "
                f"{provider.value.name}: {repository.name}",
            )
        return flext_infra.r[str].ok(f"{provider.value.base_url.rstrip('/')}/{name}")

    @staticmethod
    def _captured_branch_declarations(
        repository_root: Path,
    ) -> flext_infra.p.Result[
        tuple[flext_infra.p.Infra.RepositoryDeltaSpec, t.JsonValue]
    ]:
        """Read one configuration snapshot for branch election.

        Returns:
            The typed repository declaration and the unevaluated branch policy.

        """
        result_type = flext_infra.r[
            tuple[flext_infra.p.Infra.RepositoryDeltaSpec, t.JsonValue]
        ]
        captured = (
            _utilities.FlextInfraUtilitiesProjectManagedArtifacts
        ).load_config_document_inputs(
            repository_root, filename=flext_infra.c.Infra.CODEGEN_CONFIG_FILENAME
        )
        if captured.failure:
            return result_type.from_failure(captured)
        infra = captured.value.values.get("Infra")
        codegen = infra.get("codegen") if isinstance(infra, Mapping) else None
        if not isinstance(codegen, Mapping):
            return result_type.fail(
                f"{repository_root}: expected an Infra.codegen mapping"
            )
        try:
            repository = u.Cli.config_decode(
                u.json_mapping_adapter().validate_python(codegen.get("repository", {})),
                flext_infra.m.Infra.RepositoryDeltaSpec,
            )
        except flext_infra.m.ValidationError as exc:
            return flext_infra.e.fail_validation(error=exc, result_type=result_type)
        return result_type.ok((repository, codegen.get("branch_policy")))

    @classmethod
    def _submodule_integration_branch(
        cls,
        identity: flext_infra.p.Infra.GitIdentityReport,
        superproject_root: Path,
    ) -> flext_infra.p.Result[str]:
        """Resolve the integration branch declared for one managed member.

        Args:
            identity: Git identity carrying the superproject binding.
            superproject_root: Resolved superproject root of the member.

        Returns:
            The member's declared integration branch, the superproject's
            recursive resolution, or the first declaration failure.

        """
        member_root = (
            identity.repo_root
            if identity.is_attached_submodule
            else identity.primary_root
        )
        if not member_root.is_relative_to(superproject_root):
            error = ValueError(
                f"submodule identity escapes its superproject: {member_root}",
            )
            return flext_infra.r[str].fail(str(error), exception=error)
        contract = _utilities.FlextInfraUtilitiesGit.git_submodule_declaration(
            flext_infra.m.Infra.GitSubmoduleContractRequest(
                repo_root=superproject_root,
                member_path=member_root.relative_to(superproject_root).as_posix(),
            ),
        )
        if contract.failure:
            return flext_infra.r[str].from_failure(contract)
        branch = contract.value.branch
        if not branch:
            error = ValueError(
                "managed member declares no integration branch in .gitmodules: "
                f"{contract.value.path}",
            )
            return flext_infra.r[str].fail(str(error), exception=error)
        if branch != flext_infra.c.Infra.FOLLOW_SUPERPROJECT_BRANCH:
            return flext_infra.r[str].ok(branch)
        return cls.resolve_integration_branch(superproject_root)

    @classmethod
    def _published_integration_baseline(
        cls,
        repository_root: Path,
        policy_branch: str | None,
        policy_section: t.JsonValue,
    ) -> flext_infra.p.Result[str]:
        """Return the declared policy line once published Git carries it.

        Args:
            repository_root: Repository whose remote-tracking refs are probed.
            policy_branch: Caller-supplied or previously validated integration line.
            policy_section: Branch policy from the captured repository document.

        Returns:
            The published integration baseline, or the loud publication
            failure.

        """
        if policy_branch is None:
            try:
                policy = u.Cli.config_decode(
                    u.json_mapping_adapter().validate_python(policy_section),
                    flext_infra.m.Infra.BranchPolicySpec,
                )
            except flext_infra.m.ValidationError as exc:
                return flext_infra.e.fail_validation(
                    error=exc, result_type=flext_infra.r[str]
                )
            policy_branch = policy.integration_branch
        baseline = cls.repository_baseline_branch(
            repository_root,
            declared_branch=policy_branch,
        )
        if baseline.success:
            return flext_infra.r[str].ok(baseline.value)
        return flext_infra.r[str].fail(
            "integration line must be published by Git: "
            f"{repository_root}: {baseline.error}",
        )

    @classmethod
    def resolve_integration_branch(
        cls,
        repository_root: Path,
        *,
        policy_branch: str | None = None,
        declared: str | None = None,
        inputs: flext_infra.p.Infra.CodegenInputs | None = None,
    ) -> flext_infra.p.Result[str]:
        """Return the integration branch one repository integrates on.

        The repository's own integration declaration takes precedence over the
        caller's in-memory declaration. A member then follows its governing
        submodule branch. Other repositories must publish the policy line.
        Captured codegen inputs retain their original in-memory view; a direct
        branch query consults only the sections that determine its answer.

        Returns:
            The integration branch one repository integrates on.

        """
        policy_section: t.JsonValue = None
        if inputs is None:
            captured = cls._captured_branch_declarations(repository_root)
            if captured.failure:
                return flext_infra.r[str].from_failure(captured)
            repository, policy_section = captured.value
        else:
            repository = inputs.spec.repository
            if policy_branch is None:
                policy_branch = inputs.spec.branch_policy.integration_branch
        if repository.integration is not None:
            return flext_infra.r[str].ok(repository.integration.branch)
        if declared and declared.strip():
            return flext_infra.r[str].ok(declared.strip())
        identity = _utilities.FlextInfraUtilitiesGit.git_identity(
            flext_infra.m.Infra.GitRepoRequest(repo_root=repository_root),
            include_status=False,
        )
        if identity.failure:
            return flext_infra.r[str].from_failure(identity)
        superproject_root = identity.value.superproject_root
        if identity.value.is_submodule and superproject_root is not None:
            return cls._submodule_integration_branch(
                identity.value,
                superproject_root,
            )
        # The branch a checkout happens to carry is never the answer: a lane
        # rendering its own name into the CI trigger list can never reach a
        # generation fixed point (ADR-018 p.10 — derive from the declaration
        # and from published Git facts, never from the environment).
        return cls._published_integration_baseline(
            repository_root, policy_branch, policy_section
        )

    @staticmethod
    def gitmodule_branch_is_governed(
        declared_branch: str,
        *,
        integration_branch: str | None = None,
    ) -> bool:
        """Accept follow-superproject (``.``) or the detected integration line.

        Returns:
            The resulting ``bool``.

        """
        if declared_branch == flext_infra.c.Infra.FOLLOW_SUPERPROJECT_BRANCH:
            return True
        return integration_branch is not None and declared_branch == integration_branch

    @classmethod
    def repository_baseline_branch(
        cls,
        repository_root: Path,
        *,
        declared_branch: str,
    ) -> flext_infra.p.Result[str]:
        """Return the declared integration line once published Git carries it.

        One declared line, one Git fact: the workspace declares its versioned
        integration line (``codegen.branch_policy.integration_branch``), and
        this check reads the live ref for exactly that name — either the
        published remote-tracking branch or the recorded release tag of the
        same name (a consumer may pin a recorded ``v0.12.x`` tag). A name
        published as both branch and tag is ambiguous and fails loud, and a
        repository that publishes neither has no integration baseline and
        fails loud — there is no name list to guess from and no default to
        invent.

        Returns:
            The declared integration line the repository publishes.

        """
        branch_probe = _git.FlextInfraUtilitiesGitSemanticRefs.git_ref_exists(
            flext_infra.m.Infra.GitRefRequest(
                repo_root=repository_root,
                reference=f"refs/remotes/origin/{declared_branch}",
            ),
        )
        if branch_probe.failure:
            return flext_infra.r[str].from_failure(branch_probe)
        tag_probe = _git.FlextInfraUtilitiesGitSemanticRefs.git_ref_exists(
            flext_infra.m.Infra.GitRefRequest(
                repo_root=repository_root,
                reference=f"refs/tags/{declared_branch}",
            ),
        )
        if tag_probe.failure:
            return flext_infra.r[str].from_failure(tag_probe)
        branch_exists = branch_probe.value.value
        tag_exists = tag_probe.value.value
        if branch_exists and tag_exists:
            return flext_infra.r[str].fail(
                "declared integration line is ambiguous: published as both "
                f"branch and tag ({declared_branch}): {repository_root}",
            )
        if branch_exists or tag_exists:
            return flext_infra.r[str].ok(declared_branch)
        return flext_infra.r[str].fail(
            "repository publishes no integration branch or release tag "
            f"(declared {declared_branch}): {repository_root}",
        )


__all__: tuple[str, ...] = ("FlextInfraUtilitiesRepository",)
