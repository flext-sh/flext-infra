"""Physical source witnesses and effective candidate bytes for projection and refactoring.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Generator, Mapping
from os.path import realpath
from pathlib import Path
from typing import Self

from flext_cli import u

from flext_infra import c, config, p


class FlextInfraSourceOverlay:
    """Read-only filesystem view: planned bytes overlay authenticated captures.

    A planned ``None`` hides a live file; directories holding planned
    files exist even before publication creates them. Rope providers and
    source planning reuse the same first-read bytes and physical witness;
    a later disk edit remains a publication conflict.
    """

    _source_roots: tuple[Path, ...]
    _root_owners: tuple[tuple[Path, bool], ...]

    def __init__(
        self,
        plans: tuple[p.Infra.CodegenFilePlan, ...],
        *,
        observations: tuple[p.Cli.AtomicFileState, ...] | None = None,
        source_roots: tuple[Path, ...] = (),
        dependency_roots: tuple[Path, ...] = (),
        captures: tuple[
            dict[str, Path],
            dict[Path, p.Cli.AtomicFileState],
            dict[Path, set[str]],
            set[Path],
            bool,
        ]
        | None = None,
    ) -> None:
        """Pin captured reads before admitting declared source effects.

        ``None`` selects native first-read observation. An explicit tuple,
        including an empty tuple, selects a closed source observation.
        ``captures`` shares another view's first-read witnesses (see
        ``derive``); ``None`` starts an independent capture.

        """
        self._physical: dict[str, Path] = {}
        self._states: dict[Path, p.Cli.AtomicFileState] = {}
        self._files: dict[Path, bytes] = {}
        self._hidden: set[Path] = set()
        self._directories: set[Path] = set()
        self._planned_children: dict[Path, set[str]] = {}
        self._observed_children: dict[Path, set[str]] = {}
        self._observed_directories: set[Path] = set()
        self._closed_observations = False
        self._dependency_roots = tuple(
            self._resolved(str(path)) for path in dependency_roots
        )
        self.select_source_roots(source_roots)
        self._closed_observations = observations is not None
        self.plans: tuple[p.Infra.CodegenFilePlan, ...] = ()
        self.analysis: Mapping[Path, bytes] = {}
        if captures is not None:
            (
                self._physical,
                self._states,
                self._observed_children,
                self._observed_directories,
                self._closed_observations,
            ) = captures
        for state in observations if observations is not None else ():
            self.observe(state)
        self.replace(plans)

    @property
    def captures(
        self,
    ) -> tuple[
        dict[str, Path],
        dict[Path, p.Cli.AtomicFileState],
        dict[Path, set[str]],
        set[Path],
        bool,
    ]:
        """The first-read witnesses a derived view shares by reference.

        Returns:
            Physical identities, captured states, observed membership and
            whether the observation is closed.

        """
        return (
            self._physical,
            self._states,
            self._observed_children,
            self._observed_directories,
            self._closed_observations,
        )

    @property
    def inputs(self) -> tuple[p.Cli.AtomicFileState, ...]:
        """Return first-read physical observations in path order."""
        return tuple(self._states[path] for path in sorted(self._states))

    def observe(self, state: p.Cli.AtomicFileState) -> None:
        """Retain one witness and its original filesystem membership.

        Raises:
            ValueError: A physical path already has another captured witness.

        """
        path = self._resolved(str(state.path))
        for parent in path.parents:
            self._physical.setdefault(str(parent), parent)
        previous = self._states.get(path)
        if previous is not None:
            if previous != state:
                message = f"source observations disagree for physical path: {path}"
                raise ValueError(message)
            return
        self._states[path] = state
        if state.content is not None:
            self._observed_directories.update(path.parents)
            for child in (path, *path.parents):
                if child.parent != child:
                    self._observed_children.setdefault(child.parent, set()).add(
                        child.name
                    )

    def rescan(self) -> None:
        """Begin a new physical epoch: drop first-read captures, keep plans.

        Shared captures are cleared in place, so every derived view enters
        the same epoch. A closed observation is a fixed candidate and has no
        physical reads to renew.
        """
        if self._closed_observations:
            return
        self._physical.clear()
        self._states.clear()
        self._observed_children.clear()
        self._observed_directories.clear()

    def bind_reads(
        self,
        *,
        observations: tuple[p.Cli.AtomicFileState, ...] | None,
        dependency_roots: tuple[str, ...],
    ) -> None:
        """Close captured reads, then pin the elected dependency roots.

        ``None`` keeps native first-read observation open; an explicit
        tuple, including an empty tuple, closes the source observation.

        """
        if observations is not None:
            for state in observations:
                self.observe(state)
            self._closed_observations = True
        self._dependency_roots = tuple(
            self._resolved(folder) for folder in dependency_roots
        )
        self._elect_root_owners()

    def derive(self) -> Self:
        """Open a plan-free view over this view's physical witnesses.

        The derived view shares the first-read captures, their directory
        membership and path identities, so every view of one authority
        reads the same bytes and a later disk edit remains a conflict in
        all of them. Planned effects stay private to each view.

        Returns:
            A distinct view without planned effects.

        """
        return type(self)(
            (),
            source_roots=self._source_roots,
            dependency_roots=self._dependency_roots,
            captures=self.captures,
        )

    def select_source_roots(self, roots: tuple[Path, ...]) -> None:
        """Use the native election's current source roots for captured reads."""
        self._source_roots = tuple(self._resolved(str(path)) for path in roots)
        self._elect_root_owners()

    def _elect_root_owners(self) -> None:
        """Elect the most specific source or dependency root per lookup."""
        owners = dict.fromkeys(self._dependency_roots, False)
        owners.update(dict.fromkeys(self._source_roots, True))
        self._root_owners = tuple(
            sorted(
                owners.items(), key=lambda item: len(item[0].parts), reverse=True
            )
        )

    def source_member(self, path: Path) -> bool:
        """Keep source traversal separate from native SDK lookup roots.

        Returns:
            Whether the path belongs to or leads to an elected source root.

        """
        if not self._closed_observations:
            return True
        resolved = self._resolved(str(path))
        return self._captured_source(resolved) or any(
            root.is_relative_to(resolved) for root in self._source_roots
        )

    @property
    def directory_membership(self) -> frozenset[Path]:
        """The captured and planned directories visible to native observers.

        Returns:
            The logical directory identities of this view.

        """
        return frozenset(self._observed_directories | self._directories)

    def captured_directory(self, path: str) -> bool:
        """Read directory membership from observations and declared effects.

        Returns:
            Whether the view already owns this directory independently of disk.

        """
        resolved = self._resolved(path)
        return (
            resolved in self._directories
            or resolved in self._observed_directories
            or (self._captured_source(resolved) and resolved in self._source_roots)
        )

    def _captured_source(self, path: Path) -> bool:
        """Distinguish captured sources from explicitly elected SDK roots.

        The most specific elected root owns a lookup. Source ownership wins
        a tie, including editable paths also present on the Python path.

        Returns:
            Whether the lookup belongs to the closed source observation.

        """
        if not self._closed_observations:
            return False
        return self._elected_source_owner(path)

    def source_owned(self, path: Path) -> bool:
        """Answer whether the project's elected source roots own a path.

        Dependency roots elected from the Python path are lookup roots
        only: a module they own is never an edit target of this project.

        Returns:
            Whether the most specific elected root is a source root.

        """
        return self._elected_source_owner(self._resolved(str(path)))

    def _elected_source_owner(self, path: Path) -> bool:
        """Elect the most specific source or dependency root for a physical path.

        Source ownership wins a tie, including editable paths also present
        on the Python path.

        Returns:
            Whether the electing root is a source root.

        """
        return next(
            (
                source
                for root, source in self._root_owners
                if path.is_relative_to(root)
            ),
            False,
        )

    def replace(
        self,
        plans: tuple[p.Infra.CodegenFilePlan, ...],
        analysis: Mapping[Path, bytes] | None = None,
    ) -> tuple[tuple[Path, bool, bool], ...]:
        """Change only candidate deltas, retaining authenticated preimages.

        ``analysis`` binds read-only bytes over existing dependency files:
        native resolution reads them, but they never join ``plans`` and so
        never reach publication. ``None`` declares no analysis view.

        Returns:
            Changed source paths and their preceding/following existence.

        """
        views = self._analysis_views(analysis)
        selected = self._selected_plans(plans, views)
        for plan in selected.values():
            self.observe(plan.before)
        changed: list[tuple[Path, bool, bool]] = []
        for path in sorted(
            self._files.keys() | self._hidden | selected.keys() | views.keys()
        ):
            previous = (
                self._files[path]
                if path in self._files
                else None
                if path in self._hidden
                else self._states[path].content
            )
            plan = selected.get(path)
            following = (
                views[path]
                if path in views
                else self._states[path].content
                if plan is None
                else plan.desired_content
            )
            if previous != following:
                changed.append((path, previous is not None, following is not None))
            self._overlay_path(
                path,
                following,
                overlaid=plan is not None or path in views,
                hidden=plan is not None and following is None,
            )
        self.plans = plans
        self.analysis = views
        return tuple(changed)

    def _overlay_path(
        self,
        path: Path,
        following: bytes | None,
        *,
        overlaid: bool,
        hidden: bool,
    ) -> None:
        """Apply one path's following bytes, membership and hidden state."""
        if path in self._files and (not overlaid or following is None):
            del self._files[path]
            self._remove_membership(path)
        if overlaid and following is not None:
            if path not in self._files:
                self._add_membership(path)
            self._files[path] = following
        if hidden:
            self._hidden.add(path)
        else:
            self._hidden.discard(path)

    def _analysis_views(
        self, analysis: Mapping[Path, bytes] | None
    ) -> dict[Path, bytes]:
        """Admit read-only analysis bytes that shadow no owned source.

        Returns:
            The resolved analysis view of each supplied path.

        Raises:
            ValueError: An analysis view shadows an owned source.

        """
        views: dict[Path, bytes] = {}
        for supplied, content in (analysis or {}).items():
            path = self._resolved(str(supplied))
            if self._elected_source_owner(path):
                msg = f"analysis view cannot shadow an owned source: {path}"
                raise ValueError(msg)
            self.source_state(path)
            views[path] = content
        return views

    def _selected_plans(
        self,
        plans: tuple[p.Infra.CodegenFilePlan, ...],
        views: Mapping[Path, bytes],
    ) -> dict[Path, p.Infra.CodegenFilePlan]:
        """Select one consistent candidate plan per physical path.

        Returns:
            Each resolved path with its single declared plan.

        Raises:
            ValueError: A plan disagrees with a retained witness or another
                plan for the same path, or an analysis view shadows it.

        """
        selected: dict[Path, p.Infra.CodegenFilePlan] = {}
        for plan in plans:
            path = self._resolved(str(plan.path))
            previous = selected.get(path)
            observed = self._states.get(path)
            conflicting_plan = previous is not None and (
                previous.before != plan.before
                or previous.desired_content != plan.desired_content
                or previous.desired_mode != plan.desired_mode
            )
            if conflicting_plan or (
                observed is not None and observed != plan.before
            ):
                msg = f"candidate source conflicts with captured state: {path}"
                raise ValueError(msg)
            if path in views:
                msg = f"analysis view shadows a declared plan: {path}"
                raise ValueError(msg)
            selected[path] = plan
        return selected

    def _add_membership(self, path: Path) -> None:
        """Add only the candidate path's ancestor membership."""
        self._directories.update(path.parents)
        for child in (path, *path.parents):
            if child.parent != child:
                self._planned_children.setdefault(child.parent, set()).add(
                    child.name
                )

    def _remove_membership(self, path: Path) -> None:
        """Retire only ancestor entries no other candidate source uses."""
        for child in (path, *path.parents):
            parent = child.parent
            if parent == child:
                break
            children = self._planned_children[parent]
            children.remove(child.name)
            if children:
                break
            del self._planned_children[parent]
            self._directories.discard(parent)

    def realpath(self, path: str) -> str:
        """Return the physical absolute identity of a path.

        Returns:
            The resolved path.

        """
        return str(self._resolved(path))

    def _resolved(self, path: str) -> Path:
        """Resolve one path once for the lifetime of this read-only view.

        Returns:
            The physical path identity.

        """
        physical = self._physical.get(path)
        if physical is None:
            logical = Path(path)
            if self._closed_observations:
                for parent in logical.parents:
                    pinned = self._physical.get(str(parent))
                    if pinned is None:
                        continue
                    candidate = pinned / logical.relative_to(parent)
                    if self._captured_source(candidate):
                        physical = candidate
                    break
            if physical is None:
                physical = Path(realpath(path))
            self._physical[path] = physical
        return physical

    def exists(self, path: str) -> bool:
        """Report planned, planned-parent and visible live paths.

        Returns:
            Whether the path exists in the overlaid view.

        """
        return self.isfile(path) or self.isdir(path)

    def isfile(self, path: str) -> bool:
        """Report captured and planned files, or native dependency files.

        Returns:
            Whether the path is a file in the overlaid view.

        """
        resolved = self._resolved(path)
        if resolved in self._files:
            return True
        if resolved in self._states:
            return (
                resolved not in self._hidden
                and self._states[resolved].content is not None
            )
        if self._captured_source(resolved):
            return False
        return resolved not in self._hidden and resolved.is_file()

    def isdir(self, path: str) -> bool:
        """Report observed parents, planned directories or native dependencies.

        Returns:
            Whether the path is a directory in the overlaid view.

        """
        resolved = self._resolved(path)
        if self.captured_directory(path):
            return True
        if (
            resolved in self._states
            or resolved in self._files
            or resolved in self._hidden
        ):
            return False
        if self._captured_source(resolved):
            return resolved in self._source_roots
        return resolved.is_dir()

    def listdir(self, path: str) -> list[str]:
        """List captured or SDK-owned children plus explicit planned effects.

        Returns:
            The sorted child names.

        """
        resolved = self._resolved(path)
        names = set(self._observed_children.get(resolved, ()))
        if not self._captured_source(resolved):
            names.update(
                child.name
                for child in (resolved.iterdir() if resolved.is_dir() else ())
            )
        names.update(self._planned_children.get(resolved, ()))
        visible: set[str] = set()
        for name in names:
            child = resolved / name
            if child in self._hidden:
                continue
            state = self._states.get(child)
            if (
                state is not None
                and state.content is None
                and child not in self._files
                and child not in self._directories
                and child not in self._observed_directories
            ):
                continue
            visible.add(name)
        return sorted(visible)

    def read(self, path: str) -> bytes:
        """Read planned bytes, else the first authenticated physical capture.

        Returns:
            The file bytes.

        Raises:
            FileNotFoundError: The path is hidden by a planned deletion.

        """
        resolved = self._resolved(path)
        if resolved in self._files:
            return self._files[resolved]
        if resolved in self._hidden:
            raise FileNotFoundError(path)
        content = self.source_state(resolved).content
        if content is None:
            raise FileNotFoundError(path)
        return content

    def source_state(
        self, path: Path, *, required: bool = True
    ) -> p.Cli.AtomicFileState:
        """Retain the physical witness shared by source reads and publication.

        Returns:
            The first observed physical state, including declared plan inputs.

        Raises:
            FileNotFoundError: A required source was absent in this view.
            ValueError: An unobserved source is requested or appeared on disk.

        """
        resolved = self._resolved(str(path))
        if resolved not in self._states:
            if required and self._captured_source(resolved):
                message = f"source is outside the captured observation: {resolved}"
                raise ValueError(message)
            state = u.Cli.atomic_read_binary_file_state(
                resolved, required=required
            ).unwrap()
            if self._captured_source(resolved) and state.content is not None:
                message = (
                    f"uncaptured source appeared in the source scope: {resolved}"
                )
                raise ValueError(message)
            self.observe(state)
        observed = self._states[resolved]
        if required and observed.content is None:
            raise FileNotFoundError(path)
        return observed

    def children(self, path: str) -> tuple[Path, ...]:
        """Return the direct child paths of a directory.

        Returns:
            The child paths in lexical order.

        """
        return tuple(Path(path) / name for name in self.listdir(path))

    @staticmethod
    def walk(
        reader: p.Infra.SourceReader, path: Path, project_root: Path,
        files_view: FlextInfraSourceOverlay | None,
    ) -> Generator[tuple[Path, list[str], list[str]]]:
        """Walk effective source paths and preserve lexical aliases for admission."""
        lookup_anchor = path not in {
            path / root for root in config.Infra.source_scan.roots
        } and (
            path == project_root
            or reader.source_query(path / c.PYPROJECT_FILENAME, "isfile")
        )
        source_names = frozenset(
            Path(root).parts[0]
            for root in config.Infra.source_scan.roots
            if Path(root).parts
        )
        source_traversal = files_view is not None and (
            files_view.source_member(path)
        )
        pending = [path]
        while pending:
            directory = pending.pop()
            directories: list[str] = []
            files: list[str] = []
            for child in reader.source_children(directory):
                if (
                    files_view is not None
                    and source_traversal
                    and not files_view.source_member(child)
                ):
                    continue
                if files_view is not None and (
                    files_view.captured_directory(str(child))
                ):
                    directories.append(child.name)
                elif child.is_symlink():
                    if (
                        child.suffix in c.Infra.PYTHON_SOURCE_SUFFIXES
                        or (
                            directory == path
                            and lookup_anchor
                            and child.name not in source_names
                        )
                        or reader.source_query(child, "isfile")
                    ):
                        files.append(child.name)
                    else:
                        directories.append(child.name)
                elif reader.source_query(child, "isdir"):
                    directories.append(child.name)
                else:
                    files.append(child.name)
            yield directory, directories, files
            pending.extend(directory / name for name in reversed(directories))



__all__ = ["FlextInfraSourceOverlay"]
