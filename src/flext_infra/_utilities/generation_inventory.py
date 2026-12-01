"""Authenticated, stdlib-AST source inventory for declaration projection.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
import hashlib
import sys
from collections.abc import Generator, Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from types import MappingProxyType
from typing import Literal

from flext_infra import c, p, r
from flext_infra._utilities.project_discovery import FlextInfraUtilitiesProjectDiscovery
from flext_infra._utilities.source_overlay import FlextInfraSourceOverlay


@dataclass(frozen=True)
class FlextInfraGenerationSource:
    """One effective source, its physical witness and its invocation-local AST."""

    path: Path
    member: Path
    state: p.Cli.AtomicFileState
    digest: str
    text: str
    tree: ast.Module
    module_name: str


@dataclass(frozen=True)
class FlextInfraGenerationInventory:
    """One candidate's local declarations and elected read-only suppliers."""

    root: Path
    members: tuple[Path, ...]
    sources: Mapping[Path, FlextInfraGenerationSource]
    _files: FlextInfraSourceOverlay
    _supplier_roots: tuple[Path, ...]
    _modules: dict[tuple[Path, str], FlextInfraGenerationSource | None] = field(
        default_factory=dict
    )
    _suppliers: dict[Path, FlextInfraGenerationSource] = field(default_factory=dict)

    @property
    def inputs(self) -> tuple[p.Cli.AtomicFileState, ...]:
        """Return original physical observations, including planned deletions."""
        return self._files.inputs

    def source_state(self, path: Path, *, required: bool = True) -> p.Cli.AtomicFileState:
        """Return the original publisher witness, irrespective of effective bytes."""
        return self._files.source_state(path, required=required)

    def source_query(
        self, path: Path, predicate: Literal["exists", "isfile", "isdir"]
    ) -> bool:
        """Query membership in this overlaid candidate."""
        location = str(path)
        directory = self._files.isdir(location)
        if not directory and predicate != "isdir":
            self.source_state(path, required=False)
        if predicate == "isdir":
            return directory
        if predicate == "exists" and directory:
            return True
        return self._files.isfile(location)

    def source_children(self, path: Path) -> tuple[Path, ...]:
        """List direct children in the effective candidate."""
        return self._files.children(str(path))

    def source_bytes(self, path: Path) -> bytes:
        """Read the candidate's effective bytes."""
        return self._files.read(str(path))

    def source_text(self, path: Path) -> str:
        """Read effective source text under the configured encoding."""
        source = self.sources.get(path) or self._suppliers.get(path)
        return source.text if source else self.source_bytes(path).decode(c.DEFAULT_ENCODING)

    def source_trees(self, root: Path) -> Generator[ast.Module]:
        """Yield the already parsed local declarations within the selected root."""
        for source in self.sources.values():
            if source.path.suffix == c.Infra.EXT_PYTHON and source.path.is_relative_to(root):
                yield source.tree

    def source_walk(self, path: Path) -> Generator[tuple[Path, list[str], list[str]]]:
        """Walk effective workspace paths with the shared source admission rules."""
        yield from self._files.walk(self, path, self.root, self._files)

    def module_source(
        self, name: str, *, member: Path
    ) -> FlextInfraGenerationSource | None:
        """Resolve a declaration in this member's import scope without executing it."""
        if member not in self.members:
            msg = f"generation import scope is outside the elected members: {member}"
            raise ValueError(msg)
        parts = name.split(".")
        if not all(part.isidentifier() for part in parts):
            msg = f"invalid generation module name: {name}"
            raise ValueError(msg)
        key = (member, name)
        if key not in self._modules:
            roots = (
                member / c.Infra.DEFAULT_SRC_DIR,
                member,
                *(other / c.Infra.DEFAULT_SRC_DIR for other in self.members if other != member),
                *self._supplier_roots,
            )
            self._modules[key] = self._resolve_module(name, parts, roots)
        return self._modules[key]

    def _resolve_module(
        self, name: str, parts: list[str], roots: tuple[Path, ...]
    ) -> FlextInfraGenerationSource | None:
        for index, part in enumerate(parts):
            namespaces: list[Path] = []
            for root in roots:
                directory = root / part
                package = directory / c.Infra.INIT_PY
                module = directory.with_suffix(c.Infra.EXT_PYTHON)
                selected = next((path for path in (package, module) if self._python_source_exists(path)), None)
                if selected is not None:
                    if index == len(parts) - 1:
                        if selected in self.sources:
                            return self.sources[selected]
                        if selected not in self._suppliers:
                            supplier_root = next(root for root in self._supplier_roots if selected.is_relative_to(root))
                            self._suppliers[selected] = self._parse(selected, supplier_root, name)
                        return self._suppliers[selected]
                    if selected == module:
                        return None
                    roots = (directory,)
                    break
                if self.source_query(directory, "isdir"):
                    namespaces.append(directory)
            else:
                roots = tuple(namespaces)
        return None

    def _python_source_exists(self, path: Path) -> bool:
        if path in self.sources:
            return True
        exists = self.source_query(path, "isfile")
        return exists and not self._files.source_owned(path) and any(path.is_relative_to(root) for root in self._supplier_roots)

    def package_sources(self, package: str, *, member: Path) -> tuple[FlextInfraGenerationSource, ...]:
        """Return this member's source declarations in the package and its descendants."""
        return tuple(source for source in self.sources.values() if source.member == member and (
            source.module_name == package or source.module_name.startswith(package + ".")
        ))

    def _parse(self, path: Path, member: Path, name: str) -> FlextInfraGenerationSource:
        state = self.source_state(path, required=False)
        content = self.source_bytes(path)
        text = content.decode(c.DEFAULT_ENCODING)
        return FlextInfraGenerationSource(path, member, state, hashlib.sha256(content).hexdigest(), text,
                                         ast.parse(text, filename=str(path)), name)


