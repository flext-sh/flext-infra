"""Native state and cached read-only queries of the Rope workspace DSL.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, MutableMapping, Sequence, Set as AbstractSet
from contextlib import ExitStack
from operator import attrgetter
from pathlib import Path
from time import perf_counter
from typing import ClassVar

from flext_infra import c, m, p, s, t, u


class FlextInfraWorkspaceRopeQuery(s[p.Infra.RopeWorkspaceSession]):
    """Own the native Rope project, structural index, and read-only query caches."""

    model_envelope_checker: t.Port[p.Infra.ModelEnvelopeChecker] | None = m.Field(
        default=None,
        exclude=True,
        description="Composition-owned native checker for model-envelope admission",
    )

    ambiguous_literal_recorder: t.Port[p.Infra.AmbiguousLiteralRecorder] | None = (
        m.Field(
            default=None,
            exclude=True,
            description="Receiver of the literals a plan kept for manual treatment",
        )
    )

    semantic_rename_planner: t.Port[p.Infra.NativeSemanticRenamePlanner] | None = (
        m.Field(
            default=None,
            exclude=True,
            description="Application-owned native rename planner",
        )
    )

    _rope_repository_root: Path
    _rope_project: t.Infra.RopeProject | None = m.PrivateAttr(
        default_factory=lambda: None,
    )
    _owns_rope_project: bool = m.PrivateAttr(default=True)
    _snapshot: p.Infra.WorkspaceSnapshot | None = m.PrivateAttr(
        default_factory=lambda: None,
    )
    _snapshot_scope: ExitStack | None = m.PrivateAttr(default_factory=lambda: None)
    _view_project: t.Infra.RopeProject | None = m.PrivateAttr(
        default_factory=lambda: None,
    )
    _workspace_index: p.Infra.RopeWorkspaceIndex | None = m.PrivateAttr(
        default_factory=lambda: None,
    )
    _external_sources: tuple[str, ...] | None = m.PrivateAttr(
        default_factory=lambda: None,
    )
    _resource_cache: MutableMapping[str, t.Infra.RopeFile | None] = m.PrivateAttr(
        default_factory=dict,
    )
    _name_index: (
        MutableMapping[str, tuple[tuple[Path, str, tuple[int, ...]], ...]] | None
    ) = m.PrivateAttr(default_factory=lambda: None)
    _import_dependents_index: MutableMapping[str, tuple[Path, ...]] | None = (
        m.PrivateAttr(default_factory=lambda: None)
    )

    _SURFACE_DIRS: ClassVar[Sequence[str]] = (
        c.Infra.DIR_TESTS,
        c.Infra.DIR_EXAMPLES,
        c.Infra.DIR_SCRIPTS,
    )

    @property
    def model_protocol_routes(self) -> Mapping[str, str]:
        """Read the projection owner's public model/protocol routes.

        Returns:
            The routes of this authenticated source context.

        """
        return u.Infra.model_protocol_routes(self.repository_root, self.rope_project)

    @property
    def model_protocol_identities(self) -> Mapping[str, str]:
        """Read the same projection's native declaration identity view.

        Returns:
            Fully qualified model and protocol identities.

        """
        return {
            model: protocol
            for model, protocol, _destination in u.Infra.model_protocol_declarations(
                self.repository_root, self.rope_project
            )
        }

    @property
    def rope_repository_root(self) -> Path:
        """Canonical root used for the shared Rope project."""
        return self._rope_repository_root

    @property
    def snapshot(self) -> p.Infra.WorkspaceSnapshot:
        """Retain structural inventory with the repository's native source owners.

        An injected engine keeps its election and lifetime. Otherwise the
        repository root elects sources within the enclosing structural root;
        sibling inventory members remain dependency lookups. Failed snapshot
        initialization closes this session's entered resources.
        """
        snapshot = self._snapshot
        if snapshot is None:
            root = (
                self._rope_repository_root.resolve()
                if self._rope_project is None
                else Path(self._rope_project.root.real_path)
            )
            with ExitStack() as scope:
                source_project: p.Infra.RopeProject | None = self._rope_project
                if source_project is None:
                    source_project = scope.enter_context(
                        u.Infra.workspace_overlay_project(
                            root, (self.repository_root.resolve(),)
                        )
                    )
                snapshot = scope.enter_context(
                    u.Infra.workspace_snapshot(
                        root,
                        tuple(
                            dict.fromkeys((
                                root,
                                *(
                                    member
                                    for member in u.Infra.discover_rope_project_roots(
                                        root, source_project=self._rope_project
                                    )
                                    if member.is_relative_to(root)
                                ),
                            ))
                        ),
                        source_project=source_project,
                    ),
                )
                self._snapshot_scope = scope.pop_all()
                self._snapshot = snapshot
        return snapshot

    @property
    def rope_project(self) -> t.Infra.RopeProject:
        """Shared Rope project: the snapshot's one engine, unless a view is bound."""
        rope_project = self._rope_project
        if rope_project is None:
            started_at = perf_counter()
            u.Cli.info(f"rope: opening workspace at {self._rope_repository_root}")
            rope_project = self.snapshot.engine
            self._rope_project = rope_project
            self._owns_rope_project = False
            u.Cli.info(f"rope: workspace ready in {perf_counter() - started_at:.2f}s")
        return rope_project

    @property
    def workspace_index(self) -> p.Infra.RopeWorkspaceIndex:
        """Cached workspace index for the shared Rope project."""
        workspace_index = self._workspace_index
        if workspace_index is None:
            started_at = perf_counter()
            u.Cli.info(
                f"rope: indexing python workspace at {self._rope_repository_root}",
            )
            workspace_index = u.Infra.index_rope_workspace(
                self.snapshot,
                self.repository_root,
                project=self._view_project,
            )
            self._workspace_index = workspace_index
            u.Cli.info(
                "rope: indexed "
                f"{len(workspace_index.package_dirs)} package dirs and "
                f"{len(workspace_index.modules_by_path)} modules in "
                f"{perf_counter() - started_at:.2f}s",
            )
        return workspace_index

    def resource(self, file_path: Path) -> t.Infra.RopeFile | None:
        """Resolve one cached live resource or bound planning resource.

        Returns:
            The resource, or ``None`` when absent or outside the workspace.

        """
        lexical_path = file_path.absolute()
        root = Path(self.rope_project.root.real_path)
        if not lexical_path.is_relative_to(root):
            return None
        path = self._source_path(lexical_path)
        cache_key = str(path)
        if cache_key in self._resource_cache:
            return self._resource_cache[cache_key]
        if self._owns_rope_project:
            resource = u.Infra.resolve_resource_from_path(self.rope_project, file_path)
        elif not path.is_relative_to(root) or not self.rope_project.source_query(
            path, "isfile"
        ):
            return None
        else:
            resource = u.Infra.require_file_resource(
                self.rope_project.get_resource(path.relative_to(root).as_posix()),
                path,
            )
        self._resource_cache[cache_key] = resource
        return resource

    def semantic(self, file_path: Path) -> p.Infra.ModuleSemanticState:
        """Resolve a module's semantic state through the native Rope query owner.

        Returns:
            The semantic state of the bound module resource.

        """
        return u.Infra.resolve_module_semantic_state(
            self.rope_project,
            self._resource_for(file_path),
        )

    def module(self, file_path: Path) -> p.Infra.RopeModuleIndexEntry | None:
        """Return one indexed module entry for the requested file path.

        Returns:
            One indexed module entry for the requested file path.

        """
        if not file_path.absolute().is_relative_to(
            Path(self.rope_project.root.real_path)
        ):
            return None
        raw = self.workspace_index.modules_by_path.get(
            str(self._source_path(file_path))
        )
        if raw is None:
            return None
        validated: p.Infra.RopeModuleIndexEntry = (
            m.Infra.RopeModuleIndexEntry.model_validate(raw)
        )
        return validated

    def package(self, package_dir: Path) -> p.Infra.RopePackageIndexEntry | None:
        """Return one indexed package entry for the requested directory.

        Returns:
            One indexed package entry for the requested directory.

        """
        if not package_dir.absolute().is_relative_to(
            Path(self.rope_project.root.real_path)
        ):
            return None
        raw = self.workspace_index.packages_by_dir.get(
            str(self._source_path(package_dir))
        )
        if raw is None:
            return None
        validated: p.Infra.RopePackageIndexEntry = (
            m.Infra.RopePackageIndexEntry.model_validate(raw)
        )
        return validated

    def modules(
        self,
        *,
        project_names: Sequence[str] | None = None,
    ) -> Sequence[p.Infra.RopeModuleIndexEntry]:
        """Return path-sorted module entries, optionally only the named projects'.

        Returns:
            Path-sorted module entries, optionally only the named projects'.

        """
        selected = frozenset(project_names or ())
        return tuple(
            sorted(
                (
                    entry
                    for entry in self.workspace_index.modules_by_path.values()
                    if not selected
                    or (
                        entry.project_root is not None
                        and entry.project_root.name in selected
                    )
                ),
                key=attrgetter("file_path"),
            ),
        )

    def source(self, file_path: Path) -> str:
        """Return one module source snapshot from the active Rope workspace.

        Returns:
            One module source snapshot from the active Rope workspace.

        """
        text: str = self._resource_for(file_path).read()
        return text

    def import_dependents(self, import_target: str) -> tuple[Path, ...]:
        """Return cached module paths that semantically import ``import_target``.

        Returns:
            Cached module paths that semantically import ``import_target``.

        """
        if not import_target:
            return ()
        index = self._import_dependents_index
        if index is None:
            dependents: MutableMapping[str, set[Path]] = defaultdict(set)
            for module in self.modules():
                file_path = self._source_path(module.file_path)
                for target in self.semantic(file_path).semantic_imports.values():
                    if not target:
                        continue
                    dependents[target].add(file_path)
            index = {
                target: tuple(sorted(paths)) for target, paths in dependents.items()
            }
            self._import_dependents_index = index
        return index.get(import_target, ())

    def reference_files(self, names: frozenset[str]) -> Mapping[str, list[Path]]:
        """Bound native occurrence queries to files that mention a candidate.

        Returns:
            Candidate paths across every member in the active Rope view.

        """
        project = self.rope_project
        snapshot = self.snapshot
        found: dict[str, list[Path]] = defaultdict(list)
        if not names:
            return found
        for member in snapshot.members:
            for path in u.Infra.workspace_python_files(
                snapshot,
                member,
                project=None if project is snapshot.engine else project,
            ):
                text = project.source_text(path)
                for name in names.intersection(
                    c.Infra.IDENTIFIER_PATTERN.findall(text)
                ):
                    found[name].append(path)
        return found

    def consumed_names(
        self, declared: Mapping[str, frozenset[Path]]
    ) -> AbstractSet[str]:
        """Select the names the code of some file besides their ``declared`` ones uses.

        The projects that consume this workspace are read only for the names no
        member uses. A word in a comment or in a string is no use.

        Returns:
            The consumed names.

        """
        project = self.rope_project
        found = {
            name
            for name, paths in self.reference_files(frozenset(declared)).items()
            if any(
                name
                in u.Infra.require_source_module(
                    project.get_pymodule(u.Infra.file_resource_at(project, path))
                ).get_occurrence_names()
                for path in paths
                if path not in declared[name]
            )
        }
        pending = declared.keys() - found
        if pending and self._external_sources is None:
            roots = u.Infra.import_project_roots(
                self.repository_root, include_consumers=True
            )
            self._external_sources = tuple(
                (consumer / target).read_text(encoding=c.DEFAULT_ENCODING)
                for consumer in sorted({*roots} - {*self.snapshot.members})
                for target in u.Infra.governed_scan_targets(consumer)
                if target.endswith(c.Infra.EXT_PYTHON)
            )
        for source in self._external_sources or ():
            if pending.intersection(c.Infra.IDENTIFIER_PATTERN.findall(source)):
                used = u.Infra.build_string_module(None, source).get_occurrence_names()
                found |= pending & used
                pending -= used
        return found

    def name_index(
        self,
    ) -> Mapping[str, tuple[tuple[Path, str, tuple[int, ...]], ...]]:
        """Return a cached ``{name: ((path, surface, lines), ...)}`` workspace index.

        Returns:
            A cached ``{name: ((path, surface, lines), ...)}`` workspace index.

        """
        if self._name_index is not None:
            return self._name_index
        index: MutableMapping[str, list[tuple[Path, str, list[int]]]] = {}
        for entry in self.workspace_index.modules_by_path.values():
            py_file = entry.file_path
            source_text = self._resource_for(py_file).read()
            surface = self._reference_surface_for(py_file)
            lines_by_name: MutableMapping[str, list[int]] = {}
            for lineno, source_line in enumerate(source_text.splitlines(), start=1):
                for match in c.Infra.IDENTIFIER_PATTERN.finditer(source_line):
                    name = match.group(0)
                    lines_by_name.setdefault(name, []).append(lineno)
            for name, line_numbers in lines_by_name.items():
                index.setdefault(name, []).append((py_file, surface, line_numbers))
        self._name_index = {
            name: tuple((path, surface, tuple(lines)) for path, surface, lines in refs)
            for name, refs in index.items()
        }
        return self._name_index

    def _resource_for(self, file_path: Path) -> t.Infra.RopeFile:
        """Require a resource inside the active Rope workspace.

        Returns:
            The bound Rope file resource.

        Raises:
            FileNotFoundError: If a workspace file is absent.
            ValueError: If the path is outside the active workspace.

        """
        resource = self.resource(file_path)
        if resource is not None:
            return resource
        resolved_path = self._source_path(file_path)
        if resolved_path.is_relative_to(
            Path(self.rope_project.root.real_path)
        ) and not self.rope_project.source_query(resolved_path, "isfile"):
            raise FileNotFoundError(resolved_path)
        msg = f"path is outside the active rope workspace: {file_path}"
        raise ValueError(msg)

    def _source_path(self, path: Path) -> Path:
        """Use the native filesystem's captured address for this source epoch.

        Returns:
            The path elected by the same filesystem that serves source bytes.

        """
        return Path(self.rope_project.fscommands.realpath(str(path)))

    @classmethod
    def _reference_surface_for(cls, file_path: Path) -> str:
        """Return the reference surface for a file path.

        Returns:
            The reference surface for a file path.

        """
        for part in file_path.parts:
            if part in cls._SURFACE_DIRS:
                surface: str = part
                return surface
        default_src: str = c.Infra.DEFAULT_SRC_DIR
        return default_src


__all__: list[str] = ["FlextInfraWorkspaceRopeQuery"]
