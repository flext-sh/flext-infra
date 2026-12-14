"""A native-export wrapper and the value it republishes are one identity.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from tests import tm, u


class TestsFlextInfraNativeExportIdentity:
    """Compare declared and consumed facade members through the Rope boundary."""

    @staticmethod
    def test_declared_wrapper_matches_consumed_member_identity(
        tmp_path: Path,
    ) -> None:
        """A declaration republishes the identity a consumer's spelling names."""
        sources = {
            "native.py": "def build() -> None: ...\ndef other() -> None: ...\n",
            "facade.py": (
                "from flext_core.flextlazy_native_export import "
                "FlextTypingNativeExport\n"
                "from native import build, other\n"
                "class Facade:\n"
                "    Build = FlextTypingNativeExport(build)\n"
                "    Other = FlextTypingNativeExport(other)\n"
            ),
            "consumer.py": "from facade import Facade\n",
        }
        for name, text in sources.items():
            (tmp_path / name).write_text(text, encoding="utf-8")
        with u.Infra.open_project(tmp_path) as project:
            module = u.Infra.resolve_pymodule(
                project, project.get_resource("consumer.py")
            )
            scope = tm.not_none(module.get_scope())
            declared = u.Infra.qualified_name(project, "facade.Facade.Build")
            republished = u.Infra.republished_name(declared)
            consumed = tm.not_none(u.Infra.expression_name(scope, "Facade.Build"))
            other = tm.not_none(u.Infra.expression_name(scope, "Facade.Other"))
            tm.ok(u.Infra.same_name(republished, consumed))
            tm.ok(u.Infra.same_name(consumed, republished))
            tm.fail(u.Infra.same_name(republished, other))
            tm.fail(u.Infra.same_name(declared, consumed))
