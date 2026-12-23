"""Public generation-workflow tests for docs services.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING

import flext_infra
from flext_infra import config
from flext_infra.docs import (
    FlextInfraDocBuilder,
    FlextInfraDocGenerator,
    FlextInfraDocValidator,
)
from flext_infra.gates import FlextInfraGatesMarkdownFormat
from tests import c, m, p, r, t, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraDocsGenerator:
    """Public generation-workflow tests for docs services."""

    @staticmethod
    def test_generate_returns_reports_for_root_and_selected_project(
        tmp_path: Path,
    ) -> None:
        """Return reports for the workspace root and selected project."""
        workspace, generator = u.Tests.docs_workspace_generator(
            tmp_path,
            project_names=("flext-a", "flext-b"),
            selected_projects=["flext-a"],
        )
        _ = u.Tests.plan_docs_bundle(generator)
        result = generator.generate(
            m.Infra.DocsGenerateRequest(
                repository_root=workspace,
                projects=["flext-a"],
            ),
        )

        tm.ok(result)
        tm.that([report.scope for report in result.value], eq=["root", "flext-a"])

    @staticmethod
    def test_standalone_root_mkdocs_publishes_canonical_site_title(
        tmp_path: Path,
    ) -> None:
        """A standalone repository's root MkDocs site carries no project suffix.

        The repository root publishes the canonical site identity its docs
        contract declares; the per-project ``" Documentation"`` suffix belongs
        to member project sites only (root title contract, c6db82fb2).
        """
        workspace, generator = u.Tests.docs_workspace_generator(
            tmp_path,
            selected_projects=["."],
        )
        _ = u.Tests.plan_docs_bundle(generator)
        result = generator.generate(
            m.Infra.DocsGenerateRequest(repository_root=workspace, projects=["."]),
        )

        tm.ok(result)
        mkdocs = (workspace / "mkdocs.yml").read_text(encoding="utf-8")
        tm.ok("site_name: workspace\n" in mkdocs)
        tm.fail("site_name: workspace Documentation" in mkdocs)

    @staticmethod
    def test_bundle_plans_root_and_selected_project_artifacts(
        tmp_path: Path,
    ) -> None:
        """Keep all selected artifacts in one transaction-owned bundle."""
        workspace, generator = u.Tests.docs_workspace_generator(
            tmp_path,
            project_names=("flext-a",),
            selected_projects=["flext-a"],
        )
        plans = u.Tests.plan_docs_bundle(generator)

        paths = {plan.path for plan in plans}
        tm.ok(workspace / "docs/projects/generated/catalog.md" in paths)
        tm.ok(workspace / "flext-a/README.md" in paths)
        ownership = tm.ok(u.Infra.pyproject_managed_file())
        for plan in plans:
            if plan.path.name == c.PYPROJECT_FILENAME:
                tm.that(plan.owner, eq=ownership.owner)
                tm.that(plan.policy, eq=ownership.policy)
                stamped = u.Infra.stamp_generated(
                    plan.path.read_text(encoding=c.DEFAULT_ENCODING),
                    ownership.policy,
                    suffix=plan.path.suffix,
                )
                tm.that(plan.desired_content, eq=stamped.encode(c.DEFAULT_ENCODING))
            else:
                tm.that(plan.owner, eq="docs")

    @staticmethod
    def _seed_runtime_package(
        tmp_path: Path,
        project_name: str,
    ) -> tuple[Path, Path, t.StrTuple]:
        """Seed the docs workspace with its runtime package and modules.

        Returns:
            The workspace root, the runtime package, and the declared modules.

        """
        workspace = u.Tests.create_docs_workspace(tmp_path, project_names=("flext-a",))
        pyproject = workspace / c.PYPROJECT_FILENAME
        document = tm.not_none(u.Cli.toml_parse_text(pyproject.read_text()))
        project = u.Cli.toml_ensure_path(document, ("project",))
        project["name"] = project_name
        pyproject.write_text(
            u.Cli.toml_dumps(document),
            encoding="utf-8",
        )
        if project_name == config.Infra.name:
            u.Tests.initialize_git_repo(
                workspace,
                origin_url=u.Tests.repository_ref(project_name).url,
            )
        package = workspace / "src/workspace_runtime"
        package.mkdir(parents=True)
        (package / "__init__.py").write_text(
            '"""Workspace fixture package."""\n',
            encoding="utf-8",
        )
        declared = ("api", "models")
        for module in declared:
            source = package / f"{module.replace('.', '/')}.py"
            source.parent.mkdir(parents=True, exist_ok=True)
            source.write_text('"""Public fixture module."""\n', encoding="utf-8")
        return workspace, package, declared

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "selected_projects", [None, (".",), ("flext-a",)]
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "project_name", ["workspace", config.Infra.name]
    )
    def test_workspace_package_api_and_member_docs_share_one_transaction(
        tmp_path: Path,
        selected_projects: Sequence[str] | None,
        project_name: str,
    ) -> None:
        """Publish root API and member aggregates together for every selection."""
        workspace, package, declared = (
            TestsFlextInfraDocsGenerator._seed_runtime_package(tmp_path, project_name)
        )
        request = m.Infra.DocsGenerateRequest(
            repository_root=workspace,
            projects=selected_projects,
        )
        generator = FlextInfraDocGenerator(
            repository_root=workspace,
            selected_projects=selected_projects,
        )

        plans = u.Tests.publish_docs_bundle(generator)
        tm.that(len({plan.path for plan in plans}), eq=len(plans))
        generated = workspace / "docs/api-reference/generated"
        tm.that(
            (generated / "public-api.md").read_text(encoding="utf-8"),
            has=f"::: {package.name}\n",
        )
        modules = generated / "modules"
        tm.ok((modules / "index.md").exists())
        tm.that(
            {path.relative_to(modules).as_posix() for path in modules.rglob("*.md")},
            eq={"index.md", *(f"{module.replace('.', '/')}.md" for module in declared)},
        )
        for module in declared:
            tm.that(
                (modules / f"{module.replace('.', '/')}.md").read_text(
                    encoding="utf-8",
                ),
                has=f"::: {package.name}.{module}\n",
            )
        preserved = {
            path: path.read_bytes()
            for path in (
                generated / "public-api.md",
                modules / "index.md",
                generated / "flext-a.md",
                generated / "projects/flext-a/modules/index.md",
                workspace / "docs/projects/generated/catalog.md",
            )
        }
        mkdocs = (workspace / "mkdocs.yml").read_text(encoding="utf-8")
        tm.that(mkdocs, has="- src\n")
        tm.that(mkdocs, has="- flext-a/src\n")
        stale = generated / "stale.md"
        stale.write_text("# Stale generated page\n", encoding="utf-8")

        _ = u.Tests.publish_docs_bundle(generator)
        tm.fail(stale.exists())
        for path, content in preserved.items():
            tm.that(path.read_bytes(), eq=content)

        fixed_point = generator.generate(request)

        tm.ok(fixed_point)
        tm.ok(all(report.changed_files == 0 for report in fixed_point.value))

    @staticmethod
    def test_root_generated_catalog_survives_project_pass_and_required_indexes_validate(
        tmp_path: Path,
    ) -> None:
        """Preserve root output and the authored root guides index."""
        workspace = u.Tests.create_docs_workspace(tmp_path, project_names=("flext-a",))
        request = m.Infra.DocsGenerateRequest(
            repository_root=workspace,
            projects=["flext-a"],
        )
        generator = FlextInfraDocGenerator(
            repository_root=workspace,
            selected_projects=["flext-a"],
        )

        root_index = workspace / "docs/guides/README.md"
        root_index.parent.mkdir(parents=True, exist_ok=True)
        authored = "# Guides Index\n\nCurated workspace guides.\n"
        root_index.write_text(authored, encoding="utf-8")

        _ = u.Tests.publish_docs_bundle(generator)
        catalog = workspace / "docs/projects/generated/catalog.md"
        tm.ok(catalog.exists())
        # The root authors its guides index; members receive the generated one.
        tm.that(root_index.read_text(encoding="utf-8"), eq=authored)
        tm.ok((workspace / "flext-a/docs/guides/README.md").exists())

        _ = u.Tests.publish_docs_bundle(generator)
        tm.ok(catalog.exists())

        for relative_path in (
            "docs/README.md",
            "docs/architecture/README.md",
            "docs/guides/README.md",
            "docs/projects/README.md",
        ):
            (workspace / relative_path).unlink()
        validation = FlextInfraDocValidator().validate_workspace(request)
        tm.ok(validation)
        tm.ok(all(report.result == "OK" for report in validation.value))

    @staticmethod
    def test_generated_collection_rules_pointer_stays_within_consumer_limit(
        tmp_path: Path,
    ) -> None:
        """Keep the generated Collection Rules pointer within the Markdown limit."""
        workspace, generator = u.Tests.docs_workspace_generator(
            tmp_path,
            project_names=("flext-a",),
            selected_projects=["flext-a"],
        )
        _ = u.Tests.publish_docs_bundle(generator)

        lines = (
            (workspace / "flext-a/docs/index.md")
            .read_text(encoding="utf-8")
            .splitlines()
        )
        section_start = lines.index("## Collection Rules")
        section_end = next(
            index
            for index in range(section_start + 1, len(lines))
            if lines[index].startswith("## ")
        )
        collection_rules_lines = [
            line for line in lines[section_start:section_end] if line
        ]
        tm.that(max(map(len, collection_rules_lines)), lte=240)

    @staticmethod
    def test_governed_api_survives_generation_and_curated_paths_are_unowned(
        tmp_path: Path,
    ) -> None:
        """Publish standalone API without treating the sole scope as an aggregate."""
        workspace = (
            u.Tests.create_docs_workspace(
                tmp_path,
                project_names=("flext-infra-fixture",),
            )
            / "flext-infra-fixture"
        )
        u.Tests.write_standalone_workspace_manifest(workspace, "flext-infra-fixture")
        curated = workspace / "docs/README.md"
        curated_content = curated.read_bytes()
        request = m.Infra.DocsGenerateRequest(
            repository_root=workspace,
            projects=["flext-infra-fixture"],
        )
        generator = FlextInfraDocGenerator(
            repository_root=workspace,
            selected_projects=["flext-infra-fixture"],
        )

        plans = u.Tests.publish_docs_bundle(generator)
        tm.that(plans, empty=False)
        tm.that(len({plan.path for plan in plans}), eq=len(plans))
        tm.fail(curated in {plan.path for plan in plans})

        result = generator.generate(request)
        tm.ok(result)
        tm.that(
            (workspace / "docs/api-reference/generated/public-api.md").is_file(),
            eq=True,
        )
        tm.fail((workspace / "docs/projects/generated/catalog.md").exists())
        tm.that([report.scope for report in result.value], eq=["flext-infra-fixture"])
        for report in result.value:
            tm.that(report.changed_files, eq=0)
            tm.ok(report.passed)

        tm.that(curated.read_bytes(), eq=curated_content)
        tm.that(
            (workspace / "docs/api-reference/generated/public-api.md").read_text(
                encoding="utf-8",
            ),
            has=f"::: {u.Infra.project_package_name(workspace)}\n",
        )
        tm.that(
            (workspace / "docs/api-reference/generated/modules/index.md").exists(),
            eq=True,
        )

    @staticmethod
    def test_generate_preserves_declared_export_order_and_is_idempotent(
        tmp_path: Path,
    ) -> None:
        """Preserve declared export order across repeated generation."""
        workspace = u.Tests.create_docs_workspace(tmp_path, project_names=("flext-a",))
        project = workspace / "flext-a"
        package = project / "src/flext_a"
        (package / "alpha.py").write_text(
            '"""Alpha exports."""\n\nclass FlextAAlpha:\n    """Alpha facade."""\n',
            encoding="utf-8",
        )
        (package / "beta.py").write_text(
            '"""Beta exports."""\n\nclass FlextABeta:\n    """Beta facade."""\n',
            encoding="utf-8",
        )
        (package / "__init__.py").write_text(
            "from flext_a.beta import FlextABeta\n"
            "from flext_a.alpha import FlextAAlpha\n\n"
            '__all__ = ["FlextAAlpha", "FlextABeta"]\n',
            encoding="utf-8",
        )
        generator = FlextInfraDocGenerator(
            repository_root=workspace,
            selected_projects=["flext-a"],
        )

        _ = u.Tests.publish_docs_bundle(generator)
        first_readme = (project / "README.md").read_text(encoding="utf-8")
        first_index = (project / "docs/index.md").read_text(encoding="utf-8")
        tm.that(first_readme, has=f"{c.Infra.GITHUB_REPO_URL}/blob/")
        tm.that(first_readme, lacks="](../AGENTS.md)")
        for generated_page in (first_readme, first_index):
            tm.that(generated_page, has="## Governance Pointer")
            tm.that(generated_page, has="- Skills index:")
            tm.that(generated_page, has=".agents/skills/")
            tm.that(generated_page, lacks="the agents_home `make-check` skill")
        tm.that(
            first_readme.index("FlextAAlpha") < first_readme.index("FlextABeta"),
            eq=True,
        )

        second = u.Tests.plan_docs_bundle(generator)
        tm.that(
            any(u.Infra.codegen_file_requires_effect(plan) for plan in second),
            eq=False,
        )
        tm.that((project / "README.md").read_text(encoding="utf-8"), eq=first_readme)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "planned", [False, True], ids=["published", "planned"]
    )
    def test_public_top_level_modules_own_generated_module_pages(
        tmp_path: Path, *, planned: bool
    ) -> None:
        """Render the same public contract before and after source publication."""
        workspace = u.Tests.create_docs_workspace(
            tmp_path,
            project_names=("flext-a", "flext-b"),
        )
        project = workspace / "flext-a"
        package = project / "src" / project.name.replace("-", "_")
        (package / "retired.py").write_text(
            '"""Retired public module."""\n', encoding="utf-8"
        )
        sources = {
            package / "api.py": (
                '"""Public API."""\nclass FlextAApi:\n    """API facade."""\n'
            ),
            package / "models.py": (
                '"""Public models."""\nclass FlextAModels:\n    """Model facade."""\n'
            ),
            package / "_internal.py": '"""Private module."""\n',
            package / "__init__.py": (
                '"""Candidate package."""\n'
                "from .models import FlextAModels\n"
                "from .api import FlextAApi\n"
                '__all__ = ["FlextAModels", "FlextAApi"]\n'
            ),
            package / "retired.py": None,
        }
        for owner, description in (
            (workspace, "Candidate workspace description"),
            (workspace / "flext-b", "Candidate unselected description"),
        ):
            path = owner / c.PYPROJECT_FILENAME
            source = path.read_text(encoding="utf-8").replace(
                "[project]\n", f'[project]\ndescription = "{description}"\n', 1
            )
            if owner == workspace:
                source += (
                    '\n[project.urls]\nDocumentation = "https://example.com/candidate/"\n'
                    '\n[tool.flext.docs]\nsite_title = "Candidate workspace"\n'
                )
            sources[path] = source
        pending = tuple(
            plan
            for owner in (workspace, project, workspace / "flext-b")
            for plan in u.Infra.workspace_declared_sources(
                owner,
                (),
                {
                    path: source
                    for path, source in sources.items()
                    if path == owner / c.PYPROJECT_FILENAME
                    or path.is_relative_to(owner / c.Infra.DEFAULT_SRC_DIR)
                },
            )
        )
        if not planned:
            tm.ok(u.Tests.materialize_codegen_plans(r.ok(pending)))
            pending = ()
        before_render = {
            path: path.read_bytes() if path.exists() else None for path in sources
        }
        generator = FlextInfraDocGenerator(
            repository_root=workspace,
            selected_projects=[project.name],
        )
        bundle = tm.ok(generator.prepare_bundle(declared_files=pending))
        plans = tm.ok(generator.plan_files(bundle))
        tm.that(
            {path: path.read_bytes() if path.exists() else None for path in sources},
            eq=before_render,
        )
        artifacts = {
            scoped.scope.path / artifact.relative_path: artifact.desired_content
            for scoped in bundle.scopes
            for artifact in scoped.artifacts
        }
        modules_root = project / "docs/api-reference/generated/modules"
        expected = {"index.md", "api.md", "models.md"}
        tm.that(
            {
                path.name
                for path, content in artifacts.items()
                if path.parent == modules_root and content is not None
            },
            eq=expected,
        )
        tm.that(
            {
                path.name
                for path, _content in u.Infra.docs_project_api_artifacts(
                    next(
                        scoped.scope
                        for scoped in bundle.scopes
                        if scoped.scope.path == project
                    ),
                    width=80,
                )
                if path.parent == modules_root
            },
            eq=expected,
        )
        readme = tm.not_none(artifacts[project / "README.md"])
        for symbol in (b"FlextAModels", b"FlextAApi"):
            tm.that(readme, has=symbol)
        tm.that(readme.index(b"FlextAModels") < readme.index(b"FlextAApi"), eq=True)
        for relative, expected_text in (
            ("mkdocs.yml", b"Candidate workspace"),
            ("mkdocs.yml", b"https://example.com/candidate/"),
            (
                "docs/api-reference/generated/overview.md",
                b"Candidate workspace description",
            ),
            ("docs/projects/generated/catalog.md", b"Candidate unselected description"),
        ):
            tm.that(tm.not_none(artifacts[workspace / relative]), has=expected_text)
        tm.ok(
            u.Tests.materialize_codegen_plans(
                r.ok(
                    u.Infra.codegen_compose_file_plans((*pending, *plans), ordered=True)
                )
            )
        )

        tm.that(
            {path.name for path in modules_root.glob("*.md")},
            eq=expected,
        )
        tm.that(
            any(
                u.Infra.codegen_file_requires_effect(plan)
                for plan in u.Tests.plan_docs_bundle(generator)
            ),
            eq=False,
        )

    @staticmethod
    def test_generated_markdown_starts_with_level_one_heading(
        tmp_path: Path,
    ) -> None:
        """Test generated markdown starts with level one heading."""
        workspace, generator = u.Tests.docs_workspace_generator(
            tmp_path,
            project_names=("flext-a",),
            selected_projects=["flext-a"],
        )

        _ = u.Tests.publish_docs_bundle(generator)

        generated = (
            workspace / "flext-a/README.md",
            workspace / "flext-a/docs/index.md",
            workspace / "flext-a/docs/guides/README.md",
            workspace / "flext-a/docs/api-reference/README.md",
            workspace / "flext-a/docs/api-reference/generated/overview.md",
            workspace / "flext-a/docs/api-reference/generated/public-api.md",
            workspace / "flext-a/docs/api-reference/generated/modules/index.md",
        )
        for path in generated:
            first_line = path.read_text(encoding="utf-8").splitlines()[0]
            tm.that(first_line.startswith("# "), eq=True, msg=path.as_posix())

    @staticmethod
    def test_docs_policy_declares_cross_project_relative_link_pattern() -> None:
        """Test docs policy declares cross project relative link pattern."""
        tm.that(
            config.Infra.codegen.make.docs.cross_project_relative_link_pattern,
            empty=False,
        )

    @staticmethod
    def test_generated_mkdocstrings_directive_preserves_indented_options(
        tmp_path: Path,
    ) -> None:
        """Keep Mkdocstrings directives structural across generated pages."""
        workspace, generator = u.Tests.docs_workspace_generator(
            tmp_path,
            project_names=("flext-a",),
            selected_projects=["flext-a"],
        )

        _ = u.Tests.publish_docs_bundle(generator)
        page = (
            workspace / "flext-a/docs/api-reference/generated/public-api.md"
        ).read_text(encoding="utf-8")
        tm.that(
            page,
            has=(
                "::: flext_a\n\n"
                "    options:\n"
                "      show_root_heading: true\n"
                "      show_root_full_path: false\n"
                "      show_source: false\n"
            ),
        )
        tm.that(page, lacks="::: flext_a options:")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_generated_directive_builds_with_real_mkdocstrings(
        tmp_path: Path,
    ) -> None:
        """The actual documentation engine consumes the generated directive options."""
        workspace = u.Tests.create_docs_workspace(tmp_path)
        package = workspace / "src/docs_example"
        package.mkdir(parents=True)
        (package / "__init__.py").write_text(
            '"""Documentation runtime contract."""\n',
            encoding="utf-8",
        )
        (workspace / "docs/index.md").write_text(
            u.Infra.docs_directive_page(
                "Runtime API",
                "docs_example",
                width=u.Infra.docs_markdown_line_length(config.Infra.tooling),
            ),
            encoding="utf-8",
        )
        (workspace / "mkdocs.yml").write_text(
            "site_name: Documentation contract\ndocs_dir: docs\n"
            "theme:\n  name: material\n"
            "exclude_docs: |\n  README.md\nplugins:\n  - autorefs\n"
            "  - mkdocstrings:\n      handlers:\n        python:\n"
            "          paths: [src]\n",
            encoding="utf-8",
        )

        result = FlextInfraDocBuilder(repository_root=workspace).execute()

        tm.that(tm.ok(result), eq=True)
        pages = tuple(workspace.rglob("index.html"))
        tm.that(pages, truth=True)
        tm.that(
            any('id="docs_example"' in page.read_text() for page in pages), truth=True
        )

    @staticmethod
    def test_generated_bundle_is_accepted_by_real_markdown_formatter(
        tmp_path: Path,
        request: t.Tests.FixtureRequest,
    ) -> None:
        """Generated prose and directives already match the provisioned formatter."""
        workspace, generator = u.Tests.docs_workspace_generator(
            tmp_path,
            project_names=("flext-a",),
            selected_projects=["flext-a"],
        )
        _ = u.Tests.publish_docs_bundle(generator)
        project = workspace / "flext-a"
        config_path = project / c.Infra.MARKDOWN_CONFIG_FILENAME
        config_path.write_text(
            (request.config.rootpath / c.Infra.MARKDOWN_CONFIG_FILENAME).read_text(
                encoding="utf-8",
            ),
            encoding="utf-8",
        )
        result = u.Tests.run_gate_check(
            FlextInfraGatesMarkdownFormat,
            workspace,
            project,
        )
        readme = project / "README.md"
        before = readme.read_text(encoding="utf-8")
        context = m.Infra.GateContext(
            repository_root=workspace,
            reports_dir=tmp_path,
            apply_fixes=True,
        )
        _ = FlextInfraGatesMarkdownFormat(workspace).fix(project, context)
        tm.that(before == readme.read_text(encoding="utf-8"), truth=True)
        tm.that(result.result.passed, truth=True, msg=str(result.issues))

    @staticmethod
    def test_generated_prose_wraps_without_reformatting_directive_blocks(
        tmp_path: Path,
    ) -> None:
        """Wrap prose at the canonical width while preserving directives."""
        scope = m.Infra.DocScope(
            name="flext-a",
            path=tmp_path,
            report_dir=tmp_path / ".reports/docs",
            project_class="library",
            package_name="flext_a",
            governance_source=m.Infra.CodegenBootstrapSource(
                url=c.Infra.GITHUB_REPO_URL, ref="0.12.0-dev"
            ),
        )
        local_width = u.Infra.docs_markdown_line_length(config.Infra.tooling) + 7
        (tmp_path / "config").mkdir()
        tm.ok(
            u.Cli.yaml_dump(
                tmp_path / "config" / "tooling.yaml",
                {
                    "Infra": {
                        "tooling": {
                            "tools": {
                                "markdown": {
                                    "rules": [
                                        ["MD013", {"line_length": local_width}],
                                        [
                                            "MD033",
                                            {"allowed_elements": ["div", "span"]},
                                        ],
                                        [
                                            "MD033",
                                            {"allowed_elements": ["aside", "section"]},
                                        ],
                                    ],
                                },
                            },
                        },
                    },
                },
            ),
        )
        tooling = tm.ok(u.Infra.load_tooling_inputs(tmp_path)).document
        width = u.Infra.docs_markdown_line_length(tooling)
        tm.that(width, eq=local_width)
        elected = u.Infra.configuration_pairs(tooling.tools.markdown.rules)
        tm.that(elected["MD033"], eq={"allowed_elements": ["aside", "section"]})
        contract = {
            "version": "1.0",
            "description": " ".join(["resilient"] * (width // len("resilient") + 4)),
        }

        rendered = u.Infra.docs_project_index(scope, contract, width=width)

        description_lines = [
            line
            for line in rendered.splitlines()
            if line.startswith(("- Description:", "  resilient"))
        ]
        tm.that(
            max(map(len, description_lines)) <= width,
            eq=True,
        )
        directive = rendered.split("::: flext_a\n\n", 1)[1].split("\n\n", 1)[0]
        options = tm.ok(u.Cli.yaml_parse(directive))["options"]
        tm.that(
            options,
            eq={
                "members": False,
                "show_root_heading": False,
                "show_root_toc_entry": False,
                "show_source": False,
            },
        )

    @staticmethod
    def test_file_plan_reports_real_drift_and_reaches_fixed_point(
        tmp_path: Path,
    ) -> None:
        """Report drift from one bundle and reach a byte-identical fixed point."""
        workspace = u.Tests.create_docs_workspace(tmp_path)
        generator = FlextInfraDocGenerator(repository_root=workspace)

        initial = u.Tests.plan_docs_bundle(generator)
        tm.that(
            any(u.Infra.codegen_file_requires_effect(plan) for plan in initial),
            eq=True,
        )
        published = u.Tests.materialize_codegen_plans(
            r[tuple[p.Infra.CodegenFilePlan, ...]].ok(initial),
        )
        tm.ok(published)

        fixed_point = u.Tests.plan_docs_bundle(generator)
        tm.that(
            any(u.Infra.codegen_file_requires_effect(plan) for plan in fixed_point),
            eq=False,
        )

    @staticmethod
    def test_stale_generated_file_drift_converges_through_file_plans(
        tmp_path: Path,
    ) -> None:
        """Plan stale removal, publish it via the transaction adapter, and converge."""
        workspace, generator = u.Tests.docs_workspace_generator(
            tmp_path,
            project_names=("flext-a",),
            selected_projects=["flext-a"],
        )
        _ = u.Tests.publish_docs_bundle(generator)
        stale = workspace / "flext-a/docs/api-reference/generated/stale.md"
        stale.write_text("stale\n", encoding="utf-8")

        stale_plans = u.Tests.plan_docs_bundle(generator)
        tm.ok(stale.exists())
        tm.that(
            any(
                plan.path == stale and u.Infra.codegen_file_requires_effect(plan)
                for plan in stale_plans
            ),
            eq=True,
        )
        published = u.Tests.materialize_codegen_plans(
            r[tuple[p.Infra.CodegenFilePlan, ...]].ok(stale_plans),
        )
        tm.ok(published)
        tm.fail(stale.exists())

        fixed_point = u.Tests.plan_docs_bundle(generator)
        tm.that(
            any(u.Infra.codegen_file_requires_effect(plan) for plan in fixed_point),
            eq=False,
        )

    @staticmethod
    def test_generated_file_model_is_frozen() -> None:
        """Keep generated-file report models immutable."""
        tm.that(m.Infra.GeneratedFile.model_config.get("frozen"), eq=True)

    @staticmethod
    def test_generate_report_tracks_written_files() -> None:
        """Track written files in generation phase reports."""
        report = m.Infra.DocsPhaseReport(
            phase="generate",
            scope="root",
            generated=2,
            applied=True,
            source="code-docstring-ssot",
            items=[
                m.Infra.DocsPhaseItemModel(
                    phase="generate",
                    path="docs/a.md",
                    written=True,
                ),
                m.Infra.DocsPhaseItemModel(
                    phase="generate",
                    path="docs/b.md",
                    written=False,
                ),
            ],
        )

        tm.that(report.generated, eq=2)
        tm.that(len(report.items), eq=2)

    @staticmethod
    def test_docs_url_scheme_rejects_http() -> None:
        """Test docs url scheme rejects http."""
        target = f"{c.Infra.DOCS_INSECURE_WEB_SCHEME}://example.invalid"

        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match="use HTTPS"
        ):
            u.Infra.docs_url_scheme(target)
