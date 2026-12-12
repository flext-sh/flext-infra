"""Nearest governed project root lookup for flext-infra utilities.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from flext_infra import FlextInfraConfig, c
from flext_infra._utilities.project_managed_artifacts import (
    FlextInfraUtilitiesProjectManagedArtifacts,
)

if TYPE_CHECKING:
    from flext_infra import p


class FlextInfraUtilitiesProjectRoot:
    """Manifest or bootstrap declaration owner lookup above the project shape."""

    @staticmethod
    def nearest_project_root(
        repository_root: Path,
        path: Path,
        *,
        source_project: p.Infra.RopeProject | None = None,
    ) -> Path | None:
        """Find the nearest manifest or bootstrap declaration owner.

        Returns:
            The resulting ``Path | None``.

        """
        boundary = repository_root.resolve()
        candidate = path.resolve()
        if source_project is not None and source_project.source_query(
            candidate, "isfile"
        ):
            candidate = candidate.parent
        if not candidate.is_relative_to(boundary):
            return None
        for parent in (candidate, *candidate.parents):
            is_directory = (
                parent.is_dir()
                if source_project is None
                else source_project.source_query(parent, "isdir")
            )
            if is_directory and (
                (parent / c.PYPROJECT_FILENAME).is_file()
                if source_project is None
                else source_project.source_query(
                    parent / c.PYPROJECT_FILENAME, "isfile"
                )
            ):
                return parent
            if parent == boundary:
                _, declaration_path, _ = (
                    FlextInfraConfig.config_layer_paths_for_repository(
                        boundary, filename=c.Infra.CODEGEN_CONFIG_FILENAME
                    )
                )
                if not (
                    declaration_path.is_file()
                    if source_project is None
                    else source_project.source_query(declaration_path, "isfile")
                ):
                    return None
                artifacts = FlextInfraUtilitiesProjectManagedArtifacts
                declaration = artifacts.load_repository_declaration_inputs(
                    boundary, source_project=source_project
                ).unwrap()
                if declaration.spec.project is not None:
                    return boundary
                return None
        return None


__all__: list[str] = ["FlextInfraUtilitiesProjectRoot"]
