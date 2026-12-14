"""Packaged rule fixtures retain test scope without absorbing production or members.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from tests import (
    FlextInfraCodegenConform,
    FlextInfraCodemodSnapshotReconciler,
    c,
    config,
    m,
    p,
    tm,
    u,
)


class TestsFlextInfraCodegenSonarcloudRuleTests:
    """Classify declared catalog tests in source and flat package layouts."""

    @staticmethod
    def _catalog(
        provider: Path,
        test_dir: str,
        fixture_tree: p.Tests.FixtureTree,
    ) -> tuple[Path, Path]:
        """Create one real catalog with separate production and test resources.

        Returns:
            The production rule and its declared test resource.

        """
        catalog = provider / c.Infra.CODEMOD_CONFIG_RELPATH
        rules = fixture_tree(
            "sonar-rule-tests/rules",
            destination=catalog.parent / "rules",
        )
        cases = fixture_tree(
            "sonar-rule-tests/cases",
            destination=catalog.parent / test_dir,
        )
        tm.ok(
            u.Cli.yaml_dump(
                catalog,
                {"ruleDirs": [rules.name], "testConfigs": [{"testDir": cases.name}]},
            ),
        )
        return rules / "sample.yml", cases / "sample-test.yml"

    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "source_directory", (c.Infra.DEFAULT_SRC_DIR, ".")
    )
    def test_declared_yaml_tests_preserve_main_code_and_member_scope(
        self,
        tmp_path: Path,
        source_directory: str,
        fixture_tree: p.Tests.FixtureTree,
    ) -> None:
        """Render the owned YAML tests while production and a member stay distinct."""
        project = u.Tests.project_spec("catalog-owner")
        package = tmp_path / source_directory / tm.not_none(project.package_name)
        package.mkdir(parents=True)
        (package / c.Infra.INIT_PY).write_text("", encoding=c.DEFAULT_ENCODING)
        rule, case = self._catalog(package, "native-cases", fixture_tree)
        original = case.read_bytes()
        member = tmp_path / "member"
        member.mkdir()
        (member / c.Infra.INIT_PY).write_text("", encoding=c.DEFAULT_ENCODING)
        _, member_case = self._catalog(member, "member-cases", fixture_tree)
        nested_member = case.parent / "member"
        nested_member.mkdir()
        self._catalog(nested_member, "nested-cases", fixture_tree)
        project = project.model_copy(update={"root_packages": (member.name,)})

        test_dirs = FlextInfraCodemodSnapshotReconciler.project_test_directories(
            tmp_path,
            project=project,
            excluded_roots=(member, nested_member),
        )
        own_tests = case.parent.relative_to(tmp_path).as_posix()
        tm.that(test_dirs, eq=(own_tests,))
        tm.that(case.read_bytes(), eq=original)
        tm.fail(
            any(rule.is_relative_to(tmp_path / directory) for directory in test_dirs),
        )
        tm.fail(
            any(
                member_case.is_relative_to(tmp_path / directory)
                for directory in test_dirs
            ),
        )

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

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "catalog_kind", ("absent", "production", "empty")
    )
    def test_catalogs_without_tests_add_no_test_scope(
        tmp_path: Path,
        catalog_kind: str,
    ) -> None:
        """A missing catalog or optional test declaration contributes no paths."""
        project = u.Tests.project_spec("catalog-owner")
        catalog = tmp_path / c.Infra.CODEMOD_CONFIG_RELPATH
        if catalog_kind != "absent":
            (catalog.parent / "rules").mkdir(parents=True)
            tm.ok(
                u.Cli.yaml_dump(
                    catalog,
                    {"ruleDirs": ["rules"]}
                    if catalog_kind == "production"
                    else {"ruleDirs": ["rules"], "testConfigs": []},
                ),
            )

        tm.that(
            FlextInfraCodemodSnapshotReconciler.project_test_directories(
                tmp_path,
                project=project,
            ),
            eq=(),
        )
        if catalog_kind == "production":
            with flext_infra.FlextInfraTestRunner.nodes.raises(
                TypeError, match="testConfigs contract"
            ):
                FlextInfraCodemodSnapshotReconciler.fixture_directories(
                    catalog.parent,
                )

    def test_root_catalog_does_not_classify_a_members_test_directory(
        self,
        tmp_path: Path,
        fixture_tree: p.Tests.FixtureTree,
    ) -> None:
        """Member ownership also excludes test paths declared by a root catalog."""
        project = u.Tests.project_spec("catalog-owner")
        _, case = self._catalog(tmp_path, "member", fixture_tree)

        tm.that(
            FlextInfraCodemodSnapshotReconciler.project_test_directories(
                tmp_path,
                project=project,
                excluded_roots=(case.parent,),
            ),
            eq=(),
        )
