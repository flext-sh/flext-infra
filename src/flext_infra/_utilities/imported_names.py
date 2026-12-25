"""Rope retargeting of authenticated imported names.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_infra import m, p
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeModulePatch,
    FlextInfraUtilitiesRopeRuntime,
    FlextInfraUtilitiesRopeRuntimeRefactors,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Mapping


class FlextInfraUtilitiesImportedNames:
    """Rewire the reads of an imported class by its native Rope identity."""

    @classmethod
    def retarget_imported_names(
        cls,
        module: p.Infra.RopeSourceModule,
        expected: p.Infra.RopePyName,
        target: tuple[str, str],
        *,
        member_target: Callable[[str], tuple[str, str] | None] | None = None,
    ) -> str:
        """Rewire proven imported names to an authenticated public member.

        Args:
            module: The consumer, bound against its declared project.
            expected: The binding whose imported reads move.
            target: The import package and the expression that replaces a read.
            member_target: Elects the target of each member read instead; the
                class itself then stays where it is.

        Returns:
            Source with native import management and no lexical capture.

        """
        source = module.source_code
        index = module.get_source_binding_index()
        # Another public name of the same class, such as a facade letter, is a
        # different route: only the imports that name the class itself move.
        owner = expected.get_object()
        if not isinstance(owner, p.Infra.RopeNamedObject):
            return source
        imports = tuple(
            (alias or name, layout.region)
            for layout in index.import_layouts()
            if layout.module_name is not None
            for name, alias, _region in layout.aliases
            if name == owner.get_name()
        )
        edits: list[p.Infra.SourceRewrite] = []
        additions: dict[tuple[int, int], set[tuple[str, str]]] = {}
        for local in sorted({local for local, _region in imports}):
            regions = tuple(region for name, region in imports if name == local)
            for start, end in cls._imported_reads(module, local, expected):
                region = cls._serving_import(module, (local, start), regions)
                elected = (
                    (end, target)
                    if member_target is None
                    else cls._elected_member(source, (start, end), member_target)
                )
                if elected is None:
                    continue
                stop, (package, expression) = elected
                receiver = expression.partition(".")[0]
                if cls._requires_import(module, start, (package, receiver), region):
                    additions.setdefault(region, set()).add((package, receiver))
                edits.append(
                    m.Infra.SourceRewrite(start=start, end=stop, text=expression)
                )
        if not edits:
            return source
        edits.extend(cls._import_additions(source, additions))
        resource = FlextInfraUtilitiesRopeRuntime.require_file_resource(
            module.get_resource(), module.get_name()
        )
        updated = FlextInfraUtilitiesRopeRuntimeRefactors.content_change(
            resource, source, edits
        ).new_contents
        return FlextInfraUtilitiesRopeModulePatch.prune_released_imports(
            module, updated
        )

    @staticmethod
    def _imported_reads(
        module: p.Infra.RopeSourceModule,
        local: str,
        expected: p.Infra.RopePyName,
    ) -> Iterator[tuple[int, int]]:
        """Yield the reads of one local name that reach the expected object.

        Yields:
            The source range of each proven read.

        """
        index = module.get_source_binding_index()
        identity = expected.get_object()
        quoted = {
            reference[0] for reference in index.quoted_annotation_references(local)
        }
        finder = FlextInfraUtilitiesRopeRuntimeRefactors.lexical_occurrence_finder(
            module.pycore.project, local
        )
        for occurrence in finder.find_occurrences(pymodule=module):
            word = occurrence.get_word_range()
            if (
                occurrence.is_in_import_statement()
                or occurrence.is_function_keyword_parameter()
                or occurrence.get_primary_range()[0] != word[0]
            ):
                continue
            context = index.context_at(occurrence.offset)
            if context.access != "read" and occurrence.offset not in quoted:
                continue
            binding = context.environment.lookup(local)
            if binding is not None and binding.get_object() is identity:
                yield word

    @staticmethod
    def _serving_import(
        module: p.Infra.RopeSourceModule,
        read: tuple[str, int],
        regions: tuple[tuple[int, int], ...],
    ) -> tuple[int, int]:
        """Elect the import of the innermost scope that holds one read.

        Returns:
            The region of the import statement that binds the read.

        Raises:
            ValueError: If no import of the name serves the scope of the read.

        """
        name, offset = read
        scope = module.get_scope()
        reader = scope.get_inner_scope_for_offset(offset)
        served: list[tuple[int, tuple[int, int]]] = []
        for region in regions:
            owner = scope.get_inner_scope_for_offset(region[0])
            holder, distance = reader, 0
            while holder is not owner and holder.parent is not None:
                holder, distance = holder.parent, distance + 1
            if holder is owner:
                served.append((distance, region))
        if not served:
            resource = module.get_resource()
            path = resource.path if resource is not None else module.get_name()
            msg = f"no import serves the read `{name}` at {path}, offset {offset}"
            raise ValueError(msg)
        return min(served)[1]

    @staticmethod
    def _elected_member(
        source: str,
        read: tuple[int, int],
        member_target: Callable[[str], tuple[str, str] | None],
    ) -> tuple[int, tuple[str, str]] | None:
        """Elect the longest member path of one read that has a target.

        Returns:
            The end of the replaced path and its target, or nothing.

        """
        finder = FlextInfraUtilitiesRopeRuntimeRefactors.word_finder(source)
        ends: list[tuple[int, str]] = []
        path: list[str] = []
        end = read[1]
        while source[end : end + 1] == ".":
            start, end = finder.get_word_range(end + 1)
            path.append(source[start:end])
            ends.append((end, ".".join(path)))
        for stop, member in reversed(ends):
            if (target := member_target(member)) is not None:
                return stop, target
        return None

    @staticmethod
    def _requires_import(
        module: p.Infra.RopeSourceModule,
        offset: int,
        target: tuple[str, str],
        region: tuple[int, int],
    ) -> bool:
        """Prove the receiver free at one read, or already the public one.

        Returns:
            Whether the read needs the receiver imported beside the old import.

        Raises:
            ValueError: If another binding would capture the receiver.

        """
        package, receiver = target
        index = module.get_source_binding_index()
        published = [
            layout.region
            for layout in index.import_layouts()
            if layout.module_name == package
            and any(
                name == receiver and alias is None
                for name, alias, _region in layout.aliases
            )
        ]
        found = index.context_at(offset).environment.lookup(receiver)
        declared = module.get_scope().get_names().get(receiver)
        if found is not None and (
            found is not declared or bool(package) is not bool(published)
        ):
            message = f"public import receiver is shadowed: {receiver}"
            raise ValueError(message)
        # An import nested in a typing guard serves only reads of the same guard.
        source = module.source_code
        nested = region[0] > 0 and source[region[0] - 1] != "\n"
        return bool(package) and not any(
            nested or start == 0 or source[start - 1] == "\n"
            for start, _end in published
        )

    @staticmethod
    def _import_additions(
        source: str,
        additions: Mapping[tuple[int, int], set[tuple[str, str]]],
    ) -> Iterator[p.Infra.SourceRewrite]:
        """Import each new receiver at the lexical boundary of the old import.

        Yields:
            One insertion per old import statement.

        """
        for (start, end), names in additions.items():
            line = source.rfind("\n", 0, start) + 1
            indent = source[line:start]
            separator = f"\n{indent}" if not indent.strip() else "; "
            yield m.Infra.SourceRewrite(
                start=end,
                end=end,
                text="".join(
                    f"{separator}from {package} import {receiver}"
                    for package, receiver in sorted(names)
                ),
            )


__all__: list[str] = ["FlextInfraUtilitiesImportedNames"]
