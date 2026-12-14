"""Elect the Pydantic declarations and covariant specializations of a model family.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
from collections.abc import Iterator
from pathlib import Path

from flext_infra._utilities.generation_declarations import FlextInfraGenerationDeclarations
from flext_infra._utilities.generation_inventory import FlextInfraGenerationSource


class FlextInfraGenerationProtocolAdmission:
    """Discover declared and inherited model sources using their actual class origins."""

    def __init__(self, declarations: FlextInfraGenerationDeclarations) -> None:
        self.declarations = declarations
        self.model = self.reference("pydantic", "BaseModel")
        self.root_model = self.reference("pydantic", "RootModel")
        self.typed_dict = {
            self.reference(provider, "TypedDict")
            for provider in ("typing", "typing_extensions")
        }

    def reference(self, module: str, name: str) -> str:
        """Require the declaring identity of an elected supplier export."""
        identity = self.declarations.resolve_reference(
            module, ast.Name(id=name, ctx=ast.Load())
        )
        if identity is None:
            msg = f"Missing source class declaration: {module}.{name}"
            raise ValueError(msg)
        return identity

    def declared_models(
        self, source: FlextInfraGenerationSource
    ) -> Iterator[tuple[ast.ClassDef, tuple[str, ...], ast.Module]]:
        """Visit source classes lexically, retaining authenticated model ancestors."""
        def collect(body: list[ast.stmt], parents: tuple[str, ...]) -> Iterator[tuple[ast.ClassDef, tuple[str, ...], ast.Module]]:
            for node in body:
                if not isinstance(node, ast.ClassDef):
                    continue
                if any(
                    isinstance(base, ast.Name) and base.id in {"NamedTuple", "namedtuple"}
                    for base in node.bases
                ) or any(
                    isinstance(decorator, ast.Name) and decorator.id in {"dataclass", "sdataclass"}
                    for decorator in node.decorator_list
                ):
                    continue
                path = (*parents, node.name)
                identity = ".".join((source.module_name, *path))
                selected = self.declarations.class_declaration(identity)[1]
                if selected.lineno != node.lineno:
                    msg = f"model declaration identity changed: {identity}"
                    raise ValueError(msg)
                direct = {
                    self.declarations.resolve_reference(source.module_name, base, enclosing=parents)
                    for base in node.bases
                }
                if not direct.intersection(self.typed_dict):
                    try:
                        lineage = self.declarations.class_ancestors(identity)
                    except ValueError as error:
                        msg = f"model ancestry is unresolved: {identity}"
                        raise ValueError(msg) from error
                    if self.model in lineage:
                        yield node, path, source.tree
                yield from collect(node.body, path)
        yield from collect(source.tree.body, ())

    def family_models(
        self, source: FlextInfraGenerationSource, package_dir: Path, models_root: Path,
    ) -> Iterator[tuple[ast.ClassDef, tuple[str, ...], ast.Module]]:
        """Elect an authored override only when its model specializes the same source."""
        local = tuple(self.declared_models(source))
        yield from local
        declared = {path for _node, path, _tree in local}
        seen: set[tuple[Path, tuple[str, ...]]] = set()
        for family in source.tree.body:
            if not isinstance(family, ast.ClassDef):
                continue
            for base in family.bases:
                identity = self.declarations.resolve_reference(source.module_name, base)
                if identity is None:
                    continue
                provider = self.declarations.find_class(identity)
                if provider is None:
                    continue
                supplier, _node, owner = provider
                if not supplier.path.is_relative_to(package_dir) or supplier.path.is_relative_to(models_root):
                    continue
                for model, path, tree in self.declared_models(supplier):
                    if path[:len(owner)] != owner:
                        continue
                    key = (supplier.path, path)
                    exposed = (family.name, *path[len(owner):])
                    if exposed in declared:
                        override = ".".join((source.module_name, *exposed))
                        inherited = ".".join((supplier.module_name, *path))
                        if inherited in self.declarations.class_ancestors(override)[1:]:
                            continue
                    if key not in seen:
                        seen.add(key)
                        yield model, path, tree

    def root_annotation(
        self, model: ast.ClassDef, module: str, path: tuple[str, ...]
    ) -> ast.expr | None:
        """Return a root-model specialization's payload annotation."""
        for base in model.bases:
            if not isinstance(base, ast.Subscript):
                continue
            identity = self.declarations.resolve_reference(module, base.value, enclosing=path[:-1])
            if identity is not None and self.declarations.find_class(identity) is not None and self.root_model in self.declarations.class_ancestors(identity):
                return base.slice
        return None


__all__: list[str] = ["FlextInfraGenerationProtocolAdmission"]
