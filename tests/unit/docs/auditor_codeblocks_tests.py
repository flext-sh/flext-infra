"""Regression tests for docs codeblock and exported-docstring auditing.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import flext_infra
from flext_infra.docs import FlextInfraDocAuditor
from tests import c, m, p, tm, u

# Real codeblock auditing over a materialized workspace dominates this module;
# measured up to 2.09 s at load5 55 against the 2 s ordinary budget (flext-0eqr6).
pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraAuditorCodeblocks:
    """Regression tests for docs codeblock and exported-docstring auditing."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("style", "preferred", "other"),
        [("single", "'a'", '"a"'), ("double", '"a"', "'a'")],
    )
    def test_codeblocks_use_the_declared_scope_configuration(
        tmp_path: Path,
        style: str,
        preferred: str,
        other: str,
    ) -> None:
        """Audit and repair consume the target policy outside the caller's root.

        Quote style is the observable policy: it is configured by the target
        and its repair never deletes, merges or reorders example lines.
        """
        u.Tests.standalone_workspace(tmp_path)
        with (tmp_path / c.PYPROJECT_FILENAME).open("a", encoding="utf-8") as manifest:
            manifest.write(
                '[tool.ruff.lint]\nselect = ["Q"]\n'
                "[tool.ruff.lint.flake8-quotes]\n"
                f'inline-quotes = "{style}"\n',
            )
        docs = tmp_path / "docs"
        docs.mkdir()
        snippet = docs / "quotes.md"
        snippet.write_text(f"```python\nvalue = {preferred}\n```\n", encoding="utf-8")
        scope = m.Infra.DocScope(
            name="scoped-policy",
            path=tmp_path,
            report_dir=tmp_path / "reports",
        )

        tm.that(u.Infra.docs_python_codeblock_issues(scope), eq=[])
        snippet.write_text(f"```python\nvalue = {other}\n```\n", encoding="utf-8")
        tm.ok(bool(u.Infra.docs_python_codeblock_issues(scope)))

        original = snippet.read_text(encoding="utf-8")
        repaired = u.Infra.fix_python_codeblocks(scope, path=snippet, content=original)
        tm.that(repaired, eq=f"```python\nvalue = {preferred}\n```\n")
        snippet.write_text(repaired, encoding="utf-8")
        tm.that(u.Infra.docs_python_codeblock_issues(scope), eq=[])
        tm.that(
            u.Infra.fix_python_codeblocks(scope, path=snippet, content=repaired),
            eq=repaired,
        )

    @staticmethod
    def test_docs_python_codeblock_issues_ignore_snippet_only_rules(
        tmp_path: Path,
    ) -> None:
        """Test docs python codeblock issues ignore snippet only rules."""
        docs_dir = tmp_path / "docs"
        docs_dir.mkdir(parents=True, exist_ok=True)
        (docs_dir / "snippet.md").write_text(
            "```python\n"
            "def ready() -> bool:\n"
            '    """Report readiness.\n\n'
            "    Returns:\n"
            "        Whether the service is ready.\n"
            '    """\n'
            "    return True\n"
            "```\n",
            encoding="utf-8",
        )
        u.Tests.initialize_git_repo(tmp_path)
        scope = m.Infra.DocScope(
            name="test",
            path=tmp_path,
            report_dir=tmp_path / "reports",
        )

        issues = u.Infra.docs_python_codeblock_issues(scope)

        tm.that(issues, eq=[])

    @staticmethod
    def test_docs_python_codeblock_issues_report_unbound_name(
        tmp_path: Path,
    ) -> None:
        """Executable snippets cannot rely on an unseen surrounding import."""
        docs_dir = tmp_path / "docs"
        docs_dir.mkdir(parents=True, exist_ok=True)
        (docs_dir / "snippet.md").write_text(
            "```python\nresult = unavailable_name()\n```\n",
            encoding="utf-8",
        )
        u.Tests.initialize_git_repo(tmp_path)
        scope = m.Infra.DocScope(
            name="test",
            path=tmp_path,
            report_dir=tmp_path / "reports",
        )
        issues = u.Infra.docs_python_codeblock_issues(scope)
        tm.that(len(issues), eq=1)
        tm.that(issues[0].file, eq="docs/snippet.md")
        tm.that(issues[0].issue_type, eq="python_codeblock")

    @staticmethod
    def test_docs_python_codeblock_issues_isolate_fences(
        tmp_path: Path,
    ) -> None:
        """A name used by a later fence never satisfies an earlier fence."""
        docs_dir = tmp_path / "docs"
        docs_dir.mkdir(parents=True, exist_ok=True)
        (docs_dir / "isolation.md").write_text(
            "```python\n"
            "print(json.dumps({}))\n"
            "```\n\n"
            "```python\n"
            "import json\n"
            "\n"
            "print(json.dumps({}))\n"
            "```\n",
            encoding="utf-8",
        )
        u.Tests.initialize_git_repo(tmp_path)
        scope = m.Infra.DocScope(
            name="test",
            path=tmp_path,
            report_dir=tmp_path / "reports",
        )

        issues = u.Infra.docs_python_codeblock_issues(scope)

        tm.that(len(issues), eq=1)
        tm.that(issues[0].file, eq="docs/isolation.md")
        tm.that(issues[0].message, has="block #0")

    @staticmethod
    def test_docs_python_codeblock_issues_report_invalid_python(
        tmp_path: Path,
    ) -> None:
        """Test docs python codeblock issues report invalid python."""
        docs_dir = tmp_path / "docs"
        docs_dir.mkdir(parents=True, exist_ok=True)
        broken = docs_dir / "broken.md"
        broken.write_text(
            "```python\n**Happy coding!** 🚀\n```\n",
            encoding="utf-8",
        )
        u.Tests.initialize_git_repo(tmp_path)
        scope = m.Infra.DocScope(
            name="test",
            path=tmp_path,
            report_dir=tmp_path / "reports",
        )

        issues = u.Infra.docs_python_codeblock_issues(scope)

        tm.that(len(issues), eq=1)
        tm.that(issues[0].issue_type, eq="python_codeblock")
        tm.that(issues[0].file, eq="docs/broken.md")

        with flext_infra.FlextInfraTestRunner.nodes.raises(
            RuntimeError, match="Ruff could not fix"
        ):
            u.Infra.fix_python_codeblocks(
                scope, path=broken, content=broken.read_text(encoding="utf-8")
            )

    @staticmethod
    def test_scanner_excerpt_requires_non_executable_text_fence(
        tmp_path: Path,
    ) -> None:
        """Keep numbered scanner evidence intact without presenting it as Python."""
        docs_dir = tmp_path / "docs"
        docs_dir.mkdir(parents=True, exist_ok=True)
        excerpt = (
            "      157                  continue\n"
            ">>>   158              rewritten = rewrite(lines)\n"
        )
        evidence = docs_dir / "scanner-triage.md"
        evidence.write_text(f"```python\n{excerpt}```\n", encoding="utf-8")
        u.Tests.initialize_git_repo(tmp_path)
        scope = m.Infra.DocScope(
            name="test",
            path=tmp_path,
            report_dir=tmp_path / "reports",
        )

        python_issues = u.Infra.docs_python_codeblock_issues(scope)

        tm.that(len(python_issues), eq=1)
        tm.that(python_issues[0].issue_type, eq="python_codeblock")

        evidence.write_text(f"```text\n{excerpt}```\n", encoding="utf-8")

        tm.that(evidence.read_text(encoding="utf-8"), has=excerpt)
        tm.that(u.Infra.docs_python_codeblock_issues(scope), eq=[])

    @staticmethod
    def test_docstring_issues_accept_assignment_docstrings(
        tmp_path: Path,
    ) -> None:
        """Test docstring issues accept assignment docstrings."""
        package_root = tmp_path / "src" / "demo_pkg"
        package_root.mkdir(parents=True, exist_ok=True)
        (package_root / "__init__.py").write_text(
            '"""Demo package."""\n',
            encoding="utf-8",
        )
        (package_root / "lazy.py").write_text(
            '"""Lazy helpers for docs tests."""\n\n'
            "from __future__ import annotations\n\n"
            "class DemoLazy:\n"
            '    """Simple lazy holder for docs tests."""\n\n'
            "lazy = DemoLazy()\n"
            '"""Shared lazy singleton."""\n',
            encoding="utf-8",
        )

        with u.Infra.open_project(tmp_path) as rope_project:
            issues = u.Infra.docstring_issues(
                tmp_path,
                {
                    "package_name": "demo_pkg",
                    "modules": ["demo_pkg.lazy"],
                    "target_map": {"lazy": "demo_pkg.lazy"},
                },
                rope_project=rope_project,
            )

        tm.that(issues, eq=[])

    @staticmethod
    def _fence_scope(tmp_path: Path, body: str) -> p.Infra.DocScope:
        """Write one Markdown document under ``docs/``.

        Returns:
            The scope that owns the document.

        """
        docs_dir = tmp_path / "docs"
        docs_dir.mkdir(parents=True, exist_ok=True)
        (docs_dir / "snippet.md").write_text(body, encoding="utf-8")
        u.Tests.initialize_git_repo(tmp_path)
        return m.Infra.DocScope(
            name="test",
            path=tmp_path,
            report_dir=tmp_path / "reports",
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "check", ["python-fence-language", "all"]
    )
    def test_fence_language_audit_reports_hidden_python(
        tmp_path: Path,
        check: str,
    ) -> None:
        """Python behind an unlabeled fence fails the selected and ``all`` audits."""
        scope = TestsFlextInfraAuditorCodeblocks._fence_scope(
            tmp_path,
            "# Doc\n\n```\ndef ready():\n    return True\n```\n",
        )

        issues = u.Infra.docs_python_fence_language_issues(scope)
        report = FlextInfraDocAuditor().audit_scope(
            scope,
            params=m.Infra.AuditScopeParams(check=check),
        )

        tm.that(len(issues), eq=1)
        tm.that(issues[0].issue_type, eq="python_fence_language")
        tm.fail(report.passed)

    @staticmethod
    def test_fence_language_audit_keeps_prose_text_fence_clean(
        tmp_path: Path,
    ) -> None:
        """A ``text`` fence holding prose or data is not hidden Python."""
        scope = TestsFlextInfraAuditorCodeblocks._fence_scope(
            tmp_path,
            "# Doc\n\n```text\nsrc/\n└── example.py\n```\n",
        )

        report = FlextInfraDocAuditor().audit_scope(
            scope,
            params=m.Infra.AuditScopeParams(check="python-fence-language"),
        )

        tm.that(u.Infra.docs_python_fence_language_issues(scope), eq=[])
        tm.ok(report.passed)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "example",
        [
            # flext-core docs/architecture/clean-architecture.md:59
            (
                "# \u2705 Correct: application layer depends on domain + foundation\n"
                "from flext_core import FlextDispatcher, r\n"
                "\n"
                "# \u274c Forbidden: foundation pulling from application\n"
                "from flext_core import FlextDispatcher"
                "  # not allowed inside result.py\n"
            ),
            # flext-core docs/development/contributing.md:327
            (
                "# \u2705 Good - Direct imports\n"
                "from flext_core import FlextContainer\n"
                "from flext_core import FlextContext\n"
                "from flext_core import FlextDispatcher\n"
                "from flext_core import FlextModels\n"
                "from flext_core import FlextSettings\n"
                "from flext_core import d, e, h, p, r, s, t, u, x\n"
                "\n"
                "# \u274c Bad - Star imports in production code\n"
                "from flext_core import *\n"
                "\n"
                "# \u274c Bad - Relative imports in public APIs\n"
                "from .result import r, p\n"
            ),
        ],
        ids=["clean-architecture-59", "contributing-327"],
    )
    def test_documentation_examples_keep_every_line(
        tmp_path: Path,
        example: str,
    ) -> None:
        """Both real examples survive promotion and the fixer verbatim.

        Premise (flext-s2ugf.3.13): both flext-core blocks lost their import
        lines to Ruff's unused-import fix after promotion to ``python``. A
        declared ``text`` fence is never promoted (#3003); a ``python`` fence
        keeps every example line through the fixer.
        """
        scope = TestsFlextInfraAuditorCodeblocks._fence_scope(
            tmp_path,
            f"```python\n{example}```\n",
        )
        snippet = tmp_path / "docs/snippet.md"
        original = snippet.read_text(encoding="utf-8")
        declared_text = f"```text\n{example}```\n"

        promoted, count = u.Infra.docs_promote_hidden_python_fences(declared_text)
        repaired = u.Infra.fix_python_codeblocks(scope, path=snippet, content=original)

        tm.that(count, eq=0)
        tm.that(promoted, eq=declared_text)
        tm.that(repaired, eq=original)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "info", ["text", "text notest", "{.text .notest}"]
    )
    def test_promotion_keeps_declared_text_language(info: str) -> None:
        """An author-declared ``text`` fence keeps its language and markers."""
        source = f"```{info}\ndef ready():\n    return True\n```\n"

        content, count = u.Infra.docs_promote_hidden_python_fences(source)

        tm.that(count, eq=0)
        tm.that(content, eq=source)

    @staticmethod
    def test_fixer_publishes_partial_repair_and_audit_keeps_residue(
        tmp_path: Path,
    ) -> None:
        """Ruff exit 1 repairs what it can; the audit still fails on the rest."""
        scope = TestsFlextInfraAuditorCodeblocks._fence_scope(
            tmp_path,
            '```python\nresult = unavailable_name(f"x")\n```\n',
        )
        snippet = tmp_path / "docs/snippet.md"
        original = snippet.read_text(encoding="utf-8")

        repaired = u.Infra.fix_python_codeblocks(scope, path=snippet, content=original)
        snippet.write_text(repaired, encoding="utf-8")

        tm.that(repaired, has='result = unavailable_name("x")\n')
        tm.that(repaired, lacks='f"x"')
        issues = u.Infra.docs_python_codeblock_issues(scope)
        tm.that(len(issues), eq=1)
        tm.that(issues[0].issue_type, eq="python_codeblock")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("info", "promoted"),
        [
            ("tex", "python"),
            ("{.tex .notest}", "{.python .notest}"),
            ("", "python"),
        ],
    )
    def test_promotion_relabels_hidden_python_and_keeps_markers(
        info: str,
        promoted: str,
    ) -> None:
        """Every hidden-language form becomes ``python`` with its markers kept."""
        body = "def ready():\n    return True\n"

        content, count = u.Infra.docs_promote_hidden_python_fences(
            f"```{info}\n{body}```\n",
        )

        tm.that(count, eq=1)
        tm.that(content, eq=f"```{promoted}\n{body}```\n")
