"""Binding-aware concrete-syntax rewrites for private imports.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import MutableMapping
from typing import TYPE_CHECKING, override

import libcst as cst
from libcst.codemod import CodemodContext
from libcst.codemod.visitors import AddImportsVisitor, RemoveImportsVisitor
from libcst.metadata import (
    ImportAssignment,
    MetadataWrapper,
    ParentNodeProvider,
    QualifiedNameProvider,
    QualifiedNameSource,
    ScopeProvider,
)

import flext_infra
from flext_infra import _utilities, t

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence

    from flext_infra import p


class FlextInfraUtilitiesSemanticCutoverPrivateImportCst:
    """Preserve source layout while moving consumers to public facades.

    Same-package absolute private imports are legal (imports are always
    absolute); only cross-owner private imports reach this rewrite.
    """

    @classmethod
    def retarget_imported_names(
        cls,
        source: str,
        owner: str,
        paths: tuple[str, str],
        *,
        member_target: Callable[[str], tuple[str, str] | None] | None = None,
    ) -> str:
        """Rewire proven imported names to an authenticated public member.

        Returns:
            Source with native import management and no lexical capture.

        """
        old, new = paths
        wrapper = MetadataWrapper(cst.parse_module(source))
        context = CodemodContext(wrapper=wrapper)
        rewrite = cls.ImportedNameRewrite(context, (owner, old, new), member_target)
        updated = wrapper.visit(rewrite)
        if updated.deep_equals(wrapper.module):
            return source
        updated = rewrite.apply_guarded_imports(updated)
        updated = AddImportsVisitor(context).transform_module(updated)
        return RemoveImportsVisitor(context).transform_module(updated).code

    class ImportedNameRewrite(cst.CSTTransformer):
        """Retarget authenticated imports while preserving lexical bindings."""

        METADATA_DEPENDENCIES = (
            QualifiedNameProvider,
            ScopeProvider,
            ParentNodeProvider,
        )

        def __init__(
            self,
            context: CodemodContext,
            identity: tuple[str, str, str],
            member_target: Callable[[str], tuple[str, str] | None] | None,
        ) -> None:
            super().__init__()
            self.context = context
            self.owner, old, self.new = identity
            self.identity = f"{self.owner}.{old}"
            self.member_target = member_target
            self.guards: dict[t.Infra.SyntaxTree.If, t.Infra.SyntaxTree.If] = {}
            self.guarded_imports: dict[t.Infra.SyntaxTree.If, CodemodContext] = {}

        @override
        def leave_If(
            self,
            original_node: t.Infra.SyntaxTree.If,
            updated_node: t.Infra.SyntaxTree.If,
        ) -> t.Infra.SyntaxTree.If:
            self.guards[original_node] = updated_node
            return updated_node

        def apply_guarded_imports(
            self, module: t.Infra.SyntaxTree.Module
        ) -> t.Infra.SyntaxTree.Module:
            """Use native import insertion within each original typing guard.

            Returns:
                The module with typing-only imports at their original boundary.

            """
            for guard, context in self.guarded_imports.items():
                updated = self.guards[guard]
                suite = updated.body
                if isinstance(
                    suite, flext_infra.FlextInfraSyntaxTree.nodes.SimpleStatementSuite
                ):
                    statements = (cst.SimpleStatementLine(body=suite.body),)
                else:
                    statements = tuple(
                        statement
                        if isinstance(
                            statement,
                            flext_infra.FlextInfraSyntaxTree.nodes.BaseCompoundStatement,
                        )
                        else cst.ensure_type(statement, cst.SimpleStatementLine)
                        for statement in cst.ensure_type(suite, cst.IndentedBlock).body
                    )
                body = AddImportsVisitor(context).transform_module(
                    cst.Module(body=statements)
                )
                module = cst.ensure_type(
                    module.deep_replace(
                        updated,
                        updated.with_changes(
                            body=(
                                updated.body.with_changes(body=body.body)
                                if isinstance(
                                    updated.body,
                                    flext_infra.FlextInfraSyntaxTree.nodes.IndentedBlock,
                                )
                                else cst.IndentedBlock(body=body.body)
                            )
                        ),
                    ),
                    cst.Module,
                )
            return module

        def import_context(
            self, node: t.Infra.SyntaxTree.Name | t.Infra.SyntaxTree.Attribute
        ) -> CodemodContext:
            """Retain the original import's native lexical typing boundary.

            Returns:
                The native insertion context for the original binding.

            Raises:
                ValueError: If the imported reference has no lexical scope.

            """
            root = _utilities.FlextInfraUtilitiesQualifiedNames.lexical_root(node)
            scope = self.get_metadata(ScopeProvider, node, None)
            if scope is None:
                msg = "imported reference has no lexical scope"
                raise ValueError(msg)
            if not isinstance(root, flext_infra.FlextInfraSyntaxTree.nodes.Name):
                return self.context
            for assignment in scope[root.value]:
                if not isinstance(assignment, ImportAssignment):
                    continue
                parent = assignment.node
                while parent is not None:
                    if isinstance(
                        parent, flext_infra.FlextInfraSyntaxTree.nodes.If
                    ) and any(
                        name.name == "typing.TYPE_CHECKING"
                        for name in self.get_metadata(
                            QualifiedNameProvider, parent.test, ()
                        )
                    ):
                        return self.guarded_imports.setdefault(parent, CodemodContext())
                    parent = self.get_metadata(ParentNodeProvider, parent, None)
            return self.context

        @override
        def leave_Name(
            self,
            original_node: t.Infra.SyntaxTree.Name,
            updated_node: t.Infra.SyntaxTree.Name,
        ) -> t.Infra.SyntaxTree.BaseExpression:
            if self.member_target is not None:
                return updated_node
            return self.retarget(original_node, updated_node, (self.owner, self.new))

        @override
        def leave_Attribute(
            self,
            original_node: t.Infra.SyntaxTree.Attribute,
            updated_node: t.Infra.SyntaxTree.Attribute,
        ) -> t.Infra.SyntaxTree.BaseExpression:
            if self.member_target is None:
                return updated_node
            names = tuple(self.get_metadata(QualifiedNameProvider, original_node, ()))
            imported = tuple(
                name
                for name in names
                if name.source is QualifiedNameSource.IMPORT
                and name.name.startswith(f"{self.identity}.")
            )
            if not imported:
                return updated_node
            if len(names) != 1:
                msg = "ambiguous imported member reference"
                raise ValueError(msg)
            target = self.member_target(imported[0].name)
            if target is None:
                return updated_node
            return self.retarget(original_node, updated_node, target)

        def retarget(
            self,
            original_node: t.Infra.SyntaxTree.Name | t.Infra.SyntaxTree.Attribute,
            updated_node: t.Infra.SyntaxTree.BaseExpression,
            target: tuple[str, str],
        ) -> t.Infra.SyntaxTree.BaseExpression:
            names = tuple(self.get_metadata(QualifiedNameProvider, original_node, ()))
            if self.member_target is None and not any(
                name.source is QualifiedNameSource.IMPORT and name.name == self.identity
                for name in names
            ):
                return updated_node
            if len(names) != 1:
                msg = "ambiguous imported reference"
                raise ValueError(msg)
            scope = self.get_metadata(ScopeProvider, original_node, None)
            if scope is None:
                msg = "imported reference has no lexical scope"
                raise ValueError(msg)
            target_module, expression = target
            target_receiver = expression.split(".")[0]
            for assignment in scope[target_receiver]:
                qualified = assignment.get_qualified_names_for(target_receiver)
                if not qualified or any(
                    name.source
                    is not (
                        QualifiedNameSource.IMPORT
                        if target_module
                        else QualifiedNameSource.LOCAL
                    )
                    or name.name
                    != (
                        f"{target_module}.{target_receiver}"
                        if target_module
                        else target_receiver
                    )
                    for name in qualified
                ):
                    msg = f"public import receiver is shadowed: {target_receiver}"
                    raise ValueError(msg)
            RemoveImportsVisitor.remove_unused_import_by_node(
                self.context, original_node
            )
            if target_module:
                AddImportsVisitor.add_needed_import(
                    self.import_context(original_node), target_module, target_receiver
                )
            return cst.parse_expression(expression)

    class _DeclaredExports(cst.CSTTransformer):
        """Relocate imports without renaming their consumer-side bindings."""

        def __init__(self, exports: Mapping[str, tuple[str, str]]) -> None:
            self.exports = exports

        @override
        def leave_ImportFrom(
            self,
            original_node: t.Infra.SyntaxTree.ImportFrom,
            updated_node: t.Infra.SyntaxTree.ImportFrom,
        ) -> (
            t.Infra.SyntaxTree.BaseSmallStatement
            | t.Infra.SyntaxTree.FlattenSentinel[t.Infra.SyntaxTree.BaseSmallStatement]
        ):

            if original_node.relative or isinstance(
                updated_node.names,
                flext_infra.FlextInfraSyntaxTree.nodes.ImportStar,
            ):
                return updated_node
            dotted_name = _utilities.FlextInfraUtilitiesQualifiedNames.dotted_name
            module = dotted_name(original_node.module)
            if not any(
                f"{module}.{dotted_name(item.name)}" in self.exports
                for item in updated_node.names
            ):
                return updated_node
            statements: list[t.Infra.SyntaxTree.BaseSmallStatement] = []
            for imported in updated_node.names:
                name = dotted_name(imported.name)
                if name is None:
                    msg = "declared export import requires a static symbol name"
                    raise ValueError(msg)
                destination = self.exports.get(f"{module}.{name}")
                replacement = imported.with_changes(comma=cst.MaybeSentinel.DEFAULT)
                destination_module = updated_node.module
                if destination is not None:
                    public_module, public_name = destination
                    asname = imported.asname
                    if asname is None and public_name != name:
                        asname = cst.AsName(cst.Name(name))
                    replacement = replacement.with_changes(
                        name=cst.Name(public_name),
                        asname=asname,
                    )
                    destination_module = cst.parse_expression(public_module)
                statements.append(
                    updated_node.with_changes(
                        module=destination_module,
                        names=(replacement,),
                        lpar=None,
                        rpar=None,
                    ),
                )
            return cst.FlattenSentinel(statements)

    @classmethod
    def relocate_declared_exports(
        cls,
        source: str,
        exports: Mapping[str, tuple[str, str]],
    ) -> str:
        """Keep lexical scopes and ``as`` aliases while selecting public owners.

        Returns:
            The resulting ``str``.

        """
        return cst.parse_module(source).visit(cls._DeclaredExports(exports)).code

    class _PrivateImportTransformer(cst.CSTTransformer):
        METADATA_DEPENDENCIES = (ParentNodeProvider, QualifiedNameProvider)

        def __init__(self, plan: p.Infra.PrivateImportRewritePlan) -> None:
            self.plan = plan

        @override
        def leave_Name(
            self,
            original_node: t.Infra.SyntaxTree.Name,
            updated_node: t.Infra.SyntaxTree.Name,
        ) -> t.Infra.SyntaxTree.BaseExpression:
            """Replace only names bound to one authenticated private identity.

            Returns:
                The resulting ``cst.BaseExpression``.

            Raises:
                ValueError: If ambiguous private import binding.

            """
            targets = {
                replacement
                for qualified_name in self.get_metadata(
                    QualifiedNameProvider,
                    original_node,
                    (),
                )
                if (replacement := self.plan.replacements.get(qualified_name.name))
                is not None
            }
            if not targets:
                return updated_node
            if len(targets) != 1:
                msg = (
                    f"ambiguous private import binding {original_node.value}: "
                    f"{sorted(targets)}"
                )
                raise ValueError(msg)
            parent = self.get_metadata(ParentNodeProvider, original_node)
            if _utilities.FlextInfraUtilitiesQualifiedNames.rebinds_name_in_place(
                parent,
                original_node,
            ):
                return updated_node
            target = targets.pop()
            # A consumer that binds the private symbol under the very alias its
            # public facade already publishes (`c`, `t`, `p`, `m`, `u`) spells
            # the final form before the cutover runs: `m.Metadata` is already
            # the target path. Rewriting the base there appends the nested
            # segment a second time and yields `m.Metadata.Metadata`.
            if (
                isinstance(parent, flext_infra.FlextInfraSyntaxTree.nodes.Attribute)
                and parent.value is original_node
                and target.startswith(f"{original_node.value}.")
                and target.endswith(f".{parent.attr.value}")
            ):
                return updated_node
            return cst.parse_expression(target)

        @override
        def leave_ImportFrom(
            self,
            original_node: t.Infra.SyntaxTree.ImportFrom,
            updated_node: t.Infra.SyntaxTree.ImportFrom,
        ) -> t.Infra.SyntaxTree.BaseSmallStatement | t.Infra.SyntaxTree.RemovalSentinel:
            """Remove cross-owner private bindings replaced by public facades.

            Returns:
                The resulting ``cst.BaseSmallStatement | cst.RemovalSentinel``.

            """
            module = _utilities.FlextInfraUtilitiesQualifiedNames.dotted_name(
                original_node.module,
            )
            module_name = module or ""
            removed = self.plan.removals.get(
                module_name,
                frozenset(),
            ) | self.plan.obsolete_imports.get(module_name, frozenset())
            canonical = {
                alias
                for alias, package in self.plan.public_imports.items()
                if package == module_name
            }
            if isinstance(
                updated_node.names, flext_infra.FlextInfraSyntaxTree.nodes.ImportStar
            ) or (not removed and not canonical):
                return updated_node
            retained = [
                imported
                for imported in updated_node.names
                if (
                    name := _utilities.FlextInfraUtilitiesQualifiedNames.dotted_name(
                        imported.name,
                    )
                )
                not in removed
                and not (name in canonical and imported.asname is None)
            ]
            if not retained:
                return cst.RemoveFromParent()
            return updated_node.with_changes(
                names=_utilities.FlextInfraUtilitiesQualifiedNames.normalized_import_aliases(
                    retained,
                    parenthesized=bool(updated_node.lpar),
                ),
            )

    class _TypeCheckingImports(cst.CSTTransformer):
        """Insert one canonical group for facades used only by annotations."""

        def __init__(self, public_imports: Mapping[str, str]) -> None:
            self.public_imports = public_imports
            self.inserted = False

        @override
        def leave_If(
            self,
            original_node: t.Infra.SyntaxTree.If,
            updated_node: t.Infra.SyntaxTree.If,
        ) -> t.Infra.SyntaxTree.If:
            """Populate the first explicit ``TYPE_CHECKING`` block.

            Returns:
                The resulting ``cst.If``.

            Raises:
                TypeError: If TYPE_CHECKING boundary must use an indented block.

            """
            if (
                self.inserted
                or not isinstance(
                    original_node.test, flext_infra.FlextInfraSyntaxTree.nodes.Name
                )
                or original_node.test.value != "TYPE_CHECKING"
            ):
                return updated_node
            if not isinstance(
                updated_node.body, flext_infra.FlextInfraSyntaxTree.nodes.IndentedBlock
            ):
                msg = "TYPE_CHECKING boundary must use an indented block"
                raise TypeError(msg)
            grouped: MutableMapping[str, list[str]] = {}
            for alias, package in sorted(self.public_imports.items()):
                grouped.setdefault(package, []).append(alias)
            imports = tuple(
                cst.parse_statement(f"from {package} import {', '.join(aliases)}\n")
                for package, aliases in sorted(grouped.items())
            )
            self.inserted = True
            return updated_node.with_changes(
                body=updated_node.body.with_changes(
                    body=imports + tuple(updated_node.body.body),
                ),
            )

    class _EmptyTypeChecking(cst.CSTTransformer):
        """Prune exhausted annotation guards without discarding their comments."""

        METADATA_DEPENDENCIES = (QualifiedNameProvider,)

        def __init__(self) -> None:
            self.removed = False
            self.type_guards: set[t.Infra.SyntaxTree.If] = set()

        @override
        def leave_If(
            self,
            original_node: t.Infra.SyntaxTree.If,
            updated_node: t.Infra.SyntaxTree.If,
        ) -> t.Infra.SyntaxTree.If:
            if any(
                name.name == "typing.TYPE_CHECKING"
                for name in self.get_metadata(
                    QualifiedNameProvider, original_node.test, set()
                )
            ):
                self.type_guards.add(updated_node)
            return updated_node

        def _prune(
            self,
            statements: Sequence[t.Infra.SyntaxTree.BaseStatement],
        ) -> tuple[
            tuple[t.Infra.SyntaxTree.BaseStatement, ...],
            tuple[t.Infra.SyntaxTree.EmptyLine, ...],
        ]:
            """Return retained statements and any trailing preserved comments.

            Returns:
                The retained suite and its pending comment lines.

            Raises:
                TypeError: If a statement cannot carry preserved leading lines.

            """
            retained: list[t.Infra.SyntaxTree.BaseStatement] = []
            pending: list[t.Infra.SyntaxTree.EmptyLine] = []
            for statement in statements:
                if (
                    isinstance(statement, flext_infra.FlextInfraSyntaxTree.nodes.If)
                    and statement in self.type_guards
                    and statement.orelse is None
                    and isinstance(
                        statement.body,
                        flext_infra.FlextInfraSyntaxTree.nodes.IndentedBlock,
                    )
                    and all(
                        isinstance(
                            line,
                            flext_infra.FlextInfraSyntaxTree.nodes.SimpleStatementLine,
                        )
                        and all(
                            isinstance(
                                item, flext_infra.FlextInfraSyntaxTree.nodes.Pass
                            )
                            for item in line.body
                        )
                        for line in statement.body.body
                    )
                ):
                    self.removed = True
                    pending.extend(statement.leading_lines)
                    header = statement.body.header
                    if header.comment is not None:
                        pending.append(cst.EmptyLine(comment=header.comment))
                    for line in statement.body.body:
                        if isinstance(
                            line,
                            flext_infra.FlextInfraSyntaxTree.nodes.SimpleStatementLine,
                        ):
                            pending.extend(line.leading_lines)
                            if line.trailing_whitespace.comment is not None:
                                pending.append(
                                    cst.EmptyLine(
                                        comment=line.trailing_whitespace.comment
                                    )
                                )
                    pending.extend(statement.body.footer)
                    continue
                replacement = statement
                if pending:
                    if not isinstance(
                        statement,
                        (
                            flext_infra.FlextInfraSyntaxTree.nodes.SimpleStatementLine,
                            flext_infra.FlextInfraSyntaxTree.nodes.BaseCompoundStatement,
                        ),
                    ):
                        msg = "statement cannot preserve exhausted guard comments"
                        raise TypeError(msg)
                    replacement = statement.with_changes(
                        leading_lines=tuple(pending) + tuple(statement.leading_lines),
                    )
                    pending.clear()
                retained.append(replacement)
            return tuple(retained), tuple(pending)

        @override
        def leave_Module(
            self,
            original_node: t.Infra.SyntaxTree.Module,
            updated_node: t.Infra.SyntaxTree.Module,
        ) -> t.Infra.SyntaxTree.Module:
            del original_node
            body, footer = self._prune(updated_node.body)
            return updated_node.with_changes(
                body=body, footer=footer + tuple(updated_node.footer)
            )

        @override
        def leave_IndentedBlock(
            self,
            original_node: t.Infra.SyntaxTree.IndentedBlock,
            updated_node: t.Infra.SyntaxTree.IndentedBlock,
        ) -> t.Infra.SyntaxTree.IndentedBlock:
            del original_node
            body, footer = self._prune(updated_node.body)
            return updated_node.with_changes(
                body=body, footer=footer + tuple(updated_node.footer)
            )

    @classmethod
    def _rewrite_private_import_source(
        cls,
        source: str,
        plan: p.Infra.PrivateImportRewritePlan,
        *,
        runtime_public_imports: frozenset[str],
    ) -> str:
        """Return a binding-proven rewrite with required public imports.

        Returns:
            A binding-proven rewrite with required public imports.

        Raises:
            ValueError: If type-only facade migration has no TYPE_CHECKING boundary; or
                if ambiguous private import binding.

        """
        public_imports = plan.public_imports
        transformer = cls._PrivateImportTransformer(plan)
        rewritten = MetadataWrapper(cst.parse_module(source)).visit(transformer)
        context = CodemodContext()
        for facade_alias in sorted(runtime_public_imports):
            package = public_imports[facade_alias]
            AddImportsVisitor.add_needed_import(context, package, facade_alias)
        rewritten = AddImportsVisitor(context).transform_module(rewritten)
        type_only_imports = {
            alias: package
            for alias, package in public_imports.items()
            if alias not in runtime_public_imports
        }
        if type_only_imports:
            type_imports = cls._TypeCheckingImports(type_only_imports)
            rewritten = rewritten.visit(type_imports)
            if not type_imports.inserted:
                msg = "type-only facade migration has no TYPE_CHECKING boundary"
                raise ValueError(msg)
        cleanup = cls._EmptyTypeChecking()
        rewritten = MetadataWrapper(rewritten).visit(cleanup)
        if cleanup.removed:
            RemoveImportsVisitor.remove_unused_import(
                context, "typing", "TYPE_CHECKING"
            )
            rewritten = RemoveImportsVisitor(context).transform_module(rewritten)
        return rewritten.code


__all__: list[str] = ["FlextInfraUtilitiesSemanticCutoverPrivateImportCst"]
