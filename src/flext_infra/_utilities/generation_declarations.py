"""Resolve declaration identities in the generator's elected source inventory."""

from __future__ import annotations

import ast
import builtins
import sys
from collections.abc import Sequence
from dataclasses import dataclass, field
from importlib import import_module
from importlib.machinery import BuiltinImporter, ExtensionFileLoader, PathFinder
from importlib.util import resolve_name
from pathlib import Path

from flext_infra._utilities.generation_inventory import (
    FlextInfraGenerationInventory,
    FlextInfraGenerationSource,
)
from flext_infra.protocols_bootstrap import (
    declaration_lazy_export_mapping,
    declared_module_exports,
    declaration_reference,
    merge_class_lineages,
)


type SymbolDeclaration = tuple[FlextInfraGenerationSource, ast.stmt, tuple[str, ...]]
type ClassDeclaration = tuple[FlextInfraGenerationSource, ast.ClassDef, tuple[str, ...]]


@dataclass
class FlextInfraGenerationDeclarations:
    """Resolve aliases and class bases against one member's captured source view."""

    inventory: FlextInfraGenerationInventory
    member: Path
    _modules: dict[str, FlextInfraGenerationSource | None] = field(default_factory=dict, init=False)
    _classes: dict[str, ClassDeclaration | None] = field(default_factory=dict, init=False)
    _lineages: dict[str, tuple[str, ...]] = field(default_factory=dict, init=False)
    _resolving: set[str] = field(default_factory=set, init=False)
    _linearizing: set[str] = field(default_factory=set, init=False)

    def _module(self, name: str) -> FlextInfraGenerationSource | None:
        if name not in self._modules:
            self._modules[name] = self.inventory.module_source(name, member=self.member)
        return self._modules[name]

    def find_class(self, identity: str) -> ClassDeclaration | None:
        """Find an authored class by qualified lexical identity in the elected view."""
        if identity not in self._classes:
            self._classes[identity] = self._find_class(identity)
        return self._classes[identity]

    def _find_class(self, identity: str) -> ClassDeclaration | None:
        declaration = self.symbol_declaration(identity)
        if declaration is None:
            return None
        source, statement, scope = declaration
        return (source, statement, scope) if isinstance(statement, ast.ClassDef) else None

    def symbol_declaration(self, identity: str) -> SymbolDeclaration | None:
        """Locate a lexical publication in its declaring module or nested class suite."""
        module, _, name = identity.rpartition(".")
        nested = (name,)
        while module:
            source = self._module(module)
            if source is not None:
                body = source.tree.body
                for index, part in enumerate(nested):
                    statement = next((
                        item for item in reversed(body) if part in self._bound_names(item)
                    ), None)
                    if statement is None:
                        return None
                    if index == len(nested) - 1:
                        return source, statement, nested
                    if not isinstance(statement, ast.ClassDef):
                        return None
                    body = statement.body
                return None
            module, _, name = module.rpartition(".")
            nested = (name, *nested)
        return None

    def class_declaration(self, identity: str) -> ClassDeclaration:
        """Return a source class and its lexical path, failing on an unknown origin."""
        declaration = self.find_class(identity)
        if declaration is None:
            raise ValueError(f"Missing source class declaration: {identity}")
        return declaration

    def class_members(self, identity: str) -> dict[str, str]:
        """Return the visible source-class publications of an effective C3 namespace."""
        members: dict[str, str] = {}
        seen: set[str] = set()
        for ancestor in self.class_ancestors(identity):
            declaration = self.find_class(ancestor)
            if declaration is None:
                continue
            source, owner, scope = declaration
            for statement in reversed(owner.body):
                for name in self._bound_names(statement):
                    if name in seen:
                        continue
                    seen.add(name)
                    target = self._name(source, name, scope, before=None)
                    if target is not None and self.find_class(target) is not None:
                        members[name] = target
        return members

    @staticmethod
    def _bound_names(statement: ast.stmt) -> tuple[str, ...]:
        if isinstance(statement, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            return (statement.name,)
        if isinstance(statement, (ast.Import, ast.ImportFrom)):
            return tuple(alias.asname or alias.name.partition(".")[0] for alias in statement.names)
        if isinstance(statement, ast.Assign):
            targets = statement.targets
        elif isinstance(statement, (ast.AnnAssign, ast.AugAssign)):
            if isinstance(statement, ast.AnnAssign) and statement.value is None:
                return ()
            targets = [statement.target]
        elif isinstance(statement, ast.TypeAlias):
            return (statement.name.id,)
        else:
            return ()
        return tuple(
            target.id for entry in targets for target in ast.walk(entry)
            if isinstance(target, ast.Name) and isinstance(target.ctx, ast.Store)
        )

    def _binding(
        self, source: FlextInfraGenerationSource, body: Sequence[ast.stmt], name: str, before: int | None
    ) -> str | ast.expr | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef | ast.TypeAlias | None:
        for node in reversed(body):
            if before is not None and node.lineno >= before:
                continue
            if isinstance(node, ast.ImportFrom):
                for alias in node.names:
                    if (alias.asname or alias.name) == name:
                        package = source.module_name if source.path.stem == "__init__" else source.module_name.rpartition(".")[0]
                        owner = resolve_name("." * node.level + (node.module or ""), package)
                        return f"{owner}.{alias.name}"
            if isinstance(node, ast.Import):
                for alias in node.names:
                    head = alias.name.partition(".")[0]
                    if (alias.asname or head) == name:
                        return alias.name if alias.asname else head
            if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
                return node
            if isinstance(node, ast.TypeAlias) and node.name.id == name:
                return node
            if isinstance(node, ast.AnnAssign) and node.value is None:
                continue
            if isinstance(node, (ast.Assign, ast.AnnAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                if any(isinstance(target, ast.Name) and target.id == name for target in targets):
                    return node.value
        if source.path.stem == "__init__":
            for statement in body:
                if not isinstance(statement, ast.Expr):
                    continue
                mapping = declaration_lazy_export_mapping(statement.value)
                if mapping is None:
                    continue
                for key, target in zip(mapping.keys, mapping.values, strict=True):
                    if not isinstance(key, ast.Constant) or key.value != name:
                        continue
                    published = name
                    if isinstance(target, ast.Tuple) and len(target.elts) == 2:
                        target, symbol = target.elts
                        if not isinstance(symbol, ast.Constant) or not isinstance(symbol.value, str):
                            raise ValueError(f"Invalid lazy export attribute: {source.module_name}.{name}")
                        published = symbol.value
                    if not isinstance(target, ast.Constant) or not isinstance(target.value, str):
                        raise ValueError(f"Invalid lazy export origin: {source.module_name}.{name}")
                    owner = resolve_name(target.value, source.module_name)
                    return f"{owner}.{published}"
        # A supplier can publish a dynamic module interface through PEP 562
        # and declare the corresponding static interface via TYPE_CHECKING.
        if body is source.tree.body and any(
            isinstance(node, ast.FunctionDef) and node.name == "__getattr__" for node in body
        ) and name in (declared_module_exports(source.tree) or ()):
            providers: set[str] = set()
            for statement in body:
                if not isinstance(statement, ast.If) or not isinstance(statement.test, ast.Name) or statement.test.id != "TYPE_CHECKING":
                    continue
                for entry in statement.body:
                    if not isinstance(entry, ast.ImportFrom):
                        continue
                    package = source.module_name if source.path.stem == "__init__" else source.module_name.rpartition(".")[0]
                    provider = resolve_name("." * entry.level + (entry.module or ""), package)
                    for alias in entry.names:
                        if (alias.asname or alias.name) == name:
                            providers.add(f"{provider}.{alias.name}")
                        elif alias.name == "*":
                            imported = self._module(provider)
                            if imported is not None and name in (declared_module_exports(imported.tree) or ()):
                                providers.add(f"{provider}.{name}")
            if len(providers) > 1:
                raise ValueError(f"Ambiguous declared supplier export: {source.module_name}.{name}: {sorted(providers)}")
            if providers:
                return providers.pop()
        return None

    def _name(self, source: FlextInfraGenerationSource, name: str, scope: tuple[str, ...], *, before: int | None) -> str | None:
        while True:
            body = self.class_declaration(".".join((source.module_name, *scope)))[1].body if scope else source.tree.body
            binding = self._binding(source, body, name, before)
            if isinstance(binding, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef, ast.TypeAlias)):
                return ".".join((source.module_name, *scope, name))
            if isinstance(binding, str):
                return self._canonical(binding)
            if isinstance(binding, ast.expr):
                return self.resolve_reference(source.module_name, binding, enclosing=scope)
            if not scope:
                break
            scope = scope[:-1]
        if isinstance(getattr(builtins, name, None), type):
            return f"builtins.{name}"
        return None

    def _canonical(self, identity: str) -> str:
        if identity in self._resolving:
            raise ValueError(f"Cyclic declaration alias: {identity}")
        if self.find_class(identity) is not None or self._module(identity) is not None:
            return identity
        module, _, name = identity.rpartition(".")
        source = self._module(module) if module else None
        if source is None:
            if self.find_class(module) is None:
                return identity
            for declaring in self.class_ancestors(module):
                parent = self.find_class(declaring)
                if parent is None:
                    continue
                parent_source, node, scope = parent
                if self._binding(parent_source, node.body, name, None) is not None:
                    return self._name(parent_source, name, scope, before=None) or identity
            return identity
        self._resolving.add(identity)
        try:
            return self._name(source, name, (), before=None) or identity
        finally:
            self._resolving.remove(identity)

    def resolve_reference(self, module: str, expression: ast.expr, *, enclosing: tuple[str, ...] = ()) -> str | None:
        """Follow a named declaration reference at its lexical source position."""
        reference = declaration_reference(expression)
        source = self._module(module)
        if reference is None or source is None:
            return None
        first, attrs = reference
        identity = self._name(source, first, enclosing, before=getattr(expression, "lineno", None))
        if identity is None:
            return None
        for attr in attrs:
            identity = self._canonical(f"{identity}.{attr}")
        return identity

    def class_ancestors(self, identity: str) -> tuple[str, ...]:
        """Return the complete C3 order, preserving unresolved and cyclic base errors."""
        if identity in self._lineages:
            return self._lineages[identity]
        if identity in self._linearizing:
            raise ValueError(f"Cyclic class inheritance: {identity}")
        self._linearizing.add(identity)
        try:
            module, _, name = identity.rpartition(".")
            runtime = None
            if module in sys.stdlib_module_names and self._module(module) is None:
                spec = BuiltinImporter.find_spec(module) or PathFinder.find_spec(module)
                if spec is not None and (
                    spec.origin == "built-in" or isinstance(spec.loader, ExtensionFileLoader)
                ):
                    runtime = vars(import_module(module)).get(name)
            if isinstance(runtime, type):
                lineage = tuple(f"{base.__module__}.{base.__qualname__}" for base in runtime.__mro__)
            else:
                source, node, nesting = self.class_declaration(identity)
                bases = []
                for base in node.bases:
                    origin = self.resolve_reference(source.module_name, base, enclosing=nesting[:-1])
                    if origin is None:
                        raise ValueError(f"Unresolved class base: {identity} -> {ast.unparse(base)}")
                    bases.append(origin)
                if not bases:
                    bases.append("builtins.object")
                parents = tuple(self.class_ancestors(base) for base in bases)
                lineage = (identity, *merge_class_lineages((*parents, tuple(bases)), message=f"Inconsistent class MRO: {identity}"))
            self._lineages[identity] = lineage
            return lineage
        finally:
            self._linearizing.remove(identity)
