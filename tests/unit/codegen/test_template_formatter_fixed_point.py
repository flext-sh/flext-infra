"""Generated template formatter fixed-point contracts.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
from pathlib import Path

from tests import c, m, p, tm, u

pytestmark = c.Tests.MARK.slow


class TestsFlextInfraTemplateFormatterFixedPoint:
    """Verify generated template formatter fixed-point contracts."""

    _TEMPLATES = (
        Path(__file__).resolve().parents[3]
        / "src"
        / "flext_infra"
        / "templates"
        / "project"
        / "base"
    )

    _ROOT_TEMPLATE = (
        Path(__file__).resolve().parents[3]
        / "src"
        / "flext_infra"
        / "templates"
        / "lazy_init_root.py.j2"
    )

    @staticmethod
    def _empty_root_render() -> p.Infra.LazyInitRootRender:
        return m.Infra.LazyInitRootRender(
            autogen_header=c.Infra.AUTOGEN_HEADER,
            docstring='"""Tests package."""',
            runtime_import_lines=(
                f"from {c.Infra.LAZY_BOOTSTRAP_ROOT_PACKAGE} import "
                "install_lazy_exports"
            ),
            lazy_export_mapping="_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {}",
            lazy_export_all="__all__ = ()",
        )

    @staticmethod
    def _workflow_spec(
        *,
        workspace_repositories: tuple[p.Infra.RepositoryRef, ...],
        has_devcontainer: bool,
    ) -> p.Infra.GithubWorkflowRenderSpec:
        return u.CodegenTestSupport.Ci.workflow_spec(
            dist="demo",
            make_profile=c.Infra.MakeProfile.STANDALONE,
            repository_branch="develop",
            ci_trigger_branches=u.CodegenTestSupport.Ci.ci_trigger_branches("develop"),
            overrides=u.CodegenTestSupport.Ci.WorkflowRenderOverrides(
                workspace_repositories=workspace_repositories,
                has_devcontainer=has_devcontainer,
            ),
        )

    @staticmethod
    @c.Tests.MARK.slow
    def test_standalone_pyproject_does_not_declare_empty_workspace(
        tmp_path: Path,
    ) -> None:
        """Keep standalone projects eligible for a real parent uv workspace."""
        rendered = u.Tests.scaffold_text(
            tmp_path / "fixture-project",
            c.PYPROJECT_FILENAME,
        )

        tm.that(rendered, has="[project]")
        tm.that(rendered, lacks="[tool.uv.workspace]")

    @c.Tests.MARK.slow
    def test_dependabot_render_has_one_terminal_newline(self) -> None:
        """Test dependabot render has one terminal newline."""
        empty = tm.ok(
            u.Cli.template_render(
                self._TEMPLATES / ".github/dependabot.yml.j2",
                self._workflow_spec(workspace_repositories=(), has_devcontainer=False),
            ),
        )
        repository = u.Tests.repository_ref("member", path=Path("member"))
        populated = tm.ok(
            u.Cli.template_render(
                self._TEMPLATES / ".github/dependabot.yml.j2",
                self._workflow_spec(
                    workspace_repositories=(repository,),
                    has_devcontainer=False,
                ),
            ),
        )

        for rendered in (empty, populated):
            tm.ok(rendered.endswith("\n") and not rendered.endswith("\n\n"))

    @c.Tests.MARK.slow
    def test_dependabot_groups_every_ecosystem_into_one_pull_request(self) -> None:
        """Every member directory rides one grouped pip entry; no entry is split."""
        repository = u.Tests.repository_ref("member", path=Path("member"))
        rendered = tm.ok(
            u.Cli.template_render(
                self._TEMPLATES / ".github/dependabot.yml.j2",
                self._workflow_spec(
                    workspace_repositories=(repository,),
                    has_devcontainer=True,
                ),
            ),
        )
        document = u.Cli.JSON_MAPPING_ADAPTER.validate_python(
            tm.ok(u.Cli.yaml_parse(rendered)),
        )
        updates = [
            u.Cli.JSON_MAPPING_ADAPTER.validate_python(item)
            for item in u.Cli.JSON_LIST_ADAPTER.validate_python(document["updates"])
        ]
        pip = [item for item in updates if item["package-ecosystem"] == "pip"]
        tm.that(len(pip), eq=1)
        tm.that(pip[0], lacks="directory")
        tm.that(pip[0]["directories"], eq=["/", f"/{repository.path}"])
        for update in updates:
            groups = u.Cli.JSON_MAPPING_ADAPTER.validate_python(update["groups"])
            tm.that(len(groups), eq=1)
            (group,) = groups.values()
            tm.that(
                u.Cli.JSON_MAPPING_ADAPTER.validate_python(group)["patterns"],
                eq=["*"],
            )

    @c.Tests.MARK.slow
    def test_dependabot_projects_devcontainers_only_when_one_exists(self) -> None:
        """Test dependabot projects devcontainers only when one exists."""
        without = tm.ok(
            u.Cli.template_render(
                self._TEMPLATES / ".github/dependabot.yml.j2",
                self._workflow_spec(workspace_repositories=(), has_devcontainer=False),
            ),
        )
        with_devcontainer = tm.ok(
            u.Cli.template_render(
                self._TEMPLATES / ".github/dependabot.yml.j2",
                self._workflow_spec(workspace_repositories=(), has_devcontainer=True),
            ),
        )

        tm.that(without, lacks="devcontainers")
        tm.that(with_devcontainer, has="package-ecosystem: devcontainers")
        for rendered in (without, with_devcontainer):
            tm.that(rendered, has="package-ecosystem: pip")

    @c.Tests.MARK.slow
    def test_lazy_root_installs_its_own_literal_map_without_public_exports(
        self,
    ) -> None:
        """Render the one-line installer call over the literal map and no keyword."""
        rendered = tm.ok(
            u.Cli.template_render(self._ROOT_TEMPLATE, self._empty_root_render()),
        )

        tm.that(rendered, has="__all__ = ()")
        tm.that(rendered, lacks="tuple(_LAZY_IMPORTS)")
        tm.that(
            rendered, has="install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)"
        )
        tm.that(rendered, lacks="public_exports")
        tm.that(rendered, lacks="MappingProxyType")

    @c.Tests.MARK.slow
    def test_lazy_root_preserves_module_documentation(self) -> None:
        """A package propagates exports without declaring a namespace class."""
        context = self._empty_root_render()
        rendered = tm.ok(u.Cli.template_render(self._ROOT_TEMPLATE, context))
        module = ast.parse(rendered)

        tm.that(ast.get_docstring(module), eq=ast.literal_eval(context.docstring))
        owners = tuple(node for node in module.body if isinstance(node, ast.ClassDef))
        tm.that(owners, empty=True)
