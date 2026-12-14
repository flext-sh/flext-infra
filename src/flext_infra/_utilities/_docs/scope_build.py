"""Docs scope construction helpers.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING

import flext_infra
from flext_infra import _utilities, p
from flext_infra._utilities import _docs, _pyproject
from flext_infra._utilities._docs import FlextInfraUtilitiesDocsScopeSelection

if TYPE_CHECKING:
    from pathlib import Path


class FlextInfraUtilitiesDocsScopeBuild(
    FlextInfraUtilitiesDocsScopeSelection,
):
    """Build canonical DocScope models for docs commands."""

    @staticmethod
    def _selected_project_names(
        repository_root: Path,
        projects: Sequence[str] | None,
    ) -> list[str]:
        """Return normalized project filters for docs-scoped operations.

        Returns:
            Normalized project filters for docs-scoped operations.

        Raises:
            ValueError: If an explicit project selection is empty.

        """
        if projects is None:
            return []
        selected = (_utilities.FlextInfraUtilitiesBase).normalize_sequence_values(
            projects
        )
        if not selected:
            msg = f"docs project selection is empty for {repository_root}"
            raise ValueError(msg)
        return list(selected)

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
        try:
            scopes = FlextInfraUtilitiesDocsScopeBuild._build_scopes_unchecked(
                repository_root,
                projects,
                output_dir,
                include_root=include_root,
                root_projection=root_projection,
            )
        except flext_infra.c.EXC_OS_TYPE_VALUE as exc:
            return flext_infra.r[Sequence[p.Infra.DocScope]].fail_op(
                "scope resolution", exc
            )
        return flext_infra.r[Sequence[p.Infra.DocScope]].ok(scopes)

    @staticmethod
    def _build_scopes_unchecked(
        repository_root: Path,
        projects: Sequence[str] | None,
        output_dir: Path | str,
        *,
        include_root: bool,
        root_projection: p.Infra.CodegenFilePlan | None,
    ) -> Sequence[p.Infra.DocScope]:
        """Build docs scopes without exception wrapping.

        Returns:
            The resulting ``Sequence[p.Infra.DocScope]``.

        Raises:
            ValueError: If the physical repository root is missing.

        """
        resolved_root = _docs.FlextInfraUtilitiesDocsScope.absolute_lexical(
            repository_root
        )
        if not _docs.FlextInfraUtilitiesDocsScope.physical_directory_exists(
            resolved_root
        ):
            msg = f"docs repository root is missing: {resolved_root}"
            raise ValueError(msg)
        project_state = _docs.FlextInfraUtilitiesDocsScope.project_state(
            resolved_root, metadata_projection=root_projection
        )
        is_enabled = _docs.FlextInfraUtilitiesDocsScope.scope_enabled(
            project_state.docs_meta,
        )
        discovered = FlextInfraUtilitiesDocsScopeBuild._discover_projects(
            resolved_root,
        )
        has_declared_members = bool(
            (_pyproject.FlextInfraUtilitiesPyprojectConform).workspace_project_paths(
                resolved_root
            ),
        )
        has_child_projects = any(
            project.path.resolve() != resolved_root for project in discovered
        )
        # Git declarations own workspace composition. A standalone project's
        # configuration cannot turn its documentation into an aggregate scope.
        has_workspace_topology = (
            _utilities.FlextInfraUtilitiesWorkspaceManifest
        ).fleet_umbrella(
            resolved_root,
        )
        if (
            bool(project_state.payload)
            and not has_declared_members
            and not has_child_projects
            and not has_workspace_topology
            and is_enabled
        ):
            selected_names = FlextInfraUtilitiesDocsScopeBuild._selected_project_names(
                resolved_root,
                projects,
            )
            root_scope = FlextInfraUtilitiesDocsScopeBuild._governed_scope(
                resolved_root,
                output_dir,
                repository_root=resolved_root,
                projection=root_projection,
            )
            # A standalone project selects itself by its own name; discovery
            # lists only children, so that name is the root scope.
            others = tuple(name for name in selected_names if name != root_scope.name)
            selected = FlextInfraUtilitiesDocsScopeBuild._selected_project_scopes(
                resolved_root,
                discovered,
                others,
                output_dir,
            )
            if selected_names and len(others) == len(selected_names):
                return selected
            return (root_scope, *selected)
        return FlextInfraUtilitiesDocsScopeBuild._workspace_scopes(
            resolved_root,
            projects,
            output_dir,
            discovered,
            include_root=include_root,
        )

    @staticmethod
    def _workspace_scopes(
        repository_root: Path,
        projects: Sequence[str] | None,
        output_dir: Path | str,
        discovered: Sequence[p.Infra.ProjectInfo],
        *,
        include_root: bool,
    ) -> Sequence[p.Infra.DocScope]:
        """Build docs scopes for a repository root plus child projects.

        The root scope is an OUTPUT participant only when ``include_root`` is
        true; excluding it never affects source discovery (root guides,
        pyproject, config) which is derived independently from the physical
        repository root.

        Returns:
            The resulting ``Sequence[p.Infra.DocScope]``.

        """
        scopes: list[p.Infra.DocScope] = (
            [
                flext_infra.m.Infra.DocScope(
                    name=flext_infra.c.Infra.RK_ROOT,
                    path=repository_root,
                    report_dir=FlextInfraUtilitiesDocsScopeBuild._report_directory(
                        repository_root, output_dir
                    ),
                    project_class="root",
                    package_name="",
                ),
            ]
            if include_root
            else []
        )
        selected_names = FlextInfraUtilitiesDocsScopeBuild._selected_project_names(
            repository_root,
            projects,
        )
        if selected_names:
            selected = FlextInfraUtilitiesDocsScopeBuild._selected_project_scopes(
                repository_root,
                discovered,
                selected_names,
                output_dir,
            )
            # The root has one scope: a curated site replaces the root scope,
            # and a governed "." selection is the root scope itself.
            if any(
                scope.path == repository_root
                and _docs.FlextInfraUtilitiesDocsScope.is_curated_docs_scope(scope)
                for scope in selected
            ):
                scopes.clear()
            has_root_scope = bool(scopes)
            scopes.extend(
                scope
                for scope in selected
                if not (has_root_scope and scope.path == repository_root)
            )
            return tuple(scopes)
        scopes.extend(
            FlextInfraUtilitiesDocsScopeBuild._doc_scope(
                project=project,
                output_dir=output_dir,
                repository_root=repository_root,
            )
            for project in discovered
        )
        return tuple(scopes)

    @staticmethod
    def _discover_projects(repository_root: Path) -> Sequence[p.Infra.ProjectInfo]:
        """Discover workspace projects or raise a typed value error.

        Returns:
            The resulting ``Sequence[p.Infra.ProjectInfo]``.

        Raises:
            ValueError: If ``discovered_result.failure``.

        """
        discovered_result = _docs.FlextInfraUtilitiesDocsScope.resolve_projects(
            repository_root,
            (),
        )
        if discovered_result.failure:
            msg = discovered_result.error or "project discovery failed"
            raise ValueError(msg)
        return discovered_result.value


__all__: list[str] = ["FlextInfraUtilitiesDocsScopeBuild"]
