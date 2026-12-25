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

        Every package prepares its sources in one source view and the candidate
        is admitted once, so the fresh-import gate sees the complete projection.

        Returns:
            Whether the authenticated, normalized candidate changed live sources.

        """
        from flext_infra._utilities._protocol_models import (
            FlextInfraUtilitiesModelsProtocolSources as Part,
        )

        return Part.bootstrap_protocol_model_sources(repository_root, ports=ports)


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

        A hit replays the warnings the projection recorded. A miss projects
        while recording every source-view question, then atomically replaces
        the entry with the answers the current view gives.

        Returns:
            The projected sources and retired modules, or the first failure.

        """
        from flext_infra._utilities._protocol_models import (
            FlextInfraUtilitiesModelsProtocolProjectionCache as Part,
        )

        return Part.cached_protocol_projection(
            repository_root, source_project, package_name, project
        )

    @staticmethod
    def protocol_projection_cache_key(
        repository_root: Path, package_name: str | None
    ) -> p.Result[str]:
        """Key one package projection by everything outside its source view.

        Returns:
            The hex key, or the Ruff normalizer identity's failure.

        """
        from flext_infra._utilities._protocol_models import (
            FlextInfraUtilitiesModelsProtocolProjectionCache as Part,
        )

        return Part.protocol_projection_cache_key(repository_root, package_name)


class _FlextInfraUtilitiesModelsProtocolSources:
    """Calls to ``FlextInfraUtilitiesModelsProtocolSources``."""

    @staticmethod
    def is_mirror_package_seed(plan: p.Infra.CodegenFilePlan) -> bool:
        """Whether ``plan`` is a mirror package seed that lazy-init replaces.

        Returns:
            True for an initializer this projection seeded for enumeration.

        """
        from flext_infra._utilities._protocol_models import (
            FlextInfraUtilitiesModelsProtocolSources as Part,
        )

        return Part.is_mirror_package_seed(plan)

    @staticmethod
    def model_protocol_declarations(
        repository_root: Path, source_project: p.Infra.RopeProject
    ) -> tuple[tuple[str, str, Path], ...]:
        """Compose native declaration witnesses for selected model suppliers.

        A supplier root contributes only the packages this project imports from
        it; a same-named package of another checkout is not a supplier.

        Returns:
            One canonical declaration record per model, ordered by source identity.

        """
        from flext_infra._utilities._protocol_models import (
            FlextInfraUtilitiesModelsProtocolSources as Part,
        )

        return Part.model_protocol_declarations(repository_root, source_project)

    @staticmethod
    def model_protocol_routes(
        repository_root: Path,
        source_project: p.Infra.RopeProject,
    ) -> Mapping[str, str]:
        """Map every model route of the workspace to its projected protocol.

        Returns:
            Model identity routes of every projected package, with their
            public protocol routes.

        """
        from flext_infra._utilities._protocol_models import (
            FlextInfraUtilitiesModelsProtocolSources as Part,
        )

        return Part.model_protocol_routes(repository_root, source_project)

    @staticmethod
    def protocol_model_declarations_from_source(
        repository_root: Path,
        source_project: p.Infra.RopeProject,
        *,
        package_name: str | None = None,
    ) -> tuple[tuple[str, str, Path], ...]:
        """Read native model, protocol and destination witnesses from one projector.

        Returns:
            Source identities and their protocol declaration destinations.

        """
        from flext_infra._utilities._protocol_models import (
            FlextInfraUtilitiesModelsProtocolSources as Part,
        )

        return Part.protocol_model_declarations_from_source(
            repository_root, source_project, package_name=package_name
        )

    @staticmethod
    def protocol_model_package_names(
        repository_root: Path, source_project: p.Infra.RopeProject
    ) -> tuple[str, ...]:
        """Name every package the model projection covers, namespaces first.

        Returns:
            The declared namespace packages owning models, then the primary.

        """
        from flext_infra._utilities._protocol_models import (
            FlextInfraUtilitiesModelsProtocolSources as Part,
        )

        return Part.protocol_model_package_names(repository_root, source_project)

    @staticmethod
    def protocol_model_projection_from_source(
        repository_root: Path,
        source_project: p.Infra.RopeProject,
        *,
        package_name: str | None = None,
    ) -> p.Result[tuple[Mapping[Path, str], frozenset[Path]]]:
        """Plan protocol mirrors and the generated modules no model owns anymore.

        Generation is the single writer under deletion: the retired modules
        are hidden from the projection that renders the sources, so no facade
        or export composes them.

        An unchanged input set is served from the content-addressed
        projection cache, which replays the projection's warnings.

        Returns:
            Relative protocol mirror sources and the relative modules to retire,
            or the source inventory failure.

        """
        from flext_infra._utilities._protocol_models import (
            FlextInfraUtilitiesModelsProtocolSources as Part,
        )

        return Part.protocol_model_projection_from_source(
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
            Mapping from each model identity route, both its declaring source route
            (e.g. 'pkg._models.Foo') and its public facade route ('m.Foo'), to its
            public protocol route ('p.Foo').

        """
        from flext_infra._utilities._protocol_models import (
            FlextInfraUtilitiesModelsProtocolSources as Part,
        )

        return Part.protocol_model_routes_from_source(
            repository_root, source_project, package_name=package_name
        )

    @staticmethod
    def protocol_model_sources(
        workspace: p.Infra.RopeWorkspaceDsl,
    ) -> p.Result[Mapping[Path, str]]:
        """Return protocol sources without importing or publishing the target.

        Returns:
            Relative generated declarations, or the inventory's original failure.
            An absent declared facade/layout has no applicable projection.

        """
        from flext_infra._utilities._protocol_models import (
            FlextInfraUtilitiesModelsProtocolSources as Part,
        )

        return Part.protocol_model_sources(workspace)

    @staticmethod
    def protocol_model_sources_from_source(
        repository_root: Path,
        source_project: p.Infra.RopeProject,
        *,
        domain_owner: p.Infra.SourceClassReference | None = None,
        package_name: str | None = None,
    ) -> p.Result[Mapping[Path, str]]:
        """Plan protocol mirrors directly from an overlaid source project.

        This public bootstrap entry intentionally does not construct a Rope
        workspace. Its source view can therefore inventory Pydantic declarations
        whose annotations reference protocol facade members not generated yet.
        ``domain_owner`` limits repair to an existing public domain composition;
        omitting it retains complete inventory and collision validation.
        ``package_name`` binds the projection to one declared package layout;
        omitting it projects the primary distribution package.

        Returns:
            Relative protocol mirror sources, or the source inventory failure.

        """
        from flext_infra._utilities._protocol_models import (
            FlextInfraUtilitiesModelsProtocolSources as Part,
        )

        return Part.protocol_model_sources_from_source(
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
