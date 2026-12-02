"""CI runs only the declared CI partition: never check-full nor tests-full.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from flext_infra import config
from tests import c, e, m, tm, u


class TestsFlextInfraCiCompleteCheck:
    """No CI trigger or step reaches the complete (full) verbs."""

    @staticmethod
    @c.Tests.MARK.parametrize(
        "profile", [c.Infra.MakeProfile.STANDALONE, c.Infra.MakeProfile.WORKSPACE]
    )
    def test_ci_never_runs_the_full_verbs(
        profile: c.Infra.MakeProfile,
    ) -> None:
        """Both profiles keep the CI approvals and expose no full-check step."""
        root = Path(__file__).resolve().parents[3]
        spec = u.CodegenTestSupport.Ci.workflow_spec(
            dist=config.Infra.name,
            make_profile=profile,
            repository_branch="0.12.0-dev",
            ci_trigger_branches=tuple(
                config.Infra.codegen.branch_policy.ci_trigger_branches
            ),
            overrides=u.CodegenTestSupport.Ci.WorkflowRenderOverrides(
                custom_post_steps=(
                    root / c.Infra.CUSTOM_CI_POST_STEPS_FILENAME
                ).read_text(encoding="utf-8"),
            ),
        )
        template = (
            root / "src/flext_infra/templates/project/base/.github/workflows/ci.yml.j2"
        )
        rendered = tm.ok(u.Cli.template_render(template, spec))
        artifact = (
            root
            / c.Infra.REPORTS_DIR_NAME
            / "ci-qualification"
            / f"{profile.value}.yml"
        )
        artifact.parent.mkdir(parents=True, exist_ok=True)
        tm.ok(u.Cli.atomic_write_text_file(artifact, rendered))
        payload = u.json_mapping_adapter().validate_python(
            tm.ok(u.Cli.yaml_parse(rendered))
        )
        triggers = u.json_mapping_adapter().validate_python(payload["on"])
        for event in ("workflow_dispatch", "workflow_call"):
            event_spec = triggers[event] or {}
            inputs = (
                u.json_mapping_adapter().validate_python(event_spec).get("inputs") or {}
            )
            tm.that(
                "full_check" in u.json_mapping_adapter().validate_python(inputs),
                eq=False,
            )
        steps = u.CodegenTestSupport.Ci.ci_job_steps(rendered)
        approvals = tuple(step for step in spec.make.workflow if "ci" in step.contexts)
        for step in approvals:
            actual = next(
                item for item in steps if item.get("id") == f"approval-{step.identity}"
            )
            tm.that(
                actual["run"],
                eq=f"{spec.make.ci.variable}={spec.make.ci.value} {step.make_command}",
            )
        commands = [str(item.get("run", "")) for item in steps]
        for verb in (c.Infra.VERB_CHECK_FULL, "tests-full"):
            tm.fail(any(f"make {verb}" in command for command in commands))
        tm.fail(any("full_check" in str(item.get("if", "")) for item in steps))

    @staticmethod
    @c.Tests.MARK.parametrize("verb", [c.Infra.VERB_CHECK, c.Infra.VERB_CHECK_FULL])
    def test_ci_workflow_rejects_automatic_complete_checks(verb: str) -> None:
        """Neither complete check transport belongs in automatic fast CI."""
        payload = config.Infra.codegen.make.model_dump(
            mode="json", exclude_computed_fields=True
        )
        payload["workflow"] = [
            *u.Tests.json_rows(payload, "workflow"),
            m.Infra.MakeWorkflowStepSpec(
                identity="fixture-complete-check",
                verb=verb,
                phase=c.Infra.CheckPhase.COMPLETE,
                contexts=("local", "ci"),
            ).model_dump(mode="json", exclude_computed_fields=True),
        ]
        with u.Tests.raises(e.PydanticValidationError, match="CI requires setup"):
            m.Infra.MakeSpec.model_validate(payload)
