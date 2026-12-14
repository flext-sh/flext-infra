"""Docs scope selection helpers.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import MutableMapping
from pathlib import Path
from typing import TYPE_CHECKING

import flext_infra
from flext_infra import p
from flext_infra._utilities import _docs, _pyproject

if TYPE_CHECKING:
    from collections.abc import Sequence


class FlextInfraUtilitiesDocsScopeSelection:
    """Resolve selected docs project names into DocScope models."""

    @staticmethod
    def _selected_project_scopes(
        repository_root: Path,
        discovered: Sequence[p.Infra.ProjectInfo],
        selected_names: Sequence[str],
        output_dir: Path | str,
    ) -> Sequence[p.Infra.DocScope]:
        """Build docs scopes for selected project names.

        Returns:
            The resulting ``Sequence[p.Infra.DocScope]``.

        Raises:
            ValueError: If a requested documentation scope does not resolve.

        """
        project_by_name = FlextInfraUtilitiesDocsScopeSelection._project_by_name(
            discovered,
        )
        scopes: list[p.Infra.DocScope] = []
        for name in selected_names:
            scope = FlextInfraUtilitiesDocsScopeSelection._selected_scope(
                repository_root,
                name,
                project_by_name,
                output_dir,
            )
            if scope is None:
                msg = f"docs project selector does not resolve: {name}"
                raise ValueError(msg)
            if _docs.FlextInfraUtilitiesDocsScope.is_curated_docs_scope(scope) and any(
                selected.path == scope.path for selected in scopes
            ):
                continue
            scopes.append(scope)
        return tuple(scopes)

    @staticmethod
    def _selected_scope(
        repository_root: Path,
        name: str,
        project_by_name: MutableMapping[str, p.Infra.ProjectInfo],
        output_dir: Path | str,
    ) -> p.Infra.DocScope | None:
        """Build one selected scope from discovery or a local path.

        Returns:
            The resulting ``m.Infra.DocScope | None``.

        """
        selected = project_by_name.get(name)
        if selected is not None:
            return FlextInfraUtilitiesDocsScopeSelection._doc_scope(
                project=selected,
                output_dir=output_dir,
                repository_root=repository_root,
            )
        return FlextInfraUtilitiesDocsScopeSelection._optional_path_scope(
            repository_root,
            name,
            output_dir,
        )

    @staticmethod
    def _project_by_name(
        discovered: Sequence[p.Infra.ProjectInfo],
    ) -> MutableMapping[str, p.Infra.ProjectInfo]:
        """Index discovered projects by canonical and directory names.

        Returns:
            The resulting ``MutableMapping[str, m.Infra.ProjectInfo]``.

        """
        project_by_name: MutableMapping[str, p.Infra.ProjectInfo] = {}
        for project in discovered:
            project_by_name.setdefault(project.name, project)
            project_by_name.setdefault(project.path.name, project)
        return project_by_name

    @staticmethod
    def _optional_path_scope(
        repository_root: Path,
        name: str,
        output_dir: Path | str,
    ) -> p.Infra.DocScope | None:
        """Build an explicitly selected project or curated documentation site.

        Returns:
            The resulting ``m.Infra.DocScope | None``.

        Raises:
            ValueError: If docs project selector escapes repository; or if
                ``roots.failure``.

        """
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts:
            msg = f"docs project selector escapes repository: {name}"
            raise ValueError(msg)
        project_root = repository_root / relative
        roots = _docs.FlextInfraUtilitiesDocsScope.docs_repository_roots(
            repository_root,
            (project_root,),
        )
        if roots.failure:
            raise ValueError(
                roots.error or f"docs project path is unsafe: {project_root}",
            )
        if project_root not in roots.value:
            return None
        if _docs.FlextInfraUtilitiesDocsScope.project_state(project_root).payload:
            return FlextInfraUtilitiesDocsScopeSelection._governed_scope(
                project_root,
                output_dir,
                repository_root=repository_root,
            )
        if _docs.FlextInfraUtilitiesDocsScope.physical_file_exists(
            project_root / flext_infra.c.PYPROJECT_FILENAME,
        ) or not (_docs.FlextInfraUtilitiesDocsScope).docs_mkdocs_config_paths(
            project_root
        ):
            return None
        return flext_infra.m.Infra.DocScope(
            name=relative.as_posix(),
            path=project_root,
            report_dir=FlextInfraUtilitiesDocsScopeSelection._report_directory(
                project_root,
                output_dir,
            ),
            project_class=flext_infra.c.Infra.DOCS_CURATED_PROJECT_CLASS,
            package_name="",
            repository_root_override=repository_root,
        )

    @staticmethod
    def _report_directory(project_root: Path, output_dir: Path | str) -> Path:
        """Return one lexical report path owned by its project root.

        Returns:
            One lexical report path owned by its project root.

        Raises:
            ValueError: If docs output directory must be relative to each project root,
                got.

        """
        relative = Path(output_dir)
        if relative.is_absolute() or ".." in relative.parts:
            # Each scope anchors its own reports under its own root, so the
            # argument is a project-relative directory. An absolute path is
            # rejected even when it happens to sit inside one of the roots:
            # it would force every member scope into a single owner.
            msg = (
                "docs output directory must be relative to each project root, "
                f"got {relative} for {project_root}"
            )
            raise ValueError(msg)
        return project_root / relative

    @staticmethod
    def _doc_scope(
        *,
        project: p.Infra.ProjectInfo,
        output_dir: Path | str,
        repository_root: Path,
    ) -> p.Infra.DocScope:
        """Build one canonical docs scope model.

        Returns:
            The resulting ``m.Infra.DocScope``.

        """
        resolved = project.path
        return flext_infra.m.Infra.DocScope(
            name=project.name,
            path=resolved,
            report_dir=FlextInfraUtilitiesDocsScopeSelection._report_directory(
                resolved,
                output_dir,
            ),
            project_class=project.project_class,
            package_name=project.package_name,
            documentation_language=(
                _docs.FlextInfraUtilitiesDocsScope
            ).docs_documentation_language(
                _docs.FlextInfraUtilitiesDocsScope.project_state(resolved).docs_meta
            ),
            repository_root_override=repository_root,
        )

    @staticmethod
    def _governed_scope(
        project_root: Path,
        output_dir: Path | str,
        *,
        repository_root: Path,
        projection: p.Infra.CodegenFilePlan | None = None,
    ) -> p.Infra.DocScope:
        """Build docs scope for a governed project root.

        ``projection`` is the candidate pyproject a generation plans for the
        root; it stands for the live file until that file is published.

        Returns:
            The resulting ``m.Infra.DocScope``.

        """
        payload = _docs.FlextInfraUtilitiesDocsScope.project_state(
            project_root, metadata_projection=projection
        ).payload
        docs_meta = (
            _pyproject.FlextInfraUtilitiesPyprojectConform
        ).docs_meta_from_payload(payload)
        project_name = (
            _pyproject.FlextInfraUtilitiesPyprojectConform
        ).project_name_from_payload(project_root, payload)
        return flext_infra.m.Infra.DocScope(
            name=project_name,
            metadata_projection=(
                flext_infra.m.Infra.CodegenFilePlan.model_validate(
                    projection, from_attributes=True
                )
                if projection is not None
                else None
            ),
            documentation_language=(
                _docs.FlextInfraUtilitiesDocsScope
            ).docs_documentation_language(docs_meta),
            path=project_root,
            report_dir=FlextInfraUtilitiesDocsScopeSelection._report_directory(
                project_root,
                output_dir,
            ),
            project_class=_docs.FlextInfraUtilitiesDocsScope.classify_project_from_meta(
                project_name,
                docs_meta,
            ),
            package_name=(
                _pyproject.FlextInfraUtilitiesPyprojectConform
            ).package_name_from_payload(
                project_root,
                payload,
                docs_meta,
            ),
            repository_root_override=repository_root,
        )


__all__: list[str] = ["FlextInfraUtilitiesDocsScopeSelection"]
