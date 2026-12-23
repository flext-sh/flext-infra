"""A family that overrides an inherited layer-zero model projects it once.

The model family composes a layer-zero schema holder by MRO and redeclares
one of its nested models. Under MRO the family's declaration shadows the
inherited one, so the projector emits a single contract for that name, built
from the family's own declaration. Regression for flext-k23r0.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
from pathlib import Path

from flext_infra import FlextInfraTestRunner
from tests import c, tm, u

pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsProtocolLayerZeroOverride:
    """Projection of a layer-zero model that the composing family overrides."""

    @staticmethod
    def _workspace(tmp_path: Path) -> tuple[Path, Path]:
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        name = package.name
        sources = {
            "config_models.py": (
                "from pydantic import BaseModel\n"
                "class ModelsConfig:\n"
                "    class Endpoint(BaseModel):\n"
                "        path: str\n"
                "    class Limits(BaseModel):\n"
                "        size: int\n"
                "__all__ = ['ModelsConfig']\n"
            ),
            "models.py": (
                f"from {name}._models.domain import ModelsDomain\n"
                "class Models(ModelsDomain): pass\n"
                "m = Models\n__all__ = ['Models', 'm']\n"
            ),
            "_models/__init__.py": "",
            "_models/domain.py": (
                f"from {name}.config_models import ModelsConfig\n"
                "class ModelsDomain(ModelsConfig):\n"
                "    class Endpoint(ModelsConfig.Endpoint):\n"
                "        label: str\n"
                "__all__ = ['ModelsDomain']\n"
            ),
            "protocols.py": (
                f"from {name}._protocols.domain import ProtocolsDomain\n"
                "class Protocols(ProtocolsDomain): pass\n"
                "p = Protocols\n__all__ = ['Protocols', 'p']\n"
            ),
            "_protocols/__init__.py": "",
            "_protocols/domain.py": (
                "class ProtocolsDomain: pass\n__all__ = ['ProtocolsDomain']\n"
            ),
        }
        for relative, source in sources.items():
            path = package / relative
            tm.ok(u.Cli.ensure_dir(path.parent))
            tm.ok(
                u.Cli.atomic_write_text_file(
                    path, source, durability=c.Cli.WriteDurability.SCRATCH
                )
            )
        return root, package

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_override_shadows_inherited_layer_zero_model(cls, tmp_path: Path) -> None:
        """The overriding declaration is the only projected ``Endpoint``."""
        root, package = cls._workspace(tmp_path)
        with u.Infra.facade_source_project(root) as binding:
            projected = tm.ok(
                u.Infra.protocol_model_sources_from_source(root, binding[0])
            )
        domain = projected[(package / "_protocols/domain.py").relative_to(root)]
        contracts = [
            node
            for holder in ast.parse(domain).body
            if isinstance(holder, ast.ClassDef)
            for node in holder.body
            if isinstance(node, ast.ClassDef)
        ]
        endpoints = [node for node in contracts if node.name == "Endpoint"]
        tm.that(len(endpoints), eq=1)
        members = {
            node.name for node in endpoints[0].body if isinstance(node, ast.FunctionDef)
        } | {
            node.target.id
            for node in endpoints[0].body
            if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name)
        }
        tm.that(members, has="label")
        tm.that([node.name for node in contracts], has="Limits")
