"""Verify the generated infra-maintenance jobs survive a consumer rerun.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from flext_infra import config
from tests import c, tm, u


class TestsFlextInfraCiInfraMaintenance:
    """Keep the native-output artifact addressable from any run attempt."""

    ci_template = (
        Path(__file__).resolve().parents[3]
        / "src/flext_infra/templates/project/base/.github/workflows/ci.yml.j2"
    )

    def test_consumer_rerun_downloads_the_producer_artifact(self) -> None:
        """A rerun of the consumer job reads the artifact its producer uploaded."""
        spec = u.CodegenTestSupport.Ci.workflow_spec(
            dist="flext-infra",
            make_profile=c.Infra.MakeProfile.STANDALONE,
            repository_branch="0.12.0-dev",
            ci_trigger_branches=tuple(
                config.Infra.codegen.branch_policy.ci_trigger_branches
            ),
        )
        rendered = tm.ok(u.Cli.template_render(self.ci_template, spec))
        tm.that(rendered, has="prepare-maintenance-commit:")
        tm.that(rendered, has="name: native-output\n")
        tm.that(rendered, has="overwrite: true\n")
        tm.that(rendered, has="-n native-output -D native")
        tm.that(rendered, lacks="run_attempt")
        tm.that(rendered, lacks="RUN_ATTEMPT")

    def test_generation_runs_after_setup_publishes_tool_paths(self) -> None:
        """Generation receives tool directories published by an earlier step."""
        spec = u.CodegenTestSupport.Ci.workflow_spec(
            dist="flext-infra",
            make_profile=c.Infra.MakeProfile.STANDALONE,
            repository_branch="0.12.0-dev",
            ci_trigger_branches=tuple(
                config.Infra.codegen.branch_policy.ci_trigger_branches
            ),
        )
        rendered = tm.ok(u.Cli.template_render(self.ci_template, spec))
        document = tm.ok(u.Cli.yaml_parse(rendered))
        jobs = u.Cli.json_as_mapping(document["jobs"])
        maintenance = u.Cli.json_as_mapping(jobs["infra-maintenance"])
        scripts = [
            str(u.Cli.json_as_mapping(step).get("run", ""))
            for step in u.Cli.json_as_sequence(maintenance["steps"])
        ]
        setup = next(
            index
            for index, script in enumerate(scripts)
            if "make setup" in script.splitlines()
        )
        generation = next(
            index
            for index, script in enumerate(scripts)
            if "codegen generate" in script
        )
        tm.that(
            setup < generation,
            eq=True,
            msg="GITHUB_PATH becomes available only in a later workflow step",
        )
