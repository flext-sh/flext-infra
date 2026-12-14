"""Verify the generated CI cost options: post-merge rerun, docs-only path, timeout.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from flext_infra import config
from tests import c, m, t, tm, u

_DOCS_GLOBS = ("docs/**", "mkdocs.yml")


class TestsFlextInfraCiCostOptions:
    """Each cost option renders through ci.yml and docs.yml and changes only itself."""

    workflows = (
        Path(__file__).resolve().parents[3]
        / "src/flext_infra/templates/project/base/.github/workflows"
    )
    scope_step = "Classify documentation-only change"
    docs_gate = "steps.scope.outputs.docs_only != 'true'"

    @classmethod
    def _render(
        cls,
        template: str,
        *,
        post_merge_run: bool = True,
        docs_only_paths: tuple[str, ...] = _DOCS_GLOBS,
        timeout_minutes: int = 20,
    ) -> str:
        overrides = u.CodegenTestSupport.Ci.WorkflowRenderOverrides(
            system_packages=("engine-calc",),
            post_merge_run=post_merge_run,
            docs_only_paths=docs_only_paths,
            timeout_minutes=timeout_minutes,
        )
        spec = u.CodegenTestSupport.Ci.workflow_spec(
            dist="fixture-cost",
            make_profile=c.Infra.MakeProfile.STANDALONE,
            repository_branch="develop",
            ci_trigger_branches=("develop", "main"),
            overrides=overrides,
        )
        return tm.ok(u.Cli.template_render(cls.workflows / template, spec))

    @staticmethod
    def _triggers(rendered: str) -> t.JsonMapping:
        adapter = u.Cli.JSON_MAPPING_ADAPTER
        document = adapter.validate_python(tm.ok(u.Cli.yaml_parse(rendered)))
        return adapter.validate_python(document["on"])

    def test_post_merge_run_default_keeps_the_push_unrestricted(self) -> None:
        """The fleet default still reruns ci after every merge."""
        triggers = self._triggers(self._render("ci.yml.j2"))

        tm.that(config.Infra.codegen.ci_post_merge_run, eq=True)
        push = u.Cli.JSON_MAPPING_ADAPTER.validate_python(triggers["push"])
        tm.that("paths" in push, eq=False)

    def test_post_merge_run_off_restricts_push_to_the_cache_key_files(self) -> None:
        """Off keeps push, limited to the files the tool-cache key hashes."""
        rendered = self._render("ci.yml.j2", post_merge_run=False)
        triggers = self._triggers(rendered)

        for kept in ("pull_request", "workflow_dispatch", "workflow_call"):
            tm.that(kept in triggers, eq=True)
        push = u.Cli.JSON_MAPPING_ADAPTER.validate_python(triggers["push"])
        paths = u.Cli.JSON_LIST_ADAPTER.validate_python(push["paths"])
        tm.that(
            paths,
            eq=["uv.lock", "mise.lock", "pyproject.toml", ".mise.toml"],
        )
        key = "hashFiles('uv.lock', 'mise.lock', 'pyproject.toml', '.mise.toml')"
        tm.that(rendered, has=key)

    def test_docs_only_gates_every_heavy_step(self) -> None:
        """The scope step precedes cache restore, apt and setup, each gated."""
        rendered = self._render("ci.yml.j2")
        steps = u.CodegenTestSupport.Ci.ci_job_steps(rendered)
        by_name = {str(step["name"]): step for step in steps}
        names = tuple(by_name)

        scope = by_name[self.scope_step]
        tm.that(scope["if"], eq="${{ github.event_name == 'pull_request' }}")
        tm.that(str(scope["run"]), has="origin/${BASE_REF}...HEAD")
        for glob in _DOCS_GLOBS:
            tm.that(str(scope["run"]), has=f"':(exclude,glob){glob}'")
        gated = (
            "Restore tool caches",
            "Install declared system packages",
            f"make {config.Infra.codegen.make.approval_verbs[0]} (blocking)",
        )
        for name in gated:
            tm.that(str(by_name[name]["if"]), has=self.docs_gate)
            tm.that(names.index(self.scope_step) < names.index(name), eq=True)

    def test_fast_path_is_opt_in_by_fleet_default(self) -> None:
        """The fleet default lists no path, so no scope step and no gate render."""
        tm.that(config.Infra.codegen.ci_docs_only_paths, eq=())
        rendered = self._render("ci.yml.j2", docs_only_paths=())

        tm.that(rendered, lacks=self.scope_step)
        tm.that(rendered, lacks="steps.scope.outputs")

    def test_cache_save_and_report_upload_follow_the_step_outcomes(self) -> None:
        """Skipped setup skips save and upload through outcomes, not a docs gate."""
        steps = u.CodegenTestSupport.Ci.ci_job_steps(self._render("ci.yml.j2"))
        by_name = {str(step["name"]): step for step in steps}

        save = str(by_name["Save tool caches"]["if"])
        tm.that(save, has="steps.tool-cache.outcome == 'success'")
        later = [
            f"approval-{step.identity}"
            for step in config.Infra.codegen.make.workflow
            if "ci" in step.contexts
        ][1:]
        outcomes = " || ".join(
            f"steps.{step_id}.outcome == 'success' || "
            f"steps.{step_id}.outcome == 'failure'"
            for step_id in later
        )
        upload = by_name["Upload execution reports"]["if"]
        tm.that(upload, eq="${{ !cancelled() && (" + outcomes + ") }}")
        tm.that(save, lacks="docs_only")

    def test_timeout_minutes_is_configurable(self) -> None:
        """The ci job timeout follows the typed option, default 20, in parsed YAML."""
        tm.that(config.Infra.codegen.ci_timeout_minutes, eq=20)
        for option, expected in ((20, 20), (35, 35)):
            document = u.json_mapping_adapter().validate_python(
                tm.ok(
                    u.Cli.yaml_parse(
                        self._render("ci.yml.j2", timeout_minutes=option),
                    ),
                ),
            )
            jobs = u.json_mapping_adapter().validate_python(document["jobs"])
            ci_job = u.json_mapping_adapter().validate_python(jobs["ci"])
            tm.that(ci_job["timeout-minutes"], eq=expected)

    def test_docs_workflow_has_no_scope_gate(self) -> None:
        """Only ci.yml classifies; docs.yml keeps its steps ungated."""
        tm.that(self._render("docs.yml.j2"), lacks="steps.scope")

    def _classify(self, repo: Path, base: str, tmp_path: Path) -> str:
        """Run the rendered classification script against a real Git repo.

        Returns:
            The ``docs_only`` value the step wrote to ``GITHUB_OUTPUT``.

        """
        steps = u.CodegenTestSupport.Ci.ci_job_steps(self._render("ci.yml.j2"))
        script = str(next(s for s in steps if s["name"] == self.scope_step)["run"])
        output = tmp_path / "github-output"
        output.write_text("")
        tm.ok(
            u.Cli.run_checked(
                ["bash", "-c", script],
                cwd=repo,
                options=m.Cli.ProcessOptions(
                    env={"BASE_REF": base, "GITHUB_OUTPUT": str(output)},
                ),
            ),
        )
        return output.read_text().strip()

    def test_classification_script_separates_docs_only_from_code(
        self,
        tmp_path: Path,
    ) -> None:
        """Only a diff made wholly of declared globs is documentation-only."""
        repo = u.Tests.git_repository(tmp_path)
        base = u.Tests.provider_branch()
        u.Tests.git_bootstrap(repo, ("checkout", "-q", "-b", "change"))

        tm.that(self._classify(repo, base, tmp_path), eq="docs_only=false")

        (repo / "README.md").write_text("readme\n")
        u.Tests.git_bootstrap(repo, ("add", "-A"))
        u.Tests.git_bootstrap(repo, ("commit", "-q", "-m", "root readme"))
        tm.that(self._classify(repo, base, tmp_path), eq="docs_only=false")

        u.Tests.git_bootstrap(repo, ("reset", "-q", "--hard", "HEAD~1"))
        (repo / "docs" / "a" / "b").mkdir(parents=True)
        (repo / "docs" / "a" / "b" / "c.md").write_text("nested\n")
        (repo / "mkdocs.yml").write_text("site_name: fixture\n")
        u.Tests.git_bootstrap(repo, ("add", "-A"))
        u.Tests.git_bootstrap(repo, ("commit", "-q", "-m", "docs"))
        tm.that(self._classify(repo, base, tmp_path), eq="docs_only=true")

        (repo / "tool.py").write_text("x = 1\n")
        u.Tests.git_bootstrap(repo, ("add", "-A"))
        u.Tests.git_bootstrap(repo, ("commit", "-q", "-m", "code"))
        tm.that(self._classify(repo, base, tmp_path), eq="docs_only=false")

    def test_classification_script_counts_a_code_rename_into_docs_as_code(
        self,
        tmp_path: Path,
    ) -> None:
        """Moving a code file under a documentation glob is still a code change."""
        repo = u.Tests.git_repository(tmp_path)
        (repo / "src").mkdir()
        (repo / "src" / "x.py").write_text("value = 1\n" * 20)
        u.Tests.git_bootstrap(repo, ("add", "-A"))
        u.Tests.git_bootstrap(repo, ("commit", "-q", "-m", "code"))
        u.Tests.git_bootstrap(
            repo,
            (
                "update-ref",
                f"refs/remotes/{c.Infra.GIT_ORIGIN}/base",
                c.Infra.GIT_HEAD,
            ),
        )
        u.Tests.git_bootstrap(repo, ("checkout", "-q", "-b", "change"))
        (repo / "docs").mkdir()
        u.Tests.git_bootstrap(repo, ("mv", "src/x.py", "docs/x.md"))
        u.Tests.git_bootstrap(repo, ("commit", "-q", "-m", "rename"))

        tm.that(self._classify(repo, "base", tmp_path), eq="docs_only=false")

    def test_unsafe_docs_only_glob_is_rejected_by_the_model(self) -> None:
        """A glob that could break out of the shell quoting never validates."""
        for glob in ("docs/it's", "docs/** ; id", "$(id)", "docs/`x`"):
            with u.Tests.raises(m.ValidationError, match="pattern"):
                self._render("ci.yml.j2", docs_only_paths=(glob,))
