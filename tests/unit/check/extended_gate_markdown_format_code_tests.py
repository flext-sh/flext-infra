"""Public markdown-format (rumdl fmt) and markdown-code (embedded ruff) gates.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_infra import config
from flext_infra.check import FlextInfraWorkspaceChecker
from flext_infra.gates import (
    FlextInfraGatesMarkdownCode,
    FlextInfraGatesMarkdownFormat,
    FlextInfraMarkdownCodeSources,
)
from tests import c, m, tm, u

pytestmark = c.Tests.MARK.slow

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraMarkdownFormatAndCodeGates:
    """Declarative public-contract tests for the markdown formatting gates."""

    # MD019 (one space after the heading marker) takes no option, so these
    # fixtures never freeze a style the markdown rule SSOT owns (MD004 list
    # markers are config: `tooling.tools.markdown.rules`).
    FORMATTED_MARKDOWN = "# Test\n"
    UNFORMATTED_MARKDOWN = "#    Test\n"
    FORMATTED = "# Test\n\n```python\nx = 1\n```\n"
    UNFORMATTED = "# Test\n\n```python\nx=1\n```\n"
    SYNTAX_BROKEN = "# Test\n\n```python\ndef broken(:\n    return 1\n```\n"
    NOTEST_PSEUDO = "# Test\n\n```python\nthis is @@@ not python\n```\n"
    FRAGMENT_THEN_UNFORMATTED = (
        "# Test\n\n```python\ndef broken(:\n    return 1\n```\n\n```python\nx=1\n```\n"
    )
    FRAGMENT_THEN_FORMATTED = (
        "# Test\n\n```python\ndef broken(:\n    return 1\n```\n\n"
        "```python\nx = 1\n```\n"
    )
    # rumdl fmt reads the generated .rumdl.toml; the fixtures
    # materialize that projection the way `make check` generation does.
    RULES_CONFIG = u.Infra.markdown_native_configuration(
        config.Infra.tooling.tools.markdown,
        config.Infra.codegen.markdown_exclude_globs,
    )
    MKDOCS_MARKDOWN = (
        "# API\n\nSee [example.PublicApi][] for details.\n\n"
        "::: example.PublicApi\n"
        "    options:\n"
        "        show_source: true\n"
    )

    def _project(self, tmp_path: Path, name: str, content: str) -> Path:
        """Create one project carrying README.md and the rule projection.

        Returns:
            The project directory.

        """
        project_dir = u.Tests.mk_project(
            tmp_path, name, markdown_config=self.RULES_CONFIG
        )
        (project_dir / "README.md").write_text(content, encoding="utf-8")
        return project_dir

    @c.Tests.MARK.parametrize(
        "force_color", [c.ParserBooleanToken.ZERO, c.ParserBooleanToken.ONE]
    )
    def test_format_gate_reports_unformatted_markdown(
        self,
        tmp_path: Path,
        force_color: str,
    ) -> None:
        """The real formatter's plain and colored findings name the same file."""
        project_dir = self._project(
            tmp_path,
            "markdown-format-project",
            self.UNFORMATTED_MARKDOWN,
        )

        with tm.scope(env={"FORCE_COLOR": force_color}):
            result = u.Tests.check_gate_asserting(
                FlextInfraGatesMarkdownFormat,
                tmp_path,
                project_dir,
                passed=False,
                issues_len=1,
            )

        tm.that(
            result.issues[0].code,
            eq=c.Infra.MARKDOWN_FORMAT,
            msg=result.issues[0].message,
        )
        tm.that(result.issues[0].file, eq="README.md")

    def test_format_gate_passes_formatted_markdown(self, tmp_path: Path) -> None:
        """Formatted markdown leaves nothing for the formatter to rewrite."""
        project_dir = self._project(
            tmp_path,
            "markdown-format-clean",
            self.FORMATTED_MARKDOWN,
        )

        _ = u.Tests.check_gate_asserting(
            FlextInfraGatesMarkdownFormat,
            tmp_path,
            project_dir,
            passed=True,
            issues_len=0,
        )

    @staticmethod
    def test_format_gate_without_markdown_is_red(tmp_path: Path) -> None:
        """Zero collected markdown is red, never a neutral pass."""
        project_dir = u.Tests.mk_project(tmp_path, "markdown-format-empty")

        result = FlextInfraGatesMarkdownFormat(tmp_path).check(
            project_dir,
            u.Tests.gate_context(tmp_path),
        )

        tm.fail(result.result.passed)

    def test_format_gate_fix_is_the_single_writer(self, tmp_path: Path) -> None:
        """`make check` drives `rumdl fmt` once and the tree reaches green."""
        project_dir = self._project(
            tmp_path,
            "markdown-format-fix",
            self.UNFORMATTED_MARKDOWN,
        )
        readme = project_dir / "README.md"
        u.Tests.initialize_git_repo(project_dir)
        context = m.Infra.GateContext(
            repository_root=tmp_path,
            reports_dir=tmp_path,
            apply_fixes=True,
        )

        result = FlextInfraGatesMarkdownFormat(tmp_path).fix(project_dir, context)

        tm.ok(result.result.passed)
        tm.that(readme.read_text(encoding="utf-8"), eq=self.FORMATTED_MARKDOWN)
        _ = u.Tests.check_gate_asserting(
            FlextInfraGatesMarkdownFormat,
            tmp_path,
            project_dir,
            passed=True,
            issues_len=0,
        )

    def test_format_gate_fails_closed_without_generated_rules(
        self,
        tmp_path: Path,
    ) -> None:
        """A missing generated rule projection is a generation gap, never a pass."""
        project_dir = u.Tests.mk_project(tmp_path, "markdown-format-no-rules")
        (project_dir / "README.md").write_text(
            self.FORMATTED_MARKDOWN, encoding="utf-8"
        )

        result = u.Tests.run_gate_check(
            FlextInfraGatesMarkdownFormat,
            tmp_path,
            project_dir,
        )

        tm.fail(result.result.passed)
        tm.that(len(result.issues), eq=1)
        tm.that(result.issues[0].message, has="make check")

    def test_code_gate_clean_block_passes(self, tmp_path: Path) -> None:
        """Test code gate clean block passes."""
        project_dir = u.Tests.mk_project(tmp_path, "markdown-code-clean")
        (project_dir / "README.md").write_text(self.FORMATTED, encoding="utf-8")

        _ = u.Tests.check_gate_asserting(
            FlextInfraGatesMarkdownCode,
            tmp_path,
            project_dir,
            passed=True,
            issues_len=0,
        )

    @c.Tests.MARK.slow
    def test_mkdocs_flavor_survives_cross_repository_union(
        self, tmp_path: Path
    ) -> None:
        """Native lint and format keep docs syntax across absolute union targets."""
        policy = config.Infra.tooling.tools.markdown
        native_config = u.Infra.markdown_native_configuration(
            m.Infra.MarkdownConfig.model_validate({
                **policy.model_dump(by_alias=True),
                "native_settings": (
                    *(
                        entry
                        for entry in policy.native_settings
                        if entry[0] != "per-file-flavor"
                    ),
                    ("per-file-flavor", {"docs/**/*.md": "mkdocs"}),
                ),
            }),
            config.Infra.codegen.markdown_exclude_globs,
        )
        projects = [
            u.Tests.mk_project(tmp_path, name, markdown_config=native_config)
            for name in ("markdown-docs-first", "markdown-docs-second")
        ]
        for project in projects:
            (project / "README.md").write_text(
                self.FORMATTED_MARKDOWN, encoding="utf-8"
            )
            docs = project / "docs"
            docs.mkdir()
            (docs / "api.md").write_text(self.MKDOCS_MARKDOWN, encoding="utf-8")
        u.Tests.WorktreeFixture.register_checker_workspace(tmp_path, *projects)
        combined = FlextInfraWorkspaceChecker(repository_root=tmp_path).run_projects(
            [project.name for project in projects],
            [c.Infra.MARKDOWN, c.Infra.MARKDOWN_FORMAT],
            u.Tests.gate_context(tmp_path),
        )
        results = tm.ok(combined)
        tm.that(len(results), eq=len(projects))
        for result in results:
            tm.ok(result.passed)
            for execution in result.gates.values():
                tm.that(execution.issues, empty=True)
        for project in projects:
            tm.that(
                (project / "docs/api.md").read_text(encoding="utf-8"),
                eq=self.MKDOCS_MARKDOWN,
            )

    @staticmethod
    @c.Tests.MARK.parametrize("gate_id", [c.Infra.MARKDOWN, c.Infra.MARKDOWN_FORMAT])
    @c.Tests.MARK.parametrize("repair", [False, True])
    def test_missing_native_configuration_is_attributed_to_its_project(
        tmp_path: Path, gate_id: str, *, repair: bool
    ) -> None:
        """Both native operations report the missing projection without a crash."""
        project = u.Tests.mk_project(tmp_path, "markdown-missing-native")
        document = project / "README.md"
        content = "# Title   \n"
        document.write_text(content, encoding="utf-8")
        u.Tests.WorktreeFixture.register_checker_workspace(tmp_path, project)
        checked = FlextInfraWorkspaceChecker(repository_root=tmp_path).run_projects(
            [project.name],
            [gate_id],
            m.Infra.GateContext(
                repository_root=tmp_path,
                reports_dir=tmp_path / "reports",
                apply_fixes=repair,
            ),
        )
        result = tm.ok(checked)[0]
        tm.fail(result.passed)
        execution = result.gates[gate_id]
        tm.fail(execution.result.passed)
        tm.that(len(execution.issues), eq=1)
        tm.that(execution.issues[0].message, has=c.Infra.MARKDOWN_CONFIG_FILENAME)
        tm.that(document.read_text(encoding="utf-8"), eq=content)

    def test_code_gate_reports_broken_python_fence(self, tmp_path: Path) -> None:
        """A fence written as Python is Python: broken syntax fails loudly."""
        project_dir = u.Tests.mk_project(tmp_path, "markdown-code-broken")
        (project_dir / "README.md").write_text(self.NOTEST_PSEUDO, encoding="utf-8")
        # Gates select a checkout by its tracked files.
        u.Tests.initialize_git_repo(project_dir)
        gate = FlextInfraGatesMarkdownCode(tmp_path)

        tm.ok(gate.selected_for(project_dir, u.Tests.gate_context(project_dir)))
        result = gate.check(project_dir, u.Tests.gate_context(tmp_path))
        tm.fail(result.result.passed)
        tm.that(len(result.issues), eq=1)
        tm.that(result.issues[0].message, has="does not compile")

    def test_code_gate_fix_splices_formatted_block_back(self, tmp_path: Path) -> None:
        """`make check` formats fenced blocks whose round-trip recompiles cleanly."""
        project_dir = u.Tests.mk_project(tmp_path, "markdown-code-fix")
        readme = project_dir / "README.md"
        readme.write_text(self.UNFORMATTED, encoding="utf-8")
        u.Tests.initialize_git_repo(project_dir)
        context = m.Infra.GateContext(
            repository_root=tmp_path,
            reports_dir=tmp_path,
            apply_fixes=True,
        )

        result = FlextInfraGatesMarkdownCode(tmp_path).fix(project_dir, context)

        tm.ok(result.result.passed)
        tm.that(result.outcome, eq=c.Infra.ToolOutcome.CLEAN)
        tm.that(result.issues, empty=True)
        tm.that(readme.read_text(encoding="utf-8"), eq=self.FORMATTED)

    def test_code_gate_fix_splices_block_after_fragment(self, tmp_path: Path) -> None:
        """A parseable block keeps its extractor index after a broken fragment.

        Regression: enumerating only parseable blocks shifted every later
        source name, so a valid block after a fragment was never spliced. The
        fragment still fails the run: formatting cannot repair Python syntax.
        """
        project_dir = u.Tests.mk_project(tmp_path, "markdown-code-fix-after-fragment")
        readme = project_dir / "README.md"
        readme.write_text(self.FRAGMENT_THEN_UNFORMATTED, encoding="utf-8")
        u.Tests.initialize_git_repo(project_dir)
        context = m.Infra.GateContext(
            repository_root=tmp_path,
            reports_dir=tmp_path,
            apply_fixes=True,
        )

        result = FlextInfraGatesMarkdownCode(tmp_path).fix(project_dir, context)

        tm.fail(result.result.passed)
        tm.that(len(result.issues), eq=1)
        tm.that(readme.read_text(encoding="utf-8"), eq=self.FRAGMENT_THEN_FORMATTED)

    def test_code_gate_fix_preserves_fragment_for_syntax_owner(
        self,
        tmp_path: Path,
    ) -> None:
        """Formatting never rewrites a fence it cannot parse.

        The invalid fence stays byte-identical for the gate that owns its
        syntax verdict; the code formatter only formats what it can parse.
        """
        project_dir = u.Tests.mk_project(tmp_path, "markdown-code-no-splice")
        readme = project_dir / "README.md"
        readme.write_text(self.SYNTAX_BROKEN, encoding="utf-8")
        context = m.Infra.GateContext(
            repository_root=tmp_path,
            reports_dir=tmp_path,
            apply_fixes=True,
        )

        FlextInfraGatesMarkdownCode(tmp_path).fix(project_dir, context)
        tm.that(readme.read_text(encoding="utf-8"), eq=self.SYNTAX_BROKEN)

    def test_code_gate_names_the_unformatted_block(self, tmp_path: Path) -> None:
        """The finding names the offending fence and carries ruff's own line."""
        project_dir = u.Tests.mk_project(tmp_path, "markdown-code-located")
        content = self.FORMATTED + "\nProse.\n\n```python\ny=2\n```\n"
        (project_dir / "README.md").write_text(content, encoding="utf-8")

        result = u.Tests.check_gate_asserting(
            FlextInfraGatesMarkdownCode,
            tmp_path,
            project_dir,
            passed=False,
            issues_len=1,
        )

        issue = result.issues[0]
        tm.that(issue.file, eq="README.md")
        tm.that(issue.line, eq=content[: content.rindex("```python")].count("\n") + 1)
        tm.that(
            issue.message,
            has=FlextInfraMarkdownCodeSources.source_name("README.md", 1),
        )

    @staticmethod
    @c.Tests.MARK.parametrize("unformatted", [False, True])
    def test_code_gate_fix_preserves_docstring_findings(
        tmp_path: Path,
        *,
        unformatted: bool,
    ) -> None:
        """A completed formatter reports docstrings it cannot write back for check."""
        project_dir = u.Tests.mk_project(tmp_path, "markdown-code-fix-docstring")
        source_dir = project_dir / c.Infra.DEFAULT_SRC_DIR
        source_dir.mkdir()
        source = source_dir / "widget.py"
        example = "x=1" if unformatted else "x = 1"
        original = f'"""Widget.\n\n>>> {example}\n\n"""'
        source.write_text(original, encoding="utf-8")
        u.Tests.initialize_git_repo(project_dir)
        result = FlextInfraGatesMarkdownCode(tmp_path).fix(
            project_dir,
            m.Infra.GateContext(
                repository_root=tmp_path,
                reports_dir=tmp_path,
                apply_fixes=True,
            ),
        )
        # An unwritable docstring remains a blocking finding after repair.
        tm.that(result.result.passed, eq=not unformatted)
        tm.that(
            result.outcome,
            eq=(
                c.Infra.ToolOutcome.FINDINGS
                if unformatted
                else c.Infra.ToolOutcome.CLEAN
            ),
        )
        tm.that(result.finding_count > 0, eq=unformatted)
        tm.that(bool(result.raw_output.strip()), eq=unformatted)
        tm.that(source.read_text(encoding="utf-8"), eq=original)

    @staticmethod
    def test_code_gate_reports_unformatted_docstring_example(
        tmp_path: Path,
    ) -> None:
        """Parseable docstring examples answer to the format contract."""
        project_dir = u.Tests.mk_project(tmp_path, "markdown-code-docstring")
        source_dir = project_dir / c.Infra.DEFAULT_SRC_DIR
        source_dir.mkdir()
        (source_dir / "widget.py").write_text(
            '"""Widget.\n\n>>> x=1\n\n"""',
            encoding="utf-8",
        )

        result = u.Tests.check_gate_asserting(
            FlextInfraGatesMarkdownCode,
            tmp_path,
            project_dir,
            passed=False,
            issues_len=1,
        )

        tm.that(result.issues[0].file, eq="src/widget.py")

    @staticmethod
    def test_code_gate_keeps_examples_from_multiple_docstrings(
        tmp_path: Path,
    ) -> None:
        """A later formatted example cannot hide an earlier unformatted one."""
        project_dir = u.Tests.mk_project(tmp_path, "markdown-code-docstrings")
        source_dir = project_dir / c.Infra.DEFAULT_SRC_DIR
        source_dir.mkdir()
        (source_dir / "widget.py").write_text(
            '"""Module.\n\n>>> first=1\n\n"""\n\n'
            "def sample() -> None:\n"
            '    """Function.\n\n    >>> second = 2\n\n    """\n',
            encoding="utf-8",
        )
        u.Tests.initialize_git_repo(project_dir)
        sources = tuple(
            FlextInfraMarkdownCodeSources.docstring_sources(project_dir, None)
        )
        tm.that(len(sources), eq=2)
        tm.that(len({name for name, _, _ in sources}), eq=2)

        result = u.Tests.check_gate_asserting(
            FlextInfraGatesMarkdownCode,
            tmp_path,
            project_dir,
            passed=False,
            issues_len=1,
        )
        tm.that(result.issues[0].file, eq="src/widget.py")

    @staticmethod
    def test_code_gate_reports_prose_only_documentation_clean(
        tmp_path: Path,
    ) -> None:
        """Prose-only documentation is an examined input without embedded code."""
        project_dir = u.Tests.mk_project(tmp_path, "markdown-code-empty")
        (project_dir / "README.md").write_text("# Prose only\n", encoding="utf-8")
        u.Tests.initialize_git_repo(project_dir)
        gate = FlextInfraGatesMarkdownCode(tmp_path)

        tm.ok(gate.selected_for(project_dir, u.Tests.gate_context(project_dir)))
        result = gate.check(project_dir, u.Tests.gate_context(tmp_path))
        tm.ok(result.result.passed)
        tm.that(result.issues, empty=True)

    def test_code_gate_is_selected_with_embedded_code(self, tmp_path: Path) -> None:
        """A parseable fenced Python block selects the embedded-code gate."""
        project_dir = u.Tests.mk_project(tmp_path, "markdown-code-present")
        (project_dir / "README.md").write_text(self.FORMATTED, encoding="utf-8")
        u.Tests.initialize_git_repo(project_dir)

        tm.ok(
            FlextInfraGatesMarkdownCode(tmp_path).selected_for(
                project_dir, u.Tests.gate_context(project_dir)
            )
        )


