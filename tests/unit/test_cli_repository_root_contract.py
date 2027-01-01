"""Generated Make scope options must match the real CLI route contract.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from flext_infra import FlextInfraCli, config
from flext_infra.codegen import FlextInfraCodegenConform
from flext_infra.services import FlextInfraCliRouteService
from tests import c, m, tm, u


class TestsFlextInfraCliRepositoryRootContract:
    """Tests for ``FlextInfraCliRepositoryRootContract``."""

    @u.Tests.fixture
    @staticmethod
    def rendered_makefile(
        tmp_path: Path,
    ) -> str:
        """Use the conform owner and typed fixtures, not a copied Make recipe.

        Returns:
            The resulting ``str``.

        """
        u.Tests.initialize_git_repo(tmp_path)
        repository = u.Tests.repository_ref("scope-contract-fixture")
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
                    initial_workspace=u.Tests.workspace_spec(
                        repository,
                        project=u.Tests.project_spec(repository.name),
                    ),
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
    @c.Tests.MARK.parametrize(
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
    def test_route_and_help_accept_repository_root(group: str, command: str) -> None:
        """Require the public scope option on the current CLI models."""
        route = next(
            route
            for route in FlextInfraCliRouteService.route_table_for(group)
            if route.name == command
        )
        field_names = tuple(
            name
            for name, field in route.resolved_model_cls.model_fields.items()
            if field.exclude is not True
        )
        tm.that(field_names, has="repository_root")
        tm.that(field_names, lacks="workspace")
        # The resolved model owns the options; help verifies route registration.
        tm.that(FlextInfraCli.infra_main([group, route.name, "--help"]), eq=0)

    @staticmethod
    @c.Tests.MARK.parametrize(
        ("group", c.HandlerMode.COMMAND),
        [
            (c.Infra.CLI_GROUP_CHECK, c.Infra.VERB_RUN),
            (c.Infra.CLI_GROUP_WORKSPACE, "check"),
            (c.Infra.CLI_GROUP_DOCS, "fix"),
            (c.Infra.CLI_GROUP_DOCS, "build"),
        ],
    )
    def test_generated_recipe_passes_repository_root(
        rendered_makefile: str, group: str, command: str
    ) -> None:
        """Check the explicit routes the current Makefile emits."""
        tm.that(
            rendered_makefile,
            has=f'{group} {command} --repository-root "$(PROJECT_ROOT)"',
        )
