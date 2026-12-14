"""Tests for FlextInfraDocAuditor — core audit and static helpers.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import flext_infra
from flext_infra.docs import FlextInfraDocAuditor
from tests import c, m, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path


class TestsFlextInfraAuditor:
    """Tests for the docs auditor and its static helpers."""

    @flext_infra.FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def auditor() -> FlextInfraDocAuditor:
        """Provide ``auditor``.

        Returns:
            The resulting ``FlextInfraDocAuditor``.

        """
        return FlextInfraDocAuditor()

    @flext_infra.FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def normalize_link() -> Callable[[str], str]:
        """Provide ``normalize_link``.

        Returns:
            The resulting ``Callable[[str], str]``.

        """

        def _normalize(value: str) -> str:
            normalized: str = u.Infra.docs_normalize_link(value)
            return normalized

        return _normalize

    @flext_infra.FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def should_skip_target() -> Callable[[str, str], bool]:
        """Provide ``should_skip_target``.

        Returns:
            The resulting ``Callable[[str, str], bool]``.

        """

        def _should_skip(link: str, target: str) -> bool:
            should_skip: bool = u.Infra.docs_should_skip_target(link, target)
            return should_skip

        return _should_skip

    @flext_infra.FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def is_external() -> Callable[[str], bool]:
        """Provide ``is_external``.

        Returns:
            The resulting ``Callable[[str], bool]``.

        """

        def _is_external(value: str) -> bool:
            external: bool = u.Infra.docs_is_external(value)
            return external

        return _is_external

    @staticmethod
    def test_valid_scope_returns_success(
        auditor: FlextInfraDocAuditor,
        tmp_path: Path,
    ) -> None:
        """Test valid scope returns success."""
        workspace = u.Tests.create_docs_workspace(tmp_path)
        result = auditor.audit(workspace)
        tm.ok(result)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "check", ["", " , , ", "links, all, unknown", "all,all"]
    )
    def test_all_selection_preserves_reports(
        auditor: FlextInfraDocAuditor,
        tmp_path: Path,
        check: str,
    ) -> None:
        """Implicit and mixed all selections preserve the full public audit output."""
        workspace = u.Tests.create_docs_workspace(tmp_path)
        scope = m.Infra.DocScope(
            name="root",
            path=workspace,
            report_dir=workspace / ".reports/docs",
        )
        baseline = auditor.audit_scope(scope, params=m.Infra.AuditScopeParams())
        summary_path = scope.report_dir / c.Infra.DOCS_AUDIT_SUMMARY_FILENAME
        report_path = scope.report_dir / c.Infra.DOCS_AUDIT_REPORT_FILENAME
        summary = summary_path.read_text(encoding=c.DEFAULT_ENCODING)
        markdown = report_path.read_text(encoding=c.DEFAULT_ENCODING)

        report = auditor.audit_scope(
            scope, params=m.Infra.AuditScopeParams(check=check)
        )

        tm.that(report.model_dump(), eq=baseline.model_dump())
        tm.that(summary_path.read_text(encoding=c.DEFAULT_ENCODING), eq=summary)
        tm.that(report_path.read_text(encoding=c.DEFAULT_ENCODING), eq=markdown)

    @staticmethod
    def test_issue_structure() -> None:
        """Test issue structure."""
        issue = m.Infra.AuditIssue(
            file="README.md",
            issue_type="broken_link",
            severity="high",
            message="Link to missing file",
        )
        tm.that(issue.file, eq="README.md")
        tm.that(issue.issue_type, eq="broken_link")
        tm.that(issue.severity, eq="high")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("projects", "check", "output_dir"),
        [
            (["test-project"], "all", ".reports/docs"),
            (["proj1", "proj2"], "all", ".reports/docs"),
            (None, "links", ".reports/docs"),
            (None, "forbidden-terms", ".reports/docs"),
            (None, "all", ".reports/docs"),
            (None, "all", "custom_output"),
        ],
    )
    def test_audit_option_variants(
        *,
        auditor: FlextInfraDocAuditor,
        tmp_path: Path,
        projects: list[str] | None,
        check: str,
        output_dir: str,
    ) -> None:
        # The command-contract check loads the governed workspace spec, whose
        # repository-local Beads configuration every real repository carries,
        # and it resolves a Git identity from the audited root. A selected
        # ``projects`` entry only matches a scope the workspace actually
        # declares, so the fixture is built by the canonical docs workspace
        # owner with exactly the declared members rather than a bare temp
        # directory that happens to carry a Beads file.
        """Test audit option variants."""
        workspace = u.Tests.create_docs_workspace(
            tmp_path,
            project_names=tuple(projects or ()),
        )
        # The output directory is resolved relative to each project root, so a
        # custom name is passed through as the relative name it is. Building an
        # absolute path here is rejected by scope resolution.
        result = auditor.audit(
            workspace,
            projects=projects,
            output_dir=output_dir,
            params=m.Infra.AuditScopeParams(check=check),
        )
        # Every variant here is a valid option combination, so the observable
        # outcome is a successful audit. Asserting "success or failure" would
        # hold whatever the runtime did and prove nothing.
        tm.ok(result)

    @staticmethod
    def test_report_frozen() -> None:
        """Test report frozen."""
        tm.that(m.Infra.DocsPhaseReport.model_config.get("frozen"), eq=True)

    @staticmethod
    def test_issue_frozen() -> None:
        """Test issue frozen."""
        tm.that(m.Infra.AuditIssue.model_config.get("frozen"), eq=True)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("raw", "expected"),
        [
            ("path/to/file.md#section", "path/to/file.md"),
            ("path/to/file.md?param=value", "path/to/file.md"),
            ("<path/to/file.md>", "path/to/file.md"),
            ("  path/to/file.md  ", "path/to/file.md"),
            ("<path/to/file.md#section?param=value>", "path/to/file.md"),
        ],
    )
    def test_normalize_link(
        normalize_link: Callable[[str], str],
        raw: str,
        expected: str,
    ) -> None:
        """Test normalize link."""
        tm.that(normalize_link(raw), eq=expected)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("text", "target", "expected"),
        [
            ("[link](https://example.com)", "https://example.com", False),
            ("[a, b]", "a", True),
            ("[a b]", "a", True),
            ("[a, b.md]", "a", False),
            ("[a/b]", "a/b", False),
        ],
    )
    def test_should_skip_target(
        *,
        should_skip_target: Callable[[str, str], bool],
        text: str,
        target: str,
        expected: bool,
    ) -> None:
        """Test should skip target."""
        tm.that(should_skip_target(text, target), eq=expected)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "scheme", sorted(c.Infra.DOCS_EXTERNAL_SCHEMES)
    )
    def test_permitted_external_schemes_are_preserved(
        *,
        is_external: Callable[[str], bool],
        scheme: str,
    ) -> None:
        """Test permitted external schemes are preserved."""
        target = (
            f"{scheme}://example.invalid"
            if scheme == c.Infra.DOCS_SECURE_WEB_SCHEME
            else f"{scheme}:payload"
        )

        tm.ok(is_external(target))

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "target",
        [
            f"{c.Infra.DOCS_INSECURE_WEB_SCHEME}://example.invalid",
            f"<{c.Infra.DOCS_INSECURE_WEB_SCHEME}://example.invalid>",
            f"{c.Infra.DOCS_INSECURE_WEB_SCHEME.upper()}://example.invalid",
        ],
    )
    def test_insecure_documentation_urls_fail_fast(
        *,
        is_external: Callable[[str], bool],
        target: str,
    ) -> None:
        """Test insecure documentation urls fail fast."""
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match="use HTTPS"
        ):
            is_external(target)

    @staticmethod
    def test_repository_paths_are_not_external(
        *,
        is_external: Callable[[str], bool],
    ) -> None:
        """Test repository paths are not external."""
        tm.fail(is_external("path/to/file.md"))
