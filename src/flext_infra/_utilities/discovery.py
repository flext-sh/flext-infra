"""Project discovery utilities for package and workspace resolution.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import re
from collections.abc import MutableMapping, Sequence
from importlib.machinery import PathFinder
from pathlib import Path
from typing import TYPE_CHECKING, ClassVar

from flext_infra import c, config, r, t
from flext_infra._utilities import (
    FlextInfraUtilitiesNamespaceConfig,
    FlextInfraUtilitiesProjectDiscovery,
)
from flext_infra._utilities._pyproject import FlextInfraUtilitiesPyprojectConform

if TYPE_CHECKING:
    from flext_infra import p


class FlextInfraUtilitiesDiscovery(
    FlextInfraUtilitiesNamespaceConfig,
    FlextInfraUtilitiesProjectDiscovery,
    FlextInfraUtilitiesPyprojectConform,
):
    """Canonical discovery helpers for path, package, and Rope-backed scans."""

    _PARENT_CONSTANTS_FLEXT_CACHE: ClassVar[
        MutableMapping[tuple[str, bool], Sequence[str]]
    ] = {}

    @staticmethod
    def _discover_project_root_from_path(
        file_path: str,
        *,
        source_project: p.Infra.RopeProject | None = None,
    ) -> str:
        """Discover the enclosing project root through the current authority.

        Returns:
            The resulting ``str``.

        """
        resolved = Path(file_path).resolve()
        candidate = (
            resolved.parent
            if resolved.suffix in {c.Infra.EXT_PYTHON, c.Infra.EXT_PYTHON_STUB}
            # A project manifest belongs to the root it declares, never to a
            # parent discovered by walking above it.
            or resolved.name == c.PYPROJECT_FILENAME
            else resolved
        )
        wrapper_root: Path | None = None
        layout_root: Path | None = None
        for current in (candidate, *candidate.parents):
            manifest = current / c.PYPROJECT_FILENAME
            if (
                manifest.is_file()
                if source_project is None
                else source_project.source_query(manifest, "isfile")
            ):
                return str(current)
            if current.name == c.Infra.DEFAULT_SRC_DIR:
                wrapper_root = current.parent
                continue
            # Without a manifest only ``src`` marks a root: every other folder
            # name is a namespace solely relative to a declared project root.
            if (
                (current / c.Infra.DEFAULT_SRC_DIR).is_dir()
                if source_project is None
                else source_project.source_query(
                    current / c.Infra.DEFAULT_SRC_DIR, "isdir"
                )
            ):
                relative = candidate.relative_to(current)
                if layout_root is None and (
                    not relative.parts or relative.parts[0] == c.Infra.DEFAULT_SRC_DIR
                ):
                    layout_root = current
        discovered = layout_root or wrapper_root
        return str(discovered) if discovered is not None else ""

    @staticmethod
    def _relative_path_parts(resolved: Path, project_root: Path | None) -> t.StrTuple:
        """Return path parts relative to project root when possible.

        Returns:
            Path parts relative to project root when possible.

        """
        if project_root is None or not resolved.is_relative_to(project_root):
            return ()
        return resolved.relative_to(project_root).parts

    @staticmethod
    def _normalized_python_parts(resolved: Path, path_parts: t.StrTuple) -> t.StrTuple:
        """Normalize filesystem parts into package/module parts.

        Returns:
            The resulting ``t.StrTuple``.

        """
        if path_parts and path_parts[-1] == c.Infra.INIT_PY:
            return path_parts[:-1]
        if resolved.suffix == c.Infra.EXT_PYTHON and path_parts:
            return (*path_parts[:-1], resolved.stem)
        return path_parts

    @staticmethod
    def _package_name_from_src_dir(resolved: Path) -> str:
        """Return the package name when the path is a project root with src/<pkg>.

        Returns:
            The package name when the path is a project root with src/<pkg>.

        """
        src_dir = resolved / c.Infra.DEFAULT_SRC_DIR
        if not src_dir.is_dir():
            return ""
        for child in sorted(src_dir.iterdir()):
            if child.is_dir() and (child / c.Infra.INIT_PY).is_file():
                child_path: Path = child
                return child_path.name
        return ""

    @staticmethod
    def pytest_test_module(file_path: Path) -> bool:
        """Return whether a file is a pytest test module, not a production module.

        Returns:
            Whether a file is a pytest test module, not a production module.

        """
        if c.Infra.DIR_TESTS not in file_path.parts:
            return False
        file_name = file_path.name
        return (
            file_name.startswith(c.Infra.NAMESPACE_PYTEST_MODULE_PREFIX)
            or file_name.endswith(tuple(c.Infra.NAMESPACE_PYTEST_MODULE_SUFFIXES))
            or file_name == c.Infra.NAMESPACE_PYTEST_CONFTEST_MODULE
        )

    @staticmethod
    def project_root(
        file_path: Path,
        *,
        source_project: p.Infra.RopeProject | None = None,
    ) -> Path | None:
        """Discover the enclosing project root for one file or directory path.

        Returns:
            The resulting ``Path | None``.

        """
        project_root = FlextInfraUtilitiesDiscovery._discover_project_root_from_path(
            str(file_path),
            source_project=source_project,
        )
        return Path(project_root) if project_root else None

    @classmethod
    def _discover_package_from_path(cls, file_path: str) -> str:
        """Discover the package path cached by file path.

        Returns:
            The resulting ``str``.

        """
        resolved = Path(file_path).resolve()
        project_root_value = cls._discover_project_root_from_path(file_path)
        project_root = Path(project_root_value) if project_root_value else None
        normalized_parts = cls._normalized_python_parts(
            resolved,
            cls._relative_path_parts(resolved, project_root),
        )
        package_name = (
            cls.package_name_for_dir(
                project_root.joinpath(*normalized_parts), project_root=project_root
            )
            if project_root is not None
            else ""
        ) or cls._package_name_from_src_dir(resolved)
        if package_name:
            return package_name
        absolute_parts = cls._normalized_python_parts(resolved, resolved.parts)
        for index, part in enumerate(absolute_parts):
            if part == c.Infra.DEFAULT_SRC_DIR and absolute_parts[index + 1 :]:
                return ".".join(absolute_parts[index + 1 :])
        if resolved.name == c.Infra.INIT_PY:
            top_level_parts = tuple(
                part for part in absolute_parts if part and part != resolved.anchor
            )
            match top_level_parts:
                case (_, package_name):
                    resolved_package: str = package_name
                    return resolved_package
                case _:
                    pass
        if project_root is None:
            return ""

        return cls.project_package_name(project_root)

    @classmethod
    def package_name(cls, file_path: Path) -> str:
        """Discover the module or package path for one Python file or package directory.

        Returns:
            The resulting ``str``.

        """
        return cls._discover_package_from_path(str(file_path))

    @staticmethod
    def declared_package_dir(
        package_name: str,
        *,
        search_paths: Sequence[str],
    ) -> Path | None:
        """Elect the physical package directory inside the supplied paths only.

        Per-repository resolution law: discovery never consults the ambient
        interpreter environment, where divergent member libraries would leak
        in; every caller supplies the repository's own explicit search paths.

        Returns:
            The unique package directory, or None for an absent name/plain module.

        Raises:
            ValueError: If the declared package has ambiguous physical origins.

        """
        locations: Sequence[str] = search_paths
        components = package_name.split(".")
        for index in range(len(components)):
            spec = PathFinder.find_spec(".".join(components[: index + 1]), locations)
            if spec is None or not spec.submodule_search_locations:
                return None
            locations = spec.submodule_search_locations
        if len(locations) != 1:
            msg = f"declared package has ambiguous physical origins: {package_name}"
            raise ValueError(msg)
        return Path(locations[0])

    @classmethod
    def rope_repository_root(cls, repository_root: Path) -> Path:
        """Resolve a local project without expanding it to an ancestor workspace.

        Returns:
            The resulting ``Path``.

        """
        resolved_root = repository_root.resolve()
        execution_dir = (
            resolved_root if resolved_root.is_dir() else resolved_root.parent
        )
        discovered_root = cls.project_root(resolved_root)
        project_root = discovered_root
        if (
            resolved_root.is_dir()
            and not (execution_dir / c.PYPROJECT_FILENAME).is_file()
        ):
            namespace_execution = (
                discovered_root is not None
                and resolved_root != discovered_root
                and resolved_root.is_relative_to(discovered_root)
                and cls.root_namespace(
                    discovered_root,
                    resolved_root.relative_to(discovered_root).parts[0],
                )
            )
            if not namespace_execution:
                project_root = resolved_root
        if project_root is not None and (
            (project_root / c.PYPROJECT_FILENAME).is_file()
            or (project_root / c.Infra.GIT_DIR).exists()
        ):
            return project_root
        return resolved_root

    @classmethod
    def find_all_pyproject_files(
        cls,
        repository_root: Path,
        *,
        skip_dirs: frozenset[str] | None = None,
        project_paths: Sequence[Path] | None = None,
    ) -> p.Result[Sequence[Path]]:
        """Find all managed ``pyproject.toml`` files for one workspace root.

        Returns:
            The resulting ``p.Result[Sequence[Path]]``.

        """
        if not repository_root.exists() or not repository_root.is_dir():
            return r[Sequence[Path]].ok([])
        effective_skip = (
            skip_dirs
            if skip_dirs is not None
            else frozenset(config.Infra.codegen.deps_discovery_excluded_dirs)
        )
        # Explicit project paths are a hard write-scope boundary. Without one,
        # discovery is strictly local to the repository supplied by the caller.
        scan_roots = (
            sorted({project_path.resolve() for project_path in project_paths})
            if project_paths is not None
            else [repository_root.resolve()]
        )
        all_files: list[Path] = []
        for scan_root in scan_roots:
            if scan_root.is_file():
                if scan_root.name != c.PYPROJECT_FILENAME:
                    return r[Sequence[Path]].fail(
                        f"explicit project file must be "
                        f"{c.PYPROJECT_FILENAME}: {scan_root}",
                    )
                all_files.append(scan_root)
                continue
            if not scan_root.is_dir():
                return r[Sequence[Path]].fail(
                    f"explicit project path is not accessible: {scan_root}",
                )
            try:
                all_files.extend(
                    sorted(
                        path
                        for path in scan_root.rglob(c.PYPROJECT_FILENAME)
                        if not any(
                            part.startswith(".") or part in effective_skip
                            for part in path.relative_to(scan_root).parts[:-1]
                        )
                    ),
                )
            except OSError as exc:
                return r[Sequence[Path]].fail_op("pyproject file scan", exc)
        if project_paths is not None:
            all_files = [
                path
                for path in all_files
                if any(
                    path.is_relative_to(project_path) for project_path in project_paths
                )
            ]
        return r[Sequence[Path]].ok(all_files)

    @classmethod
    def discover_first_party_namespaces(
        cls,
        project_dir: Path,
        *,
        source_project: p.Infra.RopeProject | None = None,
    ) -> Sequence[str]:
        """Discover live regular, namespace, and stub packages under ``src/``.

        Returns:
            The resulting ``Sequence[str]``.

        """
        return [
            name
            for name in cls.discover_python_dirs(
                project_dir / c.Infra.DEFAULT_SRC_DIR,
                workspace_excluded_top_dirs=frozenset(),
                source_project=source_project,
            )
            if name.isidentifier()
        ]

    @classmethod
    def deptry_first_party_namespaces(
        cls,
        *,
        path: Path,
        planned_sources: Sequence[Path] = (),
        repository_namespace_packages: Sequence[str] = (),
        source_project: p.Infra.RopeProject | None = None,
    ) -> Sequence[str]:
        """Derive only packages owned by this target's production tree.

        Peer distributions remain dependencies even when their source checkouts
        share a superproject or their packages are installed in the same runtime.

        Returns:
            Target-local live and planned production namespaces.

        """
        src_dir = path / c.Infra.DEFAULT_SRC_DIR
        planned_parts = (
            source.relative_to(src_dir).parts
            for source in planned_sources
            if source.is_relative_to(src_dir)
        )
        planned_packages = {
            parts[0]
            for parts in planned_parts
            if len(parts) > 1 and parts[0].isidentifier()
        }
        return sorted({
            *cls.discover_first_party_namespaces(path, source_project=source_project),
            *planned_packages,
            *repository_namespace_packages,
        })

    @classmethod
    def deptry_exclude_patterns(cls, globs: Sequence[str]) -> tuple[str, ...]:
        """Translate analyzer exclusion globs into deptry's regex patterns.

        deptry compiles every ``extend_exclude`` entry as an anchored regex
        over the file path, so a config glob like ``**/_vendor/**`` becomes
        ``(?:.*/)?_vendor/.*$`` instead of being passed verbatim (the pinned
        deptry panics on glob-only patterns).

        Returns:
            One anchored regex per declared glob, in declaration order.

        """
        patterns = []
        for glob in globs:
            segments: list[str] = []
            # The optional path prefix already covers zero or more directories.
            for segment in glob.removeprefix("**/").split("/"):
                if segment == "**":
                    segments.append(".*")
                    continue
                rendered = ""
                for char in segment:
                    if char == "*":
                        rendered += "[^/]*"
                    elif char == "?":
                        rendered += "[^/]"
                    else:
                        rendered += re.escape(char)
                segments.append(rendered)
            patterns.append(f"^(?:.*/)?{'/'.join(segments)}$")
        return tuple(patterns)

    @classmethod
    def first_party_namespaces(
        cls,
        *,
        path: Path,
        planned_sources: Sequence[Path] = (),
        source_project: p.Infra.RopeProject | None = None,
    ) -> Sequence[str]:
        """Compose the import-order family of one project's own namespaces.

        The one owner of the first-party set: the projection of Ruff's
        ``known-first-party`` and every import sorter of this package read it, so
        no two of them can rank the same import differently.

        Auxiliary packages belong to the candidate before publication, so Ruff
        must not wait for their physical initializers to identify local imports.

        Returns:
            The sorted namespaces in the declared import-order family.

        """
        return sorted({
            *cls.deptry_first_party_namespaces(
                path=path,
                planned_sources=planned_sources,
                source_project=source_project,
            ),
            *cls._workspace_project_namespaces(path, source_project=source_project),
            *cls.declared_namespace_roots(
                path,
                (
                    namespace
                    for namespace in cls.discover_python_dirs(
                        path,
                        workspace_excluded_top_dirs=frozenset(),
                        source_project=source_project,
                    )
                    if namespace != c.Infra.DEFAULT_SRC_DIR and namespace.isidentifier()
                ),
                source_project=source_project,
            ).unwrap(),
        })

    @classmethod
    def _workspace_project_namespaces(
        cls,
        project_dir: Path,
        *,
        source_project: p.Infra.RopeProject | None = None,
    ) -> Sequence[str]:
        """Name the package of every project the root's ``.gitmodules`` governs.

        Topology law: only a repository that declares ``.gitmodules`` composes
        child projects; a standalone checkout has none to discover. A malformed
        declaration raises, because Ruff settings without a child package would
        drift from the workspace with no signal.

        Returns:
            The import package of each governed child project.

        """
        manifest = project_dir / c.Infra.GITMODULES
        if not (
            manifest.is_file()
            if source_project is None
            else source_project.source_query(manifest, "isfile")
        ):
            return ()
        root = project_dir.resolve()
        packages = (
            cls.project_package_name(project, source_project=source_project)
            for project in cls.discover_project_roots(
                project_dir, source_project=source_project
            )
            if project != root
        )
        return sorted({
            namespace
            for package in packages
            if (namespace := package.replace("-", "_")).isidentifier()
        })


__all__: list[str] = ["FlextInfraUtilitiesDiscovery"]
