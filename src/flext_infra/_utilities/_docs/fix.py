"""Fix helpers for docs services.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
import sys
from collections.abc import MutableMapping, Sequence
from typing import TYPE_CHECKING

from flext_cli import u

from flext_infra import c, config, m, p
from flext_infra._utilities._docs import (
    FlextInfraUtilitiesDocsBase,
    FlextInfraUtilitiesDocsContract,
    FlextInfraUtilitiesDocsGithubLinks,
)

if TYPE_CHECKING:
    from pathlib import Path


class FlextInfraUtilitiesDocsFix:
    """Reusable fix helpers exposed through ``u.Infra``."""

    @staticmethod
    def docs_maybe_fix_link(md_file: Path, raw_link: str) -> str | None:
        """Return a corrected link target when a simple fix is possible.

        Returns:
            A corrected link target when a simple fix is possible.

        """
        if FlextInfraUtilitiesDocsBase.docs_is_secure_web_url(raw_link):
            return FlextInfraUtilitiesDocsGithubLinks.docs_rewrite_github_url(
                raw_link,
                repository_root=md_file.parent,
            )
        result: str | None = None
        if not (
            FlextInfraUtilitiesDocsBase.docs_is_external(raw_link)
            or raw_link.startswith(c.Infra.DOCS_FRAGMENT_PREFIX)
        ):
            base = raw_link.split("#", maxsplit=1)[0]
            if (
                base
                and not (md_file.parent / base).exists()
                and not base.endswith(".md")
            ):
                md_candidate = md_file.parent / f"{base}.md"
                if md_candidate.exists():
                    result = f"{base}.md{raw_link[len(base) :]}"
        return result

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
        Only a tool failure (ruff crash or unreadable source) raises.

        Returns:
            Repaired source bytes without publishing the source file.

        Raises:
            RuntimeError: If ruff cannot run over a fenced block.

        """
        rel = path.relative_to(scope.path).as_posix()
        common = (
            sys.executable,
            "-m",
            c.Infra.RUFF,
            c.Infra.VERB_CHECK,
            "--extend-ignore",
            ",".join(c.Infra.PYTHON_FENCE_RUFF_EXTEND_IGNORE),
            "--stdin-filename",
            f"{rel}#block.py",
            "-",
        )
        replacements: MutableMapping[p.Cli.MarkdownFence, tuple[str, str]] = {}
        for fence in filter(
            FlextInfraUtilitiesDocsBase.docs_is_python_fence,
            u.Cli.markdown_fences(content),
        ):
            fixed = u.Cli.run_raw(
                (*common, *config.Infra.codegen.make.ruff.lint_fix),
                cwd=scope.path,
                options=m.Cli.ProcessOptions(input_data=fence.code.encode()),
            ).unwrap()
            if fixed.outcome.raw_return_code not in (
                c.Infra.RUFF_EXIT_CLEAN,
                c.Infra.RUFF_EXIT_FINDINGS,
            ):
                msg = f"Ruff could not fix {rel}: {fixed.stdout}\n{fixed.stderr}"
                raise RuntimeError(msg)
            verified = u.Cli.run_raw(
                (*common, *config.Infra.codegen.make.ruff.lint_check),
                cwd=scope.path,
                options=m.Cli.ProcessOptions(input_data=fixed.stdout.encode()),
            ).unwrap()
            if (
                verified.outcome.raw_return_code
                not in (c.Infra.RUFF_EXIT_CLEAN, c.Infra.RUFF_EXIT_FINDINGS)
                or verified.stderr
            ):
                msg = (
                    f"Ruff could not verify {rel}: {verified.stdout}\n{verified.stderr}"
                )
                raise RuntimeError(msg)
            if fixed.stdout != fence.code:
                replacements[fence] = (fence.info, fixed.stdout)
        return u.Cli.markdown_rewrite_fences(content, replacements)

    @staticmethod
    def docs_rewrite_bare_notest(content: str, info_format: str) -> tuple[str, int]:
        """Rewrite every bare ``<lang> notest`` fence info through one format.

        ``pymdownx.superfences`` rejects the bare second token and leaks the
        block as prose; authored docs take the ``attr_list`` form and generated
        docs drop the marker.

        Returns:
            The rewritten document and the number of rewritten fences.

        """
        replacements = {
            fence: (info_format.format(language), fence.code)
            for fence in u.Cli.markdown_fences(content)
            for language, _, marker in (fence.info.partition(" "),)
            if marker.strip() == c.Infra.MARKDOWN_CODE_SKIP_MARKER
            and not language.startswith("{")
        }
        return (
            u.Cli.markdown_rewrite_fences(content, replacements),
            len(replacements),
        )

    @staticmethod
    def docs_promote_hidden_python_fences(content: str) -> tuple[str, int]:
        """Relabel neutral fences whose body compiles as Python.

        A ``text`` fence is a language flag that hides compiling Python from
        the embedded-code gate. Promotion preserves the rest of the info
        string (``notest``) and leaves non-compiling prose exactly as written.

        Returns:
            The rewritten document and the number of promoted fences.

        """
        replacements: MutableMapping[p.Cli.MarkdownFence, tuple[str, str]] = {}
        for fence in u.Cli.markdown_fences(content):
            if (
                fence.language not in c.Infra.MARKDOWN_CODE_HIDDEN_LANGUAGES
                or not fence.code.strip()
            ):
                continue
            try:
                ast.parse(fence.code)
            except SyntaxError:
                continue
            replacements[fence] = (
                f"{c.Infra.MARKDOWN_CODE_LANGUAGE}{fence.info[len(fence.language) :]}",
                fence.code,
            )
        return u.Cli.markdown_rewrite_fences(content, replacements), len(replacements)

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
        updated, link_count = u.Cli.markdown_rewrite_link_targets(
            content,
            lambda link: FlextInfraUtilitiesDocsFix.docs_maybe_fix_link(
                md_file,
                link.target,
            ),
        )
        updated, fence_count = FlextInfraUtilitiesDocsFix.docs_rewrite_bare_notest(
            updated,
            c.Infra.DOCS_NOTEST_ATTR_INFO_FORMAT,
        )
        updated, promoted = (
            FlextInfraUtilitiesDocsFix.docs_promote_hidden_python_fences(updated)
        )
        updated, toc_changed = FlextInfraUtilitiesDocsContract.contract_update_toc(
            updated,
        )
        return (
            updated,
            m.Infra.DocsPhaseItemModel(
                phase="fix",
                file=md_file.as_posix(),
                links=link_count + fence_count,
                toc=toc_changed,
                codeblocks=promoted,
            ),
        )

    @staticmethod
    def docs_write_fix_reports(
        scope: p.Infra.DocScope,
        *,
        items: Sequence[p.Infra.DocsPhaseItemModel],
        apply: bool,
    ) -> None:
        """Persist the standard fix summary and markdown report."""
        FlextInfraUtilitiesDocsBase.docs_write_phase_reports(
            scope,
            phase="fix",
            table=m.Cli.TableRenderRequest(
                title="Docs Fix Report",
                columns=("file", "link_fixes", "toc_updates"),
                rows=tuple(
                    (item.file, str(item.links), str(item.toc)) for item in items
                ),
            ),
            apply=apply,
        )


__all__: list[str] = ["FlextInfraUtilitiesDocsFix"]
