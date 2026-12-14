"""Project candidate discovery for flext-infra utilities.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import MutableSequence, Sequence
from pathlib import Path

from flext_infra import _utilities, c, m, p, r
from flext_infra._utilities._project import FlextInfraUtilitiesProjectDiscoveryShape


class FlextInfraUtilitiesProjectDiscoveryCandidates(
    FlextInfraUtilitiesProjectDiscoveryShape,
):
    """Private candidate enumeration for workspace project discovery."""

    @staticmethod
    def repository_operation_targets(
        root: Path,
        scope: c.Infra.CodegenConformScope,
    ) -> p.Result[Sequence[p.Infra.WorkspaceOperationTarget]]:
        """Retain declared roots, including missing checkouts, in discovery order.

        Returns:
            The declared roots in discovery order.

        """
        resolved = root.expanduser().resolve()
        result_type = r[Sequence[p.Infra.WorkspaceOperationTarget]]
        if not resolved.is_dir():
            return result_type.fail(f"operation root does not exist: {resolved}")
        target = m.Infra.WorkspaceOperationTarget(root=resolved)
        if scope == c.Infra.CodegenConformScope.SELF:
            return result_type.ok((target,))
        declared = (_utilities.FlextInfraUtilitiesGit).git_submodule_declarations(
            resolved
        )
        if declared.failure:
            return result_type.from_failure(declared)
        members = tuple(
            m.Infra.WorkspaceOperationTarget(
                root=resolved / declaration.path,
                managed=declaration.managed,
            )
            for declaration in declared.value
        )
        if scope == c.Infra.CodegenConformScope.DECLARED:
            return result_type.ok(members)
        return result_type.ok((target, *members))

    @classmethod
    def governed_checkout_roots(
        cls, repository_root: Path
    ) -> p.Result[tuple[Path, ...]]:
        """Admit every governed checkout before a workspace operation has effects.

        Unlike source discovery, this inventory retains non-Python and missing
        declarations. A missing or foreign checkout is a failure, never an
        omitted operation target.

        Returns:
            The physical root and declared members in their original order.

        """
        selected = cls.repository_operation_targets(
            repository_root, c.Infra.CodegenConformScope.ALL
        )
        if selected.failure:
            return r[tuple[Path, ...]].from_failure(selected)
        roots: list[Path] = []
        for target in selected.value:
            if target.managed is False:
                continue
            root = target.root.resolve()
            if not (root / c.Infra.GIT_DIR).exists():
                return r[tuple[Path, ...]].fail(
                    f"governed checkout is not initialized: {target.root}"
                )
            identity = _utilities.FlextInfraUtilitiesGit.git_show_toplevel(
                m.Infra.GitRepoRequest(repo_root=root)
            )
            if identity.failure:
                return r[tuple[Path, ...]].from_failure(identity)
            if identity.value.repository_root.resolve() != root:
                return r[tuple[Path, ...]].fail(
                    f"governed checkout does not own its Git boundary: {target.root}"
                )
            roots.append(root)
        return r[tuple[Path, ...]].ok(tuple(roots))

    @classmethod
    def discover_project_candidates(
        cls,
        repository_root: Path,
        *,
        scan_dirs: frozenset[str] | None = None,
        declarations: tuple[p.Infra.GitSubmoduleDeclaration, ...] | None = None,
        source_project: p.Infra.RopeProject | None = None,
    ) -> Sequence[Path]:
        """Elect candidates and exclusions from one current Git declaration read.

        Returns:
            The root and participating projects declared by its own ``.gitmodules``.

        Raises:
            ValueError: If ``declared_paths.failure``.

        """
        roots: MutableSequence[Path] = []
        effective_scan_dirs = scan_dirs or frozenset()
        if declarations is None:
            declared = _utilities.FlextInfraUtilitiesGit.git_submodule_declarations(
                repository_root,
                source_project=source_project,
            )
            if declared.failure:
                raise ValueError(declared.error or "invalid .gitmodules")
            declarations = declared.value
        nonparticipants = cls.repository_nonparticipant_paths(
            repository_root,
            declarations=declarations,
        )
        configured_projects = tuple(item.path.as_posix() for item in declarations)
        configured_project_set = frozenset(configured_projects)
        resolved_repository_root = repository_root.resolve()
        configured_entries: set[Path] = set()
        for project in configured_projects:
            entry = (
                (resolved_repository_root / project).resolve()
                if source_project is None
                else Path(Path(resolved_repository_root / project).resolve())
            )
            if (
                entry.is_dir()
                if source_project is None
                else source_project.source_query(entry, "isdir")
            ) and entry.is_relative_to(resolved_repository_root):
                configured_entries.add(entry)
        if cls._looks_like_project(
            resolved_repository_root,
            effective_scan_dirs=effective_scan_dirs,
            configured_project_set=configured_project_set,
            source_project=source_project,
        ):
            roots.append(resolved_repository_root)
        if configured_projects:
            candidate_entries: Sequence[Path] = sorted(
                configured_entries,
                key=Path.as_posix,
            )
            roots.extend([
                entry.resolve()
                for entry in candidate_entries
                if (
                    entry.is_dir()
                    if source_project is None
                    else source_project.source_query(entry, "isdir")
                )
                and not entry.name.startswith(".")
                and cls._looks_like_project(
                    entry.resolve(),
                    effective_scan_dirs=effective_scan_dirs,
                    configured_project_set=configured_project_set,
                    source_project=source_project,
                )
            ])
        if not roots and (
            (resolved_repository_root / c.Infra.DEFAULT_SRC_DIR).is_dir()
            if source_project is None
            else source_project.source_query(
                resolved_repository_root / c.Infra.DEFAULT_SRC_DIR, "isdir"
            )
        ):
            roots.append(resolved_repository_root)
        if not nonparticipants:
            return roots
        return tuple(
            root
            for root in roots
            if not cls._is_nonparticipant(
                root, resolved_repository_root, nonparticipants
            )
        )

    @classmethod
    def repository_nonparticipant_paths(
        cls,
        repository_root: Path,
        *,
        declarations: tuple[p.Infra.GitSubmoduleDeclaration, ...] | None = None,
        source_project: p.Infra.RopeProject | None = None,
    ) -> frozenset[str]:
        """Derive exclusions from this invocation's Git declarations, never a cache.

        Returns:
            Every explicitly unmanaged Git submodule path.

        """
        if declarations is None:
            declarations = _utilities.FlextInfraUtilitiesGit.git_submodule_declarations(
                repository_root,
                source_project=source_project,
            ).unwrap()
        return frozenset(
            declaration.path.as_posix()
            for declaration in declarations
            if declaration.managed is False
        )


__all__: list[str] = ["FlextInfraUtilitiesProjectDiscoveryCandidates"]
