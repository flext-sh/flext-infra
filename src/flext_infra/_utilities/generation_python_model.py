"""Static Python model queries over the elected generation inventory.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
from pathlib import Path

from flext_infra import c
from flext_infra._utilities.generation_declarations import FlextInfraGenerationDeclarations
from flext_infra._utilities.generation_inventory import FlextInfraGenerationInventory


class FlextInfraGenerationPythonModel:
    """Supply lazy initializer queries from one member's captured declarations."""

    def __init__(self, inventory: FlextInfraGenerationInventory, member: Path) -> None:
        self.inventory = inventory
        self.member = member
        self.declarations = FlextInfraGenerationDeclarations(inventory, member)

    def module_tree(self, path: Path, name: str) -> ast.Module:
        """Return the AST of the exact source path used for this fact query."""
        source = self.inventory.sources.get(path)
        if source is None:
            source = self.inventory.module_source(name, member=self.member)
        if source is None or source.path != path:
            msg = f"parsed source carries no module syntax tree: {path}"
            raise TypeError(msg)
        return source.tree

    def binding_identity(self, module: str, name: str) -> str:
        """Return the definition reached by a published reference."""
        expression = ast.Name(id=name, ctx=ast.Load())
        identity = self.declarations.resolve_reference(module, expression)
        if identity is None:
            msg = f"published binding has no native declaration: {module}.{name}"
            raise TypeError(msg)
        return identity

    def class_identity(self, module: str, name: str) -> str:
        """Return the qualified identity after confirming a class declaration."""
        identity = self.binding_identity(module, name)
        self.declarations.class_declaration(identity)
        return identity

    def ancestors(self, module: str, name: str) -> frozenset[str]:
        """Return the transitive class ancestry, excluding the declaration itself."""
        identity = self.binding_identity(module, name)
        return frozenset(self.declarations.class_ancestors(identity)[1:])

    def module_path(self, module: str) -> tuple[Path, bool] | None:
        """Return the elected module file or package directory."""
        source = self.inventory.module_source(module, member=self.member)
        if source is None:
            return None
        if source.path.name == c.Infra.INIT_PY:
            return source.path.parent, True
        return source.path, False


__all__: list[str] = ["FlextInfraGenerationPythonModel"]
