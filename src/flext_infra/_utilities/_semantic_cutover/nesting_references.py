"""Binding-aware reference rewrites for automatic class nesting.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
from collections.abc import Callable, Mapping, MutableMapping, Sequence
from io import StringIO
from pathlib import Path
from typing import override

import libcst as cst
from libcst.codemod import CodemodContext
from libcst.codemod.visitors import AddImportsVisitor, ImportItem
from libcst.metadata import (
    Assignment,
    CodePosition,
    CodeRange,
    ImportAssignment,
    MetadataWrapper,
    ParentNodeProvider,
    PositionProvider,
    ScopeProvider,
)

from flext_infra import FlextInfraSyntaxTree, c, p, t
from flext_infra._utilities import FlextInfraUtilitiesQualifiedNames
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeCore,
    FlextInfraUtilitiesRopeRuntimeModules,
    FlextInfraUtilitiesRopeRuntimeTypes,
    FlextInfraUtilitiesRopeStructure,
)
from flext_infra._utilities._semantic_cutover import (
    FlextInfraUtilitiesSemanticCutoverNestingModuleAliases,
    FlextInfraUtilitiesTypesSemanticNesting,
)


class FlextInfraUtilitiesSemanticCutoverNestingReferences(
    FlextInfraUtilitiesSemanticCutoverNestingModuleAliases,
):
    """Rewrite imports and usages of classes moved below a module owner."""

    class _NestingTransformer(cst.CSTTransformer):
        """Rewrite one module's imports and references to the nested owners."""

        METADATA_DEPENDENCIES = (
            ParentNodeProvider,
            ScopeProvider,
            PositionProvider,
        )

        def __init__(
            self,
            *,
            module_bindings: tuple[
                Mapping[str, Mapping[str, str]],
                Mapping[str, p.Infra.RopeResource],
                frozenset[str],
            ],
            definitions: Mapping[str, str],
            native: tuple[p.Infra.RopeProject, p.Infra.RopeFile],
            inventory: tuple[str, Mapping[Path, str]],
            resolvers: tuple[
                Callable[..., str],
                Callable[[t.Infra.SyntaxTree.BaseStatement], str | None],
                Callable[..., tuple[str, str]],
            ],
        ) -> None:
            source, sources = inventory
            bindings_by_module, providers_by_module, self.spellings = module_bindings
            self.imported_module, self.member_name, self.import_route = resolvers
            self.bindings_by_module = bindings_by_module
            self.definitions = definitions
            self.sources = sources
            self.project, self.resource = native
            self.original = FlextInfraUtilitiesRopeCore.resolve_pymodule(
                self.project,
                self.resource,
            )
            self.module_name = self.original.get_name()
            self.is_package_init = Path(self.resource.real_path).name == c.Infra.INIT_PY
            if source != self.original.source_code:
                msg = "nesting reference proof requires the immutable original source"
                raise ValueError(msg)
            self.line_offsets = [0]
            # Python ends a line only at a newline, never at a form feed.
            for line in StringIO(source, newline=""):
                self.line_offsets.append(self.line_offsets[-1] + len(line))
            self.quoted: MutableMapping[tuple[int, int], p.Infra.SourceRewrite] = {}
            self.elected_source = source
            self.identities: list[
                tuple[p.Infra.RopePyName, p.Infra.RopeSemanticModule, str]
            ] = []
            for module, bindings in bindings_by_module.items():
                provider = FlextInfraUtilitiesRopeRuntimeTypes.require_semantic_module(
                    FlextInfraUtilitiesRopeCore.resolve_pymodule(
                        self.project,
                        providers_by_module[module],
                    ),
                )
                self.identities.extend(
                    (provider.get_attribute(name), provider, f"{owner}.{name}")
                    for name, owner in bindings.items()
                )
            self.future_annotations = False
            self.wildcard_names: set[str] = set()
            self.retired_imports: set[str] = set()
            # Imports are known by their source order, the same in both trees.
            self.proven_imports: set[tuple[int, str]] = set()
            self.import_ordinal = 0

        def _destination(
            self, module: str, prefix: str, scope: p.Infra.RopeScope
        ) -> str:
            runtime = FlextInfraUtilitiesRopeRuntimeModules
            root, separator, suffix = prefix.partition(".")
            if module == self.original.get_name():
                selected = prefix
            else:
                elected_module = runtime.build_string_module(
                    self.project,
                    self.elected_source,
                    resource=self.resource,
                )
                self.elected_source, selected = runtime.import_binding(
                    self.project,
                    elected_module,
                    module,
                    root,
                )
                if separator:
                    selected = f"{selected}.{suffix}"
            current = runtime.build_string_module(
                self.project,
                self.elected_source,
                resource=self.resource,
            )
            selected_root = selected.partition(".")[0]
            previous = runtime.expression_name(self.original.get_scope(), selected_root)
            elected_binding = runtime.expression_name(
                current.get_scope(), selected_root
            )
            if (
                module != self.original.get_name()
                and previous is not None
                and not runtime.same_name(previous, elected_binding)
            ):
                msg = f"occupied native nesting destination: {selected}"
                raise ValueError(msg)
            return FlextInfraUtilitiesTypesSemanticNesting.checked_type_reference(
                scope,
                selected,
            )

        def _moved_matches(
            self, actual: p.Infra.RopePyName | None
        ) -> list[tuple[p.Infra.RopeSemanticModule, str]]:
            """Match one binding to the moved members it is declared by.

            Native name comparison equates bindings by their builtin value, so
            ``LIMIT = len`` alone would claim every ``len``. A moved member is
            the binding itself: its declaration site must be the same too.

            Returns:
                The provider and destination of every matching moved member.

            """
            if actual is None:
                return []
            site = self._declaration_site(actual)
            return [
                (origin, bound)
                for identity, origin, bound in self.identities
                if FlextInfraUtilitiesRopeRuntimeModules.same_name(identity, actual)
                and self._declaration_site(identity) == site
            ]

        @staticmethod
        def _declaration_site(
            name: p.Infra.RopePyName,
        ) -> tuple[str | None, int | None]:
            """Locate one declaration by file and line.

            A quoted annotation is resolved over a second parse of its module,
            so the module object itself does not identify the declaration.

            Returns:
                The declaring file, when it has one, and the line.

            """
            holder, line = name.get_definition_location()
            resource = None if holder is None else holder.get_resource()
            return (None if resource is None else resource.path), line

        def _replacement(
            self,
            scope: p.Infra.RopeScope,
            expression: str,
            offset: int,
        ) -> str | None:
            if expression.rpartition(".")[-1] not in self.spellings:
                return None
            runtime = FlextInfraUtilitiesRopeRuntimeModules
            root = expression.partition(".")[0]
            actual = runtime.expression_name(scope, expression)
            matches = self._moved_matches(actual)
            root_binding = runtime.expression_name(scope, root)
            if not matches and not isinstance(root_binding, p.Infra.RopeAssignedName):
                return None
            proof = FlextInfraUtilitiesRopeStructure
            declarations = proof.single_reaching_declarations(
                self.original,
                scope,
                root,
            )
            self._reject_ambiguous_alias(expression, declarations)
            if not matches:
                return None
            FlextInfraUtilitiesTypesSemanticNesting.require_nesting_binding(
                (self.project, self.original, scope),
                expression,
                offset,
                self.sources,
            )
            replacements = {
                self._matched_destination(scope, expression, actual, match)
                for match in matches
            }
            if len(replacements) != 1:
                msg = (
                    "ambiguous native nesting destinations: "
                    f"{expression}: {sorted(replacements)}"
                )
                raise ValueError(msg)
            return replacements.pop()

        def _reject_ambiguous_alias(
            self,
            expression: str,
            declarations: Sequence[tuple[p.Infra.LogicalStatement, int]],
        ) -> None:
            runtime = FlextInfraUtilitiesRopeRuntimeModules
            if len(declarations) > 1:
                for row, _offset in declarations:
                    if row.category not in {
                        c.Infra.StatementCategory.IMPORT,
                        c.Infra.StatementCategory.FROM_IMPORT,
                    }:
                        continue
                    imported = runtime.build_string_module(
                        self.project,
                        row.text.strip(),
                        resource=self.resource,
                    )
                    candidate = runtime.expression_name(
                        imported.get_scope(), expression
                    )
                    if self._moved_matches(candidate):
                        msg = (
                            "ambiguous or reassigned native "
                            f"nesting alias: {expression}"
                        )
                        raise ValueError(msg)

        def _matched_destination(
            self,
            scope: p.Infra.RopeScope,
            expression: str,
            actual: p.Infra.RopePyName | None,
            match: tuple[p.Infra.RopeSemanticModule, str],
        ) -> str:
            runtime = FlextInfraUtilitiesRopeRuntimeModules
            origin, bound = match
            owner, member = bound.split(".", maxsplit=1)
            receiver, separator, _name = expression.rpartition(".")
            provider = origin
            if separator:
                receiver_name = runtime.expression_name(scope, receiver)
                if receiver_name is None:
                    msg = f"unresolved native nesting receiver: {expression}"
                    raise ValueError(msg)
                provider = FlextInfraUtilitiesRopeRuntimeTypes.require_semantic_module(
                    receiver_name.get_object(),
                )
            elif isinstance(actual, p.Infra.RopeImportedName):
                provider = FlextInfraUtilitiesRopeRuntimeTypes.require_semantic_module(
                    actual.imported_module.get_object(),
                )
            module, prefix = self.import_route(
                self.project,
                (provider, origin),
                owner,
                self.sources,
                consumer=self.original.get_name(),
            )
            destination = (
                f"{receiver}.{prefix}"
                if separator and module == provider.get_name()
                else self._destination(module, prefix, scope)
            )
            return f"{destination}.{member}"

        def type_reference(
            self,
            scope: p.Infra.RopeScope,
            expression: str,
        ) -> str | None:
            """Rewrite a quoted reference through its longest moved prefix.

            Returns:
                The rewritten reference, or ``None`` when no prefix of the
                dotted expression names a moved member.

            """
            offset = len(self.original.source_code)
            parts = expression.split(".")
            for size in range(len(parts), 0, -1):
                moved = self._replacement(scope, ".".join(parts[:size]), offset)
                if moved is not None:
                    return ".".join((moved, *parts[size:]))
            return None

        def prove_imports(self) -> None:
            """Prove every member import before any reference reads it.

            The proof that retires an import also admits its local spelling, so
            the import and its uses are always rewritten together.
            """
            imports = sorted(
                (
                    node
                    for node in ast.walk(self.original.get_ast())
                    if isinstance(node, ast.ImportFrom)
                ),
                key=lambda node: (node.lineno, node.col_offset),
            )
            for ordinal, node in enumerate(imports, start=1):
                for alias in node.names:
                    if alias.name == "*" or not self._imports_moved(node, alias):
                        continue
                    self.proven_imports.add((ordinal, alias.name))
                    self.spellings |= {alias.asname or alias.name}

        def rewrites_module(self) -> bool:
            """Report whether any occurrence here can reach a moved member.

            A plain name assigned here declares a member instead of reading it,
            so a module that only declares members needs no reference rewrite.

            Returns:
                Whether the module holds a quoted edit, a retired import, a
                wildcard, an export list or a spelling of a moved member.

            """
            if self.quoted or self.proven_imports:
                return True
            declared: set[ast.expr] = set()
            for node in ast.walk(self.original.get_ast()):
                match node:
                    case ast.Assign(targets=targets):
                        declared.update(
                            target for target in targets if isinstance(target, ast.Name)
                        )
                    case ast.AnnAssign(target=ast.Name() as target):
                        declared.add(target)
                    case (
                        ast.Name(id="__all__")
                        | ast.ImportFrom(names=[ast.alias(name="*")])
                    ):
                        return True
                    case ast.Name(id=name) | ast.Attribute(attr=name) if (
                        name in self.spellings and node not in declared
                    ):
                        return True
                    case ast.Global(names=names) | ast.Nonlocal(names=names) if (
                        not self.spellings.isdisjoint(names)
                    ):
                        return True
                    case _:
                        pass
            return False

        def _span(self, node: t.Infra.SyntaxTree.CSTNode) -> CodeRange:
            """Read the total position metadata through an explicit default.

            The sentinel default in libcst's ``get_metadata`` binds the return
            to the sentinel class for solvers that ignore the provider's
            element type; the explicit default restores the typed range and
            the guard keeps a missing resolution loud instead of silent.

            Returns:
                The resolved original source range.

            Raises:
                ValueError: The declared position dependency did not resolve.

            """
            span = self.get_metadata(
                PositionProvider,
                node,
                CodeRange(CodePosition(-1, -1), CodePosition(-1, -1)),
            )
            if span.start.line < 1 or span.end.line < 1:
                msg = "position metadata is declared and must resolve"
                raise ValueError(msg)
            return span

        def _quoted_literal(
            self,
            original_node: t.Infra.SyntaxTree.BaseExpression,
            updated_node: t.Infra.SyntaxTree.BaseExpression,
        ) -> t.Infra.SyntaxTree.BaseExpression:
            position = self._span(original_node)
            start = self.line_offsets[position.start.line - 1] + position.start.column
            end = self.line_offsets[position.end.line - 1] + position.end.column
            edit = self.quoted.pop((start, end), None)
            return cst.parse_expression(edit.text) if edit is not None else updated_node

        @override
        def leave_SimpleString(
            self,
            original_node: t.Infra.SyntaxTree.SimpleString,
            updated_node: t.Infra.SyntaxTree.SimpleString,
        ) -> t.Infra.SyntaxTree.BaseExpression:
            return self._quoted_literal(original_node, updated_node)

        @override
        def leave_ConcatenatedString(
            self,
            original_node: t.Infra.SyntaxTree.ConcatenatedString,
            updated_node: t.Infra.SyntaxTree.ConcatenatedString,
        ) -> t.Infra.SyntaxTree.BaseExpression:
            return self._quoted_literal(original_node, updated_node)

        @staticmethod
        def _alias_name(asname: t.Infra.SyntaxTree.AsName) -> str:
            """Return the bound alias identifier, rejecting impossible shapes.

            libcst types ``AsName.name`` as ``Name | Tuple | List``, but import
            aliases parsed from valid Python can only carry a ``Name``
            (``import x as (a, b)`` is a SyntaxError); Tuple/List belong to
            ``WithItem``/``ExceptHandler`` clauses only.

            Returns:
                The bound alias identifier, rejecting impossible shapes.

            Raises:
                TypeError: If unsupported import alias target.

            """
            if not isinstance(asname.name, FlextInfraSyntaxTree.nodes.Name):
                msg = f"unsupported import alias target: {type(asname.name).__name__}"
                raise TypeError(msg)
            return asname.name.value

        def _import_module(self, node: t.Infra.SyntaxTree.ImportFrom) -> str:
            return self.imported_module(
                node,
                module_name=self.module_name,
                is_package_init=self.is_package_init,
            )

        def _imports_moved(self, node: ast.ImportFrom, alias: ast.alias) -> bool:
            """Admit an import only through its original native declaration.

            Returns:
                Whether the import binds a moved member.

            Raises:
                ValueError: When the import has no imported-name provenance or
                    is ambiguous.

            """
            runtime = FlextInfraUtilitiesRopeRuntimeModules
            name = alias.name
            imported = runtime.build_string_module(
                self.project,
                ast.unparse(node),
                resource=self.resource,
            )
            actual = imported.get_scope().get_names().get(alias.asname or name)
            matches = self._moved_matches(actual)
            if not matches:
                return False
            match actual:
                case p.Infra.RopeImportedName():
                    provider = (
                        FlextInfraUtilitiesRopeRuntimeTypes.require_semantic_module(
                            actual.imported_module.get_object(),
                        )
                    )
                case _:
                    msg = (
                        f"native nesting import has no imported-name provenance: {name}"
                    )
                    raise ValueError(msg)
            if len(matches) != 1:
                msg = f"ambiguous native nesting import: {provider.get_name()}.{name}"
                raise ValueError(msg)
            origin, bound = matches[0]
            owner, _member = bound.split(".", maxsplit=1)
            module, prefix = self.import_route(
                self.project,
                (provider, origin),
                owner,
                self.sources,
                consumer=self.original.get_name(),
            )
            self._destination(module, prefix, self.original.get_scope())
            return True

        @override
        def visit_ImportFrom(self, node: t.Infra.SyntaxTree.ImportFrom) -> None:

            self.import_ordinal += 1
            if (
                isinstance(node.module, FlextInfraSyntaxTree.nodes.Name)
                and node.module.value == "__future__"
                and not isinstance(node.names, FlextInfraSyntaxTree.nodes.ImportStar)
                and any(
                    isinstance(alias.name, FlextInfraSyntaxTree.nodes.Name)
                    and alias.name.value == "annotations"
                    for alias in node.names
                )
            ):
                self.future_annotations = True
            bindings = self.bindings_by_module.get(self._import_module(node), {})
            if not bindings:
                return
            if isinstance(node.names, FlextInfraSyntaxTree.nodes.ImportStar):
                self.wildcard_names.update(bindings)

        def _resolves_bare_after_nesting(
            self, node: t.Infra.SyntaxTree.CSTNode
        ) -> bool:
            """Report whether a moved class stays reachable by its bare name here.

            References are rewritten before the structural move, so the current
            tree cannot answer this; the plan can. A nested class suite looks
            names up in the module globals, and the owner name is not bound
            until that class statement finishes, so the planner leaves both
            ends of an immediate suite reference at module level. A method body
            does not see the owner scope either, so there the qualified form is
            the one that resolves when the method later runs. A class header
            belongs to the suite around the class, so only a class body decides
            the name; a nested model's decorator in the owner body keeps the
            bare name of a member that moved above it. An annotation
            inside a class that is itself being nested does not resolve as a
            bare name: the undefined-name gate rejects it, including the
            class's own annotations. An annotation directly on the owner still
            sees those siblings. Walking outward, a function body therefore
            means qualify, an annotation inside a moved class means qualify,
            and any other reference that lands in the owner body keeps the
            bare name. Lazy alias values see their immediate class namespace;
            aliases inside a moved child qualify references to the outer owner.

            Returns:
                The resulting ``bool``.

            """
            child: t.Infra.SyntaxTree.CSTNode = node
            in_annotation = False
            current: t.Infra.SyntaxTree.CSTNode | None = self.get_metadata(
                ParentNodeProvider,
                node,
                None,
            )
            nodes = FlextInfraSyntaxTree.nodes
            while current is not None:
                if isinstance(current, nodes.Annotation | nodes.TypeAlias):
                    in_annotation = True
                else:
                    verdict = self._enclosing_scope_verdict(
                        current, child, in_annotation=in_annotation
                    )
                    if verdict is not None:
                        return verdict
                child = current
                current = self.get_metadata(ParentNodeProvider, current, None)
            return False

        def _enclosing_scope_verdict(
            self,
            current: t.Infra.SyntaxTree.CSTNode,
            child: t.Infra.SyntaxTree.CSTNode,
            *,
            in_annotation: bool,
        ) -> bool | None:
            """Decide the bare-name verdict at one enclosing node of the walk.

            Returns:
                The verdict when ``current`` decides the scope of the
                reference that reached it through ``child``, else ``None`` to
                keep walking outward.

            """
            nodes = FlextInfraSyntaxTree.nodes
            if isinstance(current, nodes.FunctionDef | nodes.Lambda):
                # Decorators and defaults run in the enclosing scope; only the
                # body is a function scope. Annotations are tracked separately
                # because a nested class does not bind its name for the
                # undefined-name gate.
                function_scope = child is current.body or (
                    in_annotation and self.future_annotations
                )
                return False if function_scope else None
            if isinstance(
                current,
                nodes.ListComp | nodes.SetComp | nodes.DictComp | nodes.GeneratorExp,
            ):
                return False
            if isinstance(current, nodes.ClassDef) and child is current.body:
                return self._class_body_keeps_bare_name(
                    current.name.value, in_annotation=in_annotation
                )
            if isinstance(current, nodes.Module):
                # A moved module binding executes in the owner body.
                member = (
                    self.member_name(child)
                    if isinstance(child, nodes.BaseStatement)
                    else None
                )
                # An alias isolated in its own declaration class no longer
                # sees the owner's namespace, only its own.
                return member in self.definitions and not (
                    in_annotation and "." in self.definitions[member]
                )
            return None

        def _class_body_keeps_bare_name(
            self, name: str, *, in_annotation: bool
        ) -> bool:
            """Decide a reference that lands in the body of class ``name``.

            Returns:
                ``True`` when the class is the owner or a moved member and the
                reference is not an annotation inside a class being nested.

            """
            if in_annotation and name in self.definitions:
                return False
            return name in self.definitions or name in set(self.definitions.values())

        def _single_binding(
            self,
            original_node: t.Infra.SyntaxTree.CSTNode,
        ) -> str | None:
            """Authorize one reference in the immutable original native scope.

            Returns:
                The binding root identifier, or ``None`` when the reference
                resolves to a type parameter or a non-binding shape.

            Raises:
                ValueError: When a lambda parameter or a comprehension target
                    hides the destination.

            """
            if not isinstance(original_node, FlextInfraSyntaxTree.nodes.BaseExpression):
                return None
            root = original_node
            while isinstance(root, FlextInfraSyntaxTree.nodes.Attribute):
                root = root.value
            if self._type_parameter_root(root):
                return None
            current = self.get_metadata(ParentNodeProvider, original_node, None)
            while isinstance(
                current,
                FlextInfraSyntaxTree.nodes.Attribute
                | FlextInfraSyntaxTree.nodes.ImportAlias
                | FlextInfraSyntaxTree.nodes.AsName,
            ):
                current = self.get_metadata(ParentNodeProvider, current, None)
            if isinstance(current, FlextInfraSyntaxTree.IMPORT_TYPES):
                return None
            expression = FlextInfraUtilitiesQualifiedNames.dotted_name(original_node)
            if (
                expression is None
                or expression.rpartition(".")[-1] not in self.spellings
            ):
                return None
            position = self._span(original_node).start
            runtime = FlextInfraUtilitiesRopeRuntimeModules
            offset = self.line_offsets[position.line - 1] + position.column
            scope = runtime.reading_scope(
                self.original, offset, expression.partition(".")[0]
            )
            if scope is None:
                return None
            actual = runtime.expression_name(scope, expression)
            self._validate_wildcard_binding(original_node, root, expression, actual)
            replacement = self._replacement(scope, expression, offset)
            if replacement is not None:
                destination = replacement.partition(".")[0]
                if runtime.reading_scope(self.original, offset, destination) is None:
                    msg = f"shadowed native nesting destination: {replacement}"
                    raise ValueError(msg)
            return replacement

        def _validate_wildcard_binding(
            self,
            original_node: t.Infra.SyntaxTree.CSTNode,
            root: t.Infra.SyntaxTree.BaseExpression,
            expression: str,
            actual: p.Infra.RopePyName | None,
        ) -> None:
            if actual is None and expression in self.wildcard_names:
                lexical = self.get_metadata(ScopeProvider, original_node, None)
                if lexical is None or not lexical[expression]:
                    msg = f"unresolved native wildcard nesting reference: {expression}"
                    raise ValueError(msg)
            if actual is None and isinstance(root, FlextInfraSyntaxTree.nodes.Name):
                lexical = self.get_metadata(ScopeProvider, root, None)
                if (
                    lexical is not None
                    and any(
                        isinstance(binding, ImportAssignment)
                        for binding in lexical[root.value]
                    )
                    and expression in self.wildcard_names
                ):
                    msg = f"unresolved native nesting import reference: {expression}"
                    raise ValueError(msg)

        def _type_parameter_root(self, root: t.Infra.SyntaxTree.CSTNode) -> bool:
            if not isinstance(root, FlextInfraSyntaxTree.nodes.Name):
                return False
            scope = self.get_metadata(ScopeProvider, root, None)
            # Native assignments distinguish type parameters from module aliases.
            return scope is not None and any(
                isinstance(binding, Assignment)
                and isinstance(
                    binding.node,
                    FlextInfraSyntaxTree.nodes.TypeVar
                    | FlextInfraSyntaxTree.nodes.TypeVarTuple
                    | FlextInfraSyntaxTree.nodes.ParamSpec,
                )
                for binding in scope[root.value]
            )

        @override
        def leave_Name(
            self,
            original_node: t.Infra.SyntaxTree.Name,
            updated_node: t.Infra.SyntaxTree.Name,
        ) -> t.Infra.SyntaxTree.BaseExpression:

            parent = self.get_metadata(ParentNodeProvider, original_node)
            if FlextInfraUtilitiesQualifiedNames.rebinds_name_in_place(
                parent,
                original_node,
            ):
                return updated_node
            if (
                isinstance(
                    parent,
                    FlextInfraSyntaxTree.nodes.ClassDef
                    | FlextInfraSyntaxTree.nodes.FunctionDef
                    | FlextInfraSyntaxTree.nodes.TypeAlias
                    | FlextInfraSyntaxTree.nodes.TypeVar
                    | FlextInfraSyntaxTree.nodes.TypeVarTuple
                    | FlextInfraSyntaxTree.nodes.ParamSpec,
                )
                and parent.name is original_node
            ) or (
                isinstance(
                    parent,
                    FlextInfraSyntaxTree.nodes.AssignTarget
                    | FlextInfraSyntaxTree.nodes.AnnAssign,
                )
                and parent.target is original_node
            ):
                return updated_node
            if original_node.value in self.definitions and (
                self._resolves_bare_after_nesting(original_node)
            ):
                return updated_node
            bound = self._single_binding(original_node)
            return cst.parse_expression(bound) if bound is not None else updated_node

        @override
        def leave_Attribute(
            self,
            original_node: t.Infra.SyntaxTree.Attribute,
            updated_node: t.Infra.SyntaxTree.Attribute,
        ) -> t.Infra.SyntaxTree.BaseExpression:
            bound = self._single_binding(original_node)
            if bound is None:
                return updated_node
            return cst.parse_expression(bound)

        @override
        def leave_ImportFrom(
            self,
            original_node: t.Infra.SyntaxTree.ImportFrom,
            updated_node: t.Infra.SyntaxTree.ImportFrom,
        ) -> t.Infra.SyntaxTree.BaseSmallStatement | t.Infra.SyntaxTree.RemovalSentinel:

            if isinstance(updated_node.names, FlextInfraSyntaxTree.nodes.ImportStar):
                return updated_node
            del original_node
            aliases: list[t.Infra.SyntaxTree.ImportAlias] = []
            seen: set[tuple[str, str]] = set()
            for imported in updated_node.names:
                name = (
                    FlextInfraUtilitiesQualifiedNames.dotted_name(imported.name) or ""
                )
                if (self.import_ordinal, name) in self.proven_imports:
                    self.retired_imports.add(
                        self._alias_name(imported.asname) if imported.asname else name,
                    )
                    continue
                rewritten = imported
                identity = (
                    FlextInfraUtilitiesQualifiedNames.dotted_name(rewritten.name) or "",
                    self._alias_name(rewritten.asname) if rewritten.asname else "",
                )
                if identity not in seen:
                    seen.add(identity)
                    aliases.append(rewritten)
            if not aliases:
                return cst.RemoveFromParent()
            return updated_node.with_changes(
                names=FlextInfraUtilitiesQualifiedNames.normalized_import_aliases(
                    aliases,
                    parenthesized=bool(updated_node.lpar),
                ),
            )

        @override
        def leave_Assign(
            self,
            original_node: t.Infra.SyntaxTree.Assign,
            updated_node: t.Infra.SyntaxTree.Assign,
        ) -> t.Infra.SyntaxTree.BaseSmallStatement:

            del original_node
            return FlextInfraUtilitiesQualifiedNames.filter_exports(
                updated_node,
                self.definitions.keys() | self.retired_imports,
            )

        @override
        def leave_AnnAssign(
            self,
            original_node: t.Infra.SyntaxTree.AnnAssign,
            updated_node: t.Infra.SyntaxTree.AnnAssign,
        ) -> t.Infra.SyntaxTree.BaseSmallStatement:

            del original_node
            return FlextInfraUtilitiesQualifiedNames.filter_exports(
                updated_node,
                self.definitions.keys() | self.retired_imports,
            )

    @staticmethod
    def _moved_spellings(
        names: frozenset[str], sources: Mapping[Path, str]
    ) -> frozenset[str]:
        """Collect every spelling that can name one of the moved members.

        A reference ends in the member's own name or in the alias an import
        gave it, in any planned module it was republished through; each module
        adds the local names of the imports it proves. Any other spelling
        needs no native resolution.

        Returns:
            The member names and all their import aliases.

        """
        aliases = {
            (alias.name, alias.asname)
            for source in sources.values()
            for node in ast.walk(ast.parse(source))
            if isinstance(node, ast.ImportFrom)
            for alias in node.names
            if alias.asname is not None
        }
        spellings: frozenset[str] = frozenset()
        while spellings != names:
            spellings = names
            names |= {local for name, local in aliases if name in names}
        return spellings

    @staticmethod
    def _assignment_targets(
        statement: t.Infra.SyntaxTree.BaseSmallStatement,
    ) -> tuple[t.Infra.SyntaxTree.BaseAssignTargetExpression, ...]:
        """Return the targets one assignment statement binds.

        Returns:
            The bound targets, or an empty tuple for other statements.

        """
        targets: Sequence[t.Infra.SyntaxTree.BaseAssignTargetExpression] = ()
        if isinstance(statement, FlextInfraSyntaxTree.nodes.AnnAssign):
            targets = [statement.target]
        elif isinstance(statement, FlextInfraSyntaxTree.nodes.Assign):
            targets = [item.target for item in statement.targets]
        return tuple(targets)

    @classmethod
    def _member_name(cls, node: t.Infra.SyntaxTree.BaseStatement) -> str | None:
        """Return the name one module-level member statement defines.

        Returns:
            The class, function or single-target binding name, else ``None``.

        """
        if isinstance(node, FlextInfraSyntaxTree.DEFINITION_TYPES):
            return node.name.value
        if (
            not isinstance(node, FlextInfraSyntaxTree.nodes.SimpleStatementLine)
            or len(node.body) != 1
        ):
            return None
        statement = node.body[0]
        if isinstance(statement, FlextInfraSyntaxTree.nodes.TypeAlias):
            return statement.name.value
        targets = cls._assignment_targets(statement)
        if (
            len(targets) != 1
            or not isinstance(targets[0], FlextInfraSyntaxTree.nodes.Name)
            or (
                isinstance(statement, FlextInfraSyntaxTree.nodes.AnnAssign)
                and statement.value is None
            )
        ):
            return None
        return targets[0].value

    @classmethod
    def _rewrite_class_nesting_references(
        cls,
        source: str,
        *,
        native: tuple[p.Infra.RopeProject, p.Infra.RopeFile],
        bindings: tuple[
            Mapping[str, Mapping[str, str]],
            Mapping[str, p.Infra.RopeResource],
            frozenset[str],
        ],
        definitions: Mapping[str, str],
        sources: Mapping[Path, str],
    ) -> str:
        """Return binding-proven import and usage rewrites without effects.

        Returns:
            Binding-proven import and usage rewrites without effects.

        Raises:
            ValueError: When a native nesting quote range is left unmatched.

        """
        transformer = cls._NestingTransformer(
            module_bindings=bindings,
            definitions=definitions,
            native=native,
            inventory=(source, sources),
            resolvers=(
                cls._imported_module,
                cls._member_name,
                cls._nesting_import_route,
            ),
        )
        transformer.prove_imports()
        edits = FlextInfraUtilitiesTypesSemanticNesting.quoted_type_edits(
            native,
            source,
            transformer.type_reference,
        )
        transformer.quoted.update(((edit.start, edit.end), edit) for edit in edits)
        if not transformer.rewrites_module():
            return source
        updated = MetadataWrapper(
            cst.parse_module(source),
            unsafe_skip_copy=True,
        ).visit(transformer)
        if transformer.quoted:
            msg = f"unmatched native nesting quote ranges: {sorted(transformer.quoted)}"
            raise ValueError(msg)
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        original = runtime.module_imports_for_pymodule(native[0], transformer.original)
        elected = runtime.module_imports_for_pymodule(
            native[0],
            runtime.build_string_module(
                native[0],
                transformer.elected_source,
                resource=native[1],
            ),
        )
        insertions: list[ImportItem] = []
        for statement in elected.imports:
            info = statement.import_info
            previous = [
                old.import_info
                for old in original.imports
                if type(old.import_info) is type(info)
                and (
                    not isinstance(info, p.Infra.RopeFromImport)
                    or (
                        isinstance(old.import_info, p.Infra.RopeFromImport)
                        and old.import_info.module_name == info.module_name
                        and old.import_info.level == info.level
                    )
                )
            ]
            added = [
                pair
                for pair in info.names_and_aliases
                if not any(pair in old.names_and_aliases for old in previous)
            ]
            if added:
                insertions.extend(
                    ImportItem(
                        module_name=info.module_name,
                        obj_name=name,
                        alias=alias,
                        relative=info.level,
                    )
                    if isinstance(info, p.Infra.RopeFromImport)
                    else ImportItem(module_name=name, alias=alias)
                    for name, alias in added
                )
        if not insertions:
            return updated.code
        return (
            AddImportsVisitor(CodemodContext(), imports=insertions)
            .transform_module(updated)
            .code
        )


__all__: list[str] = ["FlextInfraUtilitiesSemanticCutoverNestingReferences"]
