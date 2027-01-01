"""Identity-preserving native type edits for class movement and nesting.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
from collections.abc import Callable, Mapping, MutableMapping
from io import StringIO
from pathlib import Path

from flext_infra import c, m, p
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeRuntimeModules,
    FlextInfraUtilitiesRopeRuntimeRefactors,
    FlextInfraUtilitiesRopeRuntimeTypes,
    FlextInfraUtilitiesRopeStructure,
)
from flext_infra._utilities._semantic_cutover import (
    FlextInfraUtilitiesSemanticFamilyTypeReferences,
)


class FlextInfraUtilitiesTypesSemanticNesting(
    FlextInfraUtilitiesSemanticFamilyTypeReferences,
):
    """Share native annotation regions and original lexical binding identity."""

    @classmethod
    def quoted_type_edits(
        cls,
        native: tuple[p.Infra.RopeProject, p.Infra.RopeResource],
        source: str,
        replacement: Callable[[p.Infra.RopeScope, str], str | None],
        *,
        protected: tuple[int, int] | None = None,
        module: p.Infra.RopePyModule | None = None,
    ) -> tuple[p.Infra.SourceRewrite, ...]:
        """Plan the edits that replace types named inside string annotations.

        Returns:
            One rewrite per string literal that names a replaced type.

        Raises:
            ValueError: If an annotation maps to no single string literal.

        """
        project, resource = native
        tree = ast.parse(source)
        constants = cls._quoted_constants(source, tree)
        if not constants:
            return ()
        # A caller that already parsed ``source`` passes its module, so the
        # scopes handed to ``replacement`` are the caller's own objects.
        if module is None:
            module = FlextInfraUtilitiesRopeRuntimeModules.build_string_module(
                project,
                source,
                resource=FlextInfraUtilitiesRopeRuntimeTypes.require_file_resource(
                    resource, resource.path
                ),
            )
        edits: list[p.Infra.SourceRewrite] = []
        generic_scopes = tuple(
            node
            for node in ast.walk(tree)
            if isinstance(
                node,
                ast.TypeAlias | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef,
            )
            and node.type_params
        )
        regions: MutableMapping[tuple[int, int], tuple[str, p.Infra.RopeScope]] = {}
        for begin, end, _literal, scope in cls.quoted_type_regions(
            source, project, module
        ):
            containing = [
                item for item in constants if item[0] <= begin < end <= item[1]
            ]
            if len(containing) != 1:
                msg = (
                    f"native quoted type has no unique original constant: {begin}:{end}"
                )
                raise ValueError(msg)
            first, last, literal = containing[0]
            regions[first, last] = literal, scope
        for (begin, end), (literal, scope) in regions.items():
            line = module.lines.get_line_number(begin)
            if protected is not None and protected[0] <= line <= protected[1]:
                continue
            parameters = frozenset(
                parameter.name
                for node in generic_scopes
                if node.end_lineno is not None
                and node.lineno <= line <= node.end_lineno
                for parameter in node.type_params
                if isinstance(parameter, c.Infra.AST_TYPE_PARAM_TYPES)
            )

            def scoped_replacement(
                current: p.Infra.RopeScope,
                expression: str,
                shadowed: frozenset[str] = parameters,
            ) -> str | None:
                if expression.partition(".")[0] in shadowed:
                    return None
                return replacement(current, expression)

            changed = cls.rewrite_type_source(
                literal, project, scope, scoped_replacement
            )
            if changed != literal:
                edits.append(
                    m.Infra.SourceRewrite(start=begin, end=end, text=repr(changed))
                )
        return tuple(edits)

    @staticmethod
    def _quoted_constants(source: str, tree: ast.Module) -> list[tuple[int, int, str]]:
        lines = [*StringIO(source, newline="")]
        constants: list[tuple[int, int, str]] = []
        for node in ast.walk(tree):
            if not isinstance(node, ast.Constant) or not isinstance(node.value, str):
                continue
            if node.end_lineno is None or node.end_col_offset is None:
                msg = "quoted type constant has no complete original source range"
                raise ValueError(msg)
            end_prefix = (
                lines[node.end_lineno - 1].encode()[: node.end_col_offset].decode()
            )
            constants.append((
                FlextInfraUtilitiesRopeRuntimeModules.source_offset(source, node),
                sum(map(len, lines[: node.end_lineno - 1])) + len(end_prefix),
                node.value,
            ))
        return constants

    @classmethod
    def rewrite_quoted_types(
        cls,
        native: tuple[p.Infra.RopeProject, p.Infra.RopeResource],
        source: str,
        replacement: Callable[[p.Infra.RopeScope, str], str | None],
        *,
        protected: tuple[int, int] | None = None,
        module: p.Infra.RopePyModule | None = None,
    ) -> str:
        """Replace the types named inside string annotations.

        Returns:
            The rewritten source.

        """
        edits = cls.quoted_type_edits(
            native,
            source,
            replacement,
            protected=protected,
            module=module,
        )
        return FlextInfraUtilitiesRopeRuntimeRefactors.content_change(
            native[1],
            source,
            edits,
        ).new_contents

    @staticmethod
    def require_nesting_binding(
        native: tuple[p.Infra.RopeProject, p.Infra.RopePyModule, p.Infra.RopeScope],
        expression: str,
        offset: int,
        sources: Mapping[Path, str],
    ) -> None:
        """Reuse native reaching-definition proof, including star provenance.

        Raises:
            ValueError: If the nesting binding is ambiguous or dynamic.

        """
        project, module, scope = native
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        proof = FlextInfraUtilitiesRopeStructure
        actual = runtime.expression_name(scope, expression)
        if isinstance(actual, p.Infra.RopeImportedName) and not (
            proof.single_reaching_declarations(module, scope, expression)
        ):
            importing = runtime.module_imports_for_pymodule(project, module)
            stars = [
                statement
                for statement in importing.imports
                if isinstance(statement.import_info, p.Infra.RopeFromImport)
                and ("*", None) in statement.import_info.names_and_aliases
                and statement.import_info.module_name
                == actual.imported_module.module_name
                and statement.import_info.level == actual.imported_module.level
            ]
            if len(stars) == 1 and proof.chain_imported_binding(
                project,
                actual,
                sources,
                visited=frozenset(),
            ):
                return
        if not proof.stable_binding_chain(
            (project, module, scope),
            expression,
            offset,
            sources,
        ):
            msg = (
                "ambiguous or dynamic native nesting binding: "
                f"{module.get_name()}.{expression}"
            )
            raise ValueError(msg)

    @staticmethod
    def _pytest_function_decorated(
        project: p.Infra.RopeProject,
        module: p.Infra.RopePyModule,
        scope: p.Infra.RopeScope,
    ) -> bool:
        """Return whether a loose function carries a pytest fixture or hook decorator.

        Returns:
            Whether the native decorator resolves to pytest.fixture or pytest.hookimpl.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        for node in module.get_ast().body:
            if (
                not isinstance(node, c.Infra.AST_FUNCTION_TYPES)
                or node.lineno != scope.get_start()
                or node.name != scope.pyobject.get_name()
            ):
                continue
            for decorator in node.decorator_list:
                expression = (
                    decorator.func if isinstance(decorator, ast.Call) else decorator
                )
                lexical = runtime.scope_at(
                    module,
                    runtime.source_offset(module.source_code, decorator),
                )
                actual = runtime.expression_name(lexical, ast.unparse(expression))
                owner = actual.get_object().get_module() if actual is not None else None
                if owner is None or owner.get_name().partition(".")[0] not in {
                    "pytest",
                    "_pytest",
                }:
                    continue
                pytest_module = (
                    FlextInfraUtilitiesRopeRuntimeTypes.require_semantic_module(
                        project.get_module("pytest"),
                    )
                )
                if any(
                    runtime.same_name(pytest_module.get_attribute(name), actual)
                    for name in ("fixture", "hookimpl")
                ):
                    return True
        return False

    @staticmethod
    def checked_type_reference(scope: p.Infra.RopeScope, expression: str) -> str:
        """Require a dotted name that still resolves to the module binding.

        Returns:
            The same expression.

        Raises:
            TypeError: If the expression is not a chain of identifiers.
            ValueError: If a local binding shadows it, or its scope has no module.

        """
        if not all(part.isidentifier() for part in expression.split(".")):
            msg = f"quoted type destination is not an identifier chain: {expression}"
            raise TypeError(msg)
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        root = expression.partition(".")[0]
        module = scope.pyobject.get_module()
        if not FlextInfraUtilitiesRopeRuntimeTypes.source_module(module):
            msg = "quoted type scope has no declaring module"
            raise ValueError(msg)
        local = runtime.expression_name(scope, root)
        global_binding = runtime.expression_name(module.get_scope(), root)
        if local is not None and (
            global_binding is None or not runtime.same_name(global_binding, local)
        ):
            msg = f"shadowed quoted type destination: {expression}"
            raise ValueError(msg)
        return expression


__all__: list[str] = ["FlextInfraUtilitiesTypesSemanticNesting"]
