"""Verify a documentation-only pull request skips the make steps of the ci job.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra import config
from tests import c, m, t, tm, u


class TestsFlextInfraCiDocsOnlySkip:
    """The required ci job always reports; only its make steps are conditional."""

    ci_template = (
        Path(__file__).resolve().parents[3]
        / "src/flext_infra/templates/project/base/.github/workflows/ci.yml.j2"
    )

    def _rendered(self) -> str:
        spec = u.CodegenTestSupport.Ci.workflow_spec(
            dist="flext-infra",
            make_profile=c.Infra.MakeProfile.STANDALONE,
            repository_branch="0.12.0-dev",
            ci_trigger_branches=("0.12.0-dev",),
        )
        return tm.ok(u.Cli.template_render(self.ci_template, spec))

    def _changes_step(self) -> t.JsonMapping:
        return next(
            step
            for step in u.CodegenTestSupport.Ci.ci_job_steps(self._rendered())
            if step.get("id") == "changes"
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_every_make_step_runs_only_when_code_changed(self) -> None:
        """Make rows are gated by step; the job and triggers have no path filter."""
        rendered = self._rendered()
        commands = {
            step.make_command
            for step in config.Infra.codegen.make.workflow
            if "ci" in step.contexts
        }
        make_steps = tuple(
            step
            for step in u.CodegenTestSupport.Ci.ci_job_steps(rendered)
            if step.get("run") in commands
        )
        tm.that(len(make_steps), eq=len(commands))
        for step in make_steps:
            tm.that(step["if"], eq="steps.changes.outputs.code == 'true'")
        document = u.Cli.json_as_mapping(tm.ok(u.Cli.yaml_parse(rendered)))
        job = u.Cli.json_as_mapping(u.Cli.json_as_mapping(document["jobs"])["ci"])
        tm.that(str(job["if"]), lacks="changes")
        for trigger in u.Cli.json_as_mapping(document["on"]).values():
            if isinstance(trigger, dict):
                tm.that("paths" in trigger, eq=False)
                tm.that("paths-ignore" in trigger, eq=False)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("paths", "pull_request", "code"),
        [
            (("docs/a.txt", "README.md", "pkg/b.md", "mkdocs.yml"), True, "false"),
            (("docs/a.txt", "src/a.py"), True, "true"),
            (("README.md",), False, "true"),
        ],
    )
    def test_changes_step_reports_whether_code_changed(
        self,
        tmp_path: Path,
        paths: tuple[str, ...],
        *,
        pull_request: bool,
        code: str,
    ) -> None:
        """The rendered script classifies the diff against the pull request base."""
        root = u.Tests.git_repository(tmp_path)
        base = u.Tests.git_capture(root, "rev-parse", "HEAD")
        for name in paths:
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_text(name, encoding="utf-8")
        u.Tests.git_capture(root, "add", "--all")
        u.Tests.git_capture(root, "commit", "-m", "change")
        output = tmp_path / "github-output"
        executed = tm.ok(
            u.Cli.run(
                ("bash", "-c", str(self._changes_step()["run"])),
                m.Cli.RunRequest(
                    check=False,
                    cwd=root,
                    env={
                        "BASE_SHA": base if pull_request else "",
                        "GITHUB_OUTPUT": str(output),
                    },
                ),
            )
        )
        tm.that(u.Cli.process_succeeded(executed.outcome), eq=True)
        tm.that(output.read_text(encoding="utf-8"), eq=f"code={code}\n")
