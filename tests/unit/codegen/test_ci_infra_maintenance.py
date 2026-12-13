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

    @c.Tests.MARK.slow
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

    @c.Tests.MARK.slow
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

    @c.Tests.MARK.slow
    def test_generation_and_upgrade_keep_distinct_effect_contracts(self) -> None:
        """An exact-head generation request never enters dependency resolution."""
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
        tm.that(str(maintenance["if"]), has="'/infra-maintain '")
        tm.that(str(maintenance["if"]), has="'/infra-generate '")
        tm.that(
            u.Cli.json_as_mapping(maintenance["permissions"])["contents"],
            eq="read",
        )
        steps = tuple(
            u.Cli.json_as_mapping(step)
            for step in u.Cli.json_as_sequence(maintenance["steps"])
        )
        admission = next(step for step in steps if step.get("id") == "admit")
        tm.that(
            str(admission["run"]),
            has=r"^/infra-(maintain|generate)\ ([0-9a-f]{40})$",
        )
        upgrade = next(
            step
            for step in steps
            if step.get("name") == "Generate and qualify native dependency outputs"
        )
        generation = next(
            step
            for step in steps
            if step.get("name") == "Generate and qualify locked projections"
        )
        tm.that(
            upgrade["if"],
            eq="${{ steps.admit.outputs.operation == 'maintain' }}",
        )
        tm.that(
            generation["if"],
            eq="${{ steps.admit.outputs.operation == 'generate' }}",
        )
        tm.that(str(upgrade["run"]), has="make upg")
        script = str(generation["run"])
        tm.that(script, lacks="make upg")
        tm.that(
            script,
            has="components=(makefile pyproject mise-config envrc workflows)",
        )
        tm.that(script, has="Generate.surface_contract(")
        tm.that(script, has="u.Infra.load_codegen_inputs(Path.cwd()).unwrap().spec")
        tm.that(
            script,
            has=(
                'cmp "$RUNNER_TEMP/native-projections.1" '
                '"$RUNNER_TEMP/native-projections.2"'
            ),
        )
        tm.that(
            script,
            has=(
                'cmp "$RUNNER_TEMP/native-locks.before" '
                '"$RUNNER_TEMP/native-locks.after"'
            ),
        )
        tm.that(
            script.index("make check")
            < script.index('mkdir "$RUNNER_TEMP/native-output"'),
            eq=True,
        )

    @c.Tests.MARK.slow
    def test_publication_job_accepts_data_and_never_advances_a_ref(self) -> None:
        """The writer admits projection data after the read-only producer succeeds."""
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
        writer = u.Cli.json_as_mapping(jobs["prepare-maintenance-commit"])
        tm.that(writer["needs"], eq="infra-maintenance")
        steps = tuple(
            u.Cli.json_as_mapping(step)
            for step in u.Cli.json_as_sequence(writer["steps"])
        )
        tm.that(len(steps), eq=1)
        step = steps[0]
        environment = u.Cli.json_as_mapping(step["env"])
        tm.that(
            environment["PARENT_SHA"],
            eq="${{ needs.infra-maintenance.outputs.sha }}",
        )
        tm.that(
            environment["OPERATION"],
            eq="${{ needs.infra-maintenance.outputs.operation }}",
        )
        script = str(step["run"])
        tm.that(script, has=".head.sha == $parent")
        tm.that(script, has="for path in Makefile pyproject.toml uv.lock mise.lock")
        tm.that(script, has='[[ "$OPERATION" == generate ]]')
        tm.that(script, has="native/tree.json")
        tm.that(script, has='".pre-commit-config.yaml"')
        tm.that(script, has="/git/trees")
        tm.that(script, has="/git/commits")
        tm.that(script, lacks="/git/refs")
        tm.that(script, lacks="make setup")
        tm.that(script, lacks="codegen generate")
