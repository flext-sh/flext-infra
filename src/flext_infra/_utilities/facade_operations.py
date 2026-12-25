"""A utility subfacade opens a part only when one of its operations is called.

The module ``x.py`` publishes the private domain ``_x``. Inheriting a part, or
importing it at the top, would load the whole domain and its libraries as soon
as the family facade opens. Each public operation of the domain is therefore
rendered as a static method that imports its part inside the body, through the
domain package. The part keeps its own MRO, so ``cls`` resolves there; an operation
that a call cannot answer for exactly is refused, never left out.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
import re
from collections.abc import Iterator, Mapping, Sequence, Set as AbstractSet
from inspect import cleandoc
from pathlib import Path
from textwrap import indent
from typing import ClassVar, Literal

from flext_infra import c, p, r
from flext_infra._utilities import (
    FlextInfraUtilitiesFacadeComponents,
    FlextInfraUtilitiesProtectedEditLinting,
)
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeAst,
    FlextInfraUtilitiesRopeImports,
    FlextInfraUtilitiesRopeRuntimeModules,
    FlextInfraUtilitiesRopeRuntimeTypes,
)
from flext_infra._utilities._semantic_cutover import (
    FlextInfraUtilitiesDeclarationPayload,
)


class FlextInfraUtilitiesFacadeOperations(FlextInfraUtilitiesFacadeComponents):
    """Render each domain operation as a call that imports its part."""

    # Decorators whose effect stays inside the part when the part is called.
    _PART_DECORATORS: ClassVar[AbstractSet[str]] = frozenset({
        "cache",
        "classmethod",
        "lru_cache",
        "overload",
        "override",
        "staticmethod",
    })

    @classmethod
    def facade_operation_source(
        cls,
        project: p.Infra.RopeProject,
        facade: Path,
        domain: Path,
        owner_name: str,
        *,
        adopts: AbstractSet[Path] = frozenset(),
    ) -> p.Result[str]:
        """Render the subfacade of one private domain.

        An operation the subfacade declares itself stays authored and wins over
        the part's operation of the same name. A subfacade publishes the parts it
        inherits or calls: any other part stays its private detail until an author
        inherits it. One that only declares operations is returned as it is, once
        each imports its part inside its body; an empty one publishes its whole
        domain. ``adopts`` names what this very run made public: the domain of a
        subfacade it created, or each part it moved there.

        Returns:
            The rendered source, or every member that has no exact call form.

        """
        module = FlextInfraUtilitiesRopeRuntimeTypes.require_source_module(
            project.get_pymodule(
                FlextInfraUtilitiesRopeRuntimeModules.file_resource_at(project, facade)
            )
        )
        owner = module.get_attributes()[owner_name].get_object()
        if not FlextInfraUtilitiesRopeRuntimeTypes.py_class(owner):
            return r[str].fail(f"Subfacade is not a class: {facade}:{owner_name}")
        package = project.get_pymodule(
            project.get_folder(
                domain.relative_to(Path(project.root.real_path)).as_posix()
            )
        ).get_name()
        declared = cls.facade_component_declarations(project, domain)
        called = cls._call_groups(
            owner, tuple(part for _path, part in declared), package
        )
        if called.failure:
            return r[str].fail(f"{facade}: {called.error}")
        authored = {item.get_name() for item in cls._functions(owner)}
        if authored and not (adopts or called.value or cls._composes(owner, domain)):
            return cls._opening_nothing(
                module,
                cls._with_header(module.source_code, owner_name, frozenset()),
                package,
            )
        parts = tuple(
            part
            for part in cls._published(
                owner, declared, called.value, (domain, package, adopts)
            )
            if FlextInfraUtilitiesDeclarationPayload.utility_namespace_declaration(
                project, part
            )
            and not cls._utility_provider_nominal(project, part, ())
        )
        elected = cls._operations(
            parts,
            domain,
            frozenset(owner.get_scope().get_defined_names()),
            frozenset(owner.get_attributes()),
        )
        if elected.failure:
            return r[str].from_failure(elected)
        rendered = {
            name: cls._member(name, part, function, package)
            for name, (part, function) in sorted(elected.value.items())
        }
        gaps = [str(item.error) for item in rendered.values() if item.failure]
        gaps.extend(cls._unanswered(project, owner, domain, rendered.keys() | authored))
        gaps.extend(cls._withdrawn(called.value, declared, rendered.keys() | authored))
        imports, clashes = cls._merged_imports(
            module, {name: item for name, item in rendered.items() if item.success}
        )
        gaps.extend(clashes)
        if gaps:
            return r[str].fail("\n".join(gaps))
        members: dict[str, list[str]] = {}
        for name, item in rendered.items():
            declaring = cls._declaring_scope(elected.value[name][1]).pyobject.get_name()
            members.setdefault(declaring, []).append(item.value[0])
        source = cls._with_groups(
            cls._without_domain(module, owner, called.value, domain),
            owner_name,
            members,
        )
        return FlextInfraUtilitiesProtectedEditLinting.normalize_source(
            Path(project.root.real_path),
            facade,
            cls._with_header(
                cls._with_imports(project, facade, source, imports),
                owner_name,
                {f"_{part}" for part in members},
            ),
        ).flat_map(lambda text: cls._opening_nothing(module, text, package))

    @staticmethod
    def _with_header(source: str, owner_name: str, groups: AbstractSet[str]) -> str:
        """Open the source with the generated header only when no code is authored.

        The header tells every other rule that the generator owns the file, so a
        subfacade that keeps a member of its author never carries it.

        Returns:
            The source with the header, or without the one it no longer earns.

        Raises:
            TypeError: If the source no longer declares the subfacade class.

        """
        if source.startswith(c.Infra.AUTOGEN_MARKER):
            source = source.partition("\n")[2]
        types = FlextInfraUtilitiesRopeRuntimeTypes
        module = FlextInfraUtilitiesRopeRuntimeModules.build_string_module(None, source)
        owner = module.get_attributes()[owner_name].get_object()
        if not types.py_class(owner):
            raise TypeError(owner_name)
        generated = {owner_name, "__all__", *groups}
        authored = (
            bool(owner.get_scope().get_defined_names())
            or bool(owner.get_ast().decorator_list)
            or any(
                name not in generated and not types.imported_name(binding)
                for name, binding in module.get_scope().get_defined_names().items()
            )
        )
        return source if authored else f"{c.Infra.AUTOGEN_HEADER}\n{source}"

    @classmethod
    def _published(
        cls,
        owner: p.Infra.RopeSourceClass,
        declared: Sequence[tuple[Path, p.Infra.RopeSourceClass]],
        groups: Sequence[p.Infra.RopeSourceClass],
        scope: tuple[Path, str, AbstractSet[Path]],
    ) -> tuple[p.Infra.RopeSourceClass, ...]:
        """Select the parts that a subfacade offers.

        Returns:
            Each part it inherits, calls, or received in this very run, with their
            ancestors; the whole domain for a subfacade that offers nothing yet.

        """
        domain, package, adopts = scope
        if not (groups or cls._functions(owner) or cls._composes(owner, domain)):
            return tuple(part for _path, part in declared)
        opened = {
            FlextInfraUtilitiesRopeImports.called_part(item, package)
            for group in groups
            for item in cls._functions(group)
        }
        roots = (
            owner,
            *(
                part
                for path, part in declared
                if part.get_name() in opened
                or any(path.is_relative_to(adopted) for adopted in adopts)
            ),
        )
        reached = {
            id(ancestor)
            for klass in roots
            for ancestor in (klass, *cls._native_ancestors(klass))
        }
        return tuple(part for _path, part in declared if id(part) in reached)

    @classmethod
    def _opening_nothing(
        cls, module: p.Infra.RopeSourceModule, source: str, package: str
    ) -> p.Result[str]:
        """Accept the final source of a subfacade only if it opens no part.

        Whatever an author writes there owes the same form as a generated call:
        the part by its name, imported inside the operation.

        Returns:
            The source, or the line in the current file of each import that opens
            a part with the subfacade or binds the private folder itself.

        """
        kept = cls._opened_parts(
            FlextInfraUtilitiesRopeRuntimeModules.build_string_module(None, source),
            package,
        )
        found = "\n".join(
            cls._site(
                module,
                line,
                f"{reason}; import the part by its name inside the operation"
                " that calls it",
            )
            for route, (line, reason) in cls._opened_parts(module, package).items()
            if route in kept
        )
        return r[str].fail(found) if found else r[str].ok(source)

    @classmethod
    def _opened_parts(
        cls, module: p.Infra.RopeSourceModule, package: str
    ) -> Mapping[str, tuple[int, str]]:
        """Find what a subfacade imports of its domain outside the call form.

        The type checker's imports open nothing.

        Returns:
            The line and the fault of each import, by the name it reaches.

        """
        immediate = cls._executed_imports(module)
        found: dict[str, tuple[int, str]] = {}
        for layout in module.get_source_binding_index().import_layouts():
            line = module.lines.get_line_number(layout.region[0])
            if line not in immediate:
                continue
            for imported, _alias, _span in layout.aliases:
                route = ".".join(filter(None, (layout.module_name, imported)))
                if route == package:
                    folder = package.rpartition(".")[2]
                    found[route] = (line, f"{folder}: read as a module object")
                elif immediate[line] and route.startswith(f"{package}."):
                    found[route] = (line, f"{imported}: opened with the subfacade")
        return found

    @classmethod
    def _executed_imports(cls, module: p.Infra.RopeSourceModule) -> Mapping[int, bool]:
        """Find the imports that Python executes, wherever they stand.

        A ``try`` or a class body runs as the module opens, exactly as its top
        does; only a function waits for its call.

        Returns:
            Whether each import runs as the module opens, by its line.

        """
        found: dict[int, bool] = {}
        pending: list[tuple[ast.AST, bool]] = [(module.get_ast(), True)]
        while pending:
            node, opening = pending.pop()
            if isinstance(node, ast.Import | ast.ImportFrom):
                found[node.lineno] = opening
            elif isinstance(node, ast.If) and cls._facade_type_checking_guard(
                module, node.test
            ):
                pending.extend((child, opening) for child in node.orelse)
            else:
                called = isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
                pending.extend(
                    (child, opening and not called)
                    for child in ast.iter_child_nodes(node)
                )
        return found

    @classmethod
    def _withdrawn(
        cls,
        groups: Sequence[p.Infra.RopeSourceClass],
        declared: Sequence[tuple[Path, p.Infra.RopeSourceClass]],
        names: AbstractSet[str],
    ) -> Sequence[str]:
        """Name each call whose operation left the parts the subfacade offers.

        Returns:
            The line of the call, and the internal part that declares it now.

        """
        return tuple(
            cls._site(
                group.get_module(),
                item.get_scope().get_start(),
                f"{item.get_name()}: moved to {part.get_name()}, which the subfacade"
                " does not publish; inherit that part, or move the operation back",
            )
            for group in groups
            for item in cls._functions(group)
            if item.get_name() not in names and "overload" not in cls._decorators(item)
            for _path, part in declared
            if item.get_name() in part.get_scope().get_defined_names()
        )

    @classmethod
    def _merged_imports(
        cls,
        module: p.Infra.RopeSourceModule,
        rendered: Mapping[
            str, p.Result[tuple[str, Mapping[str, p.Infra.RopeImportInfo]]]
        ],
    ) -> tuple[Mapping[str, p.Infra.RopeImportInfo], Sequence[str]]:
        """Join what the signatures read into the module of the subfacade.

        Returns:
            The import of each name, and each name that already means another
            object there or in another part.

        """

        def named(statement: str, binding: str) -> p.Infra.RopePyObject:
            source = FlextInfraUtilitiesRopeRuntimeModules.build_string_module(
                None, f"{statement}\n"
            )
            return source.get_attributes()[binding].get_object()

        bound = module.get_attributes()
        routes = {
            alias or imported.partition(".")[0]: (layout.module_name, imported, span)
            for layout in module.get_source_binding_index().import_layouts()
            for imported, alias, span in layout.aliases
        }
        imports: dict[str, p.Infra.RopeImportInfo] = {}
        clashes: list[str] = []
        for name, item in rendered.items():
            for binding, information in item.value[1].items():
                statement = information.get_import_statement()
                known = imports.setdefault(binding, information)
                if known.get_import_statement() != statement:
                    clashes.append(f"{name}: another part binds {binding} differently")
                if binding not in bound:
                    continue
                source, imported, span = routes.get(binding, (None, "", None))
                route = (
                    f"from {source} import {imported}"
                    if source
                    else f"import {imported}"
                )
                if statement.partition(" as ")[0] != route and (
                    bound[binding].get_object() is not named(statement, binding)
                ):
                    _origin, line = bound[binding].get_definition_location()
                    if span is not None:
                        line = module.lines.get_line_number(span[0])
                    clashes.append(
                        cls._site(
                            module,
                            line,
                            f"{name}: the subfacade binds another {binding}",
                        )
                    )
        return imports, clashes

    @classmethod
    def subfacade_form(
        cls, project: p.Infra.RopeProject, facade: Path, domain: Path, owner_name: str
    ) -> Literal["calls", "parts", "own", "empty"]:
        """Tell how a subfacade publishes its domain in the bound source view.

        Returns:
            Calls also when an author changed one since; own for a subfacade that
            only declares its operations; empty for one that offers nothing yet.

        """
        module = FlextInfraUtilitiesRopeRuntimeTypes.require_source_module(
            project.get_pymodule(
                FlextInfraUtilitiesRopeRuntimeModules.file_resource_at(project, facade)
            )
        )
        owner = module.get_attributes()[owner_name].get_object()
        if not FlextInfraUtilitiesRopeRuntimeTypes.py_class(owner):
            return "empty"
        called = cls._call_groups(
            owner,
            tuple(
                part
                for _path, part in cls.facade_component_declarations(project, domain)
            ),
            f"{module.get_name().rpartition('.')[0]}.{domain.name}",
        )
        if called.failure or called.value:
            return "calls"
        if cls._composes(owner, domain):
            return "parts"
        return "own" if cls._functions(owner) else "empty"

    @classmethod
    def _composes(cls, owner: p.Infra.RopeSourceClass, domain: Path) -> bool:
        """Whether a class inherits a part of the domain, directly or not.

        Returns:
            True when a module of the domain declares one of its ancestors.

        """
        return any(
            (resource := ancestor.get_module().get_resource()) is not None
            and Path(resource.real_path).is_relative_to(domain)
            for ancestor in cls._native_ancestors(owner)
            if FlextInfraUtilitiesRopeRuntimeTypes.py_class(ancestor)
        )

    @classmethod
    def _with_imports(
        cls,
        project: p.Infra.RopeProject,
        facade: Path,
        source: str,
        imports: Mapping[str, p.Infra.RopeImportInfo],
    ) -> str:
        """Bind what the signatures read, at runtime only where Python reads it.

        An annotation is never evaluated, so its import stays under the typing
        guard: a subfacade must not load the libraries of its parts.

        Returns:
            The source with every import it lacked.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        module = runtime.build_string_module(None, source)
        index = module.get_source_binding_index()
        # An indented import is guarded: the type checker sees it, a default not.
        bound = {
            alias or imported.partition(".")[0]: source[: layout.region[0]].endswith(
                "\n"
            )
            for layout in index.import_layouts(scope=module.get_scope())
            for imported, alias, _span in layout.aliases
        }
        read = cls._evaluated_names(module)
        missing = {
            binding: information
            for binding, information in imports.items()
            if not bound.get(binding) and (binding in read or binding not in bound)
        }
        evaluated = {
            binding: information
            for binding, information in missing.items()
            if binding in read
        }
        if typed := "".join(
            f"    {information.get_import_statement()}\n"
            for binding, information in missing.items()
            if binding not in evaluated
        ):
            guard = "TYPE_CHECKING"
            evaluated[guard] = runtime.from_import("typing", 0, ((guard, None),))
            header = f"if {guard}:\n"
            place = source.find(f"\n{header}")
            if place < 0:
                place = max(
                    layout.region[1]
                    for layout in index.import_layouts(scope=module.get_scope())
                )
                typed = f"\n\n{header}{typed}"
            else:
                place += len(header) + 1
            source = f"{source[:place]}{typed}{source[place:].lstrip(chr(10))}"
        return cls._facade_sorted_imports(
            project,
            facade,
            runtime.file_resource_at(project, facade),
            source,
            tuple(evaluated.values()),
        )

    @classmethod
    def _call_groups(
        cls,
        owner: p.Infra.RopeSourceClass,
        parts: Sequence[p.Infra.RopeSourceClass],
        package: str,
    ) -> p.Result[tuple[p.Infra.RopeSourceClass, ...]]:
        """Find the classes of calls a former run wrote beside the subfacade.

        Returns:
            Each class of calls, or the refusal of one that an author changed.

        """
        called = FlextInfraUtilitiesRopeImports.called_part
        names = {f"_{part.get_name()}" for part in parts}
        groups = tuple(
            scope.pyobject
            for scope in owner.get_module().get_scope().get_scopes()
            if FlextInfraUtilitiesRopeRuntimeTypes.py_class(scope.pyobject)
            and scope.pyobject is not owner
            and (
                scope.pyobject.get_name() in names
                or any(called(item, package) for item in cls._functions(scope.pyobject))
            )
        )
        mixed = ", ".join(
            f"{group.get_name()}.{item.get_name()}"
            for group in groups
            for item in cls._functions(group)
            if "overload" not in cls._decorators(item) and not called(item, package)
        )
        result_type = r[tuple[p.Infra.RopeSourceClass, ...]]
        if mixed:
            return result_type.fail(f"authored among generated calls: {mixed}")
        return result_type.ok(groups)

    @classmethod
    def _evaluated_names(cls, module: p.Infra.RopeSourceModule) -> AbstractSet[str]:
        """Name what Python evaluates while it defines the operations.

        Returns:
            The names each decorator and each parameter default reads.

        """
        offset = FlextInfraUtilitiesRopeRuntimeModules.source_offset
        index = module.get_source_binding_index()
        found: set[str] = set()
        for scope in module.get_scope().get_scopes():
            if not FlextInfraUtilitiesRopeRuntimeTypes.py_class(scope.pyobject):
                continue
            for function in cls._functions(scope.pyobject):
                found |= cls._decorators(function)
                for value in function.get_parameter_defaults().values():
                    first = offset(module.source_code, value)
                    last = offset(module.source_code, value, end=True)
                    found.update(
                        name
                        for name in index.accessed_names()
                        if any(
                            first <= reference.start < last
                            for reference in index.name_references(name)
                        )
                    )
        return found

    @classmethod
    def _called_operation(cls, value: p.Infra.RopePyObject) -> p.Infra.RopePyObject:
        """Follow the generated calls of a nested subfacade to the operation.

        Returns:
            The operation a part implements, or the value itself.

        """
        while FlextInfraUtilitiesRopeRuntimeTypes.py_function(value):
            layouts = (
                value
                .get_module()
                .get_source_binding_index()
                .import_layouts(scope=value.get_scope())
            )
            package = layouts[0].module_name if len(layouts) == 1 else None
            name = (
                None
                if package is None
                else FlextInfraUtilitiesRopeImports.called_part(value, package)
            )
            if name is None:
                break
            part = value.get_scope().get_names()[name].get_object()
            value = part.get_attributes()[value.get_name()].get_object()
        return value

    @staticmethod
    def _public_origin(name: str, binding: p.Infra.RopePyName, domain: Path) -> bool:
        """Whether a member is public and declared by a module of the domain.

        Returns:
            True when only a part of the domain declares the member.

        """
        origin, _line = binding.get_definition_location()
        resource = None if origin is None else origin.get_resource()
        return (
            not name.startswith("_")
            and resource is not None
            and Path(resource.real_path).is_relative_to(domain)
        )

    @classmethod
    def _outside_readers(
        cls,
        project: p.Infra.RopeProject,
        member: tuple[str, p.Infra.RopePyName],
        domain: Path,
        readers: Sequence[p.Infra.RopeFile],
        added: str,
    ) -> Iterator[str]:
        """Find who reads, through the subfacade, what only the part has.

        A reader that names the part itself is served.

        Yields:
            Where each read stands.

        """
        name, binding = member
        types = FlextInfraUtilitiesRopeRuntimeTypes
        origin, line = binding.get_definition_location()
        declaring = None if origin is None else origin.get_resource()
        if not readers or origin is None or declaring is None or line is None:
            return
        module = types.require_source_module(origin)
        start = module.lines.get_line_start(line)
        offsets = FlextInfraUtilitiesRopeAst.name_offsets(module.source_code, name)
        for location in FlextInfraUtilitiesRopeImports.find_occurrences(
            project,
            declaring,
            next(offset for offset in offsets if offset >= start),
            resources=readers,
        ):
            resource = location.resource
            if resource is None:
                continue
            reader = types.require_source_module(project.get_pymodule(resource))
            text = reader.source_code
            if (
                not added or re.match(added, text[location.region[1] :])
            ) and not cls._names_part(reader, text[: location.region[0]], domain):
                yield f"from {resource.path}:{location.lineno}"

    @classmethod
    def _names_part(
        cls, reader: p.Infra.RopeSourceModule, before: str, domain: Path
    ) -> bool:
        """Whether the receiver that ends a text is a part of the domain itself.

        Returns:
            True for the name of a class that a module of the domain declares.

        """
        receiver = re.search(r"(\w+)\.\s*$", before)
        named = reader.get_attributes().get(receiver[1]) if receiver else None
        part = None if named is None else named.get_object()
        return (
            named is not None
            and FlextInfraUtilitiesRopeRuntimeTypes.py_class(part)
            and cls._public_origin(part.get_name(), named, domain)
        )

    @classmethod
    def _unanswered(
        cls,
        project: p.Infra.RopeProject,
        owner: p.Infra.RopeSourceClass,
        domain: Path,
        answered: AbstractSet[str],
    ) -> Iterator[str]:
        """Find the names that leave the subfacade with its parts.

        The readers of a public name may live in another repository, so none is
        looked for. A private name, or what a cache adds to an operation, leaves
        only when no other module reads it. What the subfacade declares, or a
        base outside the domain gives it, stays.

        Yields:
            The place of each name, with what keeps a call from answering.

        """
        own = owner.get_module().get_resource()
        facade = None if own is None else Path(own.real_path)
        kept = {
            name
            for base in owner.get_superclasses()
            if FlextInfraUtilitiesRopeRuntimeTypes.py_class(base)
            and (resource := base.get_module().get_resource()) is not None
            and Path(resource.real_path) != facade
            and not Path(resource.real_path).is_relative_to(domain)
            for name in base.get_attributes()
        }
        kept.update(owner.get_scope().get_defined_names())
        added = r"\.(?:cache_\w+|__wrapped__)"
        read = re.compile(rf"\.\s*(\w+)(?=({added})?)")
        spelled: dict[tuple[str, bool], list[p.Infra.RopeFile]] = {}
        for resource in project.get_python_files():
            path = Path(resource.real_path)
            if not path.is_relative_to(domain):
                for name, extra in set(read.findall(project.source_text(path))):
                    for cached in {False, bool(extra)}:
                        spelled.setdefault((name, cached), []).append(resource)
        for name, binding in sorted(owner.get_attributes().items()):
            origin, line = binding.get_definition_location()
            resource = None if origin is None else origin.get_resource()
            if (
                name.startswith("__")
                or name in kept
                or resource is None
                or Path(resource.real_path) == facade
            ):
                continue
            if name in answered or name.startswith("_"):
                cached = name in answered
                for reader in cls._outside_readers(
                    project,
                    (name, binding),
                    domain,
                    spelled.get((name, cached), ()),
                    added if cached else "",
                ):
                    yield cls._site(origin, line, f"{name}: a call hides it {reader}")
                continue
            reason = (
                "a call cannot answer for it"
                if Path(resource.real_path).is_relative_to(domain)
                else "inherited from outside the domain"
            )
            yield cls._site(origin, line, f"{name}: {reason}")

    @classmethod
    def _suppliers(
        cls, part: p.Infra.RopeSourceClass
    ) -> Mapping[str, p.Infra.RopeSourceClass | None]:
        """Name the class that answers for each member of a part at runtime.

        Returns:
            The first class of its MRO that declares the member; none for a
            member that is only declared to the type checker.

        """
        answered: dict[str, p.Infra.RopeSourceClass | None] = {}
        for ancestor in part.get_consistent_mro() or ():
            if not FlextInfraUtilitiesRopeRuntimeTypes.py_class(ancestor):
                continue
            type_only = cls._facade_type_only_members(ancestor)
            for name in ancestor.get_scope().get_defined_names():
                if name in type_only:
                    answered.setdefault(name, None)
                elif answered.get(name) is None:
                    answered[name] = ancestor
        return answered

    @classmethod
    def _borrowed(
        cls,
        function: p.Infra.RopeSourceFunction,
        own: Mapping[str, p.Infra.RopeSourceClass | None],
        heirs: Sequence[Mapping[str, p.Infra.RopeSourceClass | None]],
        authored: AbstractSet[str],
    ) -> AbstractSet[str]:
        """Find what an operation reads from a class other than its part.

        A part may expect the subfacade or a sibling part to supply a member, or
        an heir may override one. A call runs on the part alone and reaches
        neither. What a
        body does with its whole receiver, or with the class after its own, is
        not known here, so both are borrowed.

        Returns:
            The members its own body, or one it reaches, would answer otherwise.

        """
        borrowed: set[str] = set()
        read: set[str] = set()
        pending = [function]
        while pending:
            current = pending.pop()
            if cls._cooperates(current):
                borrowed.add("super()")
            for name in cls._receiver_reads(current) - read:
                read.add(name)
                supplier = own.get(name)
                if (
                    name == cls._WHOLE_RECEIVER
                    or name in authored
                    or (name in own and supplier is None)
                    or any(heir.get(name) is not supplier for heir in heirs)
                ):
                    borrowed.add(name)
                elif supplier is not None:
                    value = supplier.get_scope().get_names()[name].get_object()
                    if FlextInfraUtilitiesRopeRuntimeTypes.py_function(value):
                        pending.append(value)
        return borrowed

    @staticmethod
    def _cooperates(function: p.Infra.RopeSourceFunction) -> bool:
        """Whether an operation hands over to the next class of its caller.

        A call runs on the part alone, so ``super()`` there never reaches a
        class that the subfacade or its heirs place after the part.

        Returns:
            True when the body reads ``super`` without naming a class.

        """
        module = function.get_module()
        lines = module.lines
        scope = function.get_scope()
        first = lines.get_line_start(scope.get_start())
        last = lines.get_line_end(scope.get_end())
        return any(
            first <= reference.start < last
            and module.source_code[reference.end :].startswith("()")
            for reference in module.get_source_binding_index().name_references("super")
        )

    @classmethod
    def _answering_part(
        cls,
        holders: Sequence[tuple[p.Infra.RopeSourceClass, p.Infra.RopeSourceFunction]],
        authored: AbstractSet[str],
        offered: AbstractSet[str],
    ) -> tuple[p.Infra.RopeSourceClass, AbstractSet[str]]:
        """Elect the lowest part that answers as every one of its heirs would.

        The part that declares the operation opens the fewest modules. An heir
        that supplies or overrides what the operation reads answers instead.

        Returns:
            The part, with what even it borrows from the class that composes it.

        """
        suppliers = {id(part): cls._suppliers(part) for part, _value in holders}
        borrowed: AbstractSet[str] = frozenset()
        elected = holders[0][0]
        for elected, function in sorted(
            holders,
            key=lambda item: sum(other in item[0].get_mro() for other, _ in holders),
        ):
            borrowed = cls._borrowed(
                function,
                suppliers[id(elected)],
                tuple(
                    suppliers[id(heir)]
                    for heir, _value in holders
                    if heir is not elected and elected in heir.get_mro()
                ),
                authored | (offered - suppliers[id(elected)].keys()),
            )
            if not borrowed:
                break
        return elected, borrowed

    @classmethod
    def _operations(
        cls,
        parts: Sequence[p.Infra.RopeSourceClass],
        domain: Path,
        authored: AbstractSet[str],
        offered: AbstractSet[str],
    ) -> p.Result[
        Mapping[str, tuple[p.Infra.RopeSourceClass, p.Infra.RopeSourceFunction]]
    ]:
        """Elect the part that answers each public name of the domain.

        A part that overrides an operation answers instead of its ancestor. A
        class or a value nested in a part is not an operation: it stays there.

        Returns:
            The part and function by name, or every name without one owner.

        """
        result_type = r[
            Mapping[str, tuple[p.Infra.RopeSourceClass, p.Infra.RopeSourceFunction]]
        ]
        holders: dict[
            str, list[tuple[p.Infra.RopeSourceClass, p.Infra.RopePyObject]]
        ] = {}
        for part in parts:
            for name, binding in part.get_attributes().items():
                if name not in authored and cls._public_origin(name, binding, domain):
                    holders.setdefault(name, []).append((
                        part,
                        cls._called_operation(binding.get_object()),
                    ))
        elected: dict[
            str, tuple[p.Infra.RopeSourceClass, p.Infra.RopeSourceFunction]
        ] = {}
        gaps: list[str] = []
        offered = frozenset(offered).union(*(part.get_attributes() for part in parts))
        for name, found in sorted(holders.items()):
            effective = [
                (part, value)
                for part, value in found
                if not any(
                    other is not part and part in other.get_mro() and value is not held
                    for other, held in found
                )
            ]
            if len({id(value) for _part, value in effective}) != 1:
                first = effective[0][0]
                gaps.append(
                    cls._site(
                        *first.get_attributes()[name].get_definition_location(),
                        f"{name}: declared by"
                        f" {sorted(part.get_name() for part, _value in effective)}",
                    )
                )
                continue
            function = effective[0][1]
            if FlextInfraUtilitiesRopeRuntimeTypes.py_function(function):
                part, borrowed = cls._answering_part(
                    tuple((holder, function) for holder, _value in effective),
                    authored,
                    offered,
                )
                elected[name] = (part, function)
                gaps.extend(
                    cls._site(
                        function.get_module(),
                        function.get_scope().get_start(),
                        f"{part.get_name()}.{name}: reads {member}, which the part"
                        " alone does not have",
                    )
                    for member in sorted(borrowed)
                )
        if gaps:
            return result_type.fail("\n".join(gaps))
        return result_type.ok(elected)

    @classmethod
    def _member(
        cls,
        name: str,
        part: p.Infra.RopeSourceClass,
        function: p.Infra.RopeSourceFunction,
        package: str,
    ) -> p.Result[tuple[str, Mapping[str, p.Infra.RopeImportInfo]]]:
        """Render one operation with the contract its part declares.

        Returns:
            The method source and the imports its signature reads.

        """
        label = cls._site(
            function.get_module(),
            function.get_scope().get_start(),
            f"{part.get_name()}.{name}",
        )
        documentation = function.get_doc()
        result_type = r[tuple[str, Mapping[str, p.Infra.RopeImportInfo]]]
        if function.get_name() != name:
            return result_type.fail(f"{label}: another name of {function.get_name()}")
        if function.get_kind() not in {"classmethod", "staticmethod"}:
            return result_type.fail(f"{label}: an operation belongs to its class")
        contracts = r.traverse(
            tuple(
                scope.pyobject
                for scope in cls._declaring_scope(function).get_scopes()
                if scope.pyobject.get_name() == name
                and FlextInfraUtilitiesRopeRuntimeTypes.py_function(scope.pyobject)
            ),
            cls._operation_contract,
        )
        if contracts.failure:
            return result_type.fail(f"{label}: {contracts.error}")
        if any(
            argument == "part"
            for _role, argument in cls._operation_parameters(function)
        ):
            return result_type.fail(f"{label}: a parameter hides the called part")
        *overloads, (signature, _imports) = contracts.value
        silent = signature.endswith(("-> None", "-> NoReturn"))
        stated = (
            f"{cls._operation_documentation(documentation, silent=silent)}\n"
            if documentation
            else ""
        )
        body = indent(
            f"{stated}from {package} import {part.get_name()}\n\n"
            f"part = {part.get_name()}\n"
            f"{'' if silent else 'return '}"
            f"part.{name}({FlextInfraUtilitiesRopeImports.passed_arguments(function)})\n",
            "    ",
        )
        required = {
            binding: information
            for _signature, imports in contracts.value
            for binding, information in imports.items()
        }
        if overloads:
            required["overload"] = FlextInfraUtilitiesRopeRuntimeModules.from_import(
                "typing", 0, (("overload", None),)
            )
        stubs = "".join(
            f"@staticmethod\n@overload\n{stub}: ...\n\n" for stub, _imports in overloads
        )
        return result_type.ok((
            f"{stubs}@staticmethod\n{signature}:\n{body}",
            required,
        ))

    @staticmethod
    def _operation_documentation(documentation: str, *, silent: bool) -> str:
        """Repeat the summary of an operation; its part keeps the rest.

        The documentation law asks what a call returns unless the summary says
        so, and a summary that fills its line needs a section below it: the call
        then points to the part that documents it.

        Returns:
            The docstring literal, raw when the summary holds a backslash.

        """
        summary = cleandoc(documentation).partition("\n")[0]
        quoted = '"""' in summary
        prefix = "r" if "\\" in summary and not quoted else ""
        if quoted:
            summary = summary.replace("\\", "\\\\").replace('"""', '\\"\\"\\"')
        stated = silent or summary.partition(" ")[0] in {"Return", "Returns"}
        if stated and "\n" not in documentation.strip():
            return f'{prefix}"""{summary}"""'
        rest = (
            "The part documents the rest."
            if stated
            else "Returns:\n    The result of the part."
        )
        return f'{prefix}"""{summary}\n\n{rest}\n\n"""'

    @classmethod
    def _operation_parameters(
        cls, function: p.Infra.RopeSourceFunction
    ) -> tuple[tuple[str, str], ...]:
        """List what a caller passes, without the class receiver.

        Returns:
            The kind and name of each parameter.

        """
        return function.get_parameter_layout()[function.get_kind() == "classmethod" :]

    @classmethod
    def _operation_contract(
        cls, function: p.Infra.RopeSourceFunction
    ) -> p.Result[tuple[str, Mapping[str, p.Infra.RopeImportInfo]]]:
        """Copy the signature a caller sees.

        A context manager declares the generator it is written as; its caller
        sees the manager the decorator returns.

        Returns:
            The signature and the imports it reads.

        """
        result_type = r[tuple[str, Mapping[str, p.Infra.RopeImportInfo]]]
        header = cls._header(function)
        if header.failure:
            return result_type.from_failure(header)
        start, signature = header.value
        region = (start, start + len(signature))
        required: dict[str, p.Infra.RopeImportInfo] = {}
        generated = (region[1], region[1])
        decorators = cls._decorators(function) - cls._PART_DECORATORS
        if decorators == {"contextmanager"}:
            manager = "AbstractContextManager"
            required[manager] = FlextInfraUtilitiesRopeRuntimeModules.from_import(
                "contextlib", 0, ((manager, None),)
            )
            signature, skipped, length = cls._managed(signature, manager)
            generated = (start + skipped, start + skipped + length)
        elif decorators:
            return result_type.fail(
                f"decorators {sorted(decorators)} have no call form"
            )
        if function.get_kind() == "classmethod":
            _role, receiver = function.get_parameter_layout()[0]
            offset = FlextInfraUtilitiesRopeAst.name_offsets(signature, receiver)[0]
            others = signature[offset + len(receiver) :].lstrip().removeprefix(",")
            # A receiver that alone was positional-only takes its marker along.
            if others.lstrip().startswith("/"):
                others = others.lstrip()[1:].lstrip().removeprefix(",")
            signature = signature[:offset] + others.lstrip(" ")
        return cls._signature_imports(function, region, generated, required).map(
            lambda imports: (signature, imports)
        )

    @staticmethod
    def _managed(signature: str, manager: str) -> tuple[str, int, int]:
        """Return the manager of what a generator signature yields.

        Returns:
            The signature, and where the generator it replaces starts and how
            long it is.

        """
        head, arrow, returned = signature.rpartition("->")
        generator, _opening, yielded = returned.rpartition("]")[0].partition("[")
        value = " ".join(yielded.split()).removesuffix(",")
        value = value.removesuffix(", None, None")
        return f"{head}{arrow} {manager}[{value}]", len(head + arrow), len(generator)

    @staticmethod
    def _header(function: p.Infra.RopeSourceFunction) -> p.Result[tuple[int, str]]:
        """Read the signature of a function as its author wrote it.

        Returns:
            The source offset and text, from ``def`` up to the closing colon.

        """
        module = function.get_module()
        lines = module.lines
        number = function.get_scope().get_start()
        text = lines.get_line(number).lstrip()
        if not text.startswith("def "):
            return r[tuple[int, str]].fail("an async operation has no call form")
        _first, last = module.logical_lines.logical_line_in(number)
        start = lines.get_line_end(number) - len(text)
        header = module.source_code[start : lines.get_line_end(last)].rstrip()
        header = header.removesuffix("...").rstrip()
        if not header.endswith(":"):
            return r[tuple[int, str]].fail("the signature does not end its line")
        return r[tuple[int, str]].ok((start, header.removesuffix(":")))

    @staticmethod
    def _decorators(function: p.Infra.RopeSourceFunction) -> AbstractSet[str]:
        """Name the decorators of a function.

        Returns:
            The last name of each decorator.

        """
        module = function.get_module()
        number = function.get_scope().get_start() - 1
        found: set[str] = set()
        while number > 0:
            number = module.logical_lines.logical_line_in(number)[0]
            text = module.lines.get_line(number).strip()
            if text.startswith("@"):
                found.add(text[1:].partition("(")[0].rpartition(".")[2].strip())
            elif text and not text.startswith("#"):
                break
            number -= 1
        return found

    @classmethod
    def _signature_imports(
        cls,
        function: p.Infra.RopeSourceFunction,
        region: tuple[int, int],
        replaced: tuple[int, int],
        added: Mapping[str, p.Infra.RopeImportInfo],
    ) -> p.Result[Mapping[str, p.Infra.RopeImportInfo]]:
        """Resolve every module name the signature reads to its import.

        Returns:
            Each import by the name it binds, or the names that only the part
            or its module can resolve.

        """
        result_type = r[Mapping[str, p.Infra.RopeImportInfo]]
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        module = function.get_module()
        index = module.get_source_binding_index()
        scope = module.get_scope()
        builtin = c.Infra.DUPLICATE_BUILTIN_NAMES
        rebound = builtin & scope.get_defined_names().keys()
        read = {
            name
            for name in scope.get_names().keys() - (builtin - rebound)
            if any(
                region[0] <= reference.start < region[1]
                and not replaced[0] <= reference.start < replaced[1]
                for reference in index.name_references(name)
            )
        }
        required = dict(added)
        for layout in index.import_layouts():
            for imported, alias, _span in layout.aliases:
                name = alias or imported.partition(".")[0]
                if name not in read - rebound or layout.level:
                    continue
                required[name] = (
                    runtime.from_import(layout.module_name, 0, ((imported, alias),))
                    if layout.module_name
                    else runtime.normal_import(((imported, alias),))
                )
        declaring = cls._declaring_scope(function)
        own = {
            name
            for name in declaring.get_defined_names()
            if any(
                region[0] <= reference.start < region[1]
                for reference in index.name_references(name, declaring)
            )
        }
        if private := sorted((read - required.keys()) | own):
            return result_type.fail(
                f"the signature reads {private}, which only its module binds"
            )
        return result_type.ok(required)

    @classmethod
    def _without_domain(
        cls,
        module: p.Infra.RopeSourceModule,
        owner: p.Infra.RopeSourceClass,
        groups: Sequence[p.Infra.RopeSourceClass],
        domain: Path,
    ) -> str:
        """Drop the previous projection and every inherited domain part.

        Returns:
            The authored source of the subfacade.

        """
        layout = module.get_source_binding_index().class_layout(owner.get_scope())
        source = module.source_code
        inherited = [
            span
            for span, binding in layout.base_bindings
            if binding is not None
            and FlextInfraUtilitiesRopeRuntimeTypes.py_class(
                base := binding.get_object()
            )
            and (
                base in groups
                or (
                    (resource := base.get_module().get_resource()) is not None
                    and Path(resource.real_path).is_relative_to(domain)
                )
            )
        ]
        dropped = frozenset(source[start:end] for start, end in inherited)
        for span in sorted(inherited, reverse=True):
            source = cls._facade_without_base(source, span)
        source = cls._facade_without_empty_bases(source, layout.bases_insertion_offset)
        # Every group stands before the class that inherits it.
        for group in reversed(groups):
            first, last = (
                module.get_source_binding_index().class_layout(group.get_scope()).region
            )
            source = source[:first] + source[last:].lstrip("\n")
        return cls._facade_prune_dropped_imports(source, dropped, "")

    @staticmethod
    def _with_groups(
        source: str, owner_name: str, members: Mapping[str, Sequence[str]]
    ) -> str:
        """Declare the operations of each part in one class the subfacade inherits.

        Returns:
            The source with one class per declaring part before the subfacade.

        Raises:
            TypeError: If the source no longer declares the subfacade class.

        """
        if not members:
            return source
        module = FlextInfraUtilitiesRopeRuntimeModules.build_string_module(None, source)
        owner = module.get_attributes()[owner_name].get_object()
        if not FlextInfraUtilitiesRopeRuntimeTypes.py_class(owner):
            raise TypeError(owner_name)
        layout = module.get_source_binding_index().class_layout(owner.get_scope())
        declared = "".join(
            f'class _{part}:\n    """Calls to ``{part}``."""\n\n'
            + "\n".join(indent(member, "    ") for member in rendered)
            + "\n\n"
            for part, rendered in sorted(members.items())
        )
        names = ", ".join(f"_{part}" for part in sorted(members))
        # A decorator belongs to the subfacade, never to a class of calls.
        start = min(
            layout.region[0],
            *(
                module.lines.get_line_start(decorator.lineno)
                for decorator in owner.get_ast().decorator_list
            ),
            len(source),
        )
        if layout.arguments_region is None:
            at = layout.bases_insertion_offset
            bases = f"({names})"
        else:
            at = layout.arguments_region[0]
            bases = f"{names}, "
        return f"{source[:start]}{declared}{source[start:at]}{bases}{source[at:]}"


__all__: list[str] = ["FlextInfraUtilitiesFacadeOperations"]
