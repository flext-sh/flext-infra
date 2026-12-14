"""Verify the generated infra-maintenance jobs survive a consumer rerun.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import base64
import hashlib
import json
from pathlib import Path

import flext_infra
from flext_infra import config
from tests import c, m, t, tm, u


class TestsFlextInfraCiInfraMaintenance:
    """Keep the native-output artifact addressable from any run attempt."""

    ci_template = (
        Path(__file__).resolve().parents[3]
        / "src/flext_infra/templates/project/base/.github/workflows"
        / "infra-maintenance.yml.j2"
    )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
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
        document = tm.ok(u.Cli.yaml_parse(rendered))
        jobs = u.Cli.json_as_mapping(document["jobs"])
        maintenance = u.Cli.json_as_mapping(jobs["infra-maintenance"])
        steps = tuple(
            u.Cli.json_as_mapping(step)
            for step in u.Cli.json_as_sequence(maintenance["steps"])
        )
        upload = next(
            u.Cli.json_as_mapping(step["with"])
            for step in steps
            if u.Cli.json_as_mapping(step.get("with", {})).get("name")
            == "native-output"
        )
        tm.that(upload["include-hidden-files"], eq=True)
        tm.that(rendered, has="-n native-output -D native")
        tm.that(rendered, lacks="run_attempt")
        tm.that(rendered, lacks="RUN_ATTEMPT")

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("dist", "expected"),
        [
            ("flext-infra", True),
            ("ai-hub", True),
            ("agents-governance", True),
            ("flext-cli", False),
        ],
    )
    def test_maintenance_requires_the_declared_distribution_opt_in(
        self, dist: str, *, expected: bool
    ) -> None:
        """Only declared consumers enable maintenance through the typed render flag."""
        tm.that(
            config.Infra.codegen.ci_infra_maintenance,
            eq=("flext-infra", "ai-hub", "agents-governance"),
        )
        spec = u.CodegenTestSupport.Ci.workflow_spec(
            dist=dist,
            make_profile=c.Infra.MakeProfile.STANDALONE,
            repository_branch="develop",
            ci_trigger_branches=("develop",),
        )
        tm.that(spec.infra_maintenance, eq=expected)
        rendered = tm.ok(u.Cli.template_render(self.ci_template, spec))
        tm.that(bool(rendered.strip()), eq=expected)
        ci = tm.ok(u.Cli.template_render(self.ci_template.with_name("ci.yml.j2"), spec))
        document = tm.ok(u.Cli.yaml_parse(ci))
        tm.that("issue_comment" in u.Cli.json_as_mapping(document["on"]), eq=False)
        tm.that(
            "infra-maintenance" in u.Cli.json_as_mapping(document["jobs"]), eq=False
        )
        release = tm.ok(
            u.Cli.template_render(self.ci_template.with_name("release.yml.j2"), spec)
        )
        release_document = tm.ok(u.Cli.yaml_parse(release))
        release_jobs = u.Cli.json_as_mapping(release_document["jobs"])
        candidate = u.Cli.json_as_mapping(release_jobs["candidate-ci"])
        caller_permissions = u.Cli.json_as_mapping(candidate["permissions"])
        tm.that(caller_permissions["contents"], eq="read")
        tm.that("pull-requests" in caller_permissions, eq=False)
        levels = {"none": 0, "read": 1, "write": 2}
        for job in u.Cli.json_as_mapping(document["jobs"]).values():
            called = u.Cli.json_as_mapping(job)
            for capability, level in u.Cli.json_as_mapping(called["permissions"]).items():
                tm.that(
                    levels[str(caller_permissions.get(capability, "none"))],
                    gte=levels[str(level)],
                )
        if expected:
            maintenance = tm.ok(u.Cli.yaml_parse(rendered))
            jobs = u.Cli.json_as_mapping(maintenance["jobs"])
            preparation = u.Cli.json_as_mapping(jobs["prepare-maintenance-commit"])
            permissions = u.Cli.json_as_mapping(preparation["permissions"])
            tm.that(permissions["contents"], eq="write")
            tm.that(permissions["pull-requests"], eq="read")

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_generation_runs_after_setup_publishes_tool_paths(self) -> None:
        """Generation receives tool directories published by an earlier step."""
        spec = u.CodegenTestSupport.Ci.workflow_spec(
            dist="flext-infra",
            make_profile=c.Infra.MakeProfile.STANDALONE,
            repository_branch="0.12.0-dev",
            ci_trigger_branches=tuple(
                config.Infra.codegen.branch_policy.ci_trigger_branches
            ),
        )
        rendered = tm.ok(u.Cli.template_render(self.ci_template, spec))
        document = tm.ok(u.Cli.yaml_parse(rendered))
        jobs = u.Cli.json_as_mapping(document["jobs"])
        maintenance = u.Cli.json_as_mapping(jobs["infra-maintenance"])
        scripts = [
            str(u.Cli.json_as_mapping(step).get("run", ""))
            for step in u.Cli.json_as_sequence(maintenance["steps"])
        ]
        setup = next(
            index
            for index, script in enumerate(scripts)
            if "make setup" in script.splitlines()
        )
        generation = next(
            index
            for index, script in enumerate(scripts)
            if "codegen generate" in script
        )
        tm.that(
            setup < generation,
            eq=True,
            msg="GITHUB_PATH becomes available only in a later workflow step",
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_generation_and_upgrade_keep_distinct_effect_contracts(self) -> None:
        """An exact-head generation request never enters dependency resolution."""
        spec = u.CodegenTestSupport.Ci.workflow_spec(
            dist="flext-infra",
            make_profile=c.Infra.MakeProfile.STANDALONE,
            repository_branch="0.12.0-dev",
            ci_trigger_branches=tuple(
                config.Infra.codegen.branch_policy.ci_trigger_branches
            ),
        )
        rendered = tm.ok(u.Cli.template_render(self.ci_template, spec))
        document = tm.ok(u.Cli.yaml_parse(rendered))
        jobs = u.Cli.json_as_mapping(document["jobs"])
        maintenance = u.Cli.json_as_mapping(jobs["infra-maintenance"])
        triggers = u.Cli.json_as_mapping(document["on"])
        tm.that(tuple(triggers), eq=("issue_comment",))
        tm.that(
            u.Cli.json_as_mapping(triggers["issue_comment"])["types"], eq=["created"]
        )
        tm.that(str(maintenance["if"]), has="'/infra-maintain '")
        tm.that(str(maintenance["if"]), has="'/infra-generate '")
        tm.that(
            u.Cli.json_as_mapping(maintenance["permissions"])["contents"],
            eq="read",
        )
        steps = tuple(
            u.Cli.json_as_mapping(step)
            for step in u.Cli.json_as_sequence(maintenance["steps"])
        )
        admission = next(step for step in steps if step.get("id") == "admit")
        tm.that(
            str(admission["run"]),
            has=r"^/infra-(maintain|generate)\ ([0-9a-f]{40})$",
        )
        upgrade = next(
            step
            for step in steps
            if step.get("name") == "Generate and qualify native dependency outputs"
        )
        generation = next(
            step
            for step in steps
            if step.get("name") == "Generate and qualify locked projections"
        )
        tm.that(
            upgrade["if"],
            eq="${{ steps.admit.outputs.operation == 'maintain' }}",
        )
        tm.that(
            generation["if"],
            eq="${{ steps.admit.outputs.operation == 'generate' }}",
        )
        upgrade_script = str(upgrade["run"])
        tm.that(
            upgrade_script,
            has="for component in makefile pyproject mise-config; do",
        )
        tm.that(
            upgrade_script.index("for component in makefile pyproject mise-config")
            < upgrade_script.index("make upg"),
            eq=True,
        )
        tm.that(upgrade_script, has="':!.mise.toml'")
        tm.that(
            upgrade_script,
            has="cp Makefile pyproject.toml .mise.toml uv.lock mise.lock",
        )
        script = str(generation["run"])
        tm.that(script, lacks="make upg")
        tm.that(
            script,
            has="components=(makefile pyproject mise-config envrc workflows)",
        )
        tm.that(script, has="Generate.surface_contract(")
        tm.that(script, has="u.Infra.load_codegen_inputs(Path.cwd()).unwrap().spec")
        tm.that(
            script,
            has=(
                'cmp "$RUNNER_TEMP/native-projections.1" '
                '"$RUNNER_TEMP/native-projections.2"'
            ),
        )
        tm.that(
            script,
            has=(
                'cmp "$RUNNER_TEMP/native-locks.before" '
                '"$RUNNER_TEMP/native-locks.after"'
            ),
        )
        tm.that(
            script.index("make check")
            < script.index('mkdir "$RUNNER_TEMP/native-output"'),
            eq=True,
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_publication_job_accepts_data_and_never_advances_a_ref(self) -> None:
        """The writer admits projection data after the read-only producer succeeds."""
        spec = u.CodegenTestSupport.Ci.workflow_spec(
            dist="flext-infra",
            make_profile=c.Infra.MakeProfile.STANDALONE,
            repository_branch="0.12.0-dev",
            ci_trigger_branches=tuple(
                config.Infra.codegen.branch_policy.ci_trigger_branches
            ),
        )
        rendered = tm.ok(u.Cli.template_render(self.ci_template, spec))
        document = tm.ok(u.Cli.yaml_parse(rendered))
        jobs = u.Cli.json_as_mapping(document["jobs"])
        writer = u.Cli.json_as_mapping(jobs["prepare-maintenance-commit"])
        tm.that(writer["needs"], eq="infra-maintenance")
        steps = tuple(
            u.Cli.json_as_mapping(step)
            for step in u.Cli.json_as_sequence(writer["steps"])
        )
        tm.that(len(steps), eq=1)
        step = steps[0]
        environment = u.Cli.json_as_mapping(step["env"])
        tm.that(
            environment["PARENT_SHA"],
            eq="${{ needs.infra-maintenance.outputs.sha }}",
        )
        tm.that(
            environment["OPERATION"],
            eq="${{ needs.infra-maintenance.outputs.operation }}",
        )
        script = str(step["run"])
        tm.that(script, has=".head.sha == $parent")
        tm.that(
            script,
            has="for path in Makefile pyproject.toml .mise.toml uv.lock mise.lock",
        )
        tm.that(script, has='[[ "$OPERATION" == generate ]]')
        tm.that(script, has="native/tree.json")
        tm.that(script, has='".pre-commit-config.yaml"')
        tm.that(
            script,
            has='.tree | any(.[]; .path | startswith(".github/workflows/"))',
        )
        tm.that(
            script.index('print(json.dumps({"native_output":')
            < script.index('tree=$(gh api "$api/git/trees"'),
            eq=True,
        )
        tm.that(
            script.index("Native workflow outputs require connector publication")
            < script.index('tree=$(gh api "$api/git/trees"'),
            eq=True,
        )
        tm.that(script, has="/git/trees")
        tm.that(script, has="/git/commits")
        tm.that(script, lacks="/git/refs")
        tm.that(script, lacks="make setup")
        tm.that(script, lacks="codegen generate")

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "operation", ["maintain", "generate"]
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("oversized", [False, True])
    def test_read_only_export_preserves_native_bytes_within_the_bound(
        self, tmp_path: Path, operation: str, *, oversized: bool
    ) -> None:
        """Native Bash exports bounded inert data with an exact parent and digest."""
        spec = u.CodegenTestSupport.Ci.workflow_spec(
            dist="flext-infra",
            make_profile=c.Infra.MakeProfile.STANDALONE,
            repository_branch="0.12.0-dev",
            ci_trigger_branches=("0.12.0-dev",),
        )
        rendered = tm.ok(u.Cli.template_render(self.ci_template, spec))
        maintenance = u.Cli.json_as_mapping(
            u.Cli.json_as_mapping(tm.ok(u.Cli.yaml_parse(rendered))["jobs"])[
                "infra-maintenance"
            ]
        )
        step = next(
            u.Cli.json_as_mapping(value)
            for value in u.Cli.json_as_sequence(maintenance["steps"])
            if u.Cli.json_as_mapping(value).get("name")
            == "Export bounded native bytes for connector publication"
        )
        root = u.Tests.git_repository(tmp_path)
        parent = u.Tests.git_capture(root, "rev-parse", "HEAD").strip()
        native = tmp_path / "runner" / "native-output"
        native.mkdir(parents=True)
        payload = "$(touch should-not-exist)\nAção\n" + "x" * (
            8 * 1024 * 1024 if oversized else 8192
        )
        entries: list[t.JsonMapping] = []
        if operation == "maintain":
            for name in (
                "Makefile",
                "pyproject.toml",
                ".mise.toml",
                "uv.lock",
                "mise.lock",
            ):
                content = payload if name == "Makefile" else name + "\n"
                (native / name).write_text(content, encoding="utf-8")
                entries.append({
                    "path": name,
                    "mode": "100644",
                    "type": "blob",
                    "content": content,
                })
        else:
            entries = [
                {
                    "path": ".github/workflows/ci.yml",
                    "mode": "100644",
                    "type": "blob",
                    "content": payload,
                },
                {
                    "path": ".github/workflows/retired.yml",
                    "mode": "100644",
                    "type": "blob",
                    "sha": None,
                },
            ]
            (native / "tree.json").write_text(
                json.dumps(entries, ensure_ascii=False), encoding="utf-8"
            )
        executed = tm.ok(
            u.Cli.run(
                (
                    "bash",
                    "--noprofile",
                    "--norc",
                    "-eo",
                    "pipefail",
                    "-c",
                    str(step["run"]),
                ),
                m.Cli.RunRequest(
                    check=False,
                    cwd=root,
                    env={
                        "RUNNER_TEMP": str(native.parent),
                        "PARENT_SHA": parent,
                        "OPERATION": operation,
                    },
                ),
            )
        )
        if oversized:
            tm.that(u.Cli.process_succeeded(executed.outcome), eq=False)
            tm.that(executed.stderr, has="8 MiB publication bound")
            tm.that(executed.stdout, eq="")
            return
        tm.ok(u.Cli.process_succeeded(executed.outcome))
        records = tuple(
            u.Cli.JSON_MAPPING_ADAPTER.validate_json(line)
            for line in executed.stdout.splitlines()
        )
        metadata = u.Cli.json_as_mapping(records[0]["native_output"])
        chunks = tuple(
            u.Cli.json_as_mapping(record["native_output_chunk"])
            for record in records[1:]
        )
        tm.that(tuple(chunk["index"] for chunk in chunks), eq=tuple(range(len(chunks))))
        data = b"".join(
            base64.b64decode(str(chunk["base64"]), validate=True) for chunk in chunks
        )
        tm.that(metadata["parent"], eq=parent)
        tm.that(metadata["operation"], eq=operation)
        tm.that(metadata["sha256"], eq=hashlib.sha256(data).hexdigest())
        tm.that(metadata["size"], eq=len(data))
        tm.that(metadata["chunks"], eq=len(chunks))
        tm.that(len(chunks) > 1, eq=True)
        tm.that(max(map(len, executed.stdout.splitlines())), lt=9000)
        tm.that(u.Cli.JSON_MAPPING_ADAPTER.validate_json(data)["tree"], eq=entries)
        tm.that((root / "should-not-exist").exists(), eq=False)
