"""Strict validation and native detection for compatibility-alias cutovers.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
import re
from collections.abc import Mapping
from pathlib import Path
from typing import NamedTuple

from flext_cli import u

from flext_infra import c, config, m, p
from flext_infra._utilities import FlextInfraUtilitiesQualifiedNames
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeCore,
    FlextInfraUtilitiesRopeRuntimeModules,
    FlextInfraUtilitiesRopeRuntimeRefactors,
    FlextInfraUtilitiesRopeRuntimeTypes,
)


class FlextInfraUtilitiesCompatibilityAliasValidation:
    """Detect, validate, and reject compatibility-alias bindings and residue."""

    class Binding(NamedTuple):
        """One compatibility-alias binding resolved through Rope."""

        path: Path
        owner: str | None
        name: str
        target: str
        offset: int
        annotated: bool
        import_alias: bool = False
        published: bool = False

    class _Policy(NamedTuple):
        """Compiled declarative policy of the compatibility-alias cutover."""

        name_shape: re.Pattern[str]
        protected: frozenset[str]

    class _Statement(NamedTuple):
        """The target name and pure value expression of one binding statement."""

        target: ast.Name
        value: ast.expr
        annotated: bool

    class _ScopeContext(NamedTuple):
        """The native scope and policy one binding scan shares."""

        path: Path
        source: str
        module: p.Infra.RopeSourceModule
        module_scope: p.Infra.RopeScope
        owner: str | None
        published: frozenset[str]
        policy: FlextInfraUtilitiesCompatibilityAliasValidation._Policy
        root: Path

    @classmethod
    def compatibility_alias_policy(cls) -> m.Infra.CompatibilityAliasRule:
        """Load the declarative compatibility-alias policy.

        Returns:
            The validated rule from ``config/rules/rope/compat-alias.yaml``.

        """
        document = u.Cli.yaml_safe_load(
            config.ssot_config_dir().parent / c.Infra.CODEMOD_ROPE_COMPAT_ALIAS_RELPATH
        ).unwrap()
        return u.Cli.config_decode(document, m.Infra.CompatibilityAliasRule)

    @classmethod
    def _compiled_policy(cls) -> _Policy:
        """Compile the declarative rule once per detection pass.

        Returns:
            The compiled name shapes and protected names.

        """
        rule = cls.compatibility_alias_policy()
        return cls._Policy(
            name_shape=re.compile(rule.alias_name_pattern),
            protected=frozenset(rule.protected_names),
        )

    @classmethod
    def compat_alias_bindings(
        cls,
        sources: Mapping[Path, str],
        project: p.Infra.RopeProject,
    ) -> tuple[Binding, ...]:
        """Detect pure compatibility aliases through the native Rope model.

        A candidate is a module or class-body binding of one identifier to a
        pure reference chain that resolves to a FLEXT-owned declaration under
        another name. Dunder and private names, protected facade letters,
        generated sources, and canonical same-name declarations are never
        aliases.

        Returns:
            Every resolved alias binding in stable path order.

        """
        policy = cls._compiled_policy()
        facade_shape = re.compile(c.Infra.FACADE_FAMILY_CLASS_PATTERN)
        project_root = Path(project.root.real_path).resolve()
        found: list[FlextInfraUtilitiesCompatibilityAliasValidation.Binding] = []
        for path, source in sorted(sources.items()):
            resolved = path.resolve()
            if (
                resolved.suffix != c.Infra.EXT_PYTHON
                or not resolved.is_relative_to(project_root)
                or source.startswith(c.Infra.AUTOGEN_MARKER)
            ):
                continue
            resource = FlextInfraUtilitiesRopeRuntimeTypes.require_file_resource(
                project.get_resource(resolved.relative_to(project_root).as_posix()),
                resolved,
            )
            module = FlextInfraUtilitiesRopeCore.resolve_pymodule(project, resource)
            scope = module.get_scope()
            found.extend(
                cls._module_bindings(
                    cls._ScopeContext(
                        path=resolved,
                        source=source,
                        module=module,
                        module_scope=scope,
                        owner=None,
                        published=frozenset(
                            module.get_string_sequence(c.Infra.DUNDER_ALL) or ()
                        ),
                        policy=policy,
                        root=project_root,
                    ),
                    facade_shape,
                )
            )
        return tuple(found)

    @classmethod
    def _module_bindings(
        cls,
        context: _ScopeContext,
        facade_shape: re.Pattern[str],
    ) -> tuple[Binding, ...]:
        """Resolve module-level aliases and facade class aliases.

        Returns:
            Every compatibility-alias binding of one module.

        """
        found = list(cls._scope_bindings(context))
        for statement in context.module.get_ast().body:
            if isinstance(statement, ast.ClassDef) and facade_shape.match(
                statement.name
            ):
                found.extend(cls._class_bindings(context, statement, "", facade_shape))
            elif isinstance(statement, ast.ImportFrom):
                found.extend(cls._import_alias_bindings(context, statement))
        return tuple(found)

    @classmethod
    def _import_alias_bindings(
        cls,
        context: _ScopeContext,
        node: ast.ImportFrom,
    ) -> tuple[Binding, ...]:
        """Collect renamed ``from`` imports for census parity.

        Returns:
            Every import-alias binding declared by one import statement.

        """
        found: list[FlextInfraUtilitiesCompatibilityAliasValidation.Binding] = []
        for imported in node.names:
            if imported.asname is None or imported.asname == imported.name:
                continue
            if (
                imported.asname.startswith("_")
                or imported.asname in context.policy.protected
            ):
                continue
            found.append(
                cls.Binding(
                    path=context.path,
                    owner=None,
                    name=imported.asname,
                    target=imported.name,
                    offset=FlextInfraUtilitiesRopeRuntimeModules.source_offset(
                        context.source,
                        imported,
                    ),
                    annotated=False,
                    import_alias=True,
                )
            )
        return tuple(found)

    @classmethod
    def _class_bindings(
        cls,
        context: _ScopeContext,
        node: ast.ClassDef,
        prefix: str,
        facade_shape: re.Pattern[str],
    ) -> tuple[Binding, ...]:
        """Resolve aliases of one facade class and its nested facade classes.

        Returns:
            Every compatibility-alias binding of this facade class hierarchy.

        """
        owner = f"{prefix}{node.name}" if prefix else node.name
        class_context = cls._ScopeContext(
            path=context.path,
            source=context.source,
            module=context.module,
            module_scope=context.module_scope,
            owner=owner,
            published=frozenset(),
            policy=context.policy,
            root=context.root,
        )
        found = list(cls._scope_bindings(class_context))
        for statement in node.body:
            if isinstance(statement, ast.ClassDef) and facade_shape.match(
                statement.name
            ):
                found.extend(
                    cls._class_bindings(
                        class_context,
                        statement,
                        f"{owner}.",
                        facade_shape,
                    )
                )
        return tuple(found)

    @staticmethod
    def _external_module_kind(
        module: p.Infra.RopeSemanticModule,
    ) -> str | None:
        """Classify an installed library module without computing its modname.

        Returns:
            ``pydantic``, ``enum``, or None for another module.

        """
        resource = module.get_resource()
        if resource is None:
            return None
        path = Path(resource.real_path)
        if any(
            part == "pydantic" or part.startswith("pydantic_") for part in path.parts
        ):
            return "pydantic"
        if path.name == "enum.py":
            return "enum"
        return None

    @classmethod
    def _scope_bindings(
        cls,
        context: _ScopeContext,
    ) -> tuple[Binding, ...]:
        """Resolve the alias bindings declared in one native scope.

        Returns:
            Every compatibility-alias binding of this scope.

        """
        body = cls._scope_body(context)
        if body is None:
            return ()
        targets: list[str] = []
        for statement in body:
            pair = cls._statement_pair(statement)
            if pair is not None:
                targets.append(pair.target.id)
        if not targets:
            return ()
        ambiguous = frozenset(name for name in targets if targets.count(name) > 1)
        member_kind = cls._member_container_kind(context)
        found: list[FlextInfraUtilitiesCompatibilityAliasValidation.Binding] = []
        for statement in body:
            binding = cls._statement_binding(
                context,
                statement,
                ambiguous,
                member_kind,
            )
            if binding is not None:
                found.append(binding)
        return tuple(found)

    @classmethod
    def _scope_body(
        cls,
        context: _ScopeContext,
    ) -> tuple[ast.stmt, ...] | None:
        """Return the statements of the module or dotted owner class.

        Returns:
            The owned statement sequence, or None when the owner is absent.

        """
        body: tuple[ast.stmt, ...] = tuple(context.module.get_ast().body)
        if context.owner is None:
            return body
        for part in context.owner.split("."):
            node = next(
                (
                    item
                    for item in body
                    if isinstance(item, ast.ClassDef) and item.name == part
                ),
                None,
            )
            if node is None:
                return None
            body = tuple(node.body)
        return body

    @classmethod
    def _statement_binding(
        cls,
        context: _ScopeContext,
        statement: ast.stmt,
        ambiguous: frozenset[str],
        member_kind: str,
    ) -> Binding | None:
        """Resolve one assignment statement into a compatibility-alias binding.

        Returns:
            The resolved binding, or None when the statement is not an alias.

        """
        pair = cls._statement_pair(statement)
        if pair is None:
            return None
        name = pair.target.id
        if name in ambiguous or not cls._alias_name_admitted(context, name):
            return None
        if context.owner is not None and cls._skip_member(
            member_kind, annotated=pair.annotated
        ):
            return None
        target_text = cls._reference_text(pair.value)
        if target_text is None:
            return None
        if not cls._target_is_alias(context, name, target_text):
            return None
        return cls.Binding(
            path=context.path,
            owner=context.owner,
            name=name,
            target=target_text,
            offset=FlextInfraUtilitiesRopeRuntimeModules.source_offset(
                context.source,
                pair.target,
            ),
            annotated=pair.annotated,
            published=context.owner is None and name in context.published,
        )

    @classmethod
    def _target_is_alias(
        cls,
        context: _ScopeContext,
        name: str,
        target_text: str,
    ) -> bool:
        """Whether one pure reference targets a FLEXT-owned declaration.

        Returns:
            True when the binding is a compatibility alias under another name.

        """
        target_pyname = FlextInfraUtilitiesRopeRuntimeModules.expression_name(
            context.module_scope, target_text
        )
        if target_pyname is None:
            return cls._targets_facade(context, target_text)
        target_object = target_pyname.get_object()
        if not cls._target_kind_admitted(target_object):
            return False
        target_module = target_object.get_module()
        if target_module is None:
            return False
        target_resource = target_module.get_resource()
        target_path = (
            Path(target_resource.real_path).resolve()
            if target_resource is not None
            else None
        )
        internal = (
            cls._module_is_flext(target_module)
            or cls._owned_source_path(target_path, context.root)
            or cls._targets_facade(context, target_text)
        )
        if not internal:
            return False
        target_name = FlextInfraUtilitiesRopeRuntimeTypes.require_named_object(
            target_object,
            "compatibility alias target",
        ).get_name()
        canonical = (
            context.owner is None
            and target_path == context.path
            and target_name == name
        )
        if canonical:
            return False
        if context.owner is not None:
            cls._reject_mro_conflict(context, name, target_object)
        return True

    @classmethod
    def _targets_facade(
        cls,
        context: _ScopeContext,
        target_text: str,
    ) -> bool:
        """Whether a dotted reference is rooted at a proven FLEXT facade letter.

        Returns:
            True when the root binds to a FLEXT import or FLEXT declaration.

        """
        root, separator, _rest = target_text.partition(".")
        if not separator or root not in c.Infra.ALIAS_NAMES:
            return False
        binding = context.module_scope.get_names().get(root)
        if binding is None:
            return False
        types = FlextInfraUtilitiesRopeRuntimeTypes
        if types.imported_name(binding):
            module_name = binding.imported_module.module_name or ""
            return module_name.partition(".")[0].startswith(c.Infra.INTERNAL_PREFIXES)
        if types.imported_module(binding):
            module_name = binding.module_name or ""
            return module_name.partition(".")[0].startswith(c.Infra.INTERNAL_PREFIXES)
        target_object = binding.get_object()
        target_module = target_object.get_module()
        if target_module is None:
            return False
        resource = target_module.get_resource()
        target_path = (
            Path(resource.real_path).resolve() if resource is not None else None
        )
        return cls._module_is_flext(target_module) or cls._owned_source_path(
            target_path, context.root
        )

    @staticmethod
    def _module_is_flext(module: p.Infra.RopeSemanticModule) -> bool:
        """Whether a module belongs to a FLEXT-named distribution.

        Returns:
            True when the installed top-level package carries the FLEXT prefix.

        """
        resource = module.get_resource()
        if resource is None:
            return False
        parts = Path(resource.real_path).parts
        for index, part in enumerate(parts):
            if part in {"site-packages", "dist-packages"}:
                return index + 1 < len(parts) and parts[index + 1].startswith(
                    c.Infra.INTERNAL_PREFIXES
                )
        return False

    @staticmethod
    def _owned_source_path(target_path: Path | None, root: Path) -> bool:
        """Whether a target lives in governed source, not an installed environment.

        Returns:
            True when the path is under the repository and outside environment
            directories.

        """
        if target_path is None or not target_path.is_relative_to(root):
            return False
        excluded = {
            c.Infra.ENVIRONMENT_DIRECTORY,
            "site-packages",
            "dist-packages",
        }
        return not any(part in excluded for part in target_path.relative_to(root).parts)

    @staticmethod
    def _target_kind_admitted(target_object: p.Infra.RopePyObject) -> bool:
        """Whether a native target object is a class, function, or module.

        Returns:
            True for an inlinable declaration-like target.

        """
        return (
            FlextInfraUtilitiesRopeRuntimeTypes.py_class(target_object)
            or FlextInfraUtilitiesRopeRuntimeTypes.py_function(target_object)
            or FlextInfraUtilitiesRopeRuntimeTypes.pymodule(target_object)
        )

    @classmethod
    def _reject_mro_conflict(
        cls,
        context: _ScopeContext,
        name: str,
        target_object: p.Infra.RopePyObject,
    ) -> None:
        """Refuse a same-name binding that denotes another object in the MRO.

        Raises:
            ValueError: If a base class binds the same name to another object.

        """
        owner_class = cls._owner_class(context)
        if owner_class is None:
            return
        for ancestor in owner_class.get_mro():
            if ancestor == owner_class:
                continue
            bound = ancestor.get_attributes().get(name)
            if bound is None:
                continue
            other = bound.get_object()
            if other == target_object:
                continue
            ancestor_module = ancestor.get_module()
            module_name = (
                ancestor_module.get_name() if ancestor_module is not None else ""
            )
            ancestor_name = FlextInfraUtilitiesRopeRuntimeTypes.require_named_object(
                ancestor,
                "compatibility alias MRO base",
            ).get_name()
            msg = (
                "conflicting MRO compatibility alias: "
                f"{context.path}:{context.owner}.{name} conflicts with "
                f"{module_name}.{ancestor_name}.{name}"
            )
            raise ValueError(msg)

    @classmethod
    def _owner_class(
        cls,
        context: _ScopeContext,
    ) -> p.Infra.RopeSourceClass | None:
        """Resolve the native class object owning a class-scope binding.

        Returns:
            The owning class, or None when it cannot be resolved.

        """
        return cls._resolve_owner(context.module_scope, context.owner)

    @staticmethod
    def _resolve_owner(
        module_scope: p.Infra.RopeScope,
        owner: str | None,
    ) -> p.Infra.RopeSourceClass | None:
        """Resolve a dotted owner path from a native module scope.

        Returns:
            The owning class, or None when it cannot be resolved.

        """
        if owner is None:
            return None
        parts = owner.split(".")
        pyname = module_scope.get_names().get(parts[0])
        if pyname is None:
            return None
        current = pyname.get_object()
        for part in parts[1:]:
            if not FlextInfraUtilitiesRopeRuntimeTypes.py_class(current):
                return None
            next_name = current.get_attributes().get(part)
            if next_name is None:
                return None
            current = next_name.get_object()
        if not FlextInfraUtilitiesRopeRuntimeTypes.py_class(current):
            return None
        return current

    @classmethod
    def _member_container_kind(cls, context: _ScopeContext) -> str:
        """Classify the owning class as enum, pydantic, exception, or plain.

        Returns:
            The first recognized member container kind, or an empty string.

        """
        owner = cls._owner_class(context)
        if owner is None:
            return ""
        for ancestor in owner.get_mro():
            module = ancestor.get_module()
            if module is not None:
                kind = cls._external_module_kind(module)
                if kind == "enum":
                    return "enum"
                if kind == "pydantic":
                    return "pydantic"
            if FlextInfraUtilitiesRopeRuntimeTypes.abstract_class(
                ancestor
            ) and ancestor.get_name() in {"Exception", "BaseException"}:
                return "exception"
        return ""

    @staticmethod
    def _skip_member(member_kind: str, *, annotated: bool) -> bool:
        """Whether the owning class member is an Enum member or model field.

        Returns:
            True when an Enum member or annotated model/exception field.

        """
        if member_kind == "enum":
            return True
        return annotated and member_kind in {"pydantic", "exception"}

    @staticmethod
    def _alias_name_admitted(context: _ScopeContext, name: str) -> bool:
        """Whether one native scope name may name a compatibility alias.

        Returns:
            False for protected, private, unpublished-rule, and malformed names.

        """
        if name in context.policy.protected or name.startswith("_"):
            return False
        return context.policy.name_shape.match(name) is not None

    @classmethod
    def _statement_pair(cls, statement: ast.stmt) -> _Statement | None:
        """Return the target and value of one binding statement.

        Returns:
            The statement pair, or None for another statement form.

        """
        if isinstance(statement, ast.Assign):
            if len(statement.targets) != 1 or not isinstance(
                statement.targets[0], ast.Name
            ):
                return None
            return cls._Statement(
                target=statement.targets[0],
                value=statement.value,
                annotated=False,
            )
        if (
            isinstance(statement, ast.AnnAssign)
            and isinstance(statement.target, ast.Name)
            and statement.value is not None
        ):
            return cls._Statement(
                target=statement.target,
                value=statement.value,
                annotated=True,
            )
        return None

    @classmethod
    def binding_statement(
        cls,
        module: p.Infra.RopeSourceModule,
        binding: Binding,
    ) -> ast.stmt | None:
        """Resolve the current assignment statement of one detected binding.

        Returns:
            The native assignment statement, or None when it no longer exists.

        """
        body = cls._module_scope_body(module, binding)
        for statement in body:
            pair = cls._statement_pair(statement)
            if pair is None:
                continue
            if (
                pair.target.id == binding.name
                and cls._reference_text(pair.value) == binding.target
            ):
                return statement
        return None

    @classmethod
    def _module_scope_body(
        cls,
        module: p.Infra.RopeSourceModule,
        binding: Binding,
    ) -> tuple[ast.stmt, ...]:
        """Return the statement body owning one resolved binding.

        Returns:
            The module or dotted owner class body.

        """
        body: tuple[ast.stmt, ...] = tuple(module.get_ast().body)
        if binding.owner is None:
            return body
        for part in binding.owner.split("."):
            node = next(
                (
                    item
                    for item in body
                    if isinstance(item, ast.ClassDef) and item.name == part
                ),
                None,
            )
            if node is None:
                return ()
            body = tuple(node.body)
        return body

    @classmethod
    def binding_offset(
        cls,
        module: p.Infra.RopeSourceModule,
        binding: Binding,
    ) -> int | None:
        """Resolve the current source offset of one detected binding.

        Returns:
            The native source offset of the bound name, or None when absent.

        """
        statement = cls.binding_statement(module, binding)
        if statement is None:
            return None
        pair = cls._statement_pair(statement)
        if pair is None:
            return None
        return FlextInfraUtilitiesRopeRuntimeModules.source_offset(
            module.source_code,
            pair.target,
        )

    @classmethod
    def binding_is_annotated(
        cls,
        module: p.Infra.RopeSourceModule,
        binding: Binding,
    ) -> bool:
        """Whether the current binding statement is an annotated assignment.

        Returns:
            True when the binding statement is an ``AnnAssign``.

        """
        return isinstance(cls.binding_statement(module, binding), ast.AnnAssign)

    @classmethod
    def binding_removal(
        cls,
        module: p.Infra.RopeSourceModule,
        binding: Binding,
    ) -> tuple[int, int, str] | None:
        """Resolve one binding statement's exact line removal.

        Returns:
            The first line, last line, and replacement text, or None if absent.

        Raises:
            ValueError: If the alias shares its line with other code.

        """
        statement = cls.binding_statement(module, binding)
        if statement is None:
            return None
        lines = module.source_code.splitlines()
        last_line = statement.end_lineno or statement.lineno
        before = lines[statement.lineno - 1][: statement.col_offset].strip()
        after = lines[last_line - 1][statement.end_col_offset or 0 :].strip()
        if before or (after and not after.startswith("#")):
            msg = (
                "compatibility alias shares its line with other code: "
                f"{binding.path}:{binding.name}"
            )
            raise ValueError(msg)
        return (
            statement.lineno,
            last_line,
            cls._removal_text(module, statement, binding),
        )

    @classmethod
    def export_removal(
        cls,
        module: p.Infra.RopeSourceModule,
        name: str,
    ) -> tuple[int, int] | None:
        """Resolve the exact source span of one ``__all__`` entry.

        Returns:
            The character start and end of the entry (plus one comma), or None.

        """
        for statement in module.get_ast().body:
            if not isinstance(statement, (ast.Assign, ast.AnnAssign)):
                continue
            targets = (
                statement.targets
                if isinstance(statement, ast.Assign)
                else (statement.target,)
            )
            if not any(
                isinstance(target, ast.Name) and target.id == c.Infra.DUNDER_ALL
                for target in targets
            ):
                continue
            value = statement.value
            if not isinstance(value, (ast.List, ast.Tuple, ast.Set)):
                continue
            for element in value.elts:
                if isinstance(element, ast.Constant) and element.value == name:
                    start = FlextInfraUtilitiesRopeRuntimeModules.source_offset(
                        module.source_code,
                        element,
                    )
                    end = FlextInfraUtilitiesRopeRuntimeModules.source_offset(
                        module.source_code,
                        element,
                        end=True,
                    )
                    if end < len(module.source_code) and module.source_code[end] == ",":
                        end += 1
                    elif start > 0 and module.source_code[start - 1] == ",":
                        start -= 1
                    return start, end
        return None

    @classmethod
    def reference_names(
        cls,
        modules: Mapping[Path, p.Infra.RopeSourceModule],
    ) -> frozenset[str]:
        """Collect every name read, imported, or attributed by governed modules.

        Returns:
            The observable reference names across the workspace view.

        """
        names: set[str] = set()
        for module in modules.values():
            for node in ast.walk(module.get_ast()):
                if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
                    names.add(node.id)
                elif isinstance(node, ast.Attribute):
                    names.add(node.attr)
                elif isinstance(node, ast.ImportFrom):
                    names.update(
                        name
                        for imported in node.names
                        for name in (imported.name, imported.asname)
                        if name is not None
                    )
                elif isinstance(node, ast.Import):
                    names.update(
                        imported.asname or imported.name.partition(".")[0]
                        for imported in node.names
                    )
        return frozenset(names)

    @classmethod
    def binding_has_uses(
        cls,
        project: p.Infra.RopeProject,
        module: p.Infra.RopeSourceModule,
        binding: Binding,
        resources: tuple[p.Infra.RopeResource, ...],
    ) -> bool:
        """Whether native occurrence search finds a read of one binding.

        Returns:
            True when any resource reads the binding outside its declaration.

        """
        pyname = cls._binding_pyname(module, binding)
        if pyname is None:
            return False
        finder = FlextInfraUtilitiesRopeRuntimeRefactors.create_occurrence_finder(
            project,
            binding.name,
            pyname,
            imports=True,
            options=m.Infra.RopeOccurrenceOptions(in_hierarchy=True),
        )
        return any(
            any(
                not occurrence.is_defined()
                for occurrence in finder.find_occurrences(resource=resource)
            )
            for resource in resources
        )

    @classmethod
    def _binding_pyname(
        cls,
        module: p.Infra.RopeSourceModule,
        binding: Binding,
    ) -> p.Infra.RopePyName | None:
        """Resolve the native PyName of one detected binding.

        Returns:
            The native binding, or None when it cannot be resolved.

        """
        if binding.owner is None:
            return module.get_scope().get_defined_names().get(binding.name)
        owner = cls._resolve_owner(module.get_scope(), binding.owner)
        if owner is None:
            return None
        return owner.get_attributes().get(binding.name)

    @classmethod
    def reflective_alias_access(
        cls,
        modules: Mapping[Path, p.Infra.RopeSourceModule],
        binding: Binding,
    ) -> bool:
        """Whether any module reflects on one compatibility alias's owner.

        The receiver of each reflector call is resolved through Rope; only a
        receiver that reaches the declaring module or owning class refuses.
        Dynamic attribute arguments are refused at the same proven receiver.

        Returns:
            True when a reflector can read the alias on its native owner.

        """
        owner_module = modules.get(binding.path)
        if owner_module is None:
            return False
        reflectors = frozenset({
            "builtins.getattr",
            "builtins.hasattr",
            "builtins.setattr",
            "builtins.delattr",
        })
        return any(
            cls._module_reflects_alias(module, binding, owner_module, reflectors)
            for module in modules.values()
        )

    @staticmethod
    def _is_reflector_call(
        node: ast.Call,
        resolver: FlextInfraUtilitiesQualifiedNames.NativeQualifiedNames,
        reflectors: frozenset[str],
    ) -> bool:
        """Whether a call resolves to a builtin reflector, including aliases.

        Returns:
            True when the call target is one of the four builtin reflectors.

        """
        return any(
            origin in {resolver.IMPORT, resolver.BUILTIN} and name in reflectors
            for name, origin in resolver.names(node.func)
        )

    @classmethod
    def _module_reflects_alias(
        cls,
        module: p.Infra.RopeSourceModule,
        binding: Binding,
        owner_module: p.Infra.RopeSourceModule,
        reflectors: frozenset[str],
    ) -> bool:
        """Whether one module reflectively reads an alias from its native owner.

        Returns:
            True when a reflector call reaches the owner or cannot be proven
            unrelated.

        """
        source = module.source_code
        if not any(name.rpartition(".")[2] in source for name in reflectors):
            return False
        names = {
            binding.name,
            binding.path.stem,
            binding.path.parent.name,
            *(part for part in (binding.owner or "").split(".") if part),
        }
        if not any(name in source for name in names if name):
            return False
        tree = module.get_ast()
        resolver = FlextInfraUtilitiesQualifiedNames.NativeQualifiedNames(tree)
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            if not cls._is_reflector_call(node, resolver, reflectors):
                continue
            attribute_args = node.args[1:]
            if not attribute_args:
                continue
            attribute = attribute_args[0]
            if (
                isinstance(attribute, ast.Constant)
                and isinstance(attribute.value, str)
                and attribute.value != binding.name
            ):
                continue
            reached = cls._receiver_reaches_binding(module, node, binding, owner_module)
            if reached is True or reached is None:
                return True
        return False

    @classmethod
    def _receiver_reaches_binding(
        cls,
        module: p.Infra.RopeSourceModule,
        call: ast.Call,
        binding: Binding,
        owner_module: p.Infra.RopeSourceModule,
    ) -> bool | None:
        """Whether a reflector call's receiver resolves to the alias owner.

        Returns:
            True when it reaches the owner, False when proven unrelated, or
            None when the receiver is unproven.

        """
        if not call.args:
            return False
        receiver = call.args[0]
        receiver_object = (
            cls._call_receiver_object(module, receiver, call.lineno)
            if isinstance(receiver, ast.Call)
            else cls._reference_receiver_object(module, receiver, call.lineno)
        )
        if receiver_object is None:
            return None
        if binding.owner is not None:
            return cls._class_receiver_reaches(
                receiver_object,
                binding,
                owner_module,
            )
        return cls._module_receiver_reaches(receiver_object, binding)

    @classmethod
    def _reference_receiver_object(
        cls,
        module: p.Infra.RopeSourceModule,
        node: ast.expr,
        lineno: int,
    ) -> p.Infra.RopePyObject | None:
        """Resolve a pure receiver reference to its native object.

        Returns:
            The referenced class/module/object, or None when unresolved.

        """
        text = cls._reference_text(node)
        if text is None:
            return None
        if text == "self":
            return cls._enclosing_class(module, lineno)
        scope = module.get_scope().get_inner_scope_for_line(lineno)
        pyname = FlextInfraUtilitiesRopeRuntimeModules.expression_name(scope, text)
        return None if pyname is None else pyname.get_object()

    @classmethod
    def _call_receiver_object(
        cls,
        module: p.Infra.RopeSourceModule,
        call: ast.Call,
        lineno: int,
    ) -> p.Infra.RopePyObject | None:
        """Resolve a call receiver such as ``Owner()`` or ``type(self)``.

        Returns:
            The constructed or queried native object, or None if unresolved.

        """
        function_text = cls._reference_text(call.func)
        if function_text is None or not call.args:
            return None
        if function_text == "type":
            inner = cls._reference_text(call.args[0])
            return cls._enclosing_class(module, lineno) if inner == "self" else None
        scope = module.get_scope().get_inner_scope_for_line(lineno)
        pyname = FlextInfraUtilitiesRopeRuntimeModules.expression_name(
            scope, function_text
        )
        return None if pyname is None else pyname.get_object()

    @staticmethod
    def _enclosing_class(
        module: p.Infra.RopeSourceModule,
        lineno: int,
    ) -> p.Infra.RopeSourceClass | None:
        """Return the innermost class scope enclosing one source line.

        Returns:
            The enclosing source class, or None in module scope.

        """
        scope = module.get_scope().get_inner_scope_for_line(lineno)
        while scope is not None:
            if scope.get_kind() == c.Infra.RopeScopeKind.CLASS:
                candidate = scope.pyobject
                if FlextInfraUtilitiesRopeRuntimeTypes.py_class(candidate):
                    return candidate
                return None
            scope = scope.parent
        return None

    @classmethod
    def _class_receiver_reaches(
        cls,
        receiver: p.Infra.RopePyObject,
        binding: Binding,
        owner_module: p.Infra.RopeSourceModule,
    ) -> bool:
        """Whether a reflected class receiver reaches the alias owner.

        Returns:
            True for the owner class or one of its subclasses.

        """
        expected = cls._resolve_owner(owner_module.get_scope(), binding.owner)
        if expected is None:
            return False
        if receiver == expected:
            return True
        return (
            FlextInfraUtilitiesRopeRuntimeTypes.abstract_class(receiver)
            and expected in receiver.get_mro()
        )

    @staticmethod
    def _module_receiver_reaches(
        receiver: p.Infra.RopePyObject,
        binding: Binding,
    ) -> bool:
        """Whether a reflected module receiver contains the alias module.

        Returns:
            True when the receiver is the declaring module or a package root.

        """
        if not FlextInfraUtilitiesRopeRuntimeTypes.pymodule(receiver):
            return False
        resource = receiver.get_resource()
        if resource is None:
            return False
        receiver_path = Path(resource.real_path).resolve()
        if receiver_path.name == c.Infra.INIT_PY:
            receiver_path = receiver_path.parent
        return binding.path == receiver_path or binding.path.is_relative_to(
            receiver_path
        )

    @staticmethod
    def _removal_text(
        module: p.Infra.RopeSourceModule,
        statement: ast.stmt,
        binding: Binding,
    ) -> str:
        """Keep a class body valid when its only member was the alias.

        Returns:
            ``pass`` at the alias indentation for an otherwise empty class.

        """
        if binding.owner is None:
            return ""
        body = list(module.get_ast().body)
        for part in binding.owner.split("."):
            node = next(
                (
                    item
                    for item in body
                    if isinstance(item, ast.ClassDef) and item.name == part
                ),
                None,
            )
            if node is None:
                return ""
            body = list(node.body)
        members = [
            item
            for item in body
            if not (
                isinstance(item, ast.Expr)
                and isinstance(item.value, ast.Constant)
                and isinstance(item.value.value, str)
            )
        ]
        if len(members) == 1 and members[0] is statement:
            return f"{' ' * statement.col_offset}pass\n"
        return ""

    @staticmethod
    def _reference_text(node: p.Infra.RopeAstNode) -> str | None:
        """Return the dotted reference text of a pure name/attribute chain.

        Returns:
            The dotted reference, or None for any non-reference expression.

        """
        if isinstance(node, ast.Name):
            return node.id
        if isinstance(node, ast.Attribute):
            base = FlextInfraUtilitiesCompatibilityAliasValidation._reference_text(
                node.value
            )
            return None if base is None else f"{base}.{node.attr}"
        return None

    @staticmethod
    def require_static_compatibility_alias_exports(
        source: str,
        file_path: Path,
        aliases: frozenset[str],
    ) -> None:
        """Reject dynamic export ownership before changing an alias owner.

        Raises:
            ValueError: If dynamic __all__ blocks alias cutover in.

        """
        if not aliases:
            return
        module = FlextInfraUtilitiesRopeRuntimeModules.build_string_module(None, source)
        sequence = module.get_string_sequence(c.Infra.DUNDER_ALL)
        if sequence is None:
            return
        if sequence == () and c.Infra.DUNDER_ALL in source:
            msg = f"dynamic __all__ blocks alias cutover in {file_path}"
            raise ValueError(msg)

    @staticmethod
    def require_zero_compatibility_alias_residue(
        source: str,
        file_path: Path,
        *,
        qualified_aliases: Mapping[str, str],
        exported_aliases: frozenset[str],
    ) -> None:
        """Require removed identities and their literal exports to disappear.

        Raises:
            ValueError: If qualified alias residue; or if alias export residue in.

        """
        module = FlextInfraUtilitiesRopeRuntimeModules.build_string_module(None, source)
        sequence = module.get_string_sequence(c.Infra.DUNDER_ALL)
        if sequence is not None and any(
            alias in sequence for alias in exported_aliases
        ):
            msg = f"alias export residue in {file_path}"
            raise ValueError(msg)
        residue = sorted(
            FlextInfraUtilitiesQualifiedNames.qualified_name_residue(
                source,
                qualified_aliases,
            ),
        )
        if residue:
            msg = f"qualified alias residue {residue[0]} in {file_path}"
            raise ValueError(msg)


__all__: list[str] = ["FlextInfraUtilitiesCompatibilityAliasValidation"]
