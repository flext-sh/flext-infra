# AUTO-GENERATED FILE — Regenerate with: make check
"""Extracted facade class for docs.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, MutableMapping, Sequence
    from pathlib import Path

    from flext_infra import m, p, t


class _FlextInfraUtilitiesDocsApi:
    """Calls to ``FlextInfraUtilitiesDocsApi``."""

    @staticmethod
    def docstring_coverage(
        project_root: Path,
        contract: t.JsonMapping,
        *,
        rope_project: p.Infra.RopeProject,
    ) -> p.Infra.DocstringCoverage:
        """Aggregate docstring coverage over every public target.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsApi

        part = FlextInfraUtilitiesDocsApi
        return part.docstring_coverage(
            project_root, contract, rope_project=rope_project
        )

    @staticmethod
    def docstring_issues(
        project_root: Path,
        contract: t.JsonMapping,
        *,
        rope_project: p.Infra.RopeProject,
    ) -> Sequence[p.Infra.AuditIssue]:
        """Return audit issues for public modules and exports missing docstrings.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsApi

        part = FlextInfraUtilitiesDocsApi
        return part.docstring_issues(project_root, contract, rope_project=rope_project)

    @staticmethod
    def public_contract(
        project_root: Path,
        package_name: str,
        *,
        rope_project: p.Infra.RopeProject | None = None,
    ) -> t.JsonMapping:
        """Build the public API contract from pyproject, exports, and Rope validation.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsApi

        part = FlextInfraUtilitiesDocsApi
        return part.public_contract(
            project_root, package_name, rope_project=rope_project
        )


class _FlextInfraUtilitiesDocsAudit:
    """Calls to ``FlextInfraUtilitiesDocsAudit``."""

    @staticmethod
    def docs_audit_markdown(
        scope: p.Infra.DocScope,
        issues: Sequence[p.Infra.AuditIssue],
        docstring_coverage: p.Infra.DocstringCoverage | None = None,
    ) -> Sequence[str]:
        """Render the standard markdown audit report.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsAudit

        part = FlextInfraUtilitiesDocsAudit
        return part.docs_audit_markdown(scope, issues, docstring_coverage)

    @staticmethod
    def docs_audit_policy(scope: p.Infra.DocScope) -> p.Infra.DocsAuditPolicySpec:
        """Parse the scope's authenticated audit declaration once into its contract.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsAudit

        part = FlextInfraUtilitiesDocsAudit
        return part.docs_audit_policy(scope)

    @staticmethod
    def docs_broken_link_issues(
        scope: p.Infra.DocScope,
    ) -> Sequence[p.Infra.AuditIssue]:
        """Collect broken internal link issues in one docs scope.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsAudit

        part = FlextInfraUtilitiesDocsAudit
        return part.docs_broken_link_issues(scope)

    @staticmethod
    def docs_live_public_symbol_names(scope: p.Infra.DocScope) -> set[str]:
        """Return public symbol names that are still exported by one docs scope.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsAudit

        part = FlextInfraUtilitiesDocsAudit
        return part.docs_live_public_symbol_names(scope)

    @staticmethod
    def docs_normalize_link(target: str) -> str:
        """Strip fragments and query strings from a markdown link target.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsAudit

        part = FlextInfraUtilitiesDocsAudit
        return part.docs_normalize_link(target)

    @staticmethod
    def docs_should_skip_target(raw: str, target: str) -> bool:
        """Return whether the target should be ignored as prose, not a path.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsAudit

        part = FlextInfraUtilitiesDocsAudit
        return part.docs_should_skip_target(raw, target)

    @staticmethod
    def docs_stale_symbol_issues(
        scope: p.Infra.DocScope,
    ) -> Sequence[p.Infra.AuditIssue]:
        """Collect stale-symbol issues outside the explicit migration docs.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsAudit

        part = FlextInfraUtilitiesDocsAudit
        return part.docs_stale_symbol_issues(scope)

    @staticmethod
    def generated_api_reference_path(relative_docs_path: str) -> bool:
        """Return whether a docs path is owned by generated API reference.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsAudit

        part = FlextInfraUtilitiesDocsAudit
        return part.generated_api_reference_path(relative_docs_path)


