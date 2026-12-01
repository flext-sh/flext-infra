"""Verify ci.yml normalizes runner checkout modes before any gate runs.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from flext_infra import config
from tests import c, tm, u
from tests.unit.codegen.test_ci_integration_branch_triggers import (
    TestsFlextInfraCiIntegrationBranchTriggers,
)


class TestsFlextInfraCiCheckoutModeNormalization:
    """Runner umask 002 checks out 0664; canonical Mise artifacts demand 0o644."""

    @staticmethod
    def test_ci_job_normalizes_checkout_modes_before_gates() -> None:
        """Test ci job normalizes checkout modes before gates."""
        steps = u.CodegenTestSupport.Ci.ci_job_steps(
            TestsFlextInfraCiIntegrationBranchTriggers.render_ci(
                repository_branch="0.12.0-dev",
            ),
        )
        commands: list[str] = []
        for step in steps:
            script = step.get("run")
            if isinstance(script, str):
                commands.extend(line.strip() for line in script.splitlines())
        normalize_at = commands.index("chmod -R go-w .")
        make = config.Infra.codegen.make
        # Every CI-context verb runs as its own blocking step, after the
        # checkout modes are normalized; CI never generates.
        ci_verbs = [step.verb for step in make.workflow if "ci" in step.contexts]
        tm.that(ci_verbs, empty=False)
        tm.that(tuple(ci_verbs), eq=make.approval_verbs)
        approval_at = [
            commands.index(f"{make.ci.variable}={make.ci.value} {step.make_command}")
            for step in make.workflow
            if "ci" in step.contexts
        ]
        tm.ok(normalize_at < min(approval_at))

    @staticmethod
    def test_maintenance_checkout_retains_published_refs() -> None:
        """Native generation needs published refs without changing the admitted SHA."""
        spec, rendered = TestsFlextInfraCiIntegrationBranchTriggers._render_workflow(
            dist="flext-infra",
            make_profile=c.Infra.MakeProfile.STANDALONE,
            repository_branch="integration/native-maintenance",
            ci_trigger_branches=(),
        )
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
