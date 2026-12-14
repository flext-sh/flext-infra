"""Render one canonical pyproject and resolve its typed template context.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping, MutableMapping, Sequence
from typing import TYPE_CHECKING

from flext_infra import _typings, c, m, p, r, t, u
from flext_infra.deps._modernizer import FlextInfraPyprojectModernizerDocument
from flext_infra.deps.phases import (
    FlextInfraConsolidateGroupsPhase,
    FlextInfraToolTablesPhase,
)

if TYPE_CHECKING:
    from pathlib import Path


class FlextInfraPyprojectModernizerTooling(FlextInfraPyprojectModernizerDocument):
    """Conform in-memory pyproject sources and derive template runtime values."""

    def conform_source(
        self,
        source: str,
        *,
        path: Path,
        format_source: bool = True,
        topology: p.Infra.PyprojectDeclaredTopology,
        codegen: p.Infra.CodegenConfigSpec,
    ) -> p.Result[str]:
        """Return one canonical pyproject using the same phases as workspace apply.

        An atomic scaffold declares future roots before they exist on disk.
        Pyrefly combines those declarations with the canonical inventory of
        existing owned Python sources; a scaffold declaration cannot hide them.

        Returns:
            One canonical pyproject using the same phases as workspace apply.

        """
        parsed = self._read_document_state(path, source=source)
        if parsed.failure:
            return r[str].from_failure(parsed)
        conformed = self._conformed_document_state(
            parsed.value, topology=topology, codegen=codegen
        )
        if conformed.failure:
            return r[str].from_failure(conformed)
        state, changes = conformed.value
        rendered = self._render_document_state(
            state,
            changes,
            skip_comments=False,
            format_source=format_source,
        )
        if rendered.failure:
            return r[str].from_failure(rendered)
        return r[str].ok(state.rendered)

    def _conformed_document_state(
        self,
        state: p.Infra.PyprojectDocumentState,
        *,
        topology: p.Infra.PyprojectDeclaredTopology,
        codegen: p.Infra.CodegenConfigSpec,
        tool_config: p.Infra.ToolConfigDocument | None = None,
        source_project: p.Infra.RopeProject | None = None,
    ) -> p.Result[tuple[p.Infra.PyprojectDocumentState, Sequence[str]]]:
        """Apply canonical phases before a consumer chooses rendering.

        Returns:
            The validated document state and its phase changes.

        """
        result_type = r[tuple[p.Infra.PyprojectDocumentState, Sequence[str]]]
        canonical_dev = u.Infra.canonical_dev_dependencies_from_payload(state.payload)
        changes = (
            *self._normalize_build_payload(state.payload),
            *FlextInfraConsolidateGroupsPhase().apply_payload(
                state.payload, canonical_dev
            ),
            *self._apply_document_phases(
                state,
                topology=topology,
                codegen=codegen,
                tool_config=tool_config,
                source_project=source_project,
            ),
        )
        return result_type.ok((state, changes))

    def resolve_tooling_context(
        self,
        request: p.Infra.ToolingContextRequest,
        *,
        source_project: p.Infra.RopeProject | None = None,
    ) -> p.Result[m.Infra.ToolingRuntimeContext]:
        """Resolve typed Jinja values from the seed conformed to one topology.

        Returns:
            The resulting ``p.Result[m.Infra.ToolingRuntimeContext]``.

        """
        result_type = r[m.Infra.ToolingRuntimeContext]
        selected = u.Infra.load_tooling_inputs(
            request.path.parent, source_project=source_project
        )
        if selected.failure:
            return result_type.from_failure(selected)
        tool_config = selected.value.document
        conformed = self._conformed_seed_payload(
            request,
            tool_config=tool_config,
            source_project=source_project,
        )
        if conformed.failure:
            return result_type.from_failure(conformed)
        payload = conformed.value
        project_dir = request.path.parent
        deptry = u.Cli.toml_mapping_ensure_path(payload, (c.Infra.TOOL, "deptry"))
        deptry["known_first_party"] = list(
            FlextInfraToolTablesPhase.deptry_first_party_namespaces(
                path=project_dir,
                planned_sources=tuple(request.planned_sources),
                repository_namespace_packages=request.topology.repository_namespace_packages,
                source_project=source_project,
            ),
        )
        return self.tooling_context_from_payload(
            payload,
            project_kind=self._project_kind(
                request.path, payload, request.topology.project_kind
            ),
            tool_config=tool_config,
            sources=selected.value.sources,
        )

    @staticmethod
    def tooling_configuration(
        tool_options: Mapping[str, t.JsonMapping],
    ) -> p.Result[str]:
        """Serialize declared native tables through one ordered TOML boundary.

        Returns:
            Native TOML with recursively ordered keys and unchanged array order.

        """
        document = u.Cli.toml_document()
        for table_path, options in sorted(tool_options.items()):
            table = u.Cli.toml_ensure_path(
                document, (c.Infra.TOOL, *table_path.split("."))
            )
            for key, value in sorted(options.items()):
                table[key] = u.Cli.toml_item_from_json_value(value, sort_keys=True)
        return r[str].ok(u.Cli.toml_dumps(document))

    @classmethod
    def tooling_context_from_payload(
        cls,
        payload: t.MutableJsonMapping,
        *,
        project_kind: str,
        tool_config: p.Infra.ToolConfigDocument,
        sources: tuple[p.Cli.AtomicFileState, ...] = (),
    ) -> p.Result[m.Infra.ToolingRuntimeContext]:
        """Project every declared table from one conformed native document.

        Returns:
            One synchronized configuration fragment and its native table views.

        """
        result_type = r[m.Infra.ToolingRuntimeContext]
        options: MutableMapping[str, t.JsonMapping] = {}
        for table_path in tool_config.settings:
            table = u.Cli.toml_mapping_path(
                payload, (c.Infra.TOOL, *table_path.split("."))
            )
            if table is None:
                error = ValueError(f"conformed tool table is absent: {table_path}")
                return result_type.fail(str(error), exception=error)
            options[table_path] = table
        configuration = cls.tooling_configuration(options)
        if configuration.failure:
            return result_type.from_failure(configuration)
        return result_type.ok(
            m.Infra.ToolingRuntimeContext.model_validate({
                "project_kind": project_kind,
                "configuration": configuration.value,
                "tool_options": options,
                "sources": sources,
                "document": tool_config,
            })
        )

    def _live_dev_dependencies(self, path: Path) -> p.Result[Sequence[str]]:
        """Collect the live dev groups plus canonical dev dependencies.

        Returns:
            The resulting merged live dev dependency sequence.

        """
        if not path.is_file():
            return r[Sequence[str]].ok(())
        live_state = self._read_document_state(path)
        if live_state.failure:
            return r[Sequence[str]].from_failure(live_state)
        groups = (
            u.Cli.toml_mapping_child(
                live_state.value.payload,
                c.Infra.DEPENDENCY_GROUPS,
            )
            or {}
        )
        group_dev = u.validate_value(
            _typings.FlextInfraTypesAdapters.STR_SEQ,
            groups.get(c.Infra.DEV, []),
            strict=True,
        )
        if group_dev.failure:
            return r[Sequence[str]].fail_op(
                "validate live dev dependencies",
                group_dev.error,
            )
        return r[Sequence[str]].ok((
            *group_dev.value,
            *u.Infra.canonical_dev_dependencies_from_payload(
                live_state.value.payload,
            ),
        ))

    def _conformed_seed_payload(
        self,
        request: p.Infra.ToolingContextRequest,
        *,
        tool_config: p.Infra.ToolConfigDocument,
        source_project: p.Infra.RopeProject | None = None,
    ) -> p.Result[t.MutableJsonMapping]:
        """Conform a seeded native document before projecting its managed tables.

        Returns:
            The conformed document carrying every native tool table.

        """
        result_type = r[t.MutableJsonMapping]
        declaration = u.Infra.load_repository_declaration_inputs(request.path.parent)
        if declaration.failure:
            return result_type.from_failure(declaration)
        live_dev_result = self._live_dev_dependencies(request.path)
        if live_dev_result.failure:
            return result_type.from_failure(live_dev_result)
        live_dev = live_dev_result.value
        docs_seed: t.JsonMapping = (
            {}
            if request.package_name is None
            else {
                c.Infra.TOOL: {
                    "flext": {"docs": {"package_name": request.package_name}}
                }
            }
        )
        # Seed only the target's requirements before deriving analyzer ownership.
        seed: t.JsonMapping = {
            c.Infra.PROJECT: {
                c.Infra.NAME: request.project_name,
                c.Infra.DEPENDENCIES: [
                    *request.declared_project_dependencies,
                    *request.runtime_dependency_overlay,
                ],
            },
            c.Infra.DEPENDENCY_GROUPS: {
                c.Infra.DEV: list[t.JsonValue](
                    u.Infra.project_development_requirements(
                        request.codegen.scaffold.project,
                        distribution=request.project_name,
                        declared=live_dev,
                    )
                ),
            },
            **docs_seed,
        }
        # Atomic scaffolds provide validated future roots;
        # existing repositories keep filesystem discovery through empty ones.
        parsed = self._read_document_state(
            request.path,
            source=u.Cli.toml_dumps(u.Cli.toml_document_from_mapping(seed)),
        )
        if parsed.failure:
            return result_type.from_failure(parsed)
        conformed = self._conformed_document_state(
            parsed.value,
            topology=request.topology,
            codegen=request.codegen,
            tool_config=tool_config,
            source_project=source_project,
        )
        if conformed.failure:
            return result_type.from_failure(conformed)
        state, _ = conformed.value
        return result_type.ok(state.payload)


__all__: list[str] = ["FlextInfraPyprojectModernizerTooling"]
