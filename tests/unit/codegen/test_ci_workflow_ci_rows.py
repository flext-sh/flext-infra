"""CI never runs the operator-reserved complete checker phase.

The complete phase belongs to the on-demand local verb ``make check-full``
(operator 2026-12-01: it was never authorized for CI). CI keeps the declared
ci-context approval rows: setup, the primary check and the fast tests. The
manual post-step retains full test qualification. The model already refuses
a complete check row in the CI context.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra import config
from tests import c, e, m, p, t, tm, u


class TestsFlextInfraCiWorkflowCiRows:
    """Generated CI preserves its approval rows and explicit full test dispatch."""

    _CI_TEMPLATE = "src/flext_infra/templates/project/base/.github/workflows/ci.yml.j2"
    _DOCS_TEMPLATE = (
        "src/flext_infra/templates/project/base/.github/workflows/docs.yml.j2"
    )

    @staticmethod
    def _spec(
        profile: c.Infra.MakeProfile,
    ) -> tuple[Path, p.Infra.GithubWorkflowRenderSpec]:
        """Build one rendered contract carrying the real custom post steps.

        Returns:
            The repository root and the strictly typed render contract.

        """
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
        return root, spec

    @staticmethod
    def _render(
        root: Path, relative: str, spec: p.Infra.GithubWorkflowRenderSpec
    ) -> str:
        """Render one workflow template and publish its report artifact.

        Returns:
            The rendered workflow text.

        """
        rendered = tm.ok(u.Cli.template_render(root / relative, spec))
        artifact = (
            root
            / c.Infra.REPORTS_DIR_NAME
            / "ci-authorized-check"
            / f"{spec.make_profile.value}-{Path(relative).name}.yml"
        )
        artifact.parent.mkdir(parents=True, exist_ok=True)
        tm.ok(u.Cli.atomic_write_text_file(artifact, rendered))
        return rendered

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "profile", [c.Infra.MakeProfile.STANDALONE, c.Infra.MakeProfile.WORKSPACE]
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_ci_runs_only_the_declared_ci_rows(
        profile: c.Infra.MakeProfile,
    ) -> None:
        """Both profiles preserve CI approval and the separate manual test gate."""
        root, spec = TestsFlextInfraCiWorkflowCiRows._spec(profile)
        rendered = TestsFlextInfraCiWorkflowCiRows._render(
            root, TestsFlextInfraCiWorkflowCiRows._CI_TEMPLATE, spec
        )
        tm.fail("full_check" in rendered)
        tm.fail(c.Infra.VERB_CHECK_FULL in rendered)
        tm.fail("CHECK_PHASE=complete" in rendered)
        payload = u.json_mapping_adapter().validate_python(
            tm.ok(u.Cli.yaml_parse(rendered))
        )
        triggers = u.json_mapping_adapter().validate_python(payload["on"])
        for event in ("workflow_dispatch", "workflow_call"):
            event_spec = u.json_mapping_adapter().validate_python(triggers[event])
            declared_inputs = u.json_mapping_adapter().validate_python(
                event_spec.get("inputs", {})
            )
            tm.fail("full_check" in declared_inputs)
        steps = u.CodegenTestSupport.Ci.ci_job_steps(rendered)
        tm.fail(any(step.get("id") == "qualification-check" for step in steps))
        approvals = tuple(step for step in spec.make.workflow if "ci" in step.contexts)
        for step in approvals:
            actual = next(
                item for item in steps if item.get("id") == f"approval-{step.identity}"
            )
            tm.that(
                actual["run"],
                eq=step.make_command,
            )
        TestsFlextInfraCiWorkflowCiRows._assert_no_complete_check(spec, steps)
        TestsFlextInfraCiWorkflowCiRows._assert_full_test_dispatch(
            spec, steps, approvals
        )

    @staticmethod
    def _assert_no_complete_check(
        spec: p.Infra.GithubWorkflowRenderSpec,
        steps: tuple[t.JsonMapping, ...],
    ) -> None:
        """Complete checker rows stay local; setup and tests keep their phase."""
        complete = tuple(
            step
            for step in spec.make.workflow
            if step.verb in {c.Infra.VERB_CHECK, c.Infra.VERB_CHECK_FULL}
            and step.phase == c.Infra.CheckPhase.COMPLETE
        )
        tm.that(len(complete), gt=0)
        for step in complete:
            tm.that("ci" in step.contexts, eq=False)
            tm.fail(
                any(step.make_command in str(item.get("run", "")) for item in steps)
            )

    @staticmethod
    def _assert_full_test_dispatch(
        spec: p.Infra.GithubWorkflowRenderSpec,
        steps: tuple[t.JsonMapping, ...],
        approvals: tuple[p.Infra.MakeWorkflowStepSpec, ...],
    ) -> None:
        """The full native test inventory runs only on explicit manual dispatch.

        Release dispatches the same workflow and always names its verified
        commit in ``expected_sha``, so that automatic run is not an opt-in. A
        reusable call names its candidate in ``ref`` and keeps the caller's
        event, so a manually dispatched Release is no opt-in either.
        """
        full = next(
            step
            for step in steps
            if step.get("name") == "Full native test qualification"
        )
        tm.that(
            full["run"],
            eq="make tests-full",
        )
        tm.that(
            full["if"],
            eq=(
                "${{ success() && github.event_name == 'workflow_dispatch' && "
                "inputs.expected_sha == '' && inputs.ref == '' }}"
            ),
        )
        # The other project-owned steps need the environment `make setup`
        # provisions, which a documentation-only pull request never has.
        custom = u.json_list_adapter().validate_python(
            tm.ok(u.Cli.yaml_parse(f"steps:\n{spec.custom_post_steps}"))["steps"]
        )
        for item in custom:
            step = u.json_mapping_adapter().validate_python(item)
            if step["name"] != full["name"]:
                tm.that(step["if"], has="steps.changes.outputs.code == 'true'")
        prefix = "make "
        observed = tuple(
            command
            for step in steps
            if isinstance(command := step.get("run"), str)
            and command.startswith(prefix)
        )
        tm.that(
            observed,
            eq=(
                *(step.make_command for step in approvals),
                full["run"],
            ),
        )
        approvals_ids = tuple(f"approval-{step.identity}" for step in approvals)
        identifiers = [str(step.get("id", "")) for step in steps]
        tm.that(
            tuple(identifiers.index(identity) for identity in approvals_ids),
            eq=tuple(sorted(identifiers.index(identity) for identity in approvals_ids)),
        )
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
                (
                    f"{spec.make.gate_receipts_directory}/**/"
                    f"{c.Infra.GATE_ORIGINAL_RECEIPT_FILENAME}"
                ),
                f"{spec.make.gate_receipts_directory}/**/check/**/*.sarif",
                f"{spec.make.gate_receipts_directory}/**/check/**/*.md",
                *(
                    f"{spec.make.testmon_cache.reports_directory}/**/{name}"
                    for name in (
                        "junit.xml",
                        "run-context.json",
                        "run-accounting.json",
                        "selection-plan.json",
                        "testmon-selection.json",
                        "testmon-inventory.json",
                        "selection-outcome.json",
                        "suite-outcome.json",
                        "cache-before.json",
                        "cache-after.json",
                    )
                ),
            ],
        )
        tm.that(upload["include-hidden-files"], eq=True)
        tm.that(upload["if-no-files-found"], eq="error")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "profile", [c.Infra.MakeProfile.STANDALONE, c.Infra.MakeProfile.WORKSPACE]
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_docs_runs_the_primary_check_once(profile: c.Infra.MakeProfile) -> None:
        """The docs workflow runs one unconditional primary check."""
        root, spec = TestsFlextInfraCiWorkflowCiRows._spec(profile)
        rendered = TestsFlextInfraCiWorkflowCiRows._render(
            root, TestsFlextInfraCiWorkflowCiRows._DOCS_TEMPLATE, spec
        )
        tm.fail("full_check" in rendered)
        tm.fail(c.Infra.VERB_CHECK_FULL in rendered)
        tm.fail("CHECK_PHASE=complete" in rendered)
        workflow = u.json_mapping_adapter().validate_python(
            tm.ok(u.Cli.yaml_parse(rendered))
        )
        triggers = u.Cli.JSON_MAPPING_ADAPTER.validate_python(workflow["on"])
        tm.that(
            u.Cli.JSON_MAPPING_ADAPTER.validate_python(triggers["workflow_dispatch"]),
            eq={},
        )
        # A path that lets a pull request skip the ci make steps is checked here.
        push = u.Cli.JSON_MAPPING_ADAPTER.validate_python(triggers["push"])
        tm.that(push["paths"], has=list(spec.docs_only_globs))
        jobs = u.Cli.JSON_MAPPING_ADAPTER.validate_python(workflow["jobs"])
        docs_job = u.Cli.JSON_MAPPING_ADAPTER.validate_python(jobs["docs-quality"])
        steps = [
            u.Cli.JSON_MAPPING_ADAPTER.validate_python(step)
            for step in u.Cli.JSON_LIST_ADAPTER.validate_python(docs_job["steps"])
        ]
        check_steps = [
            step
            for step in steps
            if str(step.get("run", "")).split()[:2]
            in (["make", c.Infra.VERB_CHECK], ["make", c.Infra.VERB_CHECK_FULL])
        ]
        tm.that(len(check_steps), eq=1)
        declared = next(
            step
            for step in spec.make.workflow
            if step.verb == c.Infra.VERB_CHECK
            and step.phase == c.Infra.CheckPhase.PRIMARY
        )
        tm.that(check_steps[0]["run"], eq=declared.make_command)
        tm.that(check_steps[0].get("if"), eq=None)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "verb", [c.Infra.VERB_CHECK, c.Infra.VERB_CHECK_FULL]
    )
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
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            e.PydanticValidationError, match="CI requires setup"
        ):
            u.Cli.config_decode(
                u.json_mapping_adapter().validate_python(payload), m.Infra.MakeSpec
            )
