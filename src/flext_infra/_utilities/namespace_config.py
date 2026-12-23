"""Namespace enforcement configuration helpers for flext-infra utilities.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_cli import r

from flext_infra import config
from flext_infra._utilities import (
    FlextInfraUtilitiesProjectDiscovery,
    FlextInfraUtilitiesProjectManagedArtifacts,
)
from flext_infra._utilities._pyproject import FlextInfraUtilitiesPyprojectConform

if TYPE_CHECKING:
    from collections.abc import Iterable
    from pathlib import Path

    from flext_infra import p, t


class FlextInfraUtilitiesNamespaceConfig:
    """Static helpers for reading namespace enforcement configuration."""

    @staticmethod
    def namespace_meta(project_root: Path) -> t.JsonMapping:
        """Return optional ``tool.flext.namespace`` metadata for one project.

        Returns:
            Optional ``tool.flext.namespace`` metadata for one project.

        Raises:
            TypeError: If [tool.flext.namespace] must be a table in.

        """
        flext_meta = FlextInfraUtilitiesPyprojectConform.tool_flext_meta(project_root)
        if "namespace" not in flext_meta:
            return {}
        namespace = flext_meta["namespace"]
        if not isinstance(namespace, dict):
            msg = f"[tool.flext.namespace] must be a table in {project_root}"
            raise TypeError(msg)
        return namespace

    @staticmethod
    def _namespace_flag(project_root: Path, key: str, *, absent: bool) -> bool:
        """Return one boolean ``[tool.flext.namespace]`` flag; a non-bool fails.

        Returns:
            One boolean ``[tool.flext.namespace]`` flag; a non-bool fails.

        Raises:
            TypeError: If [tool.flext.namespace].

        """
        meta = FlextInfraUtilitiesNamespaceConfig.namespace_meta(project_root)
        if key not in meta:
            return absent
        value = meta[key]
        if not isinstance(value, bool):
            msg = f"[tool.flext.namespace] {key} must be a boolean in {project_root}"
            raise TypeError(msg)
        return value

    @staticmethod
    def namespace_enabled(project_root: Path) -> bool:
        """Return whether namespace enforcement is enabled (enabled when unset).

        Returns:
            Whether namespace enforcement is enabled (enabled when unset).

        """
        return FlextInfraUtilitiesNamespaceConfig._namespace_flag(
            project_root,
            "enabled",
            absent=True,
        )

    @staticmethod
    def namespace_scan_dirs(project_root: Path) -> frozenset[str]:
        """Return declared and discovered active namespace source directories.

        Explicit declarations retain their schema validation but cannot remove
        other active Python roots from enforcement.

        Returns:
            Declared and discovered namespace source directories.

        Raises:
            TypeError: If [tool.flext.namespace] scan_dirs must be a list of non-empty
                strings in.
            ValueError: If scan_dirs is empty or Git declarations are invalid.

        """
        meta = FlextInfraUtilitiesNamespaceConfig.namespace_meta(project_root)
        scan_dirs: list[str] = [
            name
            for name in config.Infra.source_scan.roots
            if (project_root / name).is_dir()
        ]
        if "scan_dirs" in meta:
            configured = meta["scan_dirs"]
            scan_dirs = []
            if not isinstance(configured, list):
                msg = (
                    "[tool.flext.namespace] scan_dirs must be a list of "
                    f"non-empty strings in {project_root}"
                )
                raise TypeError(msg)
            for item in configured:
                if not isinstance(item, str) or not item.strip():
                    msg = (
                        "[tool.flext.namespace] scan_dirs must be a list of "
                        f"non-empty strings in {project_root}"
                    )
                    raise TypeError(msg)
                scan_dirs.append(item.strip())
            if not scan_dirs:
                msg = f"[tool.flext.namespace] scan_dirs is empty in {project_root}"
                raise ValueError(msg)
        return frozenset(
            FlextInfraUtilitiesProjectDiscovery.analyzer_python_roots(
                project_root,
                scan_dirs,
                workspace_excluded_top_dirs=frozenset(),
            )
        )

    @staticmethod
    def declared_namespace_roots(
        project_root: Path,
        names: Iterable[str],
        *,
        source_project: p.Infra.RopeProject | None = None,
    ) -> p.Result[frozenset[str]]:
        """Admit the top-level folders a project's declaration makes namespaces.

        A nonempty ``namespace_scan_dirs`` limits package and first-party
        namespaces to those roots, ``Infra.source_scan.roots`` and the declared
        repository namespace packages; every other folder is repository data.
        An absent or empty declaration admits every candidate.

        Returns:
            The admitted subset of ``names``, or the declaration's failure.

        """
        artifacts = FlextInfraUtilitiesProjectManagedArtifacts
        loaded = artifacts.load_repository_declaration_inputs(
            project_root, source_project=source_project
        )
        if loaded.failure:
            return r[frozenset[str]].from_failure(loaded)
        project = loaded.value.spec.project
        candidates = frozenset(names)
        if project is None or not project.namespace_scan_dirs:
            return r[frozenset[str]].ok(candidates)
        return r[frozenset[str]].ok(
            candidates
            & frozenset((
                *config.Infra.source_scan.roots,
                *project.namespace_scan_dirs,
                *project.repository_namespace_packages,
            ))
        )

    @staticmethod
    def namespace_include_dynamic_dirs(project_root: Path) -> bool:
        """Return whether namespace enforcement scans non-canonical dirs (off if unset).

        Returns:
            Whether namespace enforcement scans non-canonical dirs (off when unset).

        """
        return FlextInfraUtilitiesNamespaceConfig._namespace_flag(
            project_root,
            "include_dynamic_dirs",
            absent=False,
        )


__all__: list[str] = ["FlextInfraUtilitiesNamespaceConfig"]
