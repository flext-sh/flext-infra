"""Generated Make scope options must match the real CLI route contract.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra import FlextInfraCli, config
from flext_infra.codegen import FlextInfraCodegenConform
from flext_infra.services import FlextInfraCliRouteService
from tests import c, m, t, tm, u

# Real CLI route and help rendering dominates this module; measured up to
# 6.59 s at load5 55 against the 2 s ordinary budget (flext-0eqr6).
pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraCliRepositoryRootContract:
    """Tests for ``FlextInfraCliRepositoryRootContract``."""

    @flext_infra.FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def rendered_makefile(
        tmp_path: Path,
    ) -> str:
        """Use the conform owner and typed fixtures, not a copied Make recipe.

        Returns:
            The resulting ``str``.

        """
        workspace = u.Tests.standalone_workspace(tmp_path, "scope-contract-fixture")
        request = u.Tests.conform_request(
            tmp_path,
            what=c.Infra.CodegenConformSurface.MAKEFILE,
        )
        plan = tm.ok(
            FlextInfraCodegenConform.Generate(
                repository_root=tmp_path,
                state=m.Infra.CodegenConformState(
                    repository_root=tmp_path,
                    request=request,
                    initial_workspace=workspace,
                ),
            ).plan(request),
        )
        return u.Tests.codegen_file_text(
            next(
                file
                for file in plan.files
                if file.path.name == c.Infra.MAKEFILE_FILENAME
            ),
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("group", c.HandlerMode.COMMAND, "scope_field", "root_expression"),
        [
            (
                c.Infra.CLI_GROUP_CHECK,
                c.Infra.VERB_RUN,
                "repository_root",
                "$(PROJECT_ROOT)",
            ),
            (
                c.Infra.CLI_GROUP_WORKSPACE,
                c.Infra.VERB_CHECK,
                "repository_root",
                "$(PROJECT_ROOT)",
            ),
            *[
                (
                    c.Infra.CLI_GROUP_DEPS,
                    command,
                    "repository_root",
                    "$(RUNTIME_ROOT)",
                )
                for command in (
                    "cooldown-admission",
                    "upg-bounds",
                    "verify-pin-convergence",
                )
            ],
            (c.Infra.CLI_GROUP_CODEGEN, "generate", "root", "$$root"),
            *[
                (
                    c.Infra.CLI_GROUP_DOCS,
                    command,
                    "repository_root",
                    "$(PROJECT_ROOT)",
                )
                for command in ("fix", "build")
            ],
        ],
    )
    def test_generated_scope_matches_route_and_help(
        rendered_makefile: str,
        group: str,
        command: str,
        scope_field: str,
        root_expression: str,
    ) -> None:
        """Match each generated recipe to its public route's scope field."""
        route = next(
            route
            for route in FlextInfraCliRouteService.route_table_for(group)
            if route.name == command
        )
        field_names = tuple(route.resolved_model_cls.model_fields)
        tm.that(field_names, has=scope_field)
        tm.that(field_names, lacks="workspace")
        option = f"--{scope_field.replace('_', '-')}"
        tm.that(
            rendered_makefile,
            has=f'{group} {command} {option} "{root_expression}"',
        )
        # The route model field IS the CLI option (typed contract above); help must
        # render, and its styled text is presentation, never the contract.
        tm.that(FlextInfraCli.infra_main([group, route.name, "--help"]), eq=0)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "initialized", [False, True]
    )
    def test_repair_mise_platforms_rejects_missing_inputs(
        tmp_path: Path,
        capsys: t.Tests.CaptureFixture[str],
        *,
        initialized: bool,
    ) -> None:
        """A directory or empty repository cannot report repaired lock platforms."""
        root = u.Tests.git_repository(tmp_path) if initialized else tmp_path
        before = frozenset(root.iterdir())
        exit_code = FlextInfraCli.infra_main([
            c.Infra.CLI_GROUP_DEPS,
            "repair-mise-platforms",
            "--repository-root",
            str(root),
        ])
        error = capsys.readouterr().err
        tm.that(exit_code, eq=1)
        tm.that(
            error,
            has=(
                "missing declared Mise input"
                if initialized
                else "cannot open git repository"
            ),
        )
        if initialized:
            tm.that(error, has=c.Infra.MISE_TOML_FILENAME)
        tm.that(frozenset(root.iterdir()), eq=before)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("group", c.HandlerMode.COMMAND),
        [
            (c.Infra.CLI_GROUP_CHECK, c.Infra.VERB_RUN),
            (c.Infra.CLI_GROUP_DEPS, "modernize"),
            (c.Infra.CLI_GROUP_CODEGEN, "init"),
            *[
                (c.Infra.CLI_GROUP_DOCS, action)
                for action in config.Infra.codegen.make.docs.mutable_actions
            ],
        ],
    )
    def test_repository_root_routes_keep_their_public_help(
        group: str,
        command: str,
    ) -> None:
        """Keep direct CLI contracts after Make retires their former recipes."""
        route = next(
            route
            for route in FlextInfraCliRouteService.route_table_for(group)
            if route.name == command
        )
        field_names = tuple(route.resolved_model_cls.model_fields)
        tm.that(field_names, has="repository_root")
        tm.that(field_names, lacks="workspace")
        tm.that(FlextInfraCli.infra_main([group, route.name, "--help"]), eq=0)
