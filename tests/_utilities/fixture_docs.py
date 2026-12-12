"""Docs and GitHub workflow workspace fixture utilities for flext-infra.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from flext_infra import config, u
from flext_infra.docs import FlextInfraDocGenerator
from tests import c, p, r, tm
from tests._utilities import (
    TestsFlextInfraUtilitiesCodegen,
    TestsFlextInfraUtilitiesGit,
    TestsFlextInfraUtilitiesProjectFixture,
)


class TestsFlextInfraUtilitiesDocsFixture:
    """Documentation and GitHub workflow workspace fixture helpers."""

    @staticmethod
    def create_curated_docs_repository(
        root: Path,
        *,
        config_name: str = "mkdocs.yml",
        git_owned: bool = True,
    ) -> Path:
        """Create an authored site with optional native Git ownership.

        Returns:
            The repository containing the authored site and Node manifest.

        """
        repository = root / "frontend"
        (repository / "docs").mkdir(parents=True)
        for path, source in {
            repository / ".gitignore": f"{c.Infra.DEFAULT_DOCS_OUTPUT_DIR}/\n",
            repository / "package.json": '{"name":"frontend","private":true}\n',
            repository / "README.md": "# Curated frontend\n",
            repository / "docs/index.md": "# Curated frontend\n\nAuthored content.\n",
            repository / config_name: (
                "site_name: Curated frontend\ntheme:\n  name: material\n"
                "plugins: []\nnav:\n  - Home: index.md\n"
            ),
        }.items():
            _ = path.write_text(source, encoding="utf-8")
        if git_owned:
            TestsFlextInfraUtilitiesGit.initialize_git_repo(
                repository,
                origin_url=TestsFlextInfraUtilitiesProjectFixture.repository_ref(
                    repository.name,
                ).url,
            )
        return repository

    @staticmethod
    def curated_docs_source_bytes(repository: Path) -> dict[Path, bytes]:
        """Capture source bytes outside Git, native state and owned docs reports.

        Returns:
            Relative source paths and their complete contents.

        """
        reports = repository / c.Infra.DEFAULT_DOCS_OUTPUT_DIR
        return {
            path.relative_to(repository): path.read_bytes()
            for path in repository.rglob("*")
            if path.is_file()
            and not path.is_relative_to(repository / ".git")
            and not path.is_relative_to(repository / c.Infra.TRANSACTION_STATE_DIRNAME)
            and not path.is_relative_to(reports)
        }

    @staticmethod
    def create_docs_workspace(
        root: Path,
        *,
        project_names: Sequence[str] = (),
        include_fixable_link: bool = False,
    ) -> Path:
        """Create a documentation workspace fixture.

        Returns:
            The resulting ``Path``.

        """
        workspace = root / "workspace"
        workspace.mkdir(parents=True, exist_ok=True)
        TestsFlextInfraUtilitiesProjectFixture.write_project_beads_config(
            workspace,
            "workspace",
        )

        def _write(path: Path, content: str) -> None:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")

        readme = "# Root\n"
        docs_readme = "# Docs\n\n## Overview\n"
        if include_fixable_link:
            _write(workspace / "docs/guides/setup.md", "# Setup\n")
            docs_readme = (
                "# Docs\n\n## Overview\n\nSee [Setup](guides/setup) for details.\n"
            )
        _write(workspace / "README.md", readme)
        _write(workspace / "docs/README.md", docs_readme)
        _write(workspace / "docs/index.md", "# Index\n")
        _write(workspace / "docs/architecture/README.md", "# Architecture\n")
        _write(workspace / "docs/guides/README.md", "# Guides\n")
        _write(workspace / "docs/projects/README.md", "# Projects\n")
        _write(workspace / "docs/api-reference/README.md", "# API Reference\n")
        # The audited root is a project like any other: its command contract
        # is read from its own metadata, so the root always carries one.
        members = ", ".join(f'"{name}"' for name in project_names)
        workspace_table = (
            f"\n[tool.uv.workspace]\nmembers = [{members}]\n" if project_names else ""
        )
        infrastructure = config.Infra.codegen.infra_repository.distribution
        infrastructure_ref = TestsFlextInfraUtilitiesProjectFixture.repository_ref(
            infrastructure
        )
        development = (
            "\n[dependency-groups]\n"
            f'dev = ["{infrastructure} @ git+{infrastructure_ref.url}@'
            f'{TestsFlextInfraUtilitiesProjectFixture.provider_branch()}"]\n'
        )
        _write(
            workspace / c.PYPROJECT_FILENAME,
            '[project]\nname = "workspace"\nversion = "0.1.0"\n'
            f"{development}{workspace_table}",
        )

        for name in project_names:
            project = workspace / name
            project.mkdir(parents=True, exist_ok=True)
            pkg_name = name.replace("-", "_")
            _write(
                project / c.PYPROJECT_FILENAME,
                (f'[project]\nname = "{name}"\nversion = "0.1.0"\n{development}'),
            )
            _write(
                project / f"src/{pkg_name}/__init__.py",
                '"""Documentation fixture package."""\n\n'
                'def hello() -> str:\n    """Return a greeting."""\n'
                '    return "hello"\n\n'
                '__all__ = ["hello"]\n',
            )
            _write(project / "README.md", f"# {name}\n")
            _write(project / "docs/README.md", "# Project Docs\n")
            _write(project / "docs/architecture.md", "# Architecture\n")
            _write(project / "docs/dev.md", "# Development\n")
            _write(project / "docs/api.md", "# API\n")
            TestsFlextInfraUtilitiesProjectFixture.write_project_beads_config(
                project,
                name,
            )

        if project_names:
            TestsFlextInfraUtilitiesProjectFixture.declare_workspace_projects(
                workspace,
                project_names,
            )
        # Why: the doc generator and audits resolve a Git identity from the
        # workspace; a bare temp directory is not an auditable/generated
        # project. initialize_git_repo is the single owner of fixture Git
        # identity and is idempotent. A workspace that declares members in
        # .gitmodules must realize each member as a governed repository whose
        # origin matches the declared URL ("owner must resolve exactly once").
        # Initialize children first so the parent's index records
        # gitlinks rather than ordinary files inside the declared members.
        for name in project_names:
            TestsFlextInfraUtilitiesGit.initialize_git_repo(
                workspace / name,
                origin_url=TestsFlextInfraUtilitiesProjectFixture.repository_ref(
                    name,
                ).url,
            )
        TestsFlextInfraUtilitiesGit.initialize_git_repo(
            workspace,
            origin_url=TestsFlextInfraUtilitiesProjectFixture.repository_ref(
                "workspace",
            ).url,
        )

        return workspace

    @staticmethod
    def render_ci_workflow(spec: p.Infra.GithubWorkflowRenderSpec) -> str:
        """Render the CI workflow through its native template owner.

        Returns:
            The rendered CI workflow.

        """
        template = (
            u.Infra.codegen_templates_root(config.Infra.codegen)
            / "base"
            / c.Infra.GITHUB_WORKFLOWS_RELATIVE_PATH
            / "ci.yml.j2"
        )
        return tm.ok(u.Cli.template_render(template, spec))

    @staticmethod
    def create_github_workspace(
        root: Path,
        *,
        project_names: Sequence[str] = (),
        source_workflow: str = "name: CI\n",
    ) -> Path:
        """Create a GitHub workflow workspace fixture.

        Returns:
            The resulting ``Path``.

        """
        workspace = root / "workspace"
        workspace.mkdir(parents=True, exist_ok=True)
        TestsFlextInfraUtilitiesProjectFixture.write_project_beads_config(
            workspace,
            "workspace",
        )
        workflow_dir = workspace / ".github/workflows"
        workflow_dir.mkdir(parents=True, exist_ok=True)
        (workflow_dir / "ci.yml").write_text(source_workflow, encoding="utf-8")
        for name in project_names:
            project = workspace / name
            project.mkdir(parents=True, exist_ok=True)
            (project / c.PYPROJECT_FILENAME).write_text(
                (
                    "[project]\n"
                    f'name = "{name}"\n'
                    'version = "0.1.0"\n'
                    'dependencies = ["flext-core>=0.1.0"]\n'
                ),
                encoding="utf-8",
            )
            TestsFlextInfraUtilitiesProjectFixture.write_member_package(
                project,
                name,
            )
        if project_names:
            TestsFlextInfraUtilitiesProjectFixture.declare_workspace_projects(
                workspace,
                project_names,
            )
        return workspace

    @staticmethod
    def docs_workspace_generator(
        root: Path,
        *,
        project_names: Sequence[str] = (),
        selected_projects: Sequence[str] | None = None,
    ) -> tuple[Path, FlextInfraDocGenerator]:
        """Create one docs workspace plus the generator scoped to its selection.

        Returns:
            The resulting ``tuple[Path, FlextInfraDocGenerator]``.

        """
        workspace = TestsFlextInfraUtilitiesDocsFixture.create_docs_workspace(
            root,
            project_names=project_names,
        )
        generator = FlextInfraDocGenerator(
            repository_root=workspace,
            selected_projects=selected_projects,
        )
        return workspace, generator

    @staticmethod
    def prepare_docs_bundle(
        generator: FlextInfraDocGenerator,
    ) -> p.Infra.DocsGenerationBundle:
        """Freeze one docs bundle.

        Returns:
            The resulting ``m.Infra.DocsGenerationBundle``.

        """
        prepared = generator.prepare_bundle()
        tm.ok(prepared)
        return prepared.value

    @staticmethod
    def plan_docs_bundle(
        generator: FlextInfraDocGenerator,
    ) -> tuple[p.Infra.CodegenFilePlan, ...]:
        """Prepare one docs bundle and plan its files.

        Returns:
            The resulting ``tuple[p.Infra.CodegenFilePlan, ...],``.

        """
        bundle = TestsFlextInfraUtilitiesDocsFixture.prepare_docs_bundle(generator)
        planned = generator.plan_files(bundle)
        tm.ok(planned)
        return planned.value

    @staticmethod
    def publish_docs_bundle(
        generator: FlextInfraDocGenerator,
    ) -> tuple[p.Infra.CodegenFilePlan, ...]:
        """Publish one planned docs bundle through the test transaction adapter.

        Returns:
            The resulting ``tuple[p.Infra.CodegenFilePlan, ...],``.

        """
        plans = TestsFlextInfraUtilitiesDocsFixture.plan_docs_bundle(generator)
        published = TestsFlextInfraUtilitiesCodegen.materialize_codegen_plans(
            r[tuple[p.Infra.CodegenFilePlan, ...]].ok(plans),
        )
        tm.ok(published)
        return plans


__all__: list[str] = ["TestsFlextInfraUtilitiesDocsFixture"]
