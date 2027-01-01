"""Readers outside a private domain name its facade, never one of its parts.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator, Mapping, Sequence, Set as AbstractSet
from pathlib import Path
from types import MappingProxyType
from typing import ClassVar, NamedTuple

from rope.base import ast

from flext_infra import c, m, p
from flext_infra._utilities import (
    FlextInfraUtilitiesCodegenNamespace,
    FlextInfraUtilitiesFacadeComponents,
    FlextInfraUtilitiesFacadeInheritedBases,
    FlextInfraUtilitiesLazyInitRender,
    FlextInfraUtilitiesPythonModel,
)
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeImports,
    FlextInfraUtilitiesRopeRuntimeModules,
    FlextInfraUtilitiesRopeRuntimeRefactors,
    FlextInfraUtilitiesRopeRuntimeTypes,
)
from flext_infra._utilities._semantic_cutover import (
    FlextInfraUtilitiesTypesSemanticNesting,
)


class FlextInfraUtilitiesDomainReaders(FlextInfraUtilitiesFacadeInheritedBases):
    """Retarget every outside import of a domain part to the domain facade.

    Only ``<domain>.py`` imports the parts of ``_<domain>/``. Each other module
    reads the facade from the lazy package that publishes it. A site whose
    facade cannot replace the part is refused with its reason, never skipped.
    """

    # A private member that some code reads from an object it was handed. A class
    # by its name, or a receiver, is resolved where it stands.
    _HANDED_READ: ClassVar[re.Pattern[str]] = re.compile(
        r"""(?<![\w.])(?!(?:cls|self|[A-Z]\w*)\.)\w+\.(_[A-Za-z]\w*)"""
        r"""|[.)\]]\w*\.(_[A-Za-z]\w*)"""
        rf"""|attr\({FlextInfraUtilitiesFacadeInheritedBases.FIRST_ARGUMENT},"""
        r"""\s*["'](_[A-Za-z]\w*)["']"""
    )

    class DomainLineages(NamedTuple):
        """How Python resolves the members of every class of one source view.

        A class is its module path, or none outside a source, with its full
        name. ``orders`` pairs each project class with its declaration line and
        its ancestors, itself first; Python refuses a class without any.
        ``relays`` holds the names a class reads through ``super()``, an empty
        one when it may read any.
        ``reads`` lists what each project class reads through its own receiver.
        ``handed`` holds the private names that code reads from any other object.
        """

        orders: Mapping[
            tuple[Path | None, str], tuple[int, tuple[tuple[Path | None, str], ...]]
        ]
        members: Mapping[tuple[Path | None, str], frozenset[str]]
        relays: Mapping[tuple[Path | None, str], frozenset[str]]
        reads: Mapping[tuple[Path | None, str], frozenset[str]]
        handed: AbstractSet[str]
        operations: Mapping[
            tuple[tuple[Path | None, str], str], tuple[Path | None, str]
        ] = MappingProxyType({})

        def first(
            self, order: Iterable[tuple[Path | None, str]], member: str
        ) -> tuple[Path | None, str] | None:
            """Elect the class of one order that answers for a member.

            Returns:
                The first class that declares it.

            """
            return next((base for base in order if member in self.members[base]), None)

        def answers(
            self, item: tuple[Path | None, str], member: str
        ) -> tuple[Path | None, str] | None:
            """Elect the class that answers for one member.

            Returns:
                The first class of the order that declares it.

            """
            if member in self.members.get(item, ()):
                return item
            return self.first(self.orders.get(item, (0, ()))[1], member)

    @classmethod
    def domain_reader_projection(
        cls, project: p.Infra.RopeProject, root: Path, paths: Iterable[Path]
    ) -> tuple[
        Mapping[Path, str], Mapping[Path, str], Mapping[Path, str], Mapping[Path, str]
    ]:
        """Rewrite the readers whose facade provides everything they use.

        Returns:
            The rewritten modules; the class name of each facade they adopt; the
            readers that keep a part, with what prevents its facade; and the
            readers whose domains need each other, which no layout settles.

        """
        plan, refusals, cycles = cls._reader_plan(project, root, paths)
        return (
            {
                path: cls._reader_source(project, path, renames)
                for path, renames in plan.items()
            },
            {
                facade: name
                for renames in plan.values()
                for facade, name in renames.values()
            },
            refusals,
            cycles,
        )

    @classmethod
    def domain_lineages(cls, project: p.Infra.RopeProject) -> DomainLineages:
        """Read the member resolution of every class in the bound source view.

        Returns:
            The orders of the project classes and the members of their ancestors.

        """
        orders: dict[
            tuple[Path | None, str], tuple[int, tuple[tuple[Path | None, str], ...]]
        ] = {}
        ancestors: dict[tuple[Path | None, str], p.Infra.RopePyObject] = {}
        reads: dict[tuple[Path | None, str], frozenset[str]] = {}
        handed: set[str] = set()
        for resource in project.get_python_files():
            path = Path(resource.real_path)
            text = project.source_text(path)
            for names in cls._HANDED_READ.findall(text):
                handed.update(filter(None, names))
            if "class " not in text:
                continue
            for scope in cls._class_scopes(
                cls._reader_module(project, path).get_scope()
            ):
                owner = scope.pyobject
                if not FlextInfraUtilitiesRopeRuntimeTypes.py_class(owner):
                    continue
                order = tuple(
                    (cls._lineage_name(ancestor), ancestor)
                    for ancestor in owner.get_consistent_mro() or ()
                )
                orders[cls._lineage_name(owner)] = (
                    scope.get_start(),
                    tuple(name for name, _ancestor in order),
                )
                reads[cls._lineage_name(owner)] = cls._receiver_reads(owner)
                for name, ancestor in order:
                    ancestors.setdefault(name, ancestor)
        return cls.DomainLineages(
            orders,
            {name: cls._lineage_members(owner) for name, owner in ancestors.items()},
            {name: cls._lineage_relays(owner) for name, owner in ancestors.items()},
            reads,
            handed,
            cls._operation_owners(ancestors),
        )

    @classmethod
    def _operation_owners(
        cls, ancestors: Mapping[tuple[Path | None, str], p.Infra.RopePyObject]
    ) -> Mapping[tuple[tuple[Path | None, str], str], tuple[Path | None, str]]:
        """Return the actual declarations served by generated engine calls."""
        types = FlextInfraUtilitiesRopeRuntimeTypes
        origins: dict[tuple[tuple[Path | None, str], str], tuple[Path | None, str]] = {}
        for key, owner in ancestors.items():
            if not key[1].startswith("_") or not types.py_class(owner):
                continue
            module = owner.get_module()
            package = ".".join((
                *module.get_name().split(".")[:-1],
                f"_{module.get_name().split('.')[-1]}",
            ))
            if (
                package not in c.Infra.LAZY_ENGINE_DOMAINS
                or not module.source_code.startswith(c.Infra.AUTOGEN_MARKER)
            ):
                continue
            for member, binding in owner.get_scope().get_defined_names().items():
                function = binding.get_object()
                if not types.py_function(function):
                    continue
                called = FlextInfraUtilitiesRopeImports.called_part(function, package)
                if called is None:
                    continue
                part = function.get_scope().get_names()[called].get_object()
                if types.py_class(part) and member in part.get_attributes():
                    origins[key, member] = cls._lineage_name(part)
        return origins

    @staticmethod
    def operation_calls(
        actual: tuple[Path | None, str], expected: tuple[Path | None, str]
    ) -> bool:
        """Whether one class holds the generated calls to another.

        Returns:
            True for the class a subfacade declares for that part of its domain.

        """
        facade, part = actual[0], expected[0]
        return (
            facade is not None
            and part is not None
            and actual[1] == f"_{expected[1]}"
            and part.is_relative_to(facade.with_name(f"_{facade.stem}"))
        )

    @classmethod
    def ignored_overrides(
        cls, lineages: DomainLineages
    ) -> Iterator[tuple[Path, int, str]]:
        """Find the overrides that the generated calls of a base never reach.

        A called part reads members from its own order. An heir of the subfacade
        that overrides one of them changes nothing, whenever it was written. So
        does another heir of the part, or what stands before the part in its order,
        where the calls answer first. Any other class beside the subfacade only
        shares the name, and overrides nothing.

        Yields:
            The module and line of each heir, with the part and the member.

        """
        calls: Mapping[tuple[Path | None, str], tuple[Path | None, str]] = {
            (folder.with_name(f"{folder.name.removeprefix('_')}.py"), f"_{part[1]}"): (
                part
            )
            for part in lineages.orders
            if part[0] is not None
            for folder in part[0].parents
            if folder.name.startswith("_")
        }
        for (path, name), (line, order) in lineages.orders.items():
            if path is None:
                continue
            for base in filter(calls.__contains__, order):
                part = calls[base]
                answers = any(
                    lineages.first(order, name) == base
                    for name in lineages.members[base]
                    if not name.startswith("_")
                )
                for member in cls._part_reads(lineages, part):
                    found = lineages.first(order, member)
                    if found is None or found not in lineages.orders:
                        continue
                    beside = (
                        lineages.orders[heir][1]
                        for heir in order
                        if answers and heir in lineages.orders
                    )
                    if base not in lineages.orders[found][1][1:] and (
                        found == lineages.first(lineages.orders[part][1], member)
                        or not any(
                            part in mro[1:]
                            and base not in mro
                            and lineages.first(mro, member) == found
                            for mro in beside
                        )
                    ):
                        continue
                    reason = f"{part[1]} never sees the {member!r} of {found[1]}"
                    yield path, line, f"{name}: {reason}"

    @classmethod
    def _part_reads(
        cls, lineages: DomainLineages, part: tuple[Path | None, str]
    ) -> Sequence[str]:
        """List what one part reads through its receiver.

        Returns:
            The members in name order; every member when it uses the class itself.

        """
        reads = lineages.reads.get(part, frozenset())
        if cls._WHOLE_RECEIVER in reads:
            reads = frozenset(
                member
                for ancestor in lineages.orders.get(part, (0, ()))[1]
                for member in lineages.members[ancestor]
            )
        return sorted(reads)

    @staticmethod
    def _lineage_name(owner: p.Infra.RopePyObject) -> tuple[Path | None, str]:
        """Name one class by its module and its full name inside it.

        Returns:
            The identity of the class, without a path outside a Python source;
            without a name either when Rope resolved no class for the base.

        """
        if not FlextInfraUtilitiesRopeRuntimeTypes.py_class(owner):
            named = FlextInfraUtilitiesRopeRuntimeTypes.abstract_class(owner)
            return None, owner.get_name() if named else ""
        names: list[str] = []
        scope: p.Infra.RopeScope | None = owner.get_scope()
        while scope is not None and scope.parent is not None:
            names.append(scope.pyobject.get_name())
            scope = scope.parent
        resource = owner.get_module().get_resource()
        return (
            None if resource is None else Path(resource.real_path),
            ".".join(reversed(names)),
        )

    @staticmethod
    def _lineage_members(owner: p.Infra.RopePyObject) -> frozenset[str]:
        """Read the names one class declares itself.

        Returns:
            Its own members. ``__slots__`` and the private names that Python
            mangles, such as ``__cache``, belong to each class alone.

        """
        if not FlextInfraUtilitiesRopeRuntimeTypes.py_class(owner):
            return frozenset()
        return frozenset(
            name
            for name in owner.get_scope().get_defined_names()
            if name != "__slots__"
            and (not name.startswith("__") or name.endswith("__"))
        )

    @staticmethod
    def _reads_super(node: ast.AST) -> bool:
        """Whether an expression is the name ``super``.

        Returns:
            True for that name alone.

        """
        return isinstance(node, ast.Name) and node.id == "super"

    @classmethod
    def _lineage_relays(cls, owner: p.Infra.RopePyObject) -> frozenset[str]:
        """Read the names one class asks from the next class of the order.

        Returns:
            Each ``super().name``, and an empty name when ``super`` is used in
            any other way; a nested class answers for itself.

        """
        if not FlextInfraUtilitiesRopeRuntimeTypes.py_class(owner):
            return frozenset()
        if "super" not in owner.get_module().source_code:
            return frozenset()
        names: set[str] = set()
        pending = list(ast.iter_child_nodes(owner.get_ast()))
        while pending:
            node = pending.pop()
            if isinstance(node, ast.ClassDef):
                continue
            if (
                isinstance(node, ast.Attribute)
                and isinstance(node.value, ast.Call)
                and cls._reads_super(node.value.func)
            ):
                names.add(node.attr)
                pending.extend(node.value.args)
                continue
            if cls._reads_super(node):
                names.add("")
            pending.extend(ast.iter_child_nodes(node))
        return frozenset(names)

    @classmethod
    def domain_lineage_changes(
        cls,
        before: DomainLineages,
        after: DomainLineages,
        places: Mapping[Path, Path],
    ) -> Iterator[tuple[Path, int, str]]:
        """Find the classes the layout broke or gave another member.

        A member may follow the class that declared it to another module or to
        another name, and a retired forwarder answers from the part it called.
        Every heir, and every ``super()`` call in its order, must reach that
        same declaration.

        Yields:
            The authored module and line of each class, with what changed.

        """
        renamed = cls._lineage_renames(before, after, places)
        for (path, name), (line, order) in before.orders.items():
            owner = renamed[path, name]
            if path is None or not order or owner not in after.orders:
                continue
            settled = after.orders[owner][1]
            if not settled:
                yield path, line, f"{name} would have no valid base order"
                continue
            if settled == tuple(renamed.get(base, base) for base in order):
                continue
            reads = cls._lineage_changed_reads(
                (before, order), (after, settled), renamed
            )
            for member, actual, former in reads:
                change = (
                    f"would read {member!r} from {actual[1]} instead of {former[1]}"
                )
                yield path, line, change
                break
            else:
                called = frozenset(
                    base for base in order if renamed.get(base, base) not in settled
                )
                for reason in cls._lost_overrides(before, order, called):
                    yield path, line, reason

    @classmethod
    def _lineage_changed_reads(
        cls,
        before: tuple[DomainLineages, tuple[tuple[Path | None, str], ...]],
        after: tuple[DomainLineages, tuple[tuple[Path | None, str], ...]],
        renamed: Mapping[tuple[Path | None, str], tuple[Path | None, str]],
    ) -> Iterator[tuple[str, tuple[Path | None, str], tuple[Path | None, str]]]:
        """Find the reads that one changed order answers from another class.

        A subfacade calls the public operations of its parts. What a part keeps
        to itself is missed only by a class that reads it, or by the code to which
        a class hands itself over. An operation that its author deleted from the
        part is missed only by a class that reads it.

        Yields:
            The member, with the class that would answer it and the former one.

        """
        nobody = (None, "no class")
        lineages, settled = after
        read = frozenset[str]().union(
            *(lineages.reads.get(base, ()) for base in settled)
        )
        opaque = cls._WHOLE_RECEIVER in read
        for members, old, new in cls._lineage_reads(before, settled, renamed):
            for member in sorted(members):
                source = before[0].first(old, member)
                if source is not None and source not in lineages.orders:
                    source = before[0].operations.get((source, member), source)
                actual = lineages.first(new, member)
                expected = source and lineages.answers(
                    renamed.get(source, source), member
                )
                unread = (
                    new == settled
                    and member not in read
                    and (
                        not (opaque and member in lineages.handed)
                        if member.startswith("_")
                        else cls._retired_call(before[0], source, member)
                    )
                )
                if (
                    actual is None
                    and (
                        source is None
                        or unread
                        or cls._instance_state(before[0], settled[0], source)
                    )
                ) or cls._still_declares(lineages, member, actual, expected):
                    continue
                yield member, actual or nobody, source or nobody

    @classmethod
    def _retired_call(
        cls,
        lineages: DomainLineages,
        source: tuple[Path | None, str] | None,
        member: str,
    ) -> bool:
        """Whether a generated call outlived the operation its part declared.

        Returns:
            True when the called part, as authored, no longer answers for it.

        """
        return source is not None and any(
            cls.operation_calls(source, part) and lineages.answers(part, member) is None
            for part in lineages.orders
        )

    @staticmethod
    def _instance_state(
        lineages: DomainLineages,
        heir: tuple[Path | None, str],
        source: tuple[Path | None, str],
    ) -> bool:
        """Whether a utility namespace only loses what an instance would hold.

        A namespace is never instantiated: it publishes a class that keeps state
        under its name, and does not inherit it. Any other heir may build one.

        Returns:
            True for a utility heir of a class that declares its constructor.

        """
        family = FlextInfraUtilitiesCodegenNamespace.facade_families()[
            c.Infra.FacadeFamily.U
        ]
        path = heir[0]
        return (
            path is not None
            and (path.stem == family.module or family.directory in path.parts)
            and "__init__" in lineages.members[source]
        )

    @staticmethod
    def _lineage_reads(
        before: tuple[DomainLineages, tuple[tuple[Path | None, str], ...]],
        settled: tuple[tuple[Path | None, str], ...],
        renamed: Mapping[tuple[Path | None, str], tuple[Path | None, str]],
    ) -> Iterator[
        tuple[
            frozenset[str],
            tuple[tuple[Path | None, str], ...],
            tuple[tuple[Path | None, str], ...],
        ]
    ]:
        """Find every place of one order where a read of a member starts.

        The heir reads each member from the start of its order. A class that
        calls ``super()`` reads from the class after itself, which an override
        in front of it does not show.

        Yields:
            The members read there, with the rest of the former and new order.

        """
        lineages, order = before
        declared = frozenset(item for base in order for item in lineages.members[base])
        yield declared, order, settled
        for position, base in enumerate(order, 1):
            place = renamed.get(base, base)
            reads = lineages.relays[base]
            if reads and place in settled:
                yield (
                    declared if "" in reads else reads,
                    order[position:],
                    settled[settled.index(place) + 1 :],
                )

    @classmethod
    def _still_declares(
        cls,
        lineages: DomainLineages,
        member: str,
        actual: tuple[Path | None, str] | None,
        expected: tuple[Path | None, str] | None,
    ) -> bool:
        """Whether the class now found still gives the former declaration.

        Returns:
            True for the same class or its generated calls, and when the nested
            class now found under ``member`` extends the one it stands for.

        """
        if actual is None or expected is None:
            return False
        if actual == expected or cls.operation_calls(actual, expected):
            return True
        nested, former = (
            (path, f"{name}.{member}") for path, name in (actual, expected)
        )
        return former in lineages.orders.get(nested, (0, ()))[1]

    @classmethod
    def _lost_overrides(
        cls,
        before: DomainLineages,
        order: Sequence[tuple[Path | None, str]],
        called: AbstractSet[tuple[Path | None, str]],
    ) -> Iterator[str]:
        """Find the overrides a part stops seeing once it is called.

        A part that is called reads its own order, not the one of the heir. The
        call names the last part of a domain, so its own overrides remain.

        Yields:
            The part, the member it reads and the class that overrode it.

        """
        heir = order[0]
        for base in order:
            if base not in called:
                continue
            for member in cls._part_reads(before, base):
                own, found = before.answers(base, member), before.answers(heir, member)
                if found is None or found == own:
                    continue
                lineage = before.orders.get(found, (0, ()))[1]
                if found in called and (base in lineage or own not in lineage):
                    continue
                yield f"{base[1]} would no longer see the {member!r} of {found[1]}"

    @staticmethod
    def _lineage_renames(
        before: DomainLineages, after: DomainLineages, places: Mapping[Path, Path]
    ) -> Mapping[tuple[Path | None, str], tuple[Path | None, str]]:
        """Follow every project class to its final module and name.

        A part that gave its name to its facade keeps its place among the
        classes of its module.

        Returns:
            The final identity of each class the first view declares.

        """
        declared: dict[Path | None, list[str]] = {}
        for path, name in after.orders:
            declared.setdefault(path, []).append(name)
        authored: dict[Path | None, list[str]] = {}
        for path, name in before.orders:
            authored.setdefault(path, []).append(name)
        renamed: dict[tuple[Path | None, str], tuple[Path | None, str]] = {}
        for path, names in authored.items():
            place = None if path is None else places.get(path, path)
            final = declared.get(place, [])
            renamed |= {
                (path, name): (
                    place,
                    name if name in final or len(final) != len(names) else final[index],
                )
                for index, name in enumerate(names)
            }
        return renamed

    @classmethod
    def _reader_plan(
        cls, project: p.Infra.RopeProject, root: Path, paths: Iterable[Path]
    ) -> tuple[
        dict[Path, dict[tuple[Path, str], tuple[Path, str]]],
        dict[Path, str],
        dict[Path, str],
    ]:
        """Decide every outside import in path order over one import graph.

        Returns:
            Per reader, the facade of each ``(imported module, name)``; the
            reasons of the refused names; and the mutual domains.

        """
        renames: dict[Path, dict[tuple[Path, str], tuple[Path, str]]] = {}
        refusals: dict[Path, list[str]] = {}
        cycles: dict[Path, list[str]] = {}
        graph: dict[Path, set[Path]] = {}
        for path in sorted(paths):
            if path.name == c.Infra.INIT_PY:
                continue
            tree = cls._reader_module(project, path).get_ast()
            runtime = frozenset(
                FlextInfraUtilitiesPythonModel.python_model_runtime_import_nodes(
                    tree.body
                )
            )
            for node, name, module, domain in cls._reader_sites(
                project, root, path, tree
            ):
                facade = cls._domain_facade(domain)
                owner, reason = cls._facade_of(project, path, tree, (facade, name))
                # A domain whose facade already reads this one would adopt this
                # facade in turn: both sites are named, not only the last.
                own = cls._foreign_domain(root, facade, path)
                parts = own or path.with_name(f"_{path.stem}")
                # An enclosing facade reads its own domain: that is composition.
                if facade.is_relative_to(parts):
                    parts = path
                if (
                    not reason
                    and node in runtime
                    and any(
                        loaded in {path, parts} or loaded.is_relative_to(parts)
                        for loaded in cls._reachable(project, root, facade, graph)
                    )
                ):
                    cycles.setdefault(path, []).append(
                        f"{name}: {(own or path).relative_to(root)} and "
                        f"{domain.relative_to(root)} would import each other"
                    )
                    continue
                if reason:
                    refusals.setdefault(path, []).append(f"{name}: {reason}")
                    continue
                renames.setdefault(path, {})[module, name] = (facade, owner)
                if node in runtime:
                    cls._runtime_edges(project, root, path, graph).add(facade)
        joined, mutual = (
            {path: ", ".join(dict.fromkeys(texts)) for path, texts in found.items()}
            for found in (refusals, cycles)
        )
        return renames, joined, mutual

    @classmethod
    def _reader_sites(
        cls, project: p.Infra.RopeProject, root: Path, path: Path, tree: ast.Module
    ) -> Iterator[tuple[ast.Import | ast.ImportFrom, str, Path, Path]]:
        """Find the names one module imports from domains it does not own.

        Yields:
            The statement, the imported name, its module and its domain.

        """
        for node in ast.walk(tree):
            if not isinstance(
                node, ast.Import | ast.ImportFrom
            ) or not cls._names_private_package(node):
                continue
            for name, module in cls._imported_modules(project, path, node):
                domain = cls._foreign_domain(root, path, module)
                if domain is not None and cls._domain_facade(domain) != path:
                    yield node, name, module, domain

    @staticmethod
    def _domain_facade(domain: Path) -> Path:
        """Place the facade of one private domain.

        Returns:
            The sibling module that composes the domain.

        """
        return domain.parent / f"{domain.name.removeprefix('_')}{c.Infra.EXT_PYTHON}"

    @staticmethod
    def _names_private_package(node: ast.Import | ast.ImportFrom) -> bool:
        """Tell whether an import spells a private package or a relative path.

        Returns:
            Whether the statement can read a private domain.

        """
        modules = (
            [alias.name for alias in node.names]
            if isinstance(node, ast.Import)
            else [node.module or ""]
        )
        return bool(isinstance(node, ast.ImportFrom) and node.level) or any(
            part.startswith("_") for module in modules for part in module.split(".")
        )

    @staticmethod
    def _imported_modules(
        project: p.Infra.RopeProject, path: Path, node: ast.Import | ast.ImportFrom
    ) -> Iterator[tuple[str, Path]]:
        """Resolve the module each name of one import statement comes from.

        Yields:
            The imported name with its module file or package directory.

        """
        folder = FlextInfraUtilitiesRopeRuntimeModules.file_resource_at(
            project, path
        ).parent
        for alias in node.names:
            if isinstance(node, ast.Import):
                resource = project.find_module(alias.name, folder)
            elif node.level:
                resource = project.find_relative_module(
                    node.module or "", folder, node.level
                )
            else:
                resource = project.find_module(node.module or "", folder)
            if resource is not None:
                yield alias.name, Path(resource.real_path)

    @staticmethod
    def _foreign_domain(root: Path, reader: Path, module: Path) -> Path | None:
        """Find the outermost private domain of a module that omits its reader.

        The first private directory of a family is the family itself, whose
        lazy package publishes the facades of its domains.

        Returns:
            The private domain directory, or None when the read stays inside.

        """
        if not module.is_relative_to(root):
            return None
        families = {
            family.directory
            for family in (
                FlextInfraUtilitiesCodegenNamespace.facade_families().values()
            )
        }
        enclosing = (
            *reversed(module.parents),
            *(() if module.suffix == c.Infra.EXT_PYTHON else (module,)),
        )
        private = tuple(
            directory
            for directory in enclosing
            if directory.is_relative_to(root)
            and directory != root
            and directory.name.startswith("_")
        )
        return next(
            (
                directory
                for index, directory in enumerate(private)
                if not (index == 0 and directory.name in families)
                and not reader.is_relative_to(directory)
            ),
            None,
        )

    @classmethod
    def _facade_of(
        cls,
        project: p.Infra.RopeProject,
        path: Path,
        tree: ast.Module,
        target: tuple[Path, str],
    ) -> tuple[str, str]:
        """Prove that one facade provides everything a reader uses of a part.

        Returns:
            The facade class name, and why it cannot replace the part.

        """
        facade, name = target
        if not project.source_query(facade, "isfile"):
            return "", f"its domain declares no facade {facade.name}"
        owners = tuple(
            owner
            for declared, owner in (
                FlextInfraUtilitiesFacadeComponents.facade_component_declarations(
                    project, facade.parent
                )
            )
            if declared == facade
        )
        if len(owners) != 1:
            return "", f"{facade.name} declares {len(owners)} facade classes"
        reason = cls._part_blocker(project, path, tree, (owners[0], name))
        return owners[0].get_name(), reason

    @classmethod
    def _part_blocker(
        cls,
        project: p.Infra.RopeProject,
        path: Path,
        tree: ast.Module,
        target: tuple[p.Infra.RopeSourceClass, str],
    ) -> str:
        """Say why one facade class cannot stand for a part in a reader.

        Returns:
            The reason, or an empty text.

        """
        owner, name = target
        module = cls._reader_module(project, path)
        bound = module.get_attributes()
        locals_ = {
            alias.asname or alias.name
            for node in ast.walk(tree)
            if isinstance(node, ast.ImportFrom)
            for alias in node.names
            if alias.name == name
        }
        parts = tuple(bound[local].get_object() for local in locals_ if local in bound)
        ancestors = cls._native_ancestors(owner)
        calls = any(
            FlextInfraUtilitiesRopeRuntimeTypes.py_class(ancestor)
            and ancestor is not owner
            and ancestor.get_module() is owner.get_module()
            and ancestor.get_name().startswith("_")
            for ancestor in ancestors
        )
        if not parts or (not calls and any(part not in ancestors for part in parts)):
            return f"{owner.get_name()} does not inherit it"
        if (existing := bound.get(owner.get_name())) is not None and (
            existing.get_object() is not owner
        ):
            return f"{owner.get_name()} already names something else there"
        if any(
            isinstance(node, ast.Assign | ast.AnnAssign)
            and "__all__"
            in {
                item.id
                for item in (
                    node.targets if isinstance(node, ast.Assign) else [node.target]
                )
                if isinstance(item, ast.Name)
            }
            and any(
                isinstance(item, ast.Constant) and item.value in locals_
                for item in ast.walk(node)
            )
            for node in tree.body
        ):
            return "the reader republishes it"
        dotted = {
            id(node.value): node.attr
            for node in ast.walk(tree)
            if isinstance(node, ast.Attribute)
            and isinstance(node.value, ast.Name)
            and node.value.id in locals_
        }
        members = set(dotted.values())

        def quoted(_scope: p.Infra.RopeScope, expression: str) -> str | None:
            head, _, rest = expression.partition(".")
            if head in locals_ and rest:
                members.add(rest.partition(".")[0])
            return None

        resource = FlextInfraUtilitiesRopeRuntimeModules.file_resource_at(project, path)
        FlextInfraUtilitiesTypesSemanticNesting.quoted_type_edits(
            (project, resource), project.source_text(path), quoted, module=module
        )
        if any(
            isinstance(node, ast.Name) and node.id in locals_ and id(node) not in dotted
            for node in ast.walk(tree)
        ):
            # An heir, or whoever receives the class itself, answers for every
            # member of the part and not only for the ones this module names.
            # What a called part keeps to itself is missed only if it is read here.
            read = module.get_source_binding_index().accessed_names()
            members |= {
                member
                for part in parts
                for member in part.get_attributes()
                if not (calls and member.startswith("_")) or member in read
            }
        return cls._member_blocker(owner, parts, members)

    @classmethod
    def _member_blocker(
        cls,
        owner: p.Infra.RopeSourceClass,
        parts: Sequence[p.Infra.RopePyObject],
        members: AbstractSet[str],
    ) -> str:
        """Find a member the facade does not answer as the part does.

        Returns:
            The first difference, or an empty text.

        """
        provided = owner.get_attributes()
        for member in sorted(members):
            actual = provided.get(member)
            for part in parts:
                expected = part.get_attributes().get(member)
                if (
                    expected is None
                    or FlextInfraUtilitiesRopeRuntimeModules.same_name(expected, actual)
                    or cls._calls_operation(expected, actual)
                ):
                    continue
                verb = "does not publish" if actual is None else "overrides"
                return f"{owner.get_name()} {verb} its {member}"
        return ""

    @classmethod
    def _calls_operation(
        cls, expected: p.Infra.RopePyName, actual: p.Infra.RopePyName | None
    ) -> bool:
        """Whether a subfacade member is the generated call to a part's operation.

        Returns:
            True when both are functions and their classes stand for each other.

        """
        operations = tuple(
            function
            for function in (
                None if name is None else name.get_object()
                for name in (actual, expected)
            )
            if FlextInfraUtilitiesRopeRuntimeTypes.py_function(function)
        )
        if len(operations) != len((actual, expected)):
            return False
        facade, part = (
            cls._lineage_name(cls._declaring_scope(function).pyobject)
            for function in operations
        )
        return cls.operation_calls(facade, part)

    @staticmethod
    def _reader_module(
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

    @classmethod
    def _reachable(
        cls,
        project: p.Infra.RopeProject,
        root: Path,
        start: Path,
        graph: dict[Path, set[Path]],
    ) -> frozenset[Path]:
        """Follow the imports one module executes.

        Returns:
            Every repository module its import loads.

        """
        seen: set[Path] = set()
        pending = [start]
        while pending:
            path = pending.pop()
            if path in seen:
                continue
            seen.add(path)
            pending.extend(cls._runtime_edges(project, root, path, graph))
        return frozenset(seen)

    @classmethod
    def _runtime_edges(
        cls,
        project: p.Infra.RopeProject,
        root: Path,
        path: Path,
        graph: dict[Path, set[Path]],
    ) -> set[Path]:
        """Read the modules one module loads, through lazy packages included.

        A lazy package loads the module that declares the imported name.

        Returns:
            The mutable edges of ``path`` in ``graph``.

        """
        if path in graph:
            return graph[path]
        edges = graph.setdefault(path, set())
        for node in FlextInfraUtilitiesPythonModel.python_model_runtime_import_nodes(
            cls._reader_module(project, path).get_ast().body
        ):
            for name, module in cls._imported_modules(project, path, node):
                if not module.is_relative_to(root):
                    continue
                source = (
                    module
                    if module.suffix == c.Infra.EXT_PYTHON
                    else module / c.Infra.INIT_PY
                )
                if not project.source_query(source, "isfile"):
                    continue
                edges.add(source)
                binding = cls._reader_module(project, source).get_attributes().get(name)
                declared = (
                    None
                    if binding is None
                    else FlextInfraUtilitiesRopeRuntimeModules.source_import_binding(
                        binding
                    )
                )
                holder = (
                    None if declared is None else declared.get_definition_location()[0]
                )
                resource = None if holder is None else holder.get_resource()
                if resource is not None and (
                    declaring := Path(resource.real_path)
                ).is_relative_to(root):
                    edges.add(
                        declaring / c.Infra.INIT_PY
                        if resource.is_folder()
                        else declaring
                    )
        return edges

    @classmethod
    def _reader_source(
        cls,
        project: p.Infra.RopeProject,
        path: Path,
        renames: Mapping[tuple[Path, str], tuple[Path, str]],
    ) -> str:
        """Replace the parts one reader names, in code and quoted types.

        Returns:
            The reader importing and using the facades.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        source = project.source_text(path)
        module = cls._reader_module(project, path)
        resource = runtime.file_resource_at(project, path)
        tree = module.get_ast()
        bound = module.get_attributes()
        names: dict[str, str] = {}
        edits: list[p.Infra.SourceRewrite] = []
        statements: list[tuple[int, int]] = []
        for node in ast.walk(tree):
            if not isinstance(node, ast.ImportFrom):
                continue
            begin = runtime.source_offset(source, node)
            segment = ast.get_source_segment(source, node) or ""
            statements.append((begin, begin + len(segment)))
            imported = dict(cls._imported_modules(project, path, node))
            for alias in node.names:
                adopted = renames.get((imported.get(alias.name, path), alias.name))
                if adopted is None or alias.name in names:
                    continue
                if alias.asname is None:
                    names[alias.name] = adopted[1]
                    edits.extend(
                        m.Infra.SourceRewrite(
                            start=location.region[0],
                            end=location.region[1],
                            text=adopted[1],
                        )
                        for location in FlextInfraUtilitiesRopeImports.find_occurrences(
                            project,
                            resource,
                            runtime.source_offset(source, alias),
                            resources=(resource,),
                        )
                    )

        def quoted(scope: p.Infra.RopeScope, expression: str) -> str | None:
            head, dot, rest = expression.partition(".")
            if head not in names or not runtime.same_name(
                bound[head], runtime.expression_name(scope, head)
            ):
                return None
            return names[head] + dot + rest

        edits = [
            edit
            for edit in edits
            if not any(
                begin <= edit.start and edit.end <= end for begin, end in statements
            )
        ]
        edits.extend(
            FlextInfraUtilitiesTypesSemanticNesting.quoted_type_edits(
                (project, resource), source, quoted, module=module
            )
        )
        edits.extend(cls._import_edits(project, path, source, tree, renames))
        updated = FlextInfraUtilitiesRopeRuntimeRefactors.content_change(
            resource, source, edits
        ).new_contents
        return cls._facade_prune_dropped_imports(
            updated, frozenset({"TYPE_CHECKING"}), ""
        )

    @classmethod
    def _import_edits(
        cls,
        project: p.Infra.RopeProject,
        path: Path,
        source: str,
        tree: ast.Module,
        renames: Mapping[tuple[Path, str], tuple[Path, str]],
    ) -> Iterator[p.Infra.SourceRewrite]:
        """Import each facade once per suite from the package that publishes it.

        A facade the module already imports at runtime needs no second import
        under a type-checking guard, whose emptied block leaves with it.

        Yields:
            Disjoint edits of whole import statements.

        """
        runtime = frozenset(
            FlextInfraUtilitiesPythonModel.python_model_runtime_import_nodes(tree.body)
        )
        available: set[tuple[str, str]] = set()
        suites = sorted(
            (
                (holder, suite)
                for holder in ast.walk(tree)
                for field in ("body", "orelse", "finalbody")
                if isinstance(suite := getattr(holder, field, None), list)
            ),
            key=lambda item: not any(node in runtime for node in item[1]),
        )
        for holder, suite in suites:
            planned: dict[ast.ImportFrom, tuple[list[str], dict[str, list[str]]]] = {}
            for node in suite:
                if not isinstance(node, ast.ImportFrom):
                    continue
                imported = dict(cls._imported_modules(project, path, node))
                kept: list[str] = []
                moved: dict[str, list[str]] = {}
                for alias in node.names:
                    adopted = renames.get((imported.get(alias.name, path), alias.name))
                    if adopted is None:
                        kept.append(cls._import_part(alias.name, alias.asname))
                        continue
                    package = cls._package_name(project, adopted[0].parent)
                    part = cls._import_part(adopted[1], alias.asname)
                    if (package, part) not in available:
                        moved.setdefault(package, []).append(part)
                planned[node] = kept, moved
            yield from cls._suite_edits(source, (holder, suite), planned)
            if any(node in runtime for node in suite):
                available.update(
                    (package, part)
                    for node, (kept, moved) in planned.items()
                    for package, parts in ((node.module or "", kept), *moved.items())
                    for part in parts
                )

    @classmethod
    def _suite_edits(
        cls,
        source: str,
        block: tuple[ast.AST, Sequence[ast.stmt]],
        planned: Mapping[ast.ImportFrom, tuple[list[str], dict[str, list[str]]]],
    ) -> Iterator[p.Infra.SourceRewrite]:
        """Render the changed import statements of one suite.

        Yields:
            One edit per changed statement, or one for an emptied block.

        """
        holder, suite = block
        homes = {
            node.module: node
            for node, (kept, _moved) in planned.items()
            if kept and not node.level
        }
        pending: dict[ast.ImportFrom, list[tuple[str, list[str]]]] = {}
        extra: dict[ast.ImportFrom, set[str]] = {}
        placed: dict[str, tuple[ast.ImportFrom, int]] = {}
        for node, (kept, moved) in planned.items():
            if len(kept) == len(node.names):
                continue
            lines = pending.setdefault(node, [])
            if kept:
                lines.append(("." * node.level + (node.module or ""), kept))
            for package, parts in moved.items():
                if package in homes and homes[package] is not node:
                    extra.setdefault(homes[package], set()).update(parts)
                elif package in placed:
                    home, index = placed[package]
                    pending[home][index][1].extend(parts)
                else:
                    placed[package] = node, len(lines)
                    lines.append((package, list(parts)))
        for node, parts in extra.items():
            lines = pending.setdefault(
                node, [(node.module or "", list(planned[node][0]))]
            )
            lines[0][1].extend(parts)
        if (
            isinstance(holder, ast.If)
            and suite is holder.body
            and not holder.orelse
            and all(
                isinstance(node, ast.ImportFrom) and pending.get(node) == []
                for node in suite
            )
        ):
            yield cls._statement_edit(source, holder, ())
            return
        for node, lines in pending.items():
            yield cls._statement_edit(source, node, lines)

    @staticmethod
    def _statement_edit(
        source: str, node: ast.stmt, lines: Sequence[tuple[str, Sequence[str]]]
    ) -> p.Infra.SourceRewrite:
        """Replace one statement with rendered imports, or drop its lines.

        Returns:
            The edit of the whole statement.

        """
        begin = FlextInfraUtilitiesRopeRuntimeModules.source_offset(source, node)
        end = begin + len(ast.get_source_segment(source, node) or "")
        line = source.rfind("\n", 0, begin) + 1
        indent = source[line:begin]
        if not lines:
            newline = source.find("\n", end)
            return m.Infra.SourceRewrite(
                start=line, end=len(source) if newline < 0 else newline + 1, text=""
            )
        text = "\n".join(
            rendered
            for module, parts in lines
            for rendered in FlextInfraUtilitiesLazyInitRender.source_import_lines(
                indent, module, sorted(dict.fromkeys(parts))
            )
        )
        return m.Infra.SourceRewrite(start=line, end=end, text=text)

    @staticmethod
    def _import_part(name: str, alias: str | None) -> str:
        """Spell one imported name.

        Returns:
            The name with its declared alias.

        """
        return name if alias is None else f"{name} as {alias}"

    @staticmethod
    def _package_name(project: p.Infra.RopeProject, directory: Path) -> str:
        """Name the package that publishes the facades of its domains.

        Returns:
            The dotted package name.

        """
        return project.get_pymodule(
            project.get_folder(
                directory.relative_to(Path(project.root.real_path)).as_posix()
            )
        ).get_name()


__all__: list[str] = ["FlextInfraUtilitiesDomainReaders"]
