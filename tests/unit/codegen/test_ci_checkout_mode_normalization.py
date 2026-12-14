"""Verify ci.yml normalizes runner checkout modes before any gate runs.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import flext_infra
from flext_infra import config
from tests import c, tm, u


class TestsFlextInfraCiCheckoutModeNormalization:
    """Runner umask 002 checks out 0664; canonical Mise artifacts demand 0o644."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_ci_job_normalizes_checkout_modes_before_gates() -> None:
        """Test ci job normalizes checkout modes before gates."""
        spec = u.Tests.Ci.workflow_spec(
            dist="mcb",
            make_profile=c.Infra.MakeProfile.STANDALONE,
            repository_branch="0.12.0-dev",
            ci_trigger_branches=u.Tests.Ci.ci_trigger_branches("0.12.0-dev"),
        )
        steps = u.Tests.Ci.ci_job_steps(u.Tests.render_ci_workflow(spec))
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
            commands.index(step.make_command)
            for step in make.workflow
            if "ci" in step.contexts
        ]
        tm.ok(normalize_at < min(approval_at))
