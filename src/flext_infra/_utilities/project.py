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
            The root and participating projects declared by its own ``.gitmodules``.

        """
        from flext_infra._utilities._project import (
            FlextInfraUtilitiesProjectDiscoveryCandidates as Part,
        )

        return Part.discover_project_candidates(
            repository_root,
            scan_dirs=scan_dirs,
            declarations=declarations,
            source_project=source_project,
        )

    @staticmethod
    def governed_checkout_roots(repository_root: Path) -> p.Result[tuple[Path, ...]]:
        """Admit every governed checkout before a workspace operation has effects.

        Unlike source discovery, this inventory retains non-Python and missing
        declarations. A missing or foreign checkout is a failure, never an
        omitted operation target.

        Returns:
            The physical root and declared members in their original order.

        """
        from flext_infra._utilities._project import (
            FlextInfraUtilitiesProjectDiscoveryCandidates as Part,
        )

        return Part.governed_checkout_roots(repository_root)

    @staticmethod
    def repository_nonparticipant_paths(
        repository_root: Path,
        *,
        declarations: tuple[p.Infra.GitSubmoduleDeclaration, ...] | None = None,
        source_project: p.Infra.RopeProject | None = None,
    ) -> frozenset[str]:
        """Derive exclusions from this invocation's Git declarations, never a cache.

        Returns:
            Every explicitly unmanaged Git submodule path.

        """
        from flext_infra._utilities._project import (
            FlextInfraUtilitiesProjectDiscoveryCandidates as Part,
        )

        return Part.repository_nonparticipant_paths(
            repository_root, declarations=declarations, source_project=source_project
        )

    @staticmethod
    def repository_operation_targets(
        root: Path,
        scope: c.Infra.CodegenConformScope,
    ) -> p.Result[Sequence[p.Infra.WorkspaceOperationTarget]]:
        """Retain declared roots, including missing checkouts, in discovery order.

        Returns:
            The declared roots in discovery order.

        """
        from flext_infra._utilities._project import (
            FlextInfraUtilitiesProjectDiscoveryCandidates as Part,
        )

        return Part.repository_operation_targets(root, scope)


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
            FLEXT governance for a consuming project or composed workspace;
            ordinary internal governance when neither fact is present.

        """
        from flext_infra._utilities._project import (
            FlextInfraUtilitiesProjectDiscoveryShape as Part,
        )

        return Part.detected_project_kind(
            repository_root, source_project=source_project
        )

    @staticmethod
    def is_linked_worktree(path: Path) -> bool:
        """Return whether a checkout is a linked worktree, never a project root.

        A linked worktree shares one repository's storage with its primary
        checkout, so Git reports distinct worktree and common directories for
        it. A directory outside Git, or a primary checkout (a submodule
        included), reports one directory and remains a project candidate.

        Returns:
            Whether Git reports this checkout as a linked worktree.

        """
        from flext_infra._utilities._project import (
            FlextInfraUtilitiesProjectDiscoveryShape as Part,
        )

        return Part.is_linked_worktree(path)

    @staticmethod
    def is_nonparticipant(
        candidate: Path,
        repository_root: Path,
        nonparticipants: frozenset[str],
    ) -> bool:
        """Return whether one candidate lies under a declared non-participant.

        Returns:
            Whether the candidate is excluded by the current declaration.

        """
        from flext_infra._utilities._project import (
            FlextInfraUtilitiesProjectDiscoveryShape as Part,
        )

        return Part.is_nonparticipant(candidate, repository_root, nonparticipants)


class FlextInfraUtilitiesProject(
    _FlextInfraUtilitiesProjectDiscoveryCandidates,
    _FlextInfraUtilitiesProjectDiscoveryShape,
):
    """Facade for project."""


__all__: list[str] = ["FlextInfraUtilitiesProject"]
