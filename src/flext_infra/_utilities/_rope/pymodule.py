"""Rope PyModule / identifier helpers — concern of FlextInfraUtilitiesRopeCore.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import overload

from flext_infra import c, p
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeAst,
    FlextInfraUtilitiesRopeRuntimeBase,
    FlextInfraUtilitiesRopeRuntimeModules,
    FlextInfraUtilitiesRopeRuntimeTypes,
)


class FlextInfraUtilitiesRopeCorePyModule:
    """PyModule resolution + import-table + identifier-offset helpers.

    Composed into FlextInfraUtilitiesRopeCore via inheritance so the helpers
    stay reachable as ``FlextInfraUtilitiesRopeCore.<method>`` for all callers.
    """

    @staticmethod
    def find_identifier_offset_in_lines(
        lines: Sequence[str],
        *,
        line: int,
        symbol: str,
        pyname: p.Infra.RopePyName | None = None,
    ) -> int | None:
        """Return the absolute offset of one exact identifier token on a line.

        Rope returns definition line numbers but not the column for many ``PyName``
        variants. Using ``str.find(symbol)`` is incorrect because it can match a
        substring inside another token or keyword, e.g. ``except ... as e``.
        This helper resolves the first exact identifier token equal to ``symbol``
        on the reported line for lexical callers. Inventory callers supply the
        binding: candidate tokens are resolved by Rope and compared to that exact
        binding. When a line also reads the same binding, Rope's source index
        identifies its unique write; multiple writes remain ambiguous.

        Returns:
            The absolute offset of one exact identifier token on a line.

        Raises:
            RuntimeError: If the binding has no defining module or matching tokens
                are ambiguous on its definition line.
            TypeError: If Rope returns an invalid identifier index.

        """
        # Rope and ``ast`` number lines at "\n" only, while a caller's
        # ``str.splitlines`` also splits at a form feed: number them again.
        rows = "".join(lines).split("\n")
        lines = [f"{row}\n" for row in rows[:-1]] + ([rows[-1]] if rows[-1] else [])
        if line < 1 or line > len(lines):
            return None
        line_start = sum(len(item) for item in lines[: line - 1])
        source_line = lines[line - 1]
        matches = FlextInfraUtilitiesRopeAst.name_offsets("".join(lines), symbol)
        if not isinstance(matches, tuple) or not all(
            isinstance(offset, int) for offset in matches
        ):
            msg = "rope name index contains invalid offsets"
            raise TypeError(msg)
        offsets = tuple(
            offset
            for offset in matches
            if line_start <= offset < line_start + len(source_line)
        )
        if pyname is None:
            return next(iter(offsets), None)
        pymodule = pyname.get_definition_location()[0]
        if pymodule is None:
            msg = f"rope definition binding has no module: {symbol}:{line}"
            raise RuntimeError(msg)
        matching_offsets = tuple(
            offset
            for offset in offsets
            if FlextInfraUtilitiesRopeRuntimeModules.name_definition_resource_path(
                pymodule,
                offset,
                expected_binding=pyname,
            )
            is not None
        )
        if len(
            matching_offsets
        ) > 1 and FlextInfraUtilitiesRopeRuntimeTypes.source_module(pymodule):
            index = pymodule.get_source_binding_index()
            accesses = tuple(
                index.context_at(offset).access for offset in matching_offsets
            )
            if accesses.count("write") == 1 and all(
                access in {"read", "write"} for access in accesses
            ):
                return matching_offsets[accesses.index("write")]
        if len(matching_offsets) > 1:
            msg = f"rope definition binding token is ambiguous: {symbol}:{line}"
            raise RuntimeError(msg)
        return matching_offsets[0] if matching_offsets else None

    @staticmethod
    def resolvable_module_resource(resource: p.Infra.RopeResource) -> bool:
        """Whether the resource can own a Python module for rope's resolver.

        A plain data directory (no ``__init__.py``, no sibling source module)
        owns no module: rope's ``find_module`` still reports it, and handing
        it to ``resolve_pymodule`` would fail loud on a non-PyModule.

        Returns:
            The resulting ``bool``.

        """
        if FlextInfraUtilitiesRopeRuntimeTypes.file_resource(resource):
            return True
        path = Path(resource.real_path)
        return (path / "__init__.py").is_file() or path.with_suffix(".py").is_file()

    @staticmethod
    @overload
    def resolve_pymodule(
        rope_project: p.Infra.RopeProject,
        resource: p.Infra.RopeFile,
    ) -> p.Infra.RopeSourceModule: ...

    @staticmethod
    @overload
    def resolve_pymodule(
        rope_project: p.Infra.RopeProject,
        resource: p.Infra.RopeResource,
    ) -> p.Infra.RopeParsedModule: ...

    @staticmethod
    def resolve_pymodule(
        rope_project: p.Infra.RopeProject,
        resource: p.Infra.RopeResource,
    ) -> p.Infra.RopeParsedModule:
        """Resolve modules and packages with Python's namespace precedence.

        A sibling source module takes precedence over an uninitialized data
        directory; an initialized package retains precedence over that module.

        Returns:
            The resulting ``p.Infra.RopeParsedModule``.

        Raises:
            TypeError: The native result is not parsed, or a file returned a
                non-source module.

        """
        pymodule = FlextInfraUtilitiesRopeRuntimeTypes.require_parsed_module(
            rope_project.get_pymodule(resource)
            if FlextInfraUtilitiesRopeRuntimeTypes.file_resource(resource)
            else rope_project.get_relative_module(resource.name, resource.parent, 1),
        )
        if FlextInfraUtilitiesRopeRuntimeTypes.file_resource(
            resource
        ) and not FlextInfraUtilitiesRopeRuntimeTypes.source_module(pymodule):
            msg = "rope file resource returned a non-source module"
            raise TypeError(msg)
        return pymodule

    @classmethod
    def package_initializer(
        cls,
        rope_project: p.Infra.RopeProject,
        package: str,
    ) -> p.Infra.RopeSourceModule | None:
        """Elect a package's source initializer without executing it.

        The project's module finder elects the package folder, searching the
        project's source folders before its python path, and the initializer
        is parsed through the project's own view.

        Returns:
            The source initializer, or ``None`` when ``package`` is not a
            package with an initializer on the project's search path.

        """
        resource = rope_project.find_module(package)
        if resource is None or FlextInfraUtilitiesRopeRuntimeTypes.file_resource(
            resource
        ):
            return None
        initializer = Path(resource.real_path) / c.Infra.INIT_PY
        if not initializer.is_file():
            return None
        return cls.resolve_pymodule(
            rope_project,
            FlextInfraUtilitiesRopeRuntimeModules.file_resource_at(
                rope_project, initializer
            ),
        )

    @staticmethod
    def resolve_module_imports(
        rope_project: p.Infra.RopeProject,
        resource: p.Infra.RopeResource,
    ) -> p.Infra.RopeModuleImports:
        """Resolve the module import table, raising when rope cannot build it.

        Returns:
            The resulting ``p.Infra.RopeModuleImports``.

        Raises:
            RuntimeError: If rope module import table unavailable for.

        """
        runtime_errors: tuple[type[BaseException], ...] = (
            *FlextInfraUtilitiesRopeRuntimeBase.runtime_errors(),
            TypeError,
        )
        try:
            module_imports = (
                FlextInfraUtilitiesRopeRuntimeModules.module_imports_for_pymodule(
                    rope_project,
                    FlextInfraUtilitiesRopeCorePyModule.resolve_pymodule(
                        rope_project,
                        resource,
                    ),
                )
            )
        except runtime_errors as exc:
            msg = (
                "rope module import table unavailable for "
                f"{resource.path}: {type(exc).__name__}: {exc!s}"
            )
            raise RuntimeError(msg) from exc
        result: p.Infra.RopeModuleImports = module_imports
        return result


__all__: list[str] = ["FlextInfraUtilitiesRopeCorePyModule"]