class _FlextInfraUtilitiesDocsAuditDetectors:
    """Calls to ``FlextInfraUtilitiesDocsAuditDetectors``."""

    @staticmethod
    def docs_machine_path_issues(
        scope: p.Infra.DocScope,
        *,
        historical_evidence_files: tuple[Path, ...],
        container_home_identities: Sequence[str],
    ) -> Sequence[p.Infra.AuditIssue]:
        """Collect per-user absolute paths frozen into markdown outside the root.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsAuditDetectors

        part = FlextInfraUtilitiesDocsAuditDetectors
        return part.docs_machine_path_issues(
            scope,
            historical_evidence_files=historical_evidence_files,
            container_home_identities=container_home_identities,
        )

    @staticmethod
    def docs_placeholder_issues(
        scope: p.Infra.DocScope,
        *,
        patterns: Sequence[str],
    ) -> Sequence[p.Infra.AuditIssue]:
        """Find unfinished markers using declared lexical patterns.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsAuditDetectors

        part = FlextInfraUtilitiesDocsAuditDetectors
        return part.docs_placeholder_issues(scope, patterns=patterns)

    @staticmethod
    def docs_public_docstring_coverage(
        scope: p.Infra.DocScope,
    ) -> p.Infra.DocstringCoverage | None:
        """Aggregate docstring coverage for a project scope (None at root).

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsAuditDetectors

        part = FlextInfraUtilitiesDocsAuditDetectors
        return part.docs_public_docstring_coverage(scope)

    @staticmethod
    def docs_public_docstring_issues(
        scope: p.Infra.DocScope,
    ) -> Sequence[p.Infra.AuditIssue]:
        """Collect missing docstring issues for public exports and modules.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsAuditDetectors

        part = FlextInfraUtilitiesDocsAuditDetectors
        return part.docs_public_docstring_issues(scope)

    @staticmethod
    def docs_python_codeblock_issues(
        scope: p.Infra.DocScope,
    ) -> Sequence[p.Infra.AuditIssue]:
        """Lint embedded ``python`` fenced blocks under one docs scope.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsAuditDetectors

        part = FlextInfraUtilitiesDocsAuditDetectors
        return part.docs_python_codeblock_issues(scope)

    @staticmethod
    def docs_python_fence_language_issues(
        scope: p.Infra.DocScope,
    ) -> Sequence[p.Infra.AuditIssue]:
        """Report Python code hidden under a non-Python fence language.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsAuditDetectors

        part = FlextInfraUtilitiesDocsAuditDetectors
        return part.docs_python_fence_language_issues(scope)

    @staticmethod
    def docs_text_token_issues(
        scope: p.Infra.DocScope,
        *,
        tokens: Sequence[str],
        issue_type: str,
    ) -> Sequence[p.Infra.AuditIssue]:
        """Collect token-presence issues in the complete Markdown scope.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsAuditDetectors

        part = FlextInfraUtilitiesDocsAuditDetectors
        return part.docs_text_token_issues(scope, tokens=tokens, issue_type=issue_type)

    @staticmethod
    def generated_ownership_issues(
        scope: p.Infra.DocScope,
    ) -> Sequence[p.Infra.AuditIssue]:
        """Collect manual API pages that duplicate generated ownership.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsAuditDetectors

        part = FlextInfraUtilitiesDocsAuditDetectors
        return part.generated_ownership_issues(scope)

    @staticmethod
    def scope_boundary_issues(
        scope: p.Infra.DocScope,
    ) -> Sequence[p.Infra.AuditIssue]:
        """Collect references to excluded non-FLEXT roots in root docs.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsAuditDetectors

        part = FlextInfraUtilitiesDocsAuditDetectors
        return part.scope_boundary_issues(scope)


class _FlextInfraUtilitiesDocsBase:
    """Calls to ``FlextInfraUtilitiesDocsBase``."""

    @staticmethod
    def docs_fence_hides_python(fence: p.Cli.MarkdownFence) -> bool:
        """Return whether a non-Python fence language hides Python source.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsBase

        part = FlextInfraUtilitiesDocsBase
        return part.docs_fence_hides_python(fence)

    @staticmethod
    def docs_fence_language(fence: p.Cli.MarkdownFence) -> str:
        """Return the fence language in plain and ``attr_list`` info forms.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsBase

        part = FlextInfraUtilitiesDocsBase
        return part.docs_fence_language(fence)

    @staticmethod
    def docs_is_external(target: str) -> bool:
        """Identify documentation links with a permitted external scheme.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsBase

        part = FlextInfraUtilitiesDocsBase
        return part.docs_is_external(target)

    @staticmethod
    def docs_is_python_fence(fence: p.Cli.MarkdownFence) -> bool:
        """Select every Python fence for static validation.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsBase

        part = FlextInfraUtilitiesDocsBase
        return part.docs_is_python_fence(fence)

    @staticmethod
    def docs_is_secure_web_url(target: str) -> bool:
        """Identify HTTPS documentation links.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsBase

        part = FlextInfraUtilitiesDocsBase
        return part.docs_is_secure_web_url(target)

    @staticmethod
    def docs_output_lock_path(repository_root: Path) -> Path:
        """Locate the docs-output lock independently of the short mutation lease.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsBase

        part = FlextInfraUtilitiesDocsBase
        return part.docs_output_lock_path(repository_root)

    @staticmethod
    def docs_python_info(fence: p.Cli.MarkdownFence) -> str:
        """Return the fence info relabeled ``python``, keeping every marker.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsBase

        part = FlextInfraUtilitiesDocsBase
        return part.docs_python_info(fence)

    @staticmethod
    def docs_url_scheme(target: str) -> str:
        """Read a documentation URL scheme, rejecting insecure web links.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsBase

        part = FlextInfraUtilitiesDocsBase
        return part.docs_url_scheme(target)

    @staticmethod
    def docs_write_fmt_reports(
        scope: p.Infra.DocScope,
        *,
        items: Sequence[p.Infra.DocsPhaseItemModel],
        apply: bool,
    ) -> None:
        """Persist the standard documentation formatting reports."""
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsBase

        part = FlextInfraUtilitiesDocsBase
        part.docs_write_fmt_reports(scope, items=items, apply=apply)

    @staticmethod
    def docs_write_phase_reports(
        scope: p.Infra.DocScope,
        *,
        phase: str,
        table: p.Cli.TableRenderRequest,
        apply: bool,
    ) -> None:
        """Persist the phase summary and its corresponding Markdown report."""
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsBase

        part = FlextInfraUtilitiesDocsBase
        part.docs_write_phase_reports(scope, phase=phase, table=table, apply=apply)

    @staticmethod
    def iter_markdown_files(repository_root: Path) -> Sequence[Path]:
        """Collect Markdown files under the configured documentation scope.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsBase

        part = FlextInfraUtilitiesDocsBase
        return part.iter_markdown_files(repository_root)

    @staticmethod
    def iter_scope_markdown_files(
        scope: p.Infra.DocScope, *, policy: p.Infra.CodegenConfigSpec | None = None
    ) -> Sequence[Path]:
        """Return the governed Markdown paths for the scope.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsBase

        part = FlextInfraUtilitiesDocsBase
        return part.iter_scope_markdown_files(scope, policy=policy)

    @staticmethod
    def run_scoped(
        repository_root: Path,
        *,
        projects: Sequence[str] | None,
        output_dir: Path | str,
        handler: Callable[[p.Infra.DocScope], p.Infra.DocsPhaseReport],
    ) -> p.Result[Sequence[p.Infra.DocsPhaseReport]]:
        """Run the selected handler over the elected documentation scopes.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsBase

        part = FlextInfraUtilitiesDocsBase
        return part.run_scoped(
            repository_root, projects=projects, output_dir=output_dir, handler=handler
        )

    @staticmethod
    def scope_markdown_paths(
        scope: p.Infra.DocScope,
        candidates: Sequence[Path],
        *,
        policy: p.Infra.CodegenConfigSpec | None = None,
    ) -> Sequence[Path]:
        """Apply scope policy to already captured candidate paths.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsBase

        part = FlextInfraUtilitiesDocsBase
        return part.scope_markdown_paths(scope, candidates, policy=policy)

    @staticmethod
    def write_json_report(
        path: Path,
        payload: t.JsonValue | t.JsonPayload | t.JsonMapping,
    ) -> p.Result[bool]:
        """Write a JSON docs report with the same scratch durability.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsBase

        part = FlextInfraUtilitiesDocsBase
        return part.write_json_report(path, payload)

    @staticmethod
    def write_markdown(path: Path, lines: Sequence[str]) -> p.Result[bool]:
        """Write a Markdown docs report through the SDK file owner.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsBase

        part = FlextInfraUtilitiesDocsBase
        return part.write_markdown(path, lines)


class _FlextInfraUtilitiesDocsBuild:
    """Calls to ``FlextInfraUtilitiesDocsBuild``."""

    @staticmethod
    def docs_mkdocs_config_files(scope: p.Infra.DocScope) -> tuple[Path, ...]:
        """Return primary mkdocs.yml then optional product mkdocs.yaml.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsBuild

        part = FlextInfraUtilitiesDocsBuild
        return part.docs_mkdocs_config_files(scope)

    @staticmethod
    def docs_require_git_floor(cwd: Path) -> None:
        """Reject a Git older than the strict docs build's revision history needs.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsBuild

        part = FlextInfraUtilitiesDocsBuild
        part.docs_require_git_floor(cwd)

    @staticmethod
    def docs_run_mkdocs(scope: p.Infra.DocScope) -> p.Infra.DocsPhaseReport:
        """Run MkDocs for primary yml and optional product yaml configs.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsBuild

        part = FlextInfraUtilitiesDocsBuild
        return part.docs_run_mkdocs(scope)

    @staticmethod
    def docs_serve_mkdocs(
        scope: p.Infra.DocScope,
        *,
        dev_addr: str,
        livereload: bool,
        strict: bool,
    ) -> p.Infra.DocsPhaseReport:
        """Serve one scope through the docs engine's dev server (blocking).

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsBuild

        part = FlextInfraUtilitiesDocsBuild
        return part.docs_serve_mkdocs(
            scope, dev_addr=dev_addr, livereload=livereload, strict=strict
        )

    @staticmethod
    def docs_write_build_reports(
        scope: p.Infra.DocScope,
        report: p.Infra.DocsPhaseReport,
        *,
        process: p.Cli.ProcessOutcome | None = None,
    ) -> None:
        """Persist the build report and its optional native process outcome."""
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsBuild

        part = FlextInfraUtilitiesDocsBuild
        part.docs_write_build_reports(scope, report, process=process)


class _FlextInfraUtilitiesDocsCollection:
    """Calls to ``FlextInfraUtilitiesDocsCollection``."""

    @staticmethod
    def docs_collect_plan_files(
        repository_root: Path,
        configuration: p.Infra.PlanCollectionConfig,
        *,
        inputs: tuple[p.Cli.AtomicFileState, ...] = (),
    ) -> p.Infra.PlanCollectionBundle:
        """Capture sources before any canonical or home projection writes.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsCollection

        part = FlextInfraUtilitiesDocsCollection
        return part.docs_collect_plan_files(
            repository_root, configuration, inputs=inputs
        )

    @staticmethod
    def docs_verify_plan_collection(
        repository_root: Path,
        configuration: p.Infra.PlanCollectionConfig,
        *,
        inputs: tuple[p.Cli.AtomicFileState, ...] = (),
    ) -> bool:
        """Verify canonical evidence without collecting sources or writing output.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsCollection

        part = FlextInfraUtilitiesDocsCollection
        return part.docs_verify_plan_collection(
            repository_root, configuration, inputs=inputs
        )


class _FlextInfraUtilitiesDocsCollectionSources:
    """Calls to ``FlextInfraUtilitiesDocsCollectionSources``."""

    @staticmethod
    def collection_artifacts(
        path: Path,
        source: p.Infra.PlanCollectionSource,
        excluded_outputs: tuple[Path, ...] = (),
    ) -> tuple[p.Cli.AtomicFileState, ...]:
        """Read the plan and its same-basename companion directory.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsCollectionSources,
        )

        part = FlextInfraUtilitiesDocsCollectionSources
        return part.collection_artifacts(path, source, excluded_outputs)

    @staticmethod
    def collection_capture(
        path: Path,
        states: MutableMapping[Path, p.Cli.AtomicFileState],
    ) -> p.Cli.AtomicFileState:
        """Bind every influential read, including absence, to its first state.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsCollectionSources,
        )

        part = FlextInfraUtilitiesDocsCollectionSources
        return part.collection_capture(path, states)

    @staticmethod
    def collection_configuration_digest(
        configuration: p.Infra.PlanCollectionConfig,
    ) -> str:
        """Identify the typed associations without publishing provider roots.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsCollectionSources,
        )

        part = FlextInfraUtilitiesDocsCollectionSources
        return part.collection_configuration_digest(configuration)

    @staticmethod
    def collection_read(path: Path) -> p.Cli.AtomicFileState:
        """Capture one required regular source through the shared CAS owner.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsCollectionSources,
        )

        part = FlextInfraUtilitiesDocsCollectionSources
        return part.collection_read(path)

    @staticmethod
    def collection_revision_digest(
        artifacts: tuple[tuple[Path, p.Cli.AtomicFileState], ...],
    ) -> str:
        """Hash named plan and attachment bytes identically on collection and CI.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsCollectionSources,
        )

        part = FlextInfraUtilitiesDocsCollectionSources
        return part.collection_revision_digest(artifacts)

    @staticmethod
    def collection_revision_order(
        revision: p.Infra.PlanCollectionRevision,
    ) -> tuple[bool, str, str]:
        """Order current source references without inventing update timestamps.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsCollectionSources,
        )

        part = FlextInfraUtilitiesDocsCollectionSources
        return part.collection_revision_order(revision)

    @staticmethod
    def collection_source_files(
        root: Path,
        source: p.Infra.PlanCollectionSource,
        excluded_outputs: tuple[Path, ...] = (),
    ) -> tuple[Path, ...]:
        """Inventory physical regular files, rejecting inaccessible sources.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsCollectionSources,
        )

        part = FlextInfraUtilitiesDocsCollectionSources
        return part.collection_source_files(root, source, excluded_outputs)

    @staticmethod
    def collection_source_root(
        root: Path,
        source: p.Infra.PlanCollectionSource,
    ) -> Path:
        """Resolve a declared source without allowing lexical parent traversal.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsCollectionSources,
        )

        part = FlextInfraUtilitiesDocsCollectionSources
        return part.collection_source_root(root, source)

    @staticmethod
    def collection_source_updated(
        content: bytes,
        fields: tuple[str, ...],
    ) -> tuple[str | None, str | None]:
        """Retain explicit source precision; never promote filesystem time.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsCollectionSources,
        )

        part = FlextInfraUtilitiesDocsCollectionSources
        return part.collection_source_updated(content, fields)

    @staticmethod
    def collection_validate_patterns(source: p.Infra.PlanCollectionSource) -> None:
        """Validate declared source selectors without accessing a provider.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsCollectionSources,
        )

        part = FlextInfraUtilitiesDocsCollectionSources
        part.collection_validate_patterns(source)

    @staticmethod
    def docs_collection_manifest(
        canonical: Path,
        projection: Path | None,
        states: MutableMapping[Path, p.Cli.AtomicFileState],
    ) -> tuple[p.Infra.PlanCollectionManifest, tuple[Path, ...]]:
        """Exclude only outputs attested by the canonical generated manifest.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsCollectionSources,
        )

        part = FlextInfraUtilitiesDocsCollectionSources
        return part.docs_collection_manifest(canonical, projection, states)


