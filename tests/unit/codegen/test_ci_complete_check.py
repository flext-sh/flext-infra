"""Optional complete checks preserve the mandatory CI approval contract.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from flext_infra import config
from tests import c, e, m, p, t, tm, u


class TestsFlextInfraCiCompleteCheck:
    """The manual port calls the existing complete native check."""

    @staticmethod
    @c.Tests.MARK.parametrize(
        "profile", [c.Infra.MakeProfile.STANDALONE, c.Infra.MakeProfile.WORKSPACE]
    )
    def test_complete_check_is_optional_and_keeps_required_steps(
        profile: c.Infra.MakeProfile,
    ) -> None:
        """Render both profiles without changing required CI or gate selection."""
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
            event_spec = u.json_mapping_adapter().validate_python(triggers[event])
            inputs = u.json_mapping_adapter().validate_python(event_spec["inputs"])
            full_check = u.json_mapping_adapter().validate_python(inputs["full_check"])
            tm.that(full_check["default"], eq=False)
            tm.that(full_check["type"], eq="boolean")
            tm.that(full_check["required"], eq=False)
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
        complete = next(
            step
            for step in spec.make.workflow
            if step.verb in {c.Infra.VERB_CHECK, c.Infra.VERB_CHECK_FULL}
            and step.phase == c.Infra.CheckPhase.COMPLETE
        )
        optional = next(
            step for step in steps if step.get("id") == "qualification-check"
        )
        tm.that(
            optional["run"],
            eq=f"{spec.make.ci.variable}={spec.make.ci.value} {complete.make_command}",
        )
        tm.that(complete.make_command, eq=f"make {c.Infra.VERB_CHECK_FULL}")
        tm.that(optional["if"], has="inputs.full_check == true")
        TestsFlextInfraCiCompleteCheck._assert_full_failure_receipts(
            spec, steps, approvals, optional
        )

    @staticmethod
    def _assert_full_failure_receipts(
        spec: p.Infra.GithubWorkflowRenderSpec,
        steps: tuple[t.JsonMapping, ...],
        approvals: tuple[p.Infra.MakeWorkflowStepSpec, ...],
        optional: t.JsonMapping,
    ) -> None:
        """FULL failures retain declared receipts after the optional qualification."""
        full = next(
            step
            for step in steps
            if step.get("name") == "Full native test qualification"
        )
        tm.that(
            full["run"],
            eq=f"{spec.make.ci.variable}={spec.make.ci.value} make tests-full",
        )
        tm.that(
            full["if"],
            eq=(
                "${{ success() && github.event_name == 'workflow_dispatch' "
                "&& inputs.full_check == true }}"
            ),
        )
        tm.that(steps.index(optional), lt=steps.index(full))
        receipts = next(
            step
            for step in steps
            if step.get("name") == "Upload gate receipts on failure"
        )
        tm.that(steps.index(full), lt=steps.index(receipts))
        ran = " || ".join(
            f"steps.approval-{step.identity}.outcome == '{outcome}'"
            for step in approvals[1:]
            for outcome in ("success", "failure")
        )
        tm.that(receipts["if"], eq=f"${{{{ failure() && ({ran}) }}}}")
        upload = u.json_mapping_adapter().validate_python(receipts["with"])
        tm.that(
            str(upload["path"]).splitlines(),
            eq=[
                f"{spec.make.gate_receipts_directory}/**",
                f"{spec.make.testmon_cache.reports_directory}/**",
            ],
        )
        tm.that(upload["include-hidden-files"], eq=True)
        tm.that(upload["if-no-files-found"], eq="error")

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
