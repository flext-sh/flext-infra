"""Per-project artifact rendering for documentation generation.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import flext_infra
from flext_infra import _utilities
from flext_infra._utilities import _docs
from flext_infra._utilities._docs import (
    FlextInfraUtilitiesDocsContract,
    FlextInfraUtilitiesDocsGeneratePlan,
)

if TYPE_CHECKING:
    from flext_infra import p


class FlextInfraUtilitiesDocsGenerateProject(
    FlextInfraUtilitiesDocsGeneratePlan,
):
    """Render the complete desired artifact inventory for one project scope."""

    @staticmethod
    def _module_names(
        scope: p.Infra.DocScope,
        *,
        source_project: p.Infra.RopeProject,
    ) -> list[str]:
        """Return the public top-level modules of the scope's package.

        The public API is what the package itself declares public: every
        top-level module whose name is not private. It is derived from the
        package tree, never listed per distribution in configuration.

        Returns:
            The public top-level modules of the scope's package.

        """
        if not scope.package_name:
            return []
        package_dir = scope.path / flext_infra.c.Infra.DEFAULT_SRC_DIR / scope.package_name
        if not source_project.source_query(package_dir, "isdir"):
            return []
        return [
            f"{scope.package_name}.{module.stem}"
            for module in sorted(source_project.source_children(package_dir))
            if module.suffix == ".py" and not module.stem.startswith("_")
        ]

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
        if source_project is None:
            declared = _utilities.FlextInfraUtilitiesCodegenFilePlan.codegen_compose_file_plans(
                (
                    *scope.declared_files,
                    *(
                        (scope.metadata_projection,)
                        if scope.metadata_projection is not None
                        else ()
                    ),
                ),
                ordered=True,
            )
            with _utilities.FlextInfraUtilitiesWorkspaceSnapshot.workspace_candidate_project(
                scope.repository_root,
                declared_files=declared,
                project_roots=(scope.path,),
            ) as candidate:
                return (
                    FlextInfraUtilitiesDocsGenerateProject.docs_project_api_artifacts(
                        scope, width=width, source_project=candidate
                    )
                )
        module_names = FlextInfraUtilitiesDocsGenerateProject._module_names(
            scope, source_project=source_project
        )
        api_root = scope.path / "docs/api-reference/generated"
        rendered = [
            (
                api_root / "public-api.md",
                _docs.FlextInfraUtilitiesDocsRender.docs_directive_page(
                    f"{scope.name} "
                    f"{scope.documentation_text(flext_infra.c.Infra.DocumentationText.PUBLIC_API)}",
                    scope.package_name,
                    width=width,
                    documentation_language=scope.documentation_language,
                ),
            ),
            (
                api_root / "modules/index.md",
                _docs.FlextInfraUtilitiesDocsRender.docs_modules_index(
                    scope, module_names, width=width
                ),
            ),
        ]
        for module_name in module_names:
            relative = module_name.removeprefix(f"{scope.package_name}.").replace(
                ".",
                "/",
            )
            rendered.append((
                api_root / "modules" / f"{relative}.md",
                _docs.FlextInfraUtilitiesDocsRender.docs_directive_page(
                    module_name, module_name, width=width
                ),
            ))
        return rendered

    @staticmethod
    def docs_project_artifacts(
        scope: p.Infra.DocScope,
        *,
        repository_root: Path,
        source_project: p.Infra.RopeProject | None = None,
    ) -> p.Result[tuple[flext_infra.t.Infra.DocsRenderedArtifactTuple, ...]]:
        """Render the complete target inventory for one FLEXT project.

        Returns:
            The resulting
                ``p.Result[tuple[flext_infra.t.Infra.DocsRenderedArtifactTuple, ...]]``.

        """
        if source_project is None:
            declared = _utilities.FlextInfraUtilitiesCodegenFilePlan.codegen_compose_file_plans(
                (
                    *scope.declared_files,
                    *(
                        (scope.metadata_projection,)
                        if scope.metadata_projection is not None
                        else ()
                    ),
                ),
                ordered=True,
            )
            with _utilities.FlextInfraUtilitiesWorkspaceSnapshot.workspace_candidate_project(
                repository_root,
                declared_files=declared,
                project_roots=(scope.path,),
            ) as candidate:
                return FlextInfraUtilitiesDocsGenerateProject.docs_project_artifacts(
                    scope, repository_root=repository_root, source_project=candidate
                )
        tooling = _utilities.FlextInfraUtilitiesProjectManagedArtifacts.load_tooling_inputs(
            scope.path
        )
        if tooling.failure:
            return flext_infra.r[
                tuple[flext_infra.t.Infra.DocsRenderedArtifactTuple, ...]
            ].from_failure(tooling)
        width = _docs.FlextInfraUtilitiesDocsRender.docs_markdown_line_length(
            tooling.value.document
        )
        guides = _docs.FlextInfraUtilitiesDocsGuides.docs_project_guides_artifacts(
            scope,
            repository_root=repository_root,
            width=width,
        )
        if guides.failure:
            return flext_infra.r[
                tuple[flext_infra.t.Infra.DocsRenderedArtifactTuple, ...]
            ].from_failure(
                guides,
            )
        guide_paths = {
            path
            for path in (scope.path / "docs/guides").glob("*.md")
            if path.name != "README.md" and path.is_file()
        }
        guide_contents = (
            {
                path: path.read_text(encoding=flext_infra.c.DEFAULT_ENCODING)
                for path in guide_paths
            }
            if scope.documentation_language == "pt-BR"
            else {}
        )
        for _project, path, content in guides.value:
            if content is None:
                guide_paths.discard(path)
                guide_contents.pop(path, None)
            else:
                guide_paths.add(path)
                guide_contents[path] = content
        guide_titles = {
            path: title
            for path, content in guide_contents.items()
            if scope.documentation_language == "pt-BR"
            and (title := FlextInfraUtilitiesDocsContract.contract_title(content))
        }
        analyzed_contract = _docs.FlextInfraUtilitiesDocsApi.public_contract(
            scope.path,
            scope.package_name,
            rope_project=source_project,
        )
        contract = FlextInfraUtilitiesDocsContract.docs_current_project_contract(
            scope.path,
            analyzed_contract,
            source_project=source_project,
        )
        module_names = FlextInfraUtilitiesDocsGenerateProject._module_names(
            scope, source_project=source_project
        )
        # The workspace root authors its guides index; member projects receive
        # the generated index. Rendering the root index would overwrite the
        # curated source that every member projection derives from.
        guides_index: list[tuple[Path, str]] = (
            []
            if scope.name == flext_infra.c.Infra.RK_ROOT
            else [
                (
                    scope.path / "docs/guides/README.md",
                    _docs.FlextInfraUtilitiesDocsRender.docs_guides_index(
                        scope,
                        guide_paths=tuple(sorted(guide_paths)),
                        guide_titles=guide_titles,
                        width=width,
                    ),
                )
            ]
        )
        rendered: list[tuple[Path, str]] = [
            (
                scope.path / "README.md",
                _docs.FlextInfraUtilitiesDocsRender.docs_project_readme(
                    scope, contract, width=width
                ),
            ),
            (
                scope.path / "docs/index.md",
                _docs.FlextInfraUtilitiesDocsRender.docs_project_index(
                    scope, contract, width=width
                ),
            ),
            *guides_index,
            (
                scope.path / "docs/api-reference/README.md",
                _docs.FlextInfraUtilitiesDocsRender.api_readme(
                    scope, contract, module_names, width=width
                ),
            ),
            (
                scope.path / "mkdocs.yml",
                (
                    # A standalone repository publishes its root MkDocs site
                    # under the canonical repository identity: the per-project
                    # " Documentation" suffix belongs to member sites, never to
                    # the repository root (root title contract, c6db82fb2).
                    _docs.FlextInfraUtilitiesDocsRender.docs_root_mkdocs(
                        contract,
                        ("src",),
                        repository_root=scope.path,
                        documentation_language=scope.documentation_language,
                    )
                    if scope.path == repository_root
                    else _docs.FlextInfraUtilitiesDocsRender.docs_project_mkdocs(
                        scope,
                        contract,
                    )
                ),
            ),
            (
                scope.path / "docs/api-reference/generated/overview.md",
                _docs.FlextInfraUtilitiesDocsRender.docs_overview_page(
                    scope, contract, module_names, width=width
                ),
            ),
            *FlextInfraUtilitiesDocsGenerateProject.docs_project_api_artifacts(
                scope, width=width, source_project=source_project
            ),
        ]
        pruned = FlextInfraUtilitiesDocsGenerateProject._prune_generated_tree_artifacts(
            scope.path,
            scope.path / "docs/api-reference/generated",
            rendered,
        )
        if pruned.failure:
            return flext_infra.r[
                tuple[flext_infra.t.Infra.DocsRenderedArtifactTuple, ...]
            ].from_failure(
                pruned,
            )
        return FlextInfraUtilitiesDocsGenerateProject.docs_normalize_artifacts((
            *((scope.path, path, content) for path, content in rendered),
            *guides.value,
            *pruned.value,
        ))


__all__: list[str] = ["FlextInfraUtilitiesDocsGenerateProject"]
