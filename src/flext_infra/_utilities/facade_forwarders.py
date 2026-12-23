"""A domain facade inherits the operation its part declares, never repeats it.

The module ``x.py`` publishes the private domain ``_x`` by native MRO. A facade
method whose only statement returns the same call on a part adds a second
declaration of one operation. The part's method takes the published name and the
facade method is retired, so composition alone publishes the operation. Rope
owns every binding, callable layout and occurrence read here.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping, MutableMapping, Sequence
from pathlib import Path

from rope.base import ast

from flext_infra import c, m, p, r
from flext_infra._utilities._rope import (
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
        """Plan the sources whose parts publish the facade's forwarded names.

        Returns:
            Each changed source, no source when nothing is forwarded, or the
            first published name its part cannot take.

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
        retired: list[ast.stmt] = []
        published: dict[int, tuple[str, str, p.Infra.RopePyName]] = {}
        for statement in owner.get_ast().body:
            forwarded = cls._forwarded(owner, statement, domain)
            if forwarded is None:
                continue
            name, part, method, binding = forwarded
            previous = published.setdefault(
                id(binding.get_object()), (method, name, binding)
            )
            taken = name != method and name in part.get_attributes()
            if taken or previous[1] != name:
                return result_type.fail(
                    f"{facade}: {owner_name}.{name} forwards to"
                    f" {part.get_name()}.{method}, which cannot take that name"
                )
            retired.append(statement)
        if not retired:
            return result_type.ok({})
        rewrites: MutableMapping[Path, list[p.Infra.SourceRewrite]] = {
            facade: cls._retirements(
                module,
                (*cls._unused_guards(module.get_ast(), retired), *retired),
                emptied=len(retired) == len(owner.get_ast().body),
            )
        }
        for method, name, binding in published.values():
            if method != name:
                cls._rename(project, (method, name, binding), facade, rewrites)
        return result_type.ok({
            path: FlextInfraUtilitiesRopeRuntimeRefactors.content_change(
                FlextInfraUtilitiesRopeRuntimeModules.file_resource_at(project, path),
                project.source_text(path),
                edits,
            ).new_contents
            for path, edits in rewrites.items()
        })

    @classmethod
    def _forwarded(
        cls, owner: p.Infra.RopeSourceClass, statement: ast.stmt, domain: Path
    ) -> tuple[str, p.Infra.RopeSourceClass, str, p.Infra.RopePyName] | None:
        """Resolve the part operation a facade method repeats unchanged.

        Returns:
            The published name, the part, its method name and binding, or
            ``None`` when the statement has any behavior of its own.

        """
        if not isinstance(statement, c.Infra.AST_FUNCTION_TYPES):
            return None
        function = owner.get_attributes()[statement.name].get_object()
        body = [item for item in statement.body if not isinstance(item, ast.ImportFrom)]
        match body[ast.get_docstring(statement) is not None :]:
            case [
                ast.Return(value=ast.Call(func=ast.Attribute(attr=method)) as call)
            ] if isinstance(function, p.Infra.RopeSourceFunction):
                receiver = call.func.value
            case _:
                return None
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        holder = runtime.resolve_symbol(function.get_scope(), receiver)
        part = None if holder is None else holder.get_object()
        if not FlextInfraUtilitiesRopeRuntimeTypes.py_class(part):
            return None
        origin = part.get_module().get_resource()
        if origin is None or not Path(origin.real_path).is_relative_to(domain):
            return None
        binding = part.get_attributes()[method]
        target = binding.get_object()
        if (
            not isinstance(target, p.Infra.RopeSourceFunction)
            or "method" in {function.get_kind(), target.get_kind()}
            or cls._signature(function) != cls._signature(target)
            or not cls._repeats(call, cls._signature(function)[0])
        ):
            return None
        return statement.name, part, method, binding

    @staticmethod
    def _signature(
        function: p.Infra.RopeSourceFunction,
    ) -> tuple[tuple[tuple[str, str], ...], Mapping[str, str]]:
        """Read the contract of a call made on the class.

        A class method and a static method are called alike there, so the
        implicit class parameter is no part of the contract.

        Returns:
            The explicit parameters and their defaults.

        """
        return (
            function.get_parameter_layout()[function.get_kind() == "classmethod" :],
            {
                name: ast.dump(default)
                for name, default in function.get_parameter_defaults().items()
                if isinstance(default, ast.expr)
            },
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

    @staticmethod
    def _unused_guards(
        tree: ast.Module, retired: Sequence[ast.stmt]
    ) -> tuple[ast.stmt, ...]:
        """Select the type-only import blocks that only retired methods read.

        Returns:
            Each block whose every imported name is unused afterwards.

        """
        dropped = {id(node) for item in retired for node in ast.walk(item)}
        used = {
            node.id
            for node in ast.walk(tree)
            if isinstance(node, ast.Name) and id(node) not in dropped
        }
        return tuple(
            statement
            for statement in tree.body
            if isinstance(statement, ast.If)
            and isinstance(statement.test, ast.Name)
            and statement.test.id == "TYPE_CHECKING"
            and not statement.orelse
            and all(
                isinstance(item, ast.ImportFrom)
                and used.isdisjoint(alias.asname or alias.name for alias in item.names)
                for item in statement.body
            )
        )

    @staticmethod
    def _retirements(
        module: p.Infra.RopeSourceModule,
        retired: Sequence[ast.stmt],
        *,
        emptied: bool,
    ) -> list[p.Infra.SourceRewrite]:
        """Remove whole statements; an ``emptied`` class body keeps a ``pass``.

        Returns:
            One disjoint removal per retired statement.

        """
        offsets = [0]
        for line in module.source_code.splitlines(keepends=True):
            offsets.append(offsets[-1] + len(line))
        last = retired[-1]
        return [
            m.Infra.SourceRewrite(
                start=offsets[
                    min(
                        item.lineno
                        for item in (
                            statement,
                            *(
                                statement.decorator_list
                                if isinstance(statement, c.Infra.AST_FUNCTION_TYPES)
                                else ()
                            ),
                        )
                    )
                    - 1
                ],
                end=offsets[statement.end_lineno or statement.lineno],
                text=f"{' ' * last.col_offset}pass\n"
                if emptied and statement is last
                else "",
            )
            for statement in retired
        ]

    @staticmethod
    def _rename(
        project: p.Infra.RopeProject,
        operation: tuple[str, str, p.Infra.RopePyName],
        facade: Path,
        rewrites: MutableMapping[Path, list[p.Infra.SourceRewrite]],
    ) -> None:
        """Give the part's method its published name at every native occurrence."""
        method, name, binding = operation
        finder = FlextInfraUtilitiesRopeRuntimeRefactors.create_occurrence_finder(
            project,
            method,
            binding,
            imports=False,
            options=m.Infra.RopeOccurrenceOptions(in_hierarchy=True),
        )
        retired = tuple(rewrites[facade])
        for resource in project.get_python_files():
            path = Path(resource.real_path)
            if method not in project.source_text(path):
                continue
            for occurrence in finder.find_occurrences(resource=resource):
                start, end = occurrence.get_word_range()
                if path == facade and any(
                    item.start <= start < item.end for item in retired
                ):
                    continue
                rewrites.setdefault(path, []).append(
                    m.Infra.SourceRewrite(start=start, end=end, text=name)
                )


__all__: list[str] = ["FlextInfraUtilitiesFacadeForwarders"]
