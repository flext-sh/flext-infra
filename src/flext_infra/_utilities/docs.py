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

        ``percent`` is computed here (behavior lives in ``u``); the model is a
        declaration-only payload.

        Returns:
            The resulting ``m.Infra.DocstringCoverage``.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsApi as Part

        return Part.docstring_coverage(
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

        Returns:
            Audit issues for public modules and exports missing docstrings.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsApi as Part

        return Part.docstring_issues(project_root, contract, rope_project=rope_project)

    @staticmethod
    def public_contract(
        project_root: Path,
        package_name: str,
        *,
        rope_project: p.Infra.RopeProject | None = None,
    ) -> t.JsonMapping:
        """Build the public API contract from pyproject, exports, and Rope validation.

        Returns:
            The resulting ``t.JsonMapping``.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsApi as Part

        return Part.public_contract(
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
            The resulting ``Sequence[str]``.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsAudit as Part

        return Part.docs_audit_markdown(scope, issues, docstring_coverage)

    @staticmethod
    def docs_audit_policy(scope: p.Infra.DocScope) -> p.Infra.DocsAuditPolicySpec:
        """Parse the scope's authenticated audit declaration once into its contract.

        Returns:
            The resulting ``m.Infra.DocsAuditPolicySpec``.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsAudit as Part

        return Part.docs_audit_policy(scope)

    @staticmethod
    def docs_broken_link_issues(
        scope: p.Infra.DocScope,
    ) -> Sequence[p.Infra.AuditIssue]:
        """Collect broken internal link issues in one docs scope.

        Returns:
            The resulting ``Sequence[p.Infra.AuditIssue]``.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsAudit as Part

        return Part.docs_broken_link_issues(scope)

    @staticmethod
    def docs_live_public_symbol_names(scope: p.Infra.DocScope) -> set[str]:
        """Return public symbol names that are still exported by one docs scope.

        Returns:
            Public symbol names that are still exported by one docs scope.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsAudit as Part

        return Part.docs_live_public_symbol_names(scope)

    @staticmethod
    def docs_normalize_link(target: str) -> str:
        """Strip fragments and query strings from a markdown link target.

        Returns:
            The resulting ``str``.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsAudit as Part

        return Part.docs_normalize_link(target)

    @staticmethod
    def docs_should_skip_target(raw: str, target: str) -> bool:
        """Return whether the target should be ignored as prose, not a path.

        Returns:
            Whether the target should be ignored as prose, not a path.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsAudit as Part

        return Part.docs_should_skip_target(raw, target)

    @staticmethod
    def docs_stale_symbol_issues(
        scope: p.Infra.DocScope,
    ) -> Sequence[p.Infra.AuditIssue]:
        """Collect stale-symbol issues outside the explicit migration docs.

        Returns:
            The resulting ``Sequence[p.Infra.AuditIssue]``.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsAudit as Part

        return Part.docs_stale_symbol_issues(scope)

    @staticmethod
    def generated_api_reference_path(relative_docs_path: str) -> bool:
        """Return whether a docs path is owned by generated API reference.

        Returns:
            Whether a docs path is owned by generated API reference.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsAudit as Part

        return Part.generated_api_reference_path(relative_docs_path)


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

        A path rooted at one operator's home binds the document to one
        machine. The detector inverts the ownership question: a matched
        ``/home/<user>`` or ``/Users/<user>`` path is only documentation
        when it points inside this checkout (the checkout's own declared
        location) or at a container/CI identity whose home the declared
        docs-audit contract owns as an image contract
        (``container_home_identities``). Everything else is a machine-local
        leak. Only exact declared dated evidence files retain the observed
        machine path.

        Returns:
            The resulting ``Sequence[p.Infra.AuditIssue]``.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsAuditDetectors as Part,
        )

        return Part.docs_machine_path_issues(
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
            The resulting ``Sequence[p.Infra.AuditIssue]``.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsAuditDetectors as Part,
        )

        return Part.docs_placeholder_issues(scope, patterns=patterns)

    @staticmethod
    def docs_public_docstring_coverage(
        scope: p.Infra.DocScope,
    ) -> p.Infra.DocstringCoverage | None:
        """Aggregate docstring coverage for a project scope (None at root).

        Returns:
            The resulting ``m.Infra.DocstringCoverage | None``.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsAuditDetectors as Part,
        )

        return Part.docs_public_docstring_coverage(scope)

    @staticmethod
    def docs_public_docstring_issues(
        scope: p.Infra.DocScope,
    ) -> Sequence[p.Infra.AuditIssue]:
        """Collect missing docstring issues for public exports and modules.

        Returns:
            The resulting ``Sequence[p.Infra.AuditIssue]``.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsAuditDetectors as Part,
        )

        return Part.docs_public_docstring_issues(scope)

    @staticmethod
    def docs_python_codeblock_issues(
        scope: p.Infra.DocScope,
    ) -> Sequence[p.Infra.AuditIssue]:
        """Lint embedded ``python`` fenced blocks under one docs scope.

        Captures every ``python`` fenced block via ``u.Infra.docs_is_python_fence``
        and gates the complete capture in one native ``ruff check`` invocation
        over one temporary file per fence. Every fence keeps its own file, so a
        symbol defined in one block never satisfies another block, while the
        scope pays one interpreter and project-config load instead of one per
        fence. Failures land as ``m.Infra.AuditIssue`` records flowing through
        the standard audit report pipeline.

        Returns:
            The resulting ``Sequence[p.Infra.AuditIssue]``.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsAuditDetectors as Part,
        )

        return Part.docs_python_codeblock_issues(scope)

    @staticmethod
    def docs_python_fence_language_issues(
        scope: p.Infra.DocScope,
    ) -> Sequence[p.Infra.AuditIssue]:
        """Report Python code hidden under a non-Python fence language.

        A block written as Python is Python. Tagging it ``text`` (or a
        malformed language such as ````` `python``) removes it from every
        execution, format and lint check; this detector makes that hiding
        visible so the block is retagged with its real language. Only
        candidate languages are inspected: ``text``, an empty info string and
        malformed variants that name Python, never legitimate ``bash``,
        ``yaml`` or diagram fences.

        Returns:
            The resulting ``Sequence[p.Infra.AuditIssue]``.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsAuditDetectors as Part,
        )

        return Part.docs_python_fence_language_issues(scope)

    @staticmethod
    def docs_text_token_issues(
        scope: p.Infra.DocScope,
        *,
        tokens: Sequence[str],
        issue_type: str,
    ) -> Sequence[p.Infra.AuditIssue]:
        """Collect token-presence issues in the complete Markdown scope.

        Returns:
            The resulting ``Sequence[p.Infra.AuditIssue]``.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsAuditDetectors as Part,
        )

        return Part.docs_text_token_issues(scope, tokens=tokens, issue_type=issue_type)

    @staticmethod
    def generated_ownership_issues(
        scope: p.Infra.DocScope,
    ) -> Sequence[p.Infra.AuditIssue]:
        """Collect manual API pages that duplicate generated ownership.

        Returns:
            The resulting ``Sequence[p.Infra.AuditIssue]``.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsAuditDetectors as Part,
        )

        return Part.generated_ownership_issues(scope)

    @staticmethod
    def scope_boundary_issues(
        scope: p.Infra.DocScope,
    ) -> Sequence[p.Infra.AuditIssue]:
        """Collect references to excluded non-FLEXT roots in root docs.

        A mention counts only when the excluded root appears as a path
        reference: the token followed by a path separator. Bare prose uses
        of the token (an English word, a brand name, an identifier suffix
        like ``example-org``) are not directory references and never
        were.

        Returns:
            The resulting ``Sequence[p.Infra.AuditIssue]``.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsAuditDetectors as Part,
        )

        return Part.scope_boundary_issues(scope)


class _FlextInfraUtilitiesDocsBase:
    """Calls to ``FlextInfraUtilitiesDocsBase``."""

    @staticmethod
    def docs_fence_hides_python(fence: p.Cli.MarkdownFence) -> bool:
        """Return whether a non-Python fence language hides Python source.

        A missing language, the ``tex`` typo or a malformed variant naming
        Python removes a block from every format, lint and execution gate. A
        declared ``text`` fence is the author's choice and is never relabeled.
        The body counts as Python only when it parses and declares Python
        behavior (import, function or class), never for prose or data.

        Returns:
            Whether the fence must carry the ``python`` language.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsBase as Part

        return Part.docs_fence_hides_python(fence)

    @staticmethod
    def docs_fence_language(fence: p.Cli.MarkdownFence) -> str:
        """Return the fence language in plain and ``attr_list`` info forms.

        ``{.python .notest}`` and ``python notest`` name the same language;
        the ``attr_list`` class prefix never hides a fence from its gates.

        Returns:
            The language without the ``{.`` attribute-list prefix.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsBase as Part

        return Part.docs_fence_language(fence)

    @staticmethod
    def docs_is_external(target: str) -> bool:
        """Identify documentation links with a permitted external scheme.

        Returns:
            The resulting ``bool``.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsBase as Part

        return Part.docs_is_external(target)

    @staticmethod
    def docs_is_python_fence(fence: p.Cli.MarkdownFence) -> bool:
        """Select every Python fence for static validation.

        The ``notest`` marker opts a fence out of execution by the pytest
        Markdown collector; it never opts it out of syntax, format or lint
        validation. A fence is Python and is governed here by its language
        alone, so code cannot hide behind a flag.

        Returns:
            The resulting ``bool``.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsBase as Part

        return Part.docs_is_python_fence(fence)

    @staticmethod
    def docs_is_secure_web_url(target: str) -> bool:
        """Identify HTTPS documentation links.

        Returns:
            The resulting ``bool``.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsBase as Part

        return Part.docs_is_secure_web_url(target)

    @staticmethod
    def docs_output_lock_path(repository_root: Path) -> Path:
        """Locate the docs-output lock independently of the short mutation lease.

        The parent plan validates the observed physical chain only. The native
        SDK lock factory creates an absent metadata parent before acquisition;
        this bootstrap supplies no guarded report or site creation receipts.

        Returns:
            The per-project documentation lock in the existing state owner.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsBase as Part

        return Part.docs_output_lock_path(repository_root)

    @staticmethod
    def docs_python_info(fence: p.Cli.MarkdownFence) -> str:
        """Return the fence info relabeled ``python``, keeping every marker.

        Plain (``text notest``) and ``attr_list`` (``{.text .notest}``) info
        strings keep their form and markers; a Python fence keeps its info.

        Returns:
            The governed info string.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsBase as Part

        return Part.docs_python_info(fence)

    @staticmethod
    def docs_url_scheme(target: str) -> str:
        """Read a documentation URL scheme, rejecting insecure web links.

        Returns:
            The resulting ``str``.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsBase as Part

        return Part.docs_url_scheme(target)

    @staticmethod
    def docs_write_fmt_reports(
        scope: p.Infra.DocScope,
        *,
        items: Sequence[p.Infra.DocsPhaseItemModel],
        apply: bool,
    ) -> None:
        """Persist the standard documentation formatting reports."""
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsBase as Part

        Part.docs_write_fmt_reports(scope, items=items, apply=apply)

    @staticmethod
    def docs_write_phase_reports(
        scope: p.Infra.DocScope,
        *,
        phase: str,
        table: p.Cli.TableRenderRequest,
        apply: bool,
    ) -> None:
        """Persist the phase summary and its corresponding Markdown report."""
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsBase as Part

        Part.docs_write_phase_reports(scope, phase=phase, table=table, apply=apply)

    @staticmethod
    def iter_markdown_files(repository_root: Path) -> Sequence[Path]:
        """Collect Markdown files under the configured documentation scope.

        Returns:
            The resulting ``Sequence[Path]``.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsBase as Part

        return Part.iter_markdown_files(repository_root)

    @staticmethod
    def iter_scope_markdown_files(
        scope: p.Infra.DocScope, *, policy: p.Infra.CodegenConfigSpec | None = None
    ) -> Sequence[Path]:
        """Return the governed Markdown paths for the scope.

        Returns:
            The resulting ``Sequence[Path]``.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsBase as Part

        return Part.iter_scope_markdown_files(scope, policy=policy)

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
            The resulting ``p.Result[Sequence[p.Infra.DocsPhaseReport]]``.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsBase as Part

        return Part.run_scoped(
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
            The resulting ``Sequence[Path]``.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsBase as Part

        return Part.scope_markdown_paths(scope, candidates, policy=policy)

    @staticmethod
    def write_json_report(
        path: Path,
        payload: t.JsonValue | t.JsonPayload | t.JsonMapping,
    ) -> p.Result[bool]:
        """Write a JSON docs report with the same scratch durability.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsBase as Part

        return Part.write_json_report(path, payload)

    @staticmethod
    def write_markdown(path: Path, lines: Sequence[str]) -> p.Result[bool]:
        """Write a Markdown docs report through the SDK file owner.

        Docs reports are rewritten by every run and never read back after a
        crash, so they are scratch for durability (atomic replace, no
        ``fsync``), like the check reports.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsBase as Part

        return Part.write_markdown(path, lines)


class _FlextInfraUtilitiesDocsBuild:
    """Calls to ``FlextInfraUtilitiesDocsBuild``."""

    @staticmethod
    def docs_mkdocs_config_files(scope: p.Infra.DocScope) -> tuple[Path, ...]:
        """Return primary mkdocs.yml then optional product mkdocs.yaml.

        Returns:
            Primary mkdocs.yml then optional product mkdocs.yaml.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsBuild as Part

        return Part.docs_mkdocs_config_files(scope)

    @staticmethod
    def docs_require_git_floor(cwd: Path) -> None:
        """Reject a Git older than the strict docs build's revision history needs."""
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsBuild as Part

        Part.docs_require_git_floor(cwd)

    @staticmethod
    def docs_run_mkdocs(scope: p.Infra.DocScope) -> p.Infra.DocsPhaseReport:
        """Run MkDocs for primary yml and optional product yaml configs.

        Returns:
            The resulting ``m.Infra.DocsPhaseReport``.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsBuild as Part

        return Part.docs_run_mkdocs(scope)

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
            The resulting ``m.Infra.DocsPhaseReport``.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsBuild as Part

        return Part.docs_serve_mkdocs(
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
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsBuild as Part

        Part.docs_write_build_reports(scope, report, process=process)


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
            The resulting ``m.Infra.PlanCollectionBundle``.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsCollection as Part,
        )

        return Part.docs_collect_plan_files(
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
            True only after every original observation remains unchanged.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsCollection as Part,
        )

        return Part.docs_verify_plan_collection(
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
            The resulting ``tuple[p.Cli.AtomicFileState, ...]``.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsCollectionSources as Part,
        )

        return Part.collection_artifacts(path, source, excluded_outputs)

    @staticmethod
    def collection_capture(
        path: Path,
        states: MutableMapping[Path, p.Cli.AtomicFileState],
    ) -> p.Cli.AtomicFileState:
        """Bind every influential read, including absence, to its first state.

        Returns:
            The resulting ``m.Cli.AtomicFileState``.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsCollectionSources as Part,
        )

        return Part.collection_capture(path, states)

    @staticmethod
    def collection_configuration_digest(
        configuration: p.Infra.PlanCollectionConfig,
    ) -> str:
        """Identify the typed associations without publishing provider roots.

        Returns:
            The complete typed configuration's digest.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsCollectionSources as Part,
        )

        return Part.collection_configuration_digest(configuration)

    @staticmethod
    def collection_read(path: Path) -> p.Cli.AtomicFileState:
        """Capture one required regular source through the shared CAS owner.

        Returns:
            The resulting ``m.Cli.AtomicFileState``.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsCollectionSources as Part,
        )

        return Part.collection_read(path)

    @staticmethod
    def collection_revision_digest(
        artifacts: tuple[tuple[Path, p.Cli.AtomicFileState], ...],
    ) -> str:
        """Hash named plan and attachment bytes identically on collection and CI.

        Returns:
            The immutable incoming revision digest.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsCollectionSources as Part,
        )

        return Part.collection_revision_digest(artifacts)

    @staticmethod
    def collection_revision_order(
        revision: p.Infra.PlanCollectionRevision,
    ) -> tuple[bool, str, str]:
        """Order current source references without inventing update timestamps.

        Returns:
            The existing substantive timestamp and deterministic identity order.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsCollectionSources as Part,
        )

        return Part.collection_revision_order(revision)

    @staticmethod
    def collection_source_files(
        root: Path,
        source: p.Infra.PlanCollectionSource,
        excluded_outputs: tuple[Path, ...] = (),
    ) -> tuple[Path, ...]:
        """Inventory physical regular files, rejecting inaccessible sources.

        Returns:
            The resulting ``tuple[Path, ...]``.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsCollectionSources as Part,
        )

        return Part.collection_source_files(root, source, excluded_outputs)

    @staticmethod
    def collection_source_root(
        root: Path,
        source: p.Infra.PlanCollectionSource,
    ) -> Path:
        """Resolve a declared source without allowing lexical parent traversal.

        Returns:
            The resulting ``Path``.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsCollectionSources as Part,
        )

        return Part.collection_source_root(root, source)

    @staticmethod
    def collection_source_updated(
        content: bytes,
        fields: tuple[str, ...],
    ) -> tuple[str | None, str | None]:
        """Retain explicit source precision; never promote filesystem time.

        Returns:
            The resulting ``tuple[str | None, str | None]``.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsCollectionSources as Part,
        )

        return Part.collection_source_updated(content, fields)

    @staticmethod
    def collection_validate_patterns(source: p.Infra.PlanCollectionSource) -> None:
        """Validate declared source selectors without accessing a provider."""
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsCollectionSources as Part,
        )

        Part.collection_validate_patterns(source)

    @staticmethod
    def docs_collection_manifest(
        canonical: Path,
        projection: Path | None,
        states: MutableMapping[Path, p.Cli.AtomicFileState],
    ) -> tuple[p.Infra.PlanCollectionManifest, tuple[Path, ...]]:
        """Exclude only outputs attested by the canonical generated manifest.

        Returns:
            The resulting ``tuple[p.Infra.PlanCollectionManifest,
                tuple[Path, ...]]``.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsCollectionSources as Part,
        )

        return Part.docs_collection_manifest(canonical, projection, states)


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

        Returns:
            Command-contract issues from one Markdown document.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsCommandContract as Part,
        )

        return Part.docs_command_contract_content_issues(
            content, relative_path=relative_path, effective_verbs=effective_verbs
        )

    @staticmethod
    def docs_command_contract_issues(
        scope: p.Infra.DocScope,
    ) -> Sequence[p.Infra.AuditIssue]:
        """Collect live guide/standard issues through typed scope discovery.

        ``iter_scope_markdown_files`` owns every formal scope exclusion; this
        detector carries no path allowlist or bypass.
        Configuration loading failures preserve the original exception when
        available.

        Returns:
            The resulting ``Sequence[p.Infra.AuditIssue]``.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsCommandContract as Part,
        )

        return Part.docs_command_contract_issues(scope)


class _FlextInfraUtilitiesDocsContract:
    """Calls to ``FlextInfraUtilitiesDocsContract``."""

    @staticmethod
    def contract_anchorize(text: str) -> str:
        """Use the Python-Markdown anchor algorithm consumed by MkDocs.

        Returns:
            The resulting ``str``.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsContract as Part

        return Part.contract_anchorize(text)

    @staticmethod
    def contract_build_toc(content: str) -> str:
        """Generate the managed TOC from real second- and third-level headings.

        Returns:
            The canonical TOC block, without headings inside code fences.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsContract as Part

        return Part.contract_build_toc(content)

    @staticmethod
    def contract_strip_invented_toc_before_frontmatter(content: str) -> str:
        """Undo H1+TOC wrongly prepended ahead of YAML frontmatter.

        Returns:
            The resulting ``str``.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsContract as Part

        return Part.contract_strip_invented_toc_before_frontmatter(content)

    @staticmethod
    def contract_title(content: str) -> str | None:
        """Read the authored H1, excluding frontmatter and fenced examples.

        Returns:
            The first rendered H1 label, or no title when none exists.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsContract as Part

        return Part.contract_title(content)

    @staticmethod
    def contract_update_toc(content: str) -> tuple[str, int]:
        """Normalize the managed table of contents in Markdown content.

        Returns:
            The resulting ``tuple[str, int]``.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsContract as Part

        return Part.contract_update_toc(content)

    @staticmethod
    def contract_wrap_markdown(content: bytes, *, width: int) -> p.Result[bytes]:
        """Wrap the admitted body without modifying its original metadata prefix.

        Returns:
            Rendered bytes, or the original body-admission failure.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsContract as Part

        return Part.contract_wrap_markdown(content, width=width)

    @staticmethod
    def docs_current_project_contract(
        project_root: Path,
        rendered_contract: t.JsonMapping,
        *,
        metadata_projection: p.Infra.CodegenFilePlan | None = None,
        source_project: p.Infra.RopeProject | None = None,
    ) -> t.JsonMapping:
        """Bind rendered API analysis to the pyproject bytes the run publishes.

        The planned ``pyproject.toml`` is the metadata the generation leaves
        behind, so the pages never lag one run behind a metadata change such as
        a renamed project.

        Returns:
            The resulting ``t.JsonMapping``.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsContract as Part

        return Part.docs_current_project_contract(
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
            The resulting ``p.Result[p.Infra.CodegenFilePlan]``.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsContract as Part

        return Part.docs_file_plan(
            project, path, content, desired_mode=desired_mode, inputs=inputs
        )

    @staticmethod
    def docs_workspace_contract(
        repository_root: Path,
        *,
        source_project: p.Infra.RopeProject | None = None,
    ) -> t.JsonMapping:
        """Return the root docs contract using root ``pyproject.toml`` metadata.

        Returns:
            The root docs contract using root ``pyproject.toml`` metadata.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsContract as Part

        return Part.docs_workspace_contract(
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

        This imperative helper belongs to non-generation docs fixers. Generated
        documentation uses :meth:`docs_file_plan` and the shared codegen publisher.

        Returns:
            The resulting ``m.Infra.GeneratedFile``.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsContract as Part

        return Part.docs_write_if_needed(path, content, apply=apply)


class _FlextInfraUtilitiesDocsFix:
    """Calls to ``FlextInfraUtilitiesDocsFix``."""

    @staticmethod
    def docs_maybe_fix_link(md_file: Path, raw_link: str) -> str | None:
        """Return a corrected link target when a simple fix is possible.

        Returns:
            A corrected link target when a simple fix is possible.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsFix as Part

        return Part.docs_maybe_fix_link(md_file, raw_link)

    @staticmethod
    def docs_process_markdown_file(
        md_file: Path,
        *,
        content: str,
    ) -> tuple[str, p.Infra.DocsPhaseItemModel]:
        """Plan link, fence and TOC repairs without reading or writing the file.

        Returns:
            The repaired source and its existing phase item summary.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsFix as Part

        return Part.docs_process_markdown_file(md_file, content=content)

    @staticmethod
    def docs_promote_hidden_python_fences(content: str) -> tuple[str, int]:
        """Relabel every fence the audit reports as hidden Python.

        Promotion uses the same predicate as the ``python-fence-language``
        audit, so the fixer repairs exactly what the audit flags. It keeps the
        rest of the info string (``notest``) and leaves prose and data as written.

        Returns:
            The rewritten document and the number of promoted fences.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsFix as Part

        return Part.docs_promote_hidden_python_fences(content)

    @staticmethod
    def docs_rewrite_bare_notest(content: str, info_format: str) -> tuple[str, int]:
        """Rewrite every bare ``<lang> notest`` fence info through one format.

        ``pymdownx.superfences`` rejects the bare second token and leaks the
        block as prose; authored docs take the ``attr_list`` form and generated
        docs drop the marker.

        Returns:
            The rewritten document and the number of rewritten fences.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsFix as Part

        return Part.docs_rewrite_bare_notest(content, info_format)

    @staticmethod
    def docs_write_fix_reports(
        scope: p.Infra.DocScope,
        *,
        items: Sequence[p.Infra.DocsPhaseItemModel],
        apply: bool,
    ) -> None:
        """Persist the standard fix summary and markdown report."""
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsFix as Part

        Part.docs_write_fix_reports(scope, items=items, apply=apply)

    @staticmethod
    def fix_python_codeblocks(
        scope: p.Infra.DocScope,
        *,
        path: Path,
        content: str,
    ) -> str:
        """Plan fenced-code lint repairs against one captured Markdown source.

        Apply every repair ``ruff`` resolves. Residual findings are the
        audit's input, never a reason to abort the repair phase: the fixer
        publishes its resolved repairs and the audit reports what remains.
        A fence that is not valid Python, or a ruff process failure, raises:
        ruff reports syntax errors with the same exit status as findings.

        Returns:
            Repaired source bytes without publishing the source file.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsFix as Part

        return Part.fix_python_codeblocks(scope, path=path, content=content)


class _FlextInfraUtilitiesDocsGeneratePlan:
    """Calls to ``FlextInfraUtilitiesDocsGeneratePlan``."""

    @staticmethod
    def docs_file_plans(
        bundle: p.Infra.DocsGenerationBundle,
    ) -> p.Result[tuple[p.Infra.CodegenFilePlan, ...]]:
        """Snapshot targets from the canonical rendered artifact inventory.

        Returns:
            The resulting ``p.Result[tuple[p.Infra.CodegenFilePlan, ...]]``.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsGeneratePlan as Part,
        )

        return Part.docs_file_plans(bundle)

    @staticmethod
    def docs_normalize_artifacts(
        artifacts: Sequence[t.Infra.DocsRenderedArtifactTuple],
    ) -> p.Result[tuple[t.Infra.DocsRenderedArtifactTuple, ...]]:
        """Validate one unique lexical owner and target without dereferencing.

        Returns:
            The resulting
                ``p.Result[tuple[t.Infra.DocsRenderedArtifactTuple, ...]]``.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsGeneratePlan as Part,
        )

        return Part.docs_normalize_artifacts(artifacts)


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

        A consumer owns no package: its public API page holds no mkdocstrings
        directive, which has nothing to collect, and states that the API is the
        consumed distribution's.

        Returns:
            The resulting ``list[tuple[Path, str]]``.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsGenerateProject as Part,
        )

        return Part.docs_project_api_artifacts(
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
            The resulting
                ``p.Result[tuple[t.Infra.DocsRenderedArtifactTuple, ...]]``.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsGenerateProject as Part,
        )

        return Part.docs_project_artifacts(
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
            The resulting
                ``p.Result[tuple[t.Infra.DocsRenderedArtifactTuple, ...]]``.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsGenerateRoot as Part,
        )

        return Part.docs_root_artifacts(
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

        The scope label is the only topology input (see ``build_scopes``).

        Returns:
            The rendered artifact inventory for one docs scope.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsGenerateRoot as Part,
        )

        return Part.scope_artifacts(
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
            The resulting ``m.Infra.DocScope``.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsGenerateSources as Part,
        )

        return Part.scope_from_sources(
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
            The resulting ``str | None``.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsGithubLinks as Part,
        )

        return Part.docs_canonical_github_url(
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
            The resulting ``Path | None``.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsGithubLinks as Part,
        )

        return Part.docs_expand_local_checkout(path)

    @staticmethod
    def docs_github_commit_path(refpath: str) -> str | None:
        """Split a commit-pinned refpath into the path after its commit ref.

        A ref may contain ``/``, so only a ref that is itself a commit identity
        (hex abbreviated or full object id) has a decidable boundary.

        Returns:
            The path after the leading commit ref, or ``None`` when the first
            segment is not a commit identity.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsGithubLinks as Part,
        )

        return Part.docs_github_commit_path(refpath)

    @staticmethod
    def docs_github_governed_path(refpath: str, branch: str) -> str | None:
        """Return the path after ``branch`` when ``refpath`` starts with it.

        Git refs may contain ``/`` (``feature/fix``), so a URL alone cannot say
        where the ref ends. Only the governed branch is a trusted boundary; any
        other ref is unresolvable and yields ``None``.

        Returns:
            The path after ``branch`` when ``refpath`` starts with it.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsGithubLinks as Part,
        )

        return Part.docs_github_governed_path(refpath, branch)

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
            The resulting ``Sequence[p.Infra.AuditIssue]``.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsGithubLinks as Part,
        )

        return Part.docs_github_link_issues(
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
            The resulting ``Sequence[p.Infra.AuditIssue]``.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsGithubLinks as Part,
        )

        return Part.docs_github_link_issues_in(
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
            The resulting ``Path | None``.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsGithubLinks as Part,
        )

        return Part.docs_github_local_path(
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
            The resulting ``m.Infra.DocsGithubRepoSpec | None``.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsGithubLinks as Part,
        )

        return Part.docs_github_repo_lookup(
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
            The resulting ``m.Infra.DocsGithubRepoSpec | None``.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsGithubLinks as Part,
        )

        return Part.docs_github_repo_lookup_in(repositories, organization, repository)

    @staticmethod
    def docs_github_repos(
        repository_root: Path,
    ) -> tuple[p.Infra.DocsGithubRepoSpec, ...]:
        """Derive typed GitHub repositories from origin and .gitmodules.

        Returns:
            Declared URL, branch and exact local checkout facts.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsGithubLinks as Part,
        )

        return Part.docs_github_repos(repository_root)

    @staticmethod
    def docs_parse_github_doc_url(target: str) -> t.RegexMatch | None:
        """Parse a github.com blob/tree documentation URL.

        Returns:
            The resulting ``t.RegexMatch | None``.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsGithubLinks as Part,
        )

        return Part.docs_parse_github_doc_url(target)

    @staticmethod
    def docs_rewrite_github_url(
        target: str,
        *,
        repository_root: Path,
    ) -> str | None:
        """Rewrite one governed GitHub URL onto its declared form.

        A stale org placeholder is rewritten when the ref is the governed
        branch. A governed URL pinned to a commit ref is rewritten onto that
        branch only when its target path still exists in the local checkout;
        a moved path keeps its pinned evidence until its text is corrected.
        Any other ref is never rewritten: refs may contain ``/``, so its extent
        (and thus the path) is undecidable from the URL alone. Any
        ``?query``/``#fragment`` suffix is carried over unchanged.

        Returns:
            The resulting ``str | None``.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsGithubLinks as Part,
        )

        return Part.docs_rewrite_github_url(target, repository_root=repository_root)

    @staticmethod
    def docs_stale_github_organizations() -> frozenset[str]:
        """Placeholder organizations that must not appear in doc URLs.

        Returns:
            The resulting ``frozenset[str]``.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsGithubLinks as Part,
        )

        return Part.docs_stale_github_organizations()


