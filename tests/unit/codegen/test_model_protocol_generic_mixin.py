"""A model inheriting a generic mixin of the same module projects one route.

A PEP 695 generic mixin in the model's MRO makes the protocol projection
visit the mixin before the model. The model declaration must be registered
once, so an annotated method resolves to its unique protocol route instead of
failing with "annotation has no unique native model scope".

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
from collections.abc import Mapping
from pathlib import Path
from typing import ClassVar

from tests import FlextInfraTestRunner, tm, u

pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsModelProtocolGenericMixin:
    """Exercise the public projection on a physical source tree."""

    _SOURCES: ClassVar[Mapping[str, str]] = {
        "models.py": ("class FlextInfraModels: pass\nm = FlextInfraModels\n"),
        "protocols.py": (
            "from flext_cli import FlextCliProtocols\n"
            "class FlextInfraProtocols(FlextCliProtocols): pass\n"
            "p = FlextInfraProtocols\n"
        ),
        "_models/entry.py": (
            "from __future__ import annotations\n"
            "from collections.abc import Mapping\n"
            "from pydantic import BaseModel\n"
            "class FlextInfraModelsEntry:\n"
            "    class AttributeMap[ValueT = object]:\n"
            "        attributes: Mapping[str, ValueT]\n"
            "        def get(\n"
            "            self, key: str, default: ValueT | None = None\n"
            "        ) -> ValueT | None:\n"
            "            return self.attributes.get(key, default)\n"
            "    class Entry(BaseModel, AttributeMap[str]):\n"
            "        id: str\n"
            "        attributes: Mapping[str, str] = {}\n"
            "        def text(self, key: str) -> str:\n"
            "            return self.attributes[key]\n"
        ),
    }

    @staticmethod
    def test_generic_mixin_projects_the_model_once(tmp_path: Path) -> None:
        """The annotated model method resolves to its unique protocol route."""
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path, project_name="flext-infra", package_name="flext_infra"
        )
        for relative, source in TestsModelProtocolGenericMixin._SOURCES.items():
            path = package / relative
            tm.ok(u.Cli.ensure_dir(path.parent))
            tm.ok(u.Cli.atomic_write_text_file(path, source))

        with u.Infra.facade_source_project(root) as binding:
            planned = tm.ok(
                u.Infra.protocol_model_sources_from_source(root, binding[0])
            )

        generated = planned[(package / "_protocols" / "entry.py").relative_to(root)]
        holder = ast.parse(generated)
        protocols = [
            node
            for node in ast.walk(holder)
            if isinstance(node, ast.ClassDef) and node.name == "Entry"
        ]
        tm.that(len(protocols), eq=1)
        methods = {
            method.name
            for method in protocols[0].body
            if isinstance(method, ast.FunctionDef)
        }
        tm.that("text" in methods, truth=True)
