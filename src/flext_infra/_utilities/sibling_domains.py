"""Sibling modules that repeat one prefix are the parts of a private domain.

``x_reader.py`` beside ``x_writer.py`` spells the domain ``x`` in every name.
The domain owns the word once: its parts live in ``_x`` and the sibling module
``x.py`` composes them, so each basename states only its own responsibility.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
import keyword
import re
from collections import Counter
from collections.abc import Collection, Iterator, Mapping, Sequence
from itertools import accumulate
from pathlib import Path

from flext_infra import c, p, r, t
from flext_infra._utilities import (
    FlextInfraUtilitiesDiscovery,
    FlextInfraUtilitiesGit,
    FlextInfraUtilitiesProjectDiscovery,
)
from flext_infra._utilities._rope import FlextInfraUtilitiesRopeSourceBasesRuntime


class FlextInfraUtilitiesSiblingDomains:
    """Derive the private domain each prefixed sibling module belongs to."""

    @classmethod
    def sibling_domain_modules(
        cls, project: p.Infra.RopeProject, directory: Path
    ) -> p.Result[Mapping[Path, Path]]:
        """Map each prefixed module of one directory to its domain module.

        A prefix names a domain when the directory already has its module or
        its private package, or when at least two siblings repeat it. The
        outermost domain comes first: its own parts may form domains in turn. A
        prefix the directory itself owns belongs to the module naming phase, and
        a keyword names no module. The private package ``_x_reader`` follows its
        module to ``_x/_reader``, with every module it holds and nothing else.

        Returns:
            Each module's destination, or the first name that has no free one.

        """
        result_type = r[Mapping[Path, Path]]
        children = tuple(project.source_children(directory))
        modules = {
            path.stem: path
            for path in children
            if path.suffix == c.Infra.EXT_PYTHON
            and path.name != c.Infra.INIT_PY
            and not FlextInfraUtilitiesDiscovery.pytest_test_module(path)
        }
        generated = {
            name: cls._sibling_model_domain(project, path)
            for name, path in modules.items()
            if project.source_text(path).startswith(c.Infra.AUTOGEN_MARKER)
        }
        directories = {
            path.name.removeprefix("_"): tuple(cls._sibling_files(project, path))
            for path in children
            if path.name.startswith("_") and project.source_query(path, "isdir")
        }
        packages = {
            name: files
            for name, files in directories.items()
            if any(item.suffix == c.Infra.EXT_PYTHON for item in files)
        }
        repeated = Counter(
            name.partition("_")[0]
            for name in modules.keys() | packages.keys()
            if "_" in name and name not in generated
        )
        domains = {
            name
            for name in (
                *modules,
                *packages,
                *(word for word, count in repeated.items() if count > 1),
                *filter(None, generated.values()),
            )
            if cls._sibling_module_name(name)
        }
        destinations: dict[Path, Path] = {}
        units = [
            *modules.items(),
            *((name, directory / f"_{name}") for name in packages),
        ]
        for name, path in sorted(units):
            domain = (
                generated[name]
                if path.suffix and name in generated
                else min(
                    (item for item in domains if name.startswith(f"{item}_")),
                    key=len,
                    default="",
                )
            )
            if not domain or cls._sibling_owned(directory, name):
                continue
            part = name.removeprefix(f"{domain}_")
            moved = path.name.replace(name, part)
            target = directory / f"_{domain}" / moved
            if not cls._sibling_module_name(part):
                return result_type.fail(
                    f"{path} belongs to the domain {domain}, but {part!r} is no"
                    " module name"
                )
            taken = [
                item
                for item in (target, target.with_name(path.name))
                if project.source_query(item, "exists")
            ]
            if taken:
                return result_type.fail(
                    f"{path} belongs to the domain {domain}, but {taken[0]} exists"
                )
            for item in (path,) if path.suffix else packages[name]:
                if item.suffix != c.Infra.EXT_PYTHON:
                    return result_type.fail(
                        f"{path} belongs to the domain {domain}, but {item} is no"
                        " Python source"
                    )
                if cls._sibling_reads_place(project, item):
                    return result_type.fail(
                        f"{path} belongs to the domain {domain}, but {item} reads"
                        " its own location, which the move changes"
                    )
                destinations[item] = target / item.relative_to(path)
        return result_type.ok(destinations)

    @classmethod
    def sibling_domain_bases(
        cls, texts: Mapping[Path, str], moves: Mapping[Path, Path]
    ) -> Mapping[Path, str]:
        """Drop each listed part that another base of the class will inherit.

        ``class All(XReader, X)`` has no valid order once ``X`` composes
        ``XReader``, and listing the part again adds nothing.

        Returns:
            Each source whose class headers list only what they still need.

        """
        classes = cls._sibling_hierarchy(texts)
        parts = cls._sibling_parts(classes, moves)
        composed: dict[str, set[str]] = {}
        for part, place in parts.items():
            for domain in place.parents:
                if not domain.name.startswith("_"):
                    break
                owner = domain.with_name(f"{domain.name[1:]}{place.suffix}")
                for name, (path, *_) in classes.items():
                    if path == owner and "." not in name:
                        composed.setdefault(name, set()).add(part)

        def ancestors(name: str, seen: set[str]) -> set[str]:
            """Collect what a class inherits once every owner composes its parts.

            Returns:
                The names of the ancestors, the class itself excluded.

            """
            inherited = classes[name][2] if name in classes else ()
            for base in {*inherited, *composed.get(name, ())} - seen:
                seen.add(base)
                ancestors(base, seen)
            return seen

        dropped: dict[Path, dict[int, set[int]]] = {}
        for path, line, bases, _members in classes.values():
            surplus = {
                place
                for place, base in enumerate(bases)
                if base in parts
                and any(
                    base in ancestors(other, set()) for other in bases if other != base
                )
            }
            if surplus:
                dropped.setdefault(path, {})[line] = surplus
        return {
            path: cls._sibling_trimmed(texts[path], lines)
            for path, lines in dropped.items()
        }

    @classmethod
    def sibling_domain_lineage(
        cls,
        authored: Mapping[Path, str],
        final: Mapping[Path, str],
        moves: Mapping[Path, Path],
    ) -> str | None:
        """Find a class that the conversion broke or gave another member.

        Only a class that inherits a moved part can change. Python resolves a
        member through the order of the ancestors, so both orders are compared.

        Returns:
            The first such class and what changed, or ``None``.

        """
        before, after = cls._sibling_hierarchy(authored), cls._sibling_hierarchy(final)
        parts = cls._sibling_parts(after, moves)
        old: dict[str, t.StrTuple] = {}
        new: dict[str, t.StrTuple] = {}
        for name, (path, line, _bases, _members) in after.items():
            try:
                order = cls._sibling_order(name, before, old)
            except ValueError:
                continue
            try:
                settled = cls._sibling_order(name, after, new)
            except ValueError as error:
                return f"{path}:{line} would have no valid base order: {error}"
            if parts.keys().isdisjoint({*order, *settled}):
                continue
            for member in sorted({item for base in order for item in before[base][3]}):
                source = next(base for base in order if member in before[base][3])
                target = next(
                    (base for base in settled if member in after[base][3]), ""
                )
                if source != target and f"{source}.{member}" not in (
                    cls._sibling_order(f"{target}.{member}", after, new)
                ):
                    return (
                        f"{path}:{line} would read {member!r} from"
                        f" {target or 'no class'} instead of {source}"
                    )
        return None

    @staticmethod
    def _sibling_parts(
        classes: Mapping[str, tuple[Path, int, t.StrTuple, frozenset[str]]],
        moves: Mapping[Path, Path],
    ) -> Mapping[str, Path]:
        """Name every class a moved module declares.

        Returns:
            The final module of each class.

        """
        places = set(moves.values()) - moves.keys()
        return {
            name: path
            for name, (path, *_) in classes.items()
            if path in places and "." not in name and path.name != c.Infra.INIT_PY
        }

    @classmethod
    def _sibling_order(
        cls,
        name: str,
        classes: Mapping[str, tuple[Path, int, t.StrTuple, frozenset[str]]],
        known: dict[str, t.StrTuple],
    ) -> t.StrTuple:
        """Order the project ancestors of a class as Python does.

        Returns:
            The class and its ancestors, or nothing for a foreign class.

        Raises:
            ValueError: If the listed bases admit no order.

        """
        if name not in classes:
            return ()
        if name not in known:
            known[name] = ()
            bases = [base for base in classes[name][2] if base in classes]
            try:
                known[name] = (
                    name,
                    *FlextInfraUtilitiesRopeSourceBasesRuntime.merge_class_lineages(
                        [
                            *(
                                cls._sibling_order(base, classes, known)
                                for base in bases
                            ),
                            bases,
                        ],
                        message=f"{name} lists {', '.join(bases)}",
                    ),
                )
            except ValueError:
                del known[name]
                raise
        return known[name]

    @classmethod
    def _sibling_hierarchy(
        cls, texts: Mapping[Path, str]
    ) -> dict[str, tuple[Path, int, t.StrTuple, frozenset[str]]]:
        """Read every class of the project, the nested ones by their full name.

        A name that two modules declare identifies no class, so it is left out.

        Returns:
            The module, line, bases and members of each class.

        """
        found: dict[str, tuple[Path, ast.ClassDef, Mapping[str, str]]] = {}
        repeated: set[str] = set()
        for path, text in texts.items():
            if "class " not in text:
                continue
            tree = ast.parse(text)
            aliases = {
                alias.asname: alias.name
                for node in ast.walk(tree)
                if isinstance(node, ast.ImportFrom)
                for alias in node.names
                if alias.asname
            }
            for name, node in cls._sibling_scopes(tree, ""):
                if name in found:
                    repeated.add(name)
                found[name] = (path, node, aliases)
        for name in repeated:
            del found[name]

        def resolve(base: ast.expr, scope: str, aliases: Mapping[str, str]) -> str:
            """Name the class a base expression means.

            Returns:
                The full name of a project class, else the text of the base.

            """
            words = ast.unparse(
                base.value if isinstance(base, ast.Subscript) else base
            ).split(".")
            words[0] = aliases.get(words[0], words[0])
            outer = scope.split(".")[:-1]
            return next(
                (
                    item
                    for item in (
                        *(
                            ".".join((*outer[:size], *words))
                            for size in range(len(outer), 0, -1)
                        ),
                        *(".".join(words[start:]) for start in range(len(words))),
                    )
                    if item in found
                ),
                ".".join(words),
            )

        return {
            name: (
                path,
                node.lineno,
                tuple(resolve(base, name, aliases) for base in node.bases),
                cls._sibling_members(node),
            )
            for name, (path, node, aliases) in found.items()
        }

    @classmethod
    def _sibling_scopes(
        cls, scope: ast.Module | ast.ClassDef, prefix: str
    ) -> Iterator[tuple[str, ast.ClassDef]]:
        """Walk the classes of a module, each before the classes it nests.

        Yields:
            The full name inside the module, and the class.

        """
        for node in scope.body:
            if isinstance(node, ast.ClassDef):
                yield f"{prefix}{node.name}", node
                yield from cls._sibling_scopes(node, f"{prefix}{node.name}.")

    @staticmethod
    def _sibling_members(node: ast.ClassDef) -> frozenset[str]:
        """Read the names a class body declares.

        Returns:
            Every method, nested class and assigned name.

        """
        names: set[str] = set()
        for item in node.body:
            match item:
                case (
                    ast.ClassDef(name=name)
                    | ast.FunctionDef(name=name)
                    | ast.AsyncFunctionDef(name=name)
                    | ast.AnnAssign(target=ast.Name(id=name))
                ):
                    names.add(name)
                case ast.Assign(targets=targets):
                    names |= {
                        target.id for target in targets if isinstance(target, ast.Name)
                    }
                case _:
                    continue
        return frozenset(names - {"__slots__"})

    @staticmethod
    def _sibling_trimmed(text: str, dropped: Mapping[int, Collection[int]]) -> str:
        """Remove bases from class headers and leave every other byte alone.

        Returns:
            The source without the named places of each header.

        """
        source = text.encode()
        starts = [0, *accumulate(map(len, source.splitlines(keepends=True)))]
        cuts: list[tuple[int, int]] = []
        for node in ast.walk(ast.parse(text)):
            if not isinstance(node, ast.ClassDef) or node.lineno not in dropped:
                continue
            spans = [
                (
                    starts[item.lineno - 1] + item.col_offset,
                    starts[(item.end_lineno or item.lineno) - 1]
                    + (item.end_col_offset or 0),
                )
                for item in (*node.bases, *node.keywords)
            ]
            kept = [
                place
                for place in range(len(spans))
                if place not in dropped[node.lineno]
            ]
            cuts += [
                (spans[place][0], spans[place + 1][0])
                for place in dropped[node.lineno]
                if place < kept[-1]
            ]
            if kept[-1] < len(spans) - 1:
                cuts.append((spans[kept[-1]][1], spans[-1][1]))
        for start, end in sorted(cuts, reverse=True):
            source = source[:start] + source[end:]
        return source.decode()

    @classmethod
    def sibling_domain_references(
        cls, project: p.Infra.RopeProject, moves: Mapping[Path, Path]
    ) -> Mapping[Path, str]:
        """Spell the new name wherever a file writes a moved module as text.

        A docstring, ``import_module``, a patch target or a configuration names
        the module by its full dotted name or its path, which no import rewrite
        reaches.

        Returns:
            Each file that named a moved module, with the final names.

        """
        published = {
            f"{package}.{name}"
            for name, packages in cls._sibling_published(project, moves).items()
            for package in packages
        }
        # A module that publishes its own name leaves the text ambiguous.
        names = {
            old: new
            for old, new in cls._sibling_renamed(project, moves).items()
            if old not in published
        }
        # After another path or name, the text may belong to another project.
        pattern = cls._sibling_spelled(names, r"(?:(?<![\w./-])|(?<=(?<![\w./-])\./))")
        return {
            path: pattern.sub(lambda match: names[match[0]], text)
            for path, text in cls._sibling_texts(project)
            if pattern.search(text)
        }

    @classmethod
    def sibling_domain_leftover(
        cls, project: p.Infra.RopeProject, moves: Mapping[Path, Path]
    ) -> str | None:
        """Find a file that still names a module or package that moved.

        The candidate already holds every move, so an import form no rewrite
        covers, or a configuration that names the module, shows here before
        anything is published.

        Returns:
            The first such place, or ``None`` when every reader follows.

        """
        names = cls._sibling_renamed(project, moves)
        texts = dict(cls._sibling_texts(project))
        for path, text in texts.items():
            if path.suffix not in c.Infra.PYTHON_SOURCE_SUFFIXES:
                continue
            line = cls._sibling_module_reader(
                text, cls._sibling_package(project, path.parent), names.keys()
            )
            if line is not None:
                return f"{path}:{line}"
        pattern = cls._sibling_spelled(names, r"(?<!\w)")
        for path, text in texts.items():
            found = pattern.search(text)
            if found is not None:
                return f"{path}:{text.count(chr(10), 0, found.start()) + 1}"
        published = cls._sibling_published(project, moves)
        for path, text in texts.items():
            line = cls._sibling_package_reader(path, text, published)
            if line is not None:
                return f"{path}:{line}"
        return None

    @staticmethod
    def _sibling_texts(project: p.Infra.RopeProject) -> Iterator[tuple[Path, str]]:
        """Read every file that may name a module: the sources, then the settings.

        Yields:
            Each file with its text in the current candidate.

        """
        for resource in project.get_python_files():
            path = Path(resource.real_path)
            yield path, project.source_text(path)
        root = Path(project.root.real_path)
        for path in FlextInfraUtilitiesGit.git_source_scope_paths(root) or ():
            if path.suffix in c.Infra.CONFIGURATION_SUFFIXES and path.is_file():
                yield path, project.source_text(path)

    @staticmethod
    def _sibling_package(project: p.Infra.RopeProject, directory: Path) -> str:
        """Name the package a directory holds.

        Returns:
            Its absolute dotted name.

        """
        return FlextInfraUtilitiesProjectDiscovery.package_name_for_dir(
            directory,
            project_root=Path(project.root.real_path),
            source_project=project,
        )

    @classmethod
    def _sibling_renamed(
        cls, project: p.Infra.RopeProject, moves: Mapping[Path, Path]
    ) -> Mapping[str, str]:
        """Map each spelling of a moved module to its final one.

        A part of a nested domain moves once per level, so its first name leads
        to the last.

        Returns:
            The dotted name and the paths of each module, old to new.

        """
        root = Path(project.root.real_path)
        renamed: dict[str, str] = {}
        for before, after in moves.items():
            last = after
            while last in moves:
                last = moves[last]
            package = before.name == c.Infra.INIT_PY
            old, new = (
                cls._sibling_package(project, path.parent)
                + ("" if package else f".{path.stem}")
                for path in (before, last)
            )
            renamed[old] = new
            places = [
                (path.parent if package else path).relative_to(root).as_posix()
                for path in (before, last)
            ]
            renamed[places[0]] = places[1]
            suffix = "" if package else before.suffix
            renamed[f"{old.replace('.', '/')}{suffix}"] = (
                f"{new.replace('.', '/')}{suffix}"
            )
        return renamed

    @staticmethod
    def _sibling_module_reader(
        text: str, package: str, moved: Collection[str]
    ) -> int | None:
        """Find an import statement that still names a moved module.

        Returns:
            The line of the first such statement.

        """
        if not any(name.rpartition(".")[2] in text for name in moved):
            return None
        parts = package.split(".")
        for node in ast.walk(ast.parse(text)):
            match node:
                case ast.Import(names=aliases):
                    read = {alias.name for alias in aliases}
                case ast.ImportFrom(module=module, names=aliases, level=level):
                    origin = ".".join((
                        *(parts[: len(parts) - level + 1] if level else ()),
                        *((module,) if module else ()),
                    ))
                    read = {origin, *(f"{origin}.{alias.name}" for alias in aliases)}
                case _:
                    continue
            if not read.isdisjoint(moved):
                return node.lineno
        return None

    @classmethod
    def _sibling_published(
        cls, project: p.Infra.RopeProject, moves: Mapping[Path, Path]
    ) -> Mapping[str, frozenset[str]]:
        """Map each name of a moved module to the packages that published it.

        Returns:
            The enclosing packages of the first place of each name.

        """
        published: dict[str, frozenset[str]] = {}
        for before in moves:
            if before.name == c.Infra.INIT_PY:
                continue
            last = moves[before]
            while last in moves:
                last = moves[last]
            parts = cls._sibling_package(project, before.parent).split(".")
            packages = {".".join(parts[: size + 1]) for size in range(len(parts))}
            for node in ast.parse(project.source_text(last)).body:
                match node:
                    case ast.ClassDef(name=name) | ast.FunctionDef(name=name):
                        names = [name]
                    case ast.Assign(targets=targets):
                        names = [
                            item.id for item in targets if isinstance(item, ast.Name)
                        ]
                    case ast.AnnAssign(target=ast.Name(id=name)):
                        names = [name]
                    case _:
                        continue
                for name in names:
                    if not name.startswith("_"):
                        published[name] = published.get(name, frozenset()) | packages
        return published

    @staticmethod
    def _sibling_package_reader(
        path: Path, text: str, published: Mapping[str, frozenset[str]]
    ) -> int | None:
        """Find text that reads a moved name through a package around it.

        The package stops publishing the name, and only the reader knows which
        of the new places it means, so the text is refused and not rewritten.

        Returns:
            The line of the first such reader.

        """
        for name in published.keys() & set(re.findall(r"\w+", text)):
            packages = "|".join(map(re.escape, published[name]))
            found = re.search(
                rf"(?<!\w)(?:{packages})[.:]{name}(?!\w)"
                rf"|\bfrom\s+(?:{packages})\s+import\s"
                rf"(?:\s*\([\w\s,]*?|[\w ,]*?)\b{name}\b",
                text,
            )
            if found is not None:
                return text.count("\n", 0, found.start()) + 1
            if path.suffix not in c.Infra.PYTHON_SOURCE_SUFFIXES:
                continue
            # Only a call loads a package by name; ``__all__`` reads nothing.
            nodes = tuple(ast.walk(ast.parse(text)))
            arguments = {
                item.value: node.lineno
                for node in nodes
                if isinstance(node, ast.Call)
                for item in (*node.args, *(key.value for key in node.keywords))
                if isinstance(item, ast.Constant) and isinstance(item.value, str)
            }
            if arguments.keys().isdisjoint(published[name]):
                continue
            if name in arguments:
                return arguments[name]
            for node in nodes:
                if isinstance(node, ast.Attribute) and node.attr == name:
                    return node.lineno
        return None

    @staticmethod
    def _sibling_spelled(names: Collection[str], start: str) -> re.Pattern[str]:
        """Match any of the names as a whole, the longest first.

        Returns:
            The compiled pattern.

        """
        longest = sorted(names, key=len, reverse=True)
        return re.compile(rf"{start}(?:{'|'.join(map(re.escape, longest))})(?!\w)")

    @classmethod
    def _sibling_files(
        cls, project: p.Infra.RopeProject, directory: Path
    ) -> Iterator[Path]:
        """Read every authored file of a package; compiled code is none.

        Yields:
            Each file, nested packages included.

        """
        for path in sorted(project.source_children(directory)):
            if not project.source_query(path, "isdir"):
                yield path
            elif path.name != c.Infra.DUNDER_PYCACHE:
                yield from cls._sibling_files(project, path)

    @staticmethod
    def _sibling_reads_place(project: p.Infra.RopeProject, path: Path) -> bool:
        """Whether a module computes something from its own location.

        Returns:
            True when it reads its file, package or specification.

        """
        return any(
            isinstance(node, ast.Name)
            and node.id in {"__file__", "__package__", "__path__", "__spec__"}
            for node in ast.walk(ast.parse(project.source_text(path)))
        )

    @staticmethod
    def _sibling_model_domain(project: p.Infra.RopeProject, path: Path) -> str:
        """Name the domain that the model of a generated contract joined.

        The generator writes each contract at the place of its model, so a
        contract moved by its own siblings would come back at the next run.

        Returns:
            The domain, or an empty name when the model did not move.

        """
        parts = path.parts
        if "_protocols" not in parts:
            return ""
        family = len(parts) - 1 - parts[::-1].index("_protocols")
        models = Path(*parts[:family], "_models", *parts[family + 1 : -1])

        def settled(directory: Path, words: Sequence[str]) -> str:
            """Follow the model through every domain it joined.

            Returns:
                The outermost domain, or an empty name.

            """
            for size in range(1, len(words)):
                domain, rest = "_".join(words[:size]), words[size:]
                inner = directory / f"_{domain}"
                if project.source_query(
                    inner / f"{'_'.join(rest)}{path.suffix}", "exists"
                ) or settled(inner, rest):
                    return domain
            return ""

        return settled(models, path.stem.split("_"))

    @staticmethod
    def _sibling_module_name(name: str) -> bool:
        """Whether an import statement can spell a module of this name.

        Returns:
            True for an identifier that is no keyword.

        """
        return name.isidentifier() and not keyword.iskeyword(name)

    @staticmethod
    def _sibling_owned(directory: Path, name: str) -> bool:
        """Whether a module repeats a word its own directory already states.

        Returns:
            True when a private package on the way to the module owns the prefix.

        """
        words: list[str] = []
        for part in reversed(directory.parts):
            if not part.startswith("_"):
                return False
            words.insert(0, part.lstrip("_"))
            if name.startswith(f"{'_'.join(words)}_"):
                return True
        return False


__all__: list[str] = ["FlextInfraUtilitiesSiblingDomains"]
