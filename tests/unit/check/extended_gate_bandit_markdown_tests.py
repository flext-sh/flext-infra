"""Public Bandit and Markdown gate behavior against the real lane tools.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import shutil
from collections.abc import Sequence
from typing import TYPE_CHECKING, ClassVar

import flext_infra
from flext_infra import config
from flext_infra.gates import FlextInfraGatesBandit, FlextInfraGatesMarkdown
from tests import c, m, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraBanditAndMarkdownGates:
    """Declarative public-contract tests for Bandit and Markdown gates."""

    # Bandit's own id for eval(); skipped ids come from the typed tooling SSOT,
    # so expectations hold for any declared skip list.
    EVAL_TEST: ClassVar[str] = "B307"
    SKIPS: ClassVar[Sequence[str]] = config.Infra.tooling.tools.bandit.skips
    HEADING_SKIP = "# Test\n\n### Skip\n"
    REFLOW_HINT = (
        "# Test\n\n"
        "Alpha beta gamma delta epsilon zeta eta theta iota.\n"
        "Kappa lambda mu nu xi omicron pi rho sigma tau.\n"
    )
    LONG_LINE = "# Test\n\n" + " ".join(["word"] * 30) + "\n"
    # The .rumdl.toml projection renders this exact typed SSOT; tests
    # of the markdown contract read it instead of freezing a config literal.
    CANONICAL_MARKDOWN_CONFIG: ClassVar[str] = u.Infra.markdown_native_configuration(
        config.Infra.tooling.tools.markdown,
        config.Infra.codegen.markdown_exclude_globs,
    )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_bandit_reports_real_finding(tmp_path: Path) -> None:
        """Test bandit reports real finding."""
        project_dir = u.Tests.mk_project(tmp_path, "bandit-project")
        (project_dir / c.Infra.DEFAULT_SRC_DIR).mkdir()
        (project_dir / c.Infra.DEFAULT_SRC_DIR / "main.py").write_text(
            "def check(value):\n    return eval(value)\n",
            encoding="utf-8",
        )

        result = u.Tests.check_gate_asserting(
            FlextInfraGatesBandit,
            tmp_path,
            project_dir,
            passed=False,
            issues_len=1,
        )

        tm.that(
            result.issues[0].code, eq=TestsFlextInfraBanditAndMarkdownGates.EVAL_TEST
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_bandit_audits_generated_source_trees(tmp_path: Path) -> None:
        """Generated project code cannot waive native security findings."""
        names = config.Infra.codegen.generated_sources
        project_dir = u.Tests.mk_project(tmp_path, "bandit-project")
        package = project_dir / c.Infra.DEFAULT_SRC_DIR / "pkg"
        for module in (
            *(package / name / "wire_pb2.py" for name in names),
            package / "main.py",
        ):
            module.parent.mkdir(parents=True, exist_ok=True)
            module.write_text(
                "def check(value):\n    return eval(value)\n", encoding="utf-8"
            )

        result = u.Tests.check_gate_asserting(
            FlextInfraGatesBandit,
            tmp_path,
            project_dir,
            passed=False,
            issues_len=len(names) + 1,
        )

        tm.that(
            {issue.code for issue in result.issues},
            eq={TestsFlextInfraBanditAndMarkdownGates.EVAL_TEST},
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "surface", config.Infra.source_scan.roots
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "files_only", [False, True]
    )
    def test_bandit_findings_remain_blocking_on_every_code_surface(
        tmp_path: Path,
        surface: str,
        *,
        files_only: bool,
    ) -> None:
        """All native tests remain enabled without owner-specific invocations."""
        project_dir = u.Tests.mk_project(tmp_path, "bandit-project-surface")
        module = project_dir / surface / "spawn.py"
        module.parent.mkdir(parents=True, exist_ok=True)
        module.write_text(
            "import subprocess\n\n\ndef spawn(argv):\n"
            "    eval(argv)\n    return subprocess.run(argv, check=True)\n",
            encoding="utf-8",
        )

        gate = FlextInfraGatesBandit(tmp_path)
        tm.ok(gate.selected_for(project_dir, u.Tests.gate_context(project_dir)))
        context = u.Tests.create_gate_context(tmp_path)
        result = (
            gate.check_files((module,), project_dir, context)
            if files_only
            else gate.check(project_dir, context)
        )

        tm.fail(result.result.passed)
        tm.that(
            {issue.code for issue in result.issues},
            eq={TestsFlextInfraBanditAndMarkdownGates.EVAL_TEST, "B404", "B603"}
            - set(TestsFlextInfraBanditAndMarkdownGates.SKIPS),
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_bandit_syntax_error_is_a_failed_audit(tmp_path: Path) -> None:
        """Bandit's successful process exit cannot approve an unaudited source."""
        project = u.Tests.mk_project(tmp_path, "bandit-invalid-source")
        source = project / c.Infra.DEFAULT_SRC_DIR / "invalid.py"
        source.parent.mkdir(parents=True)
        source.write_text("def invalid(:\n", encoding="utf-8")

        result = u.Tests.run_gate_check(FlextInfraGatesBandit, tmp_path, project)

        tm.fail(result.result.passed)
        tm.that(result.outcome, eq=c.Infra.ToolOutcome.ERROR)
        tm.that(result.issues, length=1)
        tm.that(result.issues[0].file, has=source.name)
        tm.that(result.issues[0].code, eq=c.Infra.ToolOutcome.ERROR.value)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "report",
        [
            "{}",
            '{"errors":[]}',
            '{"results":[]}',
            '{"results":null,"errors":[]}',
            '{"results":[],"errors":null}',
            '{"results":{},"errors":[]}',
            '{"results":[],"errors":{}}',
            '{"results":[{}],"errors":[]}',
            '{"results":[],"errors":[{}]}',
            '{"results":[],"errors":[{"filename":"source.py","reason":7}]}',
            (
                '{"results":[{"filename":"source.py","line_number":"1",'
                '"test_id":"B101","issue_text":"assert used"}],"errors":[]}'
            ),
        ],
    )
    def test_bandit_report_rejects_missing_or_malformed_native_arrays(
        report: str,
    ) -> None:
        """The public typed boundary rejects unauditable native report shapes."""
        result = u.validate_value(
            m.Infra.BanditReport,
            report,
            from_json=True,
            strict=True,
        )

        tm.ok(result.failure)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_bandit_report_accepts_explicit_clean_native_arrays() -> None:
        """Two explicit empty native arrays represent a clean report."""
        result = u.validate_value(
            m.Infra.BanditReport,
            '{"results":[],"errors":[]}',
            from_json=True,
            strict=True,
        )

        tm.ok(result.success)
        report = result.unwrap()
        tm.that(report.results, empty=True)
        tm.that(report.errors, empty=True)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_bandit_without_source_tree_has_no_audit_surface(
        tmp_path: Path,
    ) -> None:
        """A project without Python input does not select bandit at all.

        Premise (#1223 content selection): an unselected gate never runs and
        never passes; a direct check without inputs establishes no acceptance.
        """
        project_dir = u.Tests.mk_project(tmp_path, "p1")

        tm.fail(
            FlextInfraGatesBandit(tmp_path).selected_for(
                project_dir, u.Tests.gate_context(project_dir)
            )
        )
        result = u.Tests.run_gate_check(FlextInfraGatesBandit, tmp_path, project_dir)

        tm.fail(result.result.passed)
        tm.that(" | ".join(result.result.errors), has="no check targets were collected")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_bandit_scans_large_tree_with_sanitized_path(tmp_path: Path) -> None:
        """The workspace interpreter runs Bandit; no PATH-provided Bandit can run.

        Raises:
            FileNotFoundError: If the host PATH has no git for the discovery.

        """
        project_dir = u.Tests.mk_project(tmp_path, "p1", with_src=True)
        for index in range(51):
            (project_dir / c.Infra.DEFAULT_SRC_DIR / f"module_{index}.py").write_text(
                "def identity(value):\n    return value\n",
                encoding="utf-8",
            )
        # The PATH holds only Git, the one host prerequisite of the source
        # discovery, so a PATH-provided Bandit can never be what runs.
        git_only_path = tmp_path / "git-only-path"
        git_only_path.mkdir()
        git = shutil.which("git")
        if git is None:
            msg = "the source discovery requires git on the host PATH"
            raise FileNotFoundError(msg)
        (git_only_path / "git").symlink_to(git)

        with tm.scope(env={"PATH": str(git_only_path)}):
            result = u.Tests.run_gate_check(
                FlextInfraGatesBandit, tmp_path, project_dir
            )

        tm.ok(result.result.passed)
        tm.that(result.issues, eq=())
        tm.ok(result.raw_output.startswith("{"))
        tm.that(result.raw_output, lacks="Working...")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("markdown_text", "config_text", "findings_block", "codes"),
        [
            (HEADING_SKIP, "", True, ["MD001"]),
            ("# Test\n", "[broken\n", True, [c.Infra.ToolOutcome.ERROR]),
            # A residual MD013 reflow finding remains blocking when the
            # formatter cannot normalize the paragraph.
            (
                REFLOW_HINT,
                (
                    "[MD013]\nline_length = 88\nreflow = true\n"
                    'reflow-mode = "normalize"\n'
                ),
                True,
                ["MD013"],
            ),
            # A hand-wrapped document that rumdl's normalize pass would only
            # hint at must pass under the PROJECTED config: the canonical
            # MD013 declares reflow disabled (flext-md-converge: wrapping is
            # hand-owned — the normalize pass joins paragraphs into lines no
            # verb can repair), so the hint path cannot fire and the gate
            # reads the same typed rules SSOT the .rumdl.toml
            # projection renders. A hand-written config literal here would
            # freeze a shape no projection produces.
            (REFLOW_HINT, CANONICAL_MARKDOWN_CONFIG, False, []),
        ],
    )
    def test_markdown_check(
        *,
        tmp_path: Path,
        markdown_text: str,
        config_text: str,
        findings_block: bool,
        codes: Sequence[str],
    ) -> None:
        """Test markdown check."""
        project_dir = u.Tests.mk_project(
            tmp_path, "markdown-project", markdown_config=config_text
        )
        if markdown_text:
            (project_dir / "README.md").write_text(markdown_text, encoding="utf-8")
        result = u.Tests.check_gate_asserting(
            FlextInfraGatesMarkdown,
            tmp_path,
            project_dir,
            passed=not findings_block,
            issues_len=len(codes),
        )

        tm.that([issue.code for issue in result.issues], eq=list(codes))
        if codes:
            tm.that(
                [issue.severity.lower() for issue in result.issues],
                eq=[str(c.Infra.GateSeverity.ERROR.value)] * len(codes),
            )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_markdown_gate_is_not_selected_without_markdown(
        tmp_path: Path,
    ) -> None:
        """A project without governed Markdown never selects the gate."""
        project_dir = u.Tests.mk_project(tmp_path, "markdown-empty")
        gate = FlextInfraGatesMarkdown(tmp_path)

        tm.fail(gate.selected_for(project_dir, u.Tests.gate_context(project_dir)))
        tm.that(
            gate.check(project_dir, u.Tests.gate_context(tmp_path)).result.passed,
            eq=False,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_bandit_is_not_selected_without_a_src_tree(tmp_path: Path) -> None:
        """A project without a ``src`` package surface never selects bandit."""
        bare = u.Tests.mk_project(tmp_path, "bandit-bare")
        packaged = u.Tests.mk_project(tmp_path, "bandit-packaged", with_src=True)

        tm.fail(
            FlextInfraGatesBandit(tmp_path).selected_for(
                bare, u.Tests.gate_context(bare)
            )
        )
        tm.ok(
            FlextInfraGatesBandit(tmp_path).selected_for(
                packaged, u.Tests.gate_context(packaged)
            )
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_markdown_applies_only_the_local_config(self, tmp_path: Path) -> None:
        """A standalone project's gate never crosses its repository boundary."""
        project_dir = u.Tests.mk_project(
            tmp_path, "markdown-local-owner", markdown_config=""
        )
        (project_dir / "README.md").write_text(self.LONG_LINE, encoding="utf-8")
        disabled = '[global]\ndisable = ["MD013"]\n'
        (tmp_path / c.Infra.MARKDOWN_CONFIG_FILENAME).write_text(
            disabled,
            encoding="utf-8",
        )

        inherited = u.Tests.check_gate_asserting(
            FlextInfraGatesMarkdown,
            tmp_path,
            project_dir,
            passed=False,
            issues_len=1,
        )
        (project_dir / c.Infra.MARKDOWN_CONFIG_FILENAME).write_text(
            disabled,
            encoding="utf-8",
        )
        _ = u.Tests.check_gate_asserting(
            FlextInfraGatesMarkdown,
            tmp_path,
            project_dir,
            passed=True,
            issues_len=0,
        )

        tm.that(inherited.issues[0].code, eq="MD013")

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "owner_parts",
        [
            *sorted(
                (name,)
                for name in (
                    frozenset(config.Infra.codegen.check_excluded_dirs)
                    - frozenset(config.Infra.codegen.analysis_excluded_dirs)
                )
            ),
            *sorted((".github", name) for name in c.Infra.GITHUB_AGENT_PROJECTION_DIRS),
        ],
    )
    def test_markdown_excludes_non_project_markdown(
        self,
        tmp_path: Path,
        owner_parts: Sequence[str],
    ) -> None:
        """Tracker storage and provider projections are not live project docs."""
        project_dir = u.Tests.mk_project(
            tmp_path, "markdown-excluded-owner", markdown_config=""
        )
        (project_dir / "README.md").write_text("# Test\n", encoding="utf-8")
        excluded = project_dir.joinpath(*owner_parts, "projected.md")
        excluded.parent.mkdir(parents=True, exist_ok=True)
        excluded.write_text(self.HEADING_SKIP, encoding="utf-8")

        _ = u.Tests.check_gate_asserting(
            FlextInfraGatesMarkdown,
            tmp_path,
            project_dir,
            passed=True,
            issues_len=0,
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_markdown_keeps_project_owned_github_markdown(self, tmp_path: Path) -> None:
        """Shared GitHub roots retain non-provider Markdown in the native gate."""
        project_dir = u.Tests.mk_project(
            tmp_path, "markdown-github-project-owner", markdown_config=""
        )
        (project_dir / "README.md").write_text("# Test\n", encoding="utf-8")
        project_owned = project_dir / ".github" / "prompts" / "project.md"
        project_owned.parent.mkdir(parents=True)
        project_owned.write_text(self.HEADING_SKIP, encoding="utf-8")

        result = u.Tests.check_gate_asserting(
            FlextInfraGatesMarkdown,
            tmp_path,
            project_dir,
            passed=False,
            issues_len=1,
        )

        tm.that(result.issues[0].file, eq=".github/prompts/project.md")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_markdown_uses_uv_managed_tool_with_sanitized_path(
        tmp_path: Path,
    ) -> None:
        """Prove the real gate cannot bind a host or mise-provided executable."""
        project_dir = u.Tests.mk_project(
            tmp_path, "markdown-managed-tool", markdown_config=""
        )
        (project_dir / "README.md").write_text("# Test\n", encoding="utf-8")
        empty_path = tmp_path / "empty-path"
        empty_path.mkdir()
        # Source discovery needs Git; the Markdown linter remains unavailable on PATH.
        (empty_path / "git").symlink_to(tm.not_none(shutil.which("git")))
        with tm.scope(env={"PATH": str(empty_path)}):
            result = u.Tests.run_gate_check(
                FlextInfraGatesMarkdown,
                tmp_path,
                project_dir,
                ctx=u.Tests.gate_context(tmp_path),
            )

        tm.ok(result.result.passed)
        tm.that(result.issues, eq=())

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_markdown_accepts_existing_nested_relative_link(
        tmp_path: Path,
    ) -> None:
        """Exercise the real linter's path resolution at the project boundary."""
        project_dir = u.Tests.mk_project(
            tmp_path, "markdown-relative-link", markdown_config=""
        )
        docs_dir = project_dir / "docs"
        target_dir = docs_dir / "generated"
        target_dir.mkdir(parents=True)
        (docs_dir / "README.md").write_text(
            "# Documentation\n\n[Overview](generated/overview.md)\n",
            encoding="utf-8",
        )
        (target_dir / "overview.md").write_text("# Overview\n", encoding="utf-8")

        result = u.Tests.run_gate_check(
            FlextInfraGatesMarkdown,
            tmp_path,
            project_dir,
            ctx=u.Tests.gate_context(tmp_path),
        )

        tm.ok(result.result.passed)
        tm.that(result.issues, eq=())

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_markdown_resolves_same_link_per_source_directory(
        tmp_path: Path,
    ) -> None:
        """Do not let one missing target poison an equal valid relative link."""
        project_dir = u.Tests.mk_project(
            tmp_path, "markdown-link-scope", markdown_config=""
        )
        valid_docs = project_dir / "valid"
        invalid_docs = project_dir / "invalid"
        (valid_docs / "generated").mkdir(parents=True)
        invalid_docs.mkdir()
        body = "# Documentation\n\n[Overview](generated/overview.md)\n"
        (valid_docs / "README.md").write_text(body, encoding="utf-8")
        (invalid_docs / "README.md").write_text(body, encoding="utf-8")
        (valid_docs / "generated" / "overview.md").write_text(
            "# Overview\n",
            encoding="utf-8",
        )

        result = u.Tests.run_gate_check(
            FlextInfraGatesMarkdown,
            tmp_path,
            project_dir,
            ctx=u.Tests.gate_context(tmp_path),
        )

        tm.fail(result.result.passed)
        tm.that(len(result.issues), eq=1)
        tm.that(result.issues[0].file, eq="invalid/README.md")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_markdown_rechecks_link_target_state_without_cache(
        tmp_path: Path,
    ) -> None:
        """A cached source hash must not hide a removed relative-link target."""
        project_dir = u.Tests.mk_project(
            tmp_path, "markdown-cache-state", markdown_config=""
        )
        target = project_dir / "target.md"
        (project_dir / "README.md").write_text(
            "# Documentation\n\n[Target](target.md)\n",
            encoding="utf-8",
        )
        target.write_text("# Target\n", encoding="utf-8")
        gate = FlextInfraGatesMarkdown(tmp_path)

        # Gates read a checkout's tracked files: each state joins the index.
        u.Tests.git_bootstrap(project_dir, ("add", "-A"))
        first = gate.check(project_dir, u.Tests.gate_context(tmp_path))
        target.unlink()
        u.Tests.git_bootstrap(project_dir, ("add", "-A"))
        second = gate.check(project_dir, u.Tests.gate_context(tmp_path))

        tm.ok(first.result.passed)
        tm.fail(second.result.passed)
        tm.that(second.issues[0].code, eq="MD057")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_markdown_fix_applies_the_auto_fixable_rules(tmp_path: Path) -> None:
        """`make check` fixes repair the markdown findings that check blocks on.

        The markdown gate reports MD009/MD012 with the linter's own
        `[*]` auto-fixable marker, but declared can_fix=False. So `make check`
        blocked on findings while the formatting and fix runs both exited 0
        without repairing any of them. The gate uses the tool's formatter so a
        successful repair exits zero and leaves the file clean for `check`. A
        finding the linter cannot repair (a broken link, MD057) stays for
        `check` to block on.
        """
        project_dir = u.Tests.mk_project(
            tmp_path, "markdown-fix-project", markdown_config=""
        )
        readme = project_dir / "README.md"
        readme.write_text("# Title   \n", encoding="utf-8")
        u.Tests.initialize_git_repo(project_dir)
        context = m.Infra.GateContext(
            repository_root=tmp_path,
            reports_dir=tmp_path,
            apply_fixes=True,
        )

        draft = project_dir / "draft.md"
        draft.write_text("# Draft   \n\n[gone](missing.md)\n", encoding="utf-8")

        result = FlextInfraGatesMarkdown(tmp_path).fix(project_dir, context)

        tm.ok(result.result.passed)
        tm.that(readme.read_text(encoding="utf-8"), eq="# Title\n")
        tm.that(draft.read_text(encoding="utf-8").splitlines()[0], eq="# Draft")
        after = u.Tests.check_gate_asserting(
            FlextInfraGatesMarkdown,
            tmp_path,
            project_dir,
            passed=False,
            issues_len=1,
        )
        tm.that(after.issues[0].code, eq="MD057")

    # The rtk writer's own marker protocol (an external contract, not a
    # FLEXT-owned value); its inner lines carry findings only rtk may repair.
    RTK_BLOCK: ClassVar[str] = (
        "<!-- rtk-instructions v2 -->\n"
        "# RTK Instructions   \n"
        "##Unspaced heading\n"
        "<!-- /rtk-instructions -->\n"
    )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_markdown_gate_never_touches_the_rtk_projected_block(
        self, tmp_path: Path
    ) -> None:
        """Check masks the rtk block; fix repairs outside it, byte-identical inside."""
        project_dir = u.Tests.mk_project(tmp_path, "markdown-rtk", markdown_config="")
        agents = project_dir / "AGENTS.md"
        agents.write_text("# Agents\n\n" + self.RTK_BLOCK, encoding="utf-8")

        _ = u.Tests.check_gate_asserting(
            FlextInfraGatesMarkdown,
            tmp_path,
            project_dir,
            passed=True,
            issues_len=0,
        )

        agents.write_text("# Agents   \n\n" + self.RTK_BLOCK, encoding="utf-8")
        u.Tests.initialize_git_repo(project_dir)
        context = m.Infra.GateContext(
            repository_root=tmp_path,
            reports_dir=tmp_path,
            apply_fixes=True,
        )

        result = FlextInfraGatesMarkdown(tmp_path).fix(project_dir, context)

        tm.ok(result.result.passed)
        tm.that(agents.read_text(encoding="utf-8"), eq="# Agents\n\n" + self.RTK_BLOCK)
