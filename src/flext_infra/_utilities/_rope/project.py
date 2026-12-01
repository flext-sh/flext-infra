"""Rope project over the live tree with planned sources overlaid in memory.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import csv
import sys
from collections.abc import Generator, Mapping, Sequence
from contextlib import contextmanager
from functools import lru_cache
from importlib import metadata
from importlib.machinery import EXTENSION_SUFFIXES
from os import PathLike
from os.path import realpath
from pathlib import Path
from threading import RLock
from typing import Literal, Self, cast, override

from flext_cli import u
from rope.base.exceptions import ResourceNotFoundError
from rope.base.project import NoProject, Project
from rope.base.resourceobserver import ChangeIndicator
from rope.base.resources import File, Folder

from flext_infra import c, config, m, p
from flext_infra._utilities.source_overlay import FlextInfraSourceOverlay
from flext_infra._utilities._rope import (
    FlextInfraRopeNativeProject,
    FlextInfraUtilitiesRopeRuntime,
)


class FlextInfraRopeProject(FlextInfraRopeNativeProject):
    """Native Rope project whose reads see planned sources before the disk."""

    _source_view_lock: RLock

    @override
    @contextmanager
    def frozen_layout(self) -> Generator[Self]:
        """Keep alias queries within this read-only pass's native source epoch.

        Yields:
            This project with its native layout and lexical index bound together.

        """
        with (
            super().frozen_layout(),
            FlextInfraUtilitiesRopeRuntime.annotation_alias_context(),
        ):
            yield self

    OverlayFiles = FlextInfraSourceOverlay

    class OverlayChangeIndicator(ChangeIndicator):
        """Observe overlaid content instead of live filesystem metadata."""

        def __init__(self, files: FlextInfraRopeProject.OverlayFiles) -> None:
            self._files = files

        @override
        def get_indicator(
            self,
            resource: File | Folder,
        ) -> tuple[bool, bytes | tuple[Path, ...]]:
            """Return the overlaid bytes or membership of a resource.

            Returns:
                The file-kind flag and its bytes or directory membership.

            Raises:
                ResourceNotFoundError: The resource is absent from the view.

            """
            path = resource.real_path
            if self._files.isfile(path):
                return True, self._files.read(path)
            if self._files.isdir(path):
                return False, self._files.children(path)
            msg = f"Resource <{resource.path}> is absent from the overlaid view"
            raise ResourceNotFoundError(msg)

    def source_state(
        self, path: Path, *, required: bool = True
    ) -> p.Cli.AtomicFileState:
        """Observe the source view's physical publication witness.

        Returns:
            The captured physical state for an overlay, or the live project state.

        """
        files = self.fscommands
        if isinstance(files, self.OverlayFiles):
            return files.source_state(path, required=required)
        return u.Cli.atomic_read_binary_file_state(path, required=required).unwrap()

    def rescan_sources(self) -> None:
        """Begin a new physical source epoch for a first-read overlay view.

        Captures renew and the resolver epoch restarts as for a source-view
        transition; Rope's own validation then reports the changed resources.
        """
        files = self.fscommands
        if not isinstance(files, self.OverlayFiles):
            return
        files.rescan()
        FlextInfraUtilitiesRopeRuntime.invalidate_annotation_alias_indices()
        self._invalidate_source_finders()
        FlextInfraUtilitiesRopeRuntime.project_core(self).module_cache.forget_all_data()

    @property
    def source_plans(self) -> tuple[p.Infra.CodegenFilePlan, ...]:
        """Expose the current candidate without copying its original witnesses.

        Returns:
            The plans owned by the active source view.

        Raises:
            TypeError: The project does not own an authenticated overlay.

        """
        files = self.fscommands
        if not isinstance(files, self.OverlayFiles):
            msg = "source plans require an authenticated source overlay"
            raise TypeError(msg)
        return files.plans

    def source_owned(self, path: Path) -> bool:
        """Separate this project's own sources from its dependency lookup roots.

        A project reading the native tree elects the same owners from Rope's
        own folders: its root and source folders own, its Python-path
        folders are dependency lookup roots.

        Returns:
            Whether an elected source root, not a Python-path dependency
            root, owns the physical path.

        """
        files = self.fscommands
        if not isinstance(files, self.OverlayFiles):
            files = self.OverlayFiles(
                (),
                source_roots=(
                    Path(self.root.real_path),
                    *(Path(folder.real_path) for folder in self.get_source_folders()),
                ),
                dependency_roots=tuple(
                    Path(folder.real_path) for folder in self.get_python_path_folders()
                ),
            )
        return files.source_owned(path)

    @contextmanager
    def source_view(
        self,
        *,
        declared_files: tuple[p.Infra.CodegenFilePlan, ...] | None = (),
        additional_source_folders: tuple[str, ...] | None = (),
        analysis_files: Mapping[Path, str] | None = None,
    ) -> Generator[Self]:
        """Bind one candidate and restore the entry view without disk effects.

        Synchronous nested bindings retain their own entry view. Another thread
        cannot replace a candidate while its native objects are being consumed.
        Physical preimages stay unchanged across every logical view transition.
        ``None`` retains the entry plans or roots while acquiring the same
        barrier, so preparing a nested candidate cannot observe another thread.
        ``analysis_files`` binds read-only dependency sources that native
        resolution reads but publication never sees; ``None`` retains the
        entry analysis view.

        Yields:
            This same native project reading the bound candidate.

        Raises:
            TypeError: The project lacks its authenticated overlay.
            RuntimeError: Another thread owns the active source view.

        """
        files = self.fscommands
        if not isinstance(files, self.OverlayFiles):
            msg = "candidate binding requires an authenticated source overlay"
            raise TypeError(msg)
        if not self._source_view_lock.acquire(blocking=False):
            msg = "another thread owns this native source view"
            raise RuntimeError(msg)
        previous = files.plans
        previous_analysis = files.analysis
        folders = tuple(self._custom_source_folders)
        frozen = self._frozen_folders
        try:
            self._set_source_view(
                previous if declared_files is None else declared_files,
                tuple(folder.path for folder in folders)
                if additional_source_folders is None
                else additional_source_folders,
                previous_analysis
                if analysis_files is None
                else {
                    path: source.encode(c.DEFAULT_ENCODING)
                    for path, source in analysis_files.items()
                },
            )
            with FlextInfraUtilitiesRopeRuntime.annotation_alias_context():
                yield self
        finally:
            primary = sys.exception()
            try:
                self._set_source_view(
                    previous,
                    tuple(folder.path for folder in folders),
                    previous_analysis,
                )
                self._custom_source_folders = list(folders)
                self._frozen_folders = frozen
            except BaseException as restore_failure:
                if primary is None or (
                    isinstance(primary, SystemExit)
                    and (primary.code is None or primary.code == 0)
                ):
                    raise
                primary.add_note(
                    f"candidate source restoration failed: {restore_failure!r}"
                )
            finally:
                self._source_view_lock.release()

    def _set_source_view(
        self,
        plans: tuple[p.Infra.CodegenFilePlan, ...],
        folders: tuple[str, ...],
        analysis: Mapping[Path, bytes] | None,
    ) -> None:
        """Evolve source deltas before notifying native resource observers.

        Raises:
            TypeError: The project has no authenticated source overlay.
            ValueError: The project has no declared source election.

        """
        files = self.fscommands
        if not isinstance(files, self.OverlayFiles):
            msg = "candidate transition requires an authenticated source overlay"
            raise TypeError(msg)
        election = self._source_election
        if election is None:
            msg = "candidate transition requires its declared source election"
            raise ValueError(msg)
        root = Path(self.root.real_path)
        self._validate_source_folders(root, folders, plans)
        previous_directories = files.directory_membership
        changed = files.replace(plans, analysis)
        selected = tuple(sorted({*election.source_folders, *folders}))
        files.select_source_roots((root, *(root / folder for folder in selected)))
        changed_folders = selected != tuple(
            folder.path for folder in self._custom_source_folders
        )
        self._custom_source_folders = [self.get_folder(path) for path in selected]
        if self._frozen_folders is not None:
            python_paths = self._frozen_folders[1]
            self._frozen_folders = None
            self._frozen_folders = (self.get_source_folders(), python_paths)
        changed_epoch = changed_folders or any(
            before != after for _, before, after in changed
        )
        if changed_epoch:
            FlextInfraUtilitiesRopeRuntime.invalidate_annotation_alias_indices()
        self._notify_source_changes(changed, previous_directories)
        if changed_epoch:
            self._invalidate_source_finders()
            # Roots and membership change this project's resolver epoch even
            # when no cached resource changed. Native imported-module and MRO
            # conclusions belong to that epoch; retaining their ASTs is safe,
            # retaining those conclusions is not. Relative lookups need this
            # too, although they are absent from the absolute finder memo.
            FlextInfraUtilitiesRopeRuntime.project_core(
                self
            ).module_cache.forget_all_data()

    def _source_resource(self, path: Path, *, folder: bool) -> File | Folder:
        """Elect local or external resources through this overlay's owners.

        Returns:
            The native resource, including absent candidate resources.

        Raises:
            TypeError: The external resolver lost its authenticated owner.

        """
        root = Path(self.root.real_path)
        if path.is_relative_to(root):
            relative = "" if path == root else path.relative_to(root).as_posix()
            resource = self.get_folder(relative) if folder else self.get_file(relative)
        else:
            external = self.external_project
            if not isinstance(external, NoProject):
                msg = "candidate resource has no authenticated external resolver"
                raise TypeError(msg)
            resolver = cast("p.Infra.RopeExternalResourceOwner", external)
            resource = (
                resolver.get_folder(str(path))
                if folder
                else resolver.get_file(str(path))
            )
        if not isinstance(resource, File | Folder):
            msg = "candidate resolver returned a non-resource"
            raise TypeError(msg)
        return resource

    def _notify_source_changes(
        self,
        changed: tuple[tuple[Path, bool, bool], ...],
        previous_directories: frozenset[Path],
    ) -> None:
        """Report candidate membership and content changes through native APIs.

        Raises:
            TypeError: The overlaid view lacks an authenticated source overlay,
                or a resolver returned a non-resource.

        """
        files = self.fscommands
        if not isinstance(files, self.OverlayFiles):
            msg = "candidate notifications require an authenticated source overlay"
            raise TypeError(msg)
        current_directories = files.directory_membership
        removed = {
            path
            for path in previous_directories - current_directories
            if not path.is_dir()
        }
        removed_roots = tuple(
            sorted(path for path in removed if path.parent not in removed)
        )
        created = sorted(
            (
                path
                for path in current_directories - previous_directories
                if not path.is_dir()
            ),
            key=lambda path: len(path.parts),
        )
        for observer in self.observers:
            for path in removed_roots:
                observer.resource_removed(self._source_resource(path, folder=True))
            for path in created:
                observer.resource_created(self._source_resource(path, folder=True))
            for path, before, after in changed:
                if any(path.is_relative_to(parent) for parent in removed_roots):
                    continue
                resource = self._source_resource(path, folder=False)
                if not after:
                    observer.resource_removed(resource)
                elif not before:
                    observer.resource_created(resource)
                else:
                    observer.resource_changed(resource)

    def _invalidate_source_finders(self) -> None:
        """Discard cached elections so the next native lookup uses the current view."""
        if self._frozen_modules is not None:
            self._frozen_modules.clear()

    def source_query(
        self, path: Path, predicate: Literal["exists", "isfile", "isdir"]
    ) -> bool:
        """Query the overlaid view.

        Returns:
            Whether the predicate holds for the path.

        """
        files = self.fscommands
        return {
            "exists": files.exists,
            "isfile": files.isfile,
            "isdir": files.isdir,
        }[predicate](str(path))

    def source_children(self, path: Path) -> tuple[Path, ...]:
        """Enumerate the direct children of a directory in the overlaid view.

        Returns:
            The child paths in lexical order.

        """
        files = self.fscommands
        return tuple(path / name for name in files.listdir(str(path)))

    def source_text(self, path: Path) -> str:
        """Read decoded source text from the overlaid view.

        Returns:
            The decoded text.

        """
        return self.source_bytes(path).decode(c.DEFAULT_ENCODING)

    def source_bytes(self, path: Path) -> bytes:
        """Read source bytes from the overlaid view.

        Returns:
            The source bytes.

        """
        files = self.fscommands
        return files.read(str(path))

    def source_walk(self, path: Path) -> Generator[tuple[Path, list[str], list[str]]]:
        """Walk the overlaid view top-down, keeping aliases as candidates.

        File aliases, Python-named aliases and unrelated top-level aliases
        of a project lookup anchor stay files. Other aliases remain
        directory candidates.

        Yields:
            ``(directory, directories, files)`` tuples in traversal order.

        """
        lookup_anchor = path not in {
            path / root for root in config.Infra.source_scan.roots
        } and (
            path == Path(self.root.real_path)
            or self.source_query(path / c.PYPROJECT_FILENAME, "isfile")
        )
        source_names = frozenset(
            Path(root).parts[0]
            for root in config.Infra.source_scan.roots
            if Path(root).parts
        )
        files_view = self.fscommands
        source_traversal = isinstance(files_view, self.OverlayFiles) and (
            files_view.source_member(path)
        )
        pending = [path]
        while pending:
            directory = pending.pop()
            directories: list[str] = []
            files: list[str] = []
            for child in self.source_children(directory):
                if (
                    isinstance(files_view, self.OverlayFiles)
                    and source_traversal
                    and not files_view.source_member(child)
                ):
                    continue
                if isinstance(files_view, self.OverlayFiles) and (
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
                        or self.source_query(child, "isfile")
                    ):
                        files.append(child.name)
                    else:
                        directories.append(child.name)
                elif self.source_query(child, "isdir"):
                    directories.append(child.name)
                else:
                    files.append(child.name)
            yield directory, directories, files
            pending.extend(directory / name for name in reversed(directories))

    _source_election: p.Infra.RopeProjectElection | None = None

    @staticmethod
    @lru_cache(maxsize=c.Infra.CONTENT_CACHE_MAXSIZE)
    def _distribution_extension_modules(
        state: tuple[tuple[str, int], ...],
    ) -> tuple[str, ...]:
        """Derive the compiled modules the installed distributions declare.

        Rope sees a compiled module only through its ``extension_modules``
        preference. Each distribution on the Python path declares its files
        in its own metadata; a file carrying an interpreter extension suffix
        is a compiled module, named by its folder-relative dotted path. The
        key is each folder with its modification time, so an install or
        removal is a new key, never a stale election.

        Returns:
            The dotted compiled-module names in deterministic order.

        """
        suffixes = sorted(EXTENSION_SUFFIXES, key=len, reverse=True)
        names: set[str] = set()
        for distribution in metadata.distributions(
            path=[folder for folder, _ in state]
        ):
            record = distribution.read_text("RECORD")
            if record is not None and not any(suffix in record for suffix in suffixes):
                continue
            declared = (
                (row[0] for row in csv.reader(record.splitlines()))
                if record is not None
                else (file.as_posix() for file in distribution.files or ())
            )
            for spelled in declared:
                suffix = next(
                    (item for item in suffixes if spelled.endswith(item)), None
                )
                if suffix is None:
                    continue
                parts = spelled.removesuffix(suffix).split("/")
                if all(part.isidentifier() for part in parts) and (
                    distribution.locate_file(spelled).exists()
                ):
                    names.add(".".join(parts))
        return tuple(sorted(names))

    def __init__(
        self,
        projectroot: str | PathLike[str],
        fscommands: p.Infra.RopeProjectFiles | None = None,
        external_project: p.Infra.RopeResourceOwner | None = None,
        **prefs: bool | Sequence[str],
    ) -> None:
        """Initialize the native project over its filesystem view.

        Args:
            projectroot: The root directory of the existing project.
            fscommands: The filesystem view, or ``None`` for the live tree.
            external_project: Resource owner for external Python modules.
            prefs: Native project preferences.

        Raises:
            ValueError: The root is absent or the constructor changed its view.
            TypeError: The ``python_path`` preference is not a folder sequence.

        """
        root = (
            fscommands.realpath(str(projectroot))
            if fscommands is not None
            else realpath(projectroot)
        )
        directory_exists = (
            fscommands.isdir(root) if fscommands is not None else Path(root).is_dir()
        )
        if not directory_exists:
            message = f"Rope project root must already be a directory: {root}"
            raise ValueError(message)
        if "extension_modules" not in prefs:
            python_path = prefs.get("python_path", ())
            if isinstance(python_path, bool):
                message = "Rope python_path preference must be a folder sequence"
                raise TypeError(message)
            # Rope's own lookup order: preference folders, then ``sys.path``.
            folders = tuple(
                folder
                for entry in (*python_path, *sys.path)
                if (folder := Path(entry).resolve()).is_dir()
            )
            prefs["extension_modules"] = tuple(
                sorted({
                    *(
                        name
                        for name in tuple(sys.modules)
                        if name.partition(".")[0] in sys.stdlib_module_names
                        and (module := sys.modules.get(name)) is not None
                        and module.__spec__ is not None
                        and module.__spec__.origin in {"built-in", "frozen"}
                    ),
                    *FlextInfraRopeProject._distribution_extension_modules(
                        tuple(
                            dict.fromkeys(
                                (str(folder), folder.stat().st_mtime_ns)
                                for folder in folders
                            )
                        )
                    ),
                })
            )
        initializer: p.Infra.RopeProjectInitializer = Project.__dict__["__init__"]
        # FLEXT supplies every preference; the checkout's pyproject is planned
        # data under repair, never a Rope configuration source.
        initializer(
            self,
            root,
            fscommands=fscommands,
            # FLEXT keeps no Rope state: Rope's documented ``None`` folder
            # disables every data file, so no repository root receives one.
            ropefolder=None,
            external_project=external_project,
            config_files=False,
            **prefs,
        )
        if self.root.real_path != root or (
            fscommands is not None and self.fscommands is not fscommands
        ):
            message = f"Rope constructor changed its filesystem view: {root}"
            raise ValueError(message)

    @classmethod
    def from_atomic_reads(
        cls,
        live: p.Infra.RopeProject,
        *,
        election: p.Infra.RopeProjectElection,
        declared_files: tuple[p.Infra.CodegenFilePlan, ...] = (),
        observations: tuple[p.Cli.AtomicFileState, ...] | None = None,
        additional_source_folders: tuple[str, ...] = (),
    ) -> Self:
        """Bind authenticated reads to an overlaid view of ``live``'s tree.

        ``additional_source_folders`` elect live or virtual import roots inside
        the project. Live roots retain their native directory identity; a
        virtual root must hold declared planned content.
        ``observations`` retain read authority independently of publication
        policy; observing a stub does not declare a stub file effect.
        Every call opens a distinct project, so two snapshots of one ``live``
        project are independent views and closing one never closes ``live``.
        A ``live`` project initialized over this class's overlay lends the
        snapshot its captured physical witnesses, so preference election and
        candidate reads share their first reads; a ``live`` project reading
        the native tree contributes only its root and election.

        Returns:
            A new overlaid project reading the bound candidate; the caller owns
            closing it.

        """
        root = Path(live.root.real_path)
        cls._validate_source_folders(root, additional_source_folders, declared_files)
        files = (
            live.fscommands.derive()
            if isinstance(live.fscommands, cls.OverlayFiles)
            else cls.OverlayFiles(
                (),
                source_roots=(
                    root,
                    *(root / folder for folder in election.source_folders),
                    *(root / folder for folder in additional_source_folders),
                ),
                dependency_roots=tuple(
                    Path(folder) for folder in election.python_path_folders
                ),
            )
        )
        snapshot = cls(
            root,
            fscommands=files,
            save_objectdb=False,
            save_history=False,
            ignored_resources=list(election.ignored_resources),
            extension_modules=list(election.extension_modules),
            source_folders=list(election.source_folders),
        )
        return snapshot.bind_atomic_reads(
            election=election,
            declared_files=declared_files,
            observations=observations,
            additional_source_folders=additional_source_folders,
        )

    def bind_atomic_reads(
        self,
        *,
        election: p.Infra.RopeProjectElection,
        declared_files: tuple[p.Infra.CodegenFilePlan, ...] = (),
        observations: tuple[p.Cli.AtomicFileState, ...] | None = None,
        additional_source_folders: tuple[str, ...] = (),
    ) -> Self:
        """Bind authenticated reads to this overlaid native analysis project.

        Returns:
            This project, core and observers reading the bound candidate.

        Raises:
            TypeError: Native initialization did not retain its source owner.

        """
        files = self.fscommands
        if not isinstance(files, self.OverlayFiles):
            message = "atomic source binding requires its original overlaid project"
            raise TypeError(message)
        root = Path(self.root.real_path)
        self._validate_source_folders(root, additional_source_folders, declared_files)
        files.bind_reads(
            observations=observations,
            dependency_roots=tuple(election.python_path_folders),
        )
        selected = m.Infra.RopeProjectElection(
            preferred_import_style=election.preferred_import_style,
            source_folders=tuple(
                sorted({*election.source_folders, *additional_source_folders})
            ),
            ignored_resources=tuple(election.ignored_resources),
            extension_modules=tuple(election.extension_modules),
            python_path_folders=tuple(election.python_path_folders),
        )
        external = NoProject(fscommands=files)
        external.prefs.extension_modules = list(selected.extension_modules)
        self.external_project = external
        self._snapshot_python_path_folders = [
            self._native_folder(external.get_folder(path))
            for path in selected.python_path_folders
        ]
        preferences = self.get_prefs()
        preferences.imports.preferred_import_style = selected.preferred_import_style
        preferences.set("ignored_resources", value=list(selected.ignored_resources))
        preferences.set("extension_modules", value=list(selected.extension_modules))
        preferences.set("source_folders", value=list(selected.source_folders))
        self._source_election = selected
        self._set_source_view(declared_files, (), None)
        return self

    @staticmethod
    def _validate_source_folders(
        root: Path,
        folders: tuple[str, ...],
        plans: tuple[p.Infra.CodegenFilePlan, ...],
    ) -> None:
        """Reject roots without physical or proposed source membership.

        Raises:
            ValueError: A source root escapes the project or has no candidate file.

        """
        for entry in folders:
            relative = Path(entry)
            folder = "" if relative.as_posix() == "." else relative.as_posix()
            candidate = root / relative
            if (
                folder != (relative.as_posix() if relative.parts else "")
                or relative.is_absolute()
                or ".." in relative.parts
                or (
                    not candidate.is_dir()
                    and not any(
                        plan.desired_content is not None
                        and plan.path.is_relative_to(candidate)
                        for plan in plans
                    )
                )
            ):
                msg = f"Rope virtual source root lacks a planned file: {folder}"
                raise ValueError(msg)

    @override
    def _init_other_parts(self) -> None:
        """Initialize the native core and its overlaid resource observations."""
        super()._init_other_parts()
        self._source_view_lock = RLock()
        if isinstance(self.fscommands, self.OverlayFiles):
            core = FlextInfraUtilitiesRopeRuntime.project_core(self)
            core.observer.timekeeper = self.OverlayChangeIndicator(self.fscommands)


__all__: list[str] = ["FlextInfraRopeProject"]
