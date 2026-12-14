"""Shared documentation behavior independent of the outer docs composition.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from flext_cli import u

import flext_infra
from flext_infra import _utilities
from flext_infra._utilities import _docs
from flext_infra._utilities._docs import FlextInfraUtilitiesDocsScopeBuild

if TYPE_CHECKING:
    from collections.abc import Sequence


if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from flext_infra import p, t


class FlextInfraUtilitiesDocsBase(FlextInfraUtilitiesDocsScopeBuild):
    """Share the documentation operations used by composed components."""

    @staticmethod
    def docs_url_scheme(target: str) -> str:
        """Read a documentation URL scheme, rejecting insecure web links.

        Returns:
            The resulting ``str``.

        Raises:
            ValueError: If insecure documentation URL is prohibited; use HTTPS.

        """
        normalized = u.norm_str(target, case="lower").lstrip("<")
        scheme = urlsplit(normalized).scheme
        if scheme == flext_infra.c.Infra.DOCS_INSECURE_WEB_SCHEME:
            msg = f"insecure documentation URL is prohibited; use HTTPS: {target}"
            raise ValueError(msg)
        return scheme

    @staticmethod
    def docs_is_secure_web_url(target: str) -> bool:
        """Identify HTTPS documentation links.

        Returns:
            The resulting ``bool``.

        """
        return (
            FlextInfraUtilitiesDocsBase.docs_url_scheme(target)
            == flext_infra.c.Infra.DOCS_SECURE_WEB_SCHEME
        )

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
        return FlextInfraUtilitiesDocsBase.docs_fence_language(fence).startswith(
            flext_infra.c.Infra.MARKDOWN_CODE_LANGUAGE
        )

    @staticmethod
    def docs_fence_language(fence: p.Cli.MarkdownFence) -> str:
        """Return the fence language in plain and ``attr_list`` info forms.

        ``{.python .notest}`` and ``python notest`` name the same language;
        the ``attr_list`` class prefix never hides a fence from its gates.

        Returns:
            The language without the ``{.`` attribute-list prefix.

        """
        return fence.language.lstrip("{").lstrip(".")

    @staticmethod
    def docs_python_info(fence: p.Cli.MarkdownFence) -> str:
        """Return the fence info relabeled ``python``, keeping every marker.

        Plain (``text notest``) and ``attr_list`` (``{.text .notest}``) info
        strings keep their form and markers; a Python fence keeps its info.

        Returns:
            The governed info string.

        """
        if FlextInfraUtilitiesDocsBase.docs_is_python_fence(fence):
            return fence.info
        language = FlextInfraUtilitiesDocsBase.docs_fence_language(fence)
        info = fence.info.strip()
        if info.startswith("{"):
            return info.replace(
                f".{language}", f".{flext_infra.c.Infra.MARKDOWN_CODE_LANGUAGE}", 1
            )
        return f"{flext_infra.c.Infra.MARKDOWN_CODE_LANGUAGE}{info[len(language) :]}"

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
        language = FlextInfraUtilitiesDocsBase.docs_fence_language(fence)
        malformed = flext_infra.c.Infra.MARKDOWN_CODE_LANGUAGE in language and not (
            language.startswith(flext_infra.c.Infra.MARKDOWN_CODE_LANGUAGE)
        )
        if (
            language not in flext_infra.c.Infra.MARKDOWN_CODE_HIDDEN_LANGUAGES
            and not malformed
        ):
            return False
        try:
            tree = ast.parse(fence.code)
        except SyntaxError:
            return False
        return any(
            isinstance(node, flext_infra.c.Infra.MARKDOWN_CODE_PYTHON_DECLARATIONS)
            for node in ast.walk(tree)
        )

    @staticmethod
    def docs_is_external(target: str) -> bool:
        """Identify documentation links with a permitted external scheme.

        Returns:
            The resulting ``bool``.

        """
        return (
            FlextInfraUtilitiesDocsBase.docs_url_scheme(target)
            in flext_infra.c.Infra.DOCS_EXTERNAL_SCHEMES
        )

    @staticmethod
    def iter_markdown_files(repository_root: Path) -> Sequence[Path]:
        """Collect Markdown files under the configured documentation scope.

        Returns:
            The resulting ``Sequence[Path]``.

        """
        docs_root = repository_root / flext_infra.c.Infra.DIR_DOCS
        search_root = docs_root if docs_root.is_dir() else repository_root
        return sorted(
            path
            for path in search_root.rglob("*.md")
            if not any(
                part in flext_infra.config.Infra.codegen.docs_excluded_dirs or part.startswith(".")
                for part in path.relative_to(search_root).parts
            )
        )

    @staticmethod
    def iter_scope_markdown_files(
        scope: p.Infra.DocScope, *, policy: p.Infra.CodegenConfigSpec | None = None
    ) -> Sequence[Path]:
        """Return the governed Markdown paths for the scope.

        Returns:
            The resulting ``Sequence[Path]``.

        """
        if scope.audit_markdown_paths is not None:
            return scope.audit_markdown_paths
        return FlextInfraUtilitiesDocsBase.scope_markdown_paths(
            scope,
            FlextInfraUtilitiesDocsBase.iter_markdown_files(scope.path),
            policy=policy,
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
        scope_root = scope.path
        docs_root = scope_root / flext_infra.c.Infra.DIR_DOCS
        search_root = docs_root if docs_root.is_dir() else scope_root
        files = tuple(
            path
            for path in candidates
            if path.suffix == ".md"
            and path.is_relative_to(search_root)
            and not any(
                part in flext_infra.config.Infra.codegen.docs_excluded_dirs or part.startswith(".")
                for part in path.relative_to(search_root).parts
            )
        )
        if scope.name == flext_infra.c.Infra.RK_ROOT:
            relative_paths = tuple(
                path.relative_to(docs_root)
                if path.is_relative_to(docs_root)
                else path.relative_to(scope_root)
                for path in files
            )
            excluded = _docs.FlextInfraUtilitiesDocsScope.excluded_doc_paths(
                scope_root,
                relative_paths,
                policy=policy,
            )
            return [
                path
                for path, relative_path in zip(files, relative_paths, strict=True)
                if relative_path not in excluded
            ]
        relative_paths = tuple(
            path.relative_to(docs_root)
            for path in files
            if path.is_relative_to(docs_root)
        )
        excluded = _docs.FlextInfraUtilitiesDocsScope.excluded_doc_paths(
            scope_root,
            relative_paths,
            policy=policy,
        )
        return [
            path
            for path in files
            if not (
                path.is_relative_to(docs_root)
                and path.relative_to(docs_root) in excluded
            )
        ]

    @staticmethod
    def write_markdown(path: Path, lines: Sequence[str]) -> p.Result[bool]:
        """Write a Markdown docs report through the SDK file owner.

        Docs reports are rewritten by every run and never read back after a
        crash, so they are scratch for durability (atomic replace, no
        ``fsync``), like the check reports.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        return u.Cli.atomic_write_text_file(
            path,
            "\n".join(lines).rstrip() + "\n",
            durability=flext_infra.c.Cli.WriteDurability.SCRATCH,
        )

    @staticmethod
    def write_json_report(
        path: Path,
        payload: t.JsonValue | t.JsonPayload | t.JsonMapping,
    ) -> p.Result[bool]:
        """Write a JSON docs report with the same scratch durability.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        return u.Cli.json_write(
            path,
            payload,
            flext_infra.m.Cli.JsonWriteOptions(
                durability=flext_infra.c.Cli.WriteDurability.SCRATCH
            ),
        )

    @staticmethod
    def docs_write_phase_reports(
        scope: p.Infra.DocScope,
        *,
        phase: str,
        table: p.Cli.TableRenderRequest,
        apply: bool,
    ) -> None:
        """Persist the phase summary and its corresponding Markdown report."""
        payload = u.json_mapping_adapter().validate_python({
            flext_infra.c.Infra.RK_SUMMARY: {
                flext_infra.c.Infra.RK_SCOPE: scope.name,
                "changed_files": len(table.rows),
                "apply": apply,
            },
            "changes": [list(row) for row in table.rows],
        })
        FlextInfraUtilitiesDocsBase.write_json_report(
            scope.report_dir / f"{phase}-summary.json", payload
        ).unwrap()
        FlextInfraUtilitiesDocsBase.write_markdown(
            scope.report_dir / f"{phase}-report.md",
            [
                f"# {table.title}",
                "",
                f"Scope: {scope.name}",
                f"Apply: {int(apply)}",
                f"Changed files: {len(table.rows)}",
                "",
                "| " + " | ".join(table.columns) + " |",
                "| --- |" + "---:|" * (len(table.columns) - 1),
                *(" | ".join(row) + " |" for row in table.rows),
            ],
        ).unwrap()

    @staticmethod
    def docs_write_fmt_reports(
        scope: p.Infra.DocScope,
        *,
        items: Sequence[p.Infra.DocsPhaseItemModel],
        apply: bool,
    ) -> None:
        """Persist the standard documentation formatting reports."""
        FlextInfraUtilitiesDocsBase.docs_write_phase_reports(
            scope,
            phase="fmt",
            table=flext_infra.m.Cli.TableRenderRequest(
                title="Docs Format Report",
                columns=("file",),
                rows=tuple((item.file,) for item in items),
            ),
            apply=apply,
        )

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
        return u.guard_result(
            lambda: FlextInfraUtilitiesDocsScopeBuild.build_scopes(
                repository_root=repository_root,
                projects=projects,
                output_dir=output_dir,
            ).map(
                lambda scopes: [
                    FlextInfraUtilitiesDocsBase._run_scope(scope, handler)
                    for scope in scopes
                ],
            ),
            catch=flext_infra.c.EXC_OS_TYPE_VALUE,
            op_name="docs scope execution",
        )

    @staticmethod
    def docs_output_lock_path(repository_root: Path) -> Path:
        """Locate the docs-output lock independently of the short mutation lease.

        The parent plan validates the observed physical chain only. The native
        SDK lock factory creates an absent metadata parent before acquisition;
        this bootstrap supplies no guarded report or site creation receipts.

        Returns:
            The per-project documentation lock in the existing state owner.

        """
        lock_path = (
            _utilities.FlextInfraUtilitiesGit
            .mutation_lock_path(repository_root)
            .unwrap()
            .with_name(flext_infra.c.Infra.DOCS_OUTPUT_LOCK_FILENAME)
        )
        _ = u.Cli.atomic_plan_directory_chain(lock_path.parent).unwrap()
        return lock_path

    @staticmethod
    def _run_scope(
        scope: p.Infra.DocScope,
        handler: Callable[[p.Infra.DocScope], p.Infra.DocsPhaseReport],
    ) -> p.Infra.DocsPhaseReport:
        """Keep report ancestry physical while cooperative docs writers run.

        Returns:
            The handler report after verifying the original directory receipts.

        """
        with u.Cli.file_changes_lock(
            FlextInfraUtilitiesDocsBase.docs_output_lock_path(scope.path),
        ):
            plan = u.Cli.atomic_plan_directory_chain(scope.report_dir).unwrap()
            created: list[p.Cli.AtomicDirectoryState] = []
            _ = u.Cli.atomic_create_directory_chain_guarded(
                plan,
                permission_mode=flext_infra.config.Infra.codegen.modes.directory_generated,
                created=created,
                durability=flext_infra.c.Cli.WriteDurability.SCRATCH,
            ).unwrap()
            u.Cli.verify_guarded_directory_chain(plan, created)
            report = handler(scope)
            u.Cli.verify_guarded_directory_chain(plan, created)
            return report


__all__ = ["FlextInfraUtilitiesDocsBase"]
