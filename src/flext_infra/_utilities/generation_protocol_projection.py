"""Project protocol identity and model inheritance through elected declarations.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
from pathlib import Path
from typing import override

from flext_infra import p
from flext_infra._utilities.generation_declarations import FlextInfraGenerationDeclarations
from flext_infra._utilities.generation_inventory import FlextInfraGenerationInventory
from flext_infra._utilities.generation_protocol_admission import FlextInfraGenerationProtocolAdmission
from flext_infra._utilities.generation_protocol_fields import FlextInfraGenerationProtocolFields


type FamilyModels = list[tuple[ast.ClassDef, tuple[str, ...], ast.Module]]


class FlextInfraGenerationProtocolProjection(FlextInfraGenerationProtocolFields):
    """Bind protocol rendering to the concrete class definitions of this candidate."""

    def __init__(self, root: Path, project: p.Infra.RopeProject, inventory: FlextInfraGenerationInventory, package_name: str) -> None:
        super().__init__(root, project, package_name=package_name)
        self.inventory = inventory
        self.declarations = FlextInfraGenerationDeclarations(inventory, root)
        self.admission = FlextInfraGenerationProtocolAdmission(self.declarations)
        self.source_module_names.update(
            (id(source.tree), source.module_name) for source in inventory.sources.values()
        )

    @override
    def _family_classes(
        self, source_path: Path, package_dir: Path, models_root: Path, model_module: str,
    ) -> FamilyModels:
        source = self.inventory.sources.get(source_path)
        if source is None or source.module_name != model_module:
            msg = f"native model module absent: {model_module}"
            raise ValueError(msg)
        return list(self.admission.family_models(source, package_dir, models_root))

    @override
    def _source_root_model_annotation(
        self, model: ast.ClassDef, tree: ast.Module, path: tuple[str, ...]
    ) -> ast.expr | None:
        return self.admission.root_annotation(model, self.source_module_names[id(tree)], path)

    def _class_member(self, owner: str, path: str) -> str | None:
        for part in path.split("."):
            child = self.declarations.class_members(owner).get(part)
            if child is None:
                return None
            owner = child
        return owner

    @override
    def source_model_facade_owners(self, _package_dir: Path, package_name: str) -> dict[str, str]:
        model = self.admission.reference(f"{package_name}.models", "m")
        protocol = self.admission.reference(f"{package_name}.protocols", "p")
        protocol_base = self.admission.reference("typing", "Protocol")
        owners: dict[str, set[str]] = {}
        protocols: dict[str, set[str]] = {}
        model_routes: dict[str, set[str]] = {}
        self.source_model_facade_import_roots = frozenset()

        def walk(owner: str, path: tuple[str, ...], namespace: tuple[str, ...], visited: frozenset[str]) -> None:
            if owner in visited:
                return
            visited |= {owner}
            for name, identity in self.declarations.class_members(owner).items():
                source, _node, nesting = self.declarations.class_declaration(identity)
                member = self.source_model_protocols.get(identity)
                public = ".".join(("m", *path, name))
                if member is not None:
                    route = ".".join(("p", *namespace, member))
                elif self.admission.model in self.declarations.class_ancestors(identity):
                    target = self._class_member(protocol, public.removeprefix("m."))
                    if source.module_name.startswith(f"{package_name}.") or target is None or protocol_base not in self.declarations.class_ancestors(target):
                        continue
                    route = "p." + public.removeprefix("m.")
                else:
                    suffix = ()
                    if source.path.name == "models.py":
                        exported = self.declarations.resolve_reference(source.module_name, ast.Name(id="m", ctx=ast.Load()))
                        if exported is not None and identity.startswith(exported + "."):
                            suffix = tuple(identity.removeprefix(exported + ".").split("."))
                    walk(identity, (*path, *(suffix or (name,))), (*namespace, *suffix), visited)
                    continue
                owners.setdefault(public, set()).add(route)
                protocols.setdefault(identity, set()).add(route)
                model_routes.setdefault(public, set()).add(identity)
                self.source_model_facade_import_roots |= {source.module_name.partition(".")[0]}
                self.source_model_frozen[identity] = self.model_frozen(identity)
                if member is not None:
                    walk(identity, (*path, name), namespace, visited)
        walk(model, (), (), frozenset())
        self.source_model_protocol_routes = {}
        for identity, routes in protocols.items():
            targets = {found for route in routes if (found := self._class_member(protocol, route.removeprefix("p."))) is not None}
            if len(targets) == 1 or len(routes) == 1:
                self.source_model_protocol_routes[identity] = min(routes, key=lambda route: (route.count("."), route))
        self.source_model_facade_model_routes = {route: next(iter(bindings)) for route, bindings in model_routes.items() if len(bindings) == 1}
        return {route: next(iter(bindings)) for route, bindings in owners.items() if len(bindings) == 1}

    def _identity(self, node: ast.ClassDef, classes: FamilyModels) -> tuple[str, tuple[str, ...], ast.Module]:
        path, tree = next((path, tree) for candidate, path, tree in classes if candidate is node)
        return self.source_module_names[id(tree)], path, tree

    @override
    def _model_copy_base(self, node: ast.ClassDef, classes: FamilyModels, destination: Path, owner: str) -> str | None:
        module, path, _tree = self._identity(node, classes)
        return self.copy_capability(".".join((module, *path)), destination, owner)

    @override
    def _source_local_mirror_bases(
        self, node: ast.ClassDef, destination: Path, classes: FamilyModels,
    ) -> tuple[tuple[str, dict[str, str], str | None, frozenset[str]], ...]:
        module, path, tree = self._identity(node, classes)
        frozen = self.model_frozen(".".join((module, *path)))
        bases = []
        for base in node.bases:
            identity = self.declarations.resolve_reference(module, base, enclosing=path[:-1])
            if identity is None:
                continue
            target = self.source_model_protocol_destinations.get(identity)
            if target is None or frozen and not self.model_frozen(identity):
                continue
            suffix = self._source_base_type_arguments(
                base.slice if isinstance(base, ast.Subscript) else None, tree, node, (classes, destination)
            )
            fields, methods = self._source_mirror_base_members(identity, target)
            name = self.source_model_protocols[identity]
            if target == destination:
                bases.append((f"{name}{suffix}", fields, None, methods))
                continue
            holder, line = self._source_cross_module_base(target, destination, name)
            bases.append((f"{holder}.{name}{suffix}", fields, line, methods))
        return tuple(bases)


__all__: list[str] = ["FlextInfraGenerationProtocolProjection"]
