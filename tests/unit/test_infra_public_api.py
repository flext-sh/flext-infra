"""Public API contract tests for flext_infra facades.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from flext_infra import (
    FlextInfraTestRunner,
    __author__,
    __description__,
    __title__,
    __url__,
    __version__,
)
from flext_infra.codegen import FlextInfraCodegenConform
from tests import FlextInfra, FlextInfraCli, c, infra, m, settings, t, tm, u


class TestsFlextInfraPublicApi:
    """Exercise the root public package metadata against its pyproject."""

    @staticmethod
    def test_public_runtime_metadata_matches_public_constants() -> None:
        """Test public runtime metadata matches public constants."""
        metadata = tm.ok(
            u.Infra.read_project_metadata_result(
                Path(__file__).resolve().parents[2],
            ),
        )

        tm.that(__title__, eq=metadata.project.name)
        tm.that(__version__, eq=metadata.project.version)
        tm.that(__description__, eq=metadata.project.description)
        tm.that(__url__, eq=metadata.project.urls.homepage)
        tm.that(metadata.project.authors, empty=False)
        tm.that(__author__, eq=metadata.project.authors[0].name)

    @staticmethod
    def test_conform_invocations_keep_independent_mutable_state(tmp_path: Path) -> None:
        """Each public invocation owns its mutable state without copying ports."""
        ports = infra.codegen_conform_collaborators()
        first = m.Infra.CodegenConformState(
            repository_root=tmp_path,
            ports=ports,
        )
        second = m.Infra.CodegenConformState(
            repository_root=tmp_path,
            ports=ports,
        )
        first.provider_plans = ()

        tm.that(first.ports is ports, truth=True)
        tm.that(second.ports is ports, truth=True)
        tm.that(first.provider_plans, eq=())
        tm.that(second.provider_plans, none=True)

    @staticmethod
    def test_codegen_handlers_are_inherited_without_replacing_health(
        tmp_path: Path,
    ) -> None:
        """Public names stay API-bound while health remains a different operation."""
        api = FlextInfra(repository_root=tmp_path)
        before = tm.ok(api.execute())
        for root in (tmp_path / "first", tmp_path / "second"):
            generated = api.codegen_generate(
                m.Infra.CodegenGenerateRequest(
                    root=root,
                    what=c.Infra.CodegenConformSurface.DEPENDENCIES,
                ),
            )
            conformed = api.codegen_conform(
                m.Infra.CodegenConformRequest(
                    root=root,
                    what=c.Infra.CodegenConformSurface.DEPENDENCIES,
                    mode=c.Infra.CodegenConformMode.APPLY,
                ),
            )
            tm.fail(generated)
            tm.fail(conformed)
            tm.that(root.exists(), truth=False)
        tm.that(tm.ok(api.execute()), eq=before)
        tm.that(hasattr(api, c.ContextScope.REQUEST), truth=False)

    @staticmethod
    def test_model_mirror_has_no_public_handler_or_refactor_route() -> None:
        """The public API and CLI cannot recreate a model-shaped typing shadow."""
        routes = FlextInfraCli.route_table_for(
            c.Infra.CLI_GROUP_REFACTOR,
        )
        tm.that(any(route.name == "protocol-models" for route in routes), truth=False)
        tm.that(
            hasattr(infra, "codegen_protocol_models"),
            truth=False,
        )

    @staticmethod
    def test_conform_engine_keeps_explicit_runtime_seeds_and_ports(
        tmp_path: Path,
    ) -> None:
        """Fresh public engines retain actual consumed capabilities by identity."""
        api = FlextInfra.with_settings(settings)
        ports = api.codegen_conform_collaborators()
        runtime_settings = api.settings
        initial_context = api.context
        engines = tuple(
            FlextInfraCodegenConform.Generate(
                state=m.Infra.CodegenConformState(
                    repository_root=root,
                    request=m.Infra.CodegenConformRequest(root=root),
                    ports=ports,
                ),
                runtime_settings=runtime_settings,
                initial_context=initial_context,
            )
            for root in (tmp_path / "first", tmp_path / "second")
        )
        first, second = engines
        for engine in engines:
            tm.that(engine.state.ports is ports, truth=True)
            tm.that(engine.runtime_settings is runtime_settings, truth=True)
            tm.that(engine.initial_context is initial_context, truth=True)
            tm.that(engine.settings is runtime_settings, truth=True)
            tm.that(engine.context is initial_context, truth=True)
            tm.that(engine.state.request, none=False)
            tm.that(
                engine.state.repository_root,
                eq=tm.not_none(engine.state.request).root,
            )
        tm.that(first is not second, truth=True)
        tm.that(first.state.request is not second.state.request, truth=True)
        first.state.provider_plans = ()
        tm.that(second.state.provider_plans, none=True)

    @staticmethod
    def test_codegen_routes_register_dto_classes_as_runtime_values(
        tmp_path: Path,
    ) -> None:
        """Production CLI routes retain DTO classes and execute their real handlers."""
        routes = FlextInfraCli.route_table_for(
            c.Infra.CLI_GROUP_CODEGEN,
        )
        generated = next(route for route in routes if route.name == "generate")
        conformed = next(route for route in routes if route.name == "conform")
        tm.that(generated.model_cls, eq=m.Infra.CodegenGenerateRequest)
        tm.that(conformed.model_cls, eq=m.Infra.CodegenConformRequest)
        root = tmp_path / "absent"
        tm.fail(
            generated.handler(
                m.Infra.CodegenGenerateRequest(
                    root=root,
                    what=c.Infra.CodegenConformSurface.DEPENDENCIES,
                ),
            ),
        )
        tm.fail(
            conformed.handler(
                m.Infra.CodegenConformRequest(
                    root=root,
                    what=c.Infra.CodegenConformSurface.DEPENDENCIES,
                    mode=c.Infra.CodegenConformMode.APPLY,
                ),
            ),
        )
        tm.fail(root.exists())

    @staticmethod
    def test_workspace_json_output_rejects_invalid_unicode() -> None:
        """The published route formatter preserves JSON failures as exceptions."""
        route = next(
            route
            for route in FlextInfraCli.route_table_for(c.Infra.CLI_GROUP_WORKSPACE)
            if route.name == "signing-identity"
        )
        formatter = tm.not_none(route.success_formatter)
        tm.that(
            tm.ok(u.Cli.json_loads(formatter({"message": "ready"}))),
            eq={"message": "ready"},
        )
        payload: dict[str, t.JsonValue] = {"message": "\ud800"}
        normalized = u.normalize_to_json_value(payload)
        failure = u.Cli.json_dumps(normalized)
        tm.fail(failure)
        cause = tm.not_none(failure.exception)
        with FlextInfraTestRunner.nodes.raises(type(cause)) as raised:
            formatter(payload)
        tm.that(raised.value.args, eq=cause.args)
