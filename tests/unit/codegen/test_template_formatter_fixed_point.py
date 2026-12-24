"""Generated template formatter fixed-point contracts.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
from pathlib import Path

import flext_infra
from flext_infra import config
from tests import c, m, p, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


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
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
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

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_renovate_render_has_one_terminal_newline(self) -> None:
        """Test renovate render has one terminal newline."""
        for has_devcontainer in (False, True):
            rendered = tm.ok(
                u.Cli.template_render(
                    self._TEMPLATES / ".github/renovate.json.j2",
                    self._workflow_spec(
                        workspace_repositories=(),
                        has_devcontainer=has_devcontainer,
                    ),
                ),
            )
            tm.ok(rendered.endswith("\n") and not rendered.endswith("\n\n"))

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_renovate_groups_every_manager_into_one_pull_request(self) -> None:
        """Every manager rides exactly one named group; none is split."""
        repository = u.Tests.repository_ref("member", path=Path("member"))
        rendered = tm.ok(
            u.Cli.template_render(
                self._TEMPLATES / ".github/renovate.json.j2",
                self._workflow_spec(
                    workspace_repositories=(repository,),
                    has_devcontainer=True,
                ),
            ),
        )
        stamped = u.Infra.stamp_governed(
            config.Infra.codegen, ".github/renovate.json", rendered
        )
        document = u.Cli.JSON_MAPPING_ADAPTER.validate_python(
            tm.ok(u.Cli.json_loads(stamped)),
        )
        rules = [
            u.Cli.JSON_MAPPING_ADAPTER.validate_python(item)
            for item in u.Cli.JSON_LIST_ADAPTER.validate_python(
                document["packageRules"],
            )
        ]
        groups = [rule["groupName"] for rule in rules if "groupName" in rule]
        tm.that(groups, eq=["github-actions", "python", "devcontainers"])
        managers = [
            manager
            for rule in rules
            if "groupName" in rule
            for manager in u.Cli.JSON_LIST_ADAPTER.validate_python(
                rule["matchManagers"],
            )
        ]
        tm.that(len(managers), eq=len(set(managers)))
        for rule in rules:
            if "groupName" in rule:
                tm.that(rule["separateMajorMinor"], eq=False)
        # The generator names the file it governs; the template never does.
        tm.that(rendered, lacks=c.Infra.GENERATED_KEY)
        tm.that(str(document["description"]), has=c.Infra.GENERATED_KEY)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_renovate_projects_devcontainers_only_when_one_exists(self) -> None:
        """Test renovate projects devcontainers only when one exists."""
        without = tm.ok(
            u.Cli.template_render(
                self._TEMPLATES / ".github/renovate.json.j2",
                self._workflow_spec(workspace_repositories=(), has_devcontainer=False),
            ),
        )
        with_devcontainer = tm.ok(
            u.Cli.template_render(
                self._TEMPLATES / ".github/renovate.json.j2",
                self._workflow_spec(workspace_repositories=(), has_devcontainer=True),
            ),
        )

        tm.that(without, lacks="devcontainer")
        tm.that(with_devcontainer, has='"groupName": "devcontainers"')
        for rendered in (without, with_devcontainer):
            tm.that(rendered, has='"groupName": "python"')

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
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

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_lazy_root_preserves_module_documentation(self) -> None:
        """A package propagates exports without declaring a namespace class."""
        context = self._empty_root_render()
        rendered = tm.ok(u.Cli.template_render(self._ROOT_TEMPLATE, context))
        module = ast.parse(rendered)

        tm.that(ast.get_docstring(module), eq=ast.literal_eval(context.docstring))
        owners = tuple(node for node in module.body if isinstance(node, ast.ClassDef))
        tm.that(owners, empty=True)