class _FlextInfraUtilitiesDocsCommandContract:
    """Calls to ``FlextInfraUtilitiesDocsCommandContract``."""

    @staticmethod
    def docs_command_contract_content_issues(
        content: str,
        *,
        relative_path: str,
        effective_verbs: Sequence[p.Infra.MakeVerbSpec],
    ) -> Sequence[p.Infra.AuditIssue]:
        """Return command-contract issues from one Markdown document.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsCommandContract

        part = FlextInfraUtilitiesDocsCommandContract
        return part.docs_command_contract_content_issues(
            content, relative_path=relative_path, effective_verbs=effective_verbs
        )

    @staticmethod
    def docs_command_contract_issues(
        scope: p.Infra.DocScope,
    ) -> Sequence[p.Infra.AuditIssue]:
        """Collect live guide/standard issues through typed scope discovery.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsCommandContract

        part = FlextInfraUtilitiesDocsCommandContract
        return part.docs_command_contract_issues(scope)


class _FlextInfraUtilitiesDocsContract:
    """Calls to ``FlextInfraUtilitiesDocsContract``."""

    @staticmethod
    def contract_anchorize(text: str) -> str:
        """Use the Python-Markdown anchor algorithm consumed by MkDocs.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsContract

        part = FlextInfraUtilitiesDocsContract
        return part.contract_anchorize(text)

    @staticmethod
    def contract_build_toc(content: str) -> str:
        """Generate the managed TOC from real second- and third-level headings.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsContract

        part = FlextInfraUtilitiesDocsContract
        return part.contract_build_toc(content)

    @staticmethod
    def contract_strip_invented_toc_before_frontmatter(content: str) -> str:
        """Undo H1+TOC wrongly prepended ahead of YAML frontmatter.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsContract

        part = FlextInfraUtilitiesDocsContract
        return part.contract_strip_invented_toc_before_frontmatter(content)

    @staticmethod
    def contract_title(content: str) -> str | None:
        """Read the authored H1, excluding frontmatter and fenced examples.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsContract

        part = FlextInfraUtilitiesDocsContract
        return part.contract_title(content)

    @staticmethod
    def contract_update_toc(content: str) -> tuple[str, int]:
        """Normalize the managed table of contents in Markdown content.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsContract

        part = FlextInfraUtilitiesDocsContract
        return part.contract_update_toc(content)

    @staticmethod
    def contract_wrap_markdown(content: bytes, *, width: int) -> p.Result[bytes]:
        """Wrap the admitted body without modifying its original metadata prefix.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsContract

        part = FlextInfraUtilitiesDocsContract
        return part.contract_wrap_markdown(content, width=width)

    @staticmethod
    def docs_current_project_contract(
        project_root: Path,
        rendered_contract: t.JsonMapping,
        *,
        metadata_projection: p.Infra.CodegenFilePlan | None = None,
        source_project: p.Infra.RopeProject | None = None,
    ) -> t.JsonMapping:
        """Bind rendered API analysis to the pyproject bytes the run publishes.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsContract

        part = FlextInfraUtilitiesDocsContract
        return part.docs_current_project_contract(
            project_root,
            rendered_contract,
            metadata_projection=metadata_projection,
            source_project=source_project,
        )

    @staticmethod
    def docs_file_plan(
        project: Path,
        path: Path,
        content: bytes | None,
        *,
        desired_mode: int | None,
        inputs: tuple[p.Cli.AtomicFileState, ...] = (),
    ) -> p.Result[p.Infra.CodegenFilePlan]:
        """Plan one exact docs artifact without publishing it.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsContract

        part = FlextInfraUtilitiesDocsContract
        return part.docs_file_plan(
            project, path, content, desired_mode=desired_mode, inputs=inputs
        )

    @staticmethod
    def docs_workspace_contract(
        repository_root: Path,
        *,
        source_project: p.Infra.RopeProject | None = None,
    ) -> t.JsonMapping:
        """Return the root docs contract using root ``pyproject.toml`` metadata.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsContract

        part = FlextInfraUtilitiesDocsContract
        return part.docs_workspace_contract(
            repository_root, source_project=source_project
        )

    @staticmethod
    def docs_write_if_needed(
        path: Path,
        content: str,
        *,
        apply: bool,
    ) -> p.Infra.GeneratedFile:
        """Write generated content only when needed and allowed.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsContract

        part = FlextInfraUtilitiesDocsContract
        return part.docs_write_if_needed(path, content, apply=apply)


