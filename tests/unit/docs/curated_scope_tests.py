"""Public documentation workflows for explicitly selected curated sites.

Copyright (c) 2026 Datacosmos. All rights reserved.
Author: Marlon Costa <marlon.costa@datacosmos.com.br>.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import flext_infra
from tests import (
    FlextInfraDocAuditor,
    FlextInfraDocBuilder,
    FlextInfraDocGenerator,
    FlextInfraDocValidator,
    c,
    m,
    tm,
    u,
)

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraCuratedDocsScope:
    """Keep native site validation separate from governed package generation."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "config_name", ("mkdocs.yml", "mkdocs.yaml")
    )
    def test_explicit_path_owns_one_scope_without_python_metadata(
        tmp_path: Path,
        config_name: str,
    ) -> None:
        """Path aliases select the same site once, without an aggregate root."""
        repository = u.Tests.create_curated_docs_repository(
            tmp_path,
            config_name=config_name,
        )
        before = u.Tests.curated_docs_source_bytes(repository)

        scopes = tm.ok(
            u.Infra.build_scopes(
                repository,
                (".", "./"),
                c.Infra.DEFAULT_DOCS_OUTPUT_DIR,
            ),
        )

        tm.that(len(scopes), eq=1)
        tm.that(scopes[0].name, eq=".")
        tm.that(scopes[0].path, eq=repository)
        tm.that(scopes[0].package_name, eq="")
        tm.that(
            scopes[0].report_dir,
            eq=repository / c.Infra.DEFAULT_DOCS_OUTPUT_DIR,
        )
        tm.that(u.Tests.curated_docs_source_bytes(repository), eq=before)
        tm.fail((repository / c.PYPROJECT_FILENAME).exists())

    @staticmethod
    def test_unmanaged_member_requires_explicit_selection(tmp_path: Path) -> None:
        """An explicit site does not enroll its unselected Git submodule."""
        workspace = tmp_path / "workspace"
        repository = u.Tests.create_curated_docs_repository(workspace)
        manifest = u.Tests.declare_workspace_projects(workspace, (repository.name,))
        with manifest.open("a", encoding="utf-8") as stream:
            _ = stream.write("\tflext-managed = false\n")
        u.Tests.initialize_git_repo(
            workspace,
            origin_url=u.Tests.repository_ref(workspace.name).url,
        )

        automatic = tm.ok(
            u.Infra.build_scopes(
                workspace,
                None,
                c.Infra.DEFAULT_DOCS_OUTPUT_DIR,
            ),
        )
        selected = tm.ok(
            u.Infra.build_scopes(
                workspace,
                (repository.name,),
                c.Infra.DEFAULT_DOCS_OUTPUT_DIR,
                include_root=False,
            ),
        )

        tm.that([scope.name for scope in automatic], eq=[c.Infra.RK_ROOT])
        tm.that([scope.path for scope in selected], eq=[repository])
        tm.that(selected[0].name, eq=repository.name)
        tm.that(selected[0].package_name, eq="")
        tm.that("flext-managed = false" in manifest.read_text(), eq=True)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "metadata", ("", "[project]\n")
    )
    def test_present_invalid_metadata_is_not_a_curated_fallback(
        tmp_path: Path,
        metadata: str,
    ) -> None:
        """A broken project declaration remains a failure of its own owner."""
        repository = u.Tests.create_curated_docs_repository(tmp_path)
        _ = (repository / c.PYPROJECT_FILENAME).write_text(metadata)

        tm.fail(
            u.Infra.build_scopes(
                repository,
                (".",),
                c.Infra.DEFAULT_DOCS_OUTPUT_DIR,
            ),
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("dangling", (False, True))
    def test_aliased_site_configuration_is_rejected(
        tmp_path: Path,
        *,
        dangling: bool,
    ) -> None:
        """Both live and dangling config links fail before native build effects."""
        repository = u.Tests.create_curated_docs_repository(tmp_path)
        settings = repository / "mkdocs.yml"
        external = tmp_path / "external.yml"
        settings.rename(external)
        if dangling:
            external.unlink()
        settings.symlink_to(external)

        tm.fail(
            u.Infra.build_scopes(
                repository,
                (".",),
                c.Infra.DEFAULT_DOCS_OUTPUT_DIR,
            ),
        )
        tm.fail((repository / c.Infra.DEFAULT_DOCS_OUTPUT_DIR).exists())

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("dangling", (False, True))
    def test_aliased_repository_root_is_rejected(
        tmp_path: Path,
        *,
        dangling: bool,
    ) -> None:
        """Root aliases retain their lexical identity until native admission."""
        repository = u.Tests.create_curated_docs_repository(tmp_path)
        before = u.Tests.curated_docs_source_bytes(repository)
        alias = tmp_path / "alias"
        alias.symlink_to(
            tmp_path / "missing" if dangling else repository,
            target_is_directory=True,
        )

        tm.fail(
            u.Infra.build_scopes(
                alias,
                (".",),
                c.Infra.DEFAULT_DOCS_OUTPUT_DIR,
            ),
        )
        tm.fail(FlextInfraDocBuilder().build(alias, projects=(".",)))
        tm.fail(
            FlextInfraDocValidator().validate_workspace(
                m.Infra.DocsGenerateRequest(
                    repository_root=alias,
                    projects=(".",),
                ),
            ),
        )

        tm.that(u.Tests.curated_docs_source_bytes(repository), eq=before)
        tm.fail((repository / c.Infra.DEFAULT_DOCS_OUTPUT_DIR).exists())

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("dangling", (False, True))
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "alias_path",
        (
            ".reports",
            ".reports/docs",
            ".reports/docs/site",
            ".reports/docs/site-product",
        ),
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_aliased_output_chain_is_rejected_without_external_effects(
        tmp_path: Path,
        alias_path: str,
        *,
        dangling: bool,
    ) -> None:
        """Both public phases refuse aliases before the engine can clean them."""
        repository = u.Tests.create_curated_docs_repository(
            tmp_path,
            config_name=(
                "mkdocs.yaml" if alias_path.endswith("-product") else "mkdocs.yml"
            ),
        )
        external = tmp_path / "external"
        if not dangling:
            external.mkdir()
            _ = (external / "sentinel.txt").write_bytes(b"authored external content\n")
        alias = repository / alias_path
        alias.parent.mkdir(parents=True, exist_ok=True)
        alias.symlink_to(external, target_is_directory=True)
        before = u.Tests.curated_docs_source_bytes(repository)
        external_before = u.Tests.curated_docs_source_bytes(external)

        tm.fail(FlextInfraDocBuilder().build(repository, projects=(".",)))
        tm.fail(
            FlextInfraDocValidator().validate_workspace(
                m.Infra.DocsGenerateRequest(
                    repository_root=repository,
                    projects=(".",),
                ),
            ),
        )

        tm.that(u.Tests.curated_docs_source_bytes(repository), eq=before)
        tm.that(u.Tests.curated_docs_source_bytes(external), eq=external_before)
        tm.that(external.exists(), eq=not dangling)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("dangling", (False, True))
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "report_name",
        (c.Infra.DOCS_VALIDATE_SUMMARY_FILENAME, c.Infra.DOCS_VALIDATE_REPORT_FILENAME),
    )
    def test_aliased_validation_report_is_a_failure_without_external_writes(
        tmp_path: Path,
        report_name: str,
        *,
        dangling: bool,
    ) -> None:
        """Report publication cannot turn an unsafe destination into success."""
        repository = u.Tests.create_curated_docs_repository(tmp_path)
        external = tmp_path / "external-report"
        if not dangling:
            _ = external.write_bytes(b"authored external report\n")
        report = repository / c.Infra.DEFAULT_DOCS_OUTPUT_DIR / report_name
        report.parent.mkdir(parents=True)
        report.symlink_to(external)
        before = u.Tests.curated_docs_source_bytes(repository)

        tm.fail(
            FlextInfraDocValidator().validate_workspace(
                m.Infra.DocsGenerateRequest(
                    repository_root=repository,
                    projects=(".",),
                ),
            ),
        )

        tm.that(u.Tests.curated_docs_source_bytes(repository), eq=before)
        tm.that(external.exists(), eq=not dangling)
        if not dangling:
            tm.that(external.read_bytes(), eq=b"authored external report\n")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "config_name", ("mkdocs.yml", "mkdocs.yaml")
    )
    def test_native_build_and_validation_preserve_all_sources(
        tmp_path: Path,
        config_name: str,
    ) -> None:
        """Both public phases use the strict engine and its owned report output."""
        repository = u.Tests.create_curated_docs_repository(
            tmp_path,
            config_name=config_name,
        )
        before = u.Tests.curated_docs_source_bytes(repository)
        built = tm.ok(FlextInfraDocBuilder().build(repository, projects=(".",)))
        validated = tm.ok(
            FlextInfraDocValidator().validate_workspace(
                m.Infra.DocsGenerateRequest(
                    repository_root=repository,
                    projects=(".",),
                ),
            ),
        )

        tm.that(len(built), eq=1)
        tm.that(len(validated), eq=1)
        tm.ok(built[0].passed)
        tm.ok(validated[0].passed)
        tm.ok(built[0].strict)
        tm.ok(validated[0].strict)
        tm.that(validated[0].phase, eq="validate")
        tm.that(validated[0].site_dir, eq=built[0].site_dir)
        site_name = "site" if config_name.endswith(".yml") else "site-product"
        site = repository / c.Infra.DEFAULT_DOCS_OUTPUT_DIR / site_name
        tm.that(validated[0].site_dir, eq=site.as_posix())
        tm.that("Authored content." in (site / "index.html").read_text(), eq=True)
        tm.that(u.Tests.curated_docs_source_bytes(repository), eq=before)
        tm.fail((repository / c.PYPROJECT_FILENAME).exists())
        tm.fail((repository / "docs/api-reference").exists())

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "state_exists", (False, True)
    )
    def test_native_file_scope_preserves_sources_and_existing_state(
        tmp_path: Path,
        *,
        state_exists: bool,
    ) -> None:
        """Both phases preserve marker-free support and the existing state owner."""
        repository = u.Tests.create_curated_docs_repository(tmp_path, git_owned=False)
        state = repository / c.Infra.TRANSACTION_STATE_DIRNAME
        if state_exists:
            state.mkdir()
            _ = (state / "preserved.txt").write_bytes(b"existing native state\n")
        before = u.Tests.curated_docs_source_bytes(repository)

        built = tm.ok(FlextInfraDocBuilder().build(repository, projects=(".",)))
        validated = tm.ok(
            FlextInfraDocValidator().validate_workspace(
                m.Infra.DocsGenerateRequest(
                    repository_root=repository,
                    projects=(".",),
                ),
            ),
        )

        tm.that(len(built), eq=1)
        tm.that(len(validated), eq=1)
        tm.ok(built[0].passed)
        tm.ok(validated[0].passed)
        tm.that(u.Tests.curated_docs_source_bytes(repository), eq=before)
        tm.fail((repository / ".git").exists())
        tm.that(u.Infra.docs_output_lock_path(repository).parent, eq=state)
        tm.that(tm.ok(u.Cli.atomic_plan_directory_chain(state)).directories, eq=())
        if state_exists:
            tm.that(
                (state / "preserved.txt").read_bytes(), eq=b"existing native state\n"
            )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("dangling", (False, True))
    def test_aliased_file_scope_state_is_rejected_before_report_effects(
        tmp_path: Path,
        *,
        dangling: bool,
    ) -> None:
        """A native state alias cannot redirect the initial docs lock write."""
        repository = u.Tests.create_curated_docs_repository(tmp_path, git_owned=False)
        external = tmp_path / "external-state"
        if not dangling:
            external.mkdir()
            _ = (external / "preserved.txt").write_bytes(b"external state\n")
        state = repository / c.Infra.TRANSACTION_STATE_DIRNAME
        state.symlink_to(external, target_is_directory=True)
        before = u.Tests.curated_docs_source_bytes(repository)
        external_before = u.Tests.curated_docs_source_bytes(external)

        tm.fail(FlextInfraDocBuilder().build(repository, projects=(".",)))
        tm.fail(
            FlextInfraDocValidator().validate_workspace(
                m.Infra.DocsGenerateRequest(
                    repository_root=repository,
                    projects=(".",),
                ),
            ),
        )

        tm.that(u.Tests.curated_docs_source_bytes(repository), eq=before)
        tm.that(u.Tests.curated_docs_source_bytes(external), eq=external_before)
        tm.that(external.exists(), eq=not dangling)
        tm.fail((repository / c.Infra.DEFAULT_DOCS_OUTPUT_DIR).exists())

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "settings",
        (
            "plugins: []\n",
            "site_name: Curated frontend\nplugins: []\nnav:\n  - Missing: absent.md\n",
        ),
    )
    def test_native_validation_propagates_config_and_navigation_errors(
        tmp_path: Path,
        settings: str,
    ) -> None:
        """The real engine rejects invalid configuration and missing nav targets."""
        repository = u.Tests.create_curated_docs_repository(tmp_path)
        _ = (repository / "mkdocs.yml").write_text(settings)
        before = u.Tests.curated_docs_source_bytes(repository)

        tm.fail(
            FlextInfraDocValidator().validate_workspace(
                m.Infra.DocsGenerateRequest(
                    repository_root=repository,
                    projects=(".",),
                ),
            ),
        )

        tm.that(u.Tests.curated_docs_source_bytes(repository), eq=before)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_audit_keeps_broken_links_as_failures(tmp_path: Path) -> None:
        """Selecting a curated site does not remove content audit detectors."""
        repository = u.Tests.create_curated_docs_repository(tmp_path)
        _ = (repository / "docs/index.md").write_text(
            "# Curated frontend\n\nSee [Missing](missing.md).\n",
        )
        before = u.Tests.curated_docs_source_bytes(repository)

        reports = tm.ok(FlextInfraDocAuditor().audit(repository, projects=(".",)))

        tm.that(len(reports), eq=1)
        tm.fail(reports[0].passed)
        tm.ok(any("missing.md" in item.message for item in reports[0].items))
        tm.that(u.Tests.curated_docs_source_bytes(repository), eq=before)

    @staticmethod
    def test_curated_site_generation_fails_before_publication(tmp_path: Path) -> None:
        """The read-only site admission does not elect a Python docs generator."""
        repository = u.Tests.create_curated_docs_repository(tmp_path)
        before = u.Tests.curated_docs_source_bytes(repository)

        result = FlextInfraDocGenerator().generate(
            m.Infra.DocsGenerateRequest(
                repository_root=repository,
                projects=(".",),
            ),
        )

        tm.fail(result)
        tm.that(result.error, has="curated documentation scope")
        tm.that(u.Tests.curated_docs_source_bytes(repository), eq=before)
        tm.fail((repository / c.Infra.DEFAULT_DOCS_OUTPUT_DIR).exists())

    @staticmethod
    def test_python_project_keeps_its_structural_validation(tmp_path: Path) -> None:
        """A configured class label cannot bypass a governed project's contract."""
        repository = u.Tests.create_curated_docs_repository(tmp_path)
        _ = (repository / c.PYPROJECT_FILENAME).write_text(
            '[project]\nname = "frontend"\nversion = "0.1.0"\n'
            '[tool.flext.docs]\nproject_class = "curated"\n',
        )
        reports = tm.ok(
            FlextInfraDocValidator().validate_workspace(
                m.Infra.DocsGenerateRequest(
                    repository_root=repository,
                    projects=(".",),
                ),
            ),
        )

        tm.that(len(reports), eq=1)
        tm.fail(reports[0].passed)
        tm.that("docs/api-reference/README.md" in reports[0].message, eq=True)
        tm.fail((repository / c.Infra.DEFAULT_DOCS_OUTPUT_DIR / "site").exists())
