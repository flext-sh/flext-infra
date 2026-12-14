"""Concrete-syntax rewrites for compatibility-alias cutovers.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import override

import libcst as cst
from libcst.metadata import (
    CodeRange,
    MetadataWrapper,
    ParentNodeProvider,
    PositionProvider,
    QualifiedName,
    QualifiedNameProvider,
    QualifiedNameSource,
    Scope,
    ScopeProvider,
)

from flext_infra import FlextInfraSyntaxTree, _utilities, p, t


class FlextInfraUtilitiesSemanticCutoverAliasCst:
    """Preserve formatting while alias ownership is cut over."""

    class _AliasTransformer(cst.CSTTransformer):
        """Rewrite qualified alias reads and retire retired local bindings."""

        METADATA_DEPENDENCIES = (
            ParentNodeProvider,
            QualifiedNameProvider,
            ScopeProvider,
        )

        def __init__(
            self,
            plan: p.Infra.CompatibilityAliasRewritePlan,
            positions: Mapping[t.Infra.SyntaxTree.CSTNode, CodeRange],
        ) -> None:
            self.plan = plan
            self.positions = positions

        def _qualified_names(
            self, node: t.Infra.SyntaxTree.CSTNode
        ) -> frozenset[QualifiedName]:
            """Verify the lexical receiver before trusting dotted import metadata.

            Returns:
                Qualified identities consistent with the lexical receiver.

            """
            names = tuple(self.get_metadata(QualifiedNameProvider, node, ()))
            if isinstance(node, FlextInfraSyntaxTree.nodes.Attribute) and any(
                name.name in self.plan.qualified_aliases
                or any(
                    name.name == alias.rpartition(".")[0]
                    for alias in self.plan.qualified_aliases
                )
                or name.name
                in {
                    "builtins.getattr",
                    "builtins.hasattr",
                    "builtins.setattr",
                    "builtins.delattr",
                }
                for name in names
            ):
                return _utilities.FlextInfraUtilitiesQualifiedNames.prove_import_root(
                    names,
                    tuple(
                        self.get_metadata(
                            QualifiedNameProvider,
                            (_utilities.FlextInfraUtilitiesQualifiedNames).lexical_root(
                                node
                            ),
                            (),
                        ),
                    ),
                )
            return frozenset(names)

        def _alias_target(
            self, node: t.Infra.SyntaxTree.Name | t.Infra.SyntaxTree.Attribute
        ) -> tuple[str, str] | None:
            """Require all possible bindings to agree before changing a reference.

            Returns:
                The unique alias destination and its proven identity, or None
                for an unrelated reference.

            Raises:
                ValueError: If a retiring binding has competing identities.

            """
            names = self._qualified_names(node)
            if (
                isinstance(node, FlextInfraSyntaxTree.nodes.Name)
                and node.value in self.plan.upstream_aliases
            ):
                position = self.positions[node].start
                if (position.line, position.column) in self.plan.preserved_reads:
                    return None
                upstream_read = any(
                    name.source is QualifiedNameSource.IMPORT
                    and name.name == self.plan.upstream_aliases[node.value]
                    for name in names
                )
                names = frozenset(
                    name
                    for name in names
                    if not (
                        name.source is QualifiedNameSource.IMPORT
                        and name.name == self.plan.upstream_aliases[node.value]
                    )
                )
                if not names and upstream_read:
                    return (
                        self._checked_target(node, self.plan.local_aliases[node.value]),
                        node.value,
                    )
            matched = [
                name
                for name in names
                if name.name in self.plan.qualified_aliases
                and (
                    name.source is QualifiedNameSource.IMPORT
                    or (
                        isinstance(node, FlextInfraSyntaxTree.nodes.Name)
                        and name.source is QualifiedNameSource.LOCAL
                        and name.name in self.plan.local_aliases
                    )
                )
            ]
            if not matched:
                return None
            targets = {self.plan.qualified_aliases[name.name] for name in matched}
            if len(matched) != len(names) or len(targets) != 1:
                msg = (
                    "ambiguous qualified alias bindings: "
                    f"{sorted(name.name for name in names)}"
                )
                raise ValueError(msg)
            return self._checked_target(node, targets.pop()), matched[0].name

        def _checked_target(
            self,
            node: t.Infra.SyntaxTree.Name | t.Infra.SyntaxTree.Attribute,
            target: str,
        ) -> str:
            """Refuse a rename that would capture a different lexical destination.

            Returns:
                The target name after checking its lexical bindings.

            Raises:
                TypeError: If the alias reference has no lexical scope.
                ValueError: If another binding shadows the alias destination.

            """
            if isinstance(node, FlextInfraSyntaxTree.nodes.Attribute):
                # The rewritten receiver is a bare name: a non-import binding
                # of it in the read's scope would capture the reference.
                receiver = (_utilities.FlextInfraUtilitiesQualifiedNames).lexical_root(
                    node
                )
                receiver_scope = self.get_metadata(ScopeProvider, receiver, None)
                head = target.partition(".")[0]
                if isinstance(receiver_scope, Scope) and any(
                    name.source is not QualifiedNameSource.IMPORT
                    for assignment in receiver_scope[head]
                    for name in assignment.get_qualified_names_for(head)
                ):
                    message = f"alias destination is shadowed: {head}"
                    raise ValueError(message)
                return target
            scope = self.get_metadata(ScopeProvider, node, None)
            if not isinstance(scope, Scope):
                message = "alias reference has no lexical scope"
                raise TypeError(message)
            expected = {
                f"{alias.rpartition('.')[0]}.{target}"
                for alias, destination in self.plan.qualified_aliases.items()
                if destination == target and "." in alias
            }
            for assignment in scope[target]:
                names = assignment.get_qualified_names_for(target)
                if names and all(
                    (
                        name.source is QualifiedNameSource.IMPORT
                        and name.name in expected
                    )
                    or (
                        name.source is QualifiedNameSource.LOCAL
                        and name.name == target
                        and target in self.plan.local_aliases.values()
                    )
                    for name in names
                ):
                    continue
                message = f"alias destination is shadowed: {target}"
                raise ValueError(message)
            return target

        def _require_module_access(
            self, node: t.Infra.SyntaxTree.Name | t.Infra.SyntaxTree.Attribute
        ) -> None:
            """Refuse opaque escapes of modules whose alias exports are retiring.

            Raises:
                ValueError: If reflection or an opaque escape prevents closure.

            """
            retired = {
                alias.rpartition(".")[2]
                for name in self._qualified_names(node)
                if name.source is QualifiedNameSource.IMPORT
                for alias in self.plan.qualified_aliases
                if alias.rpartition(".")[0] == name.name
            }
            if not retired:
                return
            parent = self.get_metadata(ParentNodeProvider, node)
            if isinstance(
                parent,
                FlextInfraSyntaxTree.nodes.ImportAlias
                | FlextInfraSyntaxTree.nodes.ImportFrom,
            ):
                return
            if (
                isinstance(parent, FlextInfraSyntaxTree.nodes.Attribute)
                and parent.value is node
            ):
                return
            call = (
                self.get_metadata(ParentNodeProvider, parent)
                if isinstance(parent, FlextInfraSyntaxTree.nodes.Arg)
                else None
            )
            if (
                isinstance(call, FlextInfraSyntaxTree.nodes.Call)
                and call.args[0] is parent
            ):
                reflectors = self._qualified_names(call.func)
                if reflectors and all(
                    name.source
                    in {
                        QualifiedNameSource.BUILTIN,
                        QualifiedNameSource.IMPORT,
                    }
                    and name.name
                    in {
                        "builtins.getattr",
                        "builtins.hasattr",
                        "builtins.setattr",
                        "builtins.delattr",
                    }
                    for name in reflectors
                ):
                    attribute = (
                        call.args[1].value
                        if len(call.args) > 1 and not call.args[1].star
                        else None
                    )
                    attribute_name = (
                        attribute.evaluated_value
                        if isinstance(
                            attribute,
                            FlextInfraSyntaxTree.nodes.SimpleString
                            | FlextInfraSyntaxTree.nodes.ConcatenatedString,
                        )
                        else None
                    )
                    if not isinstance(attribute_name, str):
                        msg = "unresolved reflective attribute on retiring alias module"
                        raise ValueError(msg)
                    if attribute_name in retired:
                        msg = (
                            f"reflective alias access blocks cutover: {attribute_name}"
                        )
                        raise ValueError(msg)
                    return
            msg = "retiring module escape blocks alias cutover"
            raise ValueError(msg)

        @override
        def leave_Name(
            self,
            original_node: t.Infra.SyntaxTree.Name,
            updated_node: t.Infra.SyntaxTree.Name,
        ) -> t.Infra.SyntaxTree.Name:

            parent = self.get_metadata(ParentNodeProvider, original_node)
            if _utilities.FlextInfraUtilitiesQualifiedNames.rebinds_name_in_place(
                parent,
                original_node,
            ):
                return updated_node
            self._require_module_access(original_node)
            matched = self._alias_target(original_node)
            return (
                updated_node.with_changes(value=matched[0]) if matched else updated_node
            )

        @override
        def leave_Assign(
            self,
            original_node: t.Infra.SyntaxTree.Assign,
            updated_node: t.Infra.SyntaxTree.Assign,
        ) -> t.Infra.SyntaxTree.BaseSmallStatement | t.Infra.SyntaxTree.RemovalSentinel:

            if (
                len(original_node.targets) == 1
                and isinstance(
                    original_node.targets[0].target, FlextInfraSyntaxTree.nodes.Name
                )
                and isinstance(original_node.value, FlextInfraSyntaxTree.nodes.Name)
                and self.plan.local_aliases.get(
                    original_node.targets[0].target.value,
                )
                == original_node.value.value
            ):
                return cst.RemoveFromParent()
            return _utilities.FlextInfraUtilitiesQualifiedNames.filter_exports(
                updated_node,
                self.plan.local_aliases,
            )

        @override
        def leave_AnnAssign(
            self,
            original_node: t.Infra.SyntaxTree.AnnAssign,
            updated_node: t.Infra.SyntaxTree.AnnAssign,
        ) -> t.Infra.SyntaxTree.BaseSmallStatement:

            del original_node
            return _utilities.FlextInfraUtilitiesQualifiedNames.filter_exports(
                updated_node,
                self.plan.local_aliases,
            )

        @override
        def leave_ImportFrom(
            self,
            original_node: t.Infra.SyntaxTree.ImportFrom,
            updated_node: t.Infra.SyntaxTree.ImportFrom,
        ) -> t.Infra.SyntaxTree.BaseSmallStatement | t.Infra.SyntaxTree.RemovalSentinel:

            rewrites = self.plan.import_aliases.get(
                (_utilities.FlextInfraUtilitiesQualifiedNames).dotted_name(
                    original_node.module
                )
                or "",
            )
            if not rewrites or isinstance(
                updated_node.names, FlextInfraSyntaxTree.nodes.ImportStar
            ):
                return updated_node
            retained: list[t.Infra.SyntaxTree.ImportAlias] = []
            for imported in updated_node.names:
                target = rewrites.get(
                    (_utilities.FlextInfraUtilitiesQualifiedNames).dotted_name(
                        imported.name
                    )
                    or "",
                )
                if target is None:
                    retained.append(imported)
                elif imported.asname is None and target in self.plan.target_bindings:
                    continue
                else:
                    retained.append(imported.with_changes(name=cst.Name(target)))
            return (
                updated_node.with_changes(names=retained)
                if retained
                else cst.RemoveFromParent()
            )

        @override
        def leave_Attribute(
            self,
            original_node: t.Infra.SyntaxTree.Attribute,
            updated_node: t.Infra.SyntaxTree.Attribute,
        ) -> t.Infra.SyntaxTree.BaseExpression:

            self._require_module_access(original_node)
            matched = self._alias_target(original_node)
            if matched is None:
                return updated_node
            target = matched[0]
            lexical = (_utilities.FlextInfraUtilitiesQualifiedNames).dotted_name(
                original_node
            )
            if lexical is None or "." not in lexical:
                return updated_node.with_changes(attr=cst.Name(target))
            module, _, alias = lexical.rpartition(".")
            root = module.partition(".")[0]
            if (
                module != root
                and module in self.plan.root_published_modules
                and self.plan.qualified_aliases.get(f"{root}.{alias}") == target
            ):
                receiver = (_utilities.FlextInfraUtilitiesQualifiedNames).lexical_root(
                    original_node
                )
                if not isinstance(
                    receiver,
                    FlextInfraSyntaxTree.nodes.Name
                    | FlextInfraSyntaxTree.nodes.Attribute,
                ):
                    return updated_node.with_changes(attr=cst.Name(target))
                return cst.Attribute(value=receiver, attr=cst.Name(target))
            return updated_node.with_changes(attr=cst.Name(target))

    @classmethod
    def _rewrite_compatibility_alias_source(
        cls,
        source: str,
        plan: p.Infra.CompatibilityAliasRewritePlan,
    ) -> str:
        """Return the structurally rewritten source without changing its layout.

        Returns:
            The structurally rewritten source without changing its layout.

        """
        wrapper = MetadataWrapper(cst.parse_module(source))
        return wrapper.visit(
            cls._AliasTransformer(plan, wrapper.resolve(PositionProvider))
        ).code


__all__: list[str] = ["FlextInfraUtilitiesSemanticCutoverAliasCst"]