class _FlextInfraUtilitiesDocsFix:
    """Calls to ``FlextInfraUtilitiesDocsFix``."""

    @staticmethod
    def docs_maybe_fix_link(md_file: Path, raw_link: str) -> str | None:
        """Return a corrected link target when a simple fix is possible.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsFix

        part = FlextInfraUtilitiesDocsFix
        return part.docs_maybe_fix_link(md_file, raw_link)

    @staticmethod
    def docs_process_markdown_file(
        md_file: Path,
        *,
        content: str,
    ) -> tuple[str, p.Infra.DocsPhaseItemModel]:
        """Plan link, fence and TOC repairs without reading or writing the file.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsFix

        part = FlextInfraUtilitiesDocsFix
        return part.docs_process_markdown_file(md_file, content=content)

    @staticmethod
    def docs_promote_hidden_python_fences(content: str) -> tuple[str, int]:
        """Relabel every fence the audit reports as hidden Python.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsFix

        part = FlextInfraUtilitiesDocsFix
        return part.docs_promote_hidden_python_fences(content)

    @staticmethod
    def docs_rewrite_bare_notest(content: str, info_format: str) -> tuple[str, int]:
        """Rewrite every bare ``<lang> notest`` fence info through one format.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsFix

        part = FlextInfraUtilitiesDocsFix
        return part.docs_rewrite_bare_notest(content, info_format)

    @staticmethod
    def docs_write_fix_reports(
        scope: p.Infra.DocScope,
        *,
        items: Sequence[p.Infra.DocsPhaseItemModel],
        apply: bool,
    ) -> None:
        """Persist the standard fix summary and markdown report."""
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsFix

        part = FlextInfraUtilitiesDocsFix
        part.docs_write_fix_reports(scope, items=items, apply=apply)

    @staticmethod
    def fix_python_codeblocks(
        scope: p.Infra.DocScope,
        *,
        path: Path,
        content: str,
    ) -> str:
        """Plan fenced-code lint repairs against one captured Markdown source.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsFix

        part = FlextInfraUtilitiesDocsFix
        return part.fix_python_codeblocks(scope, path=path, content=content)


class _FlextInfraUtilitiesDocsGeneratePlan:
    """Calls to ``FlextInfraUtilitiesDocsGeneratePlan``."""

    @staticmethod
    def docs_file_plans(
        bundle: p.Infra.DocsGenerationBundle,
    ) -> p.Result[tuple[p.Infra.CodegenFilePlan, ...]]:
        """Snapshot targets from the canonical rendered artifact inventory.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsGeneratePlan

        part = FlextInfraUtilitiesDocsGeneratePlan
        return part.docs_file_plans(bundle)

    @staticmethod
    def docs_normalize_artifacts(
        artifacts: Sequence[t.Infra.DocsRenderedArtifactTuple],
    ) -> p.Result[tuple[t.Infra.DocsRenderedArtifactTuple, ...]]:
        """Validate one unique lexical owner and target without dereferencing.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsGeneratePlan

        part = FlextInfraUtilitiesDocsGeneratePlan
        return part.docs_normalize_artifacts(artifacts)


class _FlextInfraUtilitiesDocsGenerateProject:
    """Calls to ``FlextInfraUtilitiesDocsGenerateProject``."""

    @staticmethod
    def docs_project_api_artifacts(
        scope: p.Infra.DocScope,
        *,
        width: int,
        source_project: p.Infra.RopeProject | None = None,
    ) -> list[tuple[Path, str]]:
        """Render package API pages before their owning tree is pruned.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsGenerateProject

        part = FlextInfraUtilitiesDocsGenerateProject
        return part.docs_project_api_artifacts(
            scope, width=width, source_project=source_project
        )

    @staticmethod
    def docs_project_artifacts(
        scope: p.Infra.DocScope,
        *,
        repository_root: Path,
        source_project: p.Infra.RopeProject | None = None,
    ) -> p.Result[tuple[t.Infra.DocsRenderedArtifactTuple, ...]]:
        """Render the complete target inventory for one FLEXT project.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsGenerateProject

        part = FlextInfraUtilitiesDocsGenerateProject
        return part.docs_project_artifacts(
            scope, repository_root=repository_root, source_project=source_project
        )


class _FlextInfraUtilitiesDocsGenerateRoot:
    """Calls to ``FlextInfraUtilitiesDocsGenerateRoot``."""

    @staticmethod
    def docs_root_artifacts(
        repository_root: Path,
        scopes: Sequence[p.Infra.DocScope],
        *,
        source_project: p.Infra.RopeProject | None = None,
    ) -> p.Result[tuple[t.Infra.DocsRenderedArtifactTuple, ...]]:
        """Render aggregate root targets from the complete discovered project set.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsGenerateRoot

        part = FlextInfraUtilitiesDocsGenerateRoot
        return part.docs_root_artifacts(
            repository_root, scopes, source_project=source_project
        )

    @staticmethod
    def scope_artifacts(
        scope: p.Infra.DocScope,
        *,
        repository_root: Path,
        aggregate_scopes: Sequence[p.Infra.DocScope],
        source_project: p.Infra.RopeProject | None = None,
    ) -> p.Result[tuple[t.Infra.DocsRenderedArtifactTuple, ...]]:
        """Return the rendered artifact inventory for one docs scope.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsGenerateRoot

        part = FlextInfraUtilitiesDocsGenerateRoot
        return part.scope_artifacts(
            scope,
            repository_root=repository_root,
            aggregate_scopes=aggregate_scopes,
            source_project=source_project,
        )


class _FlextInfraUtilitiesDocsGenerateSources:
    """Calls to ``FlextInfraUtilitiesDocsGenerateSources``."""

    @staticmethod
    def scope_from_sources(
        scope: p.Infra.DocScope,
        *,
        metadata_projection: p.Infra.CodegenFilePlan | None = None,
        governance_source: p.Infra.CodegenBootstrapSource | None = None,
        declared_files: tuple[p.Infra.CodegenFilePlan, ...] = (),
    ) -> p.Infra.DocScope:
        """Derive scope metadata, package identity and governance owner.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsGenerateSources

        part = FlextInfraUtilitiesDocsGenerateSources
        return part.scope_from_sources(
            scope,
            metadata_projection=metadata_projection,
            governance_source=governance_source,
            declared_files=declared_files,
        )


