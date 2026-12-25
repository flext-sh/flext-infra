# AUTO-GENERATED FILE — Regenerate with: make check
"""Extracted facade class for project.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from flext_infra import c, p


class _FlextInfraUtilitiesProjectDiscoveryCandidates:
    """Calls to ``FlextInfraUtilitiesProjectDiscoveryCandidates``."""

    @staticmethod
    def discover_project_candidates(
        repository_root: Path,
        *,
        scan_dirs: frozenset[str] | None = None,
        declarations: tuple[p.Infra.GitSubmoduleDeclaration, ...] | None = None,
        source_project: p.Infra.RopeProject | None = None,
    ) -> Sequence[Path]:
        """Elect candidates and exclusions from one current Git declaration read.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._project import (
            FlextInfraUtilitiesProjectDiscoveryCandidates,
        )

        part = FlextInfraUtilitiesProjectDiscoveryCandidates
        return part.discover_project_candidates(
            repository_root,
            scan_dirs=scan_dirs,
            declarations=declarations,
            source_project=source_project,
        )

    @staticmethod
    def governed_checkout_roots(repository_root: Path) -> p.Result[tuple[Path, ...]]:
        """Admit every governed checkout before a workspace operation has effects.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._project import (
            FlextInfraUtilitiesProjectDiscoveryCandidates,
        )

        part = FlextInfraUtilitiesProjectDiscoveryCandidates
        return part.governed_checkout_roots(repository_root)

    @staticmethod
    def repository_nonparticipant_paths(
        repository_root: Path,
        *,
        declarations: tuple[p.Infra.GitSubmoduleDeclaration, ...] | None = None,
        source_project: p.Infra.RopeProject | None = None,
    ) -> frozenset[str]:
        """Derive exclusions from this invocation's Git declarations, never a cache.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._project import (
            FlextInfraUtilitiesProjectDiscoveryCandidates,
        )

        part = FlextInfraUtilitiesProjectDiscoveryCandidates
        return part.repository_nonparticipant_paths(
            repository_root, declarations=declarations, source_project=source_project
        )

    @staticmethod
    def repository_operation_targets(
        root: Path,
        scope: c.Infra.CodegenConformScope,
    ) -> p.Result[Sequence[p.Infra.WorkspaceOperationTarget]]:
        """Retain declared roots, including missing checkouts, in discovery order.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._project import (
            FlextInfraUtilitiesProjectDiscoveryCandidates,
        )

        part = FlextInfraUtilitiesProjectDiscoveryCandidates
        return part.repository_operation_targets(root, scope)


class _FlextInfraUtilitiesProjectDiscoveryShape:
    """Calls to ``FlextInfraUtilitiesProjectDiscoveryShape``."""

    @staticmethod
    def detected_project_kind(
        repository_root: Path,
        *,
        source_project: p.Infra.RopeProject | None = None,
    ) -> c.Infra.ProjectKind:
        """Derive governance from native dependencies and managed composition.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._project import (
            FlextInfraUtilitiesProjectDiscoveryShape,
        )

        part = FlextInfraUtilitiesProjectDiscoveryShape
        return part.detected_project_kind(
            repository_root, source_project=source_project
        )

    @staticmethod
    def is_linked_worktree(path: Path) -> bool:
        """Return whether a checkout is a linked worktree, never a project root.

        The part documents the rest.

        """
        from flext_infra._utilities._project import (
            FlextInfraUtilitiesProjectDiscoveryShape,
        )

        part = FlextInfraUtilitiesProjectDiscoveryShape
        return part.is_linked_worktree(path)

    @staticmethod
    def is_nonparticipant(
        candidate: Path,
        repository_root: Path,
        nonparticipants: frozenset[str],
    ) -> bool:
        """Return whether one candidate lies under a declared non-participant.

        The part documents the rest.

        """
        from flext_infra._utilities._project import (
            FlextInfraUtilitiesProjectDiscoveryShape,
        )

        part = FlextInfraUtilitiesProjectDiscoveryShape
        return part.is_nonparticipant(candidate, repository_root, nonparticipants)


class FlextInfraUtilitiesProject(
    _FlextInfraUtilitiesProjectDiscoveryCandidates,
    _FlextInfraUtilitiesProjectDiscoveryShape,
):
    """Facade for project."""


__all__: list[str] = ["FlextInfraUtilitiesProject"]
