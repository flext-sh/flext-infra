"""A model method decorated with @override stays a projected Protocol member.

``typing.override`` is a static marker: it changes neither the callable nor
its descriptor binding, so the generated Protocol declares the overridden
method once, without the decorator.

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


class TestsModelProtocolOverride:
    """Exercise the public projection on a physical source tree."""

    _SOURCES: ClassVar[Mapping[str, str]] = {
        "models.py": "class FlextInfraModels: pass\nm = FlextInfraModels\n",
        "protocols.py": (
            "from flext_cli import FlextCliProtocols\n"
            "class FlextInfraProtocols(FlextCliProtocols): pass\n"
            "p = FlextInfraProtocols\n"
        ),
        "_models/payload.py": (
            "from __future__ import annotations\n"
            "from abc import abstractmethod\n"
            "from typing import override\n"
            "from pydantic import BaseModel\n"
            "class Base:\n"
            "    @abstractmethod\n"
            "    def read(self) -> str:\n"
            "        raise NotImplementedError\n"
            "class Child(Base, BaseModel):\n"
            "    name: str\n"
            "    @override\n"
            "    def read(self) -> str:\n"
            "        return self.name\n"
        ),
    }

    @staticmethod
    def test_override_method_is_projected_once_without_decorator(
        tmp_path: Path,
    ) -> None:
        """The Protocol keeps the overridden method and drops @override."""
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path, project_name="flext-infra", package_name="flext_infra"
        )
        for relative, source in TestsModelProtocolOverride._SOURCES.items():
            path = package / relative
            tm.ok(u.Cli.ensure_dir(path.parent))
            tm.ok(u.Cli.atomic_write_text_file(path, source))

        with u.Infra.facade_source_project(root) as binding:
            planned = tm.ok(
                u.Infra.protocol_model_sources_from_source(root, binding[0])
            )

        generated = planned[(package / "_protocols" / "payload.py").relative_to(root)]
        holder = ast.parse(generated)
        children = [
            node
            for node in ast.walk(holder)
            if isinstance(node, ast.ClassDef) and node.name == "Child"
        ]
        tm.that(len(children), eq=1)
        methods = [
            method
            for method in children[0].body
            if isinstance(method, ast.FunctionDef) and method.name == "read"
        ]
        tm.that(len(methods), eq=1)
        tm.that(methods[0].decorator_list, eq=[])
