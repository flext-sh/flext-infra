"""Preserve live CUSTOM project keys and unmanaged tool tables over renders.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Sequence
from difflib import SequenceMatcher
from pathlib import Path
from typing import cast

from flext_cli import u
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

import flext_infra
from flext_infra import _typings, _utilities, c, m, p, r, t
from flext_infra._utilities import FlextInfraUtilitiesDependencies, _pyproject


class FlextInfraUtilitiesPyprojectOverlay:
    """Merge one rendered pyproject with its live CUSTOM surface."""

    _PACKAGE_DERIVED_KEYS: tuple[str, ...] = (
        c.Infra.NAME,
        "description",
        c.Infra.DEPENDENCIES,
        "scripts",
        "entry-points",
    )
    """``[project]`` keys that an unpackaged render owns over the live values."""

    @staticmethod
    def _render_is_unpackaged(rendered: t.JsonMapping) -> bool:
        """Report whether the render declares an unpackaged uv project.

        Returns:
            Whether ``tool.uv.package`` is ``false`` in the render.

        """
        tool = u.Cli.toml_mapping_child(rendered, c.Infra.TOOL) or {}
        return (u.Cli.toml_mapping_child(tool, "uv") or {}).get("package") is False

    @staticmethod
    def _validated_requirement_lists(
        project: t.JsonMapping,
        live_project: t.JsonMapping,
        key: str,
    ) -> p.Result[tuple[Sequence[str], Sequence[str]]]:
        """Validate generated and CUSTOM runtime dependency lists once.

        Returns:
            The resulting ``(required, custom)`` requirement lists.

        """
        validated_required: p.Result[Sequence[str]] = u.validate_value(
            _typings.FlextInfraTypesAdapters.STR_SEQ,
            project.get(key, []),
            strict=True,
        )
        if validated_required.failure:
            return r[tuple[Sequence[str], Sequence[str]]].fail_op(
                "validate runtime dependencies",
                validated_required.error,
            )
        validated_custom: p.Result[Sequence[str]] = u.validate_value(
            _typings.FlextInfraTypesAdapters.STR_SEQ,
            live_project.get(key, []),
            strict=True,
        )
        if validated_custom.failure:
            return r[tuple[Sequence[str], Sequence[str]]].fail_op(
                "validate runtime dependencies",
                validated_custom.error,
            )
        return r[tuple[Sequence[str], Sequence[str]]].ok(
            (validated_required.value, validated_custom.value),
        )

    @staticmethod
    def _merged_requirements(
        required: Sequence[str],
        custom: Sequence[str],
    ) -> list[t.JsonValue]:
        """Merge CUSTOM runtime requirements under the generated ownership order.

        Profiles own same-name requirements. CUSTOM requirements retain full
        specs, including distinct markers for one name. Conformance uses this
        same order: overlay must not move generated requirements ahead of
        preserved custom ones.

        Returns:
            The resulting ``list[t.JsonValue]``.

        """
        owned_names = {
            FlextInfraUtilitiesDependencies.dep_name(item) for item in required
        }
        # The list display widens the sorted ``str`` items to the JSON value
        # list the caller stores, in the single pass that materializes them.
        return [
            *sorted(
                dict.fromkeys((
                    *required,
                    *(
                        item
                        for item in custom
                        if FlextInfraUtilitiesDependencies.dep_name(item)
                        not in owned_names
                    ),
                )),
                key=(
                    _pyproject.FlextInfraUtilitiesPyprojectRequirements
                ).dependency_order_key,
            ),
        ]

    @classmethod
    def _overlay_project_surface(
        cls,
        merged: t.MutableJsonMapping,
        live_payload: t.JsonMapping | None,
        project_keys: Sequence[str],
    ) -> p.Result[t.JsonDict]:
        """Overlay every declared CUSTOM project key onto the merged document.

        Existing metadata owns omitted CUSTOM keys as well as provided values;
        only a new project receives those scaffold defaults.

        Returns:
            The resulting ``p.Result[t.JsonDict]``.

        """
        rendered_project = u.Cli.toml_mapping_child(merged, c.Infra.PROJECT) or {}
        live_project = (
            u.Cli.toml_mapping_child(live_payload, c.Infra.PROJECT)
            if live_payload is not None
            else None
        )
        if live_project is None:
            return r[t.JsonDict].ok(dict(rendered_project))
        project = dict(live_project)
        project.update(
            (key, value)
            for key, value in rendered_project.items()
            if key not in project_keys
        )
        if c.Infra.DEPENDENCIES in project_keys:
            validated = cls._validated_requirement_lists(
                rendered_project,
                live_project,
                c.Infra.DEPENDENCIES,
            )
            if validated.failure:
                return r[t.JsonDict].from_failure(validated)
            required, custom = validated.value
            project[c.Infra.DEPENDENCIES] = cls._merged_requirements(required, custom)
        if cls._render_is_unpackaged(merged):
            # An unpackaged project owns no package: the identity and the
            # requirements and console scripts a former package left in the live
            # table are the render's, so a converted repository converges.
            for key in cls._PACKAGE_DERIVED_KEYS:
                if key in rendered_project:
                    project[key] = rendered_project[key]
                else:
                    project.pop(key, None)
        return r[t.JsonDict].ok(project)

    @staticmethod
    def sync_member_dev_provenance(
        document: t.Cli.TomlDocument,
        *,
        custom: Sequence[str | p.Infra.DependencyGroupInclude],
        group: str = str(c.Infra.DEV),
    ) -> None:
        """Tag generated additions in the existing dev group, not another registry."""
        groups = u.Cli.toml_ensure_table(document, c.Infra.DEPENDENCY_GROUPS)
        group = (
            _pyproject.FlextInfraUtilitiesPyprojectRequirements
        ).dependency_group_name(
            groups,
            group,
        )
        values = (
            _pyproject.FlextInfraUtilitiesPyprojectRequirements
        ).read_dependency_group(
            groups,
            group,
        )
        if not values:
            return
        custom_values = frozenset(custom)
        generated = u.Cli.toml_array(()).multiline(multiline=False)
        for value in values:
            generated.add_line(
                (
                    value
                    if isinstance(value, str)
                    else value.model_dump(mode="json", by_alias=True)
                ),
                comment=(
                    None
                    if not isinstance(value, str) or value in custom_values
                    else c.Infra.MEMBER_DEV_PROVENANCE
                ),
            )
        generated.add_line(indent="")
        groups[group] = generated

    @staticmethod
    def _overlay_dev_group(
        merged: t.MutableJsonMapping,
        live_payload: t.JsonMapping,
        live: str | None,
    ) -> p.Result[bool]:
        """Preserve CUSTOM environment additions before conformance floors.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        rendered_groups = dict(
            u.Cli.toml_mapping_child(merged, c.Infra.DEPENDENCY_GROUPS) or {},
        )
        live_groups = (
            u.Cli.toml_mapping_child(live_payload, c.Infra.DEPENDENCY_GROUPS) or {}
        )
        groups = dict(rendered_groups)
        project = u.Cli.toml_mapping_child(merged, c.Infra.PROJECT) or {}
        name = project.get(c.Infra.NAME)
        is_root = isinstance(name, str) and canonicalize_name(
            name
        ) == canonicalize_name(c.Infra.PKG_ROOT)
        fleet_suppliers = (
            set()
            if is_root
            else {
                canonicalize_name(Requirement(item).name)
                for item in flext_infra.config.Infra.codegen.scaffold.project.required_flext_dev
            }
        )
        for name, entries in live_groups.items():
            authored_name = (
                _pyproject.FlextInfraUtilitiesPyprojectRequirements
            ).dependency_group_name(
                tuple(live_groups),
                name,
            )
            previous = (
                _pyproject.FlextInfraUtilitiesPyprojectRequirements
            ).dependency_group_name(
                tuple(groups),
                authored_name,
            )
            if previous != authored_name:
                groups.pop(previous, None)
            groups[authored_name] = entries
        for group in (str(c.Infra.DEV), c.Infra.DependencyGroup.CODEGEN):
            selected = (
                _pyproject.FlextInfraUtilitiesPyprojectRequirements
            ).dependency_group_name(
                tuple(groups),
                str(group),
            )
            custom = (
                _pyproject.FlextInfraUtilitiesPyprojectRequirements
            ).custom_dev_additions(
                live_payload,
                live,
                group=group,
            )
            if custom.failure:
                return r[bool].from_failure(custom)
            custom_entries = tuple(
                item
                for item in custom.value
                if not (
                    isinstance(item, str)
                    and canonicalize_name(Requirement(item).name) in fleet_suppliers
                )
            )
            if group == c.Infra.DependencyGroup.CODEGEN:
                required = u.validate_value(
                    m.Infra.DependencyGroupEntries,
                    rendered_groups.get(
                        (
                            _pyproject.FlextInfraUtilitiesPyprojectRequirements
                        ).dependency_group_name(
                            tuple(rendered_groups),
                            str(group),
                        ),
                        (),
                    ),
                    strict=True,
                )
                if required.failure:
                    return r[bool].from_failure(required)
                requirements = _pyproject.FlextInfraUtilitiesPyprojectRequirements
                merged_entries = requirements.merge_dependency_group_entries(
                    required.value.root,
                    custom_entries,
                )
                groups[selected] = (
                    _pyproject.FlextInfraUtilitiesPyprojectRequirements
                ).dependency_group_wire(
                    merged_entries,
                )
            else:
                groups[selected] = (
                    _pyproject.FlextInfraUtilitiesPyprojectRequirements
                ).dependency_group_wire(
                    custom_entries,
                )
        validated = u.validate_value(
            m.Infra.DependencyGroupDeclarations,
            {"dependency-groups": groups},
        )
        if validated.failure:
            return r[bool].from_failure(validated)
        merged[c.Infra.DEPENDENCY_GROUPS] = groups
        return r[bool].ok(value=True)

    @classmethod
    def _overlay_tool_subtree(
        cls,
        rendered: t.JsonMapping,
        live: t.JsonMapping,
        prefix: tuple[str, ...],
        managed: Sequence[tuple[str, ...]],
    ) -> t.JsonDict:
        """Merge CUSTOM siblings of one tool subtree over its rendered form.

        An ancestor of an owned table exists only when the render declares it
        or a CUSTOM descendant survives; an empty ancestor would pin a table
        position the generator does not own and break the fixed point.

        Returns:
            The merged subtree.

        """
        merged: t.JsonDict = dict(rendered)
        for key, value in live.items():
            path = (*prefix, key)
            if any(path[: len(owned)] == owned for owned in managed):
                continue
            if not any(owned[: len(path)] == path for owned in managed):
                merged[key] = value
                continue
            rendered_child = u.Cli.toml_mapping_child(rendered, key)
            child = cls._overlay_tool_subtree(
                rendered_child or {},
                u.Cli.toml_mapping_child(live, key) or {},
                path,
                managed,
            )
            if child or rendered_child is not None:
                merged[key] = child
        return merged

    @classmethod
    def _overlay_tool_tables(
        cls,
        merged: t.MutableJsonMapping,
        live_payload: t.JsonMapping,
        tool_tables: Sequence[str],
    ) -> None:
        """Preserve CUSTOM siblings without merging into an owned table subtree."""
        rendered_tool = u.Cli.toml_mapping_child(merged, c.Infra.TOOL)
        tool = cls._overlay_tool_subtree(
            rendered_tool or {},
            u.Cli.toml_mapping_child(live_payload, c.Infra.TOOL) or {},
            (),
            tuple(tuple(table.split(".")) for table in tool_tables),
        )
        if tool or rendered_tool is not None:
            merged[c.Infra.TOOL] = tool

    @staticmethod
    def _drop_package_declaration(merged: t.MutableJsonMapping) -> None:
        """Remove the documentation package a former package left in the live table."""
        tool = u.Cli.toml_mapping_child(merged, c.Infra.TOOL) or {}
        flext = u.Cli.toml_mapping_child(tool, "flext") or {}
        docs = u.Cli.toml_mapping_child(flext, "docs") or {}
        if "package_name" in docs:
            merged[c.Infra.TOOL] = {
                **tool,
                "flext": {
                    **flext,
                    "docs": {k: v for k, v in docs.items() if k != "package_name"},
                },
            }

    @staticmethod
    def _align_overlay_dev_items(
        array: t.Cli.TomlArray,
        current: Sequence[str | p.Infra.DependencyGroupInclude],
        expected: Sequence[str | p.Infra.DependencyGroupInclude],
    ) -> None:
        """Keep native occurrences while applying the overlay's ordered values."""
        before = tuple(
            (True, item) if isinstance(item, str) else (False, item.include_group)
            for item in current
        )
        after = tuple(
            (True, item) if isinstance(item, str) else (False, item.include_group)
            for item in expected
        )
        for action, start, end, first, last in reversed(
            SequenceMatcher(a=before, b=after, autojunk=False).get_opcodes()
        ):
            if action == "equal":
                continue
            del array[start:end]
            for item in reversed(expected[first:last]):
                array.insert(
                    start,
                    item
                    if isinstance(item, str)
                    else item.model_dump(mode="json", by_alias=True),
                )

    @classmethod
    def _repair_overlay_dev_provenance(
        cls,
        document: t.Cli.TomlDocument,
        payload: t.JsonMapping,
    ) -> None:
        """Remove owned occurrences before synchronization can move their metadata."""
        requirements = _pyproject.FlextInfraUtilitiesPyprojectRequirements
        groups = u.Cli.toml_table_child(document, c.Infra.DEPENDENCY_GROUPS)
        if groups is None:
            return
        expected = u.Cli.toml_mapping_child(payload, c.Infra.DEPENDENCY_GROUPS) or {}
        for group in (str(c.Infra.DEV), c.Infra.DependencyGroup.CODEGEN):
            name = requirements.dependency_group_name(groups, str(group))
            if name not in groups:
                continue
            comments = u.Cli.toml_array_item_comments(groups, name)
            array = cast("t.Cli.TomlArray", u.Cli.toml_item_child(groups, name))
            values = requirements.read_dependency_group(groups, name)
            for index in reversed(range(len(values))):
                if (
                    isinstance(values[index], str)
                    and comments[index].removeprefix("#").strip()
                    == c.Infra.MEMBER_DEV_PROVENANCE
                ):
                    del array[index]
            cls._align_overlay_dev_items(
                array,
                requirements.read_dependency_group(groups, name),
                requirements.dependency_group_entries(
                    expected.get(
                        requirements.dependency_group_name(tuple(expected), str(group)),
                        [],
                    )
                ),
            )

    @classmethod
    def overlay_preserved(
        cls,
        rendered: str,
        live: str | None,
        *,
        preserve_project_keys: Sequence[str] | None = None,
        managed_tool_tables: Sequence[str] | None = None,
    ) -> p.Result[str]:
        """Keep live CUSTOM project keys and unmanaged tool tables.

        Returns:
            The resulting ``p.Result[str]``.

        """
        spec = _utilities.FlextInfraUtilitiesManagedConflicts.pyproject_managed_file()
        if spec.failure:
            return r[str].from_failure(spec)
        project_keys = (
            spec.value.preserve_project_keys
            if preserve_project_keys is None
            else preserve_project_keys
        )
        tool_tables = (
            spec.value.managed_tool_tables
            if managed_tool_tables is None
            else managed_tool_tables
        )
        rendered_payload = u.Cli.toml_mapping_from_text_result(rendered)
        # The complete merged payload owns removals; the native source retains
        # unchanged CUSTOM items, including their comments and literal style.
        empty_payload: t.JsonMapping = {}
        live_payload = (
            u.Cli.toml_mapping_from_text_result(live)
            if live is not None
            else r[t.JsonMapping].ok(empty_payload)
        )
        for label, payload in (
            ("rendered", rendered_payload),
            ("live", live_payload),
        ):
            if payload.failure:
                return r[str].fail(
                    f"{label} pyproject is not valid TOML: {payload.error}",
                    error_code=payload.error_code,
                    error_data=payload.error_data,
                    exception=payload.exception,
                )
        merged = dict(rendered_payload.value)
        project = cls._overlay_project_surface(
            merged,
            live_payload.value if live is not None else None,
            project_keys,
        )
        if project.failure:
            return r[str].from_failure(project)
        merged[c.Infra.PROJECT] = project.value
        dev = cls._overlay_dev_group(merged, live_payload.value, live)
        if dev.failure:
            return r[str].from_failure(dev)
        cls._overlay_tool_tables(merged, live_payload.value, tool_tables)
        if cls._render_is_unpackaged(merged):
            cls._drop_package_declaration(merged)
        document = u.Cli.toml_read_document(
            Path(c.PYPROJECT_FILENAME),
            source=rendered if live is None else live,
        )
        if document.failure:
            return r[str].from_failure(document)
        cls._repair_overlay_dev_provenance(document.value, merged)
        u.Cli.toml_sync_document_values(document.value, merged, prune=True)
        return r[str].ok(u.Cli.toml_dumps(document.value))


__all__: list[str] = ["FlextInfraUtilitiesPyprojectOverlay"]