class _FlextInfraUtilitiesDocsGithubLinks:
    """Calls to ``FlextInfraUtilitiesDocsGithubLinks``."""

    @staticmethod
    def docs_canonical_github_url(
        organization: str,
        repository: str,
        path: str,
        *,
        is_dir: bool = False,
        repository_root: Path,
    ) -> str | None:
        """Build a canonical GitHub URL for a governed repository path.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsGithubLinks

        part = FlextInfraUtilitiesDocsGithubLinks
        return part.docs_canonical_github_url(
            organization,
            repository,
            path,
            is_dir=is_dir,
            repository_root=repository_root,
        )

    @staticmethod
    def docs_expand_local_checkout(path: str) -> Path | None:
        """Expand ``~`` local_checkout paths; empty means no local check.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsGithubLinks

        part = FlextInfraUtilitiesDocsGithubLinks
        return part.docs_expand_local_checkout(path)

    @staticmethod
    def docs_github_commit_path(refpath: str) -> str | None:
        """Split a commit-pinned refpath into the path after its commit ref.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsGithubLinks

        part = FlextInfraUtilitiesDocsGithubLinks
        return part.docs_github_commit_path(refpath)

    @staticmethod
    def docs_github_governed_path(refpath: str, branch: str) -> str | None:
        """Return the path after ``branch`` when ``refpath`` starts with it.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsGithubLinks

        part = FlextInfraUtilitiesDocsGithubLinks
        return part.docs_github_governed_path(refpath, branch)

    @staticmethod
    def docs_github_link_issues(
        *,
        file: str,
        line_number: int,
        raw: str,
        target: str,
        repository_root: Path,
    ) -> Sequence[p.Infra.AuditIssue]:
        """Emit audit issues for stale or locally-missing GitHub doc URLs.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsGithubLinks

        part = FlextInfraUtilitiesDocsGithubLinks
        return part.docs_github_link_issues(
            file=file,
            line_number=line_number,
            raw=raw,
            target=target,
            repository_root=repository_root,
        )

    @staticmethod
    def docs_github_link_issues_in(
        *,
        file: str,
        line_number: int,
        raw: str,
        target: str,
        repositories: Sequence[p.Infra.DocsGithubRepoSpec],
    ) -> Sequence[p.Infra.AuditIssue]:
        """Emit audit issues against an already derived declaration set.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsGithubLinks

        part = FlextInfraUtilitiesDocsGithubLinks
        return part.docs_github_link_issues_in(
            file=file,
            line_number=line_number,
            raw=raw,
            target=target,
            repositories=repositories,
        )

    @staticmethod
    def docs_github_local_path(
        target: str,
        *,
        repository_root: Path | None = None,
        repositories: Sequence[p.Infra.DocsGithubRepoSpec] | None = None,
    ) -> Path | None:
        """Resolve a governed GitHub URL to a local checkout path when configured.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsGithubLinks

        part = FlextInfraUtilitiesDocsGithubLinks
        return part.docs_github_local_path(
            target, repository_root=repository_root, repositories=repositories
        )

    @staticmethod
    def docs_github_repo_lookup(
        organization: str,
        repository: str,
        *,
        repository_root: Path,
    ) -> p.Infra.DocsGithubRepoSpec | None:
        """Find one governed repo by organization and repository name.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsGithubLinks

        part = FlextInfraUtilitiesDocsGithubLinks
        return part.docs_github_repo_lookup(
            organization, repository, repository_root=repository_root
        )

    @staticmethod
    def docs_github_repo_lookup_in(
        repositories: Sequence[p.Infra.DocsGithubRepoSpec],
        organization: str,
        repository: str,
    ) -> p.Infra.DocsGithubRepoSpec | None:
        """Find one governed repo in an already derived declaration set.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsGithubLinks

        part = FlextInfraUtilitiesDocsGithubLinks
        return part.docs_github_repo_lookup_in(repositories, organization, repository)

    @staticmethod
    def docs_github_repos(
        repository_root: Path,
    ) -> tuple[p.Infra.DocsGithubRepoSpec, ...]:
        """Derive typed GitHub repositories from origin and .gitmodules.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsGithubLinks

        part = FlextInfraUtilitiesDocsGithubLinks
        return part.docs_github_repos(repository_root)

    @staticmethod
    def docs_parse_github_doc_url(target: str) -> t.RegexMatch | None:
        """Parse a github.com blob/tree documentation URL.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsGithubLinks

        part = FlextInfraUtilitiesDocsGithubLinks
        return part.docs_parse_github_doc_url(target)

    @staticmethod
    def docs_rewrite_github_url(
        target: str,
        *,
        repository_root: Path,
    ) -> str | None:
        """Rewrite one governed GitHub URL onto its declared form.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsGithubLinks

        part = FlextInfraUtilitiesDocsGithubLinks
        return part.docs_rewrite_github_url(target, repository_root=repository_root)

    @staticmethod
    def docs_stale_github_organizations() -> frozenset[str]:
        """Placeholder organizations that must not appear in doc URLs.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsGithubLinks

        part = FlextInfraUtilitiesDocsGithubLinks
        return part.docs_stale_github_organizations()


class _FlextInfraUtilitiesDocsGuides:
    """Calls to ``FlextInfraUtilitiesDocsGuides``."""

    @staticmethod
    def docs_guide_projection_digest(content: str) -> tuple[str | None, str]:
        """Split a member guide projection into its recorded and actual digest.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsGuides

        part = FlextInfraUtilitiesDocsGuides
        return part.docs_guide_projection_digest(content)

    @staticmethod
    def docs_make_contract_plans(
        repository_root: Path,
        declared_files: tuple[p.Infra.CodegenFilePlan, ...] = (),
    ) -> p.Result[tuple[m.Infra.CodegenFilePlan, ...]]:
        """Plan the declared catalog section against its original guide.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsGuides

        part = FlextInfraUtilitiesDocsGuides
        return part.docs_make_contract_plans(repository_root, declared_files)

    @staticmethod
    def docs_project_guide_content(
        content: str,
        project_name: str,
        guide_name: str,
        guide_url: str,
        *,
        width: int,
    ) -> str:
        """Render a member guide link page with explicit source ownership.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsGuides

        part = FlextInfraUtilitiesDocsGuides
        return part.docs_project_guide_content(
            content, project_name, guide_name, guide_url, width=width
        )

    @staticmethod
    def docs_project_guides_artifacts(
        scope: p.Infra.DocScope,
        *,
        repository_root: Path,
        width: int,
    ) -> p.Result[tuple[t.Infra.DocsRenderedArtifactTuple, ...]]:
        """Plan root-owned guide projections from the canonical guides.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsGuides

        part = FlextInfraUtilitiesDocsGuides
        return part.docs_project_guides_artifacts(
            scope, repository_root=repository_root, width=width
        )

    @staticmethod
    def docs_sanitize_internal_anchor_links(content: str) -> str:
        """Replace local Markdown links with text while retaining external links.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsGuides

        part = FlextInfraUtilitiesDocsGuides
        return part.docs_sanitize_internal_anchor_links(content)

    @staticmethod
    def docs_sealed_guide_projection(content: str) -> str:
        """Record the projection digest after the ownership header.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsGuides

        part = FlextInfraUtilitiesDocsGuides
        return part.docs_sealed_guide_projection(content)

    @staticmethod
    def docs_verify_owned_guide_projections(
        destination_root: Path,
    ) -> p.Result[tuple[t.Infra.DocsRenderedArtifactTuple, ...]]:
        """Fail closed on a member guide projection that is not generated bytes.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsGuides

        part = FlextInfraUtilitiesDocsGuides
        return part.docs_verify_owned_guide_projections(destination_root)


