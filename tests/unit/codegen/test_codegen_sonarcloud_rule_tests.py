"""Rendered SonarCloud properties retain test scope and exclude members.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from tests import FlextInfraCodegenConform, c, config, m, tm


class TestsFlextInfraCodegenSonarcloudRuleTests:
    """Render SonarCloud test scope with member exclusions."""

    @staticmethod
    def test_sonarcloud_render_preserves_test_scope_and_member_exclusions(
        tmp_path: Path,
    ) -> None:
        """Render the test scope while members and nested members stay excluded."""
        member = tmp_path / "member"
        member.mkdir()
        nested_member = tmp_path / c.Infra.DEFAULT_SRC_DIR / "native-cases" / "member"
        nested_member.mkdir(parents=True)

        spec = m.Infra.SonarcloudRenderSpec(
            sonarcloud=config.Infra.codegen.sonarcloud,
            tests_dir=c.Infra.DIR_TESTS,
            workspace_subprojects=(
                member.name,
                nested_member.relative_to(tmp_path).as_posix(),
            ),
        )
        entry = next(
            entry
            for entry in config.Infra.codegen.templates.entries
            if entry.destination == c.Infra.SONARCLOUD_PROPERTIES_FILENAME
        )
        rendered = tm.ok(
            FlextInfraCodegenConform.Generate.render_artifact_source(
                config.Infra.codegen,
                entry,
                spec,
            ),
        )
        properties = dict(
            line.split("=", maxsplit=1)
            for line in rendered.splitlines()
            if line and not line.startswith("#")
        )
        tm.that(properties["sonar.sources"], eq=".")
        tm.that(
            properties["sonar.tests"].split(","),
            eq=[
                c.Infra.DIR_TESTS,
                *config.Infra.codegen.sonarcloud.additional_test_directories,
            ],
        )
        tm.that(
            properties["sonar.test.inclusions"].split(","),
            eq=[
                f"{c.Infra.DIR_TESTS}/**/*.py",
                *(
                    f"{directory}/**"
                    for directory in (
                        config.Infra.codegen.sonarcloud.additional_test_directories
                    )
                ),
            ],
        )
        tm.that(properties["sonar.exclusions"].split(","), has=f"{member.name}/**")
        tm.that(properties["sonar.cpd.exclusions"].split(","), has=f"{member.name}/**")
        tm.that(
            properties["sonar.test.exclusions"].split(","),
            eq=[
                f"{member.name}/**",
                f"{nested_member.relative_to(tmp_path).as_posix()}/**",
            ],
        )
