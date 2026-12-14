"""Scope metadata derivation for docs generation.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import flext_infra
from flext_infra._utilities import _docs

if TYPE_CHECKING:
    from flext_infra import p


class FlextInfraUtilitiesDocsGenerateSources:
    """Derive one docs scope's identity from its live or projected metadata."""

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

        Raises:
            ValueError: If docs scope is disabled in its metadata.

        """
        name = scope.name
        package_name = scope.package_name
        language = scope.documentation_language
        project_class = scope.project_class
        if scope.name != flext_infra.c.Infra.RK_ROOT:
            state = _docs.FlextInfraUtilitiesDocsScope.project_state(
                scope.path, metadata_projection=metadata_projection
            )
            if not _docs.FlextInfraUtilitiesDocsScope.scope_enabled(state.docs_meta):
                msg = f"docs scope is disabled in its metadata: {scope.path}"
                raise ValueError(msg)
            name = state.project_name
            package_name = state.package_name
            language = _docs.FlextInfraUtilitiesDocsScope.docs_documentation_language(
                state.docs_meta
            )
            project_class = (
                _docs.FlextInfraUtilitiesDocsScope
            ).classify_project_from_meta(state.project_name, state.docs_meta)
        return flext_infra.m.Infra.DocScope.model_validate({
            "name": (name),
            "path": (scope.path),
            "report_dir": (scope.report_dir),
            "package_name": (package_name),
            "project_class": (project_class),
            "documentation_language": (language),
            "governance_source": (governance_source),
            "repository_root_override": (scope.repository_root_override),
            "declared_files": (declared_files),
            "metadata_projection": (metadata_projection),
        })


__all__: list[str] = ["FlextInfraUtilitiesDocsGenerateSources"]