class FlextInfraUtilitiesGenerationInventory:
    """Build declaration indexes from a single authenticated source view."""

    @staticmethod
    def generation_inventory(
        root: Path, members: Iterable[Path] = (), *,
        declared_files: tuple[p.Infra.CodegenFilePlan, ...] = (),
        supplier_roots: tuple[Path, ...] | None = None,
    ) -> p.Result[FlextInfraGenerationInventory]:
        """Capture elected declarations and parse the effective bytes once per candidate."""
        result = r[FlextInfraGenerationInventory]
        root = root.resolve()
        if supplier_roots is None:
            supplier_roots = tuple(dict.fromkeys(
                path for entry in sys.path if (path := Path(entry).resolve()).is_dir()
            ))
        else:
            supplier_roots = tuple(dict.fromkeys(path.resolve() for path in supplier_roots))
        elected = tuple(dict.fromkeys(item.resolve() for item in (root, *members)))
        if any(not member.is_relative_to(root) for member in elected):
            return result.fail("generation inventory member escapes root")
        sources: dict[Path, FlextInfraGenerationSource] = {}
        try:
            files = FlextInfraSourceOverlay(
                declared_files,
                source_roots=(*elected, *(member / c.Infra.DEFAULT_SRC_DIR for member in elected)),
                dependency_roots=supplier_roots,
            )
            for plan in declared_files:
                if not plan.path.is_relative_to(root):
                    return result.fail(f"generation candidate path escapes root: {plan.path}")
                for observation in plan.inputs:
                    files.observe(observation)
            inventory = FlextInfraGenerationInventory(root, elected, MappingProxyType(sources), files, supplier_roots)
            for member in elected:
                if not member.is_dir():
                    return result.fail(f"generation inventory member is absent: {member}")
                nested = frozenset(str(other.relative_to(member)) for other in elected if other != member and other.is_relative_to(member))
                paths = set(FlextInfraUtilitiesProjectDiscovery.discover_python_files(member, workspace_excluded_top_dirs=nested))
                paths.update(plan.path for plan in declared_files if plan.project == member and plan.path.suffix in c.Infra.PYTHON_SOURCE_SUFFIXES)
                for path in sorted(paths):
                    if path.suffix not in c.Infra.PYTHON_SOURCE_SUFFIXES or not files.isfile(str(path)):
                        continue
                    if not path.is_relative_to(member):
                        return result.fail(f"generation source escapes owning member: {path}")
                    if FlextInfraUtilitiesProjectDiscovery.is_generated_init_stub(path, source_project=inventory):
                        continue
                    name = FlextInfraUtilitiesProjectDiscovery.module_name_for_file(path, project_root=member, source_project=inventory)
                    try:
                        sources[path] = inventory._parse(path, member, name)
                    except (UnicodeDecodeError, SyntaxError) as error:
                        return result.fail(f"generation source cannot be parsed: {path}: {error}", exception=error)
        except (OSError, UnicodeError, SyntaxError, ValueError, RuntimeError) as error:
            return result.fail(str(error), exception=error)
        return result.ok(inventory)


__all__: list[str] = [
    "FlextInfraGenerationInventory",
    "FlextInfraGenerationSource",
    "FlextInfraUtilitiesGenerationInventory",
]
