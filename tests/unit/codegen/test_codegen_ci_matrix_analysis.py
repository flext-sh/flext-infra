"""Public contract for CI static analysis and container source visibility.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import shutil
from pathlib import Path

import flext_infra
from flext_infra import config
from tests import c, tm, u
from tests.unit.codegen.ci_matrix_support import TestsFlextInfraCodegenCiMatrixSupport
from tests.unit.codegen.conform_support import TestsFlextInfraConformSupport


@flext_infra.FlextInfraTestRunner.nodes.mark.slow
class TestsFlextInfraCodegenCiMatrixAnalysis(TestsFlextInfraCodegenCiMatrixSupport):
    """Prove static analysis and container source visibility contracts."""

    @staticmethod
    def _assert_sonarcloud_scope(rendered: str) -> None:
        """Assert one rendered .sonarcloud.properties against the codegen SSOT."""
        tests_dir = c.Infra.DIR_TESTS
        codegen = config.Infra.codegen
        entry = next(
            item
            for item in codegen.templates.entries
            if item.destination == c.Infra.SONARCLOUD_PROPERTIES_FILENAME
        )
        header = rendered.split("\n\n", 1)[0]
        tm.that(header.splitlines(), has="# @flext-regenerate: make check")
        tm.that(header, has=tm.not_none(entry.source).as_posix())
        properties = {
            key: value
            for key, _, value in (
                line.partition("=")
                for line in rendered.splitlines()
                if line and not line.startswith("#")
            )
        }
        tm.that(properties["sonar.sources"], eq=".")
        # Main and test sets must be disjoint: sonar.exclusions narrows only
        # the main set, so the tests root that sonar.tests declares is excluded.
        tm.that(
            properties["sonar.exclusions"].split(","),
            eq=[
                *codegen.sonarcloud.exclusions,
                f"{tests_dir}/**",
            ],
        )
        tm.that(
            properties["sonar.cpd.exclusions"].split(","),
            eq=list(codegen.sonarcloud.cpd_exclusions),
        )
        tm.that(properties["sonar.tests"], eq=tests_dir)
        tm.that(properties["sonar.test.inclusions"], has=tests_dir)
        tm.that(
            any(key.startswith("sonar.issue.ignore") for key in properties),
            eq=False,
        )
        comments = "\n".join(
            line for line in rendered.splitlines() if line.startswith("#")
        )
        for exclusion in codegen.sonarcloud.issue_exclusions:
            tm.that(comments, has=exclusion.rule_key)
            tm.that(comments, has=exclusion.resource_key)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_sonarcloud_properties_projects_ssot_scope(
        self,
        rendered_project: Path,
    ) -> None:
        """A generated project carries the SSOT SonarCloud scope and its tests root."""
        root = rendered_project
        rendered = (root / c.Infra.SONARCLOUD_PROPERTIES_FILENAME).read_text(
            encoding="utf-8",
        )
        tm.ok((root / c.Infra.DIR_TESTS).is_dir())
        self._assert_sonarcloud_scope(rendered)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_new_project_depends_on_its_declared_upstream(
        rendered_project: Path,
    ) -> None:
        """A new project's first render lists its upstream's profile distribution."""
        inputs = tm.ok(u.Infra.load_codegen_inputs(rendered_project))
        project = tm.not_none(inputs.spec.repository.project)
        profile = next(
            base
            for base in config.Infra.codegen.scaffold.project.config_bases
            if base.module == project.upstream
        )
        dependencies = u.Tests.toml_strings_at(
            (rendered_project / c.PYPROJECT_FILENAME).read_text(
                encoding=c.DEFAULT_ENCODING
            ),
            "project",
            "dependencies",
        )
        tm.that(
            [item.split(" @ ", 1)[0] for item in dependencies],
            has=profile.distribution,
        )
        tm.that(inputs.kind, eq=c.Infra.ProjectKind.INTERNAL_FLEXT)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_qlty_excludes_the_generated_family_facades(
        rendered_project: Path,
    ) -> None:
        """The smells gate never reads the facades the generator projects.

        Premise: every family facade lists the same families by construction,
        so a consumer with enough families made qlty report the generated
        ``models.py``/``protocols.py`` as similar code (flext-otcin follow-up).
        """
        rendered = (
            rendered_project
            / c.Infra.QLTY_CONFIG_DIRNAME
            / c.Infra.QLTY_CONFIG_FILENAME
        ).read_text(encoding="utf-8")
        for family in u.Infra.facade_families().values():
            tm.that(rendered, has=f'"**/{family.module}.py"')

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_qlty_ignores_mandated_command_metadata_in_duplication(
        rendered_project: Path,
    ) -> None:
        """PEP 723 command metadata is data, never duplicated code.

        Every promoted script carries the same mandated ``# /// script`` block;
        qlty's similar-code smell reported those comment lines as duplication.
        The operator authorized the axiom with the narrowest scope: comments
        are excluded from duplication while the built-in import filter stays.
        """
        rendered = (
            rendered_project
            / c.Infra.QLTY_CONFIG_DIRNAME
            / c.Infra.QLTY_CONFIG_FILENAME
        ).read_text(encoding="utf-8")
        tm.that(
            rendered,
            has='filter_patterns = ["(import_statement _)", "(comment)"]',
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_sonarcloud_tests_root_is_always_materialized_by_conform(
        self,
        infra_git_repo: Path,
    ) -> None:
        """sonar.tests always names a real directory, even from a checkout without one.

        Automatic analysis aborts when sonar.tests names an absent directory. The
        file declares tests/ unconditionally because conform itself projects the
        managed tests/ artifacts into every profile: starting from a
        provider-governed clone with no tests/, the plan still materializes them.
        """
        root = infra_git_repo
        TestsFlextInfraConformSupport.seed_infra_package_tree(root)
        u.Tests.write_standalone_workspace_manifest(root, config.Infra.name)
        # The seed ships a tests package; this case starts from a checkout without one.
        shutil.rmtree(root / c.Infra.DIR_TESTS)
        tm.fail((root / c.Infra.DIR_TESTS).exists())
        request = u.Tests.conform_request(
            root,
            scope=c.Infra.CodegenConformScope.SELF,
            mode=c.Infra.CodegenConformMode.CHECK,
        )
        plan = tm.ok(
            u.Tests.conform_plan_result(root, request),
        )
        managed_tests_files = [
            item.path.as_posix()
            for item in config.Infra.codegen.managed_file_specs
            if item.path.parts[0] == c.Infra.DIR_TESTS
        ]
        tm.that(managed_tests_files, empty=False)
        for relative in managed_tests_files:
            tm.not_none(u.Tests.planned_text(plan, relative))
        rendered = tm.not_none(
            u.Tests.planned_text(plan, c.Infra.SONARCLOUD_PROPERTIES_FILENAME),
        )
        self._assert_sonarcloud_scope(rendered)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_root_dockerignore_reincludes_bootstrap_surface() -> None:
        """Hand-maintained root .dockerignore admits clean-machine bootstrap files."""
        root = Path(__file__).resolve().parents[3]
        dockerignore = root / ".dockerignore"
        tm.ok(dockerignore.is_file())
        content = dockerignore.read_text(encoding="utf-8")
        for marker in (
            "!Makefile",
            "!*.mk",
            "!pyproject.toml",
            "!README.md",
            "!uv.lock",
            "!.mise.toml",
            "!mise.lock",
            "!bin/",
            "!bin/mise",
            "!bin/mise.cmd",
            "!.python-version",
            "!config/",
            "!scripts/dispatch.py",
            "!tests/fixtures/ci/docker/",
        ):
            tm.that(content, has=marker)


__all__: list[str] = ["TestsFlextInfraCodegenCiMatrixAnalysis"]
