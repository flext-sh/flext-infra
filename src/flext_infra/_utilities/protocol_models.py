# AUTO-GENERATED FILE — Regenerate with: make check
"""Project model data contracts by authenticated declaring source module.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping
    from pathlib import Path

    from flext_infra import p


class _FlextInfraUtilitiesModelsProtocolBootstrapSources:
    """Calls to ``FlextInfraUtilitiesModelsProtocolBootstrapSources``."""

    @staticmethod
    def bootstrap_protocol_model_sources(
        repository_root: Path, *, ports: p.Infra.CodegenConformPorts
    ) -> p.Result[bool]:
        """Publish bootstrap sources for every declared package owning models.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._protocol_models import (
            FlextInfraUtilitiesModelsProtocolSources,
        )

        part = FlextInfraUtilitiesModelsProtocolSources
        return part.bootstrap_protocol_model_sources(repository_root, ports=ports)


class _FlextInfraUtilitiesModelsProtocolProjectionCache:
    """Calls to ``FlextInfraUtilitiesModelsProtocolProjectionCache``."""

    @staticmethod
    def cached_protocol_projection(
        repository_root: Path,
        source_project: p.Infra.RopeProject,
        package_name: str | None,
        project: Callable[
            [], p.Result[tuple[Mapping[Path, str], frozenset[Path], tuple[str, ...]]]
        ],
    ) -> p.Result[tuple[Mapping[Path, str], frozenset[Path]]]:
        """Serve the stored projection whose inputs all answer alike, else project.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._protocol_models import (
            FlextInfraUtilitiesModelsProtocolProjectionCache,
        )

        part = FlextInfraUtilitiesModelsProtocolProjectionCache
        return part.cached_protocol_projection(
            repository_root, source_project, package_name, project
        )

    @staticmethod
    def protocol_projection_cache_key(
        repository_root: Path, package_name: str | None
    ) -> p.Result[str]:
        """Key one package projection by everything outside its source view.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._protocol_models import (
            FlextInfraUtilitiesModelsProtocolProjectionCache,
        )

        part = FlextInfraUtilitiesModelsProtocolProjectionCache
        return part.protocol_projection_cache_key(repository_root, package_name)


class _FlextInfraUtilitiesModelsProtocolSources:
    """Calls to ``FlextInfraUtilitiesModelsProtocolSources``."""

    @staticmethod
    def is_mirror_package_seed(plan: p.Infra.CodegenFilePlan) -> bool:
        """Whether ``plan`` is a mirror package seed that lazy-init replaces.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._protocol_models import (
            FlextInfraUtilitiesModelsProtocolSources,
        )

        part = FlextInfraUtilitiesModelsProtocolSources
        return part.is_mirror_package_seed(plan)

    @staticmethod
    def model_protocol_declarations(
        repository_root: Path, source_project: p.Infra.RopeProject
    ) -> tuple[tuple[str, str, Path], ...]:
        """Compose native declaration witnesses for selected model suppliers.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._protocol_models import (
            FlextInfraUtilitiesModelsProtocolSources,
        )

        part = FlextInfraUtilitiesModelsProtocolSources
        return part.model_protocol_declarations(repository_root, source_project)

    @staticmethod
    def model_protocol_routes(
        repository_root: Path,
        source_project: p.Infra.RopeProject,
    ) -> Mapping[str, str]:
        """Map every model route of the workspace to its projected protocol.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._protocol_models import (
            FlextInfraUtilitiesModelsProtocolSources,
        )

        part = FlextInfraUtilitiesModelsProtocolSources
        return part.model_protocol_routes(repository_root, source_project)

    @staticmethod
    def protocol_model_declarations_from_source(
        repository_root: Path,
        source_project: p.Infra.RopeProject,
        *,
        package_name: str | None = None,
    ) -> tuple[tuple[str, str, Path], ...]:
        """Read native model, protocol and destination witnesses from one projector.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._protocol_models import (
            FlextInfraUtilitiesModelsProtocolSources,
        )

        part = FlextInfraUtilitiesModelsProtocolSources
        return part.protocol_model_declarations_from_source(
            repository_root, source_project, package_name=package_name
        )

    @staticmethod
    def protocol_model_package_names(
        repository_root: Path, source_project: p.Infra.RopeProject
    ) -> tuple[str, ...]:
        """Name every package the model projection covers, namespaces first.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._protocol_models import (
            FlextInfraUtilitiesModelsProtocolSources,
        )

        part = FlextInfraUtilitiesModelsProtocolSources
        return part.protocol_model_package_names(repository_root, source_project)

    @staticmethod
    def protocol_model_projection_from_source(
        repository_root: Path,
        source_project: p.Infra.RopeProject,
        *,
        package_name: str | None = None,
    ) -> p.Result[tuple[Mapping[Path, str], frozenset[Path]]]:
        """Plan protocol mirrors and the generated modules no model owns anymore.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._protocol_models import (
            FlextInfraUtilitiesModelsProtocolSources,
        )

        part = FlextInfraUtilitiesModelsProtocolSources
        return part.protocol_model_projection_from_source(
            repository_root, source_project, package_name=package_name
        )

    @staticmethod
    def protocol_model_routes_from_source(
        repository_root: Path,
        source_project: p.Infra.RopeProject,
        *,
        package_name: str | None = None,
    ) -> Mapping[str, str]:
        """Map model identity routes to public protocol routes without publishing.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._protocol_models import (
            FlextInfraUtilitiesModelsProtocolSources,
        )

        part = FlextInfraUtilitiesModelsProtocolSources
        return part.protocol_model_routes_from_source(
            repository_root, source_project, package_name=package_name
        )

    @staticmethod
    def protocol_model_sources(
        workspace: p.Infra.RopeWorkspaceDsl,
    ) -> p.Result[Mapping[Path, str]]:
        """Return protocol sources without importing or publishing the target.

        The part documents the rest.

        """
        from flext_infra._utilities._protocol_models import (
            FlextInfraUtilitiesModelsProtocolSources,
        )

        part = FlextInfraUtilitiesModelsProtocolSources
        return part.protocol_model_sources(workspace)

    @staticmethod
    def protocol_model_sources_from_source(
        repository_root: Path,
        source_project: p.Infra.RopeProject,
        *,
        domain_owner: p.Infra.SourceClassReference | None = None,
        package_name: str | None = None,
    ) -> p.Result[Mapping[Path, str]]:
        """Plan protocol mirrors directly from an overlaid source project.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._protocol_models import (
            FlextInfraUtilitiesModelsProtocolSources,
        )

        part = FlextInfraUtilitiesModelsProtocolSources
        return part.protocol_model_sources_from_source(
            repository_root,
            source_project,
            domain_owner=domain_owner,
            package_name=package_name,
        )


class FlextInfraUtilitiesModelsProtocol(
    _FlextInfraUtilitiesModelsProtocolBootstrapSources,
    _FlextInfraUtilitiesModelsProtocolProjectionCache,
    _FlextInfraUtilitiesModelsProtocolSources,
):
    """Own the model protocol projector behind one public contract."""


__all__: list[str] = ["FlextInfraUtilitiesModelsProtocol"]
