"""Automatic class-nesting plans derived from the public Rope workspace.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
import re
import time
import traceback
from collections.abc import Mapping, MutableMapping, Sequence
from contextlib import ExitStack
from difflib import SequenceMatcher
from fnmatch import fnmatch
from io import StringIO
from pathlib import Path

from flext_cli import u
from rope.base.fscommands import file_data_to_unicode

from flext_infra import c, m, p, r, t
from flext_infra._utilities import (
    FlextInfraUtilitiesCodegenNamespace,
    FlextInfraUtilitiesPrivateImportFacades,
    FlextInfraUtilitiesProtectedEditLinting,
    FlextInfraUtilitiesWorkspaceSnapshot,
)
from flext_infra._utilities._promoted import FlextInfraUtilitiesPromotedWorkspace
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeCore,
    FlextInfraUtilitiesRopeCorePyModule,
    FlextInfraUtilitiesRopeRuntimeModules,
    FlextInfraUtilitiesRopeRuntimeRefactors,
    FlextInfraUtilitiesRopeRuntimeTypes,
    FlextInfraUtilitiesRopeStructure,
)
from flext_infra._utilities._rope._analysis import (
    FlextInfraUtilitiesRopeAnalysisExports,
)
from flext_infra._utilities._semantic_cutover import (
    FlextInfraUtilitiesDeclarationPayload,
    FlextInfraUtilitiesSemanticCutoverClassScope,
    FlextInfraUtilitiesSemanticDeclarationRelocation,
    FlextInfraUtilitiesSemanticCutoverEdits,
    FlextInfraUtilitiesSemanticCutoverNestingOwner,
    FlextInfraUtilitiesSemanticCutoverNestingRegions,
    FlextInfraUtilitiesSemanticFamilyFlatten,
    FlextInfraUtilitiesSemanticTestHelpers,
)


class FlextInfraUtilitiesSemanticCutoverNesting(
    FlextInfraUtilitiesSemanticTestHelpers,
    FlextInfraUtilitiesSemanticFamilyFlatten,
    FlextInfraUtilitiesSemanticCutoverNestingRegions,
    FlextInfraUtilitiesSemanticCutoverNestingOwner,
    FlextInfraUtilitiesSemanticCutoverEdits,
    FlextInfraUtilitiesSemanticCutoverClassScope,
):
    """Plan class nesting from semantic module ownership instead of record lists."""

    @staticmethod
    def _inheritance_bound_to_owner(
        classes: Mapping[str, ast.ClassDef],
        owner_name: str,
    ) -> frozenset[str]:
        """Return top-level classes an owner cannot contain.

        Nesting is a definition-time move, so it fails in both directions of an
        inheritance edge. A class that inherits from the owner cannot live in
        the owner's body, because a class body cannot reference the class being
        defined around it. An owner that inherits from the class cannot contain
        it either, because the owner's base list is evaluated before its body
        exists. Either move produces a NameError at import, so both are excluded
        from the plan and stay at module level.

        Returns:
            Top-level classes an owner cannot contain.

        """

        def ancestors(name: str) -> frozenset[str]:
            found: set[str] = set()
            pending = [name]
            while pending:
                for base in classes[pending.pop()].bases:
                    current: ast.expr = base
                    while isinstance(current, ast.Attribute):
                        current = current.value
                    if (
                        isinstance(current, ast.Name)
                        and current.id in classes
                        and current.id not in found
                    ):
                        found.add(current.id)
                        pending.append(current.id)
            return frozenset(found)

        return ancestors(owner_name) | {
            name for name in classes if owner_name in ancestors(name)
        }

    @classmethod
    def _suite_reference_pins(
        cls,
        tree: ast.Module,
        classes: Mapping[str, ast.ClassDef],
        movable: frozenset[str],
        owner: str,
    ) -> frozenset[str]:
        """Return classes that must stay at module level to keep suite lookups.

        A nested class suite looks names up in the module globals. The owner
        name is not bound until its class statement finishes, so neither the
        bare sibling nor ``Owner.Sibling`` resolves during that suite. A base
        in the class header does see the enclosing scope. An immediate load
        from a class that is moving, or from a class already nested in the
        owner, keeps its target at module level. A class that stays outside
        also keeps the bases it names there: qualifying those bases through
        the owner fails when the owner statement has not run yet.

        Returns:
            The movable classes pinned by an immediate suite reference.

        """
        pinned = cls._pins_from_suite_loads(tree, movable, owner)
        return cls._pins_from_outside_bases(classes, movable, pinned)

    @classmethod
    def _pins_from_suite_loads(
        cls,
        tree: ast.Module,
        movable: frozenset[str],
        owner: str,
    ) -> set[str]:
        """Return classes pinned because a suite loads them immediately.

        Returns:
            The movable classes named by an immediate suite load.

        """
        pinned: set[str] = set()
        for node in ast.walk(tree):
            if not isinstance(node, ast.ClassDef) or node.name == owner:
                continue
            for statement in node.body:
                referenced = set(cls._immediate_suite_loads(statement) & movable)
                referenced.discard(node.name)
                if not referenced:
                    continue
                if node.name in movable:
                    pinned.add(node.name)
                pinned.update(referenced)
        return pinned

    @staticmethod
    def _pins_from_outside_bases(
        classes: Mapping[str, ast.ClassDef],
        movable: frozenset[str],
        pinned: set[str],
    ) -> frozenset[str]:
        """Pin bases of classes that stay at module level.

        Returns:
            ``pinned`` plus every movable base those classes name.

        """
        changed = True
        while changed:
            changed = False
            for name, node in classes.items():
                if name in movable and name not in pinned:
                    continue
                for base in node.bases:
                    current: ast.expr = base
                    while isinstance(current, ast.Attribute):
                        current = current.value
                    if (
                        isinstance(current, ast.Name)
                        and current.id in movable
                        and current.id not in pinned
                    ):
                        pinned.add(current.id)
                        changed = True
        return frozenset(pinned)

    @classmethod
    def _canonical_module_bindings(
        cls,
        project: p.Infra.RopeProject,
        file_path: Path,
        tree: ast.Module,
        policy: p.Infra.NamespaceModulePolicy,
        *,
        singleton: str | None,
    ) -> frozenset[str]:
        """Preserve policy-owned native aliases and Python's export protocol.

        Returns:
            The canonical module binding names to keep at module level.

        Raises:
            ValueError: When a native alias lacks captured source evidence.

        """
        resource = FlextInfraUtilitiesRopeRuntimeTypes.require_file_resource(
            project.get_resource(
                file_path.relative_to(Path(project.root.real_path)).as_posix(),
            ),
            file_path,
        )
        module = FlextInfraUtilitiesRopeCore.resolve_pymodule(project, resource)
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        attributes = module.get_attributes()
        exports = FlextInfraUtilitiesRopeAnalysisExports.public_export_names_source(
            FlextInfraUtilitiesRopeRuntimeTypes.require_source_module(module),
        )
        aliases: set[str] = set()
        for node in tree.body:
            target, value = (
                FlextInfraUtilitiesPrivateImportFacades.assigned_target_value(node)
            )
            if not isinstance(target, ast.Name) or value is None:
                continue
            if target.id == "__all__":
                if not isinstance(value, c.Infra.AST_SEQUENCE_DISPLAY_TYPES) or any(
                    not isinstance(item, ast.Constant)
                    or not isinstance(item.value, str)
                    or item.value not in attributes
                    for item in value.elts
                ):
                    msg = (
                        "unresolved native module export "
                        f"declaration: {module.get_name()}"
                    )
                    raise ValueError(msg)
                aliases.add(target.id)
                continue
            if target.id not in {policy.expected_alias, singleton}:
                continue
            declared = FlextInfraUtilitiesPrivateImportFacades.facade_class_name(value)
            name = attributes.get(declared) if declared is not None else None
            binding = attributes.get(target.id)
            if (
                name is None
                or binding is None
                or not FlextInfraUtilitiesRopeRuntimeTypes.abstract_class(
                    name.get_object()
                )
                or target.id not in exports
                or not cls._canonical_family_matches(policy, declared)
            ):
                msg = (
                    f"unproven canonical module alias: {module.get_name()}.{target.id}"
                )
                raise ValueError(msg)
            native = binding.get_object()
            if native is name.get_object():
                aliases.add(target.id)
                continue
            annotation = (
                runtime.expression_name(
                    module.get_scope(), ast.unparse(node.annotation)
                )
                if isinstance(node, ast.AnnAssign)
                else None
            )
            if (
                runtime.same_name(name, annotation)
                and native.get_type() is name.get_object()
            ):
                aliases.add(target.id)
                continue
            msg = f"invalid native canonical singleton: {module.get_name()}.{target.id}"
            raise ValueError(msg)
        return frozenset(aliases) | cls._lazy_singleton_names(
            tree, policy, singleton if singleton in exports else None
        )

    @classmethod
    def _lazy_singleton_names(
        cls,
        tree: ast.Module,
        policy: p.Infra.NamespaceModulePolicy,
        singleton: str | None,
    ) -> frozenset[str]:
        """Recognize the runtime singleton its module hook resolves on use.

        The module annotates the singleton with its own class, and the PEP 562
        ``__getattr__``, which Python only calls at module level, does nothing
        but return ``fetch_global()`` of that class for that one name.

        Returns:
            The singleton and its hook, or nothing when either is missing.

        """
        hook = "__getattr__"
        classes = {node.name for node in tree.body if isinstance(node, ast.ClassDef)}
        annotated = [
            (node.target.id, node.annotation.id)
            for node in tree.body
            if isinstance(node, ast.AnnAssign)
            and node.value is None
            and isinstance(node.target, ast.Name)
            and node.target.id == singleton
            and isinstance(node.annotation, ast.Name)
            and node.annotation.id in classes
            and cls._canonical_family_matches(policy, node.annotation.id)
        ]
        resolved = [
            cls._hook_resolution(node)
            for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == hook
        ]
        if len(annotated) != 1 or resolved != annotated:
            return frozenset()
        return frozenset({annotated[0][0], hook})

    @staticmethod
    def _hook_resolution(hook: ast.FunctionDef) -> tuple[str, str] | None:
        """Read the one name a module hook resolves and the class it fetches.

        Returns:
            The (singleton, class) pair, or ``None`` when the hook does more.

        """
        body = hook.body[1:] if ast.get_docstring(hook) is not None else hook.body
        match hook.args, body:
            case (
                ast.arguments(
                    posonlyargs=[],
                    args=[ast.arg(arg=parameter)],
                    vararg=None,
                    kwonlyargs=[],
                    kwarg=None,
                    defaults=[],
                ),
                [
                    ast.If(
                        test=ast.Compare(
                            left=ast.Name(id=compared),
                            ops=[ast.Eq()],
                            comparators=[ast.Constant(value=str(singleton))],
                        ),
                        body=[
                            ast.Return(
                                value=ast.Call(
                                    func=ast.Attribute(
                                        value=ast.Name(id=owner), attr="fetch_global"
                                    ),
                                    args=[],
                                    keywords=[],
                                )
                            )
                        ],
                        orelse=[],
                    ),
                    ast.Raise(
                        exc=ast.Call(
                            func=ast.Name(id="AttributeError"),
                            args=[ast.Name(id=missing)],
                            keywords=[],
                        )
                    ),
                ],
            ) if compared == missing == parameter and not hook.decorator_list:
                return singleton, owner
            case _:
                return None

    @staticmethod
    def _module_singleton(
        convention: p.Infra.RopeModuleConvention, codegen: p.Infra.CodegenConfigSpec
    ) -> str | None:
        """Name the process-wide singleton the module publishes.

        Returns:
            The package alias for the root ``api`` module, the declared role for
            a runtime module, or ``None`` for any other module.

        """
        layout = convention.project_layout
        if layout and convention.file_path == layout.package_dir / c.Infra.API_PY:
            return layout.package_alias
        return FlextInfraUtilitiesCodegenNamespace.runtime_singleton_export(
            convention.file_path.name,
            project_name=layout.project_name if layout else "",
            codegen=codegen,
        )

    @staticmethod
    def _canonical_family_matches(
        policy: p.Infra.NamespaceModulePolicy, declared: str | None
    ) -> bool:
        return policy.expected_family is None or declared == policy.expected_family

    @staticmethod
    def _is_pytest_module(
        project: p.Infra.RopeProject,
        file_path: Path,
        tree: ast.Module,
        patterns: tuple[t.StrTuple, t.StrTuple, t.StrTuple],
    ) -> bool:
        """Use native collection, hook names or real pytest decorator identity.

        Returns:
            Whether pytest reads the module's own bindings.

        """
        if file_path.name == "conftest.py" or any(
            fnmatch(file_path.name, pattern) for pattern in patterns[0]
        ):
            return True
        if any(
            isinstance(node, c.Infra.AST_FUNCTION_TYPES)
            and node.name.startswith("pytest_")
            for node in tree.body
        ):
            # Pytest finds an undecorated plugin hook by its module-level name.
            return True
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        module = FlextInfraUtilitiesRopeCore.resolve_pymodule(
            project,
            project.get_file(
                file_path.relative_to(Path(project.root.real_path)).as_posix(),
            ),
        )
        for node in ast.walk(tree):
            if not isinstance(node, c.Infra.AST_FUNCTION_TYPES):
                continue
            for decorator in node.decorator_list:
                expression = (
                    decorator.func if isinstance(decorator, ast.Call) else decorator
                )
                scope = runtime.scope_at(
                    module, runtime.source_offset(module.source_code, decorator)
                )
                actual = runtime.expression_name(scope, ast.unparse(expression))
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

    @classmethod
    def _main_guard_body(cls, tree: ast.Module, statement: ast.stmt) -> ast.stmt | None:
        if not isinstance(statement, ast.If) or statement.orelse:
            return None
        test = statement.test
        if not (
            isinstance(test, ast.Compare)
            and len(test.ops) == len(test.comparators) == 1
            and isinstance(test.ops[0], ast.Eq)
        ):
            return None
        left, right = test.left, test.comparators[0]
        if not (
            isinstance(left, ast.Name)
            and left.id == "__name__"
            and isinstance(right, ast.Constant)
            and right.value == "__main__"
        ) or any("__name__" in cls._scope_bindings(node) for node in tree.body):
            return None
        if len(statement.body) != 1:
            return None
        body = statement.body[0]
        if any(
            isinstance(
                node,
                ast.NamedExpr | ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef,
            )
            for node in ast.walk(body)
        ):
            return None
        return body

    @classmethod
    def _canonical_main_guard(
        cls,
        project: p.Infra.RopeProject,
        file_path: Path,
        tree: ast.Module,
        statement: ast.stmt,
    ) -> bool:
        """Keep the standard executable guard, never conditional declarations.

        Returns:
            Whether the statement is a canonical ``__main__`` guard.

        """
        body = cls._main_guard_body(tree, statement)
        if body is None:
            return False
        call = (
            body.value
            if isinstance(body, ast.Expr)
            else body.exc
            if isinstance(body, ast.Raise)
            else None
        )
        if not isinstance(call, ast.Call):
            return False
        resource = project.get_resource(
            file_path.relative_to(Path(project.root.real_path)).as_posix()
        )
        module = FlextInfraUtilitiesRopeCore.resolve_pymodule(project, resource)
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        if isinstance(body, ast.Raise):
            actual = runtime.expression_name(module.get_scope(), ast.unparse(call.func))
            builtin = FlextInfraUtilitiesRopeRuntimeTypes.require_semantic_module(
                project.get_module("builtins")
            )
            if (
                not runtime.same_name(builtin.get_attribute("SystemExit"), actual)
                or len(call.args) != 1
                or call.keywords
            ):
                return False
            call = call.args[0]
        elif cls._facade_exit(project, module.get_scope(), call):
            call = call.args[0]
        if not isinstance(call, ast.Call):
            return False
        return cls._guard_target(project, module, ast.unparse(call.func))

    @classmethod
    def _guard_target(
        cls,
        project: p.Infra.RopeProject,
        module: p.Infra.RopeParsedModule,
        expression: str,
    ) -> bool:
        """Admit a guard that runs a local function or the promoted entrypoint.

        Returns:
            Whether the called expression is one of the two.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        entrypoint = FlextInfraUtilitiesPromotedWorkspace.promoted_main
        root, _, member = expression.partition(".")
        match runtime.expression_name(module.get_scope(), root):
            case p.Infra.RopeImportedName(imported_name="u") as letter if (
                letter.imported_module.module_name
                == entrypoint.__module__.partition(".")[0]
            ):
                # The engine's own facade letter names its members by itself.
                return member == f"Infra.{entrypoint.__name__}"
            case _:
                pass
        target = runtime.expression_name(module.get_scope(), expression)
        if target is None:
            return False
        holder, line = target.get_definition_location()
        return (
            FlextInfraUtilitiesRopeRuntimeTypes.py_function(target.get_object())
            if holder is module
            else cls._promoted_entrypoint(project, holder, line)
        )

    @staticmethod
    def _facade_exit(
        project: p.Infra.RopeProject, scope: p.Infra.RopeScope, call: ast.Call
    ) -> bool:
        """Recognize ``cli.exit(<status>)``, the CLI facade's exit wrapper.

        Returns:
            Whether the call hands one status to the imported CLI singleton.

        """
        match call:
            case ast.Call(
                func=ast.Attribute(value=ast.Name(id=root), attr="exit"),
                args=[_],
                keywords=[],
            ) if project.find_module("flext_cli") is not None:
                runtime = FlextInfraUtilitiesRopeRuntimeModules
                facade = FlextInfraUtilitiesRopeRuntimeTypes.require_semantic_module(
                    project.get_module("flext_cli")
                ).get_attribute("cli")
                return runtime.same_name(facade, runtime.expression_name(scope, root))
            case _:
                return False

    @staticmethod
    def _promoted_entrypoint(
        project: p.Infra.RopeProject,
        holder: p.Infra.RopeParsedModule | None,
        line: int | None,
    ) -> bool:
        """Admit the guard that runs the promoted command entrypoint.

        Returns:
            Whether the guard target is defined where the canonical promoted
            entrypoint is defined.

        """
        entrypoint = FlextInfraUtilitiesPromotedWorkspace.promoted_main
        owner = project.find_module(entrypoint.__module__)
        if owner is None:
            return False
        owner_class, member = entrypoint.__qualname__.split(".")
        canonical = (
            project
            .get_pymodule(owner)
            .get_attribute(owner_class)
            .get_object()
            .get_attribute(member)
        )
        resource = None if holder is None else holder.get_resource()
        return resource is not None and (owner.real_path, line) == (
            resource.real_path,
            canonical.get_definition_location()[1],
        )

    @staticmethod
    def _module_declaration_entities(
        project: p.Infra.RopeProject,
        file_path: Path,
        classes: Mapping[str, ast.ClassDef],
    ) -> frozenset[str]:
        """Use declaration-relocation's native payload/protocol role identities.

        Returns:
            The module's declared payload and protocol entity names.

        """
        payloads = FlextInfraUtilitiesDeclarationPayload
        module = FlextInfraUtilitiesRopeCore.resolve_pymodule(
            project,
            project.get_resource(
                file_path.relative_to(Path(project.root.real_path)).as_posix()
            ),
        )
        entities: set[str] = set()
        for name in classes:
            target = module.get_attribute(name).get_object()
            ancestry = payloads.class_ancestry(target)
            if any(
                (base_module := base.get_module()) is not None
                and base_module.get_name().partition(".")[0] == "pydantic"
                for base in ancestry
            ):
                model = payloads.identity_name(project, c.Infra.PYDANTIC_MODEL_IDENTITY)
                if model.get_object() in ancestry:
                    entities.add(name)
            if (
                payloads.protocol_declaration(
                    project,
                    file_path,
                    f"{module.get_name()}.{name}",
                )
                is not None
            ):
                entities.add(name)
        return frozenset(entities)

    @classmethod
    def _canonical_metadata_rebind(
        cls,
        project: p.Infra.RopeProject,
        file_path: Path,
        tree: ast.Module,
        node: ast.stmt,
    ) -> bool:
        """Admit Python class provenance metadata only on its native local owner.

        Returns:
            Whether the statement is a canonical provenance rebind.

        """
        target, value = FlextInfraUtilitiesPrivateImportFacades.assigned_target_value(
            node
        )
        if not isinstance(target, ast.Attribute) or target.attr != "__module__":
            return False
        if not (
            (isinstance(value, ast.Constant) and isinstance(value.value, str))
            or (
                isinstance(value, ast.Name)
                and value.id == "__name__"
                and not any(
                    "__name__" in cls._scope_bindings(item) for item in tree.body
                )
            )
        ):
            return False
        module = FlextInfraUtilitiesRopeCore.resolve_pymodule(
            project,
            project.get_resource(
                file_path.relative_to(Path(project.root.real_path)).as_posix()
            ),
        )
        binding = FlextInfraUtilitiesRopeRuntimeModules.expression_name(
            module.get_scope(),
            ast.unparse(target.value),
        )
        return binding is not None and (
            FlextInfraUtilitiesRopeRuntimeTypes.py_class(binding.get_object())
            and binding.get_object().get_module() is module
        )

    @classmethod
    def _class_nesting_definitions(
        cls,
        convention: p.Infra.RopeModuleConvention,
        source: str,
        *,
        project: p.Infra.RopeProject,
        pytest_patterns: tuple[t.StrTuple, t.StrTuple, t.StrTuple],
        codegen: p.Infra.CodegenConfigSpec,
    ) -> p.Result[Mapping[str, str]]:
        """Map each loose top-level class to the owner Rope's module policy elects.

        Args:
            convention: The Rope module convention for the source file.
            source: The raw source code of the module.
            project: The Rope project instance.
            pytest_patterns: Patterns for identifying pytest-related modules and
              functions.
            codegen: The code generation configuration.

        Returns:
            The resulting ``p.Result[Mapping[str, str]]``.

        Raises:
            ValueError: If the class nesting candidate differs from the native source
              view.

        """
        planned = r[Mapping[str, str]]
        file_path = convention.file_path
        if file_path.name == c.Infra.INIT_PY:
            return planned.ok({})
        tree = ast.parse(source, filename=str(file_path))
        classes = {
            node.name: node for node in tree.body if isinstance(node, ast.ClassDef)
        }
        test_module = any(
            fnmatch(file_path.name, pattern) for pattern in pytest_patterns[0]
        )
        members = cls._nesting_module_members(
            project, file_path, tree, convention, codegen
        )
        if members.failure:
            return planned.from_failure(members)
        loose = members.value
        composition = (test_module or file_path.name == "conftest.py") and (
            len(classes) != 1
            or any(
                isinstance(node, c.Infra.AST_FUNCTION_TYPES)
                and cls._pytest_name_matches(node.name, pytest_patterns[2])
                for node in tree.body
            )
        )
        if len(classes) <= 1 and not loose and not composition:
            if (
                len(classes) == 1
                and cls._module_family(project, file_path) == c.Infra.FacadeFamily.M
                and file_data_to_unicode(project.source_text(file_path))[0]
                != file_data_to_unicode(source)[0]
            ):
                message = (
                    "class nesting candidate differs from the native source view: "
                    f"{file_path}"
                )
                raise ValueError(message)
            return planned.ok(
                cls._singleton_model_namespace(project, file_path, classes)
            )
        owned = (
            cls._test_module_owner(
                convention,
                file_path,
                classes,
                (pytest_patterns[1], pytest_patterns[2]),
                collection=(test_module, composition),
            )
            if test_module or file_path.name == "conftest.py"
            else cls._module_owner(
                convention, file_path, classes, cls._declared_names(tree)
            )
        )
        if owned.failure:
            return planned.from_failure(owned)
        declaration_error = cls._nesting_declaration_error(
            project, file_path, (tree, loose), convention, owned.value
        )
        if declaration_error is not None:
            return planned.fail(declaration_error)
        return cls._nesting_owned_definitions(
            convention,
            (tree, classes, loose),
            owned.value,
            collection=(test_module, pytest_patterns[2]),
        )

    @classmethod
    def _nesting_owned_definitions(
        cls,
        convention: p.Infra.RopeModuleConvention,
        members: tuple[ast.Module, Mapping[str, ast.ClassDef], t.StrTuple],
        owner: str,
        *,
        collection: tuple[bool, Sequence[str]],
    ) -> p.Result[Mapping[str, str]]:
        tree, classes, loose = members
        if collection[0] and cls._suite_lifecycle_risk(
            tree, classes.get(owner), collection[1]
        ):
            planned = r[Mapping[str, str]]
            return planned.fail(
                f"class-nesting cannot add free tests to "
                f"{convention.module_name}.{owner}: existing suite "
                "registration or lifecycle would change",
            )
        return cls._nesting_members_under_owner(tree, classes, loose, owner, convention)

    @classmethod
    def _nesting_module_members(
        cls,
        project: p.Infra.RopeProject,
        file_path: Path,
        tree: ast.Module,
        convention: p.Infra.RopeModuleConvention,
        codegen: p.Infra.CodegenConfigSpec,
    ) -> p.Result[t.StrTuple]:
        planned = r[t.StrTuple]
        canonical = cls._canonical_module_bindings(
            project,
            file_path,
            tree,
            convention.module_policy,
            singleton=cls._module_singleton(convention, codegen),
        )
        # Collect syntax before admitting canonical native bindings.
        relocated = cls._family_relocated_names(project, tree, file_path)
        loose = tuple(
            name
            for name in cls._loose_members(tree, values=True, strict=True)
            if name not in canonical and name not in relocated
        )
        unsupported = tuple(
            f"{type(node).__name__}@{node.lineno}"
            for node in tree.body
            if not isinstance(
                node,
                ast.Import
                | ast.ImportFrom
                | ast.ClassDef
                | ast.FunctionDef
                | ast.AsyncFunctionDef
                | ast.Assign
                | ast.AnnAssign
                | ast.TypeAlias,
            )
            and not (
                isinstance(node, ast.Expr)
                and isinstance(node.value, ast.Constant)
                and isinstance(node.value.value, str)
            )
            and not cls._type_checking_import_block(node, tree)
            and not cls._canonical_main_guard(project, file_path, tree, node)
        )
        if unsupported:
            return planned.fail(
                f"owned module {convention.module_name} has unsupported "
                f"module statements: {', '.join(unsupported)}",
            )
        unowned = tuple(
            f"{type(node).__name__}@{node.lineno}"
            for node in tree.body
            if isinstance(node, c.Infra.AST_ASSIGNMENT_TYPES)
            and cls._loose_value_name(node, strict=True) is None
            and not cls._canonical_metadata_rebind(project, file_path, tree, node)
        )
        if unowned:
            return planned.fail(
                f"owned module {convention.module_name} requires a single "
                f"owned assignment target: {', '.join(unowned)}",
            )
        return planned.ok(loose)

    @classmethod
    def _nesting_declaration_error(
        cls,
        project: p.Infra.RopeProject,
        file_path: Path,
        members: tuple[ast.Module, t.StrTuple],
        convention: p.Infra.RopeModuleConvention,
        owner: str,
    ) -> str | None:
        tree, loose = members
        classes = {
            node.name: node for node in tree.body if isinstance(node, ast.ClassDef)
        }
        entities = cls._module_declaration_entities(project, file_path, classes)
        if entities and owner in entities:
            sites = ", ".join(
                f"{name}@{classes[name].lineno}" for name in sorted(entities)
            )
            return (
                "class-nesting requires canonical declaration relocation "
                f"before electing a namespace in {convention.module_name} "
                f"({file_path}): {sites}; data/protocol entities "
                "cannot own utility behavior"
            )
        family = cls._module_family(project, file_path)
        utility_family = FlextInfraUtilitiesCodegenNamespace.facade_family_of_file(
            c.Infra.UTILITIES_PY
        )
        # Constants, typings and models functions are relocated to `u` by
        # ban-behavior-in-declaration-layer (rule ``family-declaration``); the
        # protocols family has no such relocation, so its functions still stop
        # the nesting here.
        if (
            family is not None
            and family
            == FlextInfraUtilitiesCodegenNamespace.facade_family_of_file(
                c.Infra.PROTOCOLS_PY
            )
            and family != utility_family
            and any(
                isinstance(node, c.Infra.AST_FUNCTION_TYPES) and node.name in loose
                for node in tree.body
            )
        ):
            return (
                f"class-nesting requires utility-owner relocation for behavior in "
                f"declaration family {convention.module_name}"
            )
        return None

    @classmethod
    def _suite_lifecycle_risk(
        cls,
        tree: ast.Module,
        suite: ast.ClassDef | None,
        function_patterns: Sequence[str],
    ) -> bool:
        if suite is None or not any(
            isinstance(node, c.Infra.AST_FUNCTION_TYPES)
            and cls._pytest_name_matches(node.name, function_patterns)
            for node in tree.body
        ):
            return False
        registered_decorators = {"fixture", "hookimpl"} | {
            alias.asname or alias.name
            for node in tree.body
            if isinstance(node, ast.ImportFrom) and node.module == "pytest"
            for alias in node.names
            if alias.name in {"fixture", "hookimpl"}
        }
        return bool(
            suite.bases
            or suite.keywords
            or suite.decorator_list
            or any(
                any(
                    name in {"__test__", "pytestmark"}
                    for name in cls._scope_bindings(node)
                )
                or (
                    isinstance(node, c.Infra.AST_FUNCTION_TYPES)
                    and (
                        node.name
                        in {
                            "__init__",
                            "__new__",
                            "setup_class",
                            "teardown_class",
                            "setup_method",
                            "teardown_method",
                        }
                        or any(
                            cls._tail_name(
                                decorator.func
                                if isinstance(decorator, ast.Call)
                                else decorator
                            )
                            in registered_decorators
                            for decorator in node.decorator_list
                        )
                    )
                )
                for node in suite.body
            )
        )

    @classmethod
    def _nesting_members_under_owner(
        cls,
        tree: ast.Module,
        classes: Mapping[str, ast.ClassDef],
        loose: t.StrTuple,
        owner: str,
        convention: p.Infra.RopeModuleConvention,
    ) -> p.Result[Mapping[str, str]]:
        planned = r[Mapping[str, str]]
        if owner not in classes and any(
            owner in cls._scope_bindings(node) for node in tree.body
        ):
            return planned.fail(
                f"class-nesting owner {owner} collides with a module binding in "
                f"{convention.module_name}",
            )
        movable = cls._movable_members(
            tree,
            loose,
            owner=owner,
            module_name=convention.module_name,
            strict=True,
        )
        if movable.failure:
            return planned.from_failure(movable)
        bound: frozenset[str] = (
            cls._inheritance_bound_to_owner(classes, owner)
            if owner in classes
            else frozenset()
        )
        definitions = {
            name: owner for name in classes if name != owner and name not in bound
        }
        definitions.update((name, owner) for name in movable.value)
        pinned = cls._suite_reference_pins(
            tree,
            classes,
            frozenset(definitions),
            owner,
        )
        # Inheritance edges keep their classes at module level for definition
        # order (a class cannot be based on a class nested in its own body).
        # They are left untouched instead of pinning unrelated loose members.
        blocked = (
            pinned
            | (frozenset(loose) - frozenset(movable.value))
            | (bound if definitions else frozenset())
        )
        if blocked:
            return planned.fail(
                f"class-nesting cannot safely nest {convention.module_name} "
                f"({convention.file_path}) under {owner}: definition-time "
                f"dependencies pin {', '.join(sorted(blocked))}",
            )
        owner_node = classes.get(owner)
        occupied: frozenset[str] = (
            frozenset(
                name for node in owner_node.body for name in cls._scope_bindings(node)
            )
            if owner_node is not None
            else frozenset()
        )
        collisions = occupied & definitions.keys()
        if collisions:
            return planned.fail(
                f"class-nesting owner {owner} already defines "
                f"{', '.join(sorted(collisions))} in {convention.module_name} "
                f"({convention.file_path})",
            )
        return planned.ok({
            name: owner for name, owner in definitions.items() if name not in pinned
        })

    @classmethod
    def _type_checking_import_block(cls, node: ast.stmt, tree: ast.Module) -> bool:
        """Admit only an imported typing.TYPE_CHECKING guard containing imports.

        Returns:
            Whether the statement is a canonical TYPE_CHECKING import block.

        """
        if not isinstance(node, ast.If) or node.orelse or not node.body:
            return False
        if not all(isinstance(item, c.Infra.AST_IMPORT_TYPES) for item in node.body):
            return False
        guarded_name = (
            node.test.id
            if isinstance(node.test, ast.Name)
            else node.test.value.id
            if isinstance(node.test, ast.Attribute)
            and isinstance(node.test.value, ast.Name)
            else None
        )
        if guarded_name is None or any(
            guarded_name in cls._scope_bindings(statement)
            for statement in tree.body
            if statement is not node
            and not isinstance(statement, c.Infra.AST_IMPORT_TYPES)
        ):
            return False
        for statement in tree.body:
            if (
                isinstance(statement, ast.ImportFrom)
                and statement.module == "typing"
                and any(
                    alias.name == "TYPE_CHECKING"
                    and isinstance(node.test, ast.Name)
                    and node.test.id == (alias.asname or alias.name)
                    for alias in statement.names
                )
            ):
                return True
            if isinstance(statement, ast.Import) and any(
                alias.name == "typing"
                and isinstance(node.test, ast.Attribute)
                and node.test.attr == "TYPE_CHECKING"
                and isinstance(node.test.value, ast.Name)
                and node.test.value.id == (alias.asname or alias.name)
                for alias in statement.names
            ):
                return True
        return False

    @classmethod
    def _test_prefix_edits(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
    ) -> tuple[p.Infra.SemanticMigrationEdit, ...]:
        """Rename every local test class through native Rope, including local scopes.

        Returns:
            The native rename edits for every local test class.

        Raises:
            ValueError: When a rename cannot be proven natively.

        """
        working = dict(sources)
        patterns = cls._pytest_collection_patterns(
            Path(workspace.rope_project.root.real_path)
        )
        for path, _source in cls._editable_sources(sources):
            if not path.is_relative_to(Path(workspace.repository_root).resolve()):
                continue
            if path.name == c.Infra.INIT_PY or not (
                path.name == "conftest.py"
                or any(fnmatch(path.name, pattern) for pattern in patterns[0])
            ):
                continue
            prefix = workspace.convention(path).module_policy.project_prefix
            if not prefix.startswith("Tests"):
                prefix = f"Tests{prefix}"
            while True:
                previous_source = working[path]
                tree = ast.parse(previous_source)
                declaration = next(
                    (
                        node
                        for node in ast.walk(tree)
                        if isinstance(node, ast.ClassDef)
                        and not node.name.startswith(prefix)
                    ),
                    None,
                )
                if declaration is None:
                    break
                replacement = prefix + declaration.name.removeprefix(
                    "Tests"
                ).removeprefix("Test").lstrip("_")
                if (
                    any(fnmatch(path.name, pattern) for pattern in patterns[0])
                    and not cls._pytest_name_matches(declaration.name, patterns[1])
                    and cls._pytest_name_matches(replacement, patterns[1])
                    and cls._new_suite_collection_risk(tree, declaration, patterns[2])
                ):
                    # The prefix would make pytest collect a helper: the helper
                    # first owns the non-suite contract pytest honors, then the
                    # next iteration renames it like any other test class.
                    working[path] = cls._declare_non_suite(
                        (
                            workspace.rope_project,
                            workspace.rope_project.get_resource(
                                path.relative_to(
                                    Path(workspace.rope_project.root.real_path)
                                ).as_posix()
                            ),
                        ),
                        previous_source,
                        declaration.lineno,
                    )
                    if working[path] == previous_source:
                        msg = (
                            f"test class prefix rename would newly collect "
                            f"helper {path}:{declaration.name}; its class body "
                            "cannot own the non-suite contract"
                        )
                        raise ValueError(msg)
                    continue
                started = time.monotonic()
                cls._rename_test_class(
                    workspace, working, path, (declaration, replacement)
                )
                u.Cli.info(
                    f"stage=class-nesting step=prefix rename={declaration.name}"
                    f"->{replacement} elapsed={time.monotonic() - started:.3f}s"
                )
                if working[path] == previous_source:
                    msg = f"native test class rename made no progress: {path}"
                    raise ValueError(msg)
        return tuple(
            m.Infra.SemanticMigrationEdit(
                file_path=path,
                original_source=source,
                updated_source=working[path],
                changes=("native Rope test class prefix cutover",),
            )
            for path, source in sources.items()
            if working[path] != source
        )

    @staticmethod
    def _test_class_binding(
        module: p.Infra.RopeParsedModule,
        path: Path,
        declaration: ast.ClassDef,
        replacement: str,
    ) -> p.Infra.RopePyName:
        pending: list[p.Infra.RopeScope] = [module.get_scope()]
        defining: p.Infra.RopeScope | None = None
        while pending:
            scope = pending.pop()
            if (
                scope.get_kind() == "Class"
                and scope.pyobject.get_name() == declaration.name
                and scope.get_start() == declaration.lineno
            ):
                defining = scope.parent
                break
            pending.extend(scope.get_scopes())
        if defining is None:
            msg = (
                "test class has no unique native defining "
                f"scope: {path}:{declaration.name}"
            )
            raise ValueError(msg)
        # get_names lazily fills function locals; get_defined_names does not.
        defined = defining.get_names()
        expected = defined.get(declaration.name)
        if expected is None:
            msg = (
                f"test class has no native defining binding: {path}:{declaration.name}"
            )
            raise ValueError(msg)
        if replacement in defined:
            msg = f"test class prefix rename collides: {path}:{replacement}"
            raise ValueError(msg)
        return expected

    @classmethod
    def _test_content_rewrites(
        cls,
        changes: p.Infra.RopeChangeSet,
        working: Mapping[Path, str],
    ) -> MutableMapping[Path, list[p.Infra.SourceRewrite]]:
        rewrites: MutableMapping[Path, list[p.Infra.SourceRewrite]] = {}
        for change in changes.changes:
            if not isinstance(change, p.Infra.RopeChangeContents):
                msg = "test class rename produced a non-content effect"
                raise TypeError(msg)
            consumer = Path(change.resource.real_path).resolve()
            if consumer not in working:
                msg = f"test class rename escaped source inventory: {consumer}"
                raise ValueError(msg)
            rewrites[consumer] = [
                m.Infra.SourceRewrite(
                    start=begin, end=end, text=change.new_contents[first:last]
                )
                for kind, begin, end, first, last in (
                    cls._refined_opcodes(working[consumer], change.new_contents)
                )
                if kind != "equal"
            ]
        return rewrites

    @staticmethod
    def _refined_opcodes(
        original: str, updated: str
    ) -> list[tuple[str, int, int, int, int]]:
        """Return exact character opcodes refined inside the changed line blocks.

        A character-level diff of whole modules is quadratic on long equal
        runs. Equal lines are identical text, so the line-level opcodes bound
        the only regions that can differ; the exact character opcodes are
        computed inside each changed block and offset back to the module.

        Returns:
            The ordered ``(kind, begin, end, first, last)`` character opcodes.

        """
        original_lines = original.splitlines(keepends=True)
        updated_lines = updated.splitlines(keepends=True)
        original_offsets = [0]
        for line in original_lines:
            original_offsets.append(original_offsets[-1] + len(line))
        updated_offsets = [0]
        for line in updated_lines:
            updated_offsets.append(updated_offsets[-1] + len(line))
        opcodes: list[tuple[str, int, int, int, int]] = []
        for kind, begin, end, first, last in SequenceMatcher(
            a=original_lines, b=updated_lines, autojunk=False
        ).get_opcodes():
            if kind == "equal":
                opcodes.append((
                    kind,
                    original_offsets[begin],
                    original_offsets[end],
                    updated_offsets[first],
                    updated_offsets[last],
                ))
                continue
            block_original = original[original_offsets[begin] : original_offsets[end]]
            block_updated = updated[updated_offsets[first] : updated_offsets[last]]
            opcodes.extend(
                (
                    inner_kind,
                    original_offsets[begin] + inner_begin,
                    original_offsets[begin] + inner_end,
                    updated_offsets[first] + inner_first,
                    updated_offsets[first] + inner_last,
                )
                for inner_kind, inner_begin, inner_end, inner_first, inner_last in (
                    SequenceMatcher(
                        a=block_original, b=block_updated, autojunk=False
                    ).get_opcodes()
                )
            )
        return opcodes

    @classmethod
    def _rename_test_class(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        working: MutableMapping[Path, str],
        path: Path,
        rename: tuple[ast.ClassDef, str],
    ) -> None:
        # The overlay, the rename and its quoted spellings are resolved over the
        # class's own tier plus any file outside it that spells the name: a file
        # without that text can hold no reference the rename would rewrite.
        live_root = Path(workspace.rope_project.root.real_path)
        tier = live_root / path.relative_to(live_root).parts[0]
        scope = {
            item: text
            for item, text in working.items()
            if item.is_relative_to(tier) or rename[0].name in text
        }
        project = FlextInfraUtilitiesRopeRuntimeModules.snapshot_project(
            workspace.rope_project, scope
        )
        try:
            working.update(cls.class_rename_sources(project, path, rename, scope))
        finally:
            project.close()

    @classmethod
    def class_rename_sources(
        cls,
        project: p.Infra.RopeProject,
        path: Path,
        rename: tuple[ast.ClassDef, str],
        scope: Mapping[Path, str],
    ) -> Mapping[Path, str]:
        """Rename one class with its references, quoted types and export literals.

        ``scope`` is the exact inventory the rename may edit.

        Returns:
            The complete inventory after the rename.

        Raises:
            ValueError: If the class has no native identity in ``path``.

        """
        root = Path(project.root.real_path)
        resource = project.get_resource(path.relative_to(root).as_posix())
        module = FlextInfraUtilitiesRopeCore.resolve_pymodule(project, resource)
        declaration, replacement = rename
        expected = cls._test_class_binding(module, path, declaration, replacement)
        offset = FlextInfraUtilitiesRopeCore.find_identifier_offset_in_lines(
            [*StringIO(scope[path], newline="")],
            line=declaration.lineno,
            symbol=declaration.name,
            pyname=expected,
        )
        if offset is None:
            msg = f"test class has no native identifier: {path}:{declaration.name}"
            raise ValueError(msg)
        changes = FlextInfraUtilitiesRopeRuntimeRefactors.rename_changes(
            project,
            resource,
            offset,
            replacement,
            options=m.Infra.RopeRenameOptions(
                resources=tuple(
                    project.get_resource(item.relative_to(root).as_posix())
                    for item in scope
                ),
                in_hierarchy=True,
            ),
        )
        rewrites = cls._test_content_rewrites(changes, scope)
        cls._test_prefix_quote_edits(
            project, scope, (declaration.name, expected, replacement), rewrites
        )
        renamed = dict(scope)
        cls._apply_test_prefix_rewrites(project, renamed, rewrites)
        return renamed

    @classmethod
    def _test_prefix_quote_edits(
        cls,
        project: p.Infra.RopeProject,
        working: Mapping[Path, str],
        rename: tuple[str, p.Infra.RopePyName, str],
        rewrites: MutableMapping[Path, list[p.Infra.SourceRewrite]],
    ) -> None:
        original, expected, replacement = rename

        def quoted_replacement(
            current: p.Infra.RopeScope, expression: str
        ) -> str | None:
            parts = expression.split(".")
            for count in range(1, len(parts) + 1):
                actual = FlextInfraUtilitiesRopeRuntimeModules.expression_name(
                    current, ".".join(parts[:count])
                )
                if parts[
                    count - 1
                ] == original and FlextInfraUtilitiesRopeRuntimeModules.same_name(
                    expected, actual
                ):
                    return ".".join((*parts[: count - 1], replacement, *parts[count:]))
            return None

        root = Path(project.root.real_path)
        for consumer, text in working.items():
            if original not in text:
                # A quoted reference spells the name; absent text has none.
                continue
            candidate = project.get_resource(consumer.relative_to(root).as_posix())
            quotes = cls.quoted_type_edits(
                (project, candidate), text, quoted_replacement
            )
            if quotes:
                # Rope renames the identifiers of a quoted type as well; the
                # complete literal already carries that rename.
                rewrites[consumer] = [
                    *(
                        native
                        for native in rewrites.get(consumer, ())
                        if not any(
                            quote.start <= native.start and native.end <= quote.end
                            for quote in quotes
                        )
                    ),
                    *quotes,
                ]

    @staticmethod
    def _apply_test_prefix_rewrites(
        project: p.Infra.RopeProject,
        working: MutableMapping[Path, str],
        rewrites: Mapping[Path, Sequence[p.Infra.SourceRewrite]],
    ) -> None:
        root = Path(project.root.real_path)
        for consumer, edits in rewrites.items():
            candidate = project.get_resource(consumer.relative_to(root).as_posix())
            working[consumer] = FlextInfraUtilitiesRopeRuntimeRefactors.content_change(
                candidate, working[consumer], edits
            ).new_contents

    @classmethod
    def _declare_non_suite(
        cls,
        native: tuple[p.Infra.RopeProject, p.Infra.RopeResource],
        source: str,
        line: int,
    ) -> str:
        """Give a helper class the class-owned non-suite contract pytest honors.

        A class whose ``__test__`` is ``False`` is never collected, so a test
        tier prefix can rename it without inventing a suite. The contract
        follows the class docstring, which stays first, and enters through
        Rope's change machinery; a single-line class body is left unchanged.
        Rope's class documentation decides the docstring: only a plain text
        literal is one, never a bytes or formatted string.

        Returns:
            The source with ``__test__ = False`` in the declaration's body.

        """
        project, resource = native
        facts = FlextInfraUtilitiesRopeStructure.logical_statements(source)
        header = next(item for item in facts if item.line == line)
        first = next((item for item in facts if item.line > header.end_line), None)
        if first is None or first.indent <= header.indent:
            return source
        module = FlextInfraUtilitiesRopeRuntimeModules.build_string_module(
            project, source, resource=resource
        )
        declaration = module.get_scope().get_inner_scope_for_line(line).pyobject
        documented = (
            isinstance(declaration, p.Infra.RopeNamedObject)
            and declaration.get_doc() is not None
        )
        anchor = first.end_line + 1 if documented else first.line
        lines = source.splitlines(keepends=True)
        offset = sum(len(text) for text in lines[: anchor - 1])
        if anchor > len(lines):
            offset = len(source)
        contract = f"{' ' * first.indent}__test__ = False\n"
        if offset == len(source) and not source.endswith("\n"):
            contract = f"\n{contract}"
        return FlextInfraUtilitiesRopeRuntimeRefactors.content_change(
            resource,
            source,
            (m.Infra.SourceRewrite(start=offset, end=offset, text=contract),),
        ).new_contents

    @classmethod
    def _new_suite_collection_risk(
        cls,
        tree: ast.Module,
        declaration: ast.ClassDef,
        function_patterns: Sequence[str],
    ) -> bool:
        """Do not turn helper constructors, protocols or inherited tests into suites.

        Returns:
            Whether nesting the declaration risks a false collected suite.

        """
        if any(
            isinstance(node, c.Infra.AST_CALLABLE_TYPES)
            and declaration in ast.walk(node)
            for node in ast.walk(tree)
        ):
            return False
        if any(
            isinstance(member, c.Infra.AST_ASSIGNMENT_TYPES)
            and isinstance(member.value, ast.Constant)
            and member.value.value is False
            and any(
                isinstance(target, ast.Name) and target.id == "__test__"
                for target in (
                    member.targets
                    if isinstance(member, ast.Assign)
                    else [member.target]
                )
            )
            for member in declaration.body
        ):
            return False
        return bool(declaration.bases or declaration.decorator_list) or any(
            isinstance(member, c.Infra.AST_FUNCTION_TYPES)
            and (
                member.name in {"__init__", "__new__"}
                or cls._pytest_name_matches(member.name, function_patterns)
            )
            for member in declaration.body
        )

    @staticmethod
    def _report_nesting_step(step: str, edits: int, started: float) -> float:
        """Emit one class-nesting sub-step's elapsed time and edit count.

        Returns:
            The monotonic instant that starts the next sub-step.

        """
        now = time.monotonic()
        u.Cli.info(
            f"stage=class-nesting step={step} state=end "
            f"elapsed={now - started:.3f}s edits={edits}"
        )
        return now

    @classmethod
    def _plan_class_nesting(
        cls,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
        codegen: p.Infra.CodegenConfigSpec,
    ) -> p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Compose helper promotion, family flattening, and orphan nesting.

        Returns:
            The resulting ``p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]``.

        """
        planned = r[tuple[p.Infra.SemanticMigrationEdit, ...]]
        # The planner contract keeps every failure in the Result (see
        # plan_semantic_cutover); helper promotion raises per rejected move.
        # A promotion ValueError IS the rejected move's loud contract (one
        # utilities facade, unshadowed destination, unchanged bindings), so it
        # propagates instead of demoting to a Result the caller would retry.
        clock = time.monotonic()
        promotion = planned.create_from_callable(
            lambda: cls._test_helper_edits(rope_workspace, sources),
        )
        if promotion.failure:
            error = promotion.exception
            if isinstance(error, ValueError):
                raise error
            return promotion
        promoted = promotion.value
        clock = cls._report_nesting_step("promotion", len(promoted), clock)
        proposed = dict(sources)
        merged = {edit.file_path: edit for edit in promoted}
        for edit in promoted:
            proposed[edit.file_path] = edit.updated_source
        consolidated = cls._facade_namespace_edits(rope_workspace, proposed)
        clock = cls._report_nesting_step("consolidation", len(consolidated), clock)
        for edit in consolidated:
            proposed[edit.file_path] = edit.updated_source
        flattened = cls._family_flatten_edits(rope_workspace, proposed)
        clock = cls._report_nesting_step("flatten", len(flattened), clock)
        for edit in flattened:
            proposed[edit.file_path] = edit.updated_source
        prefixed = cls._test_prefix_edits(rope_workspace, proposed)
        clock = cls._report_nesting_step("prefix", len(prefixed), clock)
        for edit in prefixed:
            proposed[edit.file_path] = edit.updated_source
        nested = cls._plan_orphan_nesting(rope_workspace, proposed, codegen)
        if nested.failure:
            return planned.from_failure(nested)
        clock = cls._report_nesting_step("orphan", len(nested.value), clock)
        for edit in (*consolidated, *flattened, *prefixed, *nested.value):
            previous = merged.get(edit.file_path)
            merged[edit.file_path] = m.Infra.SemanticMigrationEdit(
                file_path=edit.file_path,
                original_source=(
                    previous.original_source if previous else edit.original_source
                ),
                updated_source=edit.updated_source,
                changes=(*previous.changes, *edit.changes)
                if previous
                else edit.changes,
            )
            proposed[edit.file_path] = edit.updated_source
        for edit in cls._test_registration_edits(rope_workspace, proposed, codegen):
            previous = merged.get(edit.file_path)
            merged[edit.file_path] = m.Infra.SemanticMigrationEdit(
                file_path=edit.file_path,
                original_source=previous.original_source
                if previous
                else edit.original_source,
                updated_source=edit.updated_source,
                changes=(*previous.changes, *edit.changes)
                if previous
                else edit.changes,
            )
        return planned.ok(tuple(merged[path] for path in sorted(merged)))

    @classmethod
    def _test_registration_edits(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
        codegen: p.Infra.CodegenConfigSpec,
    ) -> tuple[p.Infra.SemanticMigrationEdit, ...]:
        """Publish already class-owned plugins as well as newly nested declarations.

        Returns:
            The registration edits for collected declarations.

        Raises:
            ValueError: When a registration cannot be proven natively.

        """
        edits: list[p.Infra.SemanticMigrationEdit] = []
        project = FlextInfraUtilitiesRopeRuntimeModules.snapshot_project(
            workspace.rope_project, sources
        )
        try:
            root = Path(project.root.real_path)
            pytest_patterns = cls._pytest_collection_patterns(root)
            for path, source in cls._editable_sources(sources):
                if not path.is_relative_to(Path(workspace.repository_root).resolve()):
                    continue
                tree = ast.parse(source)
                if path.name == c.Infra.INIT_PY or not cls._is_pytest_module(
                    project,
                    path,
                    tree,
                    pytest_patterns,
                ):
                    continue
                owners = [node for node in tree.body if isinstance(node, ast.ClassDef)]
                if not owners and not cls._loose_members(
                    tree, values=True, strict=True
                ):
                    continue
                if len(owners) != 1:
                    msg = f"pytest module has no sole root owner: {path}"
                    raise ValueError(msg)
                resource = project.get_resource(path.relative_to(root).as_posix())
                updated = cls._publish_test_bindings(
                    (project, resource),
                    source,
                    owners[0].name,
                    original_bindings=None
                    if path.name == "conftest.py"
                    else frozenset(),
                )
                final_tree = ast.parse(updated)
                convention = workspace.convention(path)
                canonical = cls._canonical_module_bindings(
                    project,
                    path,
                    final_tree,
                    convention.module_policy,
                    singleton=cls._module_singleton(convention, codegen),
                )
                outside = tuple(
                    type(node).__name__
                    for node in final_tree.body
                    if not isinstance(node, c.Infra.AST_IMPORT_OR_CLASS_TYPES)
                    and not cls._type_checking_import_block(node, final_tree)
                    and not cls._canonical_main_guard(project, path, final_tree, node)
                    and not cls._canonical_metadata_rebind(
                        project, path, final_tree, node
                    )
                    and not (
                        isinstance(node, ast.Expr)
                        and isinstance(node.value, ast.Constant)
                        and isinstance(node.value.value, str)
                    )
                    and not (
                        isinstance(node, c.Infra.AST_ASSIGNMENT_TYPES)
                        and cls._loose_value_name(node, strict=True) in canonical
                    )
                )
                if outside:
                    msg = (
                        "pytest module retains unowned declarations: "
                        f"{path}: {', '.join(outside)}"
                    )
                    raise ValueError(msg)
                prefix = workspace.convention(path).module_policy.project_prefix
                if not prefix.startswith("Tests"):
                    prefix = f"Tests{prefix}"
                collected = path.name == "conftest.py" or any(
                    fnmatch(path.name, pattern) for pattern in pytest_patterns[0]
                )
                if collected and any(
                    isinstance(node, ast.ClassDef) and not node.name.startswith(prefix)
                    for node in ast.walk(final_tree)
                ):
                    msg = (
                        "strict test module retains a local class "
                        f"without prefix {prefix}: {path}"
                    )
                    raise ValueError(msg)
                if updated != source:
                    edits.append(
                        m.Infra.SemanticMigrationEdit(
                            file_path=path,
                            original_source=source,
                            updated_source=updated,
                            changes=("published original pytest module registration",),
                        )
                    )
        finally:
            project.close()
        return tuple(edits)

    @classmethod
    def _facade_namespace_edits(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
    ) -> tuple[p.Infra.SemanticMigrationEdit, ...]:
        """Move duplicate facade namespaces to their declared inherited owners.

        The canonical namespace's base identities elect destinations. No symbol
        catalog participates; an occupied declaration owner is never overwritten.

        Returns:
            The resulting ``tuple[p.Infra.SemanticMigrationEdit, ...]``.

        """
        project = FlextInfraUtilitiesRopeRuntimeModules.snapshot_project(
            workspace.rope_project,
            sources,
        )
        cutover = m.Infra.FacadeNamespaceCutover(
            project=project,
            root=Path(project.root.real_path),
            sources=sources,
            working=dict(sources),
        )
        try:
            for path, source in cls._editable_sources(sources):
                if not path.is_relative_to(Path(workspace.repository_root).resolve()):
                    continue
                site = cls._facade_namespace_site(workspace, path, source)
                if site is not None:
                    cls._apply_facade_namespace_site(cutover, site)
            return cls._facade_namespace_result(cutover)
        finally:
            project.close()

    @classmethod
    def _facade_namespace_site(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        path: Path,
        source: str,
    ) -> p.Infra.FacadeNamespaceSite | None:
        """Resolve one source's duplicate facade site, or ``None`` to skip it.

        Returns:
            The resolved site, or ``None`` when the source declares no single
            internal composed namespace facade.

        """
        policy = workspace.convention(path).module_policy
        if not policy.is_internal_namespace or policy.expected_alias is None:
            return None
        tree = ast.parse(source)
        facade = next(
            (
                node
                for node in tree.body
                if isinstance(node, ast.ClassDef)
                and node.name == policy.expected_family
            ),
            None,
        )
        if facade is None:
            return None
        children = [node for node in facade.body if isinstance(node, ast.ClassDef)]
        composed = [node for node in children if node.bases]
        if len(composed) != 1:
            return None
        namespace = composed[0]
        return m.Infra.FacadeNamespaceSite(
            path=path,
            source=source,
            facade=facade,
            namespace=namespace,
            children=tuple(children),
            tree=tree,
        )

    @classmethod
    def _apply_facade_namespace_site(
        cls,
        cutover: p.Infra.FacadeNamespaceCutover,
        site: p.Infra.FacadeNamespaceSite,
    ) -> None:
        """Plan child moves and consumer rewrites for one resolved facade site."""
        rewrites: MutableMapping[Path, list[p.Infra.SourceRewrite]] = {}
        for child in site.children:
            if child is site.namespace or child.bases or child.decorator_list:
                continue
            cls._apply_facade_namespace_child(cutover, site, child, rewrites)
        for consumer, changes in rewrites.items():
            consumer_resource = cutover.project.get_resource(
                consumer.relative_to(cutover.root).as_posix()
            )
            cutover.working[consumer] = (
                FlextInfraUtilitiesRopeRuntimeRefactors.content_change(
                    consumer_resource,
                    cutover.sources[consumer],
                    changes,
                ).new_contents
            )

    @classmethod
    def _apply_facade_namespace_child(
        cls,
        cutover: p.Infra.FacadeNamespaceCutover,
        site: p.Infra.FacadeNamespaceSite,
        child: ast.ClassDef,
        rewrites: MutableMapping[Path, list[p.Infra.SourceRewrite]],
    ) -> None:
        """Move one duplicate child declaration and record its consumer rewrites."""
        resource = cutover.project.get_resource(
            site.path.relative_to(cutover.root).as_posix()
        )
        owner = (
            FlextInfraUtilitiesRopeCore
            .resolve_pymodule(cutover.project, resource)
            .get_attribute(site.facade.name)
            .get_object()
        )
        target = owner.get_attribute(site.namespace.name).get_object()
        destinations = [
            base
            for base in FlextInfraUtilitiesRopeRuntimeTypes.require_class_object(
                target, site.namespace.name
            ).get_superclasses()
            if FlextInfraUtilitiesRopeRuntimeTypes.abstract_class(base)
            and base.get_name() == child.name
        ]
        if len(destinations) != 1:
            return
        destination_path = cls._facade_namespace_destination(
            cutover,
            site,
            child,
            destinations[0],
        )
        binding = owner.get_attribute(child.name)
        for consumer, rewrite in cls._collect_namespace_occurrence_rewrites(
            cutover,
            binding,
            child.name,
            site.namespace.name,
        ):
            rewrites.setdefault(consumer, []).append(rewrite)
        child_source = cls._facade_namespace_child_source(site, child)
        cutover.working[destination_path] = cls._facade_namespace_child_module(
            site.tree,
            child,
            child_source,
        )
        rewrites.setdefault(site.path, []).append(
            cls._facade_namespace_removal(site.source, child)
        )

    @classmethod
    def _facade_namespace_destination(
        cls,
        cutover: p.Infra.FacadeNamespaceCutover,
        site: p.Infra.FacadeNamespaceSite,
        child: ast.ClassDef,
        destination: p.Infra.RopePyObject,
    ) -> Path:
        """Resolve one child's inherited declaration-owner destination.

        Returns:
            The editable path that carries the child's declaration owner.

        Raises:
            ValueError: If the owner has no scope, no module resource, lies
                outside the editable inventory, or is already occupied.

        """
        if not FlextInfraUtilitiesRopeRuntimeTypes.py_class(destination):
            msg = "namespace declaration owner has no source scope"
            raise ValueError(msg)
        module = destination.get_module()
        if (destination_resource := module.get_resource()) is None:
            msg = "namespace declaration owner has no module resource"
            raise ValueError(msg)
        destination_path = Path(destination_resource.real_path).resolve()
        if destination_path not in cutover.sources or destination_path == site.path:
            msg = "namespace declaration owner is outside the editable inventory"
            raise ValueError(msg)
        declaration = next(
            node
            for node in ast.parse(cutover.sources[destination_path]).body
            if isinstance(node, ast.ClassDef) and node.name == child.name
        )
        if declaration.bases or any(
            not isinstance(node, ast.Pass)
            and not (
                isinstance(node, ast.Expr)
                and isinstance(node.value, ast.Constant)
                and isinstance(node.value.value, str)
            )
            for node in declaration.body
        ):
            msg = "namespace declaration owner is already occupied"
            raise ValueError(msg)
        return destination_path

    @staticmethod
    def _facade_namespace_child_source(
        site: p.Infra.FacadeNamespaceSite,
        child: ast.ClassDef,
    ) -> str:
        """Extract one facade child's original declaration text, dedented.

        The child spans are read from the site's parsed tree; the facade body
        is an indented declaration, so the child text is dedented by its own
        column offset to relocate it at module level.

        Returns:
            The child's class definition source text.

        Raises:
            TypeError: If namespace child declaration has no complete source span.

        """
        if child.end_lineno is None:
            msg = "namespace child declaration has no complete source span"
            raise TypeError(msg)
        lines = [*StringIO(site.source, newline="")]
        indent = " " * child.col_offset
        return "".join(
            line.removeprefix(indent)
            for line in lines[child.lineno - 1 : child.end_lineno]
        )

    @staticmethod
    def _facade_namespace_child_module(
        tree: ast.Module,
        child: ast.ClassDef,
        child_source: str,
    ) -> str:
        """Render one relocated child module with the imports it still uses.

        Returns:
            The relocated child's module source text.

        """
        used = {node.id for node in ast.walk(child) if isinstance(node, ast.Name)}
        imports = [
            node
            for node in tree.body
            if isinstance(node, c.Infra.AST_IMPORT_TYPES)
            and any(
                (alias.asname or alias.name.partition(".")[0]) in used
                for alias in node.names
            )
        ]
        return (
            "from __future__ import annotations\n\n"
            + "\n".join(ast.unparse(node) for node in imports)
            + "\n\n"
            + child_source
            + f"\n__all__ = [{child.name!r}]\n"
        )

    @staticmethod
    def _facade_namespace_removal(
        source: str,
        child: ast.ClassDef,
    ) -> p.Infra.SourceRewrite:
        """Compute the byte range removing a relocated child from its facade.

        Returns:
            The deletion rewrite for the child's source span.

        Raises:
            ValueError: If the child has no complete source range.

        """
        if child.end_lineno is None:
            msg = "namespace declaration has no complete source range"
            raise ValueError(msg)
        lines = [*StringIO(source, newline="")]
        start = sum(map(len, lines[: child.lineno - 1]))
        end = sum(map(len, lines[: child.end_lineno]))
        return m.Infra.SourceRewrite(start=start, end=end, text="")

    @classmethod
    def _collect_namespace_occurrence_rewrites(
        cls,
        cutover: p.Infra.FacadeNamespaceCutover,
        binding: p.Infra.RopePyName,
        child_name: str,
        namespace_name: str,
    ) -> tuple[tuple[Path, p.Infra.SourceRewrite], ...]:
        """Collect consumer rewrites for one duplicate namespace declaration.

        Every non-defining occurrence of the duplicate child name across the
        editable sources is rewritten to the canonical namespace name.

        Returns:
            Each consumer path paired with the canonical-name rewrite it needs.

        """
        finder = FlextInfraUtilitiesRopeRuntimeRefactors.create_occurrence_finder(
            cutover.project,
            child_name,
            binding,
            imports=True,
        )
        collected: list[tuple[Path, p.Infra.SourceRewrite]] = []
        for consumer, _consumer_source in cls._editable_sources(cutover.sources):
            consumer_resource = cutover.project.get_resource(
                consumer.relative_to(cutover.root).as_posix()
            )
            for occurrence in finder.find_occurrences(resource=consumer_resource):
                if occurrence.is_defined():
                    continue
                start, end = occurrence.get_word_range()
                collected.append((
                    consumer,
                    m.Infra.SourceRewrite(
                        start=start,
                        end=end,
                        text=namespace_name,
                    ),
                ))
        return tuple(collected)

    @classmethod
    def _facade_namespace_result(
        cls,
        cutover: p.Infra.FacadeNamespaceCutover,
    ) -> tuple[p.Infra.SemanticMigrationEdit, ...]:
        """Assemble the edits for every path whose prospective bytes changed.

        Returns:
            The edits for every source whose prospective bytes changed.

        """
        return tuple(
            m.Infra.SemanticMigrationEdit(
                file_path=path,
                original_source=source,
                updated_source=cutover.working[path],
                changes=(
                    (
                        "consolidated facade namespace through declaration-owner "
                        "inheritance"
                    ),
                ),
            )
            for path, source in cutover.sources.items()
            if cutover.working[path] != source
        )

    @classmethod
    def plan_singleton_model_nesting(
        cls,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
        codegen: p.Infra.CodegenConfigSpec,
        *,
        model_root: Path | None = None,
    ) -> p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Plan only singleton model moves using the bound candidate project.

        Returns:
            Structural and identity consumer edits, without publication.

        """
        return cls._plan_orphan_nesting(
            rope_workspace,
            sources,
            codegen,
            singleton_models=model_root or rope_workspace.repository_root,
        )

    @classmethod
    def _singleton_model_definitions(
        cls,
        project: p.Infra.RopeProject,
        path: Path,
        model_root: Path,
    ) -> Mapping[str, str]:
        """Select native singleton declarations without unrelated nesting policy.

        Returns:
            The existing model detector's selected nesting mapping.

        """
        if (
            not path.is_relative_to(model_root)
            or cls._module_family(project, path) != c.Infra.FacadeFamily.M
        ):
            return {}
        module = FlextInfraUtilitiesRopeCore.resolve_pymodule(
            project,
            project.get_resource(
                path.relative_to(Path(project.root.real_path)).as_posix()
            ),
        )
        tree = module.get_ast()
        return cls._singleton_model_namespace(
            project,
            path,
            {node.name: node for node in tree.body if isinstance(node, ast.ClassDef)},
        )

    @classmethod
    def _orphan_nesting_context(
        cls,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
        singleton_models: Path | None,
    ) -> tuple[
        p.Infra.RopeProject, tuple[t.StrTuple, t.StrTuple, t.StrTuple], ExitStack
    ]:
        """Prepare the existing project lifetime and native collection policy.

        Returns:
            The candidate project, collection patterns and owned cleanup scope.

        """
        pytest_patterns = (
            ((), (), ())
            if singleton_models is not None
            else cls._pytest_collection_patterns(
                Path(rope_workspace.rope_project.root.real_path),
            )
        )
        project = (
            rope_workspace.rope_project
            if singleton_models is not None
            else FlextInfraUtilitiesRopeRuntimeModules.snapshot_project(
                rope_workspace.rope_project,
                sources,
            )
        )
        lifetime = ExitStack()
        if singleton_models is None:
            lifetime.callback(project.close)
        return project, pytest_patterns, lifetime

    @classmethod
    def _model_namespace_edits(
        cls,
        project: p.Infra.RopeProject,
        sources: Mapping[Path, str],
        model_root: Path,
    ) -> tuple[p.Infra.SemanticMigrationEdit, ...]:
        """Normalize one native pure model namespace before entity nesting.

        Returns:
            One complete structural/consumer cohort, or no admitted namespace.

        """
        for path, _source in cls._editable_sources(sources):
            if (
                not path.is_relative_to(model_root)
                or cls._module_family(project, path) != c.Infra.FacadeFamily.M
            ):
                continue
            module = FlextInfraUtilitiesRopeCore.resolve_pymodule(
                project,
                project.get_resource(
                    path.relative_to(Path(project.root.real_path)).as_posix()
                ),
            )
            if not FlextInfraUtilitiesRopeRuntimeTypes.source_module(module):
                continue
            rewrites = cls._model_namespace_declaration_plan(project, module, sources)
            if rewrites is None:
                continue
            return tuple(
                m.Infra.SemanticMigrationEdit(
                    file_path=consumer,
                    original_source=sources[consumer],
                    updated_source=(
                        FlextInfraUtilitiesRopeRuntimeRefactors.content_change(
                            project.get_resource(
                                consumer.relative_to(
                                    Path(project.root.real_path)
                                ).as_posix()
                            ),
                            sources[consumer],
                            changes,
                        ).new_contents
                    ),
                    changes=("normalized native fieldless model namespace",),
                )
                for consumer, changes in rewrites.items()
            )
        return ()

    @classmethod
    def _model_namespace_declaration_plan(
        cls,
        project: p.Infra.RopeProject,
        module: p.Infra.RopeSourceModule,
        sources: Mapping[Path, str],
    ) -> MutableMapping[Path, list[p.Infra.SourceRewrite]] | None:
        """Bind namespace structure and its complete native consumer cohort.

        Returns:
            Authenticated source-region edits, or refusal to change an entity.

        Raises:
            ValueError: The source declaration has no native parent scope/resource.

        """
        candidate = cls._model_namespace_candidate(project, module)
        if candidate is None:
            return None
        owner, names = candidate
        parent = owner.get_scope().parent
        resource = module.get_resource()
        if parent is None or resource is None:
            message = "model namespace has no native parent scope/resource"
            raise ValueError(message)
        wrapped = parent.get_kind() == "Class"
        flatten = m.Infra.FamilyWrapperFlatten(
            project=project,
            owner_name=parent.pyobject.get_name() if wrapped else owner.get_name(),
            wrapper_name=owner.get_name(),
            wrapper=parent.get_defined_names()[owner.get_name()],
            names={name: name for name in names},
        )
        rewrites = cls._model_namespace_consumers(
            project, sources, flatten, wrapped=wrapped
        )
        if rewrites is not None:
            path = Path(resource.real_path)
            rewrites.setdefault(path, []).extend(
                cls._model_namespace_structure(sources[path], owner, wrapped=wrapped)
            )
        return rewrites

    @classmethod
    def _model_namespace_inherited_entity_use(
        cls,
        sources: Mapping[Path, str],
        flatten: p.Infra.FamilyWrapperFlatten,
    ) -> bool:
        """Census inherited facade receivers as well as the declaring holder.

        Returns:
            Whether any native subclass is consumed as an entity or type.

        Raises:
            ValueError: A native subclass has no declaring parent scope.

        """
        project = flatten.project
        target = flatten.wrapper.get_object()
        for path in sources:
            module = FlextInfraUtilitiesRopeCore.resolve_pymodule(
                project,
                project.get_resource(
                    path.relative_to(Path(project.root.real_path)).as_posix()
                ),
            )
            pending = list(module.get_scope().get_scopes())
            while pending:
                scope = pending.pop()
                pending.extend(scope.get_scopes())
                owner = scope.pyobject
                if not FlextInfraUtilitiesRopeRuntimeTypes.py_class(owner) or (
                    owner is target
                    or target
                    not in FlextInfraUtilitiesDeclarationPayload.class_ancestry(owner)
                ):
                    continue
                parent = scope.parent
                if parent is None:
                    message = "model namespace subclass has no native parent scope"
                    raise ValueError(message)
                inherited = m.Infra.FamilyWrapperFlatten(
                    project=project,
                    owner_name=owner.get_name(),
                    wrapper_name=owner.get_name(),
                    wrapper=parent.get_defined_names()[owner.get_name()],
                    names=flatten.names,
                )
                blocked, _ = cls._aggregate_consumer_rewrites(
                    project, sources, inherited
                )
                if blocked:
                    return True
        return False

    @classmethod
    def _model_namespace_consumers(
        cls,
        project: p.Infra.RopeProject,
        sources: Mapping[Path, str],
        flatten: p.Infra.FamilyWrapperFlatten,
        *,
        wrapped: bool,
    ) -> MutableMapping[Path, list[p.Infra.SourceRewrite]] | None:
        """Reuse the native wrapper entity-use and quoted-type census.

        Returns:
            Complete promoted-member rewrites, or refusal on entity consumption.

        """
        blocked, rewrites = cls._aggregate_consumer_rewrites(project, sources, flatten)
        if (
            blocked
            or cls._model_namespace_inherited_entity_use(sources, flatten)
            or (
                wrapped
                and cls._has_uncovered_wrapper_member(
                    project, sources, flatten, rewrites
                )
            )
        ):
            return None
        return rewrites if wrapped else {}

    @classmethod
    def _orphan_nesting_definitions(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        item: tuple[Path, str],
        native: tuple[p.Infra.RopeProject, Path | None],
        policy: tuple[
            tuple[t.StrTuple, t.StrTuple, t.StrTuple], p.Infra.CodegenConfigSpec
        ],
    ) -> p.Result[Mapping[str, str]]:
        """Select namespace-normalized native declarations under the same policy.

        Returns:
            Singleton or ordinary nesting destinations, with original failures.

        """
        try:
            return (
                r[Mapping[str, str]].ok(
                    cls._singleton_model_definitions(native[0], item[0], native[1])
                )
                if native[1] is not None
                else cls._class_nesting_definitions(
                    workspace.convention(item[0]),
                    item[1],
                    project=native[0],
                    pytest_patterns=policy[0],
                    codegen=policy[1],
                )
            )
        except Exception:
            traceback.print_exc()
            raise

    @classmethod
    def _orphan_nesting_destinations(
        cls,
        project: p.Infra.RopeProject,
        modules: Mapping[Path, p.Infra.RopeModuleIndexEntry],
        owned: Sequence[tuple[Path, str]],
        planned: p.Result[Sequence[Mapping[str, str]]],
    ) -> tuple[Mapping[Path, Mapping[str, str]], Mapping[Path, str]]:
        """Resolve nested-owner declarations and module names for owned sources.

        Returns:
            Destinations per file and the native module name per owned path.

        """
        definitions_by_file = {
            path: cls._nesting_declaration_destinations(
                FlextInfraUtilitiesRopeCore.resolve_pymodule(
                    project,
                    FlextInfraUtilitiesRopeRuntimeTypes.require_file_resource(
                        project.get_resource(
                            path.relative_to(Path(project.root.real_path)).as_posix()
                        ),
                        path,
                    ),
                ),
                definitions,
            )
            for (path, _source), definitions in zip(owned, planned.value, strict=True)
            if definitions
        }
        module_names = {
            path: (modules[path].module_name if path in modules else "")
            or FlextInfraUtilitiesRopeCore.resolve_pymodule(
                project,
                project.get_resource(
                    modules[path].resource_path
                    if path in modules
                    else path.relative_to(Path(project.root.real_path)).as_posix()
                ),
            ).get_name()
            for path, _source in owned
        }
        return definitions_by_file, module_names

    @classmethod
    def _orphan_nesting_bindings(
        cls,
        definitions_by_file: Mapping[Path, Mapping[str, str]],
        module_names: Mapping[Path, str],
    ) -> p.Result[Mapping[str, Mapping[str, str]]]:
        """Group nested-owner declarations per native module name.

        Returns:
            Owner bindings per module, or a failure naming the ambiguity.

        """
        result = r[Mapping[str, Mapping[str, str]]]
        bindings_by_module: MutableMapping[str, MutableMapping[str, str]] = {}
        for path, definitions in definitions_by_file.items():
            module_name = module_names[path]
            bindings = bindings_by_module.setdefault(module_name, {})
            for name, owner in definitions.items():
                if bindings.setdefault(name, owner) != owner:
                    return result.fail(
                        f"ambiguous class-nesting owner for {module_name}.{name}: "
                        f"{bindings[name]}, {owner}",
                    )
        return result.ok(bindings_by_module)

    @classmethod
    def plan_loose_utility_nesting(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
    ) -> p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Nest loose functions of every utilities module into its family class.

        Returns:
            Complete edits for utility declarations and their consumers.

        """
        result_type = r[tuple[p.Infra.SemanticMigrationEdit, ...]]
        editable = cls._editable_sources(sources)
        root = Path(workspace.repository_root).resolve()
        project = FlextInfraUtilitiesRopeRuntimeModules.snapshot_project(
            workspace.rope_project, sources
        )
        try:
            definitions_by_file: dict[Path, dict[str, str]] = {}
            for path, _source in editable:
                if not path.is_relative_to(root) or path.name == c.Infra.INIT_PY:
                    continue
                if (
                    FlextInfraUtilitiesCodegenNamespace.facade_family_of_source(path)
                    != c.Infra.FacadeFamily.U
                ):
                    continue
                definitions = cls._loose_utility_definitions(workspace, project, path)
                if definitions:
                    definitions_by_file[path] = definitions
            if not definitions_by_file:
                return result_type.ok(())
            module_names = {
                path: FlextInfraUtilitiesRopeCore.resolve_pymodule(
                    project,
                    FlextInfraUtilitiesRopeRuntimeTypes.require_file_resource(
                        project.get_file(
                            path.relative_to(Path(project.root.real_path)).as_posix()
                        ),
                        path,
                    ),
                ).get_name()
                for path in definitions_by_file
            }
            bindings = cls._orphan_nesting_bindings(definitions_by_file, module_names)
            if bindings.failure:
                return result_type.from_failure(bindings)
            names = frozenset(
                name
                for definitions in definitions_by_file.values()
                for name in definitions
            )
            spellings = cls._moved_spellings(project, names, sources)
            providers = {
                module_names[path]: project.get_resource(
                    path.relative_to(Path(project.root.real_path)).as_posix()
                )
                for path in definitions_by_file
            }
            edits: list[p.Infra.SemanticMigrationEdit] = []
            for path, source in editable:
                definitions = definitions_by_file.get(path, {})
                updated = cls._rewrite_class_nesting_source(
                    source,
                    native=(
                        project,
                        project.get_file(
                            path.relative_to(Path(project.root.real_path)).as_posix()
                        ),
                    ),
                    bindings=(bindings.value, providers, spellings),
                    sources=sources,
                    selection=(definitions, False),
                )
                if updated != source:
                    normalized = (
                        FlextInfraUtilitiesProtectedEditLinting.normalize_source(
                            root,
                            path,
                            updated,
                            before_source=source,
                        )
                    )
                    if normalized.failure:
                        return result_type.from_failure(normalized)
                    edits.append(
                        m.Infra.SemanticMigrationEdit(
                            file_path=path,
                            original_source=source,
                            updated_source=normalized.value,
                            changes=("nested loose utility functions",),
                        )
                    )
            return result_type.ok(tuple(edits))
        finally:
            project.close()

    @classmethod
    def plan_utility_member_privacy(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
    ) -> p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Make private utility methods public across every utility family module.

        Returns:
            The complete source edits for renamed utility members and consumers.

        """
        result_type = r[tuple[p.Infra.SemanticMigrationEdit, ...]]
        editable = cls._editable_sources(sources)
        root = Path(workspace.repository_root).resolve()
        working = dict(sources)
        for path, _source in editable:
            if (
                not path.is_relative_to(root)
                or path.name == c.Infra.INIT_PY
                or FlextInfraUtilitiesCodegenNamespace.facade_family_of_source(path)
                != c.Infra.FacadeFamily.U
            ):
                continue
            refused: set[str] = set()
            while True:
                with FlextInfraUtilitiesWorkspaceSnapshot.workspace_planned_source_view(
                    workspace.rope_project, working
                ) as project:
                    member = cls._next_private_utility_member(
                        project, path, refused
                    )
                    if member is None:
                        break
                    name, public_name = member
                    try:
                        cls._rename_utility_member(
                            project, path, name, public_name, working
                        )
                    except ValueError as error:
                        refused.add(name)
                        u.Cli.warning(
                            f"mod: utility member rename refused "
                            f"{path}:{name}: {error}"
                        )
        changed = tuple(
            path for path in sorted(working) if working[path] != sources.get(path)
        )
        for path in changed:
            normalized = FlextInfraUtilitiesProtectedEditLinting.normalize_source(
                root,
                path,
                working[path],
                before_source=sources[path],
            )
            if normalized.failure:
                return result_type.from_failure(normalized)
            working[path] = normalized.value
        return result_type.ok(
            tuple(
                m.Infra.SemanticMigrationEdit(
                    file_path=path,
                    original_source=sources[path],
                    updated_source=working[path],
                    changes=("made utility family members public",),
                )
                for path in changed
                if sources[path] != working[path]
            )
        )

    @classmethod
    def _next_private_utility_member(
        cls,
        project: p.Infra.RopeProject,
        path: Path,
        refused: set[str],
    ) -> tuple[str, str] | None:
        """Return one private method of a utility class and its public name.

        Returns:
            The private and public member names, or ``None``.

        """
        module = FlextInfraUtilitiesRopeCorePyModule.resolve_pymodule(
            project,
            FlextInfraUtilitiesRopeRuntimeModules.file_resource_at(project, path),
        )
        if not FlextInfraUtilitiesRopeRuntimeTypes.source_module(module):
            return None
        for owner in module.get_scope().get_scopes():
            if owner.get_kind() != "Class":
                continue
            for member in owner.get_scopes():
                if member.get_kind() != "Function":
                    continue
                name = member.pyobject.get_name()
                if (
                    not name.startswith("_")
                    or name.startswith("__")
                    or name in refused
                ):
                    continue
                public_name = name.lstrip("_") or name
                if public_name in owner.get_defined_names():
                    refused.add(name)
                    u.Cli.warning(
                        f"mod: utility member rename refused {path}:{name}: "
                        f"private utility member collides with {public_name}"
                    )
                    continue
                return name, public_name
        return None

    @classmethod
    def _rename_utility_member(
        cls,
        project: p.Infra.RopeProject,
        path: Path,
        name: str,
        public_name: str,
        working: MutableMapping[Path, str],
    ) -> None:
        """Rename one utility class method across the candidate inventory.

        Raises:
            ValueError: If the member is absent or the rename does not touch it.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        resource = runtime.file_resource_at(project, path)
        module = FlextInfraUtilitiesRopeCorePyModule.resolve_pymodule(
            project, resource
        )
        scope = next(
            (
                member
                for owner in module.get_scope().get_scopes()
                if owner.get_kind() == "Class"
                for member in owner.get_scopes()
                if member.get_kind() == "Function"
                and member.pyobject.get_name() == name
            ),
            None,
        )
        if scope is None:
            msg = f"utility member is absent before rename: {path}:{name}"
            raise ValueError(msg)
        offset = FlextInfraUtilitiesRopeCorePyModule.find_identifier_offset_in_lines(
            working[path].splitlines(keepends=True),
            line=scope.get_start(),
            symbol=name,
        )
        if offset is None:
            msg = f"utility member has no native identifier: {path}:{name}"
            raise ValueError(msg)
        resources = tuple(
            runtime.file_resource_at(project, item)
            for item in sorted(working)
            if item.suffix == c.Infra.EXT_PYTHON and name in working[item]
        )
        renamed = FlextInfraUtilitiesRopeRuntimeRefactors.rename_changes(
            project,
            resource,
            offset,
            public_name,
            options=m.Infra.RopeRenameOptions(resources=resources),
        )
        changed = False
        for change in renamed.changes:
            if not isinstance(change, p.Infra.RopeChangeContents):
                msg = "utility member rename produced a non-content effect"
                raise TypeError(msg)
            changed_path = Path(change.resource.real_path).resolve()
            if changed_path in working:
                working[changed_path] = change.new_contents
                changed = changed or changed_path == path
        if not changed:
            msg = f"utility member rename made no change: {path}:{name}"
            raise ValueError(msg)

    @classmethod
    def plan_utility_import_restoration(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
    ) -> p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Restore annotation-only imports lost when a helper moved to utilities.

        Returns:
            Complete source edits for repaired utility modules.

        """
        result_type = r[tuple[p.Infra.SemanticMigrationEdit, ...]]
        editable = cls._editable_sources(sources)
        root = Path(workspace.repository_root).resolve()
        working = dict(sources)
        for path, source in editable:
            if (
                not path.is_relative_to(root)
                or path.name == c.Infra.INIT_PY
                or FlextInfraUtilitiesCodegenNamespace.facade_family_of_source(path)
                != c.Infra.FacadeFamily.U
            ):
                continue
            origins = cls._utility_origin_paths(root, path, working)
            if len(origins) != 1:
                continue
            updated = cls._restored_utility_imports(
                workspace, path, origins[0], working
            )
            if updated == source:
                continue
            normalized = FlextInfraUtilitiesProtectedEditLinting.normalize_source(
                root,
                path,
                updated,
                before_source=source,
            )
            if normalized.failure:
                return result_type.from_failure(normalized)
            working[path] = normalized.value
        return result_type.ok(
            tuple(
                m.Infra.SemanticMigrationEdit(
                    file_path=path,
                    original_source=source,
                    updated_source=working[path],
                    changes=("restored moved helper annotation imports",),
                )
                for path, source in editable
                if working[path] != source
            )
        )

    @staticmethod
    def _utility_origin_paths(
        root: Path,
        path: Path,
        sources: Mapping[Path, str],
    ) -> tuple[Path, ...]:
        """Return the candidate authored module(s) that declared a moved helper.

        Returns:
            Exactly one candidate origin, or an empty tuple when ambiguous.

        """
        utility_dir = FlextInfraUtilitiesCodegenNamespace.facade_families()[
            c.Infra.FacadeFamily.U
        ].directory
        relative = path.relative_to(root)
        if len(relative.parts) < 3:
            return ()
        tier = relative.parts[0]
        stem = path.stem
        if tier == "examples" and relative.parts[1] == utility_dir:
            candidate = root / "examples" / f"{stem}.py"
            return (candidate,) if candidate in sources else ()
        if tier == c.Infra.DIR_TESTS and relative.parts[1] == utility_dir:
            tests_root = root / c.Infra.DIR_TESTS
            candidates = tuple(
                item
                for item in sorted(sources)
                if item.is_relative_to(tests_root)
                and utility_dir not in item.relative_to(tests_root).parts
                and item.stem in {stem, f"test_{stem}"}
            )
            return candidates if len(candidates) == 1 else ()
        if tier == c.Infra.DEFAULT_SRC_DIR and len(relative.parts) >= 4:
            package = root / c.Infra.DEFAULT_SRC_DIR / relative.parts[1]
            candidates = tuple(
                item
                for item in sorted(sources)
                if item.is_relative_to(package)
                and item.parent.name != utility_dir
                and item.stem == stem
                and item.parent.name.startswith("_")
            )
            return candidates if len(candidates) == 1 else ()
        return ()

    @classmethod
    def _restored_utility_imports(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        path: Path,
        origin: Path,
        working: Mapping[Path, str],
    ) -> str:
        """Return the target source with required origin imports restored.

        Returns:
            The target source text.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        with FlextInfraUtilitiesWorkspaceSnapshot.workspace_planned_source_view(
            workspace.rope_project, working
        ) as project:
            target_module = FlextInfraUtilitiesRopeCorePyModule.resolve_pymodule(
                project,
                runtime.file_resource_at(project, path),
            )
            origin_module = FlextInfraUtilitiesRopeCorePyModule.resolve_pymodule(
                project,
                runtime.file_resource_at(project, origin),
            )
            target_source = working[path]
            bound = set(target_module.get_scope().get_names()) | set(
                target_module.get_scope().get_defined_names()
            )
            selected: list[p.Infra.RopeImportInfo] = []
            for information in (
                FlextInfraUtilitiesSemanticDeclarationRelocation.native_import_infos(
                    project, origin_module
                )
            ):
                if (
                    isinstance(information, p.Infra.RopeFromImport)
                    and information.module_name == "__future__"
                ):
                    continue
                aliases = tuple(
                    (imported, alias)
                    for imported, alias in information.names_and_aliases
                    if (local := alias or imported.split(".")[0]) not in bound
                    and re.search(
                        rf"(?<![A-Za-z0-9_]){re.escape(local)}(?![A-Za-z0-9_])",
                        target_source,
                    )
                    is not None
                )
                if not aliases:
                    continue
                selected.append(
                    runtime.from_import(
                        information.module_name, information.level, aliases
                    )
                    if isinstance(information, p.Infra.RopeFromImport)
                    else runtime.normal_import(aliases)
                )
            if not selected:
                return target_source
            organized = runtime.module_imports_for_pymodule(
                project, target_module
            )
            for information in selected:
                organized.add_import(information)
            return organized.get_changed_source()

    @classmethod
    def _loose_utility_definitions(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        project: p.Infra.RopeProject,
        path: Path,
    ) -> dict[str, str]:
        """Return the loose utility functions and their elected class owner.

        Returns:
            The function name to owner class mapping.

        """
        module = FlextInfraUtilitiesRopeRuntimeModules.build_string_module(
            project,
            project.source_text(path),
            resource=FlextInfraUtilitiesRopeRuntimeModules.file_resource_at(
                project, path
            ),
        )
        if not FlextInfraUtilitiesRopeRuntimeTypes.source_module(module):
            return {}
        owner = cls._loose_utility_owner(workspace, project, path)
        return {
            scope.pyobject.get_name(): owner
            for scope in module.get_scope().get_scopes()
            if scope.get_kind() == "Function"
            and not cls._helper_is_exempt(project, module, path, scope)
        }

    @classmethod
    def _loose_utility_owner(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        project: p.Infra.RopeProject,
        path: Path,
    ) -> str:
        """Derive the single utilities owner class of one target module.

        Returns:
            The existing matching owner, or the canonical derived name.

        """
        policy = workspace.convention(path).module_policy
        family = FlextInfraUtilitiesCodegenNamespace.facade_families()[
            c.Infra.FacadeFamily.U
        ]
        stem = path.stem.strip("_").removeprefix("test_")
        derived = f"{policy.project_prefix}{family.suffix}{u.derive_class_stem(stem)}"
        module = FlextInfraUtilitiesRopeRuntimeModules.build_string_module(
            project,
            project.source_text(path),
            resource=FlextInfraUtilitiesRopeRuntimeModules.file_resource_at(
                project, path
            ),
        )
        classes = {
            scope.pyobject.get_name()
            for scope in module.get_scope().get_scopes()
            if scope.get_kind() == "Class"
        }
        if policy.expected_family in classes:
            return policy.expected_family
        if derived in classes:
            return derived
        if len(classes) == 1:
            return next(iter(classes))
        return derived

    @classmethod
    def _plan_orphan_nesting(
        cls,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
        codegen: p.Infra.CodegenConfigSpec,
        *,
        singleton_models: Path | None = None,
    ) -> p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Plan all structural nesting and consumer rewrites without effects.

        Returns:
            The resulting ``p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]``.

        """
        planned_edits = r[tuple[p.Infra.SemanticMigrationEdit, ...]]
        modules = {
            entry.file_path.resolve(): entry for entry in rope_workspace.modules()
        }
        editable = cls._editable_sources(sources)
        owned = tuple(
            item
            for item in editable
            if item[0].is_relative_to(Path(rope_workspace.repository_root).resolve())
        )
        project, pytest_patterns, lifetime = cls._orphan_nesting_context(
            rope_workspace, sources, singleton_models
        )
        try:
            namespaces = cls._model_namespace_edits(
                project,
                sources,
                singleton_models or rope_workspace.repository_root,
            )
        except Exception:
            lifetime.close()
            raise
        if namespaces:
            lifetime.close()
            return planned_edits.ok(namespaces)

        def orphan_definitions(
            item: tuple[Path, str],
        ) -> p.Result[Mapping[str, str]]:
            return cls._orphan_nesting_definitions(
                rope_workspace,
                item,
                (project, singleton_models),
                (pytest_patterns, codegen),
            )

        planned = r[Mapping[str, str]].traverse(
            owned,
            orphan_definitions,
            fail_fast=False,
        )
        cls._singleton_model_detection_summary()
        if planned.failure:
            lifetime.close()
            return planned_edits.from_failure(planned)
        definitions_by_file, module_names = cls._orphan_nesting_destinations(
            project, modules, owned, planned
        )
        bindings = cls._orphan_nesting_bindings(definitions_by_file, module_names)
        if bindings.failure:
            lifetime.close()
            return planned_edits.from_failure(bindings)
        bindings_by_module = bindings.value
        spellings = cls._moved_spellings(
            project,
            frozenset(
                name
                for module_bindings in bindings_by_module.values()
                for name in module_bindings
            ),
            sources,
        )
        if not spellings:
            lifetime.close()
            return planned_edits.ok(())
        providers_by_module = {
            module_names[path]: project.get_resource(
                path.relative_to(Path(project.root.real_path)).as_posix()
            )
            for path in definitions_by_file
        }
        try:

            def rewrite(path: Path, source: str) -> t.Infra.TransformResult:
                definitions = definitions_by_file.get(path, {})
                updated = cls._rewrite_class_nesting_source(
                    source,
                    native=(
                        project,
                        project.get_file(
                            path.relative_to(Path(project.root.real_path)).as_posix(),
                        ),
                    ),
                    bindings=(bindings_by_module, providers_by_module, spellings),
                    sources=sources,
                    selection=(
                        definitions,
                        bool(definitions)
                        and singleton_models is None
                        and cls._is_pytest_module(
                            project,
                            path,
                            ast.parse(source),
                            pytest_patterns,
                        ),
                    ),
                )
                if definitions and updated == source:
                    msg = "class-nesting owner produced no structural edit"
                    raise ValueError(msg)
                return updated, tuple(
                    f"nested {name} under {owner}"
                    for name, owner in definitions.items()
                ) or ("rewired nested-class consumer",)

            return cls._semantic_edits(
                tuple((path, source) for path, source in editable),
                rewrite,
            )
        finally:
            lifetime.close()


__all__: list[str] = ["FlextInfraUtilitiesSemanticCutoverNesting"]