class TestsFlextInfraMarkdownCodeHiddenPythonGate:
    """Public contract for Python hidden behind a neutral fence language."""

    HIDDEN_PYTHON = "# Test\n\n```text\ndef ready():\n  return True\n```\n"
    PROMOTED_PYTHON = "# Test\n\n```python\ndef ready():\n    return True\n```\n"
    HIDDEN_NOTEST = "# Test\n\n```text notest\ndef ready():\n  return True\n```\n"
    PROMOTED_NOTEST = "# Test\n\n```python notest\ndef ready():\n    return True\n```\n"
    TEXT_FRAGMENT = "# Test\n\n```text\nsrc/\n├── example.py\n└── target.py\n```\n"

    def test_code_gate_reports_python_hidden_behind_text_fence(
        self,
        tmp_path: Path,
    ) -> None:
        """Compiling Python under a ``text`` flag is a finding, never invisible."""
        project_dir = u.Tests.mk_project(tmp_path, "markdown-code-hidden")
        (project_dir / "README.md").write_text(self.HIDDEN_PYTHON, encoding="utf-8")
        u.Tests.initialize_git_repo(project_dir)

        result = FlextInfraGatesMarkdownCode(tmp_path).check(
            project_dir,
            u.Tests.gate_context(tmp_path),
        )

        tm.fail(result.result.passed)
        tm.that(len(result.issues), eq=1)
        tm.that(result.issues[0].message, has="hidden")

    def test_code_gate_fix_promotes_hidden_python(self, tmp_path: Path) -> None:
        """The repair pass relabels the fence and formats the block in one effect."""
        project_dir = u.Tests.mk_project(tmp_path, "markdown-code-promote")
        readme = project_dir / "README.md"
        readme.write_text(self.HIDDEN_PYTHON, encoding="utf-8")
        u.Tests.initialize_git_repo(project_dir)
        context = m.Infra.GateContext(
            repository_root=tmp_path,
            reports_dir=tmp_path,
            apply_fixes=True,
        )

        result = FlextInfraGatesMarkdownCode(tmp_path).fix(project_dir, context)

        tm.ok(result.result.passed)
        tm.that(result.outcome, eq=c.Infra.ToolOutcome.CLEAN)
        tm.that(readme.read_text(encoding="utf-8"), eq=self.PROMOTED_PYTHON)

    def test_code_gate_keeps_non_python_text_fence(
        self,
        tmp_path: Path,
    ) -> None:
        """A text fence that does not compile is prose and stays byte-identical."""
        project_dir = u.Tests.mk_project(tmp_path, "markdown-code-text-prose")
        readme = project_dir / "README.md"
        readme.write_text(self.TEXT_FRAGMENT, encoding="utf-8")
        u.Tests.initialize_git_repo(project_dir)

        result = FlextInfraGatesMarkdownCode(tmp_path).check(
            project_dir,
            u.Tests.gate_context(tmp_path),
        )

        tm.ok(result.result.passed)
        tm.that(result.issues, empty=True)
        tm.that(readme.read_text(encoding="utf-8"), eq=self.TEXT_FRAGMENT)

    def test_code_gate_fix_promotes_notest_fence_and_keeps_marker(
        self,
        tmp_path: Path,
    ) -> None:
        """A ``text notest`` fence becomes ``python notest`` and is formatted."""
        project_dir = u.Tests.mk_project(tmp_path, "markdown-code-promote-notest")
        readme = project_dir / "README.md"
        readme.write_text(self.HIDDEN_NOTEST, encoding="utf-8")
        u.Tests.initialize_git_repo(project_dir)
        context = m.Infra.GateContext(
            repository_root=tmp_path,
            reports_dir=tmp_path,
            apply_fixes=True,
        )

        result = FlextInfraGatesMarkdownCode(tmp_path).fix(project_dir, context)

        tm.ok(result.result.passed)
        tm.that(readme.read_text(encoding="utf-8"), eq=self.PROMOTED_NOTEST)


