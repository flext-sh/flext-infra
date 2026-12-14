"""Static Python model utilities for ``u.Infra`` over the run's one parse.

The run's source project parses each source exactly once and keeps that
syntax tree in memory, invalidating it only when the resource changes. Every
fact (``__all__``, members, imports, class bases, assigned values) is derived
from that tree once per parse, with the static semantics the facade and
lazy-init planners rely on. Nothing is imported or executed.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
from collections.abc import Hashable, Iterator, Mapping, MutableMapping, Sequence
from pathlib import Path

from flext_infra import c, m, p, t
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeRuntime,
    FlextInfraUtilitiesRopeRuntimeModules,
    FlextInfraUtilitiesRopeSourceBindingCollector,
)


class FlextInfraNativeModelDeclarations:
    """Read facts for structural changes through the already-open native project."""

    def __init__(self, project: p.Infra.RopeProject, module_files: Mapping[str, Path]) -> None:
        self.project = project
        self.module_files = module_files

    def module_tree(self, path: Path, name: str) -> ast.Module:
        """Return the native parse for this effective resource."""
        parsed = self.project.get_pymodule(
            FlextInfraUtilitiesRopeRuntimeModules.file_resource_at(self.project, path)
        )
        tree = parsed.get_ast()
        if not isinstance(tree, ast.Module):
            msg = f"parsed source carries no module syntax tree: {path}"
            raise TypeError(msg)
        return tree

    def _object(self, module: str, name: str) -> p.Infra.RopePyObject:
        path = self.module_files[module]
        resource = FlextInfraUtilitiesRopeRuntimeModules.file_resource_at(self.project, path)
        return self.project.get_pymodule(resource).get_attribute(name).get_object()

    def binding_identity(self, module: str, name: str) -> str:
        """Return the declaring module and name of a native binding."""
        value = self._object(module, name)
        if not isinstance(value, p.Infra.RopeNamedObject):
            msg = f"published binding has no native declaration: {module}.{name}"
            raise TypeError(msg)
        owner = value.get_module()
        if owner is None:
            msg = f"published declaration has no native module: {module}.{name}"
            raise TypeError(msg)
        return f"{owner.get_name()}.{value.get_name()}"

    def class_identity(self, module: str, name: str) -> str:
        """Return the qualified defining identity of a published class."""
        binding = FlextInfraUtilitiesRopeRuntime.qualified_name(
            self.project, name, module_name=module
        )
        source = FlextInfraUtilitiesRopeRuntime.require_class_object(
            binding.get_object(), f"{module}.{name}"
        )
        return FlextInfraUtilitiesRopeRuntime.native_object_identity(source)

    def ancestors(self, module: str, name: str) -> frozenset[str]:
        """Return the transitive native class ancestry."""
        pending = [self._object(module, name)]
        visited: set[int] = set()
        found: set[str] = set()
        while pending:
            value = pending.pop()
            if id(value) in visited:
                continue
            visited.add(id(value))
            if isinstance(value, p.Infra.RopeClassObject):
                for base in value.get_superclasses():
                    if isinstance(base, p.Infra.RopeNamedObject):
                        owner = base.get_module()
                        if owner is not None:
                            found.add(f"{owner.get_name()}.{base.get_name()}")
                    pending.append(base)
        return frozenset(found)

    def module_path(self, module: str) -> tuple[Path, bool] | None:
        """Read the elected native resource and whether it is a package."""
        elected = self.project.find_module(module)
        if elected is None:
            return None
        return Path(elected.real_path), elected.is_folder()


class FlextInfraUtilitiesPythonModel:
    """Parse-once static model queries over one run's source view."""

    @staticmethod
    def python_model_run(
        source_project: p.Infra.RopeProject,
        module_files: Mapping[str, Path],
        *,
        module_facts: MutableMapping[Hashable, p.Infra.PythonModuleFacts] | None = None,
    ) -> p.Infra.PythonModelRun:
        """Open one static model run with empty fact caches.

        Returns:
            The run every query of this model reads and caches through.

        """
        return m.Infra.PythonModelRun(
            root=Path(source_project.root.real_path),
            source_project=source_project,
            declarations=FlextInfraNativeModelDeclarations(source_project, module_files),
            module_files=module_files,
            modules=module_facts if module_facts is not None else {},
            project_notices={},
        )

    @classmethod
    def python_model_module_at(
        cls, run: p.Infra.PythonModelRun, path: Path, name: str
    ) -> p.Infra.PythonModuleFacts:
        """Return the facts of ``path`` under its dotted module name.

        The source project owns the one parse; its invalidation replaces the
        parsed module, so the facts cache never serves a stale tree.

        Returns:
            The module facts.

        Raises:
            TypeError: If the parsed module carries no module syntax tree.

        """
        tree = run.declarations.module_tree(path, name)
        facts = run.modules.get(tree)
        if facts is None:
            facts = cls._python_model_facts(path, name, tree)
            run.modules[tree] = facts
        return facts

    @classmethod
    def _python_model_facts(
        cls, path: Path, name: str, tree: ast.Module
    ) -> p.Infra.PythonModuleFacts:
        """Derive one module's top-level facts from its syntax tree.

        Returns:
            The members, imports, exports, classes and assigned values.

        """
        draft = m.Infra.PythonModuleFactsDraft(
            path=path,
            name=name,
            is_init=path.name == c.Infra.INIT_PY,
            members={},
            imports={},
            classes={},
            class_exports={},
            class_members={},
            class_standin_defects={},
            values={},
        )
        for node, parent in cls._python_model_statements(tree):
            match node:
                case ast.Import():
                    cls._python_model_on_import(draft, node)
                case ast.ImportFrom():
                    cls._python_model_on_import_from(draft, node)
                case ast.ClassDef():
                    cls._python_model_bind(draft, node.name, "class")
                    draft.classes[node.name] = tuple(map(ast.unparse, node.bases))
                    draft.class_exports[node.name] = cls._python_model_class_exports(
                        node
                    )
                    draft.class_members[node.name] = cls._python_model_class_members(
                        node
                    )
                    draft.class_standin_defects[node.name] = (
                        cls._python_model_standin_defects(node)
                    )
                case ast.FunctionDef() | ast.AsyncFunctionDef():
                    cls._python_model_bind(draft, node.name, "function")
                case ast.Assign() | ast.AnnAssign():
                    cls._python_model_on_assign(draft, node, parent)
                case ast.AugAssign():
                    cls._python_model_on_augment(draft, node)
                case _:
                    pass
        return m.Infra.PythonModuleFacts(
            path=path,
            declaration_only=all(
                (
                    isinstance(node, ast.ImportFrom)
                    and node.level == 0
                    and node.module == "__future__"
                )
                or (
                    isinstance(node, ast.Expr)
                    and isinstance(node.value, ast.Constant)
                    and isinstance(node.value.value, str)
                )
                for node in tree.body
            ),
            members=draft.members,
            imports=draft.imports,
            exports=cls._python_model_literal(draft.exports),
            classes=draft.classes,
            class_exports=draft.class_exports,
            class_members=draft.class_members,
            class_standin_defects=draft.class_standin_defects,
            values=draft.values,
            runtime_imports=cls._python_model_runtime_imports(tree.body),
            runtime_names=cls._python_model_runtime_names(tree.body),
        )

    @staticmethod
    def _python_model_bind(
        draft: p.Infra.PythonModuleFactsDraft,
        member: str,
        kind: t.Infra.PythonMemberKind,
    ) -> None:
        """Bind one top-level name, dropping facts of its previous binding."""
        draft.members[member] = kind
        draft.classes.pop(member, None)
        draft.class_exports.pop(member, None)
        draft.class_members.pop(member, None)
        draft.class_standin_defects.pop(member, None)
        draft.values.pop(member, None)

    @classmethod
    def _python_model_on_import(
        cls, draft: p.Infra.PythonModuleFactsDraft, node: ast.Import
    ) -> None:
        """Bind each ``import`` name to its top package or its full alias path."""
        for alias in node.names:
            target = alias.name if alias.asname else alias.name.split(".")[0]
            local = alias.asname or target.split(".")[0]
            draft.imports[local] = target
            cls._python_model_bind(draft, local, "alias")

    @classmethod
    def _python_model_on_import_from(
        cls, draft: p.Infra.PythonModuleFactsDraft, node: ast.ImportFrom
    ) -> None:
        """Bind each ``from`` import, skipping a package's own submodule import.

        ``from . import b`` inside ``a/__init__.py`` names ``a.b`` itself, and
        an import of a name onto itself creates no binding.
        """
        for alias in node.names:
            if (
                node.level == 1
                and not node.module
                and not alias.asname
                and draft.is_init
            ):
                continue
            target = cls._python_model_absolute(
                node, alias, draft.name, is_init=draft.is_init
            )
            if alias.name == "*":
                local = target.replace(".", "/")
                target = target.replace(".*", "")
            else:
                local = alias.asname or alias.name
                draft.imports[local] = target
            if target != f"{draft.name}.{local}":
                cls._python_model_bind(draft, local, "alias")

    @classmethod
    def _python_model_on_assign(
        cls,
        draft: p.Infra.PythonModuleFactsDraft,
        node: ast.Assign | ast.AnnAssign,
        parent: ast.AST,
    ) -> None:
        """Bind each assigned name; a conditional rebinding keeps the first."""
        for name in cls._python_model_assigned(node):
            if name in draft.members and isinstance(
                parent, (ast.If, ast.ExceptHandler)
            ):
                continue
            cls._python_model_bind(draft, name, "attribute")
            if node.value is not None:
                draft.values[name] = ast.unparse(node.value)
            if name == "__all__":
                draft.exports = cls._python_model_all(node.value)

    @classmethod
    def _python_model_on_augment(
        cls, draft: p.Infra.PythonModuleFactsDraft, node: ast.AugAssign
    ) -> None:
        """Extend a declared ``__all__`` by an ``__all__ += ...`` statement."""
        if (
            draft.exports is not None
            and isinstance(node.target, ast.Name)
            and node.target.id == "__all__"
            and isinstance(node.op, ast.Add)
        ):
            draft.exports.extend(cls._python_model_all(node.value))

    @classmethod
    def _python_model_statements(
        cls, node: ast.AST
    ) -> Iterator[tuple[ast.stmt, ast.AST]]:
        """Yield every statement of one scope with its direct parent node.

        Compound statements and exception handlers are entered; function and
        class bodies are separate scopes and are not.

        Yields:
            ``(statement, parent)`` pairs in source order.

        """
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.stmt):
                yield child, node
                if not isinstance(
                    child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
                ):
                    yield from cls._python_model_statements(child)
            elif isinstance(child, (ast.excepthandler, ast.match_case)):
                yield from cls._python_model_statements(child)

    @staticmethod
    def _python_model_assigned(node: ast.Assign | ast.AnnAssign) -> Sequence[str]:
        """Return the plain names one assignment binds at class creation.

        A name target binds itself; a tuple or list target binds every plain
        name it contains, in target order, including a starred element;
        attribute and subscript targets bind no plain name. This mirrors the
        names the class body actually binds at runtime.

        Returns:
            The bound names in target order.

        """
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        names: list[str] = []

        def bind(target: ast.expr) -> None:
            if isinstance(target, ast.Name):
                names.append(target.id)
            elif isinstance(target, (ast.Tuple, ast.List)):
                for element in target.elts:
                    bind(element)
            elif isinstance(target, ast.Starred):
                bind(target.value)

        for target in targets:
            bind(target)
        return tuple(names)

    @classmethod
    def _python_model_class_exports(cls, node: ast.ClassDef) -> Sequence[str] | None:
        """Return the class-level ``__all__`` a class body declares.

        Returns:
            The literal names, empty when not all literal, ``None`` when absent.

        """
        bound: set[str] = set()
        exports: list[str | None] | None = None
        for statement, parent in cls._python_model_statements(node):
            if isinstance(statement, (ast.Assign, ast.AnnAssign)):
                for target_name in cls._python_model_assigned(statement):
                    if target_name in bound and isinstance(
                        parent, (ast.If, ast.ExceptHandler)
                    ):
                        continue
                    bound.add(target_name)
                    if target_name == "__all__":
                        exports = cls._python_model_all(statement.value)
            elif isinstance(
                statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
            ):
                bound.add(statement.name)
        return cls._python_model_literal(exports)

    @classmethod
    def _python_model_class_members(cls, node: ast.ClassDef) -> Sequence[str]:
        """Return the names one class body binds at class creation.

        An annotation without a value binds no class attribute, and a
        declaration under ``if TYPE_CHECKING:`` never binds one at runtime.

        Returns:
            The bound names in declaration order.

        """
        type_only = {
            inner
            for statement in node.body
            if isinstance(statement, ast.If)
            and cls._python_model_head(statement.test) == "TYPE_CHECKING"
            for inner, _ in cls._python_model_statements(statement)
        }
        bound: dict[str, None] = {}
        for statement, _ in cls._python_model_statements(node):
            if statement in type_only:
                continue
            if isinstance(
                statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
            ):
                bound[statement.name] = None
            elif isinstance(statement, ast.TypeAlias) and isinstance(
                statement.name, ast.Name
            ):
                bound[statement.name.id] = None
            elif isinstance(statement, ast.Assign) or (
                isinstance(statement, ast.AnnAssign) and statement.value is not None
            ):
                bound.update(dict.fromkeys(cls._python_model_assigned(statement)))
        return tuple(bound)

    @classmethod
    def _python_model_standin_defects(cls, node: ast.ClassDef) -> Sequence[str]:
        """Return each construct of one class a stand-in cannot represent.

        A stand-in carries no dunder of its class and is not the real class in
        the facade's MRO (root ADR-018 stand-in composition law, rule 5).

        Returns:
            One description per construct, in source order.

        """
        lazy = c.Infra
        defects = [
            f"base {ast.unparse(base)} makes it a Protocol namespace"
            for base in node.bases
            if cls._python_model_head(base) == "Protocol"
        ]
        defects.extend(
            f"metaclass {ast.unparse(keyword.value)}"
            for keyword in node.keywords
            if keyword.arg == "metaclass"
            and not (isinstance(keyword.value, ast.Name) and keyword.value.id == "type")
        )
        type_only = {
            inner
            for statement in node.body
            if isinstance(statement, ast.If)
            and cls._python_model_head(statement.test) == "TYPE_CHECKING"
            for inner, _ in cls._python_model_statements(statement)
        }
        for statement, _ in cls._python_model_statements(node):
            if statement in type_only:
                continue
            match statement:
                case ast.FunctionDef() | ast.AsyncFunctionDef():
                    name = statement.name
                    if name.startswith("__") and name.endswith("__"):
                        defects.append(f"dunder {name}")
                    decorators = map(cls._python_model_head, statement.decorator_list)
                    defects.extend(
                        f"decorator {decorator} on {name}"
                        for decorator in decorators
                        if decorator in lazy.LAZY_INIT_STANDIN_FIELD_DECORATORS
                    )
                    defects.extend(
                        f"{call} in {name}"
                        for call in cls._python_model_self_bound_calls(
                            statement, node.name
                        )
                    )
                case ast.AnnAssign(target=ast.Name(id=name)) if (
                    not name.startswith("_")
                    and cls._python_model_head(statement.annotation)
                    != lazy.LAZY_INIT_STANDIN_CLASS_ANNOTATION
                ):
                    defects.append(f"field-like annotated attribute {name}")
                case ast.Assign() | ast.AnnAssign() if "__slots__" in (
                    cls._python_model_assigned(statement)
                ):
                    defects.append("dunder __slots__")
                case _:
                    pass
        return tuple(defects)

    @staticmethod
    def _python_model_head(node: ast.expr) -> str:
        """Return the last dotted name of an expression, through calls and subscripts.

        Returns:
            ``Protocol`` for ``typing.Protocol[T]``, ``computed_field`` for
            ``computed_field(repr=False)``; empty for another expression.

        """
        while isinstance(node, (ast.Call, ast.Subscript)):
            node = node.func if isinstance(node, ast.Call) else node.value
        match node:
            case ast.Name(id=name) | ast.Attribute(attr=name):
                return name
            case _:
                return ""

    @staticmethod
    def _python_model_self_bound_calls(
        method: ast.FunctionDef | ast.AsyncFunctionDef, owner: str
    ) -> Sequence[str]:
        """Return each call of one method that binds to the real part class.

        A zero-argument ``super()`` and an ``isinstance`` against the part's own
        class resolve against the class itself, never the facade composing it.

        Returns:
            ``super()`` or ``isinstance(..., <owner>)`` per offending call.

        """
        found: list[str] = []
        for call in ast.walk(method):
            match call:
                case ast.Call(func=ast.Name(id="super"), args=[]):
                    found.append("zero-argument super()")
                case ast.Call(func=ast.Name(id="isinstance"), args=[_, kinds]):
                    names = kinds.elts if isinstance(kinds, ast.Tuple) else [kinds]
                    if any(isinstance(n, ast.Name) and n.id == owner for n in names):
                        found.append(f"isinstance(..., {owner})")
                case _:
                    pass
        return tuple(found)

    @classmethod
    def _python_model_runtime_import_nodes(
        cls, body: Sequence[ast.stmt]
    ) -> Iterator[ast.Import | ast.ImportFrom]:
        """Yield the import statements a scope executes at module import.

        A type-checking guard's body never executes; its ``else`` branch does.
        Function and class bodies are separate scopes and are not entered.

        Yields:
            Each runtime import statement.

        """
        guard = FlextInfraUtilitiesRopeSourceBindingCollector.type_checking_test
        for statement in body:
            match statement:
                case ast.Import() | ast.ImportFrom():
                    yield statement
                case ast.If() if guard(statement.test):
                    yield from cls._python_model_runtime_import_nodes(statement.orelse)
                case ast.FunctionDef() | ast.AsyncFunctionDef() | ast.ClassDef():
                    pass
                case _:
                    yield from cls._python_model_runtime_import_nodes(
                        cls._python_model_nested_statements(statement)
                    )

    @classmethod
    def _python_model_runtime_imports(cls, body: Sequence[ast.stmt]) -> frozenset[str]:
        """Return the absolute top-level packages a scope imports at runtime.

        Returns:
            The imported top-level package names.

        """
        roots: set[str] = set()
        for statement in cls._python_model_runtime_import_nodes(body):
            if isinstance(statement, ast.Import):
                roots.update(alias.name.split(".")[0] for alias in statement.names)
            elif statement.level == 0 and statement.module:
                roots.add(statement.module.split(".")[0])
        return frozenset(roots)

    @classmethod
    def _python_model_runtime_names(cls, body: Sequence[ast.stmt]) -> frozenset[str]:
        """Return the local names a module binds by ``from`` imports at runtime.

        Returns:
            The bound names; their targets are the module's ``imports``.

        """
        return frozenset(
            alias.asname or alias.name
            for statement in cls._python_model_runtime_import_nodes(body)
            if isinstance(statement, ast.ImportFrom)
            for alias in statement.names
            if alias.name != "*"
        )

    @staticmethod
    def _python_model_nested_statements(node: ast.stmt) -> Sequence[ast.stmt]:
        """Return the statements directly nested in one compound statement.

        Returns:
            The child statements of its bodies, handlers and match cases.

        """
        nested: list[ast.stmt] = []
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.stmt):
                nested.append(child)
            elif isinstance(child, (ast.excepthandler, ast.match_case)):
                nested.extend(
                    grandchild
                    for grandchild in ast.iter_child_nodes(child)
                    if isinstance(grandchild, ast.stmt)
                )
        return tuple(nested)

    @classmethod
    def _python_model_all(cls, value: ast.expr | None) -> list[str | None]:
        """Return the entries one ``__all__`` value declares.

        String literals are names; any other resolvable entry is ``None``; an
        unsupported expression declares nothing.

        Returns:
            The declared entries in order.

        """
        entries = cls._python_model_entries(value) if value is not None else []
        return entries if entries is not None else []

    @classmethod
    def _python_model_entries(cls, value: ast.expr) -> list[str | None] | None:
        """Flatten one ``__all__`` expression into its entries.

        Returns:
            The entries, or ``None`` for an unsupported expression.

        """
        if isinstance(value, ast.Constant):
            return [value.value if isinstance(value.value, str) else None]
        if isinstance(value, (ast.Name, ast.Attribute)):
            return [None]
        if isinstance(value, ast.Starred):
            return cls._python_model_entries(value.value)
        parts: Sequence[ast.expr]
        if isinstance(value, ast.BinOp):
            parts = (value.left, value.right)
        elif isinstance(value, (ast.List, ast.Set, ast.Tuple)):
            parts = value.elts
        else:
            return None
        entries: list[str | None] = []
        for part in parts:
            found = cls._python_model_entries(part)
            if found is None:
                return None
            entries.extend(found)
        return entries

    @staticmethod
    def _python_model_literal(
        entries: Sequence[str | None] | None,
    ) -> Sequence[str] | None:
        """Normalize declared entries: all literal, or empty when any is not.

        Returns:
            The literal names, empty when an entry is not literal, or ``None``.

        """
        if entries is None:
            return None
        names = tuple(entry for entry in entries if entry is not None)
        return names if len(names) == len(entries) else ()

    @staticmethod
    def _python_model_absolute(
        node: ast.ImportFrom, alias: ast.alias, name: str, *, is_init: bool
    ) -> str:
        """Resolve one ``from`` import to its absolute dotted target.

        Returns:
            The absolute dotted path of the imported name.

        """
        parts = name.split(".")
        level = (
            node.level - 1
            if is_init and (node.level > 0 or len(parts) > 1)
            else node.level
        )
        kept = len(parts) - min(max(level, 0), len(parts) - 1)
        base = ".".join(parts[:kept]) + "." if node.level > 0 else ""
        module = f"{node.module}." if node.module else ""
        return f"{base}{module}{alias.name}"

    @classmethod
    def python_model_module(
        cls, run: p.Infra.PythonModelRun, name: str
    ) -> p.Infra.PythonModuleFacts | None:
        """Return the facts of the module a dotted name resolves to.

        Returns:
            The module facts, or ``None`` for a name without a Python source.

        """
        path = run.module_files.get(name)
        return None if path is None else cls.python_model_module_at(run, path, name)

    @classmethod
    def python_model_namespace_bases(
        cls, run: p.Infra.PythonModelRun, name: str, owner: str
    ) -> Sequence[str]:
        """Return the base expressions of every class nested in a top-level class.

        A facade composes its namespace mixins through the nested namespace
        classes its body declares, which the module facts do not record.

        Returns:
            The unparsed base expressions in source order.

        Raises:
            TypeError: If the parsed module carries no module syntax tree.

        """
        tree = run.declarations.module_tree(run.module_files[name], name)
        return tuple(
            ast.unparse(base)
            for outer in tree.body
            if isinstance(outer, ast.ClassDef) and outer.name == owner
            for nested in ast.walk(outer)
            if isinstance(nested, ast.ClassDef) and nested is not outer
            for base in nested.bases
        )

    @staticmethod
    def python_model_exports(
        module: p.Infra.PythonModuleFacts,
    ) -> Sequence[str] | None:
        """Return the explicit ``__all__`` names, ``None`` if absent.

        A single root class owning ``__all__`` declares the module's exports
        when the module itself declares none.

        Returns:
            The declared names, empty when an entry is not a string literal.

        """
        classes = tuple(module.classes)
        declared = (
            module.exports
            if module.exports is not None or len(classes) != 1
            else module.class_exports[classes[0]]
        )
        return None if declared is None else tuple(dict.fromkeys(declared))

    @staticmethod
    def python_model_implicit_exports(
        module: p.Infra.PythonModuleFacts,
    ) -> Sequence[str]:
        """Return the classes and assignments a module binds itself.

        Returns:
            The implicit export names in declaration order.

        """
        return tuple(
            name
            for name, kind in module.members.items()
            if kind in {"class", "attribute"}
        )

    @staticmethod
    def python_model_defines(module: p.Infra.PythonModuleFacts, name: str) -> bool:
        """Return whether a module binds ``name`` itself (not through an import).

        Returns:
            Whether the module defines ``name``.

        """
        return module.members.get(name) not in {None, "alias"}

    @staticmethod
    def python_model_value_root(module: p.Infra.PythonModuleFacts, name: str) -> str:
        """Return the root name of an attribute bound to a name or attribute chain.

        Returns:
            The root name, or ``""`` for any other binding.

        """
        parts = module.values.get(name, "").split(".")
        return parts[0] if all(part.isidentifier() for part in parts) else ""

    @staticmethod
    def python_model_class_alias(module: p.Infra.PythonModuleFacts, name: str) -> str:
        """Return the local class a module-level name is bound to (``c = Cls``).

        Returns:
            The class name, or ``""`` when ``name`` is not a bare class binding.

        """
        target = module.values.get(name, "")
        return target if target in module.classes else ""

    @classmethod
    def python_model_letters(cls, module: p.Infra.PythonModuleFacts) -> frozenset[str]:
        """Return exported lower-case names bound to a class or imported name.

        Returns:
            The facade letters the module declares.

        """
        owners = frozenset(module.imports) | frozenset(module.classes)
        return frozenset(
            name
            for name in cls.python_model_exports(module) or ()
            if name.islower()
            and not name.startswith("_")
            and cls.python_model_value_root(module, name) in owners
        )

    @classmethod
    def python_model_facade_owner(
        cls, module: p.Infra.PythonModuleFacts
    ) -> tuple[str, str] | None:
        """Return the published ``(alias, class)`` facade pair of one module.

        Returns:
            The sole exported alias bound to an exported local class, or ``None``.

        Raises:
            ValueError: If the module publishes more than one facade pair.

        """
        exports = cls.python_model_exports(module) or ()
        owners = {
            (name, target)
            for name in exports
            if name.islower()
            and not name.startswith("_")
            and (target := cls.python_model_class_alias(module, name))
            and target in exports
        }
        if len(owners) > 1:
            msg = f"ambiguous facade declaration in {module.path}: {sorted(owners)}"
            raise ValueError(msg)
        return next(iter(owners), None)

    @classmethod
    def python_model_resolve(cls, run: p.Infra.PythonModelRun, dotted: str) -> str:
        """Resolve the defining identity through the invocation's native model.

        Returns:
            The canonical module/name path, or the unelected source identity.

        Raises:
            TypeError: If the elected binding has no named native declaration.

        """
        visited: set[str] = set()
        while dotted not in visited:
            visited.add(dotted)
            module_name, _, name = dotted.rpartition(".")
            facts = cls.python_model_module(run, module_name)
            if facts is None:
                return dotted
            if facts.members.get(name) == "alias" and name in facts.imports:
                dotted = facts.imports[name]
                continue
            # An assignment is itself a declaration, even when Rope cannot
            # infer the assigned descriptor's object (for example staticmethod).
            if facts.members.get(
                name
            ) == "attribute" and not cls.python_model_class_alias(facts, name):
                return dotted
            break
        else:
            msg = f"cyclic published binding: {dotted}"
            raise TypeError(msg)
        return run.declarations.binding_identity(module_name, name)

    @classmethod
    def python_model_ancestors(
        cls, run: p.Infra.PythonModelRun, dotted: str
    ) -> frozenset[str]:
        """Read transitive class ancestry from the invocation's native objects.

        Returns:
            The transitive base class paths of ``dotted``.

        """
        module_name, _, name = dotted.rpartition(".")
        if module_name not in run.module_files:
            return frozenset()
        return run.declarations.ancestors(module_name, name)


__all__: list[str] = ["FlextInfraUtilitiesPythonModel"]
