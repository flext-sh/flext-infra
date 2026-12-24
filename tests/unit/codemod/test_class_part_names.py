"""Behavior tests for the numbered class name law.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra.codemod import FlextInfraCodemodClassPartNames
from tests import tm


class TestsFlextInfraCodemodClassPartNames:
    """A split number never names a class, wherever the class is declared."""

    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "folder", ["src/demo", "tests/unit", "examples"]
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "name", ["DemoPart01", "DemoPart2Mixin", "DemoPart_03", "demo_part_04"]
    )
    @staticmethod
    def test_numbered_split_class_is_refused_where_it_stands(
        folder: str, name: str
    ) -> None:
        """The finding carries the path, the line and the offending name."""
        path = Path(folder) / "demo.py"

        findings = FlextInfraCodemodClassPartNames.class_part_name_findings({
            path: f"VALUE = 1\n\n\nclass {name}:\n    pass\n"
        })

        tm.that(len(findings), eq=1)
        tm.that(findings[0].startswith(f"{path}:4: class `{name}`"), eq=True)

    @staticmethod
    def test_every_offender_is_reported_in_one_run_even_when_nested() -> None:
        """Files and nested declarations are reported together, in order."""
        findings = FlextInfraCodemodClassPartNames.class_part_name_findings({
            Path("src/b.py"): "class BPart01:\n    pass\n",
            Path("src/a.py"): "class A:\n    class InnerPart02:\n        pass\n",
        })

        tm.that(
            [finding.split(": class")[0] for finding in findings],
            eq=["src/a.py:2", "src/b.py:1"],
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "name", ["Sha256", "OAuth2Client", "Pydantic2", "Partition1", "DemoPart"]
    )
    @staticmethod
    def test_a_number_of_the_domain_name_conforms(name: str) -> None:
        """Only the split marker is refused, never a number the domain owns."""
        source = f'class {name}:\n    TEXT = "class FakePart01:"\n'

        tm.that(
            FlextInfraCodemodClassPartNames.class_part_name_findings({
                Path("src/demo.py"): source
            }),
            eq=(),
        )
