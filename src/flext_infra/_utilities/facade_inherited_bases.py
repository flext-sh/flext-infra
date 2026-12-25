"""A class never lists a base that another of its bases already inherits.

A domain facade that starts composing a part makes the part redundant in every
class listing both, and invalid when the part comes first: Python rejects a
base that precedes its own subclass.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path
from typing import ClassVar

from rope.base import ast

from flext_infra import p
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeRuntimeModules,
    FlextInfraUtilitiesRopeRuntimeTypes,
)


class FlextInfraUtilitiesFacadeInheritedBases:
    """Retire the bases that a composed facade now provides by MRO."""

    # What a body reads when it uses its receiver without naming a member.
    _WHOLE_RECEIVER: ClassVar[str] = "the class itself"
    _MEMBER_ACCESS: ClassVar[re.Pattern[str]] = re.compile(r"\s*\.\s*(\w+)")
    _NAMED_ACCESS: ClassVar[re.Pattern[str]] = re.compile(
        r"\b(?:has|get)attr\(\s*\w+\s*,\s*([\"'])(\w+)\1\s*[,)]"
    )
    _OF_CLASS: ClassVar[re.Pattern[str]] = re.compile(r"^(?:mro|__\w+__)$")
    _DISCARDED: ClassVar[re.Pattern[str]] = re.compile(
        r"[ \t]*(?:_ =|del) \w+[ \t]*(?:#.*)?"
    )
    # A private name alone in a string, which some call may ask of an object.
    _QUOTED: ClassVar[re.Pattern[str]] = re.compile(r"""["'](_[A-Za-z]\w*)["']""")

    @classmethod
    def facade_inherited_base_sources(
        cls, project: p.Infra.RopeProject, facade: Path, name: str
    ) -> Mapping[Path, str]:
        """Drop the inherited bases beside one facade in every class.

        A generated facade needs it too: its generator reads the previous
        projection, which must stay a class Python accepts.

        Returns:
            The rewritten modules, without the unused imports of their bases.

        """
        sources: dict[Path, str] = {}
        for path in sorted(
            Path(resource.real_path) for resource in project.get_python_files()
        ):
            source = project.source_text(path)
            if path == facade or name not in source:
                continue
            module = FlextInfraUtilitiesRopeRuntimeTypes.require_source_module(
                project.get_pymodule(
                    FlextInfraUtilitiesRopeRuntimeModules.file_resource_at(
                        project, path
                    )
                )
            )
            spans = tuple(
                span
                for owner in cls._class_scopes(module.get_scope())
                for span in cls._inherited_spans(module, owner, facade)
            )
            if not spans:
                continue
            updated = source
            for span in sorted(spans, reverse=True):
                updated = cls._facade_without_base(updated, span)
            sources[path] = cls._facade_prune_dropped_imports(
                updated, frozenset(source[start:end] for start, end in spans), ""
            )
        return sources

    @classmethod
    def _class_scopes(cls, scope: p.Infra.RopeScope) -> Iterator[p.Infra.RopeScope]:
        """Walk every class scope of a module, nested namespaces included.

        Yields:
            Each class scope in source order.

        """
        for nested in scope.get_scopes():
            if nested.get_kind() == "Class":
                yield nested
            yield from cls._class_scopes(nested)

    @classmethod
    def _inherited_spans(
        cls,
        module: p.Infra.RopeSourceModule,
        scope: p.Infra.RopeScope,
        facade: Path,
    ) -> tuple[tuple[int, int], ...]:
        """Find the facade and domain parts one class already inherits.

        Only the facade and the parts of its private domain leave the list: a
        marker such as ``Protocol`` is inherited too, and Python still requires
        it. A facade listed twice keeps its first place.

        Returns:
            Source spans of the redundant base expressions.

        """
        types = FlextInfraUtilitiesRopeRuntimeTypes
        domain = facade.parent / f"_{facade.stem}"
        bases = tuple(
            (span, base)
            for span, binding in module
            .get_source_binding_index()
            .class_layout(scope)
            .base_bindings
            if binding is not None and types.py_class(base := binding.get_object())
        )
        return tuple(
            span
            for span, base in bases
            if (resource := base.get_module().get_resource()) is not None
            and (
                (path := Path(resource.real_path)) == facade
                or path.is_relative_to(domain)
            )
            and any(
                other_span < span
                if other is base
                else base in cls._native_ancestors(other)
                for other_span, other in bases
            )
        )

    @staticmethod
    def _functions(
        owner: p.Infra.RopeSourceClass,
    ) -> tuple[p.Infra.RopeSourceFunction, ...]:
        """List the functions a class declares itself.

        Returns:
            Every declared function, each overload included.

        """
        return tuple(
            scope.pyobject
            for scope in owner.get_scope().get_scopes()
            if FlextInfraUtilitiesRopeRuntimeTypes.py_function(scope.pyobject)
        )

    @classmethod
    def _receiver_reads(
        cls, owner: p.Infra.RopeSourceClass | p.Infra.RopeSourceFunction
    ) -> frozenset[str]:
        """Name what a class or one function reads through its own receiver.

        Returns:
            The members read from the receiver, whatever its parameter is called,
            and ``_WHOLE_RECEIVER`` when the body uses the receiver itself. A
            receiver that the body only discards reads nothing.

        """
        types = FlextInfraUtilitiesRopeRuntimeTypes
        functions: tuple[p.Infra.RopeSourceFunction, ...] = ()
        if types.py_class(owner):
            functions = cls._functions(owner)
        elif types.py_function(owner):
            functions = (owner,)
        module = types.require_source_module(owner.get_module())
        index = module.get_source_binding_index()

        def discarded(name: str, scope: p.Infra.RopeScope) -> bool:
            return all(
                cls._DISCARDED.fullmatch(
                    module.lines.get_line(module.lines.get_line_number(place.start))
                )
                for place in index.name_references(name, scope)
            )

        return frozenset(
            cls._member_read(module, reference)
            for function in functions
            if function.get_kind() in {"classmethod", "method"}
            for _role, receiver in function.get_parameter_layout()[:1]
            for reference in index.name_references(receiver, function.get_scope())
            if not (
                cls._DISCARDED.fullmatch(
                    module.lines.get_line(module.lines.get_line_number(reference.start))
                )
                and discarded("_", function.get_scope())
            )
        )

    @staticmethod
    def _imported_names(module: p.Infra.RopeSourceModule) -> Mapping[str, str]:
        """Map each name that an import binds to the name it has at its origin.

        Returns:
            The original name by the bound one.

        """
        return {
            alias or imported: imported
            for layout in module.get_source_binding_index().import_layouts()
            for imported, alias, _span in layout.aliases
        }

    @classmethod
    def _named_reads(
        cls, module: p.Infra.RopeSourceModule
    ) -> Iterator[tuple[str, int]]:
        """Find the private members that a module asks of an object by their name.

        A receiver that asks itself is read where its class stands.

        Yields:
            Each name with its line.

        """
        origins = cls._imported_names(module)
        for node in ast.walk(module.get_ast()):
            holder, names = cls._asked_names(node, origins)
            if holder is None or (
                isinstance(holder, ast.Name) and holder.id in {"cls", "self"}
            ):
                continue
            for name in names:
                if isinstance(name, ast.Constant) and cls._QUOTED.fullmatch(
                    repr(name.value)
                ):
                    yield str(name.value), name.lineno

    @classmethod
    def _asked_names(
        cls, node: ast.AST, origins: Mapping[str, str]
    ) -> tuple[ast.AST | None, Sequence[ast.AST]]:
        """Read what one expression asks of an object by name.

        Returns:
            The object, none when nothing is asked, and each place of a name.

        """
        if isinstance(node, ast.Subscript):
            return cls._namespace_holder(node.value, origins), (node.slice,)
        if not isinstance(node, ast.Call):
            return None, ()
        called = cls._called_name(node, origins)
        if called.endswith("attrgetter"):
            return node.func, node.args
        if called.endswith(("attr", "patch.object")):
            keywords = (item.value for item in node.keywords)
            return (*node.args, node.func)[0], (*node.args[1:2], *keywords)
        if isinstance(node.func, ast.Attribute):
            return cls._namespace_holder(node.func.value, origins), node.args[:1]
        return None, ()

    @classmethod
    def _namespace_holder(
        cls, node: ast.AST, origins: Mapping[str, str]
    ) -> ast.AST | None:
        """Open ``vars(item)`` or ``item.__dict__``.

        Returns:
            The object whose namespace it is, or none for any other expression.

        """
        if isinstance(node, ast.Attribute) and node.attr == "__dict__":
            return node.value
        if (
            isinstance(node, ast.Call)
            and node.args
            and cls._called_name(node, origins) == "vars"
        ):
            return node.args[0]
        return None

    @staticmethod
    def _called_name(node: ast.Call, origins: Mapping[str, str]) -> str:
        """Name what a call calls, whatever name its import binds.

        Returns:
            The dotted name, with the original name of an imported one.

        """
        head, dot, rest = ast.unparse(node.func).partition(".")
        return f"{origins.get(head, head)}{dot}{rest}"

    @classmethod
    def _member_read(
        cls, module: p.Infra.RopeSourceModule, receiver: p.Infra.RopeSourceFragment
    ) -> str:
        """Read the member that follows a receiver, on its line or on a later one.

        ``hasattr`` and ``getattr`` with a literal name read that member alone. What
        Python keeps for each class, such as ``__name__``, tells the class itself.

        Returns:
            The member name, or ``_WHOLE_RECEIVER`` when no member follows.

        """
        source = module.source_code
        read = cls._MEMBER_ACCESS.match(source, receiver.end)
        if read is None:
            opened = len(source[: receiver.start].rstrip()) - len("getattr(")
            read = cls._NAMED_ACCESS.match(source, max(opened, 0))
        name = read[read.re.groups] if read else ""
        return cls._OF_CLASS.sub("", name) or cls._WHOLE_RECEIVER

    @staticmethod
    def _declaring_scope(function: p.Infra.RopeSourceFunction) -> p.Infra.RopeScope:
        """Open the scope of the class that declares one operation.

        Returns:
            The scope around the function; a module function has its module.

        Raises:
            ValueError: If Rope gives the function no enclosing scope.

        """
        scope = function.get_scope().parent
        if scope is None:
            msg = f"function has no declaring scope: {function.get_name()}"
            raise ValueError(msg)
        return scope

    @staticmethod
    def _native_ancestors(
        owner: p.Infra.RopeSourceClass,
    ) -> tuple[p.Infra.RopePyObject, ...]:
        """Return every native ancestor class of ``owner`` (excluding itself).

        Returns:
            The transitive native superclasses.

        """
        seen: dict[int, p.Infra.RopePyObject] = {}
        pending = list(owner.get_superclasses())
        while pending:
            ancestor = pending.pop()
            if id(ancestor) in seen:
                continue
            seen[id(ancestor)] = ancestor
            if FlextInfraUtilitiesRopeRuntimeTypes.py_class(ancestor):
                pending.extend(ancestor.get_superclasses())
        return tuple(seen.values())

    @staticmethod
    def _facade_without_base(source: str, span: tuple[int, int]) -> str:
        """Remove one base expression with its separator, and its emptied line.

        Returns:
            The source without that base.

        """
        blanks = " \t"
        first, last = span
        while last < len(source) and source[last] in blanks:
            last += 1
        if last < len(source) and source[last] == ",":
            last += 1
            while last < len(source) and source[last] in blanks:
                last += 1
        else:
            while first > 0 and source[first - 1] in blanks:
                first -= 1
            if first > 0 and source[first - 1] == ",":
                first -= 1
        line_start = source.rfind("\n", 0, first) + 1
        if not source[line_start:first].strip() and source[last : last + 1] == "\n":
            first, last = line_start, last + 1
        return source[:first] + source[last:]

    @classmethod
    def _facade_prune_dropped_imports(
        cls, prefix: str, dropped: frozenset[str], remainder: str
    ) -> str:
        """Remove the header imports of bases the composition no longer lists.

        A base dropped from the class header (redundant through another base's
        MRO) leaves its import unused; an import that the rest of the module
        still reads stays. Only plain names imported by ``from x import ...``
        are pruned, by their own source region, so the remaining statement
        keeps its authored layout.

        Returns:
            The module prefix without the dropped bases' unused imports.

        """
        # The prefix stops where a class starts: a class makes it a module.
        layouts = tuple(
            layout
            for layout in FlextInfraUtilitiesRopeRuntimeModules
            .build_string_module(None, f"{prefix}class _: ...\n")
            .get_source_binding_index()
            .import_layouts()
            if layout.module_name or layout.level
        )
        # A name may be read as code or inside a quoted type.
        usage = prefix + remainder
        for layout in reversed(layouts):
            first, last = layout.region
            usage = usage[:first] + usage[last:]
        words = frozenset(re.findall(r"\w+", usage))
        for layout in reversed(layouts):
            retired = [
                span
                for name, alias, span in layout.aliases
                if (alias or name) in dropped and (alias or name) not in words
            ]
            if len(retired) == len(layout.aliases):
                first, last = layout.region
                if not prefix[prefix.rfind("\n", 0, first) + 1 : first].strip():
                    first = prefix.rfind("\n", 0, first) + 1
                prefix = prefix[:first] + prefix[last:].removeprefix("\n")
                continue
            for span in reversed(retired):
                prefix = cls._facade_without_base(prefix, span)
        return prefix


__all__: list[str] = ["FlextInfraUtilitiesFacadeInheritedBases"]
