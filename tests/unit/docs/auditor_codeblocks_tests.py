"""Regression tests for docs codeblock and exported-docstring auditing.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_infra.docs import FlextInfraDocAuditor
from tests import c, m, tm, u

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraAuditorCodeblocks:
    """Regression tests for docs codeblock and exported-docstring auditing."""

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
    def _fence_scope(tmp_path: Path, body: str) -> m.Infra.DocScope:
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
    @c.Tests.MARK.parametrize("check", ["python-fence-language", "all"])
    def test_fence_language_audit_reports_hidden_python(
        tmp_path: Path,
        check: str,
    ) -> None:
        """Python behind a ``text`` fence fails the selected and ``all`` audits."""
        scope = TestsFlextInfraAuditorCodeblocks._fence_scope(
            tmp_path,
            "# Doc\n\n```text\ndef ready():\n    return True\n```\n",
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
    @c.Tests.MARK.parametrize(
        ("info", "promoted"),
        [
            ("text notest", "python notest"),
            ("{.text .notest}", "{.python .notest}"),
            ("tex", "python"),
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
