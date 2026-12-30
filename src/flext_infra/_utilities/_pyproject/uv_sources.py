"""Native UV declaration policy without a parallel dependency graph.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, MutableMapping, Sequence

from flext_cli import u
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

from flext_infra import c, m, p, r, t
from flext_infra._utilities import (
    FlextInfraUtilitiesDependencies,
    FlextInfraUtilitiesDependencyRequirements,
)
from flext_infra._utilities._git import FlextInfraUtilitiesGitRequirementSource
from flext_infra._utilities._pyproject import FlextInfraUtilitiesPyprojectRequirements


class FlextInfraUtilitiesPyprojectUvSources(FlextInfraUtilitiesPyprojectRequirements):
    """Conform generated native UV leaves and preserve authored native policy."""

    @classmethod
    def document_requirement_lines(
        cls,
        document: t.Cli.TomlDocument,
        *,
        development: bool = True,
        extras: Sequence[str] | None = None,
    ) -> p.Result[list[str]]:
        """Read declared requirements without resolving or flattening a graph.

        Returns:
            Runtime, selected optional, and optionally development requirements.

        """
        payload = u.Cli.toml_as_mapping(document)
        if payload is None:
            return r[list[str]].fail("pyproject document is not a TOML mapping")
        requirements: list[str] = []
        project = payload.get(c.Infra.PROJECT)
        if isinstance(project, Mapping):
            requirements.extend(
                FlextInfraUtilitiesDependencies.raw_requirement_values(
                    project.get(c.Infra.DEPENDENCIES),
                ),
            )
            optional = project.get(c.Infra.OPTIONAL_DEPENDENCIES)
            if isinstance(optional, Mapping):
                selected = (
                    None if extras is None else set(map(canonicalize_name, extras))
                )
                for extra, entries in optional.items():
                    if selected is None or canonicalize_name(extra) in selected:
                        requirements.extend(
                            FlextInfraUtilitiesDependencies.raw_requirement_values(
                                entries
                            )
                        )
        groups = payload.get(c.Infra.DEPENDENCY_GROUPS)
        if development and isinstance(groups, Mapping):
            for group in groups.values():
                requirements.extend(
                    FlextInfraUtilitiesDependencies.raw_requirement_values(group),
                )
        return r[list[str]].ok(requirements)

    @classmethod
    def direct_source_names(
        cls, document: t.Cli.TomlDocument
    ) -> p.Result[tuple[str, ...]]:
        """Name every requirement declared by direct source reference.

        Returns:
            The canonical distribution names of direct requirement sources.

        """
        lines = cls.document_requirement_lines(document)
        if lines.failure:
            return r[tuple[str, ...]].from_failure(lines)
        return r[tuple[str, ...]].ok(
            tuple(
                sorted({
                    name
                    for item in lines.value
                    if cls._declares_direct_source(item)
                    and (name := FlextInfraUtilitiesDependencies.dep_name(item))
                    is not None
                }),
            ),
        )

    @staticmethod
    def _resolved_uv_table(document: t.Cli.TomlDocument) -> t.Cli.TomlTable:
        """Return the native UV table, creating only missing parents.

        Returns:
            The document's native UV table.

        """
        return u.Cli.toml_ensure_path(document, (c.Infra.TOOL, "uv"))

    @staticmethod
    def _uv_override_wire(
        entries: Sequence[str | p.Infra.UvScopedOverride],
    ) -> list[t.JsonValue]:
        """Elect declared global overrides while preserving native scoped policy.

        Returns:
            Native override entries, with later declarations taking precedence.

        """
        parsed = m.Infra.UvOverrideEntries.model_validate(list(entries), strict=True)
        selected: list[str | p.Infra.UvScopedOverride] = []
        seen: set[tuple[str, str | None]] = set()
        for entry in reversed(parsed.root):
            if isinstance(entry, str):
                requirement = Requirement(entry)
                identity = (
                    canonicalize_name(requirement.name),
                    str(requirement.marker) if requirement.marker is not None else None,
                )
                if identity in seen:
                    continue
                seen.add(identity)
            selected.append(entry)
        elected = m.Infra.UvOverrideEntries.model_validate(
            list(reversed(selected)), strict=True
        )
        return list(
            u.json_list_adapter().validate_python(
                elected.model_dump(mode="json", exclude_none=True),
            ),
        )

    @staticmethod
    def _own_distribution(document: t.Cli.TomlDocument) -> str | None:
        """Return this document's canonical distribution name.

        Returns:
            The canonical ``[project].name``, or None when undeclared.

        """
        payload = u.Cli.toml_as_mapping(document)
        project = None if payload is None else payload.get(c.Infra.PROJECT)
        name = project.get("name") if isinstance(project, Mapping) else None
        return canonicalize_name(name) if isinstance(name, str) else None

    @classmethod
    def _declared_internal_overrides(
        cls, document: t.Cli.TomlDocument
    ) -> p.Result[Sequence[str]]:
        """Derive internal overrides from this project's own Git URL requirements.

        Every declared internal requirement carrying a direct Git URL (runtime,
        optional or development) becomes one override at exactly that URL, so a
        transitive request for the same distribution resolves to the line this
        project declares. The project itself never overrides itself.

        Returns:
            The derived overrides by distribution, or the conflicting declaration.

        """
        lines = cls.document_requirement_lines(document)
        if lines.failure:
            return r[Sequence[str]].from_failure(lines)
        own = cls._own_distribution(document)
        urls: MutableMapping[str, str] = {}
        for line in lines.value:
            name = cls._internal_dependency_name(
                line, declared_sources={}, candidate_sources={}
            )
            if name is None or name == own or not cls._declares_direct_source(line):
                continue
            url = Requirement(line).url
            if url is None or not url.startswith(c.Infra.GIT_URL_SCHEME_PREFIX):
                continue
            if urls.setdefault(name, url) != url:
                return r[Sequence[str]].fail(
                    f"internal requirement {name} declares conflicting Git URLs: "
                    f"{urls[name]} and {url}"
                )
        return r[Sequence[str]].ok(
            tuple(f"{name} @ {url}" for name, url in sorted(urls.items()))
        )

    @classmethod
    def internal_reference_migrations(
        cls,
        document: t.Cli.TomlDocument,
        *,
        target_ref: Callable[[], p.Result[str]],
    ) -> p.Result[tuple[p.Infra.GitSourceReferenceMigration, ...]]:
        """Elect one Git-ref migration per internal Git source off the line.

        Every declared internal requirement, uv override or constraint, and every native
        ``[tool.uv.sources]`` Git entry of an internal distribution, whose
        reference or native selector differs from the declared integration
        branch yields a migration scoped to its own distribution, URL and
        current reference. The manifest keeps the URL, the lock alone pins
        the exact commit. A native source shadows its requirement's URL, so a
        source left off the line is a misalignment of its own. ``target_ref``
        resolves that line only once the document declares an internal Git
        source: a project consuming no internal distribution has nothing to
        align and needs no line.

        Returns:
            The distinct migrations aligning internal references, or the first
            invalid declared source.

        """
        result_type = r[tuple[p.Infra.GitSourceReferenceMigration, ...]]
        lines = cls.document_requirement_lines(document)
        if lines.failure:
            return result_type.from_failure(lines)
        uv = (
            u.Cli.toml_mapping_path(
                u.Cli.toml_as_mapping(document) or {}, (c.Infra.TOOL, "uv")
            )
            or {}
        )
        requirements = (
            *lines.value,
            *FlextInfraUtilitiesDependencies.raw_requirement_values(
                uv.get("override-dependencies")
            ),
            *FlextInfraUtilitiesDependencies.raw_requirement_values(
                uv.get("constraint-dependencies")
            ),
        )
        references: list[tuple[str, str, str | None, bool]] = []
        for line in requirements:
            name = cls._internal_dependency_name(
                line, declared_sources={}, candidate_sources={}
            )
            if name is None or not cls._declares_direct_source(line):
                continue
            declared = FlextInfraUtilitiesGitRequirementSource.declared_git_source(line)
            if declared.failure:
                return result_type.from_failure(declared)
            if declared.value[0]:
                url, reference = declared.value
                references.append((name, url, reference, False))
        native = cls._native_integration_references(uv)
        if native.failure:
            return result_type.from_failure(native)
        references.extend(native.value)
        if not references:
            return result_type.ok(())
        return target_ref().map(
            lambda line_ref: tuple(
                {
                    (name, url, reference): m.Infra.GitSourceReferenceMigration(
                        url_prefix=f"{url.rpartition('/')[0]}/",
                        source_ref=reference,
                        target_ref=line_ref,
                        integration_source=(name, url),
                    )
                    for name, url, reference, selector_off_line in references
                    if reference != line_ref or selector_off_line
                }.values()
            )
        )

    @classmethod
    def _native_integration_references(
        cls, uv: t.JsonMapping
    ) -> p.Result[Sequence[tuple[str, str, str | None, bool]]]:
        """Read internal Git sources with their selector and canonical URL.

        Returns:
            Distribution, URL, reference and whether the selector needs alignment.

        """
        result_type = r[Sequence[tuple[str, str, str | None, bool]]]
        sources = u.Cli.toml_mapping_path(uv, ("sources",)) or {}
        references: list[tuple[str, str, str | None, bool]] = []
        native = (
            (name, remote, source)
            for distribution, value in sources.items()
            if (
                name := cls._internal_dependency_name(
                    distribution, declared_sources={}, candidate_sources={}
                )
            )
            is not None
            for source in (value if isinstance(value, list) else (value,))
            if isinstance(source, Mapping)
            and isinstance(remote := source.get("git"), str)
        )
        for name, remote, source in native:
            canonical = FlextInfraUtilitiesGitRequirementSource.canonical_https_url(
                remote
            )
            if canonical.failure:
                return result_type.from_failure(canonical)
            selectors = tuple(key for key in ("branch", "rev", "tag") if key in source)
            if not selectors:
                references.append((name, canonical.value, None, True))
            references.extend(
                (name, canonical.value, reference, key != "branch")
                for key in selectors
                if isinstance(reference := source[key], str)
            )
        return result_type.ok(references)

    @classmethod
    def _sync_uv_candidates(
        cls,
        uv: t.Cli.TomlTable,
        document: t.Cli.TomlDocument,
        *,
        candidate_sources: Mapping[str, str],
        requirements: Sequence[str],
        resolution: p.Infra.UvResolutionSpec,
    ) -> None:
        """Publish declared, derived internal and candidate overrides once.

        Each internal override also excludes this project from that
        distribution's requirements: the distribution may require this project
        back by its own Git URL, which native uv cannot reconcile with the local
        project in a standalone lock. The scoped exclusion removes only that
        reciprocal requirement and does nothing where it is absent.
        """
        overrides: list[str | p.Infra.UvScopedOverride] = list(
            resolution.override_dependencies
        )
        for name, source in sorted(candidate_sources.items()):
            extras = FlextInfraUtilitiesDependencyRequirements.dependency_extras(
                requirements, name
            )
            overrides.append(f"{name}{extras} @ {source}")
        wire = cls._uv_override_wire(overrides) if overrides else []
        if wire:
            u.Cli.toml_sync_value(uv, "override-dependencies", wire)
        else:
            u.Cli.toml_remove_key_if_present(uv, "override-dependencies")
        own = cls._own_distribution(document)
        internal = sorted({
            name
            for entry in wire
            if isinstance(entry, str)
            and (
                name := cls._internal_dependency_name(
                    entry, declared_sources={}, candidate_sources={}
                )
            )
            is not None
            and name != own
        })
        exclusions: list[t.JsonValue] = [
            {"package": {"name": name}, "dependencies": [own]}
            for name in internal
            if own is not None
        ]
        if exclusions:
            u.Cli.toml_sync_value(uv, "exclude-dependencies", exclusions)
        else:
            u.Cli.toml_remove_key_if_present(uv, "exclude-dependencies")

    @staticmethod
    def _sync_uv_constraints(
        uv: t.Cli.TomlTable, resolution: p.Infra.UvResolutionSpec
    ) -> None:
        """Publish declared constraints, native linking and the rolling cooldown.

        uv applies ``exclude-newer`` to registry distributions only; git, URL
        and path sources (FLEXT members and forks) resolve at their pinned
        revisions. The ISO 8601 span keeps the window rolling: uv records it in
        ``uv.lock`` and never treats the lock as stale because time passed.
        """
        constraints = tuple(resolution.constraint_dependencies)
        if constraints:
            u.Cli.toml_sync_string_list(uv, "constraint-dependencies", constraints)
        else:
            u.Cli.toml_remove_key_if_present(uv, "constraint-dependencies")
        u.Cli.toml_sync_value(uv, "link-mode", resolution.link_mode)
        u.Cli.toml_sync_value(uv, "exclude-newer", f"P{resolution.cooldown_days}D")
        if resolution.cooldown_exceptions:
            exempt: dict[str, t.JsonValue] = dict.fromkeys(
                resolution.cooldown_exceptions, False
            )
            u.Cli.toml_sync_value(uv, "exclude-newer-package", exempt)
        else:
            u.Cli.toml_remove_key_if_present(uv, "exclude-newer-package")

    @staticmethod
    def _sync_uv_environments(
        uv: t.Cli.TomlTable, resolution: p.Infra.UvResolutionSpec
    ) -> None:
        """Publish the environments declared by the native toolchain policy."""
        if resolution.environments:
            environments: list[t.JsonValue] = list(resolution.environments)
            u.Cli.toml_sync_value(uv, "environments", environments)
        else:
            u.Cli.toml_remove_key_if_present(uv, "environments")

    @staticmethod
    def _sync_member_composition(
        uv: t.Cli.TomlTable,
        members: Sequence[p.Infra.RepositoryRef],
        *,
        candidate_sources: Mapping[str, str],
    ) -> p.Result[Sequence[str]]:
        """Exclude members from the uv workspace and bind them as editable paths.

        ADR-030: each member locks its own ``uv.lock``; the root binds every
        member as an editable path source and overrides it, so the root lock
        is their composition. A declared member's legacy workspace source migrates.
        Other native sources remain authored input: their name, workspace flag or
        editable flag supplies no authority to retire them.

        Returns:
            The member distributions the root overrides, or the conflicting source.

        """
        names = {canonicalize_name(item.distribution) for item in members}
        conflicting = names & candidate_sources.keys()
        if conflicting:
            return r[Sequence[str]].fail(
                "candidate source overrides local members: "
                + ", ".join(sorted(conflicting)),
            )
        payload = dict(
            u.json_mapping_adapter().validate_python(u.Cli.toml_unwrap_item(uv))
        )
        sources = u.Cli.toml_mapping_ensure_table(payload, "sources")
        declared = dict(sources)
        legacy: t.JsonValue = {"workspace": True}
        for member in members:
            name = canonicalize_name(member.distribution)
            expected: t.JsonValue = {"path": member.path.as_posix(), "editable": True}
            found = tuple(key for key in declared if canonicalize_name(key) == name)
            if len(found) > 1:
                return r[Sequence[str]].fail(
                    f"workspace member has duplicate native source names: {name}"
                )
            if (
                found
                and declared[found[0]] != expected
                and declared[found[0]] != legacy
            ):
                return r[Sequence[str]].fail(
                    "declared workspace member has a conflicting "
                    f"native source: {name}",
                )
            if found and found[0] != name:
                del sources[found[0]]
            sources[name] = expected
        if members:
            native_workspace = u.Cli.toml_mapping_ensure_table(payload, "workspace")
            native_workspace["members"] = list[t.JsonValue]()
            native_workspace["exclude"] = [member.path.as_posix() for member in members]
        else:
            payload.pop("workspace", None)
        u.Cli.toml_sync_document_values(uv, payload, prune=True)
        return r[Sequence[str]].ok(tuple(sorted(names)))

    @classmethod
    def _sync_uv_sources(
        cls,
        document: t.Cli.TomlDocument,
        *,
        resolution: p.Infra.UvResolutionSpec,
        candidate_sources: Mapping[str, str],
        workspace: p.Infra.WorkspaceSpec,
        local_requirements: Sequence[str],
    ) -> p.Result[bool]:
        """Publish the root composition without altering package requirements.

        A workspace root excludes every member from the native uv workspace,
        binds each as an editable path source and overrides it (ADR-030), so
        each member locks its own ``uv.lock`` and the root lock composes them.
        Member PEP 508 declarations remain intact; UV owns source lowering.

        Returns:
            Successful declaration synchronization or a conflicting native source.

        """
        uv = cls._resolved_uv_table(document)
        member_overrides: Sequence[str] = ()
        if workspace.repository.role is c.Infra.MakeProfile.WORKSPACE:
            composed = cls._sync_member_composition(
                uv,
                tuple(member for member in workspace.subprojects if member.package),
                candidate_sources=candidate_sources,
            )
            if composed.failure:
                return r[bool].from_failure(composed)
            member_overrides = composed.value
        # A workspace root lowers its members through native workspace sources;
        # only a project resolving its internal requirements by URL derives them.
        derived = (
            r[Sequence[str]].ok(())
            if workspace.repository.role is c.Infra.MakeProfile.WORKSPACE
            else cls._declared_internal_overrides(document)
        )
        if derived.failure:
            return r[bool].from_failure(derived)
        payload = u.Cli.toml_as_mapping(document) or {}
        tool = payload.get("tool")
        uv_payload = tool.get("uv") if isinstance(tool, Mapping) else None
        sources = uv_payload.get("sources") if isinstance(uv_payload, Mapping) else None
        declared_names = {
            canonicalize_name(Requirement(line).name) for line in local_requirements
        }
        editable_overrides = (
            tuple(
                canonicalize_name(name)
                for name, source in sources.items()
                if isinstance(source, Mapping)
                and source.get("editable") is True
                and isinstance(source.get("path"), str)
                and canonicalize_name(name) in declared_names
            )
            if isinstance(sources, Mapping)
            else ()
        )
        cls._sync_uv_candidates(
            uv,
            document,
            candidate_sources=candidate_sources,
            requirements=local_requirements,
            resolution=resolution.model_copy(
                update={
                    "override_dependencies": (
                        *resolution.override_dependencies,
                        *member_overrides,
                        *derived.value,
                        *editable_overrides,
                    ),
                },
            ),
        )
        cls._sync_uv_constraints(uv, resolution)
        cls._sync_uv_environments(uv, resolution)
        u.Cli.toml_remove_key_if_present(uv, "required-version")
        return r[bool].ok(value=True)


__all__: list[str] = ["FlextInfraUtilitiesPyprojectUvSources"]
