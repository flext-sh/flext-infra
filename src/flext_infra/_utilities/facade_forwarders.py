"""A subfacade imports its private domain inside each operation it publishes.

The module ``x.py`` publishes the private domain ``_x``. Opening it must load no
class of ``_x``, so it neither inherits them nor imports them at the top: each
published operation is a method that imports its part from the package ``_x`` and
passes the call on. Composition by MRO decides what the domain provides; this
step writes that result down as methods. A member no method can publish with the
same behavior is refused with its place and its reason.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import builtins
import re
import textwrap
from collections import defaultdict
from collections.abc import Collection, Iterator, Mapping, Sequence, Set as AbstractSet
from copy import deepcopy
from pathlib import Path
from typing import ClassVar, NamedTuple

from rope.base import ast

from flext_infra import c, m, p, r
from flext_infra._utilities import (
    FlextInfraUtilitiesLazyInitRender,
    FlextInfraUtilitiesProtectedEditLinting,
    FlextInfraUtilitiesTransformerHeader,
)
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeModulePatch,
    FlextInfraUtilitiesRopeRuntimeModules,
    FlextInfraUtilitiesRopeRuntimeRefactors,
    FlextInfraUtilitiesRopeRuntimeTypes,
)


class FlextInfraUtilitiesFacadeForwarders:
    """Write the operations a subfacade composes as methods that import on use."""

    _STEP: ClassVar[str] = "    "
    _KINDS: ClassVar[frozenset[str]] = frozenset({"staticmethod", "classmethod"})
    _KEPT: ClassVar[frozenset[str]] = frozenset({"overload", "contextmanager"})
    _NESTED: ClassVar[str] = "is a nested class"

    class _Read(NamedTuple):
        """One use of a part, with the method around it, if any."""

        node: ast.Name | ast.Attribute
        method: ast.FunctionDef | ast.AsyncFunctionDef | None
        typing_only: bool

    class _Subfacade(NamedTuple):
        """One subfacade, its private domain and what it takes from there.

        ``written`` names each method this step owns, with the part an author's
        own version calls. ``imports`` holds the import item of each part by
        bound name, and ``holders`` the names bound to the domain package itself.
        ``shift`` counts the lines composition put above the author's own.
        """

        module: p.Infra.RopeSourceModule
        owner: p.Infra.RopeSourceClass
        shift: int
        path: Path
        domain: Path
        package: str
        bases: tuple[p.Infra.RopeSourceClass, ...]
        written: Mapping[str, str | None]
        imports: Mapping[str, str]
        holders: frozenset[str]
        reads: tuple[FlextInfraUtilitiesFacadeForwarders._Read, ...]

    @classmethod
    def facade_published_names(
        cls, project: p.Infra.RopeProject, location: tuple[Path, Path, str]
    ) -> p.Result[frozenset[str]]:
        """Read every name a subfacade answers for before it is composed again.

        Returns:
            The names, inherited ones included, or the uses of its domain that
            its author must move, at their lines in the authored source.

        """
        target = cls._subfacade(project, location)
        misplaced = cls._misplaced(target)
        if misplaced:
            return r[frozenset[str]].fail("\n".join(misplaced))
        return r[frozenset[str]].ok(frozenset(target.owner.get_attributes()))

    @classmethod
    def facade_forwarder_source(
        cls,
        project: p.Infra.RopeProject,
        location: tuple[Path, Path, str],
        *,
        published: AbstractSet[str],
    ) -> p.Result[str]:
        """Replace the composed domain of one subfacade by methods.

        ``location`` is the subfacade, its domain and its class. ``published``
        holds the names it answered for before composition.

        Returns:
            The rewritten source, or every member no method can publish. Only a
            refusal is a failure: a defect of the formatter is raised.

        """
        target = cls._subfacade(project, location)
        module, imports = target.module, target.imports
        if not (target.bases or target.written or imports or target.holders):
            return r[str].ok(module.source_code)
        methods, needed, refusals = cls._methods(project, target, published)
        refusals += cls._misplaced(target)
        if refusals:
            return r[str].fail("\n".join(sorted(set(refusals))))
        needed |= {
            root.id: (target.package, imports[root.id], False)
            for node, method, typing_only in target.reads
            if typing_only and method is None
            for root in (node.value if isinstance(node, ast.Attribute) else node,)
            if isinstance(root, ast.Name)
        }
        source = FlextInfraUtilitiesRopeRuntimeRefactors.content_change(
            FlextInfraUtilitiesRopeRuntimeTypes.require_file_resource(
                module.get_resource(), location[2]
            ),
            module.source_code,
            [
                *cls._without_bases(target),
                *cls._without_top_imports(target),
                *cls._moved_imports(target),
                *cls._replaced_methods(target, methods),
            ],
        ).new_contents
        for provider, item, running in needed.values():
            source = FlextInfraUtilitiesTransformerHeader.ensure_alias_import(
                source, provider, item, runtime_required=running
            )
        generated = source.startswith(c.Infra.AUTOGEN_MARKER)
        return r[str].ok(
            FlextInfraUtilitiesProtectedEditLinting.normalize_source(
                Path(project.root.real_path),
                target.path,
                source,
                before_source=None if generated else module.source_code,
            ).unwrap()
        )

    @classmethod
    def facade_imports_on_use(
        cls, project: p.Infra.RopeProject, location: tuple[Path, Path, str]
    ) -> bool:
        """Tell whether an earlier run already lowered a subfacade.

        Returns:
            Whether one of its methods has the form this step writes.

        """
        return None in cls._subfacade(project, location).written.values()

    @classmethod
    def _subfacade(
        cls, project: p.Infra.RopeProject, location: tuple[Path, Path, str]
    ) -> _Subfacade:
        """Read one subfacade from the bound source view.

        Returns:
            Its class and every use of its domain.

        Raises:
            TypeError: The module declares no such class.

        """
        facade, domain, owner_name = location
        types = FlextInfraUtilitiesRopeRuntimeTypes
        module = types.require_source_module(
            project.get_pymodule(
                FlextInfraUtilitiesRopeRuntimeModules.file_resource_at(project, facade)
            )
        )
        owner = module.get_attributes()[owner_name].get_object()
        if not types.py_class(owner):
            message = f"{facade}: {owner_name} is no source class"
            raise TypeError(message)
        package = f"{module.get_name().rpartition('.')[0]}.{domain.name}"
        imports, holders = cls._part_imports(module, package)
        return cls._Subfacade(
            module,
            owner,
            cls._shift(owner, facade),
            facade,
            domain,
            package,
            tuple(
                base
                for base in owner.get_superclasses()
                if types.py_class(base) and cls._declared_in(base, domain)
            ),
            cls._written(owner, package, imports),
            imports,
            holders,
            tuple(cls._reads(module.get_ast(), {*imports, *holders})),
        )

    @staticmethod
    def _shift(owner: p.Infra.RopeSourceClass, facade: Path) -> int:
        """Measure how far composition moved a class body from the file on disk.

        Returns:
            The lines it added above the body, none for a class only planned.

        """
        if not facade.is_file():
            return 0
        written = FlextInfraUtilitiesRopeRuntimeModules.build_string_module(
            None, facade.read_text(encoding=c.DEFAULT_ENCODING)
        )
        return next(
            (
                owner.get_ast().body[-1].lineno - item.body[-1].lineno
                for item in written.get_ast().body
                if isinstance(item, ast.ClassDef) and item.name == owner.get_name()
            ),
            0,
        )

    @staticmethod
    def _site(target: _Subfacade, path: Path, line: int) -> str:
        """Place one finding where its author reads it.

        Returns:
            The file with the line it has on disk.

        """
        return f"{path}:{line - target.shift if path == target.path else line}"

    # -- what the subfacade publishes -------------------------------------------------

    @classmethod
    def _methods(
        cls,
        project: p.Infra.RopeProject,
        target: _Subfacade,
        published: AbstractSet[str],
    ) -> tuple[list[str], dict[str, tuple[str | None, str, bool]], list[str]]:
        """Write one method for each member the subfacade answers for.

        Lowering never changes the public surface: an operation that a subfacade
        with methods of its own never published stays inside the domain.

        Returns:
            The methods, the imports their signatures need and the refusals.

        """
        supplied = cls._supplied(target)
        composed = not cls._functions(target.owner)
        children = cls._children(project)
        receivers = [target.owner, *cls._facade_heirs(target.owner, children)]
        readers = cls._own_reads(target, receivers)
        refusals = [
            f"{cls._site(target, target.path, item.lineno)}:"
            f" {target.owner.get_name()}.{item.name}"
            " publishes a member its domain no longer provides"
            for item in cls._functions(target.owner)
            if item.name in target.written.keys() - supplied.keys()
        ]
        refusals.extend(cls._extended_parts(target, children))
        methods: list[str] = []
        needed: dict[str, tuple[str | None, str, bool]] = {}
        for name, holder in supplied.items():
            reason: str | None = None
            if name.startswith("_"):
                if name in readers:
                    reason = f"is private and {readers[name]}"
            elif composed or name in published:
                part, reason = cls._elected_part(target, name, holder, receivers)
                if reason == cls._NESTED:
                    reason += cls._read_at(project, target, name)
                signature = cls._signature_imports(target, name, holder, needed)
                if reason is None and isinstance(signature, str):
                    reason = signature
                if reason is None and not isinstance(signature, str):
                    methods.append(cls._rendered(target, name, holder, part))
                    needed |= {
                        key: (*value[:2], value[2] or needed.get(key, value)[2])
                        for key, value in signature.items()
                    }
            if reason is not None:
                refusals.append(cls._refused_member(holder, name, reason))
        return methods, needed, refusals

    @staticmethod
    def _part_names(target: _Subfacade) -> AbstractSet[int]:
        """Find the nodes that name a part, imported at the top or on use.

        Returns:
            The identity of each node.

        """
        body = tuple(ast.walk(target.owner.get_ast()))
        imported = target.imports.keys() | {
            alias.asname or alias.name
            for node in body
            if isinstance(node, ast.ImportFrom) and node.module == target.package
            for alias in node.names
        }
        return {
            id(node)
            for node in body
            if (isinstance(node, ast.Name) and node.id in imported)
            or (
                isinstance(node, ast.Attribute)
                and isinstance(node.value, ast.Name)
                and node.value.id in target.holders
            )
        }

    @classmethod
    def _supplied(cls, target: _Subfacade) -> Mapping[str, p.Infra.RopeSourceClass]:
        """Elect the domain class that answers for each inherited member.

        Returns:
            The declaring class by member name, in the order of the sources.

        """
        defined = target.owner.get_scope().get_defined_names()
        own = defined.keys() - target.written.keys()
        answers: dict[str, p.Infra.RopeSourceClass] = {}
        for ancestor in target.owner.get_mro()[1:]:
            if FlextInfraUtilitiesRopeRuntimeTypes.py_class(ancestor):
                for name in ancestor.get_scope().get_defined_names():
                    if name not in own:
                        answers.setdefault(name, ancestor)
        # The next run composes the bases again, perhaps in another order.
        return dict(
            sorted(
                (
                    (name, holder)
                    for name, holder in answers.items()
                    if cls._declared_in(holder, target.domain)
                    and (not name.startswith("__") or cls._functions(holder, name))
                ),
                key=lambda item: (
                    cls._declaring_path(item[1]),
                    cls._member_line(item[1], item[0]),
                ),
            )
        )

    @classmethod
    def _elected_part(
        cls,
        target: _Subfacade,
        name: str,
        holder: p.Infra.RopeSourceClass,
        receivers: Sequence[p.Infra.RopeSourceClass],
    ) -> tuple[p.Infra.RopeSourceClass, str | None]:
        """Choose the part whose method behaves as the inherited one did.

        A forwarded class method receives the part instead of the subfacade, so
        every member it reads through its class must be the same on both.

        Returns:
            The part, with the reason no method can publish the member.

        """
        found = holder.get_attributes()[name]
        part = next(
            (base for base in target.bases if base.get_attributes().get(name) is found),
            holder,
        )
        shape = cls._shape(holder, name)
        if shape is not None:
            return part, shape
        facade = target.owner.get_name()
        called = target.written.get(name)
        if called is not None:
            chosen = target.module.get_attributes()[called].get_object()
            if chosen.get_attributes().get(name) is not found:
                return part, f"is not the {name} that {facade} calls"
            if cls._signatures(target.owner, name) != cls._signatures(holder, name):
                return part, f"has another signature in {facade}"
        reads = cls._class_reads(part, name)
        if reads is None:
            return part, "uses the class it is called on"
        members, own = part.get_attributes(), target.owner.get_attributes()
        for read in sorted(reads):
            same = {None, members[read]}
            if read in target.written:
                same.add(own[read])
            for receiver in receivers:
                if receiver.get_attributes().get(read) not in same:
                    line = cls._member_line(receiver, read)
                    site = cls._site(target, cls._declaring_path(receiver), line)
                    return part, (
                        f"reads {read}, which {receiver.get_name()} overrides at {site}"
                    )
        return part, None

    @classmethod
    def _signatures(cls, holder: p.Infra.RopeSourceClass, name: str) -> list[str]:
        """State how a caller reaches one operation, overloads included.

        Returns:
            Each declaration without its body, its marks and its class receiver.

        """
        found: list[str] = []
        for declared in cls._functions(holder, name):
            method = cls._without_receiver(declared)
            method.body.clear()
            method.decorator_list.clear()
            found.append(ast.dump(method))
        return found

    @classmethod
    def _without_receiver(
        cls, declared: ast.FunctionDef | ast.AsyncFunctionDef
    ) -> ast.FunctionDef | ast.AsyncFunctionDef:
        """Copy a function as its callers see it.

        Returns:
            The copy, without the class a class method receives.

        """
        method = deepcopy(declared)
        if "classmethod" in {cls._mark(item) for item in method.decorator_list}:
            (method.args.posonlyargs or method.args.args).pop(0)
        return method

    @classmethod
    def _shape(cls, holder: p.Infra.RopeSourceClass, name: str) -> str | None:
        """Explain why the declaration of a member is no forwardable function.

        Returns:
            The reason, or ``None`` for a static or a class method.

        """
        statements = cls._functions(holder, name)
        if not statements:
            nested = any(
                isinstance(item, ast.ClassDef) and item.name == name
                for item in holder.get_ast().body
            )
            return cls._NESTED if nested else "is a class attribute"
        marks = {
            cls._mark(item)
            for each in statements
            for item in each.decorator_list
            if not cls._opens_context(holder, item)
        }
        if marks & {"property", "cached_property", "setter", "getter", "deleter"}:
            return "is a property"
        if not marks & cls._KINDS:
            return "is an instance method"
        other = marks - cls._KINDS - cls._KEPT - {"override"}
        return f"is decorated with {', '.join(sorted(other))}" if other else None

    @classmethod
    def _opens_context(
        cls, holder: p.Infra.RopeSourceClass, decorator: ast.expr
    ) -> bool:
        """Recognize a decorator that only runs the call inside a context manager.

        The part keeps it, so the call passed on to the part runs inside as well.

        Returns:
            Whether the decorator calls a ``contextmanager`` function.

        """
        if not isinstance(decorator, ast.Call):
            return False
        made = FlextInfraUtilitiesRopeRuntimeModules.resolve_symbol(
            holder.get_module().get_scope(), decorator.func
        )
        function = None if made is None else made.get_object()
        return FlextInfraUtilitiesRopeRuntimeTypes.py_function(
            function
        ) and "contextmanager" in {
            cls._mark(item) for item in function.get_ast().decorator_list
        }

    @staticmethod
    def _read_at(project: p.Infra.RopeProject, target: _Subfacade, name: str) -> str:
        """Name each place outside the domain that reads one member.

        Returns:
            The files and lines, as the end of a refusal.

        """
        sites = [
            f"{path}:{node.lineno}"
            for item in project.get_python_files()
            for path in (Path(item.real_path),)
            if path != target.path
            and not path.is_relative_to(target.domain)
            and name in project.source_text(path)
            for node in ast.walk(project.get_pymodule(item).get_ast())
            if isinstance(node, ast.Attribute) and node.attr == name
        ]
        return f", read at {', '.join(sites)}" if sites else ""

    @staticmethod
    def _mark(decorator: ast.expr) -> str:
        """Name a decorator by the last part of its route.

        Returns:
            The bare name, without its owner and its arguments.

        """
        called = decorator.func if isinstance(decorator, ast.Call) else decorator
        return ast.unparse(called).rpartition(".")[2]

    @staticmethod
    def _functions(
        holder: p.Infra.RopeSourceClass, name: str | None = None
    ) -> list[ast.FunctionDef | ast.AsyncFunctionDef]:
        """Read the functions a class body declares, overloads included.

        Returns:
            Each function, or only those of one name, in source order.

        """
        return [
            item
            for item in holder.get_ast().body
            if isinstance(item, ast.FunctionDef | ast.AsyncFunctionDef)
            and name in {None, item.name}
        ]

    @staticmethod
    def _declaring_path(holder: p.Infra.RopeSourceClass) -> Path:
        """Name the file that declares a class.

        Returns:
            Its absolute path.

        """
        return Path(
            FlextInfraUtilitiesRopeRuntimeTypes.require_file_resource(
                holder.get_module().get_resource(), holder.get_name()
            ).real_path
        )

    @classmethod
    def _refused_member(
        cls, holder: p.Infra.RopeSourceClass, name: str, reason: str
    ) -> str:
        """Place one refused member.

        Returns:
            Its file, line, class, name and reason.

        """
        return (
            f"{cls._declaring_path(holder)}:{cls._member_line(holder, name)}:"
            f" {holder.get_name()}.{name} {reason}"
        )

    @classmethod
    def _member_line(cls, holder: p.Infra.RopeSourceClass, name: str) -> int:
        """Locate one member in the file that declares it.

        Returns:
            The line of its function, or of the binding of any other member.

        """
        functions = cls._functions(holder, name)
        if functions:
            return functions[-1].lineno
        _module, line = holder.get_attributes()[name].get_definition_location()
        return line or 0

    @classmethod
    def _own_reads(
        cls,
        target: _Subfacade,
        holders: Sequence[p.Infra.RopeSourceClass],
    ) -> Mapping[str, str]:
        """Name every attribute the authored bodies of some classes read.

        What a body reads from a part itself, it keeps reading there.

        Returns:
            The reading class and its place by attribute name.

        """
        parts = cls._part_names(target)
        return {
            node.attr: (
                f"{holder.get_name()} reads it at "
                f"{cls._site(target, cls._declaring_path(holder), node.lineno)}"
            )
            for holder in holders
            for item in holder.get_ast().body
            if holder is not target.owner
            or getattr(item, "name", None) not in target.written
            for node in ast.walk(item)
            if isinstance(node, ast.Attribute) and id(node.value) not in parts
        }

    # -- the classes around the domain ------------------------------------------------

    @classmethod
    def _extended_parts(
        cls,
        target: _Subfacade,
        children: Mapping[int, Sequence[p.Infra.RopeSourceClass]],
    ) -> Iterator[str]:
        """Find the authored classes that inherit a part from outside its domain.

        A generated facade only lists what its next generation writes again.

        Yields:
            One refusal for each such class.

        """
        for part in target.owner.get_mro()[1:]:
            if not (
                FlextInfraUtilitiesRopeRuntimeTypes.py_class(part)
                and cls._declared_in(part, target.domain)
            ):
                continue
            origin = cls._declaring_path(part)
            for heir in children[id(part)]:
                if (
                    heir is not target.owner
                    and not cls._declared_in(heir, target.domain)
                    and not heir.get_module().source_code.startswith(
                        c.Infra.AUTOGEN_MARKER
                    )
                ):
                    yield (
                        f"{origin}:{part.get_ast().lineno}: {part.get_name()}"
                        f" is extended by {heir.get_name()}, outside its domain"
                    )

    @staticmethod
    def _declared_in(candidate: p.Infra.RopePyObject, domain: Path) -> bool:
        """Whether a source class is declared inside the domain package.

        Returns:
            True when its module belongs to the domain.

        """
        if not FlextInfraUtilitiesRopeRuntimeTypes.py_class(candidate):
            return False
        origin = candidate.get_module().get_resource()
        return origin is not None and Path(origin.real_path).is_relative_to(domain)

    @classmethod
    def _class_reads(
        cls, part: p.Infra.RopeSourceClass, method: str
    ) -> AbstractSet[str] | None:
        """Name the members a part operation reads through its class.

        A class method reached through ``cls`` reads its own members too.

        Returns:
            The members read, none for a static method, or ``None`` when the
            operation uses the class itself: its identity, its state or the
            next class of the hierarchy.

        """
        members = part.get_attributes()
        pending, reads = [method], set[str]()
        while pending:
            target = members[pending.pop()].get_object()
            if (
                not isinstance(target, p.Infra.RopeSourceFunction)
                or target.get_kind() != "classmethod"
            ):
                continue
            taken = cls._receiver_reads(target)
            if any(name not in members or name.endswith("__") for name in taken):
                return None
            pending.extend(taken - reads)
            reads |= taken
        return reads

    @staticmethod
    def _receiver_reads(function: p.Infra.RopeSourceFunction) -> AbstractSet[str]:
        """Name what a class method takes from the class it receives.

        Returns:
            Each attribute read, with an empty name when the body uses the class
            itself or the next class of the hierarchy.

        """
        nodes = tuple(ast.walk(function.get_ast()))
        routes = {
            id(item.value): item.attr
            for item in nodes
            if isinstance(item, ast.Attribute) and isinstance(item.ctx, ast.Load)
        }
        _role, receiver = function.get_parameter_layout()[0]
        return {
            routes.get(id(item), "") if item.id == receiver else ""
            for item in nodes
            if isinstance(item, ast.Name) and item.id in {receiver, "super"}
        }

    @classmethod
    def _children(
        cls, project: p.Infra.RopeProject
    ) -> Mapping[int, Sequence[p.Infra.RopeSourceClass]]:
        """Read which project classes extend each class directly.

        A class may extend another one under any alias, so no spelling of the
        name selects the sources.

        Returns:
            The direct subclasses by the identity of their base.

        """
        types = FlextInfraUtilitiesRopeRuntimeTypes
        children: defaultdict[int, list[p.Infra.RopeSourceClass]] = defaultdict(list)
        for resource in project.get_python_files():
            module = types.require_source_module(project.get_pymodule(resource))
            pending = list(module.get_scope().get_scopes())
            while pending:
                scope = pending.pop()
                pending.extend(scope.get_scopes())
                if types.py_class(scope.pyobject):
                    for base in scope.pyobject.get_superclasses():
                        children[id(base)].append(scope.pyobject)
        return children

    @staticmethod
    def _facade_heirs(
        owner: p.Infra.RopeSourceClass,
        children: Mapping[int, Sequence[p.Infra.RopeSourceClass]],
    ) -> Collection[p.Infra.RopeSourceClass]:
        """Find every project class that inherits the subfacade.

        Returns:
            Its descendants, each one once.

        """
        found: dict[int, p.Infra.RopeSourceClass] = {}
        pending = [owner]
        while pending:
            for item in children[id(pending.pop())]:
                if id(item) not in found:
                    found[id(item)] = item
                    pending.append(item)
        return found.values()

    # -- the text of one method -------------------------------------------------------

    @classmethod
    def _signature_imports(
        cls,
        target: _Subfacade,
        name: str,
        holder: p.Infra.RopeSourceClass,
        taken: Mapping[str, tuple[str | None, str, bool]],
    ) -> Mapping[str, tuple[str | None, str, bool]] | str:
        """Find the import behind each name the signature of an operation reads.

        ``taken`` holds what the operations before it already import.

        Returns:
            The provider, the import item and whether running code reads it, by
            bound name; or the reason a name cannot be imported.

        """
        origin = holder.get_module()
        bound = {
            alias.asname or alias.name.partition(".")[0]: (
                node.module if isinstance(node, ast.ImportFrom) else None,
                ast.unparse(alias),
            )
            for statement in origin.get_ast().body
            for node in (
                statement,
                *(statement.body if isinstance(statement, ast.If) else ()),
            )
            if isinstance(node, c.Infra.AST_IMPORT_TYPES)
            for alias in node.names
        }
        needed: dict[str, tuple[str | None, str, bool]] = {}
        for statement in cls._functions(holder, name):
            own = {
                item.name
                for item in statement.type_params
                if isinstance(item, c.Infra.AST_TYPE_PARAM_TYPES)
            }
            defaults = [*statement.args.defaults, *statement.args.kw_defaults]
            running = {
                read.id
                for item in (*defaults, *cls._kept_marks(statement))
                if item is not None
                for read in ast.walk(item)
                if isinstance(read, ast.Name)
            }
            annotations = [
                item.annotation
                for item in ast.walk(statement.args)
                if isinstance(item, ast.arg) and item.annotation is not None
            ]
            typed = {
                read.id
                for item in (*annotations, statement.returns, *statement.type_params)
                if item is not None
                for read in ast.walk(item)
                if isinstance(read, ast.Name)
            }
            for read in sorted((running | typed) - own):
                declared = origin.get_attributes().get(read)
                if read not in bound:
                    if (
                        declared is None
                        and hasattr(builtins, read)
                        and read not in holder.get_scope().get_defined_names()
                    ):
                        continue
                    return f"has {read} in its signature, declared only in its module"
                if taken.get(read, bound[read])[:2] != bound[read]:
                    return f"has {read} in its signature, another name in another part"
                known = target.module.get_attributes().get(read)
                if known is not None and not (
                    declared is not None
                    and FlextInfraUtilitiesRopeRuntimeModules.same_name(known, declared)
                ):
                    return f"has {read} in its signature, another name in the subfacade"
                if read in running and f"{bound[read][0]}.".startswith(
                    f"{target.package}."
                ):
                    return f"has {read} in its signature, which would load the domain"
                needed[read] = (
                    *bound[read],
                    read in running or needed.get(read, (None, "", False))[2],
                )
        return needed

    @classmethod
    def _kept_marks(
        cls, statement: ast.FunctionDef | ast.AsyncFunctionDef
    ) -> list[ast.expr]:
        """Select the decorators the published method needs as well.

        Returns:
            The overload and context manager marks.

        """
        marks = statement.decorator_list
        return [item for item in marks if cls._mark(item) in cls._KEPT]

    @classmethod
    def _rendered(
        cls,
        target: _Subfacade,
        name: str,
        holder: p.Infra.RopeSourceClass,
        part: p.Infra.RopeSourceClass,
    ) -> str:
        """Write the methods that publish one operation.

        Returns:
            The overload signatures and the method that passes the call on.

        """
        texts: list[str] = []
        for declared in cls._functions(holder, name):
            method = cls._without_receiver(declared)
            marks = {cls._mark(item): item for item in cls._kept_marks(method)}
            method.decorator_list = [
                *([marks["overload"]] if "overload" in marks else ()),
                ast.Name("staticmethod", ast.Load()),
                *([marks["contextmanager"]] if "contextmanager" in marks else ()),
            ]
            if "overload" not in marks:
                yields = any(
                    isinstance(item, ast.Yield | ast.YieldFrom)
                    for item in ast.walk(declared)
                )
                if yields and isinstance(method, ast.AsyncFunctionDef):
                    # An async generator is read, not awaited.
                    fields = {field: getattr(method, field) for field in method._fields}
                    method = ast.copy_location(ast.FunctionDef(**fields), method)
                document = ast.get_docstring(declared)
                provider = part.get_name()
                plain, bound = cls._forms(method, provider, marks.keys())
                # The formatter only breaks a call after its opening parenthesis.
                head = 2 * cls._STEP + ast.unparse(plain[0]).partition("(")[0] + "()"
                fits = len(head) <= FlextInfraUtilitiesLazyInitRender.lazy_init_width()
                method.body = [
                    *cls._document(document, keep="contextmanager" in marks),
                    ast.ImportFrom(target.package, [ast.alias(provider)], 0),
                    *(plain if fits else bound),
                ]
            texts.append(ast.unparse(method))
        return "".join(f"\n{textwrap.indent(text, cls._STEP)}\n" for text in texts)

    @classmethod
    def _document(cls, text: str | None, *, keep: bool) -> list[ast.stmt]:
        """Copy the docstring of an operation as its method can state it.

        The method raises and yields nothing itself: the part does.

        Returns:
            The docstring statement, none when the operation has none.

        """
        if text is None:
            return []
        text = re.sub(r"\n+Raises:\n(?:[ \t]+[^\n]*\n?|\n)*", "\n\n", text).rstrip()
        if not keep:
            text = re.sub(r"(?m)^Yields:$", "Returns:", text)
        if "\n" in text:
            text += "\n"
        # The unparser keeps docstring lines as they are, so they bring their indent.
        text = text.replace("\n", f"\n{cls._STEP}")
        return [ast.Expr(ast.Constant(text))]

    @staticmethod
    def _free(method: ast.FunctionDef | ast.AsyncFunctionDef, name: str) -> str:
        """Choose a local name that hides no parameter of a method.

        Returns:
            The name, with a suffix when a parameter already has it.

        """
        taken = {
            item.arg for item in ast.walk(method.args) if isinstance(item, ast.arg)
        }
        return f"{name}_part" if name in taken else name

    @classmethod
    def _forms(
        cls,
        method: ast.FunctionDef | ast.AsyncFunctionDef,
        part: str,
        marks: Collection[str],
    ) -> tuple[list[ast.stmt], list[ast.stmt]]:
        """Write the call of a part directly and through a short local name.

        Returns:
            The direct call, and the one for a name that fills the line.

        """
        domain = cls._free(method, "domain")
        bound = ast.Assign([ast.Name(domain, ast.Store())], ast.Name(part, ast.Load()))
        # The unparser reads the line of every statement.
        return [ast.fix_missing_locations(cls._passed_on(method, part, marks))], [
            ast.fix_missing_locations(bound),
            ast.fix_missing_locations(cls._passed_on(method, domain, marks)),
        ]

    @classmethod
    def _passed_on(
        cls,
        method: ast.FunctionDef | ast.AsyncFunctionDef,
        part: str,
        marks: Collection[str],
    ) -> ast.stmt:
        """Pass every parameter of a method on to the part's own method.

        Returns:
            The statement that ends the method.

        """
        given = method.args

        def value(item: ast.arg) -> ast.expr:
            return ast.Name(item.arg, ast.Load())

        rest = [ast.Starred(value(given.vararg), ast.Load())] if given.vararg else []
        call = ast.Call(
            ast.Attribute(ast.Name(part, ast.Load()), method.name, ast.Load()),
            [*map(value, (*given.posonlyargs, *given.args)), *rest],
            [
                *(ast.keyword(item.arg, value(item)) for item in given.kwonlyargs),
                *([ast.keyword(None, value(given.kwarg))] if given.kwarg else ()),
            ],
        )
        if "contextmanager" in marks:
            opened = cls._free(method, "opened")
            return ast.With(
                [ast.withitem(call, ast.Name(opened, ast.Store()))],
                [ast.Expr(ast.Yield(ast.Name(opened, ast.Load())))],
            )
        result = ast.Await(call) if isinstance(method, ast.AsyncFunctionDef) else call
        returns = method.returns
        nothing = isinstance(returns, ast.Constant) and returns.value is None
        return ast.Expr(result) if nothing else ast.Return(result)

    @classmethod
    def _written(
        cls, owner: p.Infra.RopeSourceClass, package: str, imports: Mapping[str, str]
    ) -> Mapping[str, str | None]:
        """Recognize the methods an earlier run of this step wrote.

        Only the exact form counts: one import of one part, then the call of its
        method of the same name with every parameter passed on unchanged. An
        author writes the same method with the import at the top.

        Returns:
            The part each authored one calls by method name, ``None`` for a
            written one; each run writes them again from the current part.

        """
        found: dict[str, str | None] = {}
        for item in cls._functions(owner):
            marks = {cls._mark(mark) for mark in item.decorator_list}
            parts: Mapping[str, str | None]
            match item.body[ast.get_docstring(item) is not None :]:
                case [
                    ast.ImportFrom(module=provider, names=[ast.alias(name=part)]),
                    *body,
                ] if provider == package:
                    parts = {part: None}
                case body:
                    parts = {part: part for part in imports}
            text = [*map(ast.dump, body)]
            for part, called in parts.items():
                if marks <= cls._KINDS | cls._KEPT and any(
                    text == [*map(ast.dump, form)]
                    for form in cls._forms(item, part, marks)
                ):
                    found[item.name] = called
        return found

    # -- the edits of the subfacade ---------------------------------------------------

    @staticmethod
    def _part_imports(
        module: p.Infra.RopeSourceModule, package: str
    ) -> tuple[Mapping[str, str], frozenset[str]]:
        """Read the names the module binds to its domain while it loads.

        Returns:
            The import item of each part by bound name, and the names bound to
            the domain package itself.

        """
        parent, _, leaf = package.rpartition(".")
        items: dict[str, str] = {}
        holders: set[str] = set()
        for node in module.get_ast().body:
            if not isinstance(node, ast.ImportFrom) or node.level or not node.module:
                continue
            for alias in node.names:
                bound = alias.asname or alias.name
                if node.module == parent and alias.name == leaf:
                    holders.add(bound)
                elif f"{node.module}.".startswith(f"{package}."):
                    items[bound] = ast.unparse(alias)
        return items, frozenset(holders)

    @classmethod
    def _reads(
        cls,
        node: ast.AST,
        names: AbstractSet[str],
        method: ast.FunctionDef | ast.AsyncFunctionDef | None = None,
        *,
        typing_only: bool = False,
    ) -> Iterator[_Read]:
        """Find every use of some module names and the method that holds it.

        Yields:
            Each name, or the attribute read from it.

        """
        for field, value in ast.iter_fields(node):
            for child in value if isinstance(value, list) else [value]:
                if not isinstance(child, ast.AST):
                    continue
                quiet = typing_only or field in {"annotation", "returns", "type_params"}
                inner = method
                if (
                    method is None
                    and field == "body"
                    and isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
                ):
                    inner = node
                match child:
                    case ast.Name(id=name) | ast.Attribute(value=ast.Name(id=name)) if (
                        name in names
                    ):
                        yield cls._Read(child, inner, quiet)
                    case _:
                        yield from cls._reads(child, names, inner, typing_only=quiet)

    @classmethod
    def _misplaced(cls, target: _Subfacade) -> list[str]:
        """Refuse the uses of a part that no import inside a method can serve.

        Returns:
            One reason for each use while the module loads, and for each use of
            the domain package other than a method that reads a part from it.

        """
        bases = {id(item) for item in target.owner.get_ast().bases}
        found: list[str] = []
        for node, method, typing_only in target.reads:
            root = node.value if isinstance(node, ast.Attribute) else node
            held = isinstance(root, ast.Name) and root.id in target.holders
            if held and (node is root or (method is None and typing_only)):
                reason = "uses the domain package as an object"
            elif method is None and not typing_only and id(node) not in bases:
                reason = "is read while the subfacade loads"
            else:
                continue
            site = cls._site(target, target.path, node.lineno)
            found.append(f"{site}: {ast.unparse(node)} {reason}")
        return found

    @classmethod
    def _moved_imports(cls, target: _Subfacade) -> Iterator[p.Infra.SourceRewrite]:
        """Import inside each authored method the parts its body reads.

        Yields:
            The import of each method and each part read by its own name.

        """
        lines = target.module.lines
        items: defaultdict[int, set[str]] = defaultdict(set)
        methods: dict[int, ast.FunctionDef | ast.AsyncFunctionDef] = {}
        for node, method, _typing_only in target.reads:
            if method is None or method.name in target.written:
                continue
            root = node.value if isinstance(node, ast.Attribute) else node
            if not isinstance(root, ast.Name):
                continue
            methods[id(method)] = method
            if root.id in target.holders and isinstance(node, ast.Attribute):
                items[id(method)].add(node.attr)
                text = lines.get_line(root.lineno).encode(c.DEFAULT_ENCODING)
                start = lines.get_line_start(root.lineno) + len(
                    text[: root.col_offset].decode(c.DEFAULT_ENCODING)
                )
                yield m.Infra.SourceRewrite(
                    start=start, end=start + len(root.id) + 1, text=""
                )
            else:
                items[id(method)].add(target.imports[root.id])
        for key, method in methods.items():
            first = method.body[ast.get_docstring(method) is not None]
            marks = getattr(first, "decorator_list", ())
            offset = lines.get_line_start(min(item.lineno for item in (first, *marks)))
            yield m.Infra.SourceRewrite(
                start=offset,
                end=offset,
                text=(
                    f"{' ' * first.col_offset}from {target.package}"
                    f" import {', '.join(sorted(items[key]))}\n\n"
                ),
            )

    @staticmethod
    def _without_top_imports(target: _Subfacade) -> Iterator[p.Infra.SourceRewrite]:
        """Remove the imports that load the domain with the module.

        Yields:
            One removal for each import statement, keeping its other names.

        """
        removal = FlextInfraUtilitiesRopeModulePatch.statement_removal
        for node in target.module.get_ast().body:
            if not isinstance(node, ast.ImportFrom) or node.level or not node.module:
                continue
            if f"{node.module}.".startswith(f"{target.package}."):
                yield removal(target.module, node)
                continue
            kept = [
                alias
                for alias in node.names
                if (alias.asname or alias.name) not in target.holders
            ]
            if len(kept) < len(node.names):
                text = f"{ast.unparse(ast.ImportFrom(node.module, kept, 0))}\n"
                yield removal(target.module, node, text=text if kept else "")

    @staticmethod
    def _without_bases(target: _Subfacade) -> Iterator[p.Infra.SourceRewrite]:
        """Drop the parts from the bases of the subfacade.

        Yields:
            The edit of its base list, none when it inherits no part.

        """
        if not target.bases:
            return
        source = target.module.source_code
        layout = target.module.get_source_binding_index().class_layout(
            target.owner.get_scope()
        )
        if layout.arguments_region is None:
            return
        start, end = layout.arguments_region
        kept = [
            source[first:last]
            for (first, last), binding in layout.base_bindings
            if binding is None or binding.get_object() not in target.bases
        ]
        kept.extend(source[first:last] for first, last in layout.keywords)
        yield m.Infra.SourceRewrite(
            start=start - 1, end=end + 1, text=f"({', '.join(kept)})" if kept else ""
        )

    @classmethod
    def _replaced_methods(
        cls, target: _Subfacade, methods: Sequence[str]
    ) -> Iterator[p.Infra.SourceRewrite]:
        """Write the published methods at the end of the class.

        Yields:
            The removal of the previous ones, then the current ones.

        """
        for item in cls._functions(target.owner):
            if item.name in target.written:
                yield FlextInfraUtilitiesRopeModulePatch.statement_removal(
                    target.module, item
                )
        node = target.owner.get_ast()
        source = target.module.source_code
        end = min(
            target.module.lines.get_line_end(node.end_lineno or node.lineno) + 1,
            len(source),
        )
        yield m.Infra.SourceRewrite(start=end, end=end, text="".join(methods))


__all__: list[str] = ["FlextInfraUtilitiesFacadeForwarders"]
