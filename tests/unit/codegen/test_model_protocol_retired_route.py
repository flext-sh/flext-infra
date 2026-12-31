"""A displaced authored Protocol never owns a projected model route.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from tests import FlextInfraTestRunner, c, tm, u

pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsModelProtocolRetiredRoute:
    """Route election when the projection retires a same-named authored port."""

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_retired_authored_protocol_never_owns_a_projected_annotation(
        tmp_path: Path,
    ) -> None:
        """A displaced same-named authored Protocol yields its route to the model."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        stem = u.derive_class_stem(package.name.replace("_", "-"))
        plugin_owner = f"{stem}ProtocolsPlugin"
        payload_owner = f"{stem}ProtocolsPayload"
        sources = {
            package / "models.py": (
                f"from {package.name}._models.payload import {stem}ModelsPayload\n"
                f"class {stem}Models({stem}ModelsPayload): pass\n"
                f"m = {stem}Models\n__all__ = ['{stem}Models', 'm']\n"
            ),
            package / "protocols.py": (
                f"from {package.name}._protocols.plugin import {plugin_owner}\n"
                f"class {stem}Protocols({plugin_owner}): pass\n"
                f"p = {stem}Protocols\n__all__ = ['{stem}Protocols', 'p']\n"
            ),
            package / "_protocols" / "plugin.py": (
                "from typing import Protocol, runtime_checkable\n"
                f"class {plugin_owner}:\n"
                "    @runtime_checkable\n"
                "    class Validation(Protocol):\n"
                "        def validate_plugin(self, name: str) -> bool: ...\n"
                "    @runtime_checkable\n"
                "    class Loader(Protocol):\n"
                "        def load(self, name: str) -> bool: ...\n"
                f"__all__ = ['{plugin_owner}']\n"
            ),
            package / "_models" / "payload.py": (
                "from __future__ import annotations\n"
                "from pydantic import BaseModel\n"
                f"class {stem}ModelsPayload:\n"
                "    class Validation(BaseModel):\n"
                "        max_length: int\n"
                "    class Root(BaseModel):\n"
                f"        validation: {stem}ModelsPayload.Validation\n"
            ),
        }
        for path, source in sources.items():
            tm.ok(u.Cli.ensure_dir(path.parent))
            tm.ok(
                u.Cli.atomic_write_text_file(
                    path, source, durability=c.Cli.WriteDurability.SCRATCH
                )
            )
        with u.Infra.facade_source_project(root) as binding:
            projected = tm.ok(
                u.Infra.protocol_model_sources_from_source(root, binding[0])
            )
        payload = projected[(package / "_protocols" / "payload.py").relative_to(root)]
        tm.that(payload, has=f"-> {payload_owner}.Validation:")
        tm.that(payload, lacks=f"{plugin_owner}.Validation")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_stale_base_order_still_retires_the_authored_protocol(
        tmp_path: Path,
    ) -> None:
        """A part listed before its heir does not stop the projection."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        stem = u.derive_class_stem(package.name.replace("_", "-"))
        part = f"{stem}ProtocolsPart"
        heir = f"{stem}ProtocolsHeir"
        payload_owner = f"{stem}ProtocolsPayload"
        sources = {
            package / "models.py": (
                f"from {package.name}._models.payload import {stem}ModelsPayload\n"
                f"class {stem}Models:\n"
                f"    class Sample({stem}ModelsPayload): pass\n"
                f"m = {stem}Models\n__all__ = ['{stem}Models', 'm']\n"
            ),
            package / "protocols.py": (
                f"from {package.name}._protocols.heir import {heir}\n"
                f"from {package.name}._protocols.part import {part}\n"
                f"class {stem}Protocols:\n"
                f"    class Sample({part}, {heir}): pass\n"
                f"p = {stem}Protocols\n__all__ = ['{stem}Protocols', 'p']\n"
            ),
            package / "_protocols" / "part.py": (
                "from typing import Protocol, runtime_checkable\n"
                f"class {part}:\n"
                "    @runtime_checkable\n"
                "    class Validation(Protocol):\n"
                "        def validate_plugin(self, name: str) -> bool: ...\n"
                f"__all__ = ['{part}']\n"
            ),
            package / "_protocols" / "heir.py": (
                f"from {package.name}._protocols.part import {part}\n"
                f"class {heir}({part}): pass\n"
                f"__all__ = ['{heir}']\n"
            ),
            package / "_models" / "payload.py": (
                "from __future__ import annotations\n"
                "from pydantic import BaseModel\n"
                f"class {stem}ModelsPayload:\n"
                "    class Validation(BaseModel):\n"
                "        max_length: int\n"
                "    class Root(BaseModel):\n"
                f"        validation: {stem}ModelsPayload.Validation\n"
            ),
        }
        for path, source in sources.items():
            tm.ok(u.Cli.ensure_dir(path.parent))
            tm.ok(
                u.Cli.atomic_write_text_file(
                    path, source, durability=c.Cli.WriteDurability.SCRATCH
                )
            )
        with u.Infra.facade_source_project(root) as binding:
            projected = tm.ok(
                u.Infra.protocol_model_sources_from_source(root, binding[0])
            )
        payload = projected[(package / "_protocols" / "payload.py").relative_to(root)]
        tm.that(payload, has=f"-> {payload_owner}.Validation:")
        retired = projected[(package / "_protocols" / "part.py").relative_to(root)]
        tm.that(retired, lacks="validate_plugin")
