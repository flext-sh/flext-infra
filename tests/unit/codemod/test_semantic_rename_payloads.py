"""A native rename moves references and never the data that only spells them.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from tests import (
    FlextInfraCodemodSemanticApply,
    FlextInfraTestRunner,
    c,
    infra,
    m,
    tm,
    u,
)

pytestmark = FlextInfraTestRunner.nodes.mark.slow

_OWNER = '''"""Owner of one class and one function that data also spells."""

from __future__ import annotations


class Provider:
    """One provider."""


def note() -> str:
    """Return data that spells this function."""
    return "note"


TABLE = {{"Provider": {provider}, "note": {note}}}
QUOTED: "type[{provider}]" = {provider}
__all__ = ["QUOTED", "TABLE", "{provider}", "{note}"]
'''


class TestsFlextInfraSemanticRenamePayloads:
    """The rename plan edits references by identity, not strings by spelling."""

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("retired", "current"), [("Provider", "Supplier"), ("note", "remark")]
    )
    def test_equal_strings_keep_their_value(
        tmp_path: Path, retired: str, current: str
    ) -> None:
        """Keys and returned strings stay; exports and quoted types follow."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        u.Tests.provision_checkout(root)
        u.Tests.provision_runtime_environment(root)
        owner = package / "owner.py"
        source = _OWNER.format(provider="Provider", note="note")
        tm.ok(u.Cli.atomic_write_text_file(owner, source))
        with infra.rope_workspace(root) as workspace:
            artifact = tm.ok(
                FlextInfraCodemodSemanticApply.build_rename_plan(
                    root,
                    workspace,
                    m.Infra.SemanticRenameSelections(
                        decisions=(
                            m.Infra.SemanticRenameSelection(
                                qualified_name=f"{package.name}.owner.{retired}",
                                replacement_name=current,
                                reason="Rename the declaration and keep its data",
                            ),
                        )
                    ),
                )
            )
            plan = root / "rename.artifact"
            tm.ok(u.Cli.atomic_write_text_file(plan, artifact.model_dump_json()))
            tm.ok(
                FlextInfraCodemodSemanticApply.consume_rename_plan(
                    m.Infra.ModCommand(repository_root=root, rename_plan=plan),
                    workspace,
                )
            )
        names = {"Provider": "Provider", "note": "note", retired: current}
        expected = _OWNER.format(provider=names["Provider"], note=names["note"])
        for declaration in ("class ", "def "):
            expected = expected.replace(
                f"{declaration}{retired}", f"{declaration}{current}"
            )
        tm.that(owner.read_text(encoding=c.DEFAULT_ENCODING), eq=expected)
