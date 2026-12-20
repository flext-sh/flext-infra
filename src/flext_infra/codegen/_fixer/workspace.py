"""Workspace orchestration mixin for the codegen fixer service.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING

from flext_infra import c, m, p, u
from flext_infra.codegen._fixer import FlextInfraCodegenFixerPasses

if TYPE_CHECKING:
    from pathlib import Path


class FlextInfraCodegenFixerWorkspace(FlextInfraCodegenFixerPasses):
    """Private project iteration for codegen fixer composition."""

    if TYPE_CHECKING:
        repository_root: Path
        dry_run: bool
        rules_only: bool

        @property
        def project_names(self) -> Sequence[str] | None:
            """Normalized selected project names."""

    def _fix_project(
        self,
        project: p.Infra.ProjectInfo,
    ) -> p.Infra.AutoFixResult:
        """Auto-fix canonical facades of a single project.

        Returns:
            The resulting ``m.Infra.AutoFixResult``.

        """
        project_path = project.path
        if not (project_path / c.Infra.DEFAULT_SRC_DIR).is_dir():
            return self._empty_result(project_path.name)
        project_layout = u.Infra.layout(project_path)
        if project_layout is None or not project_layout.class_stem:
            return self._empty_result(project_path.name)
        pkg_dir = project_layout.package_dir
        if not (pkg_dir / c.Infra.INIT_PY).is_file():
            return self._empty_result(project_path.name)
        if not pkg_dir.parent.is_dir():
            return self._empty_result(project_path.name)
        ctx = m.Infra.FixContext()
        if self.dry_run or self.rules_only:
            return self._build_result(project_path.name, ctx)
        u.Infra.normalize_canonical_facades(pkg_dir=pkg_dir, ctx=ctx)
        self._run_lazy_init_preflight(ctx, project_path)
        # Each fixer owns Ruff-native output; no post-hoc mutation.
        self._run_import_cycle_proof(ctx, project_path)
        return self._build_result(project_path.name, ctx)

    def fix_workspace(
        self,
        *,
        projects: Sequence[p.Infra.ProjectInfo] | None = None,
    ) -> Sequence[p.Infra.AutoFixResult]:
        """Run auto-fix on selected projects.

        Returns:
            The resulting ``Sequence[p.Infra.AutoFixResult]``.

        """
        if projects is not None:
            selected_projects = tuple(projects)
        else:
            discovered = tuple(
                project
                for project in u.Infra.projects(self.repository_root).unwrap()
                if (project.path / c.Infra.DEFAULT_SRC_DIR).is_dir()
            )
            scope = frozenset(self.project_names or ())
            selected_projects = (
                tuple(p for p in discovered if p.path.name in scope)
                if scope
                else discovered
            )
        return [self._fix_project(project) for project in selected_projects]


__all__: list[str] = ["FlextInfraCodegenFixerWorkspace"]
