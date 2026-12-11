"""Verify generated release jobs retain the credential required by Git pushes.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from tests import c, m, t, tm, u


class TestsFlextInfraReleaseCheckoutCredentials:
    """Release jobs push branches and tags through the checkout credential."""

    release_template = (
        Path(__file__).resolve().parents[3]
        / "src/flext_infra/templates/project/base/.github/workflows/release.yml.j2"
    )

    @classmethod
    def render_release(cls, *, publish_index: bool = False) -> t.JsonMapping:
        """Provide ``render_release``.

        Returns:
            The resulting ``t.JsonMapping``.

        """
        repository_branch = "develop"
        spec = u.CodegenTestSupport.Ci.workflow_spec(
            dist="example-workspace",
            make_profile=c.Infra.MakeProfile.STANDALONE,
            repository_branch=repository_branch,
            ci_trigger_branches=u.CodegenTestSupport.Ci.ci_trigger_branches(
                repository_branch,
            ),
        ).model_copy(
            update={
                "publish_index": publish_index,
                "private_submodules": (
                    u.CodegenTestSupport.Ci.synthetic_private_submodules()
                ),
            },
        )
        rendered = tm.ok(u.Cli.template_render(cls.release_template, spec))
        return u.Cli.JSON_MAPPING_ADAPTER.validate_python(
            tm.ok(u.Cli.yaml_parse(rendered)),
        )

    @staticmethod
    def checkout_credentials(job: t.JsonValue) -> bool:
        """Provide ``checkout_credentials``.

        Returns:
            The resulting ``bool``.

        Raises:
            TypeError: If workflow job steps must be a sequence; or if
                persist-credentials must render as a YAML boolean.

        """
        mapping = u.Cli.JSON_MAPPING_ADAPTER.validate_python(job)
        steps = mapping["steps"]
        if not isinstance(steps, list):
            msg = "workflow job steps must be a sequence"
            raise TypeError(msg)
        checkout = u.Cli.JSON_MAPPING_ADAPTER.validate_python(steps[0])
        inputs = u.Cli.JSON_MAPPING_ADAPTER.validate_python(checkout["with"])
        value = inputs["persist-credentials"]
        if not isinstance(value, bool):
            msg = "persist-credentials must render as a YAML boolean"
            raise TypeError(msg)
        return value

    def test_release_push_jobs_persist_declared_checkout_token(self) -> None:
        """Test release push jobs persist declared checkout token."""
        document = self.render_release()
        jobs = u.Cli.JSON_MAPPING_ADAPTER.validate_python(document["jobs"])

        tm.fail(self.checkout_credentials(jobs["identity"]))
        tm.ok(self.checkout_credentials(jobs["version"]))
        tm.ok(self.checkout_credentials(jobs["publish"]))

    def test_automatic_release_admits_completed_integration_ci(self) -> None:
        """Only the exact successful integration push supplies automatic CI proof."""
        document = self.render_release()
        triggers = u.Cli.JSON_MAPPING_ADAPTER.validate_python(
            document[c.ParserBooleanToken.ON]
        )
        tm.that(set(triggers), eq={"workflow_run", "workflow_dispatch"})
        tm.that(
            triggers["workflow_run"],
            eq={
                "workflows": ["CI"],
                "types": ["completed"],
                "branches": ["develop"],
            },
        )
        jobs = u.Cli.JSON_MAPPING_ADAPTER.validate_python(document["jobs"])
        identity = u.Cli.JSON_MAPPING_ADAPTER.validate_python(jobs["identity"])
        tm.that(
            " ".join(str(identity["if"]).split()),
            eq=(
                "github.event_name == 'workflow_dispatch' || "
                "(github.event_name == 'workflow_run' && "
                "github.event.workflow_run.conclusion == 'success' && "
                "github.event.workflow_run.event == 'push' && "
                "github.event.workflow_run.head_repository.full_name "
                "== github.repository && "
                "github.event.workflow_run.head_branch == 'develop' && "
                "github.event.workflow_run.path == '.github/workflows/ci.yml' && "
                "github.event.workflow_run.head_sha != '')"
            ),
        )
        concurrency = u.Cli.JSON_MAPPING_ADAPTER.validate_python(
            document["concurrency"]
        )
        tm.that(concurrency["cancel-in-progress"], eq=False)
        tm.that(
            concurrency["group"],
            eq=(
                "release-${{ github.event.workflow_run.head_branch "
                "|| github.ref_name }}"
            ),
        )

    def test_release_effects_require_exact_candidate_ci(self) -> None:
        """Dispatch retains canonical CI for its immutable selected candidate."""
        jobs = u.Cli.JSON_MAPPING_ADAPTER.validate_python(self.render_release()["jobs"])
        candidate = u.Cli.JSON_MAPPING_ADAPTER.validate_python(jobs["candidate-ci"])
        tm.that(candidate["needs"], eq="identity")
        tm.that(candidate["if"], eq="github.event_name == 'workflow_dispatch'")
        tm.that(candidate["uses"], eq="./.github/workflows/ci.yml")
        tm.that(candidate["secrets"], eq="inherit")
        inputs = u.Cli.JSON_MAPPING_ADAPTER.validate_python(candidate["with"])
        tm.that(inputs["ref"], eq="${{ needs.identity.outputs.ref }}")
        admission = (
            "github.event_name == 'workflow_dispatch' || "
            "(github.event_name == 'workflow_run' && "
            "github.event.workflow_run.head_repository.full_name "
            "== github.repository && "
            "github.event.workflow_run.head_sha == needs.identity.outputs.ref)"
        )
        for name in ("version", "publish"):
            job = u.Cli.JSON_MAPPING_ADAPTER.validate_python(jobs[name])
            tm.that(job["needs"], eq=["identity", "candidate-ci"])
            steps = u.json_list_adapter().validate_python(job["steps"])
            checkout = u.Cli.JSON_MAPPING_ADAPTER.validate_python(steps[0])
            tm.that(" ".join(str(checkout["if"]).split()), eq=admission)
            checkout_inputs = u.Cli.JSON_MAPPING_ADAPTER.validate_python(
                checkout["with"]
            )
            tm.that(checkout_inputs["repository"], eq="${{ github.repository }}")
            tm.that(checkout_inputs["ref"], eq=inputs["ref"])
        publish = u.Cli.JSON_MAPPING_ADAPTER.validate_python(jobs["publish"])
        tm.that(
            publish["if"],
            eq=(
                "github.event_name == 'workflow_dispatch' && "
                "needs.identity.outputs.release_commit == 'true' && "
                "needs.candidate-ci.result == 'success'"
            ),
        )
        identity = u.Cli.JSON_MAPPING_ADAPTER.validate_python(jobs["identity"])
        steps = u.json_list_adapter().validate_python(identity["steps"])
        checkout = u.Cli.JSON_MAPPING_ADAPTER.validate_python(steps[0])
        checkout_inputs = u.Cli.JSON_MAPPING_ADAPTER.validate_python(checkout["with"])
        tm.that(
            checkout_inputs["ref"],
            eq=(
                "${{ github.event_name == 'workflow_dispatch' && inputs.tag != '' && "
                "format('refs/tags/{0}', inputs.tag) || "
                "github.event.workflow_run.head_sha || github.sha }}"
            ),
        )
        head = u.Cli.JSON_MAPPING_ADAPTER.validate_python(steps[1])
        tm.that(str(head["run"]), has='head="$(git rev-parse "HEAD^{commit}")"')

    def test_dispatch_selects_release_by_tag_and_version_otherwise(self) -> None:
        """The only dispatch input is the tag; no job carries a lane receipt."""
        document = self.render_release()
        triggers = u.Cli.JSON_MAPPING_ADAPTER.validate_python(
            document[c.ParserBooleanToken.ON]
        )
        dispatch = u.Cli.JSON_MAPPING_ADAPTER.validate_python(
            triggers["workflow_dispatch"]
        )
        inputs = u.Cli.JSON_MAPPING_ADAPTER.validate_python(dispatch["inputs"])
        tm.that(set(inputs), eq={"tag"})
        option = u.Cli.JSON_MAPPING_ADAPTER.validate_python(inputs["tag"])
        tm.that(option["required"], eq=False)
        tm.that(option["type"], eq="string")
        jobs = u.Cli.JSON_MAPPING_ADAPTER.validate_python(document["jobs"])
        version = u.Cli.JSON_MAPPING_ADAPTER.validate_python(jobs["version"])
        environment = u.Cli.JSON_MAPPING_ADAPTER.validate_python(version["env"])
        tm.that("LANE_CHECKPOINT_REF" in environment, eq=False)
        tm.that(
            " ".join(str(version["if"]).split()),
            eq=(
                "${{ !cancelled() && needs.identity.result == 'success' && "
                "needs.identity.outputs.release_commit == 'false' && "
                "((github.event_name == 'workflow_run' && "
                "needs.candidate-ci.result == 'skipped') || "
                "(github.event_name == 'workflow_dispatch' && "
                "needs.candidate-ci.result == 'success')) }}"
            ),
        )

    @c.Tests.MARK.parametrize(
        (c.HandlerType.EVENT, "tag", "expect"),
        [
            ("push", "", (True, False, True)),
            ("workflow_run", "", (True, False, True)),
            ("workflow_run", "", (True, True, True)),
            ("workflow_run", "", (False, False, False)),
            ("workflow_dispatch", "fixture-release", (True, True, True)),
            ("workflow_dispatch", "", (True, False, True)),
            ("workflow_dispatch", "$(touch injected)", (False, False, True)),
        ],
    )
    def test_dispatch_identity_preserves_native_candidate(
        self,
        tmp_path: Path,
        event: str,
        tag: str,
        *,
        expect: tuple[bool, bool, bool],
    ) -> None:
        """Native Git retains the candidate and rejects an unrelated upstream SHA."""
        succeeds, release, matching_head = expect
        jobs = u.Cli.JSON_MAPPING_ADAPTER.validate_python(self.render_release()["jobs"])
        identity = u.Cli.JSON_MAPPING_ADAPTER.validate_python(jobs["identity"])
        steps = u.json_list_adapter().validate_python(identity["steps"])
        classify = u.Cli.JSON_MAPPING_ADAPTER.validate_python(steps[1])
        tm.that("${{" in str(classify["run"]), eq=False)
        root = u.Tests.git_repository(tmp_path / "repo")
        u.Tests.git_run(root, "tag", "fixture-release")
        if event == "workflow_run" and release:
            u.Tests.git_run(
                root,
                "commit",
                "--allow-empty",
                "-m",
                c.Infra.RELEASE_COMMIT_SUBJECT.format(version="0.1.0"),
            )
        candidate = u.Tests.git_capture(root, "rev-parse", "HEAD").strip()
        index = (root / c.GIT_DIR_NAME / "index").read_bytes()
        output = tmp_path / "github-output"
        with u.Tests.env_vars_context({
            "EVENT_NAME": event,
            "RELEASE_TAG": tag,
            "CI_HEAD_SHA": candidate if matching_head else "0" * 40,
            "GITHUB_OUTPUT": str(output),
        }):
            process = tm.ok(
                u.Cli.run(
                    ["bash", "-eu", "-c", str(classify["run"])],
                    m.Cli.RunRequest(cwd=root, check=False),
                )
            )
        tm.that(u.Cli.process_succeeded(process.outcome), eq=succeeds)
        if succeeds:
            lines = output.read_text(encoding=c.DEFAULT_ENCODING).splitlines()
            tm.that(f"ref={candidate}" in lines, eq=True)
            tm.that(f"release_commit={str(release).lower()}" in lines, eq=True)
        elif event == "workflow_run":
            tm.fail(output.exists())
        tm.that(u.Tests.git_capture(root, "rev-parse", "HEAD").strip(), eq=candidate)
        tm.that((root / c.GIT_DIR_NAME / "index").read_bytes(), eq=index)
        tm.that((root / "injected").exists(), eq=False)

    def test_generated_version_head_gets_direct_ci_without_publication(self) -> None:
        """The token-created PR receives CI without becoming a publication path."""
        jobs = u.Cli.JSON_MAPPING_ADAPTER.validate_python(self.render_release()["jobs"])
        version_ci = u.Cli.JSON_MAPPING_ADAPTER.validate_python(jobs["version-ci"])
        tm.that(version_ci["needs"], eq=["identity", "version"])
        tm.that(
            " ".join(str(version_ci["if"]).split()),
            eq=(
                "${{ !cancelled() && needs.identity.result == 'success' && "
                "needs.version.result == 'success' && "
                "needs.version.outputs.ref != '' && "
                "needs.version.outputs.ref != needs.identity.outputs.ref }}"
            ),
        )
        tm.that(version_ci["uses"], eq="./.github/workflows/ci.yml")
        inputs = u.Cli.JSON_MAPPING_ADAPTER.validate_python(version_ci["with"])
        tm.that(inputs["ref"], eq="${{ needs.version.outputs.ref }}")
        tm.that("steps" not in version_ci)
        version = u.Cli.JSON_MAPPING_ADAPTER.validate_python(jobs["version"])
        outputs = u.Cli.JSON_MAPPING_ADAPTER.validate_python(version["outputs"])
        tm.that(outputs["ref"], eq="${{ steps.version.outputs.ref }}")

    def test_reusable_ci_checks_requested_commit_with_canonical_gates(self) -> None:
        """The called workflow validates the supplied SHA, not its event SHA."""
        spec = u.CodegenTestSupport.Ci.workflow_spec(
            dist="example-workspace",
            make_profile=c.Infra.MakeProfile.STANDALONE,
            repository_branch="candidate-line",
            ci_trigger_branches=u.CodegenTestSupport.Ci.ci_trigger_branches(
                "candidate-line",
            ),
        )
        rendered = tm.ok(
            u.Cli.template_render(self.release_template.with_name("ci.yml.j2"), spec),
        )
        document = u.Cli.JSON_MAPPING_ADAPTER.validate_python(
            tm.ok(u.Cli.yaml_parse(rendered)),
        )
        triggers = u.Cli.JSON_MAPPING_ADAPTER.validate_python(
            document[c.ParserBooleanToken.ON]
        )
        call = u.Cli.JSON_MAPPING_ADAPTER.validate_python(triggers["workflow_call"])
        inputs = u.Cli.JSON_MAPPING_ADAPTER.validate_python(call["inputs"])
        ref = u.Cli.JSON_MAPPING_ADAPTER.validate_python(inputs["ref"])
        tm.that(ref["type"], eq="string")
        tm.that(ref["default"], eq="")
        jobs = u.Cli.JSON_MAPPING_ADAPTER.validate_python(document["jobs"])
        ci = u.Cli.JSON_MAPPING_ADAPTER.validate_python(jobs["ci"])
        steps = u.json_list_adapter().validate_python(ci["steps"])
        checkout = u.Cli.JSON_MAPPING_ADAPTER.validate_python(steps[0])
        checkout_inputs = u.Cli.JSON_MAPPING_ADAPTER.validate_python(checkout["with"])
        tm.that(checkout_inputs["ref"], eq="${{ inputs.ref || github.sha }}")
        commands = [
            u.Cli.JSON_MAPPING_ADAPTER.validate_python(step).get("run")
            for step in steps
        ]
        for step in spec.make.workflow:
            if "ci" not in step.contexts:
                continue
            tm.that(step.make_command in commands)

    def test_version_admits_detached_candidate_without_moving_its_sha(
        self,
        tmp_path: Path,
    ) -> None:
        """The rendered admission enters the required branch at the validated SHA."""
        jobs = u.Cli.JSON_MAPPING_ADAPTER.validate_python(self.render_release()["jobs"])
        version = u.Cli.JSON_MAPPING_ADAPTER.validate_python(jobs["version"])
        steps = u.json_list_adapter().validate_python(version["steps"])
        admission = next(
            mapping
            for step in steps
            if (mapping := u.Cli.JSON_MAPPING_ADAPTER.validate_python(step)).get("name")
            == "Admit validated integration commit"
        )
        environment = u.Cli.JSON_MAPPING_ADAPTER.validate_python(admission["env"])
        branch = str(environment["INTEGRATION_BRANCH"])
        for command in (
            ["git", "init", "--initial-branch", branch],
            [
                "git",
                "-c",
                "user.name=Release test",
                "-c",
                "user.email=release@example.invalid",
                "commit",
                "--allow-empty",
                "-m",
                "candidate",
            ],
            ["git", "checkout", "--detach", "HEAD"],
        ):
            tm.ok(
                u.Cli.run(command, m.Cli.RunRequest(cwd=tmp_path)).map(
                    lambda _out: True
                )
            )
        candidate = tm.ok(
            u.Cli.run(["git", "rev-parse", "HEAD"], m.Cli.RunRequest(cwd=tmp_path)).map(
                lambda _out: _out.stdout.strip()
            )
        )
        tm.ok(
            u.Cli.run(
                [
                    "env",
                    f"INTEGRATION_BRANCH={branch}",
                    "bash",
                    "-eu",
                    "-c",
                    str(admission["run"]),
                ],
                m.Cli.RunRequest(cwd=tmp_path),
            ).map(lambda _out: True),
        )
        tm.that(
            tm.ok(
                u.Cli.run(
                    ["git", "branch", "--show-current"], m.Cli.RunRequest(cwd=tmp_path)
                ).map(lambda _out: _out.stdout.strip())
            ),
            eq=branch,
        )
        tm.that(
            tm.ok(
                u.Cli.run(
                    ["git", "rev-parse", "HEAD"], m.Cli.RunRequest(cwd=tmp_path)
                ).map(lambda _out: _out.stdout.strip())
            ),
            eq=candidate,
        )

    @c.Tests.MARK.parametrize("publish_index", [False, True])
    def test_index_policy_controls_publication_and_oidc(
        self,
        *,
        publish_index: bool,
    ) -> None:
        """Only explicitly permitted index publication requests an OIDC token."""
        document = self.render_release(publish_index=publish_index)
        jobs = u.Cli.JSON_MAPPING_ADAPTER.validate_python(document["jobs"])
        publish = u.Cli.JSON_MAPPING_ADAPTER.validate_python(jobs["publish"])
        permissions = u.Cli.JSON_MAPPING_ADAPTER.validate_python(publish["permissions"])
        tm.that("id-token" in permissions, eq=publish_index)
        steps = u.json_list_adapter().validate_python(publish["steps"])
        publication = u.Cli.JSON_MAPPING_ADAPTER.validate_python(steps[-1])
        verb = f"make release-{c.Infra.ReleasePhase.PUBLISH.value}"
        tm.that(
            publication["run"],
            eq=f"{verb} INDEX=Y" if publish_index else verb,
        )
