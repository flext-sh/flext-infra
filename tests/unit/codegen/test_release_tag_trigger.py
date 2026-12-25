"""Verify the generated release workflow publishes on a pushed version tag.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping

from tests import FlextInfraTestRunner, c, m, t, tm, u
from tests.unit.codegen.test_release_checkout_credentials import (
    TestsFlextInfraReleaseCheckoutCredentials,
)

pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraReleaseTagTrigger:
    """Integration pushes only version; a version tag push publishes."""

    @staticmethod
    def render(
        update: Mapping[str, t.JsonValue | m.Infra.CiSuperprojectCheckoutSpec],
    ) -> t.JsonMapping:
        """Render the release workflow from the public spec with ``update``.

        Returns:
            The rendered workflow as a ``t.JsonMapping``.

        """
        spec = u.CodegenTestSupport.Ci.workflow_spec(
            dist="example-workspace",
            make_profile=c.Infra.MakeProfile.STANDALONE,
            repository_branch="develop",
            ci_trigger_branches=u.CodegenTestSupport.Ci.ci_trigger_branches(
                "develop",
            ),
        ).model_copy(update=dict(update))
        rendered = tm.ok(
            u.Cli.template_render(
                TestsFlextInfraReleaseCheckoutCredentials.release_template, spec
            )
        )
        return u.Cli.JSON_MAPPING_ADAPTER.validate_python(
            tm.ok(u.Cli.yaml_parse(rendered)),
        )

    @staticmethod
    def job(name: str, workflow: t.JsonMapping | None = None) -> t.JsonMapping:
        """Return one rendered release job.

        Returns:
            The resulting ``t.JsonMapping``.

        """
        source = (
            TestsFlextInfraReleaseCheckoutCredentials.render_release()
            if workflow is None
            else workflow
        )
        jobs = u.Cli.JSON_MAPPING_ADAPTER.validate_python(source["jobs"])
        return u.Cli.JSON_MAPPING_ADAPTER.validate_python(jobs[name])

    @staticmethod
    def steps(job: t.JsonMapping) -> list[t.JsonMapping]:
        """Return the job's steps as mappings.

        Returns:
            The job's steps.

        """
        return [
            u.Cli.JSON_MAPPING_ADAPTER.validate_python(step)
            for step in u.json_list_adapter().validate_python(job["steps"])
        ]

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
                (
                    "(github.event_name == 'push' && "
                    "needs.identity.outputs.proven == 'true' && "
                    "needs.candidate-ci.result == 'skipped')"
                ),
            ],
        )
        commands = [
            str(u.Cli.JSON_MAPPING_ADAPTER.validate_python(step).get("run", ""))
            for step in u.json_list_adapter().validate_python(publish["steps"])
        ]
        tm.that("make release-tag" in commands, eq=False)
        tm.that(any("git push" in command for command in commands), eq=False)

    def test_candidate_ci_skips_a_tag_that_is_not_a_release_commit(self) -> None:
        """A tag push runs the gates only for a release commit."""
        condition = " ".join(str(self.job("candidate-ci")["if"]).split())
        tm.that(
            condition,
            has=(
                "(github.event_name == 'push' && "
                "needs.identity.outputs.proven != 'true' && "
                "(github.ref_type == 'branch' || "
                "needs.identity.outputs.release_commit == 'true'))"
            ),
        )

    def test_release_commit_subject_comes_from_the_render_model(self) -> None:
        """The identity step classifies by the model's release subject prefix."""
        workflow = self.render({"release_commit_subject_prefix": "release: v"})
        classify = next(
            step
            for step in self.steps(self.job("identity", workflow))
            if step.get("name") == "Classify HEAD"
        )
        tm.that(str(classify["run"]), has='"release: v"*)')
        tm.that(
            str(classify["run"]),
            lacks=f'"{c.Infra.RELEASE_COMMIT_SUBJECT_PREFIX}"*)',
        )

    def test_attached_publish_fetches_its_tag_without_push_credential(self) -> None:
        """The member pin fetches the release tag; publish pushes nothing."""
        superproject = m.Infra.CiSuperprojectCheckoutSpec.model_validate({
            "repository": "example/example-superproject",
            "ref": "develop",
            "path": "apps/example-workspace",
            "submodules": ("apps/example-workspace",),
        })
        workflow = self.render({"superproject": superproject})
        publish = self.steps(self.job("publish", workflow))
        pin = next(
            step
            for step in publish
            if str(step.get("name", "")).startswith("Pin example-workspace")
        )
        environment = u.Cli.JSON_MAPPING_ADAPTER.validate_python(pin["env"])
        tm.that(
            environment["RELEASE_TAG"],
            eq=(
                "${{ github.event_name == 'workflow_dispatch' && inputs.tag"
                " || github.ref_name }}"
            ),
        )
        tm.that(
            str(pin["run"]),
            has=(
                'fetch --no-tags origin "refs/tags/${RELEASE_TAG}:'
                'refs/tags/${RELEASE_TAG}"'
            ),
        )
        authorize = "Authorize release pushes"
        names = [str(step.get("name", "")) for step in publish]
        tm.that(any(name.startswith(authorize) for name in names), eq=False)
        version = self.steps(self.job("version", workflow))
        version_pin = next(
            step
            for step in version
            if str(step.get("name", "")).startswith("Pin example-workspace")
        )
        version_env = u.Cli.JSON_MAPPING_ADAPTER.validate_python(version_pin["env"])
        tm.that("RELEASE_TAG" in version_env, eq=False)
        version_names = [str(step.get("name", "")) for step in version]
        tm.that(any(name.startswith(authorize) for name in version_names), eq=True)
