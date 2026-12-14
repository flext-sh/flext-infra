"""A workspace root's SonarCloud scope excludes its member checkouts.

Each workspace member is a separate repository analysed by its own SonarCloud
project. When the root scope scans the member checkouts too, their code is
counted again as root code and the root quality gate fails on duplication it
does not own. The exclusion is derived from the declared topology, never listed.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

import flext_infra
from flext_infra import config
from tests import c, t, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraCodegenSonarcloudWorkspaceScope:
    """Tests for the workspace-derived ``.sonarcloud.properties`` scope."""

    @staticmethod
    def _rendered_scope(
        root: Path,
    ) -> tuple[Sequence[str], Sequence[str], Sequence[str], Mapping[str, str]]:
        """Plan conform for one root and return its exclusion and CPD scopes.

        Returns:
            The rendered ``sonar.exclusions`` and ``sonar.cpd.exclusions``, and
            the member patterns derived from the planned workspace topology,
            and the complete rendered properties.

        """
        request = u.Tests.conform_request(
            root,
            scope=c.Infra.CodegenConformScope.SELF,
            mode=c.Infra.CodegenConformMode.CHECK,
        )
        plan = tm.ok(u.Tests.conform_plan_result(root, request))
        rendered = tm.not_none(
            u.Tests.planned_text(plan, c.Infra.SONARCLOUD_PROPERTIES_FILENAME),
        )
        properties = {
            key: value
            for key, _, value in (
                line.partition("=")
                for line in rendered.splitlines()
                if line and not line.startswith("#")
            )
        }
        return (
            tuple(properties["sonar.exclusions"].split(",")),
            tuple(
                item
                for item in properties.get("sonar.cpd.exclusions", "").split(",")
                if item
            ),
            tuple(f"{item.path.as_posix()}/**" for item in plan.workspace.subprojects),
            properties,
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_workspace_root_excludes_members_and_standalone_does_not(
        self,
        tmp_path: Path,
    ) -> None:
        """The root render excludes each declared member; a member render does not."""
        root = tmp_path / "workspace"
        member = u.Tests.WorktreeFixture.governed_workspace_with_member(root)
        tm.ok((root / c.Infra.GITMODULES).is_file())
        sonarcloud = config.Infra.codegen.sonarcloud
        tests_scope = f"{c.Infra.DIR_TESTS}/**"

        exclusions, cpd_exclusions, members, _ = self._rendered_scope(root)
        tm.that(members, eq=(f"{member.relative_to(root).as_posix()}/**",))
        member_pattern = members[0]
        tm.that(
            exclusions,
            eq=(*sonarcloud.exclusions, tests_scope, member_pattern),
        )
        tm.that(
            cpd_exclusions,
            eq=(*sonarcloud.cpd_exclusions, member_pattern),
        )

        standalone_exclusions, standalone_cpd, standalone_members, _ = (
            self._rendered_scope(member)
        )
        tm.that(standalone_members, empty=True)
        tm.that(
            standalone_exclusions,
            eq=(*sonarcloud.exclusions, tests_scope),
        )
        tm.that(standalone_cpd, eq=tuple(sonarcloud.cpd_exclusions))

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "test_directory", ["cases", "nested/scenarios"]
    )
    def test_native_test_directories_are_included_only_in_their_repository(
        self,
        tmp_path: Path,
        test_directory: str,
    ) -> None:
        """Native test inputs remain analysed as tests without source exclusions."""
        root = tmp_path / "workspace"
        member = u.Tests.WorktreeFixture.governed_workspace_with_member(root)
        native_tests = c.Infra.CODEMOD_CONFIG_RELPATH.parent / test_directory
        (member / native_tests).mkdir(parents=True)
        declaration = member / c.CONFIG_DIR_NAME / c.Infra.CODEGEN_CONFIG_FILENAME
        declaration.parent.mkdir(parents=True, exist_ok=True)
        if not declaration.exists():
            tm.ok(u.Cli.yaml_dump(declaration, {}))
        tm.ok(
            u.Cli.yaml_dump(
                declaration,
                u.config_merge(
                    u.Cli.yaml_load_mapping(declaration),
                    {
                        "Infra": {
                            "codegen": {
                                "sonarcloud": {
                                    "additional_test_directories": [
                                        native_tests.as_posix(),
                                    ],
                                },
                            },
                        },
                    },
                ),
            ),
        )
        policy = tm.ok(u.Infra.load_codegen_inputs(member)).spec.sonarcloud
        exclusions, cpd_exclusions, _, properties = self._rendered_scope(member)
        tm.that(
            properties["sonar.tests"].split(","),
            eq=[c.Infra.DIR_TESTS, *policy.additional_test_directories],
        )
        tm.that(
            properties["sonar.test.inclusions"].split(","),
            eq=[f"{c.Infra.DIR_TESTS}/**/*.py", f"{native_tests.as_posix()}/**"],
        )
        tm.that(
            exclusions,
            eq=(*policy.exclusions, f"{c.Infra.DIR_TESTS}/**"),
        )
        tm.that(cpd_exclusions, eq=policy.cpd_exclusions)
        _, _, _, workspace_properties = self._rendered_scope(root)
        tm.that(workspace_properties["sonar.tests"], eq=c.Infra.DIR_TESTS)
        tm.that(
            workspace_properties["sonar.test.inclusions"],
            eq=f"{c.Infra.DIR_TESTS}/**/*.py",
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_infra_test_scope_matches_the_native_fixture_owner(
        infra_project_root: Path,
    ) -> None:
        """The repository declaration covers exactly its native ast-grep tests."""
        codegen = tm.ok(u.Infra.load_codegen_inputs(infra_project_root)).spec
        project = tm.not_none(codegen.repository.project)
        native_config = (
            infra_project_root
            / c.Infra.DEFAULT_SRC_DIR
            / tm.not_none(project.package_name)
            / c.Infra.CODEMOD_CONFIG_RELPATH
        )
        native = u.Cli.yaml_load_mapping(native_config)
        test_configs = u.type_adapter(Sequence[t.JsonMapping]).validate_python(
            native[c.Infra.CODEMOD_TEST_CONFIGS_KEY],
            strict=True,
        )
        test_directories = tuple(
            (
                native_config.parent
                / tm.instance(item[c.Infra.CODEMOD_TEST_DIR_KEY], str)
            )
            .relative_to(infra_project_root)
            .as_posix()
            for item in test_configs
        )
        tm.that(
            codegen.sonarcloud.additional_test_directories,
            eq=test_directories,
        )
