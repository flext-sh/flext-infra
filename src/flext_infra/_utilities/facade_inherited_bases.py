"""A class never lists a base that another of its bases already inherits.

A domain facade that starts composing a part makes the part redundant in every
class listing both, and invalid when the part comes first: Python rejects a
base that precedes its own subclass.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import re
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import ClassVar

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
    # The first argument of a call, with the calls and strings it may hold.
    FIRST_ARGUMENT: ClassVar[str] = (
        r"""(?:[^()"',]|"[^"\n]*"|'[^'\n]*'"""
        r"""|\((?:[^()]|\((?:[^()]|\([^()]*\))*\))*\))+"""
    )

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
            updated = cls._without_inherited_bases(module, facade)
            if updated is not None:
                sources[path] = updated
        return sources

    @classmethod
    def _without_inherited_bases(
        cls,
        module: p.Infra.RopeSourceModule,
        facade: Path,
        *,
        reorder: bool = False,
    ) -> str | None:
        """Drop from every class of one module the facade bases it inherits.

        With ``reorder``, a parameterized base listed before a base that
        inherits its origin moves to the end: it keeps its type arguments and
        the list becomes one Python can build.

        Returns:
            The source without those bases and their unused imports, or ``None``
            when no class lists one.

        """
        source = updated = module.source_code
        removed: list[tuple[int, int]] = []
        edits: list[tuple[int, int, str]] = []
        for owner in cls._class_scopes(module.get_scope()):
            spans, moved, last = cls._inherited_spans(module, owner, facade)
            removed.extend(spans)
            moving = moved if reorder else ()
            edits.extend((start, end, "") for start, end in (*spans, *moving))
            if moving:
                listed = "".join(f", {source[start:end]}" for start, end in moving)
                edits.append((last, last, listed))
        if not edits:
            return None
        for first, end, listed in sorted(edits, reverse=True):
            updated = (
                updated[:first] + listed + updated[first:]
                if listed
                else cls._facade_without_base(updated, (first, end))
            )
        return cls._facade_prune_dropped_imports(
            updated,
            frozenset(source[start:end].partition(".")[0] for start, end in removed),
            "",
        )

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
    ) -> tuple[tuple[tuple[int, int], ...], tuple[tuple[int, int], ...], int]:
        """Find the facade and domain parts one class already inherits.

        Only the facade and the parts of its private domain leave the list: a
        marker such as ``Protocol`` is inherited too, and Python still requires
        it. A facade listed twice keeps its first place. A parameterized base
        covers what its origin inherits, and never leaves the list itself.

        Returns:
            Source spans of the redundant base expressions, source spans of the
            parameterized parts listed before their heir, and the end of the
            last base that stays in place.

        """
        types = FlextInfraUtilitiesRopeRuntimeTypes
        domain = facade.parent / f"_{facade.stem}"
        bases = tuple(
            (span, base, origin)
            for span, binding in module
            .get_source_binding_index()
            .class_layout(scope)
            .base_bindings
            if binding is not None
            and types.py_class(
                origin := cls._facade_base_origin(base := binding.get_object())
            )
        )
        owned = tuple(
            (span, base, origin)
            for span, base, origin in bases
            if (resource := origin.get_module().get_resource()) is not None
            and (
                (path := Path(resource.real_path)) == facade
                or path.is_relative_to(domain)
            )
        )
        removed = tuple(
            span
            for span, base, _origin in owned
            if types.py_class(base)
            and any(
                other_span < span
                if other is base
                else base in cls._native_ancestors(other)
                for other_span, _base, other in bases
            )
        )
        moved = tuple(
            span
            for span, base, origin in owned
            if base is not origin
            and any(
                other_span > span and origin in cls._native_ancestors(other)
                for other_span, _base, other in bases
            )
        )
        last = max(
            (end for (start, end), _, _ in bases if (start, end) not in moved),
            default=0,
        )
        return removed, moved, last

    @staticmethod
    def _facade_base_origin(base: p.Infra.RopePyObject) -> p.Infra.RopePyObject:
        """Return the class a base declares.

        Returns:
            The origin class of a parameterized base (``Part[T]``), otherwise
            the base itself.

        """
        if not isinstance(
            base,
            FlextInfraUtilitiesRopeRuntimeTypes.runtime_type(
                "rope.base.builtins", "GenericAlias"
            ),
        ):
            return base
        return base.get_attributes()["__origin__"].get_object()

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
