"""Lexical class-binding collector over one captured module body.

The collector is stateless: every pass is a pure function of its
``SourceBindingCollectorSpec`` and the per-call binding maps. The spec
carries the injected shared inventories by reference, so no run ever owns
mutable state. Every tree it reads is the tree rope's index already parsed;
the node vocabulary comes from rope's own ``ast`` surface.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT.
"""

from __future__ import annotations

import builtins
from collections.abc import Mapping, MutableMapping, Sequence
from pathlib import Path

from rope.base import ast
from rope.base.pynames import ImportedModule
from rope.base.pyobjectsdef import PyModule, PyPackage

from flext_infra import c, m, p
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeRuntimeBase,
    FlextInfraUtilitiesRopeRuntimeModuleQueries,
    FlextInfraUtilitiesRopeRuntimeModules,
    FlextInfraUtilitiesRopeRuntimeTypes,
)


class FlextInfraUtilitiesRopeSourceBindingCollector:
    """Index the lexical class bindings of one captured module body.

    Class locals are visible to a nested class's base expressions but are
    not a closure for that nested class's own body.
    """

    @classmethod
    def collect(
        cls,
        spec: p.Infra.SourceBindingCollectorSpec,
        statements: Sequence[ast.stmt],
        bindings: MutableMapping[str, p.Infra.SourceClassReference | None],
        scope: str,
    ) -> None:
        """Index each statement into ``bindings`` in declaration order.

        Parameters:
            spec: The module's indexing context with injected inventories.
            statements: The module or class body to index.
            bindings: The mutable binding map the statements extend.
            scope: The dotted nesting prefix of the statements.

        """
        for node in statements:
            if (
                spec.required_line is not None
                and not scope
                and node.lineno > spec.required_line
            ):
                break
            cls._index_node(spec, node, bindings, scope)

    @classmethod
    def _index_node(
        cls,
        spec: p.Infra.SourceBindingCollectorSpec,
        node: ast.stmt,
        bindings: MutableMapping[str, p.Infra.SourceClassReference | None],
        scope: str,
    ) -> None:
        """Dispatch declarations, mutations and control flow in source order."""
        if isinstance(node, ast.ClassDef):
            cls._class_def(spec, node, bindings, scope)
        elif isinstance(node, ast.ImportFrom):
            cls._import_from(spec, node, bindings)
        elif isinstance(node, ast.Import):
            cls._import(node, bindings)
        elif isinstance(node, c.Infra.AST_ASSIGNMENT_TYPES):
            cls._assign(spec, node, bindings)
        elif isinstance(node, ast.AugAssign):
            cls._aug_assign(spec, node, bindings)
        elif isinstance(node, ast.Delete):
            cls._delete(node, bindings)
        elif isinstance(node, c.Infra.AST_FUNCTION_TYPES):
            bindings[node.name] = None
        elif isinstance(node, ast.If):
            cls._if(spec, node, bindings, scope)
        elif isinstance(node, c.Infra.AST_TRY_TYPES):
            cls._try(spec, node, bindings, scope)

    @classmethod
    def _class_def(
        cls,
        spec: p.Infra.SourceBindingCollectorSpec,
        node: ast.ClassDef,
        bindings: MutableMapping[str, p.Infra.SourceClassReference | None],
        scope: str,
    ) -> None:
        """Index one class declaration and its nested declaration identities."""
        if (
            spec.required_line is not None
            and not scope
            and not (
                node.lineno <= spec.required_line <= (node.end_lineno or node.lineno)
            )
        ):
            bindings[node.name] = m.Infra.SourceClassReference(
                target=spec.module,
                attributes=tuple(f"{scope}{node.name}".split(".")),
                qualified_base=f"{spec.module}.{scope}{node.name}",
            )
            return
        identity = f"{spec.module}:{scope}{node.name}:{node.lineno}"
        previous = spec.definitions.get(identity)
        bases = previous.bases if previous is not None else None
        if (
            not (spec.allow_conditional and not spec.source_owned)
            or spec.required_base_line == node.lineno
        ):
            visible = {**spec.lexical, **bindings}
            bases = tuple(
                cls._base_reference(base, visible, spec) for base in node.bases
            )
            if node.type_params:
                bases = (
                    *bases,
                    m.Infra.SourceClassReference(
                        target="typing",
                        attributes=("Generic",),
                        qualified_base="typing.Generic",
                    ),
                )
        members: MutableMapping[str, p.Infra.SourceClassReference | None] = {}
        # Nested bases see class locals; bodies keep module lexical scope.
        cls.collect(spec, node.body, members, f"{scope}{node.name}.")
        spec.definitions[identity] = m.Infra.SourceClassDefinition.model_validate({
            "identity": identity,
            "bases": bases,
            "members": members,
        })
        bindings[node.name] = m.Infra.SourceClassReference(
            target=identity,
            qualified_base=f"{spec.module}.{node.name}",
        )

    @staticmethod
    def _import_from(
        spec: p.Infra.SourceBindingCollectorSpec,
        node: ast.ImportFrom,
        bindings: MutableMapping[str, p.Infra.SourceClassReference | None],
    ) -> None:
        """Index the explicit class bindings of one ``from`` import.

        Raises:
            ValueError: If a relative import escapes the package or a star
                import in a module the scanned project owns has no explicit
                class binding.

        """
        parts = spec.package.split(".") if spec.package else []
        if node.level:
            if node.level > len(parts):
                message = f"Relative import escapes package in {spec.module}"
                raise ValueError(message)
            prefix = ".".join(parts[: len(parts) - node.level + 1])
            imported = ".".join(part for part in (prefix, node.module) if part)
        else:
            imported = node.module or ""
        for alias in node.names:
            if alias.name == "*":
                if not spec.source_owned:
                    # The explicit-binding law governs only the scanned
                    # project's own sources. A dependency keeps its native
                    # star re-exports (PyYAML: ``from .error import *``): a
                    # name it never binds explicitly is bound in the module
                    # itself, and the runtime walk follows rope's own star
                    # resolution to the declaring module.
                    bindings["*"] = m.Infra.SourceClassReference(
                        target=spec.module,
                        qualified_base=spec.module,
                    )
                    continue
                message = f"Star import has no explicit class binding in {spec.module}"
                raise ValueError(message)
            target = f"{imported}.{alias.name}"
            bindings[alias.asname or alias.name] = m.Infra.SourceClassReference(
                target=imported,
                attributes=(alias.name,),
                qualified_base=target,
            )

    @staticmethod
    def _import(
        node: ast.Import,
        bindings: MutableMapping[str, p.Infra.SourceClassReference | None],
    ) -> None:
        """Index one ``import`` statement's module bindings."""
        for alias in node.names:
            target = alias.name if alias.asname else alias.name.partition(".")[0]
            bindings[alias.asname or target] = m.Infra.SourceClassReference(
                target=target,
                qualified_base=target,
            )

    @staticmethod
    def _classless_unpacking_value(
        spec: p.Infra.SourceBindingCollectorSpec, value: ast.expr | None
    ) -> bool:
        """Return whether unpacking this value can never bind a class identity.

        Returns:
            Whether the value is computed, conditionally admitted, or a display
            of constants.

        """
        return (
            spec.allow_conditional
            or isinstance(value, ast.Call)
            or (
                isinstance(value, c.Infra.AST_SEQUENCE_DISPLAY_TYPES)
                and all(isinstance(item, ast.Constant) for item in value.elts)
            )
        )

    @classmethod
    def _assign(
        cls,
        spec: p.Infra.SourceBindingCollectorSpec,
        node: ast.Assign | ast.AnnAssign,
        bindings: MutableMapping[str, p.Infra.SourceClassReference | None],
    ) -> None:
        """Classify targets before publishing one captured value reference."""
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        if (
            cls._classless_unpacking_value(spec, node.value)
            and targets
            and all(
                isinstance(target, c.Infra.AST_SEQUENCE_DISPLAY_TYPES)
                for target in targets
            )
            and all(
                isinstance(
                    part, ast.Name | ast.Tuple | ast.List | ast.Starred | ast.Store
                )
                for target in targets
                for part in ast.walk(target)
            )
        ):
            # Unpacking a computed iterable or a display of constants binds its
            # elements, not a class identity. Never retain an earlier class under
            # those names.
            for target in targets:
                for part in ast.walk(target):
                    if isinstance(part, ast.Name):
                        bindings[part.id] = None
            return
        if any(not isinstance(target, ast.Name) for target in targets):
            cls._non_name_assignment(spec, node, targets, bindings)
            return
        if node.value is None:
            return
        reference = cls._name_assignment(spec, node, bindings)
        for target in targets:
            if isinstance(target, ast.Name):
                bindings[target.id] = (
                    reference.model_copy(
                        update={"qualified_base": f"{spec.module}.{target.id}"},
                    )
                    if reference is not None
                    else None
                )

    @classmethod
    def _non_name_assignment(
        cls,
        spec: p.Infra.SourceBindingCollectorSpec,
        node: ast.Assign | ast.AnnAssign,
        targets: Sequence[ast.expr],
        bindings: MutableMapping[str, p.Infra.SourceClassReference | None],
    ) -> None:
        """Classify one non-name assignment target mutation.

        Raises:
            ValueError: If the mutation is not a recognized provider
                metadata, module table, or class namespace rebinding, and
                it is not an opaque computed attribute rebind that cannot
                declare a class base.

        """
        if FlextInfraUtilitiesRopeSourceBindingCollector._provider_metadata_rebind(
            spec,
            node,
            targets,
            bindings,
        ):
            return
        if cls._module_table_mutation(targets, bindings):
            return
        if cls._foreign_attribute_mutation(spec, node, targets, bindings):
            return
        if cls._complete_class_namespace(spec, node, targets, bindings):
            return
        if cls._opaque_attribute_mutation(targets, node):
            return
        if cls._subscript_mutation(targets):
            return
        message = cls._mutation_message(spec, node)
        raise ValueError(message)

    @classmethod
    def _foreign_attribute_mutation(
        cls,
        spec: p.Infra.SourceBindingCollectorSpec,
        node: ast.Assign | ast.AnnAssign,
        targets: Sequence[ast.expr],
        bindings: Mapping[str, p.Infra.SourceClassReference | None],
    ) -> bool:
        """Limit class mutation admission to the receiver's exact binding.

        A foreign value store cannot invalidate unrelated class identities. Native
        inference of the complete receiver preserves classes reached through an
        attribute or subscription; unknown inference does not declare a class.

        Returns:
            Whether every target is outside a proven class namespace.

        Raises:
            TypeError: If native expression inference violates its name contract.

        """
        visible = {**spec.lexical, **bindings}
        scope = spec.provider.get_scope().get_inner_scope_for_line(node.lineno)
        if not targets:
            return False
        for target in targets:
            if not isinstance(target, ast.Attribute) or target.attr in {
                "__bases__",
                "__base__",
                "__mro__",
                "__class__",
                "__dict__",
            }:
                return False
            receiver = target.value
            if cls._module_value_store(spec, node, target, visible):
                continue
            if isinstance(receiver, ast.Name) and (
                receiver.id not in visible or visible[receiver.id] is not None
            ):
                return False
            inferred = FlextInfraUtilitiesRopeRuntimeBase.runtime_callable(
                "rope.base.evaluate", "eval_node"
            )(scope, receiver)
            if inferred is None:
                continue
            if not isinstance(inferred, p.Infra.RopePyName):
                message = "Mutation receiver inference returned an invalid native name"
                raise TypeError(message)
            if not FlextInfraUtilitiesRopeRuntimeTypes.instance_object(
                inferred.get_object()
            ):
                return False
        return True

    @classmethod
    def _module_value_store(
        cls,
        spec: p.Infra.SourceBindingCollectorSpec,
        node: ast.Assign | ast.AnnAssign,
        target: ast.Attribute,
        bindings: Mapping[str, p.Infra.SourceClassReference | None],
    ) -> bool:
        """Admit an ordinary value store without changing a module's class routes.

        Returns:
            Whether the lexical receiver, existing member and RHS prove that no
            class or module binding changes.

        """
        receiver = target.value
        head = receiver
        while isinstance(head, ast.Attribute):
            head = head.value
        if (
            not isinstance(head, ast.Name)
            or bindings.get(head.id) is None
            or node.value is None
        ):
            return False
        owner = cls._reference_object(spec, cls._reference(receiver, bindings, spec))
        if not FlextInfraUtilitiesRopeRuntimeTypes.pymodule(owner):
            return False
        attributes = owner.get_attributes()
        member = attributes.get(target.attr)
        if (
            member is not None and not cls._ordinary_branch_object(member.get_object())
        ) or (member is None and "__getattr__" in attributes):
            return False
        declaring = owner.get_module()
        if not FlextInfraUtilitiesRopeRuntimeTypes.source_module(declaring):
            return False
        resource = declaring.get_resource()
        if resource is None or target.attr in (
            FlextInfraUtilitiesRopeRuntimeModules.resolve_lazy_export_bindings(
                owner.get_name(),
                Path(resource.real_path),
                declaring.source_code,
                project=spec.provider.pycore.project,
                pymodule=declaring,
            )
        ):
            return False
        return cls._ordinary_mutation_value(
            spec, node.value, cls._name_assignment(spec, node, bindings), node.lineno
        )

    @classmethod
    def _ordinary_mutation_value(
        cls,
        spec: p.Infra.SourceBindingCollectorSpec,
        expression: ast.expr,
        reference: p.Infra.SourceClassReference | None,
        store_line: int,
    ) -> bool:
        """Prove an ordinary RHS from its captured route or native source context.

        Returns:
            Whether the value is a captured Boolean, source function or known instance.

        Raises:
            TypeError: If native expression inference violates its name contract.

        """
        if reference is not None:
            if cls._reference_boolean(reference) is not None:
                return True
            value = cls._reference_object(spec, reference)
        else:
            offset = FlextInfraUtilitiesRopeRuntimeModuleQueries.source_offset(
                spec.provider.source_code, expression
            )
            scope = (
                spec.provider.get_source_binding_index().context_at(offset).environment
            )
            inferred = FlextInfraUtilitiesRopeRuntimeBase.runtime_callable(
                "rope.base.evaluate", "eval_node"
            )(scope, expression)
            if inferred is None:
                return False
            if not isinstance(inferred, p.Infra.RopePyName):
                message = "Mutation value inference returned an invalid native name"
                raise TypeError(message)
            # A name without a captured route must not borrow a later assignment.
            if isinstance(expression, ast.Name) and (
                FlextInfraUtilitiesRopeRuntimeTypes.assigned_name(inferred)
                or (line := inferred.get_definition_location()[1]) is None
                or line >= store_line
            ):
                return False
            value = inferred.get_object()
        return cls._ordinary_branch_object(value)

    @staticmethod
    def _opaque_attribute_mutation(
        targets: Sequence[ast.expr],
        node: ast.Assign | ast.AnnAssign,
    ) -> bool:
        """Whether the mutation carries an opaque computed attribute rebind.

        A ``receiver.attr = <call>`` mutates a foreign namespace with a
        value computed at runtime, so it can never declare a module-level
        class binding: the inventory records no binding and stays silent.
        Rebinding shapes that could smuggle a class identity (constant or
        name right-hand sides) still fail loudly below.

        Returns:
            ``True`` if the mutation is an opaque computed attribute rebind,
            ``False`` otherwise.

        """
        if not isinstance(node.value, ast.Call):
            return False
        return bool(targets) and all(
            isinstance(target, ast.Attribute) for target in targets
        )

    @staticmethod
    def _subscript_mutation(targets: Sequence[ast.expr]) -> bool:
        """Whether every target writes through an already-declared container.

        A ``name[...] = ...`` statement mutates a binding the class body
        declared earlier; it can never introduce a new class-attribute
        binding, so the inventory records nothing and stays silent. The
        stdlib ships this shape (``http.server``'s
        ``_control_char_table[ord(...)] = ...``), and a captured stdlib
        module must inventory, not fail.

        Returns:
            ``True`` if the mutation is a pure subscript write.

        """
        return bool(targets) and all(
            isinstance(target, ast.Subscript) for target in targets
        )

    @staticmethod
    def _mutation_message(
        spec: p.Infra.SourceBindingCollectorSpec,
        node: ast.stmt,
    ) -> str:
        """Describe one binding mutation the captured module cannot declare.

        Returns:
            The message naming the module and the mutating statement.

        """
        return (
            f"Unsupported class binding mutation in {spec.module}: {ast.unparse(node)}"
        )

    @staticmethod
    def _provider_metadata_rebind(
        spec: p.Infra.SourceBindingCollectorSpec,
        node: ast.Assign | ast.AnnAssign,
        targets: Sequence[ast.expr],
        bindings: Mapping[str, p.Infra.SourceClassReference | None],
    ) -> bool:
        """Return whether every target only annotates provider metadata.

        A literal written to a dunder of a bound class (the stdlib
        ``ABCMeta.__module__ = 'abc'``) relabels metadata: it binds no class
        and changes no base. A dunder name the module never binds is an
        interpreter-provided module attribute (``Contract.__module__ =
        __name__``): module metadata, never a class.
        """
        value = node.value
        metadata_value = isinstance(value, ast.Constant) or (
            isinstance(value, ast.Name)
            and value.id.startswith("__")
            and value.id.endswith("__")
            and value.id not in spec.lexical
            and value.id not in bindings
        )
        return bool(targets) and all(
            isinstance(target, ast.Attribute)
            and isinstance(target.value, ast.Name)
            and target.value.id in bindings
            and (
                (spec.allow_conditional and bindings[target.value.id] is None)
                or (
                    metadata_value
                    and target.attr.startswith("__")
                    and target.attr.endswith("__")
                )
            )
            for target in targets
        )

    @staticmethod
    def subscript_rebind_target(
        target: ast.Subscript,
    ) -> p.Infra.SubscriptRebind | None:
        """Return the typed rebind rule for one subscript target, or None.

        The subscript's value expression is either a plain name
        (``_control_char_table[...]``) or a rooted attribute chain
        (``_sys.modules[...]``); any other shape is not a recognized
        rebind target.

        Returns:
            The typed rule, or None when the shape is unsupported.

        """
        expression: ast.expr = target.value
        attributes: list[str] = []
        while isinstance(expression, ast.Attribute):
            attributes.insert(0, expression.attr)
            expression = expression.value
        if not isinstance(expression, ast.Name):
            return None
        return m.Infra.SubscriptRebind(
            root_name=expression.id,
            attribute=".".join(attributes) if attributes else None,
        )

    @classmethod
    def _module_table_mutation(
        cls,
        targets: Sequence[ast.expr],
        bindings: Mapping[str, p.Infra.SourceClassReference | None] | None = None,
    ) -> bool:
        """Recognize runtime table stores without rebinding a live class.

        Returns:
            True when every target writes a module table or non-class root.

        """
        return all(
            isinstance(target, ast.Subscript)
            and cls._is_module_table_target(target, bindings)
            for target in targets
        )

    @classmethod
    def _is_module_table_target(
        cls,
        target: ast.Subscript,
        bindings: Mapping[str, p.Infra.SourceClassReference | None] | None,
    ) -> bool:
        """Return whether one subscript target only writes a runtime table.

        Returns:
            True when the typed rule classifies the rebind as a module-table
            write or the store runs through a non-class table binding.

        """
        rebind = cls.subscript_rebind_target(target)
        if rebind is None:
            return False
        return (
            rebind.is_module_table_mutation
            or bindings is None
            or bindings.get(rebind.root_name) is None
        )

    @staticmethod
    def _completes_class_namespace(
        node: ast.Assign | ast.AnnAssign,
        targets: Sequence[ast.expr],
        bindings: Mapping[str, p.Infra.SourceClassReference | None],
    ) -> bool:
        """Recognize a non-structural store on a bound receiver.

        Returns:
            True when the target shape permits an exact class-member update.

        """
        value = node.value
        if not targets or not isinstance(value, ast.Name | ast.Call):
            return False
        return all(
            isinstance(target, ast.Attribute)
            and target.attr
            not in {"__bases__", "__base__", "__mro__", "__class__", "__dict__"}
            and isinstance(target.value, ast.Name)
            and target.value.id in bindings
            and bindings[target.value.id] is not None
            for target in targets
        )

    @classmethod
    def _complete_class_namespace(
        cls,
        spec: p.Infra.SourceBindingCollectorSpec,
        node: ast.Assign | ast.AnnAssign,
        targets: Sequence[ast.expr],
        bindings: MutableMapping[str, p.Infra.SourceClassReference | None],
    ) -> bool:
        """Update only the exact inventoried class receiver's member map.

        Returns:
            True when the store updated a known definition, otherwise False.

        """
        visible = {**spec.lexical, **bindings}
        if not spec.allow_conditional or not cls._completes_class_namespace(
            node, targets, visible
        ):
            return False
        value = node.value
        if isinstance(value, ast.Name) and value.id not in visible:
            return False
        receivers: list[tuple[p.Infra.SourceClassReference, str]] = []
        for target in targets:
            if not isinstance(target, ast.Attribute):
                return False
            owner = cls._nested_class_receiver(
                cls._reference(target.value, visible, spec), spec.definitions
            )
            if owner is None:
                return False
            receivers.append((owner, target.attr))
        assigned = cls._name_assignment(spec, node, visible)
        for owner, name in receivers:
            definition = spec.definitions[owner.target]
            members = dict(definition.members)
            if assigned is None:
                members.pop(name, None)
            else:
                members[name] = assigned
            spec.definitions[owner.target] = (
                m.Infra.SourceClassDefinition.model_validate({
                    "identity": (definition.identity),
                    "bases": (definition.bases),
                    "members": (members),
                })
            )
        return True

    @staticmethod
    def _nested_class_receiver(
        reference: p.Infra.SourceClassReference,
        definitions: Mapping[str, p.Infra.SourceClassDefinition],
    ) -> p.Infra.SourceClassReference | None:
        """Resolve a receiver only through inventoried nested class identities.

        Args:
            reference: The initial class reference to resolve.
            definitions: A mapping of class targets to their definitions.

        Returns:
            The resolved nested class reference, or None if it cannot be resolved.
            Returns None if the resolution fails.

        Raises:
            ValueError: If a cyclic class namespace receiver is detected.

        """
        current = reference
        remaining = current.attributes
        visited: set[tuple[str, tuple[str, ...]]] = set()
        while remaining:
            identity = current.target, remaining
            if identity in visited:
                message = f"cyclic class namespace receiver: {current.qualified_base}"
                raise ValueError(message)
            visited.add(identity)
            definition = definitions.get(current.target)
            if definition is None:
                return None
            member = definition.members.get(remaining[0])
            if member is None:
                return None
            remaining = (*member.attributes, *remaining[1:])
            current = member
        return current if current.target in definitions else None

    @classmethod
    def _name_assignment(
        cls,
        spec: p.Infra.SourceBindingCollectorSpec,
        node: ast.Assign | ast.AnnAssign,
        bindings: Mapping[str, p.Infra.SourceClassReference | None],
    ) -> p.Infra.SourceClassReference | None:
        """Capture a name assignment's class or real Boolean reference.

        Returns:
            The captured reference, or None for a non-class value.

        """
        value = node.value
        if value is None:
            return None
        if isinstance(value, ast.Constant) and isinstance(value.value, bool):
            return m.Infra.SourceClassReference(
                target="builtins",
                attributes=(str(value.value),),
            )
        visible = {**spec.lexical, **bindings}
        head = value
        subscripted = False
        while isinstance(head, ast.Attribute | ast.Subscript):
            if isinstance(head, ast.Subscript):
                subscripted = True
            head = head.value
        if not isinstance(head, ast.Name) or not isinstance(
            value, ast.Name | ast.Attribute | ast.Subscript
        ):
            return None
        if head.id in visible and visible[head.id] is None:
            return None
        reference = cls._reference(value, visible, spec)
        if subscripted and cls._reference_boolean(reference) is not None:
            return None
        return reference

    @classmethod
    def _aug_assign(
        cls,
        spec: p.Infra.SourceBindingCollectorSpec,
        node: ast.AugAssign,
        bindings: MutableMapping[str, p.Infra.SourceClassReference | None],
    ) -> None:
        """Degrade one augmented assignment's name binding.

        An external provider module's augmented assignment mutates an
        existing object and never declares a class binding; a Name target
        reads as an unknown binding going forward. Captured project sources
        never mutate a binding in place: the previous class would silently
        survive the mutation, so the statement fails.

        Raises:
            ValueError: If a captured project source mutates a binding.

        """
        if not spec.allow_conditional:
            message = cls._mutation_message(spec, node)
            raise ValueError(message)
        if isinstance(node.target, ast.Name):
            bindings[node.target.id] = None

    @classmethod
    def _delete(
        cls,
        node: ast.Delete,
        bindings: MutableMapping[str, p.Infra.SourceClassReference | None],
    ) -> None:
        """Drop one deletion's name bindings.

        Deleting a plain module-level name removes the binding exactly: the
        name no longer exists, so keeping the previous class would lie about
        the module's final state, and downstream resolution fails loudly if
        anything still references it. Attribute-target deletions bind no
        module-level name and are recorded as nothing.

        """
        for target in node.targets:
            if isinstance(target, ast.Name):
                bindings.pop(target.id, None)

    @classmethod
    def _if(
        cls,
        spec: p.Infra.SourceBindingCollectorSpec,
        node: ast.If,
        bindings: MutableMapping[str, p.Infra.SourceClassReference | None],
        scope: str,
    ) -> None:
        """Select a proven branch or conservatively merge unknown alternatives."""
        if cls._opens_lazy_facade(node):
            cls.collect(spec, node.orelse, bindings, scope)
            return
        selected = cls._runtime_guard(spec, node.test, bindings)
        if selected is None:
            cls._bind_conditional_branches(spec, node, bindings, scope)
            return
        cls.collect(
            spec,
            node.body if selected else node.orelse,
            bindings,
            scope,
        )

    @classmethod
    def _opens_lazy_facade(cls, node: ast.If) -> bool:
        """Return whether ``node`` holds the two views of one lazy facade.

        The running view lists its parts for the lazy engine and names no base,
        so the lineage is declared by the typed view alone.
        """
        return (
            isinstance(node.test, ast.UnaryOp)
            and isinstance(node.test.op, ast.Not)
            and cls.type_checking_test(node.test.operand)
            and bool(node.orelse)
            and any(
                isinstance(statement, ast.ImportFrom)
                and {alias.name for alias in statement.names}
                >= {*c.Infra.LAZY_NAMESPACE_HELPERS}
                for statement in node.body
            )
        )

    @classmethod
    def _bind_conditional_branches(
        cls,
        spec: p.Infra.SourceBindingCollectorSpec,
        node: ast.If,
        bindings: MutableMapping[str, p.Infra.SourceClassReference | None],
        scope: str,
    ) -> None:
        """Merge both conditional branches; disagreement degrades to None."""
        conditional = {
            child.name
            for statement in (*node.body, *node.orelse)
            for child in ast.walk(statement)
            if isinstance(child, ast.ClassDef)
        }
        left = dict(bindings)
        right = dict(bindings)
        for name in conditional:
            left[name] = None
            right[name] = None
        cls.collect(spec, node.body, left, scope)
        cls.collect(spec, node.orelse, right, scope)
        for name in left.keys() | right.keys():
            bindings[name] = (
                left[name]
                if name in left and name in right and left[name] == right[name]
                else None
            )

    @classmethod
    def _try(
        cls,
        spec: p.Infra.SourceBindingCollectorSpec,
        node: ast.Try | ast.TryStar,
        bindings: MutableMapping[str, p.Infra.SourceClassReference | None],
        scope: str,
    ) -> None:
        """Merge exception branches without mistaking functions for classes."""
        alternatives = [(*node.body, *node.orelse)]
        alternatives.extend(tuple(handler.body) for handler in node.handlers)
        branch_spec = m.Infra.SourceBindingCollectorSpec.model_validate({
            "module": spec.module,
            "provider": spec.provider,
            "package": spec.package,
            "required_line": spec.required_line,
            "required_base_line": spec.required_base_line,
            "allow_conditional": spec.allow_conditional,
            "source_owned": spec.source_owned,
            "definitions": spec.definitions,
            "lexical": {**spec.lexical, **bindings},
        })
        branches: list[
            tuple[
                MutableMapping[str, p.Infra.SourceClassReference | None],
                Sequence[ast.stmt],
            ]
        ] = []
        for statements in alternatives:
            branch: MutableMapping[str, p.Infra.SourceClassReference | None] = {}
            cls.collect(branch_spec, statements, branch, scope)
            branches.append((branch, statements))
        cls._merge_exception_bindings(spec, branches, bindings)
        cls.collect(spec, node.finalbody, bindings, scope)

    @classmethod
    def _merge_exception_bindings(
        cls,
        spec: p.Infra.SourceBindingCollectorSpec,
        branches: Sequence[
            tuple[
                Mapping[str, p.Infra.SourceClassReference | None],
                Sequence[ast.stmt],
            ]
        ],
        bindings: MutableMapping[str, p.Infra.SourceClassReference | None],
    ) -> None:
        """Retain equal bindings and prove every differing non-class alternative.

        Raises:
            ValueError: If an owned branch may publish a different class identity.

        """
        names = {name for branch, _ in branches for name in branch}
        for name in names:
            present = [
                (branch.get(name, bindings.get(name)), body)
                for branch, body in branches
                if name in branch or name in bindings
            ]
            reference = present[0][0]
            if (
                reference is not None
                and len(present) == len(branches)
                and all(other == reference for other, _ in present)
            ):
                bindings[name] = reference
                continue
            evidence = [
                cls._exception_binding_object(spec, name, other, body)
                for other, body in present
            ]
            objects = [value for value, _constraint in evidence]
            if (
                len(present) == len(branches)
                and reference is not None
                and objects[0] is not None
                and FlextInfraUtilitiesRopeRuntimeTypes.abstract_class(objects[0])
                and all(value is objects[0] for value in objects)
            ):
                bindings[name] = reference
                continue
            if not spec.allow_conditional and not all(
                cls._ordinary_branch_object(value) or data_return
                for value, data_return in evidence
            ):
                message = (
                    f"Conditional exception-backed class bindings in "
                    f"{spec.module}: {name}"
                )
                raise ValueError(message)
            bindings[name] = (
                reference
                if reference is not None
                and objects[0] is not None
                and FlextInfraUtilitiesRopeRuntimeTypes.py_function(objects[0])
                and all(value is objects[0] for value in objects)
                else None
            )

    @staticmethod
    def _ordinary_branch_object(value: p.Infra.RopePyObject | None) -> bool:
        """Classify a native branch object without accepting unknown inference.

        Returns:
            Whether the object is a source function or a known class instance.

        """
        return value is not None and (
            FlextInfraUtilitiesRopeRuntimeTypes.py_function(value)
            or (
                FlextInfraUtilitiesRopeRuntimeTypes.instance_object(value)
                and FlextInfraUtilitiesRopeRuntimeModuleQueries.concrete_data_class(
                    value.get_type()
                )
            )
        )

    @classmethod
    def _exception_binding_object(
        cls,
        spec: p.Infra.SourceBindingCollectorSpec,
        name: str,
        reference: p.Infra.SourceClassReference | None,
        statements: Sequence[ast.stmt],
    ) -> tuple[p.Infra.RopePyObject | None, bool]:
        """Resolve an alternative through its native provider or RHS context.

        Returns:
            The native object and independent concrete-data return proof.

        """
        expression = cls._exception_binding_expression(name, statements)
        if expression is not None and (
            reference is None or isinstance(expression, ast.Constant)
        ):
            offset = FlextInfraUtilitiesRopeRuntimeModuleQueries.source_offset(
                spec.provider.source_code, expression
            )
            context = spec.provider.get_source_binding_index().context_at(offset)
            inferred = FlextInfraUtilitiesRopeRuntimeBase.runtime_callable(
                "rope.base.evaluate", "eval_node"
            )(context.environment, expression)
            value = (
                inferred.get_object()
                if isinstance(inferred, p.Infra.RopePyName)
                else None
            )
            return (
                value,
                FlextInfraUtilitiesRopeRuntimeModules.call_data_return_constraint(
                    spec.provider.pycore.project,
                    expression,
                    context.environment,
                    inferred=value,
                ),
            )
        if reference is not None:
            return cls._reference_object(spec, reference), False
        return None, False

    @classmethod
    def _reference_object(
        cls,
        spec: p.Infra.SourceBindingCollectorSpec,
        reference: p.Infra.SourceClassReference,
    ) -> p.Infra.RopePyObject | None:
        """Resolve a captured import route without borrowing a later alias value.

        Returns:
            The native imported object, or no ordinary object for a local class
            definition or missing member.

        """
        if reference.target in spec.definitions:
            return None
        # Rope's own import name owns resolution: an import of a module
        # absent from this environment (an ImportError-guarded
        # alternative) is Rope's unknown object, not a lookup failure.
        resolved = (
            spec.provider
            if reference.target == spec.module
            else cls._imported_module_object(spec, reference.target)
        )
        for attribute in reference.attributes:
            binding = resolved.get_attributes().get(attribute)
            if binding is None:
                return None
            resolved = binding.get_object()
        return resolved

    @staticmethod
    def _imported_module_object(
        spec: p.Infra.SourceBindingCollectorSpec,
        target: str,
    ) -> p.Infra.RopePyObject:
        """Resolve one imported module the way Rope's own import name does.

        Returns:
            The imported module, or Rope's unknown object when the module is
            absent from the analysed environment.

        Raises:
            TypeError: If the provider is not a native Rope module or the
                import name does not resolve to a native object.

        """
        importing = spec.provider
        if not isinstance(importing, PyModule | PyPackage):
            message = f"import resolution requires a native Rope module: {spec.module}"
            raise TypeError(message)
        imported = ImportedModule(importing, target).get_object()
        if not isinstance(imported, p.Infra.RopePyObject):
            message = f"Rope import name resolved to a non-object: {target}"
            raise TypeError(message)
        return imported

    @staticmethod
    def _exception_binding_expression(
        name: str,
        statements: Sequence[ast.stmt],
    ) -> ast.expr | None:
        """Locate a direct branch RHS without replacing native name resolution.

        Returns:
            The assigned expression, or no direct assignment origin.

        """
        for statement in reversed(statements):
            if not isinstance(statement, c.Infra.AST_ASSIGNMENT_TYPES):
                continue
            targets = (
                statement.targets
                if isinstance(statement, ast.Assign)
                else [statement.target]
            )
            if statement.value is None or not any(
                isinstance(target, ast.Name) and target.id == name for target in targets
            ):
                continue
            return statement.value
        return None

    @staticmethod
    def _reference_boolean(reference: p.Infra.SourceClassReference) -> bool | None:
        """Resolve the Boolean value of an already captured constant reference.

        Returns:
            The proven Boolean constant, or None for another reference.

        """
        match (reference.target, reference.attributes):
            case ("typing" | "typing_extensions", ("TYPE_CHECKING",)):
                return False
            case ("builtins", ("True",)):
                return True
            case ("builtins", ("False",)):
                return False
            case _:
                return None

    @classmethod
    def _runtime_guard(
        cls,
        spec: p.Infra.SourceBindingCollectorSpec,
        test: ast.expr,
        bindings: Mapping[str, p.Infra.SourceClassReference | None],
    ) -> bool | None:
        """Resolve only literal guards and captured constant provenance.

        Returns:
            The proven runtime truth value, or None for an unknown guard.

        """
        match test:
            case ast.Compare(
                left=ast.Name(id="__name__"),
                ops=[ast.Eq()],
                comparators=[ast.Constant(value="__main__")],
            ):
                return spec.module == "__main__"
            case ast.Constant(value=bool(literal_guard)):
                return literal_guard
            case _:
                pass
        if not isinstance(test, c.Infra.AST_NAME_REFERENCE_TYPES):
            return None
        head = test.value if isinstance(test, ast.Attribute) else test
        if not isinstance(head, ast.Name):
            return None
        visible = {**spec.lexical, **bindings}
        if head.id not in visible or visible[head.id] is None:
            return None
        guard = cls._reference(test, visible, spec)
        return cls._reference_boolean(guard)

    @staticmethod
    def type_checking_test(test: ast.expr) -> bool:
        """Return whether one condition gate is the TYPE_CHECKING constant.

        Returns:
            True for the bare name and for the ``typing`` /
            ``typing_extensions`` attribute forms.

        """
        if isinstance(test, ast.Name):
            return test.id == "TYPE_CHECKING"
        return (
            isinstance(test, ast.Attribute)
            and test.attr == "TYPE_CHECKING"
            and isinstance(test.value, ast.Name)
            and test.value.id in {"typing", "typing_extensions"}
        )

    @classmethod
    def _base_reference(
        cls,
        expression: ast.expr,
        bindings: Mapping[str, p.Infra.SourceClassReference | None],
        spec: p.Infra.SourceBindingCollectorSpec,
    ) -> p.Infra.SourceClassReference:
        """Resolve one class base, including a ``type(<class>)`` metaclass base.

        Native evaluation uses the captured expression's source-binding context;
        the selected metaclass retains its native declaration identity without
        importing the target module or executing its class construction.

        Returns:
            The base reference, the metaclass identity for a metaclass base.

        Raises:
            TypeError: If native inference does not supply a class binding.
            ValueError: If the native metaclass has no declaring identity.

        """
        if not (
            isinstance(expression, ast.Call)
            and isinstance(expression.func, ast.Name)
            and expression.func.id == "type"
            and "type" not in bindings
            and len(expression.args) == 1
            and not expression.keywords
        ):
            return cls._reference(expression, bindings, spec)
        offset = FlextInfraUtilitiesRopeRuntimeModuleQueries.source_offset(
            spec.provider.source_code, expression
        )
        context = spec.provider.get_source_binding_index().context_at(offset)
        inferred = FlextInfraUtilitiesRopeRuntimeBase.runtime_callable(
            "rope.base.evaluate", "eval_node"
        )(context.environment, expression)
        if not isinstance(inferred, p.Infra.RopePyName):
            message = (
                f"Native metaclass inference has no class binding in {spec.module}: "
                f"{ast.unparse(expression)}"
            )
            raise TypeError(message)
        metaclass = FlextInfraUtilitiesRopeRuntimeBase.require_class_object(
            inferred.get_object(), f"{spec.module}:{ast.unparse(expression)}"
        )
        identity = FlextInfraUtilitiesRopeRuntimeModules.native_object_identity(
            metaclass
        )
        module, separator, qualified_name = identity.partition("::")
        attributes = tuple(qualified_name.split("."))
        if not module or not separator or not all(attributes):
            message = (
                f"Native metaclass has no declaring identity in {spec.module}: "
                f"{ast.unparse(expression)}"
            )
            raise ValueError(message)
        return m.Infra.SourceClassReference(
            target=module,
            attributes=attributes,
            qualified_base=f"{module}.{qualified_name}",
        )

    @staticmethod
    def _reference(
        expression: ast.expr,
        bindings: Mapping[str, p.Infra.SourceClassReference | None],
        spec: p.Infra.SourceBindingCollectorSpec,
    ) -> p.Infra.SourceClassReference:
        """Capture the binding visible when a base expression is evaluated.

        Returns:
            The bound identity, attributes, and Ruff-qualified spelling.

        Raises:
            TypeError: If the expression is not a supported class reference.
            ValueError: If a governed lexical binding is not a class.

        """
        # Unwrap interleaved attributes and subscriptions before resolving the root.
        module = spec.module
        attributes: list[str] = []
        while isinstance(expression, ast.Subscript | ast.Attribute):
            if isinstance(expression, ast.Attribute):
                attributes.insert(0, expression.attr)
            expression = expression.value
        if not isinstance(expression, ast.Name):
            message = (
                f"Unsupported class reference in {module}: {ast.unparse(expression)}"
            )
            raise TypeError(message)
        name = expression.id
        star_module = bindings.get("*")
        if name in bindings:
            binding = bindings[name]
            if binding is None:
                # Why (fleet-automation 2026-10-12): external modules (the
                # stdlib above all) legitimately bind classes under runtime
                # conditionals the lexical walk cannot prove
                # (socketserver.ForkingMixIn under ``hasattr(os, "fork")``);
                # a governed module doing the same stays fail-loud.
                governed = bool(spec.package) and module.startswith(
                    f"{spec.package}.",
                )
                if governed:
                    message = f"Non-class binding used as a base in {module}: {name}"
                    raise ValueError(message)
                binding = m.Infra.SourceClassReference(
                    target=module,
                    attributes=(name,),
                    qualified_base=f"{module}.{name}",
                )
        elif star_module is not None and not hasattr(builtins, name):
            binding = m.Infra.SourceClassReference(
                target=star_module.target,
                attributes=(name,),
                qualified_base=f"{module}.{name}",
            )
        else:
            binding = m.Infra.SourceClassReference(
                target="builtins",
                attributes=(name,),
                qualified_base=f"{module}.{name}",
            )
        return m.Infra.SourceClassReference(
            target=binding.target,
            attributes=(*binding.attributes, *attributes),
            qualified_base=".".join((binding.qualified_base, *attributes)),
        )


__all__: list[str] = ["FlextInfraUtilitiesRopeSourceBindingCollector"]
