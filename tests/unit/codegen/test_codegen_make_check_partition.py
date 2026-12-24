"""Every check partition derives from each gate's declared stage.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import venv
from collections.abc import Mapping
from pathlib import Path

import flext_infra
from flext_infra import config
from tests import c, e, m, t, tm, u


class TestsFlextInfraCodegenMakeCheckPartition:
    """Keep CI, local checks and the fast hook on their declared boundaries."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("phase", "command"),
        [
            (
                c.Infra.CheckPhase.PRIMARY,
                f"make {c.Infra.VERB_CHECK}",
            ),
            (c.Infra.CheckPhase.COMPLETE, f"make {c.Infra.VERB_CHECK_FULL}"),
        ],
    )
    def test_check_command_preserves_its_declared_phase(
        phase: c.Infra.CheckPhase,
        command: str,
    ) -> None:
        """Each phase renders a bare public verb: primary is the Makefile default.

        The complete phase is its own verb, so no caller spells ``CHECK_PHASE``
        (operator order 2026-12-03, ADR-037).
        """
        operation = m.Infra.MakeOperationSpec(
            verb=c.Infra.VERB_CHECK,
            phase=phase,
        )

        tm.that(operation.make_command, eq=command)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_full_check_command_is_complete_without_a_phase_selector() -> None:
        """The public full verb cannot be narrowed to primary evidence."""
        operation = m.Infra.MakeOperationSpec(verb=c.Infra.VERB_CHECK_FULL)
        tm.that(operation.phase, eq=c.Infra.CheckPhase.COMPLETE)
        tm.that(operation.make_command, eq=f"make {c.Infra.VERB_CHECK_FULL}")
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            e.PydanticValidationError, match="only check declares primary"
        ):
            m.Infra.MakeOperationSpec(
                verb=c.Infra.VERB_CHECK_FULL,
                phase=c.Infra.CheckPhase.PRIMARY,
            )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "verb", [c.Infra.VERB_CHECK, c.Infra.VERB_CHECK_FULL]
    )
    def test_complete_workflow_accepts_the_explicit_full_verb(verb: str) -> None:
        """Both typed spellings retain the same complete workflow transport."""
        payload = config.Infra.codegen.make.model_dump(
            mode="json", exclude_computed_fields=True
        )
        payload["workflow"] = [
            {**row, "verb": verb}
            if row["verb"] == c.Infra.VERB_CHECK
            and row["phase"] == c.Infra.CheckPhase.COMPLETE
            else row
            for row in u.Tests.json_rows(payload, "workflow")
        ]
        make = u.Cli.config_decode(payload, m.Infra.MakeSpec)
        complete = next(
            step
            for step in make.workflow
            if step.verb in {c.Infra.VERB_CHECK, c.Infra.VERB_CHECK_FULL}
            and step.phase == c.Infra.CheckPhase.COMPLETE
        )
        tm.that(complete.make_command, eq=f"make {c.Infra.VERB_CHECK_FULL}")
        tm.that(make.approval_wrapper_verbs, has=c.Infra.VERB_CHECK)
        tm.that(make.approval_wrapper_verbs, has=c.Infra.VERB_CHECK_FULL)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "verb", (c.Infra.VERB_CHECK, c.Infra.VERB_CHECK_FULL)
    )
    def test_complete_check_is_not_a_required_ci_milestone(verb: str) -> None:
        """The model refuses a complete check row in the CI context."""
        payload = config.Infra.codegen.make.model_dump(
            mode="json", exclude_computed_fields=True
        )
        payload["workflow"] = [
            {**row, "verb": verb, "contexts": ["local", "ci"]}
            if row["verb"] in {c.Infra.VERB_CHECK, c.Infra.VERB_CHECK_FULL}
            and row["phase"] == c.Infra.CheckPhase.COMPLETE
            else row
            for row in u.Tests.json_rows(payload, "workflow")
        ]
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            e.PydanticValidationError, match="CI requires setup"
        ):
            u.Cli.config_decode(payload, m.Infra.MakeSpec)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_sonarcloud_render_contract_round_trips_typed_configuration() -> None:
        """Round-trip owned inputs and reject fields belonging to artifact policy."""
        codegen = config.Infra.codegen
        policy = m.Infra.SonarcloudSpec.model_validate(
            codegen.sonarcloud.model_dump(),
        )
        tm.that(policy, eq=codegen.sonarcloud)
        for exclusion in policy.issue_exclusions:
            restored_exclusion = (
                m.Infra.SonarcloudIssueExclusionSpec.model_validate_json(
                    exclusion.model_dump_json(),
                )
            )
            tm.that(restored_exclusion, eq=exclusion)
        rendered = m.Infra.SonarcloudRenderSpec(
            sonarcloud=policy,
            tests_dir=c.Infra.DIR_TESTS,
        )
        restored = m.Infra.SonarcloudRenderSpec.model_validate_json(
            rendered.model_dump_json(),
        )
        tm.that(restored, eq=rendered)
        tm.that(restored.sonarcloud, eq=codegen.sonarcloud)
        tm.that(restored.tests_dir, eq=c.Infra.DIR_TESTS)
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            e.PydanticValidationError, match="generated_source_globs"
        ):
            m.Infra.SonarcloudRenderSpec.model_validate({
                **rendered.model_dump(),
                "generated_source_globs": codegen.generated_source_globs,
            })

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_registry_declares_one_kind_per_gate() -> None:
        """Every gate vocabulary is derived from the single kind declaration."""
        declared = [
            gate for tools in c.Infra.GATE_TOOLS_BY_KIND.values() for gate in tools
        ]
        tm.that(len(declared), eq=len(set(declared)))
        tm.that(set(c.Infra.GATE_KINDS), eq=set(c.Infra.SARIF_TOOL_INFO))
        tm.that(set(c.Infra.GATE_KINDS), eq=set(c.Infra.ALLOWED_GATES))
        tm.that(
            c.Infra.TYPE_CHECKER_GATES,
            eq=frozenset(
                gate
                for gate, kind in c.Infra.GATE_KINDS.items()
                if kind is c.Infra.GateKind.TYPE_CHECKER
            ),
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_runtime_gate_selection_follows_the_ci_token() -> None:
        """The checker resolves each requested gate set from the typed Make spec."""
        make = config.Infra.codegen.make
        ci = make.ci
        expected = {
            ci.value: make.check_gates_ci,
            ci.pre_commit_value: make.pre_commit_check_gates,
            ci.local_value: make.check_gates_local,
        }
        for token, gates in expected.items():
            with u.Tests.env_vars_context(
                env_vars={ci.variable: token},
                vars_to_clear=(ci.remote_variable,),
            ):
                tm.that(
                    u.Infra.selected_check_gates(make, c.Infra.CheckGateSet.CHECK),
                    eq=gates,
                )
                tm.that(
                    u.Infra.selected_check_gates(
                        make,
                        c.Infra.CheckGateSet.CHECK,
                        phase=c.Infra.CheckPhase.PRIMARY,
                    ),
                    eq=make.check_prerequisite_gates,
                )
        with u.Tests.env_vars_context(
            vars_to_clear=(ci.variable, ci.remote_variable),
        ):
            tm.that(
                u.Infra.selected_check_gates(make, c.Infra.CheckGateSet.CHECK),
                eq=make.check_gates_default,
            )
        tm.that(
            u.Infra.selected_check_gates(make, c.Infra.CheckGateSet.FIX),
            eq=make.check_gates_fixable,
        )
        tm.that(
            u.Infra.selected_check_gates(make, c.Infra.CheckGateSet.FMT),
            eq=make.fmt_gates,
        )
        # Requirement repairs run only in `make upg`; the check fix phase
        # never selects them (ADR-030 amendment 2026-12-12).
        tm.that(
            u.Infra.selected_check_gates(make, c.Infra.CheckGateSet.UPG),
            eq=(c.Infra.DEPS,),
        )
        tm.that(make.check_gates_fixable, lacks=c.Infra.DEPS)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_partitions_derive_from_each_gate_declared_stage() -> None:
        """Every context partition is the stage-admitted slice of the default set.

        The commit hook admits only commit-stage gates, CI admits the commit
        and CI stages, and local/pre-push runs keep every active gate.
        """
        make = config.Infra.codegen.make
        stages = make.check_gate_stages
        tm.that(set(stages), eq=set(make.check_gates_default))
        tm.that(make.check_gates_default, eq=make.check_gates_allowed)
        tm.that(make.check_gates_local, eq=make.check_gates_default)
        tm.that(
            make.check_gates_ci,
            eq=tuple(
                gate
                for gate in make.check_gates_default
                if stages[gate] in {c.Infra.GateStage.COMMIT, c.Infra.GateStage.CI}
            ),
        )
        tm.that(
            make.pre_commit_check_gates,
            eq=tuple(
                gate
                for gate in make.check_gates_default
                if stages[gate] is c.Infra.GateStage.COMMIT
            ),
        )
        tm.ok(set(make.pre_commit_check_gates) <= set(make.check_gates_ci))
        tm.ok(set(make.check_gates_ci) <= set(make.check_gates_local))

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_type_checkers_follow_their_declared_stage() -> None:
        """A type checker reaches CI exactly when its stage admits CI."""
        make = config.Infra.codegen.make
        active_type_checkers = c.Infra.TYPE_CHECKER_GATES & set(
            make.check_gates_default,
        )
        tm.ok(bool(active_type_checkers))
        for gate in active_type_checkers:
            stage = c.Infra.GATE_STAGES[gate]
            tm.that(
                gate in make.check_gates_ci,
                eq=stage in {c.Infra.GateStage.COMMIT, c.Infra.GateStage.CI},
            )
            tm.fail(gate in make.pre_commit_check_gates)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "stage", tuple(c.Infra.GateStage)
    )
    def test_project_declared_gates_follow_their_declared_stage(
        stage: c.Infra.GateStage,
    ) -> None:
        """A repository-owned gate lands in every partition its stage admits."""
        payload = config.Infra.codegen.make.model_dump(
            mode="json", exclude_computed_fields=True
        )
        payload["project_check_gates"] = [
            {
                "name": "fixture-project-gate",
                "module": "fixture_project.gate",
                "stage": stage.value,
            },
        ]

        active = u.Cli.config_decode(payload, m.Infra.MakeSpec)

        tm.that(active.project_check_gates[0].stage is stage, eq=True)
        tm.that(active.check_gates_default, has="fixture-project-gate")
        tm.that(active.check_gates_local, has="fixture-project-gate")
        tm.that(
            "fixture-project-gate" in active.check_gates_ci,
            eq=stage in {c.Infra.GateStage.COMMIT, c.Infra.GateStage.CI},
        )
        tm.that(
            "fixture-project-gate" in active.pre_commit_check_gates,
            eq=stage is c.Infra.GateStage.COMMIT,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_project_declared_gate_defaults_to_the_push_stage() -> None:
        """An undeclared stage keeps a repository validator out of CI and commits."""
        payload = config.Infra.codegen.make.model_dump(
            mode="json", exclude_computed_fields=True
        )
        payload["project_check_gates"] = [
            {"name": "fixture-project-gate", "module": "fixture_project.gate"},
        ]

        active = u.Cli.config_decode(payload, m.Infra.MakeSpec)

        tm.that(
            active.check_gate_stages["fixture-project-gate"],
            eq=c.Infra.GateStage.PUSH,
        )
        tm.that(active.check_gates_ci, lacks="fixture-project-gate")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_context_tokens_must_be_distinct() -> None:
        """Two contexts sharing one token would silently merge their partitions."""
        payload = config.Infra.codegen.make.model_dump(
            mode="json", exclude_computed_fields=True
        )
        ci = u.json_dict_adapter().validate_python(payload["ci"])
        payload["ci"] = {**ci, "pre_commit_value": ci["value"]}
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            e.PydanticValidationError, match="tokens must be distinct"
        ):
            u.Cli.config_decode(payload, m.Infra.MakeSpec)