class _FlextInfraUtilitiesDocsGuides:
    """Calls to ``FlextInfraUtilitiesDocsGuides``."""

    @staticmethod
    def docs_guide_projection_digest(content: str) -> tuple[str | None, str]:
        """Split a member guide projection into its recorded and actual digest.

        The digest covers the projection's bytes without its own digest line,
        so a standalone checkout verifies a hand edit without the workspace
        source.

        Returns:
            The recorded digest (``None`` when the line is absent) and the
            digest of the bytes it covers.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsGuides as Part

        return Part.docs_guide_projection_digest(content)

    @staticmethod
    def docs_make_contract_plans(
        repository_root: Path,
        declared_files: tuple[p.Infra.CodegenFilePlan, ...] = (),
    ) -> p.Result[tuple[m.Infra.CodegenFilePlan, ...]]:
        """Plan the declared catalog section against its original guide.

        Returns:
            The mixed-file effect, empty when undeclared, or the original failure.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsGuides as Part

        return Part.docs_make_contract_plans(repository_root, declared_files)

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

        The member page never copies the workspace guide body: it carries the
        ownership header, the member title and profile, and one link to the
        branch-matched workspace guide (FLEXT ADR-010, member guide link pages).
        The body is wrapped at the member's configured Markdown width and its
        managed table of contents is final, so later normalization and the
        Markdown gates find nothing to change (ADR-028 Decision 8).

        Returns:
            The resulting ``str``.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsGuides as Part

        return Part.docs_project_guide_content(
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

        The canonical guides belong to the containing workspace elected by the
        runtime owner: an attached member resolves them from its declaring
        workspace, so a member-scoped generation refreshes its projections
        exactly as a root generation does. A standalone checkout and the
        workspace itself own their guides, which are never their own
        projections.

        Returns:
            The resulting
                ``p.Result[tuple[t.Infra.DocsRenderedArtifactTuple, ...]]``.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsGuides as Part

        return Part.docs_project_guides_artifacts(
            scope, repository_root=repository_root, width=width
        )

    @staticmethod
    def docs_sanitize_internal_anchor_links(content: str) -> str:
        """Replace local Markdown links with text while retaining external links.

        Returns:
            The resulting ``str``.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsGuides as Part

        return Part.docs_sanitize_internal_anchor_links(content)

    @staticmethod
    def docs_sealed_guide_projection(content: str) -> str:
        """Record the projection digest after the ownership header.

        Returns:
            The projection with its digest line.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsGuides as Part

        return Part.docs_sealed_guide_projection(content)

    @staticmethod
    def docs_verify_owned_guide_projections(
        destination_root: Path,
    ) -> p.Result[tuple[t.Infra.DocsRenderedArtifactTuple, ...]]:
        """Fail closed on a member guide projection that is not generated bytes.

        A standalone checkout has no workspace source to regenerate from, so
        each owned projection proves itself through its recorded digest.

        Returns:
            No artifacts, or the first unsealed or hand-edited projection.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsGuides as Part

        return Part.docs_verify_owned_guide_projections(destination_root)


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

        ``modules`` is the configured module-page list actually rendered, not
        the analysed contract's public modules, so the count matches the pages.

        Returns:
            The standard API readme for a project.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsRender as Part

        return Part.api_readme(scope, contract, modules, width=width)

    @staticmethod
    def as_string_sequence(data: t.JsonMapping, key: str) -> Sequence[str]:
        """Return one contract field as a normalized string sequence.

        Returns:
            One contract field as a normalized string sequence.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsRender as Part

        return Part.as_string_sequence(data, key)

    @staticmethod
    def docs_directive_page(
        title: str,
        dotted_path: str,
        *,
        width: int,
        documentation_language: t.Infra.DocumentationLanguage = "en",
    ) -> str:
        """Return a mkdocstrings page for a module path.

        An empty path renders the page of an unpackaged project: no directive.

        Returns:
            A mkdocstrings page for a module path.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsRender as Part

        return Part.docs_directive_page(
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

        READMEs render on GitHub and can use relative paths; generated
        ``docs/index.md`` pages and member guide link pages are built by MkDocs
        with ``docs_dir`` isolation, so governance pointers must be absolute
        GitHub URLs on the captured governance reference.

        Returns:
            A resolvable governance link for README or project docs.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsRender as Part

        return Part.docs_governance_link(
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
            The resulting ``str``.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsRender as Part

        return Part.docs_guides_index(
            scope, guide_paths=guide_paths, width=width, guide_titles=guide_titles
        )

    @staticmethod
    def docs_make_contract(
        make: p.Infra.MakeSpec,
    ) -> p.Result[p.Cli.AuthenticatedTemplateRender]:
        """Render the typed command catalog with its original template observations.

        Returns:
            The rendered section and the exact template inputs.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsRender as Part

        return Part.docs_make_contract(make)

    @staticmethod
    def docs_markdown_line_length(tool_config: p.Infra.ToolConfigDocument) -> int:
        """Read the same prose width used by the formatter and Markdown gate.

        Returns:
            The resulting ``int``.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsRender as Part

        return Part.docs_markdown_line_length(tool_config)

    @staticmethod
    def docs_modules_index(
        scope: p.Infra.DocScope, modules: Sequence[str], *, width: int
    ) -> str:
        """Return the generated module index page for one project.

        Returns:
            The generated module index page for one project.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsRender as Part

        return Part.docs_modules_index(scope, modules, width=width)

    @staticmethod
    def docs_overview_page(
        scope: p.Infra.DocScope,
        contract: t.JsonMapping,
        modules: Sequence[str],
        *,
        width: int,
    ) -> str:
        """Return the generated overview page for a project API.

        ``modules`` is the configured module-page list actually rendered, not
        the analysed contract's public modules, so the count matches the pages.

        Returns:
            The generated overview page for a project API.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsRender as Part

        return Part.docs_overview_page(scope, contract, modules, width=width)

    @staticmethod
    def docs_project_catalog_page(
        entries: Sequence[p.Infra.DocsCatalogEntry],
        *,
        exclude_docs: Sequence[str] | None = None,
        width: int,
    ) -> str:
        """Return the generated workspace project catalog page.

        Returns:
            The generated workspace project catalog page.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsRender as Part

        return Part.docs_project_catalog_page(
            entries, exclude_docs=exclude_docs, width=width
        )

    @staticmethod
    def docs_project_index(
        scope: p.Infra.DocScope, contract: t.JsonMapping, *, width: int
    ) -> str:
        """Return the standard ``<project>/docs/index.md`` landing page.

        Returns:
            The standard ``<project>/docs/index.md`` landing page.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsRender as Part

        return Part.docs_project_index(scope, contract, width=width)

    @staticmethod
    def docs_project_mkdocs(
        scope: p.Infra.DocScope,
        contract: t.JsonMapping,
    ) -> str:
        """Return the managed mkdocs.yml for a project scope.

        Renders the canonical ``mkdocs_project.yml.j2`` template through the
        flext-cli facade shared with the workspace variant; theme, plugins,
        and validation macros live in the template, not Python.

        Returns:
            The managed mkdocs.yml for a project scope.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsRender as Part

        return Part.docs_project_mkdocs(scope, contract)

    @staticmethod
    def docs_project_readme(
        scope: p.Infra.DocScope, contract: t.JsonMapping, *, width: int
    ) -> str:
        """Return the canonical ``<project>/README.md`` (8-section structure).

        Auto-generated from ``pyproject.toml`` + package exports + the canonical
        FLEXT readme template (see ``readme-standardization`` skill). Output is
        fully deterministic — running the generator twice produces byte-identical
        content. Shares Collection Rules, Quality Gates, and Governance Pointer
        sections with ``docs_project_index`` through the template macros.

        Returns:
            The canonical ``<project>/README.md`` (8-section structure).

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsRender as Part

        return Part.docs_project_readme(scope, contract, width=width)

    @staticmethod
    def docs_rebase_patterns(
        patterns: Sequence[str], *, repository_root: Path, docs_root: Path
    ) -> Sequence[str]:
        """Rebase repository globs to a docs root using native path matching.

        Returns:
            Deduplicated documentation-root-relative exclusion globs.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsRender as Part

        return Part.docs_rebase_patterns(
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

        Renders the canonical ``mkdocs_root.yml.j2`` template through the
        flext-cli facade shared with the per-project variant. The title falls
        back to the governed project name, never a fleet brand, so a standalone
        repository describes itself (ag-q6uo).

        Returns:
            The managed mkdocs.yml for the repository root.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsRender as Part

        return Part.docs_root_mkdocs(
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

        Returns:
            The generated root API overview page.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsRender as Part

        return Part.docs_root_overview_page(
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

        Returns:
            The generated root index of per-project module pages.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsRender as Part

        return Part.docs_root_projects_index(entries, width=width)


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

        ``include_root`` governs only whether the workspace root itself is
        rendered as a docs OUTPUT scope; root guides/pyproject remain readable
        SOURCES for member projects regardless. ``root_projection`` is the
        root pyproject a generation plans; it stands for the unpublished file.

        Returns:
            The resulting ``p.Result[Sequence[p.Infra.DocScope]]``.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsScopeBuild as Part,
        )

        return Part.build_scopes(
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

        Returns:
            An absolute lexical path without dereferencing aliases.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsScopePaths as Part,
        )

        return Part.absolute_lexical(path)

    @staticmethod
    def docs_mkdocs_config_paths(project_root: Path) -> tuple[Path, ...]:
        """Return the physical primary and product site configurations.

        Returns:
            Existing configurations in the native builder's order.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsScopePaths as Part,
        )

        return Part.docs_mkdocs_config_paths(project_root)

    @staticmethod
    def docs_repository_roots(
        repository_root: Path,
        extra_roots: Sequence[Path] = (),
    ) -> p.Result[tuple[Path, ...]]:
        """Return existing physical roots from one stable workspace topology.

        Returns:
            Existing physical roots from one stable workspace topology.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsScopePaths as Part,
        )

        return Part.docs_repository_roots(repository_root, extra_roots)

    @staticmethod
    def physical_directory_exists(path: Path) -> bool:
        """Return presence only after descriptor-authenticated traversal.

        Returns:
            Presence only after descriptor-authenticated traversal.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsScopePaths as Part,
        )

        return Part.physical_directory_exists(path)

    @staticmethod
    def physical_file_exists(path: Path) -> bool:
        """Return file presence only after descriptor-authenticated inspection.

        Returns:
            File presence only after descriptor-authenticated inspection.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsScopePaths as Part,
        )

        return Part.physical_file_exists(path)


class _FlextInfraUtilitiesDocsScopePolicy:
    """Calls to ``FlextInfraUtilitiesDocsScopePolicy``."""

    @staticmethod
    def classify_project_from_meta(project_name: str, docs_meta: t.JsonMapping) -> str:
        """Classify a project using pre-loaded docs metadata (avoids re-parsing).

        Project-prefix heuristics derive from ``c.Infra.INTEGRATION_CLASS_PREFIXES``
        (SSOT for integration project family) so adding a new family member
        requires editing only the canonical class-prefix tuple.

        Returns:
            The resulting ``str``.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsScopePolicy as Part,
        )

        return Part.classify_project_from_meta(project_name, docs_meta)

    @staticmethod
    def config_path(repository_root: Path) -> Path:
        """Return the minimal docs policy settings path.

        Returns:
            The minimal docs policy settings path.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsScopePolicy as Part,
        )

        return Part.config_path(repository_root)

    @staticmethod
    def excluded_doc_paths(
        project_root: Path,
        relative_paths: Sequence[Path],
        *,
        policy: p.Infra.CodegenConfigSpec | None = None,
    ) -> frozenset[Path]:
        """Return the docs-relative paths codegen excludes from physical copy.

        The typed codegen policy is loaded once for the complete candidate set;
        reloading it per path revalidates the whole configuration for every
        Markdown file in the scope. Path exclusions consume the strict policy
        without classifying unrelated project sources.

        Returns:
            The excluded subset of ``relative_paths``.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsScopePolicy as Part,
        )

        return Part.excluded_doc_paths(project_root, relative_paths, policy=policy)

    @staticmethod
    def excluded_roots(
        repository_root: Path,
        *,
        source_project: p.Infra.RopeProject | None = None,
    ) -> t.Infra.StrSet:
        """Return every explicitly excluded root directory.

        The existing documentation scope owns exclusions; workspace composition
        is discovered independently from its Git declarations.

        Returns:
            Every explicitly excluded root directory.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsScopePolicy as Part,
        )

        return Part.excluded_roots(repository_root, source_project=source_project)

    @staticmethod
    def governed_project(project_name: str, repository_root: Path) -> bool:
        """Return whether a project belongs to the governed FLEXT docs scope.

        Returns:
            Whether a project belongs to the governed FLEXT docs scope.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsScopePolicy as Part,
        )

        return Part.governed_project(project_name, repository_root)

    @staticmethod
    def load_config(
        repository_root: Path,
        *,
        source_project: p.Infra.RopeProject | None = None,
    ) -> t.JsonMapping:
        """Load the minimal docs policy settings if present.

        Returns:
            The resulting ``t.JsonMapping``.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsScopePolicy as Part,
        )

        return Part.load_config(repository_root, source_project=source_project)

    @staticmethod
    def project_docs_meta(project_root: Path) -> t.JsonMapping:
        """Return optional ``tool.flext.docs`` metadata from a project pyproject.

        Returns:
            Optional ``tool.flext.docs`` metadata from a project pyproject.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsScopePolicy as Part,
        )

        return Part.project_docs_meta(project_root)

    @staticmethod
    def required_project_files() -> Sequence[str]:
        """Return the required standard docs contract for FLEXT projects.

        Returns:
            The required standard docs contract for FLEXT projects.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsScopePolicy as Part,
        )

        return Part.required_project_files()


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
            The resulting ``p.Result[Sequence[p.Infra.ProjectInfo]]``.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsScopeProjects as Part,
        )

        return Part.discover_projects(repository_root, source_project=source_project)

    @staticmethod
    def project_info_for_entry(
        entry: Path,
        *,
        workspace_declared_repositories: frozenset[Path],
        source_project: p.Infra.RopeProject | None = None,
    ) -> p.Infra.ProjectInfo | None:
        """Build one canonical project descriptor for one discovered project root.

        Returns:
            The resulting ``m.Infra.ProjectInfo | None``.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsScopeProjects as Part,
        )

        return Part.project_info_for_entry(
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
            The resulting ``p.Result[Sequence[p.Infra.ProjectInfo]]``.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsScopeProjects as Part,
        )

        return Part.resolve_projects(repository_root, names)

    @staticmethod
    def workspace_declared_repository_path_set(
        repository_root: Path,
        *,
        source_project: p.Infra.RopeProject | None = None,
    ) -> frozenset[Path]:
        """Return lexical subprojects freshly read from this root's manifest.

        Returns:
            Lexical subprojects freshly read from this root's manifest.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsScopeProjects as Part,
        )

        return Part.workspace_declared_repository_path_set(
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
            The supported presentation language, defaulting only on absence.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsScopeState as Part,
        )

        return Part.docs_documentation_language(docs_meta)

    @staticmethod
    def is_curated_docs_scope(scope: p.Infra.DocScope) -> bool:
        """Identify an explicitly selected site without project metadata.

        Returns:
            Whether native site configuration owns this documentation scope.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsScopeState as Part,
        )

        return Part.is_curated_docs_scope(scope)

    @staticmethod
    def project_state(
        project_root: Path,
        *,
        metadata_projection: p.Infra.CodegenFilePlan | None = None,
        source_project: p.Infra.RopeProject | None = None,
    ) -> p.Infra.ProjectPyprojectState:
        """Return the shared state of the live or projected pyproject bytes.

        Returns:
            The immutable cached state for the selected pyproject bytes.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsScopeState as Part,
        )

        return Part.project_state(
            project_root,
            metadata_projection=metadata_projection,
            source_project=source_project,
        )

    @staticmethod
    def scope_enabled(docs_meta: t.JsonMapping) -> bool:
        """Return the ``enabled`` docs-scope flag for pre-loaded metadata.

        The flag defaults to ``True`` only when the key is absent. A present
        but non-bool value is config drift and fails loud — it must never be
        coerced into silently opting the project in or out.

        Returns:
            The ``enabled`` docs-scope flag for pre-loaded metadata.

        """
        from flext_infra._utilities._docs import (
            FlextInfraUtilitiesDocsScopeState as Part,
        )

        return Part.scope_enabled(docs_meta)


