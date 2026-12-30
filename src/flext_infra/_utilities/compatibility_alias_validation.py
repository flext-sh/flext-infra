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

    class _Policy(NamedTuple):
        """Compiled declarative policy of the compatibility-alias cutover."""

        name_shape: re.Pattern[str]
        public_name_shape: re.Pattern[str]
        protected: frozenset[str]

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
            public_name_shape=re.compile(rule.public_alias_name_pattern),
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
        pure reference chain that resolves to a FLEXT-owned class declaration
        under another name. Dunder and private names, protected facade letters,
        generated sources, canonical module ``__all__`` publications, and
        canonical same-name declarations are never aliases.

        Returns:
            Every resolved alias binding in stable path order.

        """
        project_root = Path(project.root.real_path).resolve()
        modules, candidates = cls._collect_candidates(
            project,
            sources,
            project_root,
            cls._compiled_policy(),
        )
        if not candidates:
            return ()
        references, imported_modules, dynamic_modules = cls._collect_references_index(
            modules
        )
        referenced_paths = cls._module_paths(
            project,
            frozenset(imported_modules | dynamic_modules),
            tuple(modules),
        )
        return tuple(
            binding
            for path in sorted(candidates)
            for binding in candidates[path]
            if binding.name in references or path in referenced_paths
        )

    @classmethod
    def _collect_candidates(
        cls,
        project: p.Infra.RopeProject,
        sources: Mapping[Path, str],
        project_root: Path,
        policy: _Policy,
    ) -> tuple[
        dict[Path, p.Infra.RopeSourceModule],
        dict[Path, tuple[FlextInfraUtilitiesCompatibilityAliasValidation.Binding, ...]],
    ]:
        """Resolve every scope binding before any consumer reference filter.

        Returns:
            The native modules and each file's raw alias candidates.

        """
        modules: dict[Path, p.Infra.RopeSourceModule] = {}
        candidates: dict[
            Path,
            tuple[FlextInfraUtilitiesCompatibilityAliasValidation.Binding, ...],
        ] = {}
        for path, source in sorted(sources.items()):
            resolved = path.resolve()
            if (
                resolved.suffix != c.Infra.EXT_PYTHON
                or not resolved.is_relative_to(project_root)
                or source.startswith(c.Infra.AUTOGEN_MARKER)
            ):
                continue
            module = FlextInfraUtilitiesRopeCore.resolve_pymodule(
                project,
                FlextInfraUtilitiesRopeRuntimeTypes.require_file_resource(
                    project.get_resource(resolved.relative_to(project_root).as_posix()),
                    resolved,
                ),
            )
            modules[resolved] = module
            scope = module.get_scope()
            found = list(
                cls._scope_bindings(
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
                    )
                )
            )
            for statement in module.get_ast().body:
                if not isinstance(statement, ast.ClassDef):
                    continue
                found.extend(
                    cls._scope_bindings(
                        cls._ScopeContext(
                            path=resolved,
                            source=source,
                            module=module,
                            module_scope=scope,
                            owner=statement.name,
                            published=frozenset(),
                            policy=policy,
                            root=project_root,
                        )
                    )
                )
            if found:
                candidates[resolved] = tuple(found)
        return modules, candidates

    @classmethod
    def _collect_references_index(
        cls,
        modules: Mapping[Path, p.Infra.RopeSourceModule],
    ) -> tuple[set[str], set[str], set[str]]:
        """Collect references, imports, and dynamic-reflection modules.

        Returns:
            The reference names, imported module names and dynamic modules.

        """
        references: set[str] = set()
        imported_modules: set[str] = set()
        dynamic_modules: set[str] = set()
        for module in modules.values():
            file_modules: set[str] = set()
            cls._collect_references(
                module,
                references,
                imported_modules,
                file_modules,
            )
            if cls._has_dynamic_reflection(module):
                dynamic_modules.update(file_modules)
        return references, imported_modules, dynamic_modules

    @staticmethod
    def _module_paths(
        project: p.Infra.RopeProject,
        module_names: frozenset[str],
        module_paths: tuple[Path, ...],
    ) -> frozenset[Path]:
        """Resolve imported or reflected modules to governed source paths.

        Returns:
            Each governed path imported, or reflected with a dynamic name.

        """
        found_paths: set[Path] = set()
        for name in module_names:
            found = project.find_module(name)
            if found is not None:
                found_paths.add(Path(found.real_path).resolve())
            parts = tuple(name.split("."))
            if not parts:
                continue
            for path in module_paths:
                candidate = path.with_suffix("").parts
                if any(
                    candidate[index : index + len(parts)] == parts
                    for index in range(len(candidate))
                ):
                    found_paths.add(path)
        return frozenset(found_paths)

    @classmethod
    def _collect_references(
        cls,
        module: p.Infra.RopeSourceModule,
        names: set[str],
        imported_modules: set[str],
        file_modules: set[str],
    ) -> None:
        """Collect every name a module reads, imports, or spells as text."""
        for node in ast.walk(module.get_ast()):
            cls._collect_node_reference(
                node,
                names,
                imported_modules,
                file_modules,
            )

    @staticmethod
    def _collect_node_reference(
        node: ast.AST,
        names: set[str],
        imported_modules: set[str],
        file_modules: set[str],
    ) -> None:
        """Collect the reference contribution of one native AST node."""
        if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            names.add(node.id)
        elif isinstance(node, ast.Attribute):
            names.add(node.attr)
        elif isinstance(node, ast.ImportFrom):
            FlextInfraUtilitiesCompatibilityAliasValidation._collect_from_import(
                node,
                names,
                imported_modules,
                file_modules,
            )
        elif isinstance(node, ast.Import):
            FlextInfraUtilitiesCompatibilityAliasValidation._collect_import(
                node,
                names,
                imported_modules,
                file_modules,
            )
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            names.add(node.value)

    @staticmethod
    def _collect_from_import(
        node: ast.ImportFrom,
        names: set[str],
        imported_modules: set[str],
        file_modules: set[str],
    ) -> None:
        """Collect one native ``from`` import's module and bound names."""
        if node.module and not node.level:
            imported_modules.add(node.module)
            file_modules.add(node.module)
            for imported in node.names:
                if imported.name == "*":
                    continue
                qualified = f"{node.module}.{imported.name}"
                imported_modules.add(qualified)
                file_modules.add(qualified)
        for imported in node.names:
            names.add(imported.name)
            if imported.asname is not None:
                names.add(imported.asname)

    @staticmethod
    def _collect_import(
        node: ast.Import,
        names: set[str],
        imported_modules: set[str],
        file_modules: set[str],
    ) -> None:
        """Collect one native ``import`` statement's modules and bindings."""
        for imported in node.names:
            imported_modules.add(imported.name)
            file_modules.add(imported.name)
            names.add(imported.asname or imported.name.partition(".")[0])

    @staticmethod
    def _has_dynamic_reflection(module: p.Infra.RopeSourceModule) -> bool:
        """Whether a module reflectively reads an attribute with a dynamic name.

        Returns:
            True when ``getattr``/``hasattr``/``setattr``/``delattr`` receive a
            non-literal attribute argument.

        """
        reflectors = frozenset({"getattr", "hasattr", "setattr", "delattr"})
        for node in ast.walk(module.get_ast()):
            if not isinstance(node, ast.Call):
                continue
            attribute_args = node.args[1:]
            if not attribute_args:
                continue
            func = node.func
            name = (
                func.id
                if isinstance(func, ast.Name)
                else func.attr
                if isinstance(func, ast.Attribute)
                else None
            )
            attribute = attribute_args[0]
            if name in reflectors and not (
                isinstance(attribute, ast.Constant) and isinstance(attribute.value, str)
            ):
                return True
        return False

    @classmethod
    def _scope_bindings(
        cls,
        context: _ScopeContext,
    ) -> tuple[Binding, ...]:
        """Resolve the alias bindings declared in one native scope.

        Returns:
            Every compatibility-alias binding of this scope.

        """
        body: tuple[ast.stmt, ...] = tuple(context.module.get_ast().body)
        if context.owner is not None:
            owner_node = next(
                (
                    item
                    for item in body
                    if isinstance(item, ast.ClassDef) and item.name == context.owner
                ),
                None,
            )
            if owner_node is None:
                return ()
            body = tuple(owner_node.body)
        targets: list[str] = []
        for statement in body:
            pair = cls._statement_pair(statement)
            if pair is not None:
                targets.append(pair[0].id)
        ambiguous = frozenset(name for name in targets if targets.count(name) > 1)
        found: list[FlextInfraUtilitiesCompatibilityAliasValidation.Binding] = []
        for statement in body:
            binding = cls._statement_binding(context, statement, ambiguous)
            if binding is not None:
                found.append(binding)
        return tuple(found)

    @classmethod
    def _statement_binding(
        cls,
        context: _ScopeContext,
        statement: ast.stmt,
        ambiguous: frozenset[str],
    ) -> Binding | None:
        """Resolve one assignment statement into a compatibility-alias binding.

        Returns:
            The resolved binding, or None when the statement is not an alias.

        """
        pair = cls._statement_pair(statement)
        if pair is None:
            return None
        target_node, value_node = pair
        name = target_node.id
        if name in ambiguous or not cls._alias_name_admitted(context, name):
            return None
        target_text = cls._reference_text(value_node)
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
                target_node,
            ),
        )

    @classmethod
    def _target_is_alias(
        cls,
        context: _ScopeContext,
        name: str,
        target_text: str,
    ) -> bool:
        """Whether one pure reference targets a FLEXT-owned class under another name.

        Returns:
            True when the binding is a compatibility alias.

        """
        target_pyname = FlextInfraUtilitiesRopeRuntimeModules.expression_name(
            context.module_scope, target_text
        )
        if target_pyname is None:
            return False
        target_object = target_pyname.get_object()
        if not FlextInfraUtilitiesRopeRuntimeTypes.py_class(target_object):
            return False
        target_module = target_object.get_module()
        target_resource = target_module.get_resource()
        target_path = (
            Path(target_resource.real_path).resolve()
            if target_resource is not None
            else None
        )
        internal = (
            target_path is not None and target_path.is_relative_to(context.root)
        ) or target_module.get_name().startswith(c.Infra.INTERNAL_PREFIXES)
        if not internal:
            return False
        return not (
            context.owner is None
            and target_path == context.path
            and target_object.get_name() == name
        )

    @staticmethod
    def _alias_name_admitted(context: _ScopeContext, name: str) -> bool:
        """Whether one native scope name may name a compatibility alias.

        Returns:
            False for protected, private, unpublished-rule, and malformed names.

        """
        if name in context.policy.protected or name.startswith("_"):
            return False
        if context.owner is None and name in context.published:
            return False
        if c.Infra.DEFAULT_SRC_DIR in context.path.relative_to(context.root).parts:
            return context.policy.name_shape.match(name) is not None
        return context.policy.public_name_shape.match(name) is not None

    @staticmethod
    def _statement_pair(statement: ast.stmt) -> tuple[ast.Name, ast.expr] | None:
        """Return the bound name and value of one pure assignment statement.

        Returns:
            The name target and value expression, or None for another form.

        """
        if isinstance(statement, ast.Assign):
            if len(statement.targets) != 1 or not isinstance(
                statement.targets[0], ast.Name
            ):
                return None
            return statement.targets[0], statement.value
        if (
            isinstance(statement, ast.AnnAssign)
            and isinstance(statement.target, ast.Name)
            and statement.value is not None
        ):
            return statement.target, statement.value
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
        body: tuple[ast.stmt, ...] = tuple(module.get_ast().body)
        if binding.owner is not None:
            owner = next(
                (
                    item
                    for item in body
                    if isinstance(item, ast.ClassDef) and item.name == binding.owner
                ),
                None,
            )
            if owner is None:
                return None
            body = tuple(owner.body)
        for statement in body:
            pair = cls._statement_pair(statement)
            if pair is None:
                continue
            target_node, value_node = pair
            if (
                target_node.id == binding.name
                and cls._reference_text(value_node) == binding.target
            ):
                return statement
        return None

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
            pair[0],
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
        scope = module.get_scope()
        if binding.owner is None:
            return scope.get_defined_names().get(binding.name)
        owner = scope.get_defined_names().get(binding.owner)
        if owner is None:
            return None
        owner_object = owner.get_object()
        if not FlextInfraUtilitiesRopeRuntimeTypes.py_class(owner_object):
            return None
        return owner_object.get_attributes().get(binding.name)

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
        owner = next(
            (
                item
                for item in module.get_ast().body
                if isinstance(item, ast.ClassDef) and item.name == binding.owner
            ),
            None,
        )
        if owner is None:
            return ""
        body = [
            item
            for item in owner.body
            if not (
                isinstance(item, ast.Expr)
                and isinstance(item.value, ast.Constant)
                and isinstance(item.value.value, str)
            )
        ]
        if len(body) == 1 and body[0] is statement:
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
