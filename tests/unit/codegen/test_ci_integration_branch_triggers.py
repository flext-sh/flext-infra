"""Verify ci.yml branch-trigger generation matches the declared baseline.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra import config
from flext_infra.codegen import FlextInfraCodegenConform
from tests import c, m, tm, u


class TestsFlextInfraCiIntegrationBranchTriggers:
    """Keep integration triggers on one typed owner."""

    baseline_branches = tuple(config.Infra.codegen.branch_policy.ci_trigger_branches)

    @staticmethod
    def _trigger_section(rendered: str) -> str:
        return rendered.split('"on":', maxsplit=1)[1].split(
            "# End SECTION: triggers",
            maxsplit=1,
        )[0]

    @staticmethod
    def _branch_count(triggers: str, branch: str) -> int:
        return triggers.splitlines().count(f"      - {branch}")

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_ci_triggers_include_custom_workspace_integration_branch(self) -> None:
        """Test ci triggers include custom workspace integration branch."""
        custom_branch = "feature/v0-4-0-multitenant-weaviate"
        spec = u.Tests.Ci.workflow_spec(
            dist="mcb",
            make_profile=c.Infra.MakeProfile.STANDALONE,
            repository_branch=custom_branch,
            ci_trigger_branches=u.Tests.Ci.ci_trigger_branches(custom_branch),
        )
        triggers = self._trigger_section(u.Tests.render_ci_workflow(spec))

        tm.that(self._branch_count(triggers, custom_branch), eq=1)
        for baseline in self.baseline_branches:
            tm.that(self._branch_count(triggers, baseline), eq=1)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_ci_triggers_deduplicate_integration_branch_against_baselines(self) -> None:
        """Test ci triggers deduplicate integration branch against baselines."""
        spec = u.Tests.Ci.workflow_spec(
            dist="mcb",
            make_profile=c.Infra.MakeProfile.STANDALONE,
            repository_branch="develop",
            ci_trigger_branches=u.Tests.Ci.ci_trigger_branches("develop"),
        )
        triggers = self._trigger_section(u.Tests.render_ci_workflow(spec))

        for branch in self.baseline_branches:
            tm.that(self._branch_count(triggers, branch), eq=1)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_ci_runs_on_pull_request_only_never_on_push(self) -> None:
        """The integration push runs no CI; the PR carries the integration branches."""
        spec = u.Tests.Ci.workflow_spec(
            dist="mcb",
            make_profile=c.Infra.MakeProfile.STANDALONE,
            repository_branch="develop",
            ci_trigger_branches=u.Tests.Ci.ci_trigger_branches("develop"),
        )
        ci = tm.ok(u.Cli.yaml_parse(u.Tests.render_ci_workflow(spec)))
        events = u.Cli.json_as_mapping(ci[c.ParserBooleanToken.ON])

        tm.that("push" in events, eq=False)
        tm.that("pull_request" in events, eq=True)
        branches = u.Cli.json_as_mapping(events["pull_request"])["branches"]
        tm.that(branches, has=["develop", *self.baseline_branches])

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_title_edits_revalidate_only_the_release_plan_workflow() -> None:
        """A PR title edit re-runs the release guard and never cancels CI."""
        ci_spec = u.Tests.Ci.workflow_spec(
            dist="mcb",
            make_profile=c.Infra.MakeProfile.STANDALONE,
            repository_branch="develop",
            ci_trigger_branches=u.Tests.Ci.ci_trigger_branches("develop"),
        )
        ci = tm.ok(u.Cli.yaml_parse(u.Tests.render_ci_workflow(ci_spec)))
        ci_events = u.Cli.json_as_mapping(ci[c.ParserBooleanToken.ON])
        ci_activities = u.Cli.json_as_sequence(
            u.Cli.json_as_mapping(ci_events["pull_request"])["types"],
        )
        tm.that(ci_activities, empty=False)
        tm.that(ci_activities, lacks="edited")
        spec = u.Tests.Ci.workflow_spec(
            dist="release-plan-consumer",
            make_profile=c.Infra.MakeProfile.STANDALONE,
            repository_branch="develop",
            ci_trigger_branches=(),
        )
        guard = tm.ok(
            u.Cli.yaml_parse(
                tm.ok(
                    u.Cli.template_render(
                        u.Infra.codegen_templates_root(config.Infra.codegen)
                        / "base"
                        / c.Infra.GITHUB_WORKFLOWS_RELATIVE_PATH
                        / "release-plan.yml.j2",
                        spec,
                    ),
                ),
            ),
        )
        guard_events = u.Cli.json_as_mapping(guard[c.ParserBooleanToken.ON])
        tm.that(
            u.Cli.json_as_sequence(
                u.Cli.json_as_mapping(guard_events["pull_request"])["types"],
            ),
            has="edited",
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "template_source",
        [
            entry.source
            for entry in config.Infra.codegen.templates.entries
            if entry.source is not None
            and not entry.requires_release_protocol
            and Path(entry.destination).is_relative_to(
                c.Infra.GITHUB_WORKFLOWS_RELATIVE_PATH,
            )
        ],
    )
    def test_event_context_matches_the_rendered_workflow_triggers(
        template_source: Path,
    ) -> None:
        """Only workflows declaring PR events may reference their payload."""
        spec = u.Tests.Ci.workflow_spec(
            dist="event-context-consumer",
            make_profile=c.Infra.MakeProfile.STANDALONE,
            repository_branch="integration/event-context-consumer",
            ci_trigger_branches=(),
        )
        template_root = u.Infra.codegen_templates_root(config.Infra.codegen)
        template = template_root / template_source
        rendered = tm.ok(u.Cli.template_render(template, spec))
        document = tm.ok(u.Cli.yaml_parse(rendered))
        events = u.Cli.JSON_MAPPING_ADAPTER.validate_python(
            document[c.ParserBooleanToken.ON]
        )

        tm.that(
            "github.event.pull_request" in rendered and "pull_request" not in events,
            eq=False,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_workflow_projection_uses_only_manifest_workflows() -> None:
        """Scoped recovery retains every non-workflow destination."""
        codegen = config.Infra.codegen
        contract = FlextInfraCodegenConform.Generate.surface_contract(
            c.Infra.CodegenConformSurface.WORKFLOWS,
            codegen=codegen,
        )
        # The commit and push hooks are the local half of the workflow contract.
        expected = frozenset(
            entry.destination
            for entry in codegen.templates.entries
            if Path(entry.destination).is_relative_to(
                c.Infra.GITHUB_WORKFLOWS_RELATIVE_PATH,
            )
            or entry.destination == c.Infra.PRE_COMMIT_CONFIG_FILENAME
        )

        tm.that(expected, empty=False)
        tm.that(contract.destinations, eq=expected)
        tm.fail(contract.pyproject)
        tm.fail(contract.tooling)
        tm.fail(contract.custom)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "profile", tuple(c.Infra.MakeProfile)
    )
    def test_ci_and_hook_share_the_check_and_test_workflow(
        profile: c.Infra.MakeProfile,
    ) -> None:
        """CI approval and the commit hook share their check and test operations."""
        codegen = config.Infra.codegen
        spec = u.Tests.Ci.workflow_spec(
            dist="approval-consumer",
            make_profile=profile,
            repository_branch="integration/approval-consumer",
            ci_trigger_branches=(),
        )
        root = u.Infra.codegen_templates_root(config.Infra.codegen) / "base"
        rendered = u.Tests.render_ci_workflow(spec)
        steps = u.Tests.Ci.ci_job_steps(rendered)
        approval = tuple(
            step for step in steps if str(step.get("id", "")).startswith("approval-")
        )
        tm.that(
            tuple(step["run"] for step in approval),
            eq=tuple(
                step.make_command
                for step in codegen.make.workflow
                if "ci" in step.contexts
            ),
        )
        # Quoted diagnostics may recommend a local resolver without executing it.
        for step in steps:
            for line in str(step.get("run", "")).splitlines():
                command = c.Infra.DOCS_MAKE_COMMAND_RE.match(line)
                if command is not None:
                    tm.that(
                        command.group("verb") in {"gen", "upg", "dep"},
                        eq=False,
                    )
        tm.that(rendered, lacks=["continue-on-error", "make pre-commit"])
        hook = tm.ok(
            u.Cli.template_render(
                root / ".pre-commit-config.yaml.j2",
                m.Infra.MakeWorkflowRenderSpec(
                    dist=spec.dist,
                    make=codegen.make,
                    docs_only_globs=config.Infra.codegen.docs_only_globs,
                ),
            ),
        )
        # The hook passes no context token: the verb reads PREK_HOOK_STAGE.
        # MAKEFLAGS is preserved: it carries the capped -j the caller set
        # (ai-hub wip runs the verb inside a CPU/memory-capped scope).
        # The invoking checkout is read before the Git variables are unset.
        hook_prelude = (
            "unset $(git rev-parse --local-env-vars); "
            'FLEXT_INVOKING_CHECKOUT="$invoking"'
        )
        commit_steps = tuple(
            step for step in codegen.make.workflow if "pre_commit" in step.contexts
        )
        # ADR-038 decision 7 (attestation amendment 2026-12-04): the commit hook
        # provisions, checks and tests the index tree it is about to commit.
        tm.that(
            tuple(step.verb for step in commit_steps),
            eq=(c.Infra.VERB_SETUP, c.Infra.VERB_CHECK, c.Infra.VERB_TEST),
        )
        # Each commit row renders its own hook through Make, in workflow order.
        positions = [
            hook.index(f"flext-pre-commit-{step.identity}") for step in commit_steps
        ]
        tm.that(positions, eq=sorted(positions))
        for step in commit_steps:
            tm.that(hook, has=f"{hook_prelude} {step.make_command}")
        tm.that(hook, lacks=['"$FLEXT"', ".venv/bin"])
        # Comments may name other verbs; no hook command runs them.
        for line in hook.splitlines():
            if "bash -eu -o pipefail -c" in line:
                tm.that(line, lacks=["make pre-commit", "make fmt", "make fix"])

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "profile", tuple(c.Infra.MakeProfile)
    )
    def test_ci_preserves_original_execution_receipts_on_every_outcome(
        profile: c.Infra.MakeProfile,
    ) -> None:
        """The rendered Actions upload preserves causal evidence without logs."""
        spec = u.Tests.Ci.workflow_spec(
            dist="receipt-consumer",
            make_profile=profile,
            repository_branch="integration/receipt-consumer",
            ci_trigger_branches=(),
        )
        rendered = u.Tests.render_ci_workflow(spec)
        steps = u.Tests.Ci.ci_job_steps(rendered)
        upload = next(
            step
            for step in steps
            if step.get("uses")
            == (
                f"{spec.github_actions['upload-artifact'].repository}"
                f"@{spec.github_actions['upload-artifact'].version}"
            )
        )
        approvals = [step for step in spec.make.workflow if "ci" in step.contexts]
        for step in approvals[1:]:
            tm.that(upload["if"], has=f"steps.approval-{step.identity}.outcome")
        tm.that(upload["if"], lacks="always()")
        inputs = u.Cli.json_as_mapping(upload["with"])
        tm.that(inputs["if-no-files-found"], eq="error")
        tm.that(inputs["include-hidden-files"], eq=True)
        paths = str(inputs["path"]).splitlines()
        tm.that(
            paths,
            has=[".reports/check/**/*.sarif", ".reports/check/**/*.md"],
        )
        tm.that(
            paths,
            has=[
                f"{spec.make.gate_receipts_directory}/**/{spec.gate_original_receipt_filename}",
                f"{spec.make.gate_receipts_directory}/**/check/**/*.sarif",
                f"{spec.make.gate_receipts_directory}/**/check/**/*.md",
            ],
        )
        for private_name in (
            c.Infra.GATE_CAPTURE_START_FILENAME,
            c.Infra.GATE_CAPTURE_RESULT_FILENAME,
            "command.txt",
        ):
            tm.fail(any(path.endswith(private_name) for path in paths))
        publication = c.Infra.CODEGEN_PUBLICATION_REPORT_RELATIVE_PATH
        tm.that(
            paths,
            has=[
                c.Infra.CODEGEN_PLAN_REPORT_RELATIVE_PATH.as_posix(),
                publication.as_posix(),
                f"{c.Infra.CODEGEN_PUBLICATION_ARCHIVE_RELATIVE_PATH.as_posix()}/**/*.json",
                f"{c.Infra.WORKSPACE_OPERATION_REPORT_DIRECTORY.as_posix()}/*.json",
            ],
        )
        tm.fail(any(path.endswith(".log") for path in paths))
        tm.that(rendered, lacks=["continue-on-error"])

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_tool_cache_is_keyed_by_lock_state_and_saved_on_miss() -> None:
        """One immutable entry per lock state, written only when the key missed.

        Only the exact key restores: a prefix fallback carried each earlier
        lock state's installs into the next entry until it filled the disk.
        """
        spec = u.Tests.Ci.workflow_spec(
            dist="cache-consumer",
            make_profile=c.Infra.MakeProfile.STANDALONE,
            repository_branch="integration/cache-consumer",
            ci_trigger_branches=(),
        )
        rendered = u.Tests.render_ci_workflow(spec)
        steps = u.Tests.Ci.ci_job_steps(rendered)
        restore = next(step for step in steps if step.get("id") == "tool-cache")
        save = next(step for step in steps if step.get("name") == "Save tool caches")
        restore_inputs = u.Cli.json_as_mapping(restore["with"])
        save_inputs = u.Cli.json_as_mapping(save["with"])
        primary_key = u.Cli.json_pick_str(restore_inputs, "key")
        tm.that(primary_key, empty=False)
        tm.that(list(restore_inputs), lacks="restore-keys")
        tm.that(primary_key, has=spec.python_version)
        tm.that(primary_key, has="hashFiles(")
        tm.that(
            primary_key,
            lacks=["${{ github.run_id }}", "${{ github.run_attempt }}"],
        )
        tm.that(
            save_inputs["key"],
            eq="${{ steps.tool-cache.outputs.cache-primary-key }}",
        )
        tm.that(
            save["if"],
            has=[
                "always()",
                "github.event_name == 'workflow_dispatch'",
                "github.ref_type == 'branch'",
                "github.workflow_ref == format(",
                "/.github/workflows/ci.yml@",
                "inputs.ref == ''",
                "github.ref_name == 'integration/cache-consumer'",
                "github.ref_name == github.event.repository.default_branch",
                "steps.tool-cache.outcome == 'success'",
                "steps.tool-cache.outputs.cache-hit != 'true'",
                "steps.tool-cache.outputs.cache-primary-key != ''",
            ],
        )
        tm.that(
            save["if"],
            lacks=["success()", "!cancelled()", "pull_request", "push", "schedule"],
        )
        tm.that(save_inputs["path"], eq=restore_inputs["path"])
        cache_action = spec.github_actions["cache"]
        tm.that(
            save["uses"],
            eq=f"{cache_action.repository}/save@{cache_action.version}",
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "missing",
        sorted({
            step.verb
            for step in config.Infra.codegen.make.workflow
            if "ci" in step.contexts
        }),
    )
    def test_typed_approval_rejects_missing_stages(missing: str) -> None:
        """A truncated workflow cannot become an approval contract."""
        owner = config.Infra.codegen.make
        payload = owner.model_dump(exclude_computed_fields=True)
        payload["workflow"] = [
            step.model_dump() for step in owner.workflow if step.verb != missing
        ]
        # The topology validator or the CI approval law owns each rejection.
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match="workflow|CI requires"
        ):
            m.Infra.MakeSpec.model_validate(payload)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_typed_approval_cannot_disable_pre_commit() -> None:
        """Projection enablement is mandatory rather than a per-project option."""
        owner = config.Infra.codegen.make
        payload = owner.model_dump(exclude_computed_fields=True)
        payload["pre_commit"] = False
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match="pre_commit"
        ):
            m.Infra.MakeSpec.model_validate(payload)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_maintenance_checkout_retains_published_refs() -> None:
        """Native generation needs published refs without changing the admitted SHA."""
        spec = u.Tests.Ci.workflow_spec(
            dist="flext-infra",
            make_profile=c.Infra.MakeProfile.STANDALONE,
            repository_branch="integration/native-maintenance",
            ci_trigger_branches=(),
        )
        rendered = u.Tests.render_ci_workflow(spec)
        document = tm.ok(u.Cli.yaml_parse(rendered))
        jobs = u.Cli.json_as_mapping(document["jobs"])
        maintenance = u.Cli.json_as_mapping(jobs["infra-maintenance"])
        steps = [
            u.Cli.json_as_mapping(step)
            for step in u.Cli.json_as_sequence(maintenance["steps"])
        ]
        action = spec.github_actions["checkout"]
        checkout = next(
            step
            for step in steps
            if step.get("uses") == f"{action.repository}@{action.version}"
        )
        inputs = u.Cli.json_as_mapping(checkout["with"])
        tm.that(inputs["fetch-depth"], eq=0)
        tm.that(inputs["ref"], eq="${{ steps.admit.outputs.sha }}")
        tm.that(inputs["persist-credentials"], eq=False)