class TestsFlextInfraMarkdownCodeLintGate:
    """Public contract: the gate is the single ruff lint owner of fences."""

    UNBOUND = "# Test\n\n```python\nresult = unavailable_name()\n```\n"
    PARTIAL = "# Test\n\n```python\nimport os\n\nresult = unavailable_name()\n```\n"
    ISOLATED = (
        "# Test\n\n```python\nimport json\n```\n\n"
        "```python\nimport json\n\nprint(json.dumps({}))\n```\n"
    )
    DOCUMENTED = (
        "# Test\n\n```python\ndef ready() -> bool:\n"
        '    """Report readiness.\n\n    Returns:\n'
        '        Whether the service is ready.\n    """\n    return True\n```\n'
    )

    @staticmethod
    def test_code_gate_reports_unbound_name(tmp_path: Path) -> None:
        """A snippet cannot rely on an unseen surrounding import."""
        project_dir = u.Tests.mk_project(tmp_path, "markdown-code-unbound")
        (project_dir / "README.md").write_text(
            TestsFlextInfraMarkdownCodeLintGate.UNBOUND, encoding="utf-8"
        )

        result = u.Tests.check_gate_asserting(
            FlextInfraGatesMarkdownCode,
            tmp_path,
            project_dir,
            passed=False,
            issues_len=1,
        )

        tm.that(result.issues[0].file, eq="README.md")
        tm.that(result.issues[0].message, has="F821")

    @staticmethod
    def test_code_gate_isolates_fences(tmp_path: Path) -> None:
        """A name used by a later fence never satisfies an earlier fence."""
        project_dir = u.Tests.mk_project(tmp_path, "markdown-code-isolated")
        (project_dir / "README.md").write_text(
            TestsFlextInfraMarkdownCodeLintGate.ISOLATED, encoding="utf-8"
        )

        result = u.Tests.check_gate_asserting(
            FlextInfraGatesMarkdownCode,
            tmp_path,
            project_dir,
            passed=False,
            issues_len=1,
        )

        tm.that(
            result.issues[0].message,
            has=FlextInfraMarkdownCodeSources.source_name("README.md", 0),
        )

    @staticmethod
    def test_code_gate_ignores_snippet_only_rules(tmp_path: Path) -> None:
        """Module docstring and copyright rules do not apply to a fence."""
        project_dir = u.Tests.mk_project(tmp_path, "markdown-code-documented")
        (project_dir / "README.md").write_text(
            TestsFlextInfraMarkdownCodeLintGate.DOCUMENTED, encoding="utf-8"
        )

        _ = u.Tests.check_gate_asserting(
            FlextInfraGatesMarkdownCode,
            tmp_path,
            project_dir,
            passed=True,
            issues_len=0,
        )

    @staticmethod
    def test_code_gate_fix_repairs_lint_and_keeps_residue(tmp_path: Path) -> None:
        """The repair applies ruff's fixes; the residue still blocks the verdict."""
        project_dir = u.Tests.mk_project(tmp_path, "markdown-code-partial")
        readme = project_dir / "README.md"
        readme.write_text(TestsFlextInfraMarkdownCodeLintGate.PARTIAL, encoding="utf-8")
        u.Tests.initialize_git_repo(project_dir)
        context = m.Infra.GateContext(
            repository_root=tmp_path,
            reports_dir=tmp_path,
            apply_fixes=True,
        )

        result = FlextInfraGatesMarkdownCode(tmp_path).fix(project_dir, context)

        repaired = readme.read_text(encoding="utf-8")
        tm.that(repaired, lacks="import os")
        tm.that(repaired, has="unavailable_name()")
        tm.fail(result.result.passed)
        tm.that(len(result.issues), eq=1)
        tm.that(result.issues[0].message, has="F821")
