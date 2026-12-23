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

from flext_infra import p
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeRuntimeModules,
    FlextInfraUtilitiesRopeRuntimeTypes,
)


class FlextInfraUtilitiesFacadeInheritedBases:
    """Retire the bases that a composed facade now provides by MRO."""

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

    @staticmethod
    def _facade_prune_dropped_imports(
        prefix: str, dropped: frozenset[str], remainder: str
    ) -> str:
        """Remove the header imports of bases the composition no longer lists.

        A base dropped from the class header (redundant through another base's
        MRO) leaves its import unused; an import that the rest of the module
        still reads stays. Only plain names imported by ``from x import ...``
        are pruned, by their own source segment, so the remaining statement
        keeps its authored layout.

        Returns:
            The module prefix without the dropped bases' unused imports.

        """
        # Usage outside the import statements: the rest of the module plus the
        # prefix itself (an enclosing facade header lives before the layout).
        usage = (
            re.sub(
                r"(?ms)^(?:from [\w.]+ import \(.*?\)|(?:from|import) [^\n]*)$",
                "",
                prefix,
            )
            + remainder
        )
        names = {
            name
            for name in dropped
            if name.isidentifier()
            and re.search(rf"\b{re.escape(name)}\b", usage) is None
        }
        for name in sorted(names):
            # One alias per line inside a parenthesized ``from`` import.
            prefix = re.sub(
                rf"(?m)^[ \t]+{re.escape(name)},?[ \t]*\n(?=(?:[ \t]+\w[^\n]*\n)*\))",
                "",
                prefix,
            )
            # An alias inside a single-line ``from`` import.
            prefix = re.sub(
                rf"(?m)^(from [\w.]+ import [^\n(]*?)\b{re.escape(name)}\b, ",
                r"\1",
                prefix,
            )
            prefix = re.sub(
                rf"(?m)^(from [\w.]+ import [^\n(]*?), {re.escape(name)}\b(?=[ \t]*$)",
                r"\1",
                prefix,
            )
            prefix = re.sub(
                rf"(?m)^from [\w.]+ import {re.escape(name)}[ \t]*\n", "", prefix
            )
        return re.sub(r"(?m)^from [\w.]+ import \(\s*\)[ \t]*\n", "", prefix)


__all__: list[str] = ["FlextInfraUtilitiesFacadeInheritedBases"]