class _FlextInfraUtilitiesDocsValidate:
    """Calls to ``FlextInfraUtilitiesDocsValidate``."""

    @staticmethod
    def contract_messages(scope: p.Infra.DocScope) -> Sequence[str]:
        """Return public API contract problems for one governed project scope.

        Returns:
            Public API contract problems for one governed project scope.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsValidate as Part

        return Part.contract_messages(scope)

    @staticmethod
    def docs_extract_required_skills(
        payload: t.JsonPayload | Mapping[str, t.JsonValue],
    ) -> p.Result[t.JsonList]:
        """Extract the configured required skills list from architecture settings.

        ``r.ok(list)`` when the configuration block is present and well
        shaped, ``r.fail(reason)`` otherwise. Callers that want to treat
        absence as "no override" can collapse with ``unwrap_or(())``.

        Returns:
            The resulting ``p.Result[t.JsonList]``.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsValidate as Part

        return Part.docs_extract_required_skills(payload)

    @staticmethod
    def docs_has_adr_reference(skill_path: Path) -> bool:
        """Return whether a skill file contains an ADR reference.

        Returns:
            Whether a skill file contains an ADR reference.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsValidate as Part

        return Part.docs_has_adr_reference(skill_path)

    @staticmethod
    def docs_load_required_skills(repository_root: Path) -> p.Result[Sequence[str]]:
        """Load the required skills list from the architecture settings.

        Returns ``r.ok([])`` only when the config file is genuinely absent.
        Any other failure (read error, malformed JSON, broken
        ``docs_validation`` block, invalid ``required_skills`` payload)
        propagates as ``r.fail(...)`` so callers see the config defect
        instead of a silent empty list — fail-fast over fail-quiet.

        Returns:
            The resulting ``p.Result[Sequence[str]]``.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsValidate as Part

        return Part.docs_load_required_skills(repository_root)

    @staticmethod
    def docs_missing_required_paths(scope: p.Infra.DocScope) -> Sequence[str]:
        """Return required docs paths that are still missing from one scope.

        The scope label is the only topology input: the scope builder assigns
        ``root`` from the manifest's typed role (``is_fleet_umbrella``).

        Returns:
            Required docs paths that are still missing from one scope.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsValidate as Part

        return Part.docs_missing_required_paths(scope)

    @staticmethod
    def docs_write_todo(scope: p.Infra.DocScope, *, apply_mode: bool) -> p.Result[bool]:
        """Write the standard ``TODOS.md`` helper file when requested.

        ``r.ok(True)`` when a TODO file was written, ``r.ok(False)`` when
        the call is a no-op (root scope or non-apply mode), ``r.fail(...)``
        when the underlying ``write_text`` raises.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsValidate as Part

        return Part.docs_write_todo(scope, apply_mode=apply_mode)

    @staticmethod
    def docs_write_validate_reports(
        scope: p.Infra.DocScope,
        report: p.Infra.DocsPhaseReport,
    ) -> None:
        """Persist the standard validate summary and markdown report."""
        from flext_infra._utilities._docs import FlextInfraUtilitiesDocsValidate as Part

        Part.docs_write_validate_reports(scope, report)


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
