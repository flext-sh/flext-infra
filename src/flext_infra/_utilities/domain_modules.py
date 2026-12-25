"""Canonical domain layout of prefixed modules (ADR-014 §1).

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from functools import partial
from itertools import groupby, takewhile
from keyword import iskeyword
from pathlib import Path
from typing import NamedTuple

from rope.base import ast

from flext_infra import c, config, p
from flext_infra._utilities import (
    FlextInfraUtilitiesCodegenNamespace,
    FlextInfraUtilitiesDiscovery,
    FlextInfraUtilitiesGit,
    FlextInfraUtilitiesProjectDiscovery,
)
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeAnalysis,
    FlextInfraUtilitiesRopeCorePyModule,
    FlextInfraUtilitiesRopeRuntimeModules,
    FlextInfraUtilitiesRopeRuntimeRefactors,
    FlextInfraUtilitiesRopeRuntimeTypes,
)


class FlextInfraUtilitiesDomainModules:
    """Elect the private domain of every module that spells its domain in its name.

    ``<domain>_<part>.py`` belongs in ``_<domain>/<part>.py`` behind the facade
    ``<domain>.py``. The layout is one verdict over the module paths and what
    their sources fix, so the detector and the repair read the same answer.
    """

    class DomainModuleSources(NamedTuple):
        """The modules of one project, with the places their sources fix.

        ``contracts`` pairs each generated contract with its model, whose place
        it follows. ``anchored`` names what makes a module unmovable.
        """

        paths: tuple[Path, ...]
        contracts: tuple[tuple[Path, Path], ...] = ()
        anchored: tuple[tuple[Path, str], ...] = ()

    @classmethod
    def domain_module_sources(
        cls, root: Path, *, source_project: p.Infra.RopeProject
    ) -> DomainModuleSources:
        """Read the modules whose place the domain layout decides.

        A generator owns the names of the tree it emits, so a declared
        generated tree is never renamed here.

        Returns:
            Absolute governed module paths outside the generated trees, with
            the contracts that follow a model and the modules that cannot move.

        """
        generated = frozenset(config.Infra.codegen.generated_sources)
        paths = tuple(
            root / target
            for target in FlextInfraUtilitiesProjectDiscovery.governed_scan_targets(
                root, source_project=source_project
            )
            if target.endswith(c.Infra.EXT_PYTHON)
            and generated.isdisjoint(Path(target).parts)
        )
        texts = {path: source_project.source_text(path) for path in paths}
        return cls.DomainModuleSources(
            paths,
            tuple(
                (path, model)
                for path, text in texts.items()
                if path.name != c.Infra.INIT_PY
                and text.startswith(c.Infra.AUTOGEN_MARKER)
                and (model := cls._contract_model(path)) in texts
            ),
            tuple(cls._anchored(source_project, root, texts)),
        )

    @staticmethod
    def _family_place(path: Path, *, source: str, target: str) -> Path | None:
        """Place a module of one facade family at the same path of another.

        Returns:
            The mirrored path, or None outside the source family.

        """
        families = FlextInfraUtilitiesCodegenNamespace.facade_families()
        before, after = families[source].directory, families[target].directory
        if before not in path.parts:
            return None
        index = path.parts.index(before)
        return Path(*path.parts[:index], after, *path.parts[index + 1 :])

    @classmethod
    def _contract_model(cls, path: Path) -> Path | None:
        """Name the model module whose contract a generated module holds.

        Returns:
            The model's path, or None outside the protocol family.

        """
        return cls._family_place(path, source="p", target="m")

    @classmethod
    def _anchored(
        cls, project: p.Infra.RopeProject, root: Path, texts: Mapping[Path, str]
    ) -> Iterator[tuple[Path, str]]:
        """Find the modules whose meaning a move would change.

        A module that computes from its own location changes with it. A family
        read as an object stops answering for a part that leaves it: the import
        repair names the class first (ADR-028 Decision 10). A private
        package that holds another file cannot move whole.

        Yields:
            The module, package or file with the reason it cannot move.

        """
        yield from cls._stranded(root, texts)
        location = {"__file__", "__package__", "__path__", "__spec__"}
        packages = {
            FlextInfraUtilitiesProjectDiscovery.module_name_for_file(
                path, project_root=root, source_project=project
            ): path.parent
            for path in texts
            if path.name == c.Infra.INIT_PY and path.parent.name.startswith("_")
        }
        # Only a module that spells one of the names can read it.
        watched = (*location, *{package.name for package in packages.values()})
        for path, text in texts.items():
            if not any(name in text for name in watched):
                continue
            module = cls._domain_source(project, path)
            for node in ast.walk(module.get_ast()):
                if isinstance(node, ast.Name) and node.id in location:
                    yield path, f"{path.name}:{node.lineno} reads {node.id}"
            for layout in module.get_source_binding_index().import_layouts():
                provider = FlextInfraUtilitiesRopeAnalysis.import_provider(
                    module, layout
                )
                for name, _alias, _span in layout.aliases:
                    package = packages.get(f"{provider}.{name}" if provider else name)
                    if package is not None:
                        line = text.count("\n", 0, layout.region[0]) + 1
                        place = f"{path.relative_to(root)}:{line}"
                        yield package, f"{place} reads {package.name} as an object"

    @classmethod
    def domain_module_moves(cls, sources: DomainModuleSources) -> Mapping[Path, Path]:
        """Map each misplaced module to its final canonical path.

        Returns:
            Source paths with their destinations, nested domains included.

        """
        return cls._domain_layout(sources)[0]

    @classmethod
    def domain_module_refusals(cls, sources: DomainModuleSources) -> Mapping[Path, str]:
        """Map each domain without one canonical layout to its reason.

        Returns:
            The facade path of every refused domain and what its owner must fix.

        """
        return cls._domain_layout(sources)[1]

    @staticmethod
    def _stranded(root: Path, texts: Mapping[Path, str]) -> Iterator[tuple[Path, str]]:
        """Find the files that a move leaves behind their private package.

        A move takes the governed Python modules alone, while their code may
        read data beside them.

        Yields:
            The file with the reason its package cannot move.

        """
        for path in FlextInfraUtilitiesGit.git_source_scope_paths(root) or ():
            place = path.relative_to(root)
            if (
                path not in texts
                and any(part.startswith("_") for part in place.parts[:-1])
                and path.is_file()
            ):
                yield path, f"{place} is no governed Python source"

    @classmethod
    def domain_module_mentions(
        cls, project: p.Infra.RopeProject, root: Path, moves: Mapping[Path, Path]
    ) -> Mapping[Path, str]:
        """Respell every moved module that a file of the project names as text.

        A docstring, ``import_module``, a setting and a guide spell the module
        by its dotted name or its path, which no import rewrite reaches.

        Returns:
            Each file that named a moved module, with the final names.

        """
        names: dict[str, str] = {}
        for source, target in moves.items():
            old, new = (
                FlextInfraUtilitiesProjectDiscovery.module_name_for_file(
                    path, project_root=root
                )
                for path in (source, target)
            )
            names |= {
                old: new,
                f"{old.replace('.', '/')}{c.Infra.EXT_PYTHON}": (
                    f"{new.replace('.', '/')}{c.Infra.EXT_PYTHON}"
                ),
                source.relative_to(root).as_posix(): (
                    target.relative_to(root).as_posix()
                ),
            }
        if not names:
            return {}
        # After another path or name, the text may belong to another project.
        pattern = re.compile(cls._mentioned(names))
        return {
            path: text
            for path, source, regions in cls._texts(project, root, names)
            if (
                text := cls._rewritten(
                    source, regions, pattern, lambda match: names[match[0]]
                )
            )
            != source
        }

    @classmethod
    def domain_module_publications(
        cls, project: p.Infra.RopeProject, root: Path, moves: Mapping[Path, Path]
    ) -> Mapping[tuple[str, str], str]:
        """Read, before the moves, which packages publish what the modules declare.

        A package publishes a module beside it too, under the module's own name.

        Returns:
            The package that holds each module at its final place, by the
            package and the name through which a text may read it now.

        """
        published: dict[tuple[str, str], str] = {}
        for source, target in moves.items():
            if source.name == c.Infra.INIT_PY:
                continue
            exports = FlextInfraUtilitiesRopeAnalysis.public_export_names_source(
                cls._domain_source(project, source)
            )
            package = FlextInfraUtilitiesProjectDiscovery.module_name_for_file(
                target, project_root=root
            ).rpartition(".")[0]
            parts = FlextInfraUtilitiesProjectDiscovery.module_name_for_file(
                source, project_root=root, source_project=project
            ).split(".")
            published[".".join(parts[:-1]), parts[-1]] = package
            for size in range(1, len(parts)):
                holder = ".".join(parts[:size])
                published |= {
                    (holder, name): package
                    for name in exports
                    if cls._publishes(project, holder, name)
                }
        return published

    @classmethod
    def domain_export_mentions(
        cls,
        project: p.Infra.RopeProject,
        root: Path,
        published: Mapping[tuple[str, str], str],
    ) -> tuple[Mapping[Path, str], tuple[tuple[Path, int, str], ...]]:
        """Respell every text that reads a moved class through its old package.

        ``package.Class``, ``package:Class`` and ``from package import Class``
        name a class that the package stops publishing. The package of its
        final module publishes it, unless the facade took the name over. A
        module that changed its own name has no such spelling and is refused.

        Returns:
            Each file with the final names; and the place of each text that no
            single package answers any more.

        """
        retired = {
            (holder, name): package if cls._publishes(project, package, name) else ""
            for (holder, name), package in published.items()
            if not cls._publishes(project, holder, name)
        }
        if not retired:
            return {}, ()
        spellings = frozenset(retired)
        holders = "|".join(
            sorted({re.escape(holder) for holder, _name in spellings}, reverse=True)
        )
        pattern = re.compile(
            cls._mentioned(
                holder + mark + name for holder, name in spellings for mark in ".:"
            )
            + rf"|\bfrom(?P<gap>[\s\\]+)(?P<holder>{holders})(?P<verb>[\s\\]+import\b)"
        )
        refused: list[tuple[Path, int, str]] = []

        def final(path: Path, match: re.Match[str]) -> str:
            """Name the final package of one spelling, or record its place.

            Returns:
                The spelling through the package that publishes the name now.

            """
            holder = match["holder"]
            if holder is None:
                holder, mark, name = re.split(r"([.:])(?=\w+$)", match[0])
                names: tuple[str, ...] = (name,)
                before, after = "", mark + name
            else:
                names = cls._quoted_import_names(match.string[match.end() :])
                before, after = f"from{match['gap']}", match["verb"]
            stated = [name for name in names if (holder, name) in retired]
            if not stated:
                return match[0]
            # A word that no package publishes is prose after the statement.
            packages = {
                retired.get((holder, name), "")
                for name in names
                if name in stated or cls._publishes(project, holder, name)
            }
            package = packages.pop()
            if package and not packages:
                return before + package + after
            refused.append((
                path,
                match.string.count("\n", 0, match.start()) + 1,
                f"names {stated[0]} through {holder}, which stops publishing it",
            ))
            return match[0]

        texts = {
            path: text
            for path, source, regions in cls._texts(
                project, root, {name for _holder, name in spellings}
            )
            if (text := cls._rewritten(source, regions, pattern, partial(final, path)))
            != source
        }
        return texts, tuple(sorted(refused))

    @staticmethod
    def _quoted_import_names(text: str) -> tuple[str, ...]:
        """Read the names of an import statement that a text spells.

        The text may hold the statement as code, or escaped inside a literal: a
        comment and a continued line stand between two names in both forms.

        Returns:
            The imported names, up to the first word outside the statement.

        """
        lines = re.sub(
            r"(?<!\\)\\++n",
            "\n",
            re.sub(r"(?<!\\)\\++\r?\n|\\{3}n", " ", text),
        )
        body = re.sub(r"#[^\n]*", "", lines).lstrip(" \t")
        body = (
            body[1:].partition(")")[0]
            if body.startswith("(")
            else body.partition("\n")[0]
        )
        names: list[str] = []
        for part in body.split(","):
            item = re.match(r"\s*(\w+)(?:\s+as\s+\w+)?\s*", part)
            if item is None:
                break
            names.append(item[1])
            if item.end() != len(part):
                break
        return tuple(names)

    @staticmethod
    def _mentioned(names: Iterable[str]) -> str:
        """Match any of the names as a whole, never after another path or name.

        Returns:
            The pattern, the longest name first.

        """
        return (
            r"(?:(?<![\w./-])|(?<=(?<![\w./-])\./))(?:"
            + "|".join(map(re.escape, sorted(names, key=len, reverse=True)))
            + r")(?!\w)"
        )

    @staticmethod
    def _texts(
        project: p.Infra.RopeProject, root: Path, names: Iterable[str]
    ) -> Iterator[tuple[Path, str, tuple[tuple[int, int], ...]]]:
        """Read every file of the project that spells one of the names as text.

        Rope rewrites the code of a module, so only its literals and comments
        are text; any other file is text as a whole.

        Yields:
            Each file with its source and the regions that hold text.

        """
        spelled = tuple(name.encode(c.DEFAULT_ENCODING) for name in names)
        files = {Path(resource.real_path) for resource in project.get_python_files()}
        files |= {
            path
            for path in FlextInfraUtilitiesGit.git_source_scope_paths(root) or ()
            # Rope already lists the modules, moved ones at their planned place.
            if path.suffix != c.Infra.EXT_PYTHON and path.is_file()
        }
        for path in sorted(files):
            content = project.source_bytes(path)
            # Git calls a file with a NUL byte binary: it names no module.
            if b"\0" in content or not any(name in content for name in spelled):
                continue
            source = project.source_text(path)
            yield (
                path,
                source,
                tuple(
                    (first, last)
                    for first, last, _groups in (
                        FlextInfraUtilitiesRopeRuntimeRefactors.ignored_regions(source)
                    )
                )
                if path.suffix == c.Infra.EXT_PYTHON
                else ((0, len(source)),),
            )

    @staticmethod
    def _rewritten(
        source: str,
        regions: Sequence[tuple[int, int]],
        pattern: re.Pattern[str],
        replacement: Callable[[re.Match[str]], str],
    ) -> str:
        """Replace every match that lies in a text region of one source.

        Returns:
            The source, whose code stays as it was.

        """
        updated = source
        for match in reversed(tuple(pattern.finditer(source))):
            first, last = match.span()
            if any(start <= first and last <= end for start, end in regions):
                updated = updated[:first] + replacement(match) + updated[last:]
        return updated

    @staticmethod
    def _domain_source(
        project: p.Infra.RopeProject, path: Path
    ) -> p.Infra.RopeSourceModule:
        """Read one module through the bound source view.

        Returns:
            The native source module.

        """
        return FlextInfraUtilitiesRopeRuntimeTypes.require_source_module(
            project.get_pymodule(
                FlextInfraUtilitiesRopeRuntimeModules.file_resource_at(project, path)
            )
        )

    @staticmethod
    def _publishes(project: p.Infra.RopeProject, package: str, name: str) -> bool:
        """Whether a package of the bound source view publishes a name.

        Returns:
            True when the package exists and binds the name.

        """
        folder = project.find_module(package)
        return folder is not None and name in (
            FlextInfraUtilitiesRopeCorePyModule.resolve_pymodule(
                project, folder
            ).get_attributes()
        )

    @classmethod
    def _domain_layout(
        cls, sources: DomainModuleSources
    ) -> tuple[dict[Path, Path], dict[Path, str]]:
        """Place the generated contracts first, then every authored module.

        The generator writes a contract at the place of its model, so an
        authored module that wants the same place is the one refused.

        Returns:
            The complete moves and the refused domains.

        """
        held = {contract: contract for contract, _model in sources.contracts}
        settled, refusals = cls._settled(sources, held)
        for contract, model in sources.contracts:
            place = cls._family_place(settled[model], source="m", target="p")
            if place is not None and settled[model] != model:
                held[contract] = place
        settled, refusals = cls._settled(sources, held)
        return (
            {
                source: target
                for source, target in (settled | held).items()
                if source != target
            },
            refusals,
        )

    @classmethod
    def _settled(
        cls, sources: DomainModuleSources, held: Mapping[Path, Path]
    ) -> tuple[dict[Path, Path], dict[Path, str]]:
        """Settle nested domains before any module moves.

        Returns:
            The place of every authored module and the refused domains.

        """
        settled = {path: path for path in sources.paths if path not in held}
        refusals: dict[Path, str] = {}
        while moves := cls._domain_step(sources, settled, held, refusals):
            settled = {
                source: moves.get(target, target) for source, target in settled.items()
            }
            for target in moves.values():
                initializer = target.parent / c.Infra.INIT_PY
                settled.setdefault(initializer, initializer)
        return settled, refusals

    @classmethod
    def _domain_step(
        cls,
        sources: DomainModuleSources,
        settled: Mapping[Path, Path],
        held: Mapping[Path, Path],
        refusals: dict[Path, str],
    ) -> dict[Path, Path]:
        """Elect one level of domains over the current places.

        The private package of a moved module goes with it.

        Returns:
            The moves of this level; the refused domains join ``refusals``.

        """
        present = frozenset(settled.values())
        contracts = frozenset(held.values())
        anchored = {
            settled.get(path, path): reason for path, reason in sources.anchored
        }
        moves: dict[Path, Path] = {}
        modules: dict[Path, list[Path]] = {}
        for path in sorted(present):
            modules.setdefault(path.parent, []).append(path)
        for directory in sorted(modules):
            if directory / c.Infra.INIT_PY not in present:
                continue
            for domain, parts in cls._directory_domains(directory, modules):
                targets = {
                    source: domain / f"{part}{c.Infra.EXT_PYTHON}"
                    for source, part in parts
                }
                facade = domain.parent / (
                    domain.name.removeprefix("_") + c.Infra.EXT_PYTHON
                )
                reason = (
                    anchored.get(directory)
                    or cls._anchor(targets, anchored)
                    or (f"{facade.name} is a contract" if facade in contracts else "")
                    or cls._refusal(domain, targets, present | contracts)
                )
                if reason:
                    refusals[facade] = reason
                else:
                    moves.update(targets)
        packages = {
            source.parent / f"_{source.stem}": target.parent / f"_{target.stem}"
            for source, target in moves.items()
        }
        for path in present:
            place = moves.get(path, path)
            for package in packages.keys() & set(place.parents):
                moves[path] = packages[package] / place.relative_to(package)
        return moves

    @staticmethod
    def _anchor(sources: Iterable[Path], anchored: Mapping[Path, str]) -> str:
        """Find what pins a module or the private package that goes with it.

        Returns:
            The first reason, or an empty text when everything may move.

        """
        return next(
            (
                reason
                for source in sources
                for path, reason in anchored.items()
                if path == source
                or source.with_name(f"_{source.stem}") in {path, *path.parents}
            ),
            "",
        )

    @classmethod
    def _directory_domains(
        cls, directory: Path, modules: Mapping[Path, Sequence[Path]]
    ) -> tuple[tuple[Path, tuple[tuple[Path, str], ...]], ...]:
        """Group one package's modules by the domain their names repeat.

        Returns:
            Each private domain directory with its modules and part names.

        """
        stems = sorted(
            path.stem
            for path in modules[directory]
            if not path.name.startswith("_")
            and not FlextInfraUtilitiesDiscovery.pytest_test_module(path)
        )
        repeated = directory.name.removeprefix("_") + "_"
        owned = (
            tuple(stem for stem in stems if stem.startswith(repeated))
            if directory.name.startswith("_")
            else ()
        )
        domains = [(directory, cls._parts(directory, owned, repeated))] if owned else []
        for head, group in groupby(
            (stem for stem in stems if stem not in owned),
            key=lambda stem: stem.split("_", 1)[0],
        ):
            names = tuple(group)
            parts = tuple(name for name in names if name != head)
            domain = directory / f"_{head}"
            owner = head in names or domain / c.Infra.INIT_PY in modules.get(domain, ())
            if not parts or (len(parts) == 1 and not owner):
                continue
            tokens = zip(
                *(name.split("_") for name in (*parts, *((head,) if owner else ()))),
                strict=False,
            )
            name = "_".join(
                token[0]
                for token in takewhile(lambda item: len(set(item)) == 1, tokens)
            )
            domains.append((
                directory / f"_{name}",
                cls._parts(
                    directory,
                    tuple(part for part in parts if part != name),
                    f"{name}_",
                ),
            ))
        return tuple(domains)

    @staticmethod
    def _parts(
        directory: Path, stems: tuple[str, ...], prefix: str
    ) -> tuple[tuple[Path, str], ...]:
        """Pair each module with the responsibility its domain leaves to state.

        Returns:
            Module paths with their names inside the domain.

        """
        return tuple(
            (
                directory / f"{stem}{c.Infra.EXT_PYTHON}",
                stem.removeprefix(prefix),
            )
            for stem in stems
        )

    @staticmethod
    def _refusal(
        domain: Path, targets: Mapping[Path, Path], present: frozenset[Path]
    ) -> str:
        """Refuse a whole domain when one of its parts has no canonical place.

        A family composes the parts of its domains, so its facade can be
        generated. Elsewhere the parts may be alternatives of one contract,
        which inheritance would merge into the first: their facade is authored.

        Returns:
            The correction its owner must make, or an empty text.

        """
        facade = domain.name.removeprefix("_") + c.Infra.EXT_PYTHON
        families = {
            family.directory
            for family in (
                FlextInfraUtilitiesCodegenNamespace.facade_families().values()
            )
        }
        if domain.parent / facade not in present and families.isdisjoint(domain.parts):
            return f"a domain outside the facade families declares its own {facade}"
        for source, target in targets.items():
            if target.stem.rsplit("_", 1)[-1].isdigit():
                return f"numbered module {source.name} must state its responsibility"
            if not target.stem.isidentifier() or iskeyword(target.stem):
                return f"{source.name} leaves no module name inside {domain.name}"
            if target in present:
                return f"destination of {source.name} is occupied: {target}"
        return ""


__all__: list[str] = ["FlextInfraUtilitiesDomainModules"]
