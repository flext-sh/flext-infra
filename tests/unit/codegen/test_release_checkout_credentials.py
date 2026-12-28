"""Verify generated release jobs retain the credential required by Git pushes.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from tests import FlextInfraTestRunner, c, m, t, tm, u

pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraReleaseCheckoutCredentials:
    """Release jobs push branches and tags through the checkout credential."""

    release_template = (
        Path(__file__).resolve().parents[3]
        / "src/flext_infra/templates/project/base/.github/workflows/release.yml.j2"
    )

    @classmethod
    def render_release(
        cls, *, publish_index: bool = False, publish_on_tag_push: bool = True
    ) -> t.JsonMapping:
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
                "publish_on_tag_push": publish_on_tag_push,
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

    @FlextInfraTestRunner.nodes.mark.slow
    def test_release_push_jobs_persist_declared_checkout_token(self) -> None:
        """Test release push jobs persist declared checkout token."""
        document = self.render_release()
        jobs = u.Cli.JSON_MAPPING_ADAPTER.validate_python(document["jobs"])

        tm.fail(self.checkout_credentials(jobs["identity"]))
        tm.ok(self.checkout_credentials(jobs["version"]))
        tm.ok(self.checkout_credentials(jobs["publish"]))

    @FlextInfraTestRunner.nodes.mark.slow
    def test_integrating_push_starts_release_without_ci_trigger(self) -> None:
        """The integration push starts Release; CI itself runs only on PRs."""
        document = self.render_release()
        triggers = u.Cli.JSON_MAPPING_ADAPTER.validate_python(
            document[c.ParserBooleanToken.ON]
        )
        tm.that(set(triggers), eq={"push", "workflow_dispatch"})
        tm.that(triggers["push"], eq={"branches": ["develop"], "tags": ["v*"]})
        jobs = u.Cli.JSON_MAPPING_ADAPTER.validate_python(document["jobs"])
        identity = u.Cli.JSON_MAPPING_ADAPTER.validate_python(jobs["identity"])
        tm.that(
            " ".join(str(identity["if"]).split()),
            eq=(
                "github.event_name == 'workflow_dispatch' || "
                "(github.event_name == 'push' && "
                "github.ref_type == 'branch' && "
                "github.ref_name == 'develop' && "
                "github.sha != '') || "
                "(github.event_name == 'push' && github.ref_type == 'tag')"
            ),
        )
        permissions = u.Cli.JSON_MAPPING_ADAPTER.validate_python(
            identity["permissions"]
        )
        tm.that(permissions, eq={"actions": "read", "contents": "read"})
        concurrency = u.Cli.JSON_MAPPING_ADAPTER.validate_python(
            document["concurrency"]
        )
        tm.that(concurrency["cancel-in-progress"], eq=False)
        tm.that(concurrency["group"], eq="release-${{ github.ref_name }}")

    def test_explicit_publication_does_not_trigger_from_a_tag_push(self) -> None:
        """A repository can require dispatch before publishing a tag."""
        document = self.render_release(publish_on_tag_push=False)
        triggers = u.Cli.JSON_MAPPING_ADAPTER.validate_python(
            document[c.ParserBooleanToken.ON]
        )
        tm.that(triggers["push"], eq={"branches": ["develop"]})
        tm.that(set(triggers), eq={"push", "workflow_dispatch"})
        jobs = u.Cli.JSON_MAPPING_ADAPTER.validate_python(document["jobs"])
        publish = u.Cli.JSON_MAPPING_ADAPTER.validate_python(jobs["publish"])
        tm.ok("github.event_name == 'workflow_dispatch' &&" in str(publish["if"]))
        tm.fail("github.ref_type == 'tag'" in str(publish["if"]))

    @FlextInfraTestRunner.nodes.mark.slow
    def test_release_effects_require_exact_candidate_ci(self) -> None:
        """Dispatch retains canonical CI for its immutable selected candidate."""
        jobs = u.Cli.JSON_MAPPING_ADAPTER.validate_python(self.render_release()["jobs"])
        candidate = u.Cli.JSON_MAPPING_ADAPTER.validate_python(jobs["candidate-ci"])
        tm.that(candidate["needs"], eq="identity")
        tm.that(
            " ".join(str(candidate["if"]).split()),
            eq=(
                "github.event_name == 'workflow_dispatch' || "
                "(github.event_name == 'push' && "
                "needs.identity.outputs.proven != 'true' && "
                "(github.ref_type == 'branch' || "
                "needs.identity.outputs.release_commit == 'true'))"
            ),
        )
        tm.that(candidate["uses"], eq="./.github/workflows/ci.yml")
        tm.that(candidate["secrets"], eq="inherit")
        inputs = u.Cli.JSON_MAPPING_ADAPTER.validate_python(candidate["with"])
        tm.that(inputs["ref"], eq="${{ needs.identity.outputs.ref }}")
        admission = (
            "github.event_name == 'workflow_dispatch' || "
            "(github.event_name == 'push' && "
            "github.sha == needs.identity.outputs.ref)"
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
            " ".join(str(publish["if"]).split()),
            eq=(
                "${{ !cancelled() && needs.identity.result == 'success' && "
                "(github.ref_type == 'tag' || "
                "github.event_name == 'workflow_dispatch') && "
                "needs.identity.outputs.release_commit == 'true' && "
                "(needs.candidate-ci.result == 'success' || "
                "(github.event_name == 'push' && "
                "needs.identity.outputs.proven == 'true' && "
                "needs.candidate-ci.result == 'skipped')) }}"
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
                "format('refs/tags/{0}', inputs.tag) || github.sha }}"
            ),
        )
        head = u.Cli.JSON_MAPPING_ADAPTER.validate_python(steps[1])
        tm.that(str(head["run"]), has='head="$(git rev-parse "HEAD^{commit}")"')

    @FlextInfraTestRunner.nodes.mark.slow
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
                "github.ref_type == 'branch' && "
                "needs.identity.outputs.release_commit == 'false' && "
                "(needs.candidate-ci.result == 'success' || "
                "(github.event_name == 'push' && "
                "needs.identity.outputs.proven == 'true' && "
                "needs.candidate-ci.result == 'skipped')) }}"
            ),
        )

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        (c.HandlerType.EVENT, "tag", "expect"),
        [
            ("push", "", (True, False, True)),
            ("push", "", (True, True, True)),
            ("push", "", (False, False, False)),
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
        if event == "push" and release:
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
            "PUSH_SHA": candidate if matching_head else "0" * 40,
            "GITHUB_OUTPUT": str(output),
        }):
            process = tm.ok(
                u.Cli.run(
                    ["bash", "-eu", "-c", str(classify["run"])],
                    m.Cli.RunRequest(check=False, cwd=root),
                )
            )
        tm.that(u.Cli.process_succeeded(process.outcome), eq=succeeds)
        if succeeds:
            lines = output.read_text(encoding=c.DEFAULT_ENCODING).splitlines()
            tm.that(f"ref={candidate}" in lines, eq=True)
            tm.that(f"release_commit={str(release).lower()}" in lines, eq=True)
        elif event == "push":
            tm.fail(output.exists())
        tm.that(u.Tests.git_capture(root, "rev-parse", "HEAD").strip(), eq=candidate)
        tm.that((root / c.GIT_DIR_NAME / "index").read_bytes(), eq=index)
        tm.that((root / "injected").exists(), eq=False)

    def identity_step(self, name: str) -> t.JsonMapping:
        """Return the named step of the rendered identity job.

        Returns:
            The resulting ``t.JsonMapping``.

        """
        jobs = u.Cli.JSON_MAPPING_ADAPTER.validate_python(self.render_release()["jobs"])
        identity = u.Cli.JSON_MAPPING_ADAPTER.validate_python(jobs["identity"])
        steps = u.json_list_adapter().validate_python(identity["steps"])
        return next(
            mapping
            for step in steps
            if (mapping := u.Cli.JSON_MAPPING_ADAPTER.validate_python(step)).get("name")
            == name
        )

    @FlextInfraTestRunner.nodes.mark.slow
    def test_ci_evidence_reads_the_validated_merge_commit_of_each_run(self) -> None:
        """Evidence comes from the CI workflow runs of the pushed commit and parents."""
        collect = self.identity_step("Collect CI evidence")
        tm.that(collect["if"], eq="github.event_name == 'push'")
        environment = u.Cli.JSON_MAPPING_ADAPTER.validate_python(collect["env"])
        tm.that(environment["GH_TOKEN"], eq="${{ github.token }}")
        tm.that(
            f"{c.Infra.GITHUB_WORKFLOWS_RELATIVE_PATH}/{environment['CI_WORKFLOW']}",
            eq=f"{c.Infra.GITHUB_WORKFLOWS_RELATIVE_PATH}/ci.yml",
        )
        script = str(collect["run"])
        tm.that("${{" in script, eq=False)
        tm.that(
            script,
            has=[
                "git rev-parse HEAD HEAD^@",
                "actions/workflows/${CI_WORKFLOW}/runs?head_sha=${candidate}",
                '(.display_title | split(" ") | last)',
                "git/commits/${tested}",
            ],
        )
        # The CI title ends with the commit it validated, so the evidence names
        # refs/pull/N/merge for a pull_request run.
        spec = u.CodegenTestSupport.Ci.workflow_spec(
            dist="example-workspace",
            make_profile=c.Infra.MakeProfile.STANDALONE,
            repository_branch="develop",
            ci_trigger_branches=u.CodegenTestSupport.Ci.ci_trigger_branches(
                "develop",
            ),
        )
        ci = u.Cli.JSON_MAPPING_ADAPTER.validate_python(
            tm.ok(
                u.Cli.yaml_parse(
                    tm.ok(
                        u.Cli.template_render(
                            self.release_template.with_name("ci.yml.j2"), spec
                        )
                    )
                )
            ),
        )
        tm.that(
            ci["run-name"],
            eq="CI ${{ github.event_name }} ${{ inputs.ref || github.sha }}",
        )

    def admit_proof(self, root: Path, evidence: str) -> tuple[str, ...]:
        """Run the rendered proof admission over ``evidence`` inside ``root``.

        Returns:
            The ``GITHUB_OUTPUT`` lines the step wrote.

        """
        admit = self.identity_step("Admit CI proof")
        tm.that(admit["if"], eq="github.event_name == 'push'")
        script = str(admit["run"])
        tm.that("${{" in script, eq=False)
        evidence_file = root.parent / "evidence.tsv"
        evidence_file.write_text(evidence, encoding=c.DEFAULT_ENCODING)
        output = root.parent / "github-output"
        with u.Tests.env_vars_context({
            "REPOSITORY": "owner/example",
            "EVIDENCE": str(evidence_file),
            "GITHUB_OUTPUT": str(output),
        }):
            process = tm.ok(
                u.Cli.run(
                    ["bash", "-eu", "-c", script],
                    m.Cli.RunRequest(check=False, cwd=root),
                )
            )
        tm.ok(u.Cli.process_succeeded(process.outcome))
        return tuple(output.read_text(encoding=c.DEFAULT_ENCODING).splitlines())

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "case",
        [
            ("pull_request", "success", "owner/example", "full", True, True),
            ("push", "success", "owner/example", "full", True, True),
            ("pull_request", "success", "owner/example", "full", False, False),
            ("pull_request", "success", "fork/example", "full", True, False),
            ("pull_request", "failure", "owner/example", "full", True, False),
            ("pull_request", "cancelled", "owner/example", "full", True, False),
            ("pull_request", "success", "owner/example", "empty", True, False),
            ("pull_request", "success", "owner/example", "abbreviated", True, False),
            ("schedule", "success", "owner/example", "full", True, False),
        ],
    )
    def test_release_reuses_only_same_tree_successful_ci(
        self,
        tmp_path: Path,
        case: tuple[str, str, str, str, bool, bool],
    ) -> None:
        """Only a same-repository green run of this exact tree avoids the gates.

        Each case is (event, conclusion, repository, tested SHA form, whether
        the validated tree equals HEAD^{tree}, expected admission).
        """
        event, conclusion, repository, tested, same_tree, proven = case
        root = u.Tests.git_repository(tmp_path / "repo")
        diverged_tree = u.Tests.git_capture(root, "rev-parse", "HEAD^{tree}").strip()
        (root / "integrated.txt").write_text(
            "integrated\n", encoding=c.DEFAULT_ENCODING
        )
        u.Tests.git_run(root, "add", "integrated.txt")
        u.Tests.git_run(root, "commit", "-m", "integrate")
        head = u.Tests.git_capture(root, "rev-parse", "HEAD").strip()
        row = (
            "4242",
            event,
            conclusion,
            repository,
            {"full": head, "empty": "", "abbreviated": head[:12]}[tested],
            u.Tests.git_capture(root, "rev-parse", "HEAD^{tree}").strip()
            if same_tree
            else diverged_tree,
        )
        lines = self.admit_proof(root, "\t".join(row) + "\n")
        tm.that(f"proven={str(proven).lower()}" in lines, eq=True)
        tm.that(f"proof_run={'4242' if proven else ''}" in lines, eq=True)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_unreadable_ci_evidence_runs_the_gates(self, tmp_path: Path) -> None:
        """No evidence row admits nothing: the canonical gates must run."""
        lines = self.admit_proof(u.Tests.git_repository(tmp_path / "repo"), "")
        tm.that("proven=false" in lines, eq=True)
        jobs = u.Cli.JSON_MAPPING_ADAPTER.validate_python(self.render_release()["jobs"])
        candidate = u.Cli.JSON_MAPPING_ADAPTER.validate_python(jobs["candidate-ci"])
        tm.that(candidate["uses"], eq="./.github/workflows/ci.yml")
        tm.that(str(candidate["if"]), has="needs.identity.outputs.proven != 'true'")

    @FlextInfraTestRunner.nodes.mark.slow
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
        tm.that("uses" in version_ci, eq=False)
        permissions = u.Cli.JSON_MAPPING_ADAPTER.validate_python(
            version_ci["permissions"]
        )
        tm.that(permissions, eq={"actions": "write", "contents": "read"})
        environment = u.Cli.JSON_MAPPING_ADAPTER.validate_python(version_ci["env"])
        tm.that(environment["RELEASE_REF"], eq="${{ needs.version.outputs.ref }}")
        tm.that(environment["RELEASE_BRANCH"], eq="${{ needs.version.outputs.branch }}")
        tm.that(environment["WORKFLOW"], eq="${{ matrix.workflow }}")
        strategy = u.json_mapping_adapter().validate_python(version_ci["strategy"])
        matrix = u.json_mapping_adapter().validate_python(strategy["matrix"])
        tm.that(matrix["workflow"], eq=["ci.yml", "release-plan.yml"])
        tm.that(strategy["fail-fast"], eq=False)
        steps = u.json_list_adapter().validate_python(version_ci["steps"])
        dispatch = u.Cli.JSON_MAPPING_ADAPTER.validate_python(steps[0])
        tm.that(
            str(dispatch["run"]),
            has=[
                'test "${head}" = "${RELEASE_REF}"',
                (
                    'gh workflow run "${WORKFLOW}" --repo "${REPOSITORY}" '
                    '--ref "${RELEASE_BRANCH}" -f expected_sha="${RELEASE_REF}"'
                ),
            ],
        )
        version = u.Cli.JSON_MAPPING_ADAPTER.validate_python(jobs["version"])
        outputs = u.Cli.JSON_MAPPING_ADAPTER.validate_python(version["outputs"])
        tm.that(outputs["ref"], eq="${{ steps.version.outputs.ref }}")
        tm.that(outputs["branch"], eq="${{ steps.version.outputs.branch }}")

    @FlextInfraTestRunner.nodes.mark.slow
    def test_release_plan_dispatch_checks_the_head_and_reads_the_title(self) -> None:
        """Release dispatch supplies only the expected commit, never a title."""
        spec = u.Tests.Ci.workflow_spec(
            dist="example-workspace",
            make_profile=c.Infra.MakeProfile.STANDALONE,
            repository_branch="candidate-line",
            ci_trigger_branches=("candidate-line",),
        )
        template = self.release_template.with_name("release-plan.yml.j2")
        rendered = tm.ok(u.Cli.template_render(template, spec))
        document = tm.ok(u.Cli.yaml_parse(rendered))
        mapping = u.json_mapping_adapter()
        events = mapping.validate_python(document[c.ParserBooleanToken.ON])
        dispatch = mapping.validate_python(events["workflow_dispatch"])
        inputs = mapping.validate_python(dispatch["inputs"])
        tm.that(set(inputs), eq={"expected_sha"})
        tm.that(mapping.validate_python(inputs["expected_sha"])["required"], eq=True)
        jobs = mapping.validate_python(document["jobs"])
        plan = mapping.validate_python(jobs["release-plan"])
        tm.that(plan["permissions"], eq={"contents": "read", "pull-requests": "read"})
        steps = u.json_list_adapter().validate_python(plan["steps"])
        verify = mapping.validate_python(steps[0])
        tm.that(verify["run"], eq='test "$EXPECTED_SHA" = "$GITHUB_SHA"')
        guard = mapping.validate_python(steps[-1])
        tm.that(guard["run"], eq="make release-plan")
        tm.that(guard["env"], eq={"PR_TITLE": "${{ github.event.pull_request.title }}"})

    @FlextInfraTestRunner.nodes.mark.slow
    def test_reusable_ci_checks_requested_commit_with_canonical_gates(self) -> None:
        """The called workflow validates the supplied SHA, not its event SHA."""
        spec = u.Tests.Ci.workflow_spec(
            dist="example-workspace",
            make_profile=c.Infra.MakeProfile.STANDALONE,
            repository_branch="candidate-line",
            ci_trigger_branches=u.Tests.Ci.ci_trigger_branches(
                "candidate-line",
            ),
        )
        rendered = tm.ok(
            u.Cli.template_render(self.release_template.with_name("ci.yml.j2"), spec),
        )
        document = u.json_mapping_adapter().validate_python(
            tm.ok(u.Cli.yaml_parse(rendered)),
        )
        triggers = u.json_mapping_adapter().validate_python(
            document[c.ParserBooleanToken.ON]
        )
        call = u.json_mapping_adapter().validate_python(triggers["workflow_call"])
        inputs = u.json_mapping_adapter().validate_python(call["inputs"])
        ref = u.json_mapping_adapter().validate_python(inputs["ref"])
        tm.that(ref["type"], eq="string")
        tm.that(ref["default"], eq="")
        jobs = u.json_mapping_adapter().validate_python(document["jobs"])
        self._verify_release_proof(triggers, jobs)
        ci = u.json_mapping_adapter().validate_python(jobs["ci"])
        tm.that(ci["needs"], eq="candidate")
        tm.that(
            ci["if"],
            eq="${{ !cancelled() && needs.candidate.result != 'failure' "
            "&& needs.candidate.outputs.proven != 'true' "
            "&& github.event_name != 'issue_comment' "
            "&& (github.event_name != 'pull_request' "
            "|| github.event.pull_request.draft == false) }}",
        )
        steps = u.json_list_adapter().validate_python(ci["steps"])
        checkout = u.json_mapping_adapter().validate_python(steps[0])
        checkout_inputs = u.json_mapping_adapter().validate_python(checkout["with"])
        tm.that(checkout_inputs["ref"], eq="${{ inputs.ref || github.sha }}")
        commands = [
            u.json_mapping_adapter().validate_python(step).get("run") for step in steps
        ]
        for step in spec.make.workflow:
            if "ci" not in step.contexts:
                continue
            tm.that(step.make_command in commands)

    @staticmethod
    def _verify_release_proof(triggers: t.JsonMapping, jobs: t.JsonMapping) -> None:
        """Require the checked-out SHA and the gate result in the final check."""
        mapping = u.json_mapping_adapter()
        dispatch = mapping.validate_python(triggers["workflow_dispatch"])
        requested = u.json_mapping_adapter().validate_python(dispatch["inputs"])
        expected = u.json_mapping_adapter().validate_python(requested["expected_sha"])
        tm.that(expected["type"], eq="string")
        tm.that(expected["default"], eq="")
        candidate = u.json_mapping_adapter().validate_python(jobs["candidate"])
        outputs = u.json_mapping_adapter().validate_python(candidate["outputs"])
        tm.that(outputs["commit"], eq="${{ steps.checkout.outputs.commit }}")
        tm.that(
            str(candidate["if"]),
            has=[
                "workflow_dispatch",
                "pull_request",
                "draft == false",
                "inputs.ref == ''",
            ],
        )
        proof = u.json_mapping_adapter().validate_python(jobs["proof"])
        tm.that(proof["needs"], eq=["candidate", "ci"])
        tm.that(
            proof["if"],
            eq=str(candidate["if"]).replace("${{ ", "${{ always() && "),
        )
        proof_steps = u.json_list_adapter().validate_python(proof["steps"])
        verify = u.json_mapping_adapter().validate_python(proof_steps[0])
        env = u.json_mapping_adapter().validate_python(verify["env"])
        tm.that(
            " ".join(str(env["VALIDATED_SHA"]).split()),
            eq="${{ needs.candidate.result == 'success' && "
            "(inputs.expected_sha == '' || inputs.expected_sha == github.sha) && "
            "(needs.ci.result == 'success' || (github.event_name == 'pull_request' "
            "&& needs.ci.result == 'skipped' && "
            "needs.candidate.outputs.proven == 'true')) && "
            "needs.candidate.outputs.commit || '' }}",
        )
        tm.that(verify["run"], eq='test "$VALIDATED_SHA" = "$GITHUB_SHA"')

    @FlextInfraTestRunner.nodes.mark.slow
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
                u.Cli.run(command, m.Cli.RunRequest(cwd=tmp_path)).map(lambda _: True)
            )
        candidate = tm.ok(
            u.Cli.run(["git", "rev-parse", "HEAD"], m.Cli.RunRequest(cwd=tmp_path)).map(
                lambda output: output.stdout.strip()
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
            ).map(lambda _: True),
        )
        tm.that(
            tm.ok(
                u.Cli.run(
                    ["git", "branch", "--show-current"], m.Cli.RunRequest(cwd=tmp_path)
                ).map(lambda output: output.stdout.strip())
            ),
            eq=branch,
        )
        tm.that(
            tm.ok(
                u.Cli.run(
                    ["git", "rev-parse", "HEAD"], m.Cli.RunRequest(cwd=tmp_path)
                ).map(lambda output: output.stdout.strip())
            ),
            eq=candidate,
        )

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("publish_index", [False, True])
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


__all__: list[str] = ["TestsFlextInfraReleaseCheckoutCredentials"]