class TestsFlextInfraCodegenMakeWorkflowContracts:
    """Enforce workflow order, lifecycle admission and runtime prerequisites."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_ci_workflow_runs_only_the_ci_partition() -> None:
        """The CI job runs each approval verb once, in order, under the CI token.

        CI never runs the pre-commit hook verb, the local partition, or the
        operator-reserved complete checker phase (operator 2026-12-01).
        """
        make = config.Infra.codegen.make
        spec = u.Tests.Ci.workflow_spec(
            dist="mcb",
            make_profile=c.Infra.MakeProfile.STANDALONE,
            repository_branch="0.12.0-dev",
            ci_trigger_branches=u.Tests.Ci.ci_trigger_branches("0.12.0-dev"),
        )
        steps = u.Tests.Ci.ci_job_steps(u.Tests.render_ci_workflow(spec))
        commands = [str(step.get("run", "")) for step in steps]
        # Each approval is located by its unique step id, then checked by command.
        identifiers = [str(step.get("id", "")) for step in steps]
        rows = [step for step in make.workflow if "ci" in step.contexts]
        positions = [identifiers.index(f"approval-{row.identity}") for row in rows]
        tm.that(positions, eq=sorted(positions))
        for position, row in zip(positions, rows, strict=True):
            tm.that(
                commands[position],
                eq=row.make_command,
            )
        tm.fail("qualification-check" in identifiers)
        tm.fail(any(c.Infra.VERB_CHECK_FULL in command for command in commands))
        tm.fail(any("CHECK_PHASE=complete" in command for command in commands))
        local = f"{make.ci.variable}={make.ci.local_value} make"
        tm.fail(any(local in command for command in commands))
        tm.fail(any("make pre-commit" in command for command in commands))

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_pre_commit_runs_setup_then_check_then_tests() -> None:
        """The commit hook provisions, checks and tests the index tree (ADR-038 d7)."""
        make = config.Infra.codegen.make
        tm.that(
            tuple(step.verb for step in make.workflow if "pre_commit" in step.contexts),
            eq=(c.Infra.VERB_SETUP, c.Infra.VERB_CHECK, c.Infra.VERB_TEST),
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_workspace_check_passes_the_commit_token_to_the_recipe(
        tmp_path: Path,
    ) -> None:
        """The Make-only hook context reaches the native checker process."""
        root, _ = u.Tests.render_make_environment(
            tmp_path, c.Infra.MakeProfile.STANDALONE
        )
        ci = config.Infra.codegen.make.ci
        rendered = (root / "Makefile").read_text(encoding="utf-8")
        recipe = rendered.split("\n_builtin_check_all:", 1)[1].splitlines()[1]
        tm.that(
            recipe,
            has=(
                f"$(if $(filter {ci.pre_commit_value},$({ci.variable})),"
                f"{ci.variable}={ci.pre_commit_value} )"
            ),
        )
        # The commit hook and CI validate the invoked repository itself only;
        # a local run keeps the global workspace admission (operator 2026-11-15).
        tm.that(
            recipe,
            has=(
                f"$(if $(filter {ci.value} {ci.pre_commit_value},"
                f"$({ci.variable})), --scope self)"
            ),
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_lints_recipe_runs_exactly_the_declared_gates(tmp_path: Path) -> None:
        """The fast lints recipe submits the declared gates in one invocation."""
        root, _ = u.Tests.render_make_environment(
            tmp_path, c.Infra.MakeProfile.STANDALONE
        )
        rendered = (root / "Makefile").read_text(encoding="utf-8")
        recipe = rendered.split("\n_builtin-lints:", 1)[1].splitlines()[1]
        declared = config.Infra.codegen.make.lints_gates
        tm.that(recipe.count("--gates "), eq=1)
        tm.that(recipe.split("--gates ")[1].split(","), eq=list(declared))

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_pre_commit_workflow_without_setup_is_refused() -> None:
        """A commit hook that skips setup is refused by the declared model."""
        base = config.Infra.codegen.make.model_dump(
            mode="json", exclude_computed_fields=True
        )
        rows = u.Tests.json_rows(base, "workflow")
        base["workflow"] = [
            {
                **row,
                "contexts": (
                    [
                        context
                        for context in u.Tests.json_strings(row["contexts"])
                        if context != "pre_commit"
                    ]
                    if row["verb"] == c.Infra.VERB_SETUP
                    else row["contexts"]
                ),
            }
            for row in rows
        ]
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            e.PydanticValidationError, match="pre-commit hook requires"
        ):
            u.Cli.config_decode(base, m.Infra.MakeSpec)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "verb",
        sorted({
            step.verb
            for step in config.Infra.codegen.make.workflow
            if "ci" in step.contexts
        }),
    )
    def test_ci_workflow_requires_its_provisioning_and_test_boundaries(
        verb: str,
    ) -> None:
        """Removing any declared CI approval verb from CI is refused."""
        payload = config.Infra.codegen.make.model_dump(
            mode="json", exclude_computed_fields=True
        )
        payload["workflow"] = [
            {
                **row,
                "contexts": (
                    [
                        context
                        for context in u.Tests.json_strings(row["contexts"])
                        if context != "ci"
                    ]
                    if row["verb"] == verb
                    else row["contexts"]
                ),
            }
            for row in u.Tests.json_rows(payload, "workflow")
        ]
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            e.PydanticValidationError, match="CI requires setup"
        ):
            u.Cli.config_decode(payload, m.Infra.MakeSpec)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("first", "second"), [("setup", "check")]
    )
    def test_ci_workflow_rejects_reordered_milestones(first: str, second: str) -> None:
        """Provisioning precedes the approval milestones."""
        payload = config.Infra.codegen.make.model_dump(
            mode="json", exclude_computed_fields=True
        )
        rows = u.Tests.json_rows(payload, "workflow")
        positions = [
            next(i for i, row in enumerate(rows) if row["verb"] == verb)
            for verb in (first, second)
        ]
        rows[positions[0]], rows[positions[1]] = rows[positions[1]], rows[positions[0]]
        payload["workflow"] = [*rows]
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            e.PydanticValidationError, match="CI requires setup"
        ):
            u.Cli.config_decode(payload, m.Infra.MakeSpec)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "profile", tuple(c.Infra.MakeProfile)
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "before", ["check", "tests"]
    )
    def test_ci_workflow_renders_additional_admissible_phases(
        profile: c.Infra.MakeProfile,
        before: str,
    ) -> None:
        """The public renderer consumes arbitrary valid phases from the typed owner."""
        make = config.Infra.codegen.make
        payload = make.model_dump(mode="json", exclude_computed_fields=True)
        phase = m.Infra.MakeVerbSpec(
            name="fixture-ci-phase",
            description="Additional configured CI phase",
        )
        payload["verbs"] = [
            *u.Tests.json_rows(payload, "verbs"),
            phase.model_dump(mode="json"),
        ]
        rows = u.Tests.json_rows(payload, "workflow")
        rows.insert(
            next(i for i, row in enumerate(rows) if row["verb"] == before),
            m.Infra.MakeWorkflowStepSpec(
                identity=phase.name,
                verb=phase.name,
                contexts=("local", "ci"),
            ).model_dump(mode="json", exclude_computed_fields=True),
        )
        payload["workflow"] = [*rows]
        active = u.Cli.config_decode(payload, m.Infra.MakeSpec)
        spec = u.Tests.Ci.workflow_spec(
            dist="workflow-consumer",
            make_profile=profile,
            repository_branch="integration/workflow-consumer",
            ci_trigger_branches=(),
        ).model_copy(update={"make": active})
        steps = u.Tests.Ci.ci_job_steps(u.Tests.render_ci_workflow(spec))
        tm.that(
            tuple(
                step["run"]
                for step in steps
                if str(step.get("id", "")).startswith("approval-")
            ),
            eq=tuple(
                step.make_command for step in active.workflow if "ci" in step.contexts
            ),
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "verb", [c.Infra.VERB_CHECK, c.Infra.VERB_CHECK_FULL]
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("declared", [False, True])
    def test_ci_workflow_requires_all_profile_verbs(
        verb: str,
        *,
        declared: bool,
    ) -> None:
        """A declared workflow operation must be callable by every consumer."""
        payload = config.Infra.codegen.make.model_dump(
            mode="json", exclude_computed_fields=True
        )
        every_profile = [*(profile.value for profile in tuple(c.Infra.MakeProfile))]
        payload["verbs"] = [
            {**row, "profiles": [*every_profile][:-1]} if row["name"] == verb else row
            for row in u.Tests.json_rows(payload, "verbs")
            if declared or row["name"] != verb
        ]
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            e.PydanticValidationError,
            match=(
                "available in every profile"
                if declared
                else "make workflow verbs are not declared public verbs"
            ),
        ):
            u.Cli.config_decode(payload, m.Infra.MakeSpec)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("declared", [False, True])
    def test_lifecycle_requires_all_profile_verbs(*, declared: bool) -> None:
        """Lifecycle commands reject absent or profile-incomplete public handlers."""
        payload = config.Infra.codegen.make.model_dump(
            mode="json", exclude_computed_fields=True
        )
        operation = m.Infra.MakeVerbSpec(
            name="fixture-lifecycle",
            description="Additional lifecycle operation",
            profiles=tuple(c.Infra.MakeProfile)[:-1],
        )
        if declared:
            payload["verbs"] = [
                *u.Tests.json_rows(payload, "verbs"),
                operation.model_dump(mode="json"),
            ]
        payload["lifecycle_steps"] = [
            *u.Tests.json_rows(payload, "lifecycle_steps"),
            m.Infra.MakeLifecycleStepSpec(
                verb=operation.name,
                contexts=("local",),
            ).model_dump(mode="json", exclude_computed_fields=True),
        ]
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            e.PydanticValidationError,
            match=(
                "available in every profile"
                if declared
                else "make lifecycle verbs are not declared public verbs"
            ),
        ):
            u.Cli.config_decode(payload, m.Infra.MakeSpec)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_tests_workflow_step_must_require_check() -> None:
        """Initial tests require the primary phase, not complete check acceptance."""
        payload = config.Infra.codegen.make.model_dump(
            mode="json", exclude_computed_fields=True
        )
        payload["workflow"] = [
            {**row, "requires": list[t.JsonValue]()}
            if row["verb"] == c.Infra.VERB_TEST
            else row
            for row in u.Tests.json_rows(payload, "workflow")
        ]
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            e.PydanticValidationError, match="tests require fresh global primary"
        ):
            u.Cli.config_decode(payload, m.Infra.MakeSpec)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "profile", tuple(c.Infra.MakeProfile)
    )
    def test_ci_step_runs_only_after_its_required_steps(
        profile: c.Infra.MakeProfile,
    ) -> None:
        """Each CI approval step runs only after its required steps succeeded.

        CI fails fast (operator order 2026-12-13): an approval step's only
        condition is the job's code-change detection, which names no outcome
        function, so it still runs only when every earlier step succeeded, and
        every required step renders before it. The fleet CI
        runs setup and the primary check, neither of which requires another
        step, so a configured CI phase that depends on the primary check
        supplies the dependency the renderer must honour.
        """
        payload = config.Infra.codegen.make.model_dump(
            mode="json", exclude_computed_fields=True
        )
        phase = m.Infra.MakeVerbSpec(
            name="fixture-ci-phase",
            description="Additional configured CI phase",
        )
        payload["verbs"] = [
            *u.Tests.json_rows(payload, "verbs"),
            phase.model_dump(mode="json"),
        ]
        rows = u.Tests.json_rows(payload, "workflow")
        primary = next(
            row
            for row in rows
            if row["verb"] == c.Infra.VERB_CHECK
            and "ci" in u.Tests.json_strings(row["contexts"])
        )
        rows.insert(
            rows.index(primary) + 1,
            u.Cli.config_decode(
                {
                    "identity": phase.name,
                    "verb": phase.name,
                    "contexts": ["local", "ci"],
                    "requires": [{"step": primary["identity"], "contexts": ["ci"]}],
                },
                m.Infra.MakeWorkflowStepSpec,
            ).model_dump(mode="json", exclude_computed_fields=True),
        )
        payload["workflow"] = rows
        make = u.Cli.config_decode(payload, m.Infra.MakeSpec)
        spec = u.Tests.Ci.workflow_spec(
            dist="workflow-consumer",
            make_profile=profile,
            repository_branch="integration/workflow-consumer",
            ci_trigger_branches=(),
        ).model_copy(update={"make": make})
        rendered = u.Tests.Ci.ci_job_steps(u.Tests.render_ci_workflow(spec))
        order = [str(step.get("id", "")) for step in rendered]
        conditions = {
            str(step.get("id", "")): str(step.get("if", "")) for step in rendered
        }
        required = [row for row in make.workflow if "ci" in row.contexts]
        tm.that([row for row in required if row.requires], empty=False)
        for row in required:
            tm.that(
                conditions[f"approval-{row.identity}"],
                eq="steps.changes.outputs.code == 'true'",
            )
            tm.that(order.index("changes"), lt=order.index(f"approval-{row.identity}"))
            for prerequisite in row.requires:
                if "ci" in prerequisite.contexts:
                    tm.that(
                        order.index(f"approval-{prerequisite.step}"),
                        lt=order.index(f"approval-{row.identity}"),
                    )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "context", ["ci", "local", "all"]
    )
    def test_make_check_keeps_a_missing_runtime_fatal(
        tmp_path: Path,
        context: str,
    ) -> None:
        """A missing runtime fails at activation before any check gate executes."""
        root, _ = u.Tests.render_make_environment(
            tmp_path,
            c.Infra.MakeProfile.STANDALONE,
        )
        venv.create(u.Infra.runtime_environment_dir(root))
        policy = config.Infra.codegen.make
        environment: Mapping[str, str]
        if context == "ci":
            environment = {policy.ci.variable: policy.ci.value}
        elif context == "local":
            environment = {policy.ci.variable: policy.ci.local_value}
        else:
            environment = {}
        process = tm.ok(
            u.Cli.run(
                [c.Infra.MAKE, "--no-print-directory", "check"],
                m.Cli.RunRequest(
                    check=False,
                    cwd=root,
                    env=environment,
                    remove_env_keys=(
                        *c.Tests.MAKE_ISOLATION_ENV_KEYS,
                        *((policy.ci.variable,) if context == "all" else ()),
                    ),
                ),
            ),
        )

        tm.that(process.outcome.raw_return_code, ne=0)
        # Only the verb banner precedes activation; no gate reports a result.
        tm.that(
            process.stdout,
            eq=(
                f"==> check | project={root} | "
                f"profile={c.Infra.MakeProfile.STANDALONE}\n"
            ),
        )
        # The interpreter guard admits the physical interpreter; the engine's
        # own import is the first effect and fails before any gate runs.
        tm.that(
            process.stderr,
            has="No module named flext_infra",
        )
        tm.that(
            process.stderr,
            lacks="no active check gates remain in the selected context",
        )