class _FlextInfraUtilitiesDocsRender:
    """Calls to ``FlextInfraUtilitiesDocsRender``."""

    @staticmethod
    def api_readme(
        scope: p.Infra.DocScope,
        contract: t.JsonMapping,
        modules: Sequence[str],
        *,
        width: int,
    ) -> str:
        """Return the standard API readme for a project.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsRender

        part = FlextInfraUtilitiesDocsRender
        return part.api_readme(scope, contract, modules, width=width)

    @staticmethod
    def as_string_sequence(data: t.JsonMapping, key: str) -> Sequence[str]:
        """Return one contract field as a normalized string sequence.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsRender

        part = FlextInfraUtilitiesDocsRender
        return part.as_string_sequence(data, key)

    @staticmethod
    def docs_directive_page(
        title: str,
        dotted_path: str,
        *,
        width: int,
        documentation_language: t.Infra.DocumentationLanguage = "en",
    ) -> str:
        """Return a mkdocstrings page for a module path.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsRender

        part = FlextInfraUtilitiesDocsRender
        return part.docs_directive_page(
            title,
            dotted_path,
            width=width,
            documentation_language=documentation_language,
        )

    @staticmethod
    def docs_governance_link(
        prefix: str,
        path: str,
        *,
        is_dir: bool = False,
        governance_source: p.Infra.CodegenBootstrapSource | None,
    ) -> str:
        """Return a resolvable governance link for README or project docs.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsRender

        part = FlextInfraUtilitiesDocsRender
        return part.docs_governance_link(
            prefix, path, is_dir=is_dir, governance_source=governance_source
        )

    @staticmethod
    def docs_guides_index(
        scope: p.Infra.DocScope,
        *,
        guide_paths: Sequence[Path],
        width: int,
        guide_titles: Mapping[Path, str] | None = None,
    ) -> str:
        """Index the planned guide inventory, including retained custom guides.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsRender

        part = FlextInfraUtilitiesDocsRender
        return part.docs_guides_index(
            scope, guide_paths=guide_paths, width=width, guide_titles=guide_titles
        )

    @staticmethod
    def docs_make_contract(
        make: p.Infra.MakeSpec,
    ) -> p.Result[p.Cli.AuthenticatedTemplateRender]:
        """Render the typed command catalog with its original template observations.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsRender

        part = FlextInfraUtilitiesDocsRender
        return part.docs_make_contract(make)

    @staticmethod
    def docs_markdown_line_length(tool_config: p.Infra.ToolConfigDocument) -> int:
        """Read the same prose width used by the formatter and Markdown gate.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsRender

        part = FlextInfraUtilitiesDocsRender
        return part.docs_markdown_line_length(tool_config)

    @staticmethod
    def docs_modules_index(
        scope: p.Infra.DocScope, modules: Sequence[str], *, width: int
    ) -> str:
        """Return the generated module index page for one project.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsRender

        part = FlextInfraUtilitiesDocsRender
        return part.docs_modules_index(scope, modules, width=width)

    @staticmethod
    def docs_overview_page(
        scope: p.Infra.DocScope,
        contract: t.JsonMapping,
        modules: Sequence[str],
        *,
        width: int,
    ) -> str:
        """Return the generated overview page for a project API.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsRender

        part = FlextInfraUtilitiesDocsRender
        return part.docs_overview_page(scope, contract, modules, width=width)

    @staticmethod
    def docs_project_catalog_page(
        entries: Sequence[p.Infra.DocsCatalogEntry],
        *,
        exclude_docs: Sequence[str] | None = None,
        width: int,
    ) -> str:
        """Return the generated workspace project catalog page.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsRender

        part = FlextInfraUtilitiesDocsRender
        return part.docs_project_catalog_page(
            entries, exclude_docs=exclude_docs, width=width
        )

    @staticmethod
    def docs_project_index(
        scope: p.Infra.DocScope, contract: t.JsonMapping, *, width: int
    ) -> str:
        """Return the standard ``<project>/docs/index.md`` landing page.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsRender

        part = FlextInfraUtilitiesDocsRender
        return part.docs_project_index(scope, contract, width=width)

    @staticmethod
    def docs_project_mkdocs(
        scope: p.Infra.DocScope,
        contract: t.JsonMapping,
    ) -> str:
        """Return the managed mkdocs.yml for a project scope.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsRender

        part = FlextInfraUtilitiesDocsRender
        return part.docs_project_mkdocs(scope, contract)

    @staticmethod
    def docs_project_readme(
        scope: p.Infra.DocScope, contract: t.JsonMapping, *, width: int
    ) -> str:
        """Return the canonical ``<project>/README.md`` (8-section structure).

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsRender

        part = FlextInfraUtilitiesDocsRender
        return part.docs_project_readme(scope, contract, width=width)

    @staticmethod
    def docs_rebase_patterns(
        patterns: Sequence[str], *, repository_root: Path, docs_root: Path
    ) -> Sequence[str]:
        """Rebase repository globs to a docs root using native path matching.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsRender

        part = FlextInfraUtilitiesDocsRender
        return part.docs_rebase_patterns(
            patterns, repository_root=repository_root, docs_root=docs_root
        )

    @staticmethod
    def docs_root_mkdocs(
        contract: t.JsonMapping,
        src_paths: Sequence[str] = (),
        *,
        repository_root: Path,
        documentation_language: t.Infra.DocumentationLanguage = "en",
    ) -> str:
        """Return the managed mkdocs.yml for the repository root.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsRender

        part = FlextInfraUtilitiesDocsRender
        return part.docs_root_mkdocs(
            contract,
            src_paths,
            repository_root=repository_root,
            documentation_language=documentation_language,
        )

    @staticmethod
    def docs_root_overview_page(
        contract: t.JsonMapping,
        *,
        project_count: int,
        class_counts: Sequence[p.Infra.DocsClassCount],
        width: int,
    ) -> str:
        """Return the generated root API overview page.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsRender

        part = FlextInfraUtilitiesDocsRender
        return part.docs_root_overview_page(
            contract,
            project_count=project_count,
            class_counts=class_counts,
            width=width,
        )

    @staticmethod
    def docs_root_projects_index(
        entries: Sequence[p.Infra.DocsProjectIndexEntry], *, width: int
    ) -> str:
        """Return the generated root index of per-project module pages.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsRender

        part = FlextInfraUtilitiesDocsRender
        return part.docs_root_projects_index(entries, width=width)


class _FlextInfraUtilitiesDocsScopeBuild:
    """Calls to ``FlextInfraUtilitiesDocsScopeBuild``."""

    @staticmethod
    def build_scopes(
        repository_root: Path,
        projects: Sequence[str] | None,
        output_dir: Path | str,
        *,
        include_root: bool = True,
        root_projection: p.Infra.CodegenFilePlan | None = None,
    ) -> p.Result[Sequence[p.Infra.DocScope]]:
        """Build DocScope objects for repository root and selected projects.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsScopeBuild

        part = FlextInfraUtilitiesDocsScopeBuild
        return part.build_scopes(
            repository_root,
            projects,
            output_dir,
            include_root=include_root,
            root_projection=root_projection,
        )


