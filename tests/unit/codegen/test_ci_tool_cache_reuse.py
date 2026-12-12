"""Verify CI publishes the declared tool caches and consumers only restore.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import MutableMapping

from flext_infra import config
from tests import c, t, tm, u


class TestsFlextInfraCiToolCacheReuse:
    """A cold tool cache must not be recomputed on every run."""

    @staticmethod
    def test_ci_reuses_and_saves_the_declared_tool_caches() -> None:
        """Test ci reuses and saves the declared tool caches."""
        spec = u.Tests.Ci.workflow_spec(
            dist="mcb",
            make_profile=c.Infra.MakeProfile.STANDALONE,
            repository_branch="0.12.0-dev",
            ci_trigger_branches=u.Tests.Ci.ci_trigger_branches("0.12.0-dev"),
        )
        steps = u.Tests.Ci.ci_job_steps(u.Tests.render_ci_workflow(spec))
        named: MutableMapping[str, t.JsonMapping] = {}
        for step in steps:
            name = step.get("name")
            if isinstance(name, str):
                named[name] = step
        cache = config.Infra.codegen.github_actions["cache"]
        restore = named["Restore tool caches"]
        save = named["Save tool caches"]
        tm.that(restore.get("uses"), eq=f"{cache.repository}/restore@{cache.version}")
        tm.that(save.get("uses"), eq=f"{cache.repository}/save@{cache.version}")
        tm.that(save["if"], has="github.ref_name == '0.12.0-dev'")
        tm.that(steps[-1], eq=save)
        restore_with = u.Cli.JSON_MAPPING_ADAPTER.validate_python(restore["with"])
        save_with = u.Cli.JSON_MAPPING_ADAPTER.validate_python(save["with"])
        restore_paths = str(restore_with["path"]).split()
        # A literal parent lets tar recurse into excluded children. Check
        # the ordered manifest, including the exclusions after each glob.
        tm.that(
            restore_paths,
            eq=[
                *config.Infra.codegen.make.clean.cache_dirs,
                "~/.cache/uv/*",
                "!~/.cache/uv/git-v*",
                "~/.local/share/mise/*",
                "!~/.local/share/mise/shims",
            ],
        )
        # Save publishes exactly the key the restore step computed.
        tm.that(
            save_with["key"],
            eq="${{ steps.tool-cache.outputs.cache-primary-key }}",
        )
        # Both actions derive the same cache version from this path list.
        tm.that(str(save_with["path"]).split(), eq=restore_paths)

    @staticmethod
    @c.Tests.MARK.parametrize(
        "workflow",
        ["docs.yml.j2", "release-plan.yml.j2", "release.yml.j2"],
    )
    def test_consumer_workflows_only_restore_tool_caches(workflow: str) -> None:
        """A cold lock must not make Docs and Release compete with CI."""
        codegen = config.Infra.codegen
        spec = u.Tests.Ci.workflow_spec(
            dist="cache-consumer",
            make_profile=c.Infra.MakeProfile.STANDALONE,
            repository_branch="dev",
            ci_trigger_branches=("dev", "main"),
        )
        template = (
            u.Infra.codegen_templates_root(codegen)
            / "base"
            / c.Infra.GITHUB_WORKFLOWS_RELATIVE_PATH
            / workflow
        )
        rendered = tm.ok(u.Cli.template_render(template, spec))
        cache = codegen.github_actions["cache"]
        tm.that(rendered, has=f"{cache.repository}/restore@{cache.version}")
        tm.that(rendered, lacks=f"{cache.repository}/save@")
