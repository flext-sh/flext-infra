"""Verify the generated release workflow publishes on a pushed version tag.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from flext_infra import FlextInfraTestRunner
from tests import c, t, tm, u
from tests.unit.codegen.test_release_checkout_credentials import (
    TestsFlextInfraReleaseCheckoutCredentials,
)

pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraReleaseTagTrigger:
    """Integration pushes only version; a version tag push publishes."""

    @staticmethod
    def job(name: str) -> t.JsonMapping:
        """Return one rendered release job.

        Returns:
            The resulting ``t.JsonMapping``.

        """
        jobs = u.Cli.JSON_MAPPING_ADAPTER.validate_python(
            TestsFlextInfraReleaseCheckoutCredentials.render_release()["jobs"]
        )
        return u.Cli.JSON_MAPPING_ADAPTER.validate_python(jobs[name])

    @staticmethod
    def test_triggers_cover_integration_branch_tags_and_dispatch() -> None:
        """The branch versions, the prefixed tag publishes, dispatch retries."""
        triggers = u.Cli.JSON_MAPPING_ADAPTER.validate_python(
            TestsFlextInfraReleaseCheckoutCredentials.render_release()[
                c.ParserBooleanToken.ON
            ]
        )
        tm.that(
            triggers["push"],
            eq={
                "branches": ["develop"],
                "tags": [f"{c.Infra.TAG_FORMAT.format(version='')}*"],
            },
        )
        dispatch = u.Cli.JSON_MAPPING_ADAPTER.validate_python(
            triggers["workflow_dispatch"]
        )
        inputs = u.Cli.JSON_MAPPING_ADAPTER.validate_python(dispatch["inputs"])
        tm.that(set(inputs), eq={"tag"})

    def test_version_runs_only_for_a_branch(self) -> None:
        """A tag push never opens or updates the release pull request."""
        tm.that(str(self.job("version")["if"]), has="github.ref_type == 'branch'")

    def test_publish_consumes_an_existing_release_tag(self) -> None:
        """Only a release commit publishes, and no step writes the tag."""
        publish = self.job("publish")
        condition = " ".join(str(publish["if"]).split())
        tm.that(
            condition,
            has=[
                "github.ref_type == 'tag' || github.event_name == 'workflow_dispatch'",
                "needs.identity.outputs.release_commit == 'true'",
                "needs.identity.outputs.proven == 'true'",
            ],
        )
        commands = [
            str(u.Cli.JSON_MAPPING_ADAPTER.validate_python(step).get("run", ""))
            for step in u.json_list_adapter().validate_python(publish["steps"])
        ]
        tm.that("make release-tag" in commands, eq=False)
        tm.that(any("git push" in command for command in commands), eq=False)
