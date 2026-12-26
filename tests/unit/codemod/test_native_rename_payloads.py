"""A native rename follows the declaration, never a string spelled like it.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from tests import (
    FlextInfraCodemodSemanticApply,
    FlextInfraTestRunner,
    c,
    infra,
    m,
    tm,
    u,
)

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraNativeRenamePayloads:
    """Payloads keep their bytes while names, exports and quoted types move."""

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_only_strings_that_name_the_declaration_are_renamed(
        tmp_path: Path,
    ) -> None:
        """A runtime value equal to the retired name is data, not a reference."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        u.Tests.provision_checkout(root)
        u.Tests.provision_runtime_environment(root)
        source = package / "service.py"
        source.write_text(
            '"""Own one value."""\n\n'
            "from __future__ import annotations\n\n"
            "from typing import cast\n\n\n"
            "class Retired:\n"
            '    """Hold one value."""\n\n'
            '    label = "Retired"\n'
            '    prose = f"the Retired {label}"\n\n'
            '    def same(self, other: "Retired") -> "Retired":\n'
            '        """Return the other value."""\n'
            '        return cast("Retired", other)\n\n\n'
            'KEYS = {"Retired": 1, "é Retired": 2}\n'
            '__all__: list[str] = ["KEYS", "Retired"]\n',
            encoding=c.DEFAULT_ENCODING,
        )
        with infra.rope_workspace(root) as workspace:
            artifact = tm.ok(
                FlextInfraCodemodSemanticApply.build_rename_plan(
                    root,
                    workspace,
                    m.Infra.SemanticRenameSelections(
                        decisions=(
                            m.Infra.SemanticRenameSelection(
                                qualified_name=f"{package.name}.service.Retired",
                                replacement_name="Current",
                                reason="Reviewed domain name",
                            ),
                        ),
                    ),
                )
            )
        renamed = tm.not_none(artifact.candidate.updates[source])
        for payload in (
            'label = "Retired"',
            'f"the Retired {label}"',
            '{"Retired": 1, "é Retired": 2}',
        ):
            tm.that(renamed, has=payload)
        for reference in (
            "class Current:",
            'other: "Current") -> "Current":',
            'cast("Current", other)',
            '["KEYS", "Current"]',
        ):
            tm.that(renamed, has=reference)
