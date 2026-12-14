"""Reusable docs contract helpers exposed through ``u.Infra``.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from codecs import BOM_UTF8
from collections.abc import Mapping, MutableSequence
from html import unescape
from typing import TYPE_CHECKING

from flext_cli import u

import flext_infra
from flext_infra import _typings, _utilities
from flext_infra._utilities import _docs, _pyproject

if TYPE_CHECKING:
    from collections.abc import Sequence

    from flext_infra import t


if TYPE_CHECKING:
    from pathlib import Path


class FlextInfraUtilitiesDocsContract:
    """Contract helpers for docs services."""

    @staticmethod
    def _contract_body_boundary(lines: list[str]) -> int | None:
        """Return the first body line index, skipping YAML frontmatter when present.

        Returns:
            The body index, or no boundary for an unclosed YAML header.

        """
        if not lines or lines[0].removeprefix("\ufeff").strip() != "---":
            return 0
        for index in range(1, len(lines)):
            if lines[index].strip() == "---":
                return index + 1
        return None

    @staticmethod
    def _contract_body_start(lines: list[str]) -> int:
        """Return the optional TOC offset without admitting collection input.

        Returns:
            The prior optional frontmatter offset for TOC discovery.

        """
        boundary = FlextInfraUtilitiesDocsContract._contract_body_boundary(lines)
        return 0 if boundary is None else boundary

    @staticmethod
    def contract_wrap_markdown(
        content: bytes, *, width: int
    ) -> flext_infra.p.Result[bytes]:
        """Wrap the admitted body without modifying its original metadata prefix.

        Returns:
            Rendered bytes, or the original body-admission failure.

        """
        decoded = flext_infra.r[str].create_from_callable(content.decode)
        if decoded.failure:
            return flext_infra.r[bytes].from_failure(decoded)
        lines = decoded.value.splitlines(keepends=True)
        body_start = FlextInfraUtilitiesDocsContract._contract_body_boundary(lines)
        if body_start is None:
            return flext_infra.r[bytes].fail(
                "Markdown YAML frontmatter has no closing delimiter"
            )
        prefix_text = "".join(lines[:body_start])
        prefix = content[: len(prefix_text.encode("utf-8"))]
        if not prefix and content.startswith(BOM_UTF8):
            prefix = BOM_UTF8
            prefix_text = "\ufeff"
        body = decoded.value[len(prefix_text) :]
        return flext_infra.r[bytes].ok(
            prefix + u.Cli.markdown_wrap(body, width).encode("utf-8")
        )

    @staticmethod
    def contract_strip_invented_toc_before_frontmatter(content: str) -> str:
        """Undo H1+TOC wrongly prepended ahead of YAML frontmatter.

        Returns:
            The resulting ``str``.

        """
        if not content.startswith("# Documentation"):
            return content
        if (
            flext_infra.c.Infra.TOC_START not in content
            or flext_infra.c.Infra.TOC_END not in content
        ):
            return content
        toc_end = content.find(flext_infra.c.Infra.TOC_END)
        if toc_end < 0:
            return content
        after_toc = content[toc_end + len(flext_infra.c.Infra.TOC_END) :].lstrip("\n")
        if not after_toc.startswith("---"):
            return content
        return after_toc

    @classmethod
    def contract_update_toc(cls, content: str) -> tuple[str, int]:
        """Normalize the managed table of contents in Markdown content.

        Returns:
            The resulting ``tuple[str, int]``.

        """
        original = content
        contract = FlextInfraUtilitiesDocsContract
        strip_toc = contract.contract_strip_invented_toc_before_frontmatter
        content = strip_toc(
            content,
        )
        toc = FlextInfraUtilitiesDocsContract.contract_build_toc(content)
        if (
            flext_infra.c.Infra.TOC_START in content
            and flext_infra.c.Infra.TOC_END in content
        ):
            updated = flext_infra.c.Infra.TOC_BLOCK_RE.sub(toc, content, count=1)
            return (updated, int(updated != original))
        lines = content.splitlines()
        body_start = FlextInfraUtilitiesDocsContract._contract_body_start(lines)
        heading_at = next(
            (
                index
                for index, line in enumerate(lines[body_start:], start=body_start)
                if line.startswith("# ")
                or (
                    line.strip()
                    and not line.lstrip().startswith("<!--")
                    and line.strip() != "---"
                )
            ),
            None,
        )
        if heading_at is not None and lines[heading_at].startswith("# "):
            insert_at = heading_at + 1
            while insert_at < len(lines) and (not lines[insert_at].strip()):
                insert_at += 1
            lines[heading_at + 1 : insert_at] = [""]
            lines.insert(heading_at + 2, toc)
            lines.insert(heading_at + 3, "")
            updated = "\n".join(lines) + ("\n" if content.endswith("\n") else "")
            return (updated, int(updated != original))
        # MD041 wants an H1 for heading-less bodies. Keep YAML frontmatter first.
        body = "\n".join(lines[body_start:]).lstrip()
        prefix = "\n".join(lines[:body_start])
        invented = f"# Documentation\n\n{toc}\n\n{body}"
        updated = f"{prefix}\n{invented}" if prefix else invented
        if content.endswith("\n") and not updated.endswith("\n"):
            updated = f"{updated}\n"
        return (updated, int(updated != original))

    @staticmethod
    def contract_anchorize(text: str) -> str:
        """Use the Python-Markdown anchor algorithm consumed by MkDocs.

        Returns:
            The resulting ``str``.

        """
        return _docs.FlextInfraDocsNative.toc.slugify(text, "-")

    @staticmethod
    def _contract_headings(
        content: str, depth: str
    ) -> flext_infra.p.Infra.DocsRenderedToc:
        """Parse real headings through the same Markdown extensions as MkDocs.

        Returns:
            The typed rendered heading inventory.

        """
        renderer = _docs.FlextInfraDocsNative.markdown.Markdown(
            extensions=[
                "attr_list",
                "md_in_html",
                "toc",
                _docs.FlextInfraDocsNative.superfences.SuperFencesCodeExtension(),
            ],
            extension_configs={"toc": {"toc_depth": depth}},
        )
        body = flext_infra.c.Infra.TOC_BLOCK_RE.sub("", content)
        lines = body.splitlines()
        renderer.convert(
            "\n".join(
                lines[FlextInfraUtilitiesDocsContract._contract_body_start(lines) :],
            ),
        )
        return flext_infra.m.Infra.DocsRenderedToc.model_validate(
            renderer,
            from_attributes=True,
        )

    @staticmethod
    def contract_title(content: str) -> str | None:
        """Read the authored H1, excluding frontmatter and fenced examples.

        Returns:
            The first rendered H1 label, or no title when none exists.

        """
        rendered = FlextInfraUtilitiesDocsContract._contract_headings(
            content, flext_infra.c.ParserBooleanToken.ONE
        )
        if not rendered.toc_tokens:
            return None
        return (
            unescape(rendered.toc_tokens[0].name)
            .replace("[", r"\[")
            .replace("]", r"\]")
        )

    @staticmethod
    def contract_build_toc(content: str) -> str:
        """Generate the managed TOC from real second- and third-level headings.

        Returns:
            The canonical TOC block, without headings inside code fences.

        """
        rendered = FlextInfraUtilitiesDocsContract._contract_headings(content, "2-3")
        items: MutableSequence[str] = []
        FlextInfraUtilitiesDocsContract._contract_toc_items(
            rendered.toc_tokens,
            items,
        )
        if not items:
            # An honest empty TOC block: no fake bullet, no sentinel text.
            return f"{flext_infra.c.Infra.TOC_START}\n\n{flext_infra.c.Infra.TOC_END}"
        return (
            f"{flext_infra.c.Infra.TOC_START}\n\n"
            + "\n".join(items)
            + f"\n\n{flext_infra.c.Infra.TOC_END}"
        )

    @staticmethod
    def _contract_toc_items(
        tokens: Sequence[flext_infra.p.Infra.DocsTocToken],
        items: MutableSequence[str],
        depth: int = 0,
    ) -> None:
        """Serialize rendered TOC labels with the formatter's Markdown escapes."""
        for token in tokens:
            title = (
                unescape(token.name)
                .replace("[", r"\[")
                .replace("]", r"\]")
                .replace("*", r"\*")
                .replace("_", r"\_")
            )
            indent = "  " * depth
            items.append(f"{indent}- [{title}](#{token.id})")
            FlextInfraUtilitiesDocsContract._contract_toc_items(
                token.children,
                items,
                depth + 1,
            )

    @staticmethod
    def docs_workspace_contract(
        repository_root: Path,
        *,
        source_project: flext_infra.p.Infra.RopeProject | None = None,
    ) -> t.JsonMapping:
        """Return the root docs contract using root ``pyproject.toml`` metadata.

        Returns:
            The root docs contract using root ``pyproject.toml`` metadata.

        """
        return FlextInfraUtilitiesDocsContract.docs_current_project_contract(
            repository_root,
            _typings.FlextInfraTypesAdapters.MAPPING.validate_python({}),
            source_project=source_project,
        )

    @staticmethod
    def docs_current_project_contract(
        project_root: Path,
        rendered_contract: t.JsonMapping,
        *,
        metadata_projection: flext_infra.p.Infra.CodegenFilePlan | None = None,
        source_project: flext_infra.p.Infra.RopeProject | None = None,
    ) -> t.JsonMapping:
        """Bind rendered API analysis to the pyproject bytes the run publishes.

        The planned ``pyproject.toml`` is the metadata the generation leaves
        behind, so the pages never lag one run behind a metadata change such as
        a renamed project.

        Returns:
            The resulting ``t.JsonMapping``.

        Raises:
            TypeError: If docs project metadata is missing.

        """
        payload = _docs.FlextInfraUtilitiesDocsScope.project_state(
            project_root,
            metadata_projection=metadata_projection,
            source_project=source_project,
        ).payload
        project_value = payload.get(flext_infra.c.Infra.PROJECT)
        if not isinstance(project_value, Mapping):
            msg = f"docs project metadata is missing: {project_root}"
            raise TypeError(msg)
        project = _typings.FlextInfraTypesAdapters.MAPPING.validate_python(
            project_value
        )
        urls_value = project.get("urls")
        urls = (
            _typings.FlextInfraTypesAdapters.MAPPING.validate_python(urls_value)
            if isinstance(urls_value, Mapping)
            else _typings.FlextInfraTypesAdapters.MAPPING.validate_python({})
        )
        docs_meta = (
            _pyproject.FlextInfraUtilitiesPyprojectConform
        ).docs_meta_from_payload(payload)
        project_name = str(project.get("name", "")).strip()
        classifiers_value = project.get("classifiers")
        codegen = (
            _utilities.FlextInfraUtilitiesProjectManagedArtifacts
            .load_codegen_inputs(project_root)
            .unwrap()
            .spec
        )
        updated = dict(rendered_contract)
        updated.update({
            "name": project_name,
            "description": str(project.get("description", "")).strip(),
            "version": str(project.get(flext_infra.c.Infra.VERSION, "")).strip(),
            "classifiers": list(classifiers_value)
            if isinstance(classifiers_value, list)
            else [],
            "site_title": str(docs_meta.get("site_title", "")).strip() or project_name,
            "site_url": str(
                urls.get("Documentation") or urls.get("Homepage") or "",
            ).strip(),
            "repo_url": str(
                urls.get("Repository") or urls.get("Homepage") or "",
            ).strip(),
            "exclude_docs": list(codegen.docs_publish_patterns),
        })
        validated = _typings.FlextInfraTypesAdapters.MAPPING.validate_python(updated)
        return dict(validated)

    @staticmethod
    def docs_file_plan(
        project: Path,
        path: Path,
        content: bytes | None,
        *,
        desired_mode: int | None,
        inputs: tuple[flext_infra.p.Cli.AtomicFileState, ...] = (),
    ) -> flext_infra.p.Result[flext_infra.p.Infra.CodegenFilePlan]:
        """Plan one exact docs artifact without publishing it.

        Returns:
            The resulting ``p.Result[p.Infra.CodegenFilePlan]``.

        """
        if (
            not project.is_absolute()
            or not path.is_absolute()
            or ".." in project.parts
            or ".." in path.parts
            or not path.is_relative_to(project)
        ):
            return flext_infra.r[flext_infra.p.Infra.CodegenFilePlan].fail(
                f"unsafe docs publication target: {path}",
            )
        if (content is None) != (desired_mode is None):
            return flext_infra.r[flext_infra.p.Infra.CodegenFilePlan].fail(
                f"docs desired bytes and mode differ: {path}",
            )
        before = (
            _utilities.FlextInfraUtilitiesCodegenFilePlan
        ).codegen_target_snapshot(path)
        if before.failure:
            return flext_infra.r[flext_infra.p.Infra.CodegenFilePlan].from_failure(
                before
            )
        return flext_infra.r[flext_infra.p.Infra.CodegenFilePlan].ok(
            flext_infra.m.Infra.CodegenFilePlan(
                project=project,
                path=path,
                before=before.value,
                desired_content=content,
                desired_mode=desired_mode,
                owner="docs",
                policy="full",
                inputs=inputs,
            ),
        )

    @staticmethod
    def docs_write_if_needed(
        path: Path,
        content: str,
        *,
        apply: bool,
    ) -> flext_infra.p.Infra.GeneratedFile:
        """Write generated content only when needed and allowed.

        This imperative helper belongs to non-generation docs fixers. Generated
        documentation uses :meth:`docs_file_plan` and the shared codegen publisher.

        Returns:
            The resulting ``m.Infra.GeneratedFile``.

        """
        exists = path.exists()
        current = (
            path.read_text(encoding=flext_infra.c.DEFAULT_ENCODING) if exists else ""
        )
        normalized = (
            FlextInfraUtilitiesDocsContract.contract_update_toc(content)[0]
            if path.suffix == ".md"
            else content
        )
        drift = exists and current != normalized
        created = not exists
        if apply and (drift or created):
            path.parent.mkdir(parents=True, exist_ok=True)
            _ = path.write_text(normalized, encoding=flext_infra.c.DEFAULT_ENCODING)
        return flext_infra.m.Infra.GeneratedFile(
            path=path.as_posix(),
            changed=drift or created,
            written=apply and (drift or created),
        )


__all__: list[str] = ["FlextInfraUtilitiesDocsContract"]
