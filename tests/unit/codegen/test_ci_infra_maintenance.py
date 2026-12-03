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
