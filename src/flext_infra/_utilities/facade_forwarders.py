"""A domain facade inherits the operation its part declares, never repeats it.

The module ``x.py`` publishes the private domain ``_x`` by native MRO. A facade
method whose only statement returns the same call on a part adds a second
declaration of one operation. Rope renames the part's method to the published
name, then the facade method is retired, so composition alone publishes the
operation. A method whose retirement would change a call stays authored.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Collection, Iterator, Mapping, Sequence, Set as AbstractSet
from copy import deepcopy
from itertools import groupby
from pathlib import Path

from rope.base import ast, simplify

from flext_infra import c, m, p, r
from flext_infra._utilities import FlextInfraUtilitiesFacadeComponents
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeAst,
    FlextInfraUtilitiesRopeModulePatch,
    FlextInfraUtilitiesRopeRuntime,
    FlextInfraUtilitiesRopeRuntimeModules,
    FlextInfraUtilitiesRopeRuntimeRefactors,
    FlextInfraUtilitiesRopeRuntimeTypes,
)


class FlextInfraUtilitiesFacadeForwarders:
    """Retire the facade methods that only repeat a call to a domain part."""

    @classmethod
    def facade_forwarder_sources(
        cls,
        project: p.Infra.RopeProject,
        facade: Path,
        domain: Path,
        owner_name: str,
    ) -> p.Result[Mapping[Path, str]]:
        """Plan the next step that lets the parts publish the forwarded names.

        Each step renames one part method, or retires every facade method once
        no rename is left. The caller binds a step before it asks for the next.

        Returns:
            Each changed source, no source when nothing is forwarded, or the
            first published name its part cannot take once no other rename is
            left to free it.

        """
        result_type = r[Mapping[Path, str]]
        module = FlextInfraUtilitiesRopeRuntimeTypes.require_source_module(
            project.get_pymodule(
                FlextInfraUtilitiesRopeRuntimeModules.file_resource_at(project, facade)
            )
        )
        owner = module.get_attributes()[owner_name].get_object()
        if not FlextInfraUtilitiesRopeRuntimeTypes.py_class(owner):
            return result_type.ok({})
        forwarders = cls._forwarders(project, owner, domain)
        refusals: list[str] = []
        for name, (part, method) in forwarders.items():
            if name == method:
                continue
            reason = cls._occupied(project, owner, forwarders, name, domain)
            if reason is None:
                return result_type.ok(cls._renamed(project, part, method, name))
            refusals.append(
                f"{facade}: {owner_name}.{name} forwards to"
                f" {part.get_name()}.{method}, which cannot take that name:"
                f" {reason}"
            )
        if refusals:
            return result_type.fail(refusals[0])
        if not forwarders:
            return result_type.ok({})
        return result_type.ok({facade: cls._retired(module, owner, forwarders)})

    @classmethod
    def _forwarders(
        cls, project: p.Infra.RopeProject, owner: p.Infra.RopeSourceClass, domain: Path
    ) -> Mapping[str, tuple[p.Infra.RopeSourceClass, str]]:
        """Read the facade methods that inheriting a part replaces exactly.

        Inherited, a class method receives the facade or a class that extends
        it. It stays authored when any of them binds a name the method reads
        through its class to another member.

        Returns:
            The part and its method by published name.

        """
        components = FlextInfraUtilitiesFacadeComponents.facade_component_declarations
        parts = tuple(part for _path, part in components(project, domain))
        body = owner.get_ast().body
        declared = [
            item.name for item in body if isinstance(item, c.Infra.AST_FUNCTION_TYPES)
        ]
        found = {
            item.name: forwarded
            for item in body
            if isinstance(item, ast.FunctionDef)
            and len(item.decorator_list) == 1
            and declared.count(item.name) == 1
            and (forwarded := cls._forwarded(project, owner, item)) is not None
            and cls._inherited(forwarded, item.name, parts, domain)
        }
        reads = {name: cls._class_reads(*item) or () for name, item in found.items()}
        receivers = (
            [item.get_attributes() for item in cls._subclasses(project, [owner])]
            if any(reads.values())
            else []
        )
        own = owner.get_attributes()
        while authored := [
            name
            for name, (part, _method) in found.items()
            if any(
                members.get(read)
                not in {
                    None,
                    part.get_attributes()[read],
                    found.get(read) and own[read],
                }
                for members in receivers
                for read in reads[name]
            )
        ]:
            for name in authored:
                del found[name]
        return found

    @classmethod
    def _forwarded(
        cls,
        project: p.Infra.RopeProject,
        owner: p.Infra.RopeSourceClass,
        statement: ast.FunctionDef,
    ) -> tuple[p.Infra.RopeSourceClass, str] | None:
        """Resolve the part operation a facade method repeats unchanged.

        An attribute that only names a function declared elsewhere is no method
        of the part, so a call through it stays authored.

        Returns:
            The part and its method name, or ``None`` when the statement has
            any behavior of its own.

        """
        function = owner.get_attributes()[statement.name].get_object()
        body = [item for item in statement.body if not isinstance(item, ast.ImportFrom)]
        match body[ast.get_docstring(statement) is not None :]:
            case [
                ast.Return(value=ast.Call(func=ast.Attribute(attr=method)) as call)
                | ast.Expr(value=ast.Call(func=ast.Attribute(attr=method)) as call)
            ] if isinstance(function, p.Infra.RopeSourceFunction):
                receiver = call.func.value
            case _:
                return None
        holder = FlextInfraUtilitiesRopeRuntimeModules.resolve_symbol(
            function.get_scope(), receiver
        )
        part = None if holder is None else holder.get_object()
        if not FlextInfraUtilitiesRopeRuntimeTypes.py_class(part):
            return None
        binding = part.get_attributes().get(method)
        if binding is None:
            return None
        target = binding.get_object()
        if not isinstance(
            target, p.Infra.RopeSourceFunction
        ) or binding.get_definition_location() != (
            target.get_module(),
            target.get_ast().lineno,
        ):
            return None
        if (
            "method" in {function.get_kind(), target.get_kind()}
            or cls._parameters(function) != cls._parameters(target)
            or not cls._same_contract(project, function, target)
            or not cls._repeats(call, cls._parameters(function))
        ):
            return None
        discards = isinstance(statement.body[-1], ast.Expr)
        return None if discards and not cls._returns_nothing(target) else (part, method)

    @staticmethod
    def _returns_nothing(function: p.Infra.RopeSourceFunction) -> bool:
        """Whether a function declares that a call yields ``None``.

        Returns:
            True when discarding its result discards nothing.

        """
        node = function.get_ast()
        return (
            isinstance(node, ast.FunctionDef)
            and isinstance(node.returns, ast.Constant)
            and node.returns.value is None
        )

    @classmethod
    def _inherited(
        cls,
        forwarded: tuple[p.Infra.RopeSourceClass, str],
        name: str,
        parts: Sequence[p.Infra.RopeSourceClass],
        domain: Path,
    ) -> bool:
        """Whether composing the domain publishes this very operation.

        Every composed class that extends the part must bind the method, and
        each member a class method reads, exactly as the part does. A class
        method that uses the class itself would receive the facade instead. A
        rename never leaves the domain, so the domain also declares the method.

        Returns:
            True when inheritance alone resolves to the forwarded operation.

        """
        part, method = forwarded
        members = part.get_attributes()
        reads = cls._class_reads(part, method)
        composed = [item.get_attributes() for item in parts if part in item.get_mro()]
        return (
            bool(composed)
            and reads is not None
            and all(
                item.get(member) is members[member]
                for item in composed
                for member in {method} | reads
            )
            and (
                name == method
                or all(
                    cls._declared_in(ancestor, domain)
                    for ancestor in part.get_mro()
                    if method in ancestor.get_attributes()
                )
            )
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

    @staticmethod
    def _parameters(
        function: p.Infra.RopeSourceFunction,
    ) -> tuple[tuple[str, str], ...]:
        """Read the explicit parameters of a call made on the class.

        A class method and a static method are called alike there, so the
        implicit class parameter is no part of the contract.

        Returns:
            The role and name of each explicit parameter.

        """
        return function.get_parameter_layout()[function.get_kind() == "classmethod" :]

    @classmethod
    def _contract(
        cls, project: p.Infra.RopeProject, function: p.Infra.RopeSourceFunction
    ) -> Mapping[str, tuple[str, tuple[p.Infra.RopePyName | None, ...]]]:
        """Read each default and the result type with the names they reach.

        Returns:
            Each expression's syntax and resolved names, by parameter; the
            declared result is under ``return``, which no parameter can use.

        """
        scope = function.get_scope().parent
        if scope is None:
            return {}
        reads: dict[str, tuple[ast.AST, ...]] = {
            name: (value,)
            for name, value in function.get_parameter_defaults().items()
            if isinstance(value, ast.expr)
        }
        node = function.get_ast()
        own: AbstractSet[str] = frozenset()
        if isinstance(node, ast.FunctionDef) and node.returns is not None:
            own = {
                parameter.name
                for parameter in node.type_params
                if isinstance(parameter, c.Infra.AST_TYPE_PARAM_TYPES)
            }
            reads["return"] = cls._result_syntax(project, scope, node, own)
        return {
            name: (
                "".join(ast.dump(item) for item in items),
                tuple(
                    FlextInfraUtilitiesRopeRuntimeModules.resolve_symbol(scope, read)
                    for item in items
                    for read in ast.walk(item)
                    if isinstance(read, ast.Name)
                    and not (name == "return" and read.id in own)
                ),
            )
            for name, items in reads.items()
        }

    @classmethod
    def _result_syntax(
        cls,
        project: p.Infra.RopeProject,
        scope: p.Infra.RopeScope,
        node: ast.FunctionDef,
        own: AbstractSet[str],
    ) -> tuple[ast.AST, ...]:
        """Read the declared result with whatever decides its type parameters.

        Returns:
            The result type; when it uses a type parameter of the function, the
            parameter declarations and the arguments that bind them follow.

        """
        result, *others = (
            cls._type_syntax(project, scope, deepcopy(item))
            for item in (
                node.returns,
                *node.type_params,
                *(
                    argument
                    for argument in ast.walk(node.args)
                    if isinstance(argument, ast.arg) and argument.annotation is not None
                ),
            )
            if item is not None
        )

        def uses_own(item: ast.AST) -> bool:
            return any(
                isinstance(read, ast.Name) and read.id in own for read in ast.walk(item)
            )

        if not uses_own(result):
            return (result,)
        return (
            result,
            *(
                item
                for item in others
                if not isinstance(item, ast.arg) or uses_own(item)
            ),
        )

    @classmethod
    def _type_syntax(
        cls, project: p.Infra.RopeProject, scope: p.Infra.RopeScope, node: ast.AST
    ) -> ast.AST:
        """Unquote the types of an owned type expression.

        ``Literal`` members and ``Annotated`` metadata are values: their strings
        stay strings.

        Returns:
            The same expression with each quoted type read as its own syntax.

        """
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return cls._type_syntax(
                project, scope, ast.parse(node.value, mode="eval").body
            )
        if isinstance(node, ast.Subscript):
            origin = FlextInfraUtilitiesRopeRuntimeModules.resolve_symbol(
                scope, node.value
            )
            if cls._typing_form(project, origin, "Literal"):
                return node
            if isinstance(node.slice, ast.Tuple) and cls._typing_form(
                project, origin, "Annotated"
            ):
                node.slice.elts[:1] = [
                    item
                    for value in node.slice.elts[:1]
                    if isinstance(
                        item := cls._type_syntax(project, scope, value), ast.expr
                    )
                ]
                return node
        for name, value in ast.iter_fields(node):
            if isinstance(value, ast.AST):
                setattr(node, name, cls._type_syntax(project, scope, value))
            elif isinstance(value, list):
                value[:] = [
                    cls._type_syntax(project, scope, item)
                    if isinstance(item, ast.AST)
                    else item
                    for item in value
                ]
        return node

    @staticmethod
    def _typing_form(
        project: p.Infra.RopeProject, origin: p.Infra.RopePyName | None, form: str
    ) -> bool:
        """Whether a resolved name is one special form of ``typing``.

        Returns:
            True for the form itself, imported from ``typing`` or its backport.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        return origin is not None and any(
            runtime.same_name(
                runtime.qualified_name(project, f"{module}.{form}"), origin
            )
            for module in ("typing", "typing_extensions")
        )

    @classmethod
    def _same_contract(
        cls,
        project: p.Infra.RopeProject,
        function: p.Infra.RopeSourceFunction,
        target: p.Infra.RopeSourceFunction,
    ) -> bool:
        """Whether both functions share every default and declare one result.

        Equal text is not enough: each name must reach the same definition from
        the class that declares its function. A parameter annotation may differ,
        unless it binds a type parameter the result uses: the part already
        receives whatever the facade accepts, and the call checks neither. The
        result type is what callers of the facade rely on, so another one keeps
        the method.

        Returns:
            True when no omitted argument and no declared result changes.

        """
        own, other = cls._contract(project, function), cls._contract(project, target)
        return own.keys() == other.keys() and all(
            text == other[name][0]
            and all(
                read is not None
                and FlextInfraUtilitiesRopeRuntimeModules.same_name(read, reached)
                for read, reached in zip(reads, other[name][1], strict=True)
            )
            for name, (text, reads) in own.items()
        )

    @staticmethod
    def _repeats(call: ast.Call, parameters: Sequence[tuple[str, str]]) -> bool:
        """Whether a call passes every parameter on, unchanged and by itself.

        Returns:
            True when each parameter reaches the parameter of the same name.

        """
        plain = [item for item in call.args if not isinstance(item, ast.Starred)]
        positional = [
            name for role, name in parameters if role in {"posonly", "positional"}
        ]
        if len(plain) > len(positional) or call.args[: len(plain)] != plain:
            return False
        passed = [
            *zip(positional, plain, strict=False),
            *(
                ("vararg", item.value)
                for item in call.args
                if isinstance(item, ast.Starred)
            ),
            *((item.arg or "kwarg", item.value) for item in call.keywords),
        ]
        return sorted(
            (name, value.id if isinstance(value, ast.Name) else "")
            for name, value in passed
        ) == sorted(
            (role if role in {"vararg", "kwarg"} else name, name)
            for role, name in parameters
        )

    @classmethod
    def _occupied(
        cls,
        project: p.Infra.RopeProject,
        owner: p.Infra.RopeSourceClass,
        forwarders: Mapping[str, tuple[p.Infra.RopeSourceClass, str]],
        name: str,
        domain: Path,
    ) -> str | None:
        """Explain why a part method cannot take its published name.

        Every class that shares the method takes the name with it. A receiver
        Rope cannot resolve may be the part itself, and a rename would leave
        that use behind.

        Returns:
            The first conflict, or ``None`` when the name is free.

        """
        part, method = forwarders[name]
        binding = part.get_attributes()[method]
        published = [
            other
            for other, (holder, target) in forwarders.items()
            if other != name and holder.get_attributes()[target] is binding
        ]
        if not method.startswith("_") and (
            owner.get_attributes().get(method) is binding
        ):
            published.append(method)
        if published:
            return f"{owner.get_name()} also publishes it as {published[0]}"
        shared = cls._extensions(project, part, method)
        for item in shared:
            conflict = cls._conflict(owner, item, method, name, domain)
            if conflict is not None:
                return conflict
        resource, offset, readers = cls._declaration(project, part, method)
        indirect = cls._indirect_use(project, shared, method, readers)
        if indirect is not None:
            return f"BLOCKED-ON-ROPE-CAPABILITY: {indirect}"
        sites = FlextInfraUtilitiesRopeRuntimeModules.runtime_find_occurrences(
            project,
            resource,
            offset,
            resources=readers,
            options=m.Infra.RopeOccurrenceOptions(in_hierarchy=True, unsure=True),
        )
        return next(
            (
                "BLOCKED-ON-ROPE-CAPABILITY: unresolved receiver at"
                f" {site.resource.path}:{site.lineno}"
                for site in sites
                if site.unsure and site.resource is not None
            ),
            None,
        )

    @classmethod
    def _conflict(
        cls,
        owner: p.Infra.RopeSourceClass,
        item: p.Infra.RopeSourceClass,
        method: str,
        name: str,
        domain: Path,
    ) -> str | None:
        """Explain why one class that shares a method cannot take the new name.

        A class body that reads the name, as ``list`` in an annotation, would
        reach the method instead. Outside the domain, a class that declares the
        method itself would lose that declaration to the rename, and any other
        class but the facade publishes the method under its own name.

        Returns:
            The conflict, or ``None`` when the name is free there.

        """
        declared = method in item.get_scope().get_defined_names()
        if item.get_attributes().get(name) not in {None, owner.get_attributes()[name]}:
            return f"{item.get_name()} already declares it"
        if declared and cls._body_reads(item.get_ast(), name):
            return f"the body of {item.get_name()} reads that name"
        if cls._declared_in(item, domain):
            return None
        if declared:
            return f"{item.get_name()} itself declares {method}"
        if item is owner or method.startswith("_"):
            return None
        return f"{item.get_name()} also publishes it as {method}"

    @classmethod
    def _indirect_use(
        cls,
        project: p.Infra.RopeProject,
        shared: Collection[p.Infra.RopeSourceClass],
        method: str,
        readers: Sequence[p.Infra.RopeFile],
    ) -> str | None:
        """Find a use of the method that no occurrence of its name reveals.

        A protocol the part satisfies declares the method a second time, and
        ``getattr(Part, "method")`` spells it as data. A name that only exists
        at run time is beyond a source analysis.

        Returns:
            The first such use, or ``None`` when no source spells another one.

        """
        types = FlextInfraUtilitiesRopeRuntimeTypes
        protocol = FlextInfraUtilitiesRopeRuntime.qualified_name(
            project, "Protocol", module_name="typing"
        ).get_object()
        for resource in readers:
            module = types.require_source_module(project.get_pymodule(resource))
            for item in cls._classes(module):
                contract = item.get_attributes().keys()
                if (
                    method in contract
                    and item not in shared
                    and protocol in item.get_mro()
                    and any(
                        contract - protocol.get_attributes().keys()
                        <= holder.get_attributes().keys()
                        for holder in shared
                    )
                ):
                    return (
                        f"{item.get_name()} declares it structurally at"
                        f" {resource.path}:{item.get_ast().lineno}"
                    )
            for node in ast.walk(module.get_ast()):
                if isinstance(node, ast.Call) and cls._spells(
                    module, node, method, shared
                ):
                    return f"dynamic access at {resource.path}:{node.lineno}"
        return None

    @classmethod
    def _spells(
        cls,
        module: p.Infra.RopeSourceModule,
        call: ast.Call,
        method: str,
        shared: Collection[p.Infra.RopeSourceClass],
    ) -> bool:
        """Whether a call reads the method by a name it receives as data.

        A callable that receives an object and the name can join them, so every
        object must be proven another class. A method can join the name with its
        own receiver, and an ``operator`` reader takes its object later.

        Returns:
            True when the call may reach the method of one of the classes.

        """
        given = [*call.args, *(item.value for item in call.keywords)]
        if not any(
            isinstance(item, ast.Constant) and item.value == method for item in given
        ):
            return False
        if any(
            cls._holds(module, item, shared) is not False
            for item in given
            if not isinstance(item, ast.Constant)
        ):
            return True
        match call.func:
            case ast.Attribute(value=receiver, attr=reader):
                return reader in c.Infra.DEFERRED_ATTRIBUTE_READERS or (
                    not isinstance(receiver, ast.Constant)
                    and cls._holds(module, receiver, shared) is not False
                )
            case ast.Name(id=reader):
                return reader in c.Infra.DEFERRED_ATTRIBUTE_READERS
            case _:
                return False

    @staticmethod
    def _body_reads(statement: ast.AST, name: str) -> bool:
        """Whether a class body itself reads a name.

        The body of a function or of a nested class does not see the names of
        the class around it; its decorators, defaults and annotations do.

        Returns:
            True when binding the name in the class would capture a read.

        """
        pending: list[ast.AST] = (
            [*statement.body] if isinstance(statement, ast.ClassDef) else []
        )
        while pending:
            node = pending.pop()
            if (
                isinstance(node, ast.Name)
                and node.id == name
                and isinstance(node.ctx, ast.Load)
            ):
                return True
            hidden = node.body if isinstance(node, c.Infra.AST_DEFINITION_TYPES) else []
            pending.extend(
                child for child in ast.iter_child_nodes(node) if child not in hidden
            )
        return False

    @staticmethod
    def _holds(
        module: p.Infra.RopeSourceModule,
        receiver: ast.expr,
        shared: Collection[p.Infra.RopeSourceClass],
    ) -> bool | None:
        """Whether an expression is one of the classes or its instance.

        Returns:
            What Rope infers, or ``None`` when it infers no source class.

        """
        evaluate = FlextInfraUtilitiesRopeRuntimeModules.runtime_callable
        value = evaluate("rope.base.evaluate", "eval_node")(
            module.get_scope().get_inner_scope_for_line(receiver.lineno), receiver
        )
        if not isinstance(value, p.Infra.RopePyName):
            return None
        proven = FlextInfraUtilitiesRopeRuntimeTypes.py_class
        held = value.get_object()
        kind = held if proven(held) else held.get_type()
        return any(kind in item.get_mro() for item in shared) if proven(kind) else None

    @staticmethod
    def _classes(
        module: p.Infra.RopeSourceModule,
    ) -> Iterator[p.Infra.RopeSourceClass]:
        """Read every class of a module, nested declarations included.

        Yields:
            Each source class in no particular order.

        """
        pending = list(module.get_scope().get_scopes())
        while pending:
            scope = pending.pop()
            pending.extend(scope.get_scopes())
            if FlextInfraUtilitiesRopeRuntimeTypes.py_class(scope.pyobject):
                yield scope.pyobject

    @classmethod
    def _extensions(
        cls, project: p.Infra.RopeProject, part: p.Infra.RopeSourceClass, method: str
    ) -> Collection[p.Infra.RopeSourceClass]:
        """Find every project class that shares the renamed method.

        Returns:
            The declaring ancestors of the part and all their descendants.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeTypes
        return cls._subclasses(
            project,
            [
                item
                for item in part.get_mro()
                if runtime.py_class(item) and method in item.get_attributes()
            ],
        )

    @classmethod
    def _subclasses(
        cls, project: p.Infra.RopeProject, bases: Sequence[p.Infra.RopeSourceClass]
    ) -> Collection[p.Infra.RopeSourceClass]:
        """Find every project class that extends one of the given classes.

        A class may extend another one under any alias, so no spelling of the
        name selects the sources.

        Returns:
            The given classes and all their descendants.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeTypes
        children: defaultdict[int, list[p.Infra.RopeSourceClass]] = defaultdict(list)
        for resource in project.get_python_files():
            module = runtime.require_source_module(project.get_pymodule(resource))
            for item in cls._classes(module):
                for base in item.get_superclasses():
                    children[id(base)].append(item)
        pending = list(bases)
        found = {id(item): item for item in bases}
        while pending:
            for item in children[id(pending.pop())]:
                if id(item) not in found:
                    found[id(item)] = item
                    pending.append(item)
        return found.values()

    @staticmethod
    def _declaration(
        project: p.Infra.RopeProject, part: p.Infra.RopeSourceClass, method: str
    ) -> tuple[p.Infra.RopeFile, int, tuple[p.Infra.RopeFile, ...]]:
        """Locate the identifier that declares one part method.

        Returns:
            Its module, its offset and every module that spells the name.

        Raises:
            TypeError: The method has no source declaration.

        """
        types = FlextInfraUtilitiesRopeRuntimeTypes
        holder, declared = part.get_attributes()[method].get_definition_location()
        if declared is None:
            message = f"{part.get_name()}.{method} has no source declaration"
            raise TypeError(message)
        module = types.require_source_module(holder)
        line = module.lines.get_line_start(declared)
        offsets = FlextInfraUtilitiesRopeAst.name_offsets(module.source_code, method)
        return (
            types.require_file_resource(module.get_resource(), part.get_name()),
            next(offset for offset in offsets if offset >= line),
            tuple(
                resource
                for resource in project.get_python_files()
                if method in project.source_text(Path(resource.real_path))
            ),
        )

    @classmethod
    def _renamed(
        cls,
        project: p.Infra.RopeProject,
        part: p.Infra.RopeSourceClass,
        method: str,
        name: str,
    ) -> Mapping[Path, str]:
        """Rename one part method through Rope at every occurrence.

        Returns:
            Each source that names the method, documentation included.

        """
        types = FlextInfraUtilitiesRopeRuntimeTypes
        resource, offset, readers = cls._declaration(project, part, method)
        changes = FlextInfraUtilitiesRopeRuntimeRefactors.rename_changes(
            project,
            resource,
            offset,
            name,
            options=m.Infra.RopeRenameOptions(
                resources=readers, in_hierarchy=True, docs=True
            ),
        )
        return {
            Path(change.resource.real_path): cls._documented(
                types.require_source_module(project.get_pymodule(change.resource)),
                change.new_contents,
                method,
            )
            for change in changes.changes
            if isinstance(change, p.Infra.RopeChangeContents)
        }

    @staticmethod
    def _documented(module: p.Infra.RopeSourceModule, renamed: str, method: str) -> str:
        """Keep a rename out of the strings and prose that only share its word.

        Rope renames that word in every string of the declaring class. A name
        in the code, or one documentation writes as a reference, is the
        method; a string value or a plain word is not.

        Returns:
            The renamed source with every other word as it was.

        """
        source = module.source_code
        docstrings = {
            module.lines.get_line_start(node.body[0].lineno) + node.body[0].col_offset
            for node in ast.walk(module.get_ast())
            if isinstance(node, (ast.Module, *c.Infra.AST_DEFINITION_TYPES))
            and ast.get_docstring(node) is not None
        }
        documentation = [
            range(start, end)
            for start, end, _groups in simplify.ignored_regions(source)
            if source[start] == "#" or start in docstrings
        ]
        code = FlextInfraUtilitiesRopeAst.name_offsets(source, method)
        before, after = (
            [
                "".join(run)
                for _word, run in groupby(
                    text, key=lambda char: char.isalnum() or char == "_"
                )
            ]
            for text in (source, renamed)
        )
        kept: list[str] = []
        start = 0
        for word, replacement in zip(before, after, strict=True):
            end = start + len(word)
            reference = word != replacement and (
                start in code
                or (
                    any(start in region for region in documentation)
                    and (source[start - 1] in ".`" or source[end : end + 1] == "(")
                )
            )
            kept.append(replacement if reference else word)
            start = end
        return "".join(kept)

    @staticmethod
    def _retired(
        module: p.Infra.RopeSourceModule,
        owner: p.Infra.RopeSourceClass,
        names: Collection[str],
    ) -> str:
        """Remove the named methods and the imports only they read.

        Returns:
            The facade source; a class left without a statement keeps a ``pass``.

        """
        body = owner.get_ast().body
        retired = [
            item
            for item in body
            if isinstance(item, ast.FunctionDef) and item.name in names
        ]
        patch = FlextInfraUtilitiesRopeModulePatch
        emptied = retired[-1] if len(retired) == len(body) else None
        source = FlextInfraUtilitiesRopeRuntimeRefactors.content_change(
            FlextInfraUtilitiesRopeRuntimeTypes.require_file_resource(
                module.get_resource(), owner.get_name()
            ),
            module.source_code,
            [
                patch.statement_removal(
                    module,
                    item,
                    text=f"{' ' * item.col_offset}pass\n" if item is emptied else "",
                )
                for item in retired
            ],
        ).new_contents
        return patch.prune_released_imports(module, source)


__all__: list[str] = ["FlextInfraUtilitiesFacadeForwarders"]
