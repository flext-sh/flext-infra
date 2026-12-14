"""Audit helpers for docs services.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import re
from collections.abc import MutableSequence, Sequence
from typing import TYPE_CHECKING

from flext_cli import u

import flext_infra
from flext_infra import p
from flext_infra._utilities import _docs
from flext_infra._utilities._docs import (
    FlextInfraUtilitiesDocsAuditDetectors,
    FlextInfraUtilitiesDocsCommandContract,
)

if TYPE_CHECKING:
    from pathlib import Path


class FlextInfraUtilitiesDocsAudit(
    FlextInfraUtilitiesDocsAuditDetectors,
    FlextInfraUtilitiesDocsCommandContract,
):
    """Reusable audit helpers exposed through ``u.Infra``."""

    @staticmethod
    def docs_normalize_link(target: str) -> str:
        """Strip fragments and query strings from a markdown link target.

        Returns:
            The resulting ``str``.

        """
        value = target.strip()
        if value.startswith("<") and value.endswith(">"):
            value = value[1:-1].strip()
        return value.split("#", maxsplit=1)[0].split("?", maxsplit=1)[0]

    @staticmethod
    def docs_should_skip_target(raw: str, target: str) -> bool:
        """Return whether the target should be ignored as prose, not a path.

        Returns:
            Whether the target should be ignored as prose, not a path.

        """
        if _docs.FlextInfraUtilitiesDocsBase.docs_is_secure_web_url(target):
            return False
        looks_like_prose = ".md" not in raw and "/" not in raw
        return looks_like_prose and ("," in raw or " " in raw)

    @staticmethod
    def docs_audit_policy(scope: p.Infra.DocScope) -> p.Infra.DocsAuditPolicySpec:
        """Parse the scope's authenticated audit declaration once into its contract.

        Returns:
            The resulting ``m.Infra.DocsAuditPolicySpec``.

        """
        # Why: the scope's own declared `repository_root` (not a `.parent`
        # heuristic) owns docs policy resolution — a workspace-root project
        # scope IS its own repository root, and only a genuine member-project
        # scope carries a `repository_root_override` set at scope build time.

        payload = _docs.FlextInfraUtilitiesDocsScope.load_config(scope.repository_root)
        return flext_infra.m.Infra.DocsAuditPolicySpec.model_validate(
            payload.get("audit", {})
        )

    @staticmethod
    def generated_api_reference_path(relative_docs_path: str) -> bool:
        """Return whether a docs path is owned by generated API reference.

        Returns:
            Whether a docs path is owned by generated API reference.

        """
        return relative_docs_path.startswith(
            "api-reference/generated/",
        ) and relative_docs_path.endswith(".md")

    @staticmethod
    def docs_live_public_symbol_names(scope: p.Infra.DocScope) -> set[str]:
        """Return public symbol names that are still exported by one docs scope.

        Returns:
            Public symbol names that are still exported by one docs scope.

        """
        if not scope.package_name:
            return set()
        contract = _docs.FlextInfraUtilitiesDocsApi.public_contract(
            scope.path,
            scope.package_name,
        )
        names: set[str] = set()
        for key in ("exports", "public_symbols"):
            value = contract.get(key)
            if not isinstance(value, list):
                continue
            names.update(item for item in value if isinstance(item, str))
        return names

    @staticmethod
    def _link_issue(
        issues: MutableSequence[p.Infra.AuditIssue],
        md_file: Path,
        rel: str,
        link: p.Cli.MarkdownLink,
        *,
        repositories: Sequence[p.Infra.DocsGithubRepoSpec] | None = None,
    ) -> None:
        """Append one issue for a single link target when it violates policy."""
        raw = link.target
        number = link.line
        target = FlextInfraUtilitiesDocsAudit.docs_normalize_link(raw)
        if re.match(
            flext_infra.config.Infra.codegen.make.docs.cross_project_relative_link_pattern,
            target,
        ):
            issues.append(
                flext_infra.m.Infra.AuditIssue(
                    file=rel,
                    issue_type="cross_project_relative_link",
                    severity="high",
                    message=(
                        f"line {number}: cross-project links require an "
                        f"absolute repository URL -> {raw}"
                    ),
                ),
            )
            return
        if not target or target.startswith("#"):
            return
        if _docs.FlextInfraUtilitiesDocsBase.docs_is_external(target):
            issues.extend(
                _docs.FlextInfraUtilitiesDocsGithubLinks.docs_github_link_issues_in(
                    file=rel,
                    line_number=number,
                    raw=raw,
                    target=target,
                    repositories=repositories or (),
                ),
            )
            return
        if FlextInfraUtilitiesDocsAudit.docs_should_skip_target(raw, target):
            return
        if not (md_file.parent / target).resolve().exists():
            issues.append(
                flext_infra.m.Infra.AuditIssue(
                    file=rel,
                    issue_type="broken_link",
                    severity="high",
                    message=f"line {number}: target not found -> {raw}",
                ),
            )

    @staticmethod
    def _scan_broken_links(
        content: str,
        md_file: Path,
        rel: str,
        issues: MutableSequence[p.Infra.AuditIssue],
        *,
        repositories: Sequence[p.Infra.DocsGithubRepoSpec] | None = None,
    ) -> None:
        """Check every parsed link and image destination of one markdown file."""
        for link in u.Cli.markdown_links(content):
            FlextInfraUtilitiesDocsAudit._link_issue(
                issues,
                md_file,
                rel,
                link,
                repositories=repositories,
            )

    @staticmethod
    def docs_broken_link_issues(
        scope: p.Infra.DocScope,
    ) -> Sequence[p.Infra.AuditIssue]:
        """Collect broken internal link issues in one docs scope.

        Returns:
            The resulting ``Sequence[p.Infra.AuditIssue]``.

        """
        issues: MutableSequence[p.Infra.AuditIssue] = []
        repositories: Sequence[p.Infra.DocsGithubRepoSpec] | None = None
        for md_file in (_docs.FlextInfraUtilitiesDocsBase).iter_scope_markdown_files(
            scope
        ):
            rel = md_file.relative_to(scope.path).as_posix()
            content = md_file.read_text(
                encoding=flext_infra.c.DEFAULT_ENCODING,
                errors=flext_infra.c.Infra.IGNORE,
            )
            if repositories is None and "github.com/" in content:
                # The governed declaration set is a scope fact, not a link
                # fact: deriving it per GitHub URL re-runs Git and codegen
                # policy resolution for every link on every page.
                repositories = (
                    _docs.FlextInfraUtilitiesDocsGithubLinks
                ).docs_github_repos(scope.path)
            FlextInfraUtilitiesDocsAudit._scan_broken_links(
                content,
                md_file,
                rel,
                issues,
                repositories=repositories,
            )
        return issues

    @staticmethod
    def docs_stale_symbol_issues(
        scope: p.Infra.DocScope,
    ) -> Sequence[p.Infra.AuditIssue]:
        """Collect stale-symbol issues outside the explicit migration docs.

        Returns:
            The resulting ``Sequence[p.Infra.AuditIssue]``.

        """
        policy = FlextInfraUtilitiesDocsAudit.docs_audit_policy(scope)
        tokens = policy.stale_symbols
        exempt_paths = set(policy.stale_symbol_exempt_paths)
        issues: MutableSequence[p.Infra.AuditIssue] = []
        if not tokens:
            return issues
        live_public_symbols = (
            FlextInfraUtilitiesDocsAudit.docs_live_public_symbol_names(scope)
        )
        for md_file in (_docs.FlextInfraUtilitiesDocsBase).iter_scope_markdown_files(
            scope
        ):
            rel = md_file.relative_to(
                scope.path / flext_infra.c.Infra.DIR_DOCS
            ).as_posix()
            if rel in exempt_paths:
                continue
            is_generated_api_reference = (
                FlextInfraUtilitiesDocsAudit.generated_api_reference_path(rel)
            )
            text = md_file.read_text(
                encoding=flext_infra.c.DEFAULT_ENCODING,
                errors=flext_infra.c.Infra.IGNORE,
            )
            for token in tokens:
                if token not in text:
                    continue
                if is_generated_api_reference and token in live_public_symbols:
                    continue
                issues.append(
                    flext_infra.m.Infra.AuditIssue(
                        file=md_file.relative_to(scope.path).as_posix(),
                        issue_type="stale_symbol",
                        severity="medium",
                        message=f"contains `{token}`",
                    ),
                )
        return issues

    @staticmethod
    def docs_audit_markdown(
        scope: p.Infra.DocScope,
        issues: Sequence[p.Infra.AuditIssue],
        docstring_coverage: p.Infra.DocstringCoverage | None = None,
    ) -> Sequence[str]:
        """Render the standard markdown audit report.

        Returns:
            The resulting ``Sequence[str]``.

        """
        metric_lines: MutableSequence[str] = []
        if docstring_coverage is not None:
            metric_lines.append(
                "Docstring coverage: "
                f"{docstring_coverage.percent}% "
                f"({docstring_coverage.documented}/{docstring_coverage.checked})",
            )
        return [
            "# Docs Audit Report",
            "",
            f"Scope: {scope.name}",
            (
                f"Files scanned: "
                f"{len((_docs.FlextInfraUtilitiesDocsBase).iter_scope_markdown_files(scope))}"
            ),
            f"Issues: {len(issues)}",
            *metric_lines,
            "",
            "| file | type | severity | message |",
            "| --- | --- | --- | --- |",
            *[
                f"| {issue.file} | {issue.issue_type} | {issue.severity} "
                f"| {issue.message} |"
                for issue in issues
            ],
        ]


__all__: list[str] = ["FlextInfraUtilitiesDocsAudit"]
