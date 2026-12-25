"""Cooldown admission and the requirement bounds ``make upg`` owns.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

from packaging.requirements import InvalidRequirement, Requirement
from packaging.specifiers import SpecifierSet
from packaging.utils import canonicalize_name

from flext_infra import c, config, m, p, r, s, t, u
from flext_infra.workspace import FlextInfraWorkspaceDetector


class FlextInfraCooldownAdmission(s[bool]):
    """Hold every governed requirement inside the ``[tool.uv]`` cooldown.

    ``make upg`` owns the floors and pins its ``[tool.flext.upg]`` record names
    (ADR-030 release eligibility). Native ``uv pip compile`` applies each
    project's own ``exclude-newer`` policy. Before any lock is written,
    :meth:`admit` drops every refused upg-owned bound, so the native
    ``uv lock --upgrade`` picks the newest release the cooldown admits, and
    reports every other refused line, together with every consumer pin of a
    FLEXT-managed tool, at once with its owner. Admission first binds every
    line of a distribution the codegen toolchain overrides to the declared
    direct reference (:meth:`bind_declared_overrides`). After resolution,
    :meth:`record_bounds` writes each upg-owned bound from the project's own
    ``uv.lock``, so an owned bound is always inside the window.
    """

    @classmethod
    def admit(
        cls,
        request: p.Infra.WorkspaceRequest,
        runner: p.Cli.CommandRunner,
    ) -> p.Result[bool]:
        """Bind declared overrides, then release or report cooldown refusals.

        Returns:
            Success once every overridden line carries its declared reference
            and every authored requirement is inside the window, else one
            failure after every refusal is reported and no bound is released.

        """
        bound = cls.bind_declared_overrides(request)
        if bound.failure:
            return bound
        located = cls._runtime_root(request).flat_map(
            lambda root: u.Infra.managed_mise_binary(c.Infra.UV, root).map(
                lambda uv: (root, uv)
            ),
        )
        if located.failure:
            return r[bool].from_failure(located)
        root, uv = located.value
        violations: list[str] = []
        plans: dict[Path, Mapping[str, str]] = {}
        governed = u.Infra.governed_project_roots(root)
        names = cls._workspace_distribution_names(governed)
        if names.failure:
            return r[bool].from_failure(names)
        workspace_names = names.value
        for project_root in governed:
            admitted = cls._admit_project(
                project_root,
                workspace_names,
                (runner, uv, project_root),
                violations,
                plans,
            )
            if admitted.failure:
                return admitted
        if violations:
            for violation in violations:
                u.Cli.error(f"cooldown: {violation}")
            return r[bool].fail(
                f"cooldown refuses {len(violations)} declared requirement(s); "
                "change each at its named owner before upg writes any lock",
            )
        return cls._published(plans, "released for the cooldown resolution")

    @classmethod
    def bind_declared_overrides(
        cls,
        request: p.Infra.WorkspaceRequest,
    ) -> p.Result[bool]:
        """Bind every governed requirement line to its declared UV override.

        ``Infra.codegen.toolchain.uv_override_dependencies`` is the one source
        of an overridden distribution, but only the generation phase of
        ``make check`` projects it, and that phase runs on the environment the
        previous lock installed. A consumer whose override still names an old
        fork commit therefore resolves, installs and generates with that fork,
        which may lack the API the upgraded generator calls. Upg binds each
        ``[tool.uv] override-dependencies``, project, extra and group line of an
        overridden distribution to the declared direct reference (extras and
        marker kept) before the upgrading resolution, so one ``make upg``
        locks and installs the declared fork.

        Returns:
            Success once every governed line carries the declared reference,
            or the first configuration, read or write failure.

        """
        root = cls._runtime_root(request)
        if root.failure:
            return r[bool].from_failure(root)
        plans: dict[Path, Mapping[str, str]] = {}
        for project_root in u.Infra.governed_project_roots(root.value):
            planned = cls._override_bindings(project_root)
            if planned.failure:
                return r[bool].from_failure(planned)
            if planned.value:
                plans[project_root / c.PYPROJECT_FILENAME] = planned.value
        return cls._published(
            plans, "bound to the declared UV override", constraints=False
        )

    @classmethod
    def _override_bindings(cls, project_root: Path) -> p.Result[Mapping[str, str]]:
        """Plan one project's requirement lines onto its declared overrides.

        Returns:
            The changed requirement lines, or the first read failure.

        """
        result = r[Mapping[str, str]]
        inputs = u.Infra.load_codegen_inputs(project_root)
        if inputs.failure:
            return result.from_failure(inputs)
        pyproject = project_root / c.PYPROJECT_FILENAME
        payload = u.Cli.toml_read_json(pyproject)
        if payload.failure:
            return result.from_failure(payload)
        tables = [
            (u.Cli.toml_mapping_path(payload.value, path) or {}).get(key)
            for path, key in cls._rewritable_arrays(payload.value, constraints=False)
        ]
        lines = [
            line
            for items in tables
            for line in (items if isinstance(items, list) else [])
            if isinstance(line, str)
        ]
        declared_lines = [
            line
            for line in inputs.value.spec.toolchain.uv_override_dependencies
            if isinstance(line, str)
        ]
        try:
            declared = {
                canonicalize_name(override.name): override.url
                for override in map(Requirement, declared_lines)
                if override.url is not None
            }
            parsed_lines = [(line, Requirement(line)) for line in lines]
        except InvalidRequirement as exc:
            return result.fail(f"{pyproject}: invalid requirement: {exc}")
        planned: dict[str, str] = {}
        for line, parsed in parsed_lines:
            reference = declared.get(canonicalize_name(parsed.name))
            if reference is None or parsed.url == reference:
                continue
            parsed.url = reference
            parsed.specifier = SpecifierSet()
            planned[line] = str(parsed)
        return result.ok(planned)

    @classmethod
    def _admit_project(
        cls,
        project_root: Path,
        workspace_names: frozenset[str],
        scope: tuple[p.Cli.CommandRunner, Path, Path],
        violations: list[str],
        plans: dict[Path, Mapping[str, str]],
    ) -> p.Result[bool]:
        """Release or report one project's authored requirements.

        Returns:
            Success after recording the project's plan, or the first failure.

        """
        result = r[bool]
        pyproject = project_root / c.PYPROJECT_FILENAME
        read = cls._declarations(pyproject, workspace_names)
        if read.failure:
            return result.from_failure(read)
        owned, registry = read.value
        violations.extend(cls._managed_violations(pyproject, registry))
        refused = cls._refused(scope, registry)
        if refused.failure:
            return result.from_failure(refused)
        released: dict[str, str] = {}
        for (section, line, name), reason in refused.value:
            if name in owned and section != c.Infra.UV_CONSTRAINT_DEPENDENCIES_SECTION:
                released[line] = u.Infra.bounded_requirement(line, owned[name], None)
                continue
            violations.append(
                f"{pyproject}: {line} [{section}]; owner: "
                f"{cls._owner(line, pyproject, section)}\n{reason}",
            )
        if released:
            plans[pyproject] = released
        return result.ok(value=True)

    @classmethod
    def record_bounds(
        cls,
        request: p.Infra.WorkspaceRequest,
    ) -> p.Result[bool]:
        """Write every upg-owned bound from its project's resolved ``uv.lock``.

        Returns:
            Success once each owned bound equals its locked version, or the
            first read or lock-shape failure.

        """
        root = cls._runtime_root(request)
        if root.failure:
            return r[bool].from_failure(root)
        plans: dict[Path, Mapping[str, str]] = {}
        governed = u.Infra.governed_project_roots(root.value)
        names = cls._workspace_distribution_names(governed)
        if names.failure:
            return r[bool].from_failure(names)
        for project_root in governed:
            planned = cls._locked_bounds(project_root, names.value)
            if planned.failure:
                return r[bool].from_failure(planned)
            if planned.value:
                plans[project_root / c.PYPROJECT_FILENAME] = planned.value
        return cls._published(plans, "written from the resolved lock")

    @staticmethod
    def _runtime_root(request: p.Infra.WorkspaceRequest) -> p.Result[Path]:
        """Elect the runtime root whose governed projects upg resolves.

        Returns:
            The runtime root, or the election failure.

        """
        return FlextInfraWorkspaceDetector.resolution_context(
            request.repository_root
        ).map(lambda context: context.runtime_root)

    @classmethod
    def _locked_bounds(
        cls,
        project_root: Path,
        workspace_names: frozenset[str],
    ) -> p.Result[Mapping[str, str]]:
        """Plan one project's upg-owned bounds from its own ``uv.lock``.

        Returns:
            The changed requirement lines, or the first read or lock failure.

        """
        result = r[Mapping[str, str]]
        pyproject = project_root / c.PYPROJECT_FILENAME
        read = cls._declarations(pyproject, workspace_names)
        if read.failure:
            return result.from_failure(read)
        owned, registry = read.value
        targets = [
            (line, name, owned[name])
            for section, line, name in registry
            if name in owned and section != c.Infra.UV_CONSTRAINT_DEPENDENCIES_SECTION
        ]
        if not targets:
            return result.ok({})
        lock_path = project_root / c.Infra.UV_LOCK_FILENAME
        document = u.Cli.toml_read_json(lock_path)
        if document.failure:
            return result.from_failure(document)
        try:
            lock = u.Cli.config_decode(
                document.value, m.Infra.LockedEnvironment, source_path=lock_path
            )
        except m.ValidationError as exc:
            return result.fail(str(exc))
        planned: dict[str, str] = {}
        for line, name, operator in targets:
            versions = sorted({
                package.version for package in lock.package if package.name == name
            })
            if len(versions) != 1:
                return result.fail(
                    f"{lock_path}: upg-owned {name} must lock exactly one "
                    f"version, found {versions or 'none'}",
                )
            bounded = u.Infra.bounded_requirement(line, operator, versions[0])
            if bounded != line:
                planned[line] = bounded
        return result.ok(planned)

    @staticmethod
    def _declarations(
        pyproject: Path,
        workspace_names: frozenset[str],
    ) -> p.Result[tuple[Mapping[str, str], Sequence[tuple[str, str, str]]]]:
        """Read one pyproject's upg record and its registry requirements.

        Direct references, ``[tool.uv.sources]`` names and the governed
        workspace members resolve outside the index and its cooldown and are
        skipped; a bare member requirement is a workspace edge, not a release.

        Returns:
            The owned ``name -> operator`` record and the unique
            ``(section, requirement, name)`` registry requirements.

        """
        result = r[tuple[Mapping[str, str], Sequence[tuple[str, str, str]]]]
        payload = u.Cli.toml_read_json(pyproject)
        if payload.failure:
            return result.from_failure(payload)
        record = u.validate_value(
            m.Infra.UpgBounds,
            u.Cli.toml_mapping_path(payload.value, c.Infra.UPG_BOUNDS_TABLE) or {},
        )
        if record.failure:
            return result.from_failure(record)
        owned = {
            u.Infra.dep_name(name) or name: operator
            for names, operator in (
                (record.value.floors, c.Infra.UPG_FLOOR_OPERATOR),
                (record.value.pins, c.Infra.UPG_PIN_OPERATOR),
            )
            for name in names
        }
        if len(owned) != len(record.value.floors) + len(record.value.pins):
            return result.fail(
                f"{pyproject}: [tool.flext.upg] names a distribution twice",
            )
        uv_table = (
            u.Cli.toml_mapping_path(payload.value, (c.Infra.TOOL, c.Infra.UV)) or {}
        )
        sourced = workspace_names | frozenset(
            u.Infra.dep_name(name) or name
            for name in u.Cli.toml_mapping_child(uv_table, c.Infra.UV_SOURCES_KEY) or {}
        )
        registry: dict[str, tuple[str, str, str]] = {}
        for path, key in u.Infra.requirement_arrays(payload.value):
            items = (u.Cli.toml_mapping_path(payload.value, path) or {}).get(key, [])
            lines = (
                [line for line in items if isinstance(line, str)]
                if isinstance(items, list)
                else []
            )
            for line in lines:
                name = u.Infra.registry_requirement_name(line, sourced)
                if name is not None and line not in registry:
                    registry[line] = (".".join((*path, key)), line, name)
        return result.ok((owned, tuple(registry.values())))

    @staticmethod
    def _workspace_distribution_names(
        project_roots: Sequence[Path],
    ) -> p.Result[frozenset[str]]:
        """Return the canonical names of every governed workspace member.

        A bare requirement on one of these names is a workspace edge; it never
        resolves from the package registry and so never enters the cooldown.

        Returns:
            The canonical member names, or the first pyproject failure.

        """
        result = r[frozenset[str]]
        names: set[str] = set()
        for project_root in project_roots:
            pyproject = project_root / c.PYPROJECT_FILENAME
            payload = u.Cli.toml_read_json(pyproject)
            if payload.failure:
                return result.from_failure(payload)
            project_name = u.Infra.project_name_from_payload(pyproject, payload.value)
            canonical = u.Infra.dep_name(project_name)
            if canonical:
                names.add(canonical)
        return result.ok(frozenset(names))

    @classmethod
    def _refused(
        cls,
        scope: tuple[p.Cli.CommandRunner, Path, Path],
        registry: Sequence[tuple[str, str, str]],
    ) -> p.Result[Sequence[tuple[tuple[str, str, str], str]]]:
        """Ask native uv, under the project's own cooldown, which lines it refuses.

        One resolution of every line admits the common case; only when it
        fails is each line resolved alone, so every refusal is named at once.

        Returns:
            Each refused requirement with uv's own explanation, or the first
            execution failure.

        """
        result = r[Sequence[tuple[tuple[str, str, str], str]]]
        if not registry:
            return result.ok(())
        bulk = cls._compiled(scope, [line for _, line, _ in registry])
        if bulk.failure or bulk.value.exit_code == 0:
            return result.from_failure(bulk) if bulk.failure else result.ok(())
        refused: list[tuple[tuple[str, str, str], str]] = []
        for entry in registry:
            alone = cls._compiled(scope, [entry[1]])
            if alone.failure:
                return result.from_failure(alone)
            if alone.value.exit_code != 0:
                refused.append((entry, alone.value.stderr.strip()))
        return result.ok(tuple(refused))

    @staticmethod
    def _compiled(
        scope: tuple[p.Cli.CommandRunner, Path, Path],
        lines: Sequence[str],
    ) -> p.Result[p.Cli.CommandOutput]:
        """Resolve requirement lines without dependencies through native uv.

        Returns:
            uv's own outcome, or the execution failure.

        """
        runner, uv, project_root = scope
        return runner.run(
            (
                str(uv),
                *c.Infra.UV_COOLDOWN_COMPILE_ARGUMENTS,
                "--python-version",
                config.Infra.codegen.toolchain.python_version,
                "-",
            ),
            m.Cli.RunRequest(
                cwd=project_root,
                timeout=c.Infra.TIMEOUT_LONG,
                check=False,
                input_data="\n".join(lines),
            ),
        )

    @staticmethod
    def _managed_violations(
        pyproject: Path,
        registry: Sequence[tuple[str, str, str]],
    ) -> Sequence[str]:
        """Name every dev-group pin of a FLEXT-managed tool.

        The SSOT ``Infra.codegen.scaffold.project.dev`` owns those tools'
        floors and ``make upg`` resolves them; a consumer pin freezes a tool
        the SSOT keeps moving.

        Returns:
            One violation per pinned managed tool.

        """
        managed = tuple(config.Infra.codegen.scaffold.project.dev)
        names = {u.Infra.dep_name(line): line for line in managed}
        dev = f"{c.Infra.DEPENDENCY_GROUPS}.{c.Infra.DEV}"
        return tuple(
            f"{pyproject}: {line} [{section}] pins the FLEXT-managed {name} "
            f"({names[name]}); owner: flext-infra config "
            "Infra.codegen.scaffold.project.dev"
            for section, line, name in registry
            if section == dev
            and name in names
            and line not in managed
            and u.Infra.pinned_requirement(line)
        )

    @staticmethod
    def _owner(line: str, pyproject: Path, section: str) -> str:
        """Name the owner that must change one refused requirement line.

        Returns:
            The FLEXT SSOT key that projects the line, or its authored location.

        """
        codegen = config.Infra.codegen
        if line in codegen.scaffold.project.dev:
            return "flext-infra config Infra.codegen.scaffold.project.dev"
        if line in codegen.toolchain.uv_constraint_dependencies:
            return (
                "flext-infra config Infra.codegen.toolchain.uv_constraint_dependencies"
            )
        return f"authored in {pyproject} [{section}]"

    @staticmethod
    def _rewritable_arrays(
        payload: t.JsonMapping,
        *,
        constraints: bool,
    ) -> Sequence[tuple[tuple[str, ...], str]]:
        """Return the requirement arrays a plan may rewrite.

        Override binding passes ``constraints=False``: constraints carry
        floors only and generation never binds them to a direct reference.

        Returns:
            ``(table path, key)`` pairs, ending with the UV override array.

        """
        return (
            *(
                (path, key)
                for path, key in u.Infra.requirement_arrays(payload)
                if constraints or key != c.Infra.UV_CONSTRAINT_DEPENDENCIES_KEY
            ),
            c.Infra.UV_OVERRIDE_DEPENDENCIES_ARRAY,
        )

    @classmethod
    def _published(
        cls,
        plans: Mapping[Path, Mapping[str, str]],
        reason: str,
        *,
        constraints: bool = True,
    ) -> p.Result[bool]:
        """Rewrite each planned requirement line in place, one file at a time.

        Returns:
            Success once every plan is written, or the first write failure.

        """
        for pyproject, rewrites in plans.items():
            document = u.Cli.toml_read_document(pyproject)
            payload = u.Cli.toml_read_json(pyproject)
            if document.failure or payload.failure:
                return r[bool].from_failure(document if document.failure else payload)
            for path, key in cls._rewritable_arrays(
                payload.value, constraints=constraints
            ):
                items = (u.Cli.toml_mapping_path(payload.value, path) or {}).get(key)
                if not isinstance(items, list) or not any(
                    item in rewrites for item in items if isinstance(item, str)
                ):
                    continue
                container = u.Cli.toml_table_path(document.value, path)
                if container is None:
                    return r[bool].fail(
                        f"{pyproject}: [{'.'.join(path)}] is not a TOML table",
                    )
                if not all(isinstance(i, str) for i in items):
                    # Include-group and scoped-override tables stay; only
                    # requirement strings move.
                    _ = u.Cli.toml_sync_value(
                        container,
                        key,
                        [
                            rewrites.get(item, item) if isinstance(item, str) else item
                            for item in items
                        ],
                    )
                    continue
                _ = u.Cli.toml_sync_string_list(
                    container,
                    key,
                    [rewrites.get(str(item), str(item)) for item in items],
                )
            written = u.Cli.toml_write_document(pyproject, document.value)
            if written.failure:
                return written
            for old, new in rewrites.items():
                u.Cli.info(f"upg: {pyproject}: {old} -> {new} ({reason})")
        return r[bool].ok(value=True)


__all__: tuple[str, ...] = ("FlextInfraCooldownAdmission",)