class _FlextInfraUtilitiesDocsScopePaths:
    """Calls to ``FlextInfraUtilitiesDocsScopePaths``."""

    @staticmethod
    def absolute_lexical(path: Path) -> Path:
        """Return an absolute lexical path without dereferencing aliases.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsScopePaths

        part = FlextInfraUtilitiesDocsScopePaths
        return part.absolute_lexical(path)

    @staticmethod
    def docs_mkdocs_config_paths(project_root: Path) -> tuple[Path, ...]:
        """Return the physical primary and product site configurations.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsScopePaths

        part = FlextInfraUtilitiesDocsScopePaths
        return part.docs_mkdocs_config_paths(project_root)

    @staticmethod
    def docs_repository_roots(
        repository_root: Path,
        extra_roots: Sequence[Path] = (),
    ) -> p.Result[tuple[Path, ...]]:
        """Return existing physical roots from one stable workspace topology.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsScopePaths

        part = FlextInfraUtilitiesDocsScopePaths
        return part.docs_repository_roots(repository_root, extra_roots)

    @staticmethod
    def physical_directory_exists(path: Path) -> bool:
        """Return presence only after descriptor-authenticated traversal.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsScopePaths

        part = FlextInfraUtilitiesDocsScopePaths
        return part.physical_directory_exists(path)

    @staticmethod
    def physical_file_exists(path: Path) -> bool:
        """Return file presence only after descriptor-authenticated inspection.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsScopePaths

        part = FlextInfraUtilitiesDocsScopePaths
        return part.physical_file_exists(path)


class _FlextInfraUtilitiesDocsScopePolicy:
    """Calls to ``FlextInfraUtilitiesDocsScopePolicy``."""

    @staticmethod
    def classify_project_from_meta(project_name: str, docs_meta: t.JsonMapping) -> str:
        """Classify a project using pre-loaded docs metadata (avoids re-parsing).

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsScopePolicy

        part = FlextInfraUtilitiesDocsScopePolicy
        return part.classify_project_from_meta(project_name, docs_meta)

    @staticmethod
    def config_path(repository_root: Path) -> Path:
        """Return the minimal docs policy settings path.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsScopePolicy

        part = FlextInfraUtilitiesDocsScopePolicy
        return part.config_path(repository_root)

    @staticmethod
    def excluded_doc_paths(
        project_root: Path,
        relative_paths: Sequence[Path],
        *,
        policy: p.Infra.CodegenConfigSpec | None = None,
    ) -> frozenset[Path]:
        """Return the docs-relative paths codegen excludes from physical copy.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsScopePolicy

        part = FlextInfraUtilitiesDocsScopePolicy
        return part.excluded_doc_paths(project_root, relative_paths, policy=policy)

    @staticmethod
    def excluded_roots(
        repository_root: Path,
        *,
        source_project: p.Infra.RopeProject | None = None,
    ) -> t.Infra.StrSet:
        """Return every explicitly excluded root directory.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsScopePolicy

        part = FlextInfraUtilitiesDocsScopePolicy
        return part.excluded_roots(repository_root, source_project=source_project)

    @staticmethod
    def governed_project(project_name: str, repository_root: Path) -> bool:
        """Return whether a project belongs to the governed FLEXT docs scope.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsScopePolicy

        part = FlextInfraUtilitiesDocsScopePolicy
        return part.governed_project(project_name, repository_root)

    @staticmethod
    def load_config(
        repository_root: Path,
        *,
        source_project: p.Infra.RopeProject | None = None,
    ) -> t.JsonMapping:
        """Load the minimal docs policy settings if present.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsScopePolicy

        part = FlextInfraUtilitiesDocsScopePolicy
        return part.load_config(repository_root, source_project=source_project)

    @staticmethod
    def project_docs_meta(project_root: Path) -> t.JsonMapping:
        """Return optional ``tool.flext.docs`` metadata from a project pyproject.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsScopePolicy

        part = FlextInfraUtilitiesDocsScopePolicy
        return part.project_docs_meta(project_root)

    @staticmethod
    def required_project_files() -> Sequence[str]:
        """Return the required standard docs contract for FLEXT projects.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsScopePolicy

        part = FlextInfraUtilitiesDocsScopePolicy
        return part.required_project_files()


class _FlextInfraUtilitiesDocsScopeProjects:
    """Calls to ``FlextInfraUtilitiesDocsScopeProjects``."""

    @staticmethod
    def discover_projects(
        repository_root: Path,
        *,
        source_project: p.Infra.RopeProject | None = None,
    ) -> p.Result[Sequence[p.Infra.ProjectInfo]]:
        """Discover the root or projects declared by its own ``.gitmodules``.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsScopeProjects

        part = FlextInfraUtilitiesDocsScopeProjects
        return part.discover_projects(repository_root, source_project=source_project)

    @staticmethod
    def project_info_for_entry(
        entry: Path,
        *,
        workspace_declared_repositories: frozenset[Path],
        source_project: p.Infra.RopeProject | None = None,
    ) -> p.Infra.ProjectInfo | None:
        """Build one canonical project descriptor for one discovered project root.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsScopeProjects

        part = FlextInfraUtilitiesDocsScopeProjects
        return part.project_info_for_entry(
            entry,
            workspace_declared_repositories=workspace_declared_repositories,
            source_project=source_project,
        )

    @staticmethod
    def resolve_projects(
        repository_root: Path,
        names: Sequence[str],
    ) -> p.Result[Sequence[p.Infra.ProjectInfo]]:
        """Resolve project names through repository-local topology only.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsScopeProjects

        part = FlextInfraUtilitiesDocsScopeProjects
        return part.resolve_projects(repository_root, names)

    @staticmethod
    def workspace_declared_repository_path_set(
        repository_root: Path,
        *,
        source_project: p.Infra.RopeProject | None = None,
    ) -> frozenset[Path]:
        """Return lexical subprojects freshly read from this root's manifest.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsScopeProjects

        part = FlextInfraUtilitiesDocsScopeProjects
        return part.workspace_declared_repository_path_set(
            repository_root, source_project=source_project
        )


class _FlextInfraUtilitiesDocsScopeState:
    """Calls to ``FlextInfraUtilitiesDocsScopeState``."""

    @staticmethod
    def docs_documentation_language(
        docs_meta: t.JsonMapping,
    ) -> t.Infra.DocumentationLanguage:
        """Validate the project declaration's documentation-language projection.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsScopeState

        part = FlextInfraUtilitiesDocsScopeState
        return part.docs_documentation_language(docs_meta)

    @staticmethod
    def is_curated_docs_scope(scope: p.Infra.DocScope) -> bool:
        """Identify an explicitly selected site without project metadata.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsScopeState

        part = FlextInfraUtilitiesDocsScopeState
        return part.is_curated_docs_scope(scope)

    @staticmethod
    def project_state(
        project_root: Path,
        *,
        metadata_projection: p.Infra.CodegenFilePlan | None = None,
        source_project: p.Infra.RopeProject | None = None,
    ) -> p.Infra.ProjectPyprojectState:
        """Return the shared state of the live or projected pyproject bytes.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsScopeState

        part = FlextInfraUtilitiesDocsScopeState
        return part.project_state(
            project_root,
            metadata_projection=metadata_projection,
            source_project=source_project,
        )

    @staticmethod
    def scope_enabled(docs_meta: t.JsonMapping) -> bool:
        """Return the ``enabled`` docs-scope flag for pre-loaded metadata.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsScopeState

        part = FlextInfraUtilitiesDocsScopeState
        return part.scope_enabled(docs_meta)


class _FlextInfraUtilitiesDocsValidate:
    """Calls to ``FlextInfraUtilitiesDocsValidate``."""

    @staticmethod
    def contract_messages(scope: p.Infra.DocScope) -> Sequence[str]:
        """Return public API contract problems for one governed project scope.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsValidate

        part = FlextInfraUtilitiesDocsValidate
        return part.contract_messages(scope)

    @staticmethod
    def docs_extract_required_skills(
        payload: t.JsonPayload | Mapping[str, t.JsonValue],
    ) -> p.Result[t.JsonList]:
        """Extract the configured required skills list from architecture settings.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsValidate

        part = FlextInfraUtilitiesDocsValidate
        return part.docs_extract_required_skills(payload)

    @staticmethod
    def docs_has_adr_reference(skill_path: Path) -> bool:
        """Return whether a skill file contains an ADR reference.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsValidate

        part = FlextInfraUtilitiesDocsValidate
        return part.docs_has_adr_reference(skill_path)

    @staticmethod
    def docs_load_required_skills(repository_root: Path) -> p.Result[Sequence[str]]:
        """Load the required skills list from the architecture settings.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsValidate

        part = FlextInfraUtilitiesDocsValidate
        return part.docs_load_required_skills(repository_root)

    @staticmethod
    def docs_missing_required_paths(scope: p.Infra.DocScope) -> Sequence[str]:
        """Return required docs paths that are still missing from one scope.

        The part documents the rest.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsValidate

        part = FlextInfraUtilitiesDocsValidate
        return part.docs_missing_required_paths(scope)

    @staticmethod
    def docs_write_todo(scope: p.Infra.DocScope, *, apply_mode: bool) -> p.Result[bool]:
        """Write the standard ``TODOS.md`` helper file when requested.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsValidate

        part = FlextInfraUtilitiesDocsValidate
        return part.docs_write_todo(scope, apply_mode=apply_mode)

    @staticmethod
    def docs_write_validate_reports(
        scope: p.Infra.DocScope,
        report: p.Infra.DocsPhaseReport,
    ) -> None:
        """Persist the standard validate summary and markdown report."""
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsValidate

        part = FlextInfraUtilitiesDocsValidate
        part.docs_write_validate_reports(scope, report)


class FlextInfraUtilitiesDocs(
    _FlextInfraUtilitiesDocsApi,
    _FlextInfraUtilitiesDocsAudit,
    _FlextInfraUtilitiesDocsAuditDetectors,
    _FlextInfraUtilitiesDocsBase,
    _FlextInfraUtilitiesDocsBuild,
    _FlextInfraUtilitiesDocsCollection,
    _FlextInfraUtilitiesDocsCollectionSources,
    _FlextInfraUtilitiesDocsCommandContract,
    _FlextInfraUtilitiesDocsContract,
    _FlextInfraUtilitiesDocsFix,
    _FlextInfraUtilitiesDocsGeneratePlan,
    _FlextInfraUtilitiesDocsGenerateProject,
    _FlextInfraUtilitiesDocsGenerateRoot,
    _FlextInfraUtilitiesDocsGenerateSources,
    _FlextInfraUtilitiesDocsGithubLinks,
    _FlextInfraUtilitiesDocsGuides,
    _FlextInfraUtilitiesDocsRender,
    _FlextInfraUtilitiesDocsScopeBuild,
    _FlextInfraUtilitiesDocsScopePaths,
    _FlextInfraUtilitiesDocsScopePolicy,
    _FlextInfraUtilitiesDocsScopeProjects,
    _FlextInfraUtilitiesDocsScopeState,
    _FlextInfraUtilitiesDocsValidate,
):
    """Facade for docs."""


__all__: list[str] = ["FlextInfraUtilitiesDocs"]
