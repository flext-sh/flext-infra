"""Root-owned project-guide generation for documentation utilities.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import hashlib
from itertools import pairwise
from pathlib import Path
from typing import TYPE_CHECKING

from flext_cli import u

import flext_infra
from flext_infra import _utilities, t
from flext_infra._utilities import _docs

if TYPE_CHECKING:
    from collections.abc import Mapping, MutableMapping


class FlextInfraUtilitiesDocsGuides:
    """Project guide projections derived from root ``docs/guides`` sources."""

    @staticmethod
    def _make_contract_content(source: str, rendered: str, path: Path) -> str:
        """Project uniquely owned, non-overlapping sections using native headings.

        Returns:
            The guide with its catalog sections replaced and other bytes preserved.

        Raises:
            ValueError: A section is missing, ambiguous, or overlaps another section.

        """
        declared = u.Cli.markdown_headings(rendered)
        if not declared:
            msg = "Make contract template must declare its section headings"
            raise ValueError(msg)
        headings = u.Cli.markdown_headings(source)
        lines = source.splitlines(keepends=True)
        rendered_lines = rendered.splitlines(keepends=True)
        replacements: list[tuple[int, int, str]] = []
        for heading in declared:
            matches = tuple(
                item
                for item in headings
                if item.level == heading.level and item.text == heading.text
            )
            if len(matches) != 1:
                msg = (
                    f"Make contract section is absent or ambiguous: {path}: "
                    f"{heading.text}"
                )
                raise ValueError(msg)
            selected = matches[0]
            end = next(
                (
                    item.line - 1
                    for item in headings
                    if item.line > selected.line and item.level <= selected.level
                ),
                len(lines),
            )
            rendered_end = next(
                (
                    item.line - 1
                    for item in declared
                    if item.line > heading.line and item.level <= heading.level
                ),
                len(rendered_lines),
            )
            section = "".join(rendered_lines[heading.line - 1 : rendered_end])
            replacements.append((selected.line - 1, end, section.rstrip() + "\n\n"))
        ordered = sorted(replacements)
        if any(left[1] > right[0] for left, right in pairwise(ordered)):
            msg = f"Make contract sections overlap: {path}"
            raise ValueError(msg)
        for start, end, section in reversed(ordered):
            lines[start:end] = (section,)
        return "".join(lines)

    @staticmethod
    def docs_make_contract_plans(
        repository_root: Path,
        declared_files: tuple[flext_infra.p.Infra.CodegenFilePlan, ...] = (),
    ) -> flext_infra.p.Result[tuple[flext_infra.m.Infra.CodegenFilePlan, ...]]:
        """Plan the declared catalog section against its original guide.

        Returns:
            The mixed-file effect, empty when undeclared, or the original failure.

        """
        result = flext_infra.r[tuple[flext_infra.m.Infra.CodegenFilePlan, ...]]
        owner = (_utilities.FlextInfraUtilitiesProjectDiscovery).runtime_owner_root(
            repository_root
        )
        if owner.failure:
            return result.from_failure(owner)
        repository_root = owner.value
        loaded = (
            _utilities.FlextInfraUtilitiesProjectManagedArtifacts
        ).load_codegen_inputs(repository_root)
        if loaded.failure:
            return result.from_failure(loaded)
        make = loaded.value.spec.make
        if make.docs.contract_guide is None:
            return result.ok(())
        path = repository_root / make.docs.contract_guide
        declared = (
            _utilities.FlextInfraUtilitiesCodegenFilePlan
        ).codegen_compose_file_plans(declared_files)
        previous = next((plan for plan in declared if plan.path == path), None)
        captured = (
            flext_infra.r[flext_infra.p.Cli.AtomicFileState].ok(previous.before)
            if previous is not None
            else u.Cli.atomic_read_binary_file_state(path, required=True)
        )
        if captured.failure:
            return result.from_failure(captured)
        content = (
            previous.desired_content if previous is not None else captured.value.content
        )
        if content is None:
            return result.fail(f"declared Make contract guide is absent: {path}")
        source = content.decode(flext_infra.c.DEFAULT_ENCODING)
        return _docs.FlextInfraUtilitiesDocsRender.docs_make_contract(make).map(
            lambda rendered: (
                flext_infra.m.Infra.CodegenFilePlan(
                    project=repository_root,
                    path=path,
                    before=captured.value,
                    desired_content=FlextInfraUtilitiesDocsGuides._make_contract_content(
                        source, u.Cli.markdown_align_tables(rendered.rendered), path
                    ).encode(flext_infra.c.DEFAULT_ENCODING),
                    desired_mode=(
                        previous.desired_mode
                        if previous is not None
                        else captured.value.mode
                    ),
                    owner="docs",
                    policy="merge",
                    tracking=previous.tracking if previous is not None else "versioned",
                    index_before=(
                        previous.index_before if previous is not None else None
                    ),
                    tracking_dependencies=(
                        previous.tracking_dependencies if previous is not None else ()
                    ),
                    inputs=(
                        *loaded.value.sources,
                        *rendered.source_states,
                        *(previous.inputs if previous is not None else ()),
                    ),
                ),
            )
        )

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
        title = Path(guide_name).stem.replace("_", " ").replace("-", " ").strip()
        heading = next(iter(u.Cli.markdown_headings(content)), None)
        if heading is not None:
            title = heading.text or title
        body = u.Cli.markdown_wrap(
            f"# {project_name} - {title}\n\n"
            f"> Project profile: `{project_name}`\n\n"
            "This guide is maintained once in the FLEXT workspace and is not "
            "copied into members. Read it on the branch this project integrates "
            f"on:\n\n[{title}]({guide_url})\n",
            width,
        )
        return _docs.FlextInfraUtilitiesDocsContract.contract_update_toc(
            f"{flext_infra.c.Infra.DOCS_PROJECTION_MARKER}\n"
            f"<!-- Source of truth: `<workspace-root>/docs/guides/{guide_name}`; "
            "adjust that workspace source, never this member projection. -->\n\n"
            f"{body}",
        )[0]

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
        lines = content.split("\n")
        index = flext_infra.c.Infra.DOCS_OWNED_HEADER_LINES
        recorded: str | None = None
        if (
            len(lines) > index
            and lines[index].startswith(
                flext_infra.c.Infra.DOCS_PROJECTION_DIGEST_PREFIX
            )
            and lines[index].endswith(flext_infra.c.Infra.DOCS_PROJECTION_DIGEST_SUFFIX)
        ):
            recorded = lines[index][
                len(flext_infra.c.Infra.DOCS_PROJECTION_DIGEST_PREFIX) : -len(
                    flext_infra.c.Infra.DOCS_PROJECTION_DIGEST_SUFFIX
                )
            ]
            del lines[index]
        covered = "\n".join(lines).encode(flext_infra.c.DEFAULT_ENCODING)
        return recorded, hashlib.sha256(covered).hexdigest()

    @classmethod
    def docs_sealed_guide_projection(cls, content: str) -> str:
        """Record the projection digest after the ownership header.

        Returns:
            The projection with its digest line.

        """
        _, digest = cls.docs_guide_projection_digest(content)
        lines = content.split("\n")
        index = flext_infra.c.Infra.DOCS_OWNED_HEADER_LINES
        lines.insert(
            index,
            f"{flext_infra.c.Infra.DOCS_PROJECTION_DIGEST_PREFIX}{digest}"
            f"{flext_infra.c.Infra.DOCS_PROJECTION_DIGEST_SUFFIX}",
        )
        return "\n".join(lines)

    @classmethod
    def docs_verify_owned_guide_projections(
        cls, destination_root: Path
    ) -> flext_infra.p.Result[tuple[t.Infra.DocsRenderedArtifactTuple, ...]]:
        """Fail closed on a member guide projection that is not generated bytes.

        A standalone checkout has no workspace source to regenerate from, so
        each owned projection proves itself through its recorded digest.

        Returns:
            No artifacts, or the first unsealed or hand-edited projection.

        """
        _, destinations = cls._classified_guide_sources(
            destination_root, destination_root
        )
        for path in sorted(cls._owned_destinations(destinations)):
            recorded, actual = cls.docs_guide_projection_digest(destinations[path])
            if recorded != actual:
                return flext_infra.r[
                    tuple[t.Infra.DocsRenderedArtifactTuple, ...]
                ].fail(
                    f"generated guide projection differs from its generated bytes "
                    f"(recorded={recorded}, actual={actual}): {path}; change "
                    "<workspace-root>/docs/guides and regenerate through make "
                    "check from the workspace root",
                )
        return flext_infra.r[tuple[t.Infra.DocsRenderedArtifactTuple, ...]].ok(())

    @staticmethod
    def docs_sanitize_internal_anchor_links(content: str) -> str:
        """Replace local Markdown links with text while retaining external links.

        Returns:
            The resulting ``str``.

        """
        preserved = (
            *(
                f"{scheme}:"
                for scheme in sorted(flext_infra.c.Infra.DOCS_EXTERNAL_SCHEMES)
            ),
            flext_infra.c.Infra.DOCS_FRAGMENT_PREFIX,
        )

        # The declared scheme catalog is the only authority for what survives:
        # a second list here drifted into preserving `http://` while the
        # insecure scheme is rejected elsewhere.
        return u.Cli.markdown_unlink(
            content,
            lambda link: not link.image and not link.target.startswith(preserved),
        )

    @staticmethod
    def _classified_guide_sources(
        source_root: Path,
        destination_root: Path,
        declared_files: tuple[flext_infra.p.Infra.CodegenFilePlan, ...] = (),
    ) -> tuple[MutableMapping[Path, str], MutableMapping[Path, str]]:
        """Read the canonical guides and their current scope projections.

        Returns:
            The resulting ``(sources, destinations)`` mapping pair.

        """
        sources, destinations = (
            {
                path: path.read_text(encoding=flext_infra.c.DEFAULT_ENCODING)
                for path in sorted(root.glob("*.md"))
                if path.name != "README.md" and path.is_file()
            }
            for root in (source_root, destination_root)
        )
        for plan in declared_files:
            if plan.path.parent != source_root:
                continue
            if plan.desired_content is None:
                sources.pop(plan.path, None)
            else:
                sources[plan.path] = plan.desired_content.decode(
                    flext_infra.c.DEFAULT_ENCODING
                )
        return sources, destinations

    @staticmethod
    def _owned_destinations(
        destinations: Mapping[Path, str],
    ) -> set[Path]:
        """Collect destination guides still carrying a canonical ownership header.

        Returns:
            The resulting ``set[Path]``.

        """
        owned: set[Path] = set()
        for path, content in destinations.items():
            lines = content.splitlines()
            source_headers = {
                (
                    f"<!-- Source of truth: `docs/guides/{path.name}`; "
                    "adjust that source, never this projection. -->"
                ),
                (
                    f"<!-- Source of truth: `docs/guides/{path.name}`; "
                    "adjust that workspace source, never this member projection. -->"
                ),
                (
                    f"<!-- Source of truth: `<workspace-root>/docs/guides/{path.name}`"
                    "; adjust that workspace source, never this member projection. -->"
                ),
            }
            # The source-of-truth declaration names the owning guide; the
            # regeneration marker above it is rewritten on every projection.
            if (
                len(lines) >= flext_infra.c.Infra.DOCS_OWNED_HEADER_LINES
                and lines[1] in source_headers
            ):
                owned.add(path)
        return owned

    @classmethod
    def _rendered_guide_artifacts(
        cls,
        scope: flext_infra.p.Infra.DocScope,
        workspace_root: Path,
        sources: Mapping[Path, str],
        destinations: Mapping[Path, str],
        width: int,
    ) -> flext_infra.p.Result[list[t.Infra.DocsRenderedArtifactTuple]]:
        """Render every canonical guide and drop retired owned projections.

        Returns:
            The resulting ``p.Result[list[t.Infra.DocsRenderedArtifactTuple]]``.

        Raises:
            ValueError: If issues.

        """
        owned = cls._owned_destinations(destinations)
        loaded = (
            _utilities.FlextInfraUtilitiesProjectManagedArtifacts
        ).load_codegen_inputs(
            workspace_root,
        )
        if loaded.failure:
            return flext_infra.r[list[t.Infra.DocsRenderedArtifactTuple]].from_failure(
                loaded
            )
        effective_verbs = (
            *loaded.value.spec.make.verbs,
            *(
                loaded.value.spec.repository.extra_verbs
                if loaded.value.spec.repository
                else ()
            ),
        )
        destination_root = scope.path / flext_infra.c.Infra.DIR_DOCS / "guides"
        artifacts: list[t.Infra.DocsRenderedArtifactTuple] = []
        for source_path, source in sorted(sources.items()):
            destination = destination_root / source_path.name
            if destination in destinations and destination not in owned:
                return flext_infra.r[list[t.Infra.DocsRenderedArtifactTuple]].fail(
                    f"canonical guide collides with protected custom guide: "
                    f"{destination}",
                )
            relative_path = source_path.relative_to(workspace_root).as_posix()
            contract_mixin = _docs.FlextInfraUtilitiesDocsCommandContract
            issues = contract_mixin.docs_command_contract_content_issues(
                source,
                relative_path=relative_path,
                effective_verbs=effective_verbs,
            )
            if issues:
                first = issues[0]
                msg = f"{first.file}: {first.message}"
                raise ValueError(msg)
            rendered = FlextInfraUtilitiesDocsGuides.docs_project_guide_content(
                source,
                scope.name,
                source_path.name,
                _docs.FlextInfraUtilitiesDocsRender.docs_governance_link(
                    flext_infra.c.Infra.GITHUB_REPO_URL,
                    f"{flext_infra.c.Infra.DIR_DOCS}/guides/{source_path.name}",
                    governance_source=scope.governance_source,
                ),
                width=width,
            )
            artifacts.append((
                scope.path,
                destination,
                cls.docs_sealed_guide_projection(
                    cls.docs_sanitize_internal_anchor_links(rendered),
                ),
            ))
        expected_paths = {destination_root / path.name for path in sources}
        artifacts.extend(
            (scope.path, path, None) for path in sorted(owned - expected_paths)
        )
        return flext_infra.r[list[t.Infra.DocsRenderedArtifactTuple]].ok(artifacts)

    @classmethod
    def docs_project_guides_artifacts(
        cls,
        scope: flext_infra.p.Infra.DocScope,
        *,
        repository_root: Path,
        width: int,
    ) -> flext_infra.p.Result[tuple[t.Infra.DocsRenderedArtifactTuple, ...]]:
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
        if not scope.path.is_relative_to(repository_root):
            return flext_infra.r[tuple[t.Infra.DocsRenderedArtifactTuple, ...]].fail(
                f"docs guide scope escapes repository {repository_root}: {scope.path}",
            )
        workspace = _utilities.FlextInfraUtilitiesProjectDiscovery.runtime_owner_root(
            repository_root,
        )
        if workspace.failure:
            return flext_infra.r[
                tuple[t.Infra.DocsRenderedArtifactTuple, ...]
            ].from_failure(
                workspace,
            )
        source_root = workspace.value / flext_infra.c.Infra.DIR_DOCS / "guides"
        destination_root = scope.path / flext_infra.c.Infra.DIR_DOCS / "guides"
        if source_root == destination_root.resolve():
            # Same-root inputs are authoritative, never their own projections;
            # a standalone member's owned projections verify their digests.
            return cls.docs_verify_owned_guide_projections(destination_root)
        sources, destinations = cls._classified_guide_sources(
            source_root, destination_root, scope.declared_files
        )
        artifacts = cls._rendered_guide_artifacts(
            scope,
            workspace.value,
            sources,
            destinations,
            width,
        )
        return artifacts.flat_map(
            _docs.FlextInfraUtilitiesDocsGeneratePlan.docs_normalize_artifacts
        )


__all__: list[str] = ["FlextInfraUtilitiesDocsGuides"]
