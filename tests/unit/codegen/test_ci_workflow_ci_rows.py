"""CI renders only the workflow rows whose declared contexts include CI.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from flext_infra import config
from tests import c, e, m, p, t, tm, u


class TestsFlextInfraCiWorkflowCiRows:
    """The CI job runs the declared CI rows and nothing from the local partition."""

    @staticmethod
    @c.Tests.MARK.parametrize(
        "profile", [c.Infra.MakeProfile.STANDALONE, c.Infra.MakeProfile.WORKSPACE]
    )
    def test_ci_runs_only_ci_rows_without_complete_check(
        profile: c.Infra.MakeProfile,
    ) -> None:
        """Both profiles run each CI row once and never a complete check."""
        root = Path(__file__).resolve().parents[3]
        spec = u.CodegenTestSupport.Ci.workflow_spec(
            dist=config.Infra.name,
            make_profile=profile,
            repository_branch="0.12.0-dev",
            ci_trigger_branches=tuple(
                config.Infra.codegen.branch_policy.ci_trigger_branches
            ),
        )
        template = (
            root / "src/flext_infra/templates/project/base/.github/workflows/ci.yml.j2"
        )
        rendered = tm.ok(u.Cli.template_render(template, spec))
        payload = u.json_mapping_adapter().validate_python(
            tm.ok(u.Cli.yaml_parse(rendered))
        )
        triggers = u.json_mapping_adapter().validate_python(payload["on"])
        tm.that(triggers["workflow_dispatch"], eq=None)
        call = u.json_mapping_adapter().validate_python(triggers["workflow_call"])
        call_inputs = u.json_mapping_adapter().validate_python(call["inputs"])
        tm.that(tuple(call_inputs), eq=("ref",))
        steps = u.CodegenTestSupport.Ci.ci_job_steps(rendered)
        approvals = tuple(step for step in spec.make.workflow if "ci" in step.contexts)
        prefix = f"{spec.make.ci.variable}={spec.make.ci.value} make "
        observed = tuple(
            command
            for step in steps
            if isinstance(command := step.get("run"), str)
            and command.startswith(prefix)
        )
        tm.that(
            observed,
            eq=tuple(
                f"{spec.make.ci.variable}={spec.make.ci.value} {step.make_command}"
                for step in approvals
            ),
        )
        TestsFlextInfraCiWorkflowCiRows._assert_no_complete_check(spec, steps, rendered)
        TestsFlextInfraCiWorkflowCiRows._assert_failure_receipts(spec, steps, approvals)

    @staticmethod
    def _assert_no_complete_check(
        spec: p.Infra.GithubWorkflowRenderSpec,
        steps: tuple[t.JsonMapping, ...],
        rendered: str,
    ) -> None:
        """No complete-phase row or check-full command reaches the CI workflow."""
        complete = tuple(
            step
            for step in spec.make.workflow
            if step.phase == c.Infra.CheckPhase.COMPLETE
        )
        tm.that(len(complete), gt=0)
        for step in complete:
            tm.that("ci" in step.contexts, eq=False)
            tm.fail(
                any(step.make_command in str(item.get("run", "")) for item in steps)
            )
        tm.that(rendered, lacks=f"make {c.Infra.VERB_CHECK_FULL}")
        tm.that(rendered, lacks="full_check")

    @staticmethod
    def _assert_failure_receipts(
        spec: p.Infra.GithubWorkflowRenderSpec,
        steps: tuple[t.JsonMapping, ...],
        approvals: tuple[p.Infra.MakeWorkflowStepSpec, ...],
    ) -> None:
        """Failures retain the declared receipts after the last approval row."""
        receipts = next(
            step
            for step in steps
            if step.get("name") == "Upload gate receipts on failure"
        )
        last = next(
            step
            for step in steps
            if step.get("id") == f"approval-{approvals[-1].identity}"
        )
        tm.that(steps.index(last), lt=steps.index(receipts))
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
