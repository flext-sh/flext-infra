"""The import law leaves only generated calls with an import in the method.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from tests import FlextInfraTestRunner, tm, u
from tests.unit.refactor.import_normalization_support import (
    TestsFlextInfraRefactorImportNormalizationSupport,
)

if TYPE_CHECKING:
    from pathlib import Path


_OWN = "from demo_pkg._utilities._sheet import DemoPart"
_CALL = (
    "    @staticmethod\n"
    "    def run() -> object:\n"
    "        {}\n\n"
    "        part = DemoPart\n"
    "        return part.run()\n"
)


class TestsFlextInfraGeneratedCallImports(
    TestsFlextInfraRefactorImportNormalizationSupport
):
    """Tell the call a generator wrote from an import an author wrote."""

    @classmethod
    def _kept(cls, tmp_path: Path, imported: str, method: str) -> bool:
        """Normalize a subfacade and tell whether its import stays inline.

        Returns:
            True when the import is still inside the method.

        """
        project, package = cls._project(tmp_path)
        cls._lazy_init(package / "_utilities" / "_sheet", {"DemoPart": ".part"})
        cls._lazy_init(package / "_utilities" / "_other", {"DemoOther": ".part"})
        normalized = tm.ok(
            u.Infra.normalize_import_source(
                project_root=project,
                file_path=package / "_utilities" / "sheet.py",
                source=(
                    "from __future__ import annotations\n\n\n"
                    f"class DemoSheet:\n{method.format(imported)}"
                ),
            )
        )
        inline = f"        {imported}\n" in normalized
        tm.that(f"\n{imported}\n" in normalized, eq=not inline)
        return inline

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "method",
        [
            _CALL,
            _CALL.replace("        {}", '        """Run it."""\n        {}'),
            _CALL.replace("return part", "part"),
        ],
        ids=["bare", "documented", "silent"],
    )
    def test_a_generated_call_keeps_its_import(
        self, tmp_path: Path, method: str
    ) -> None:
        """The domain opens only when its operation is called."""
        tm.that(self._kept(tmp_path, _OWN, method), eq=True)

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("imported", "method"),
        [
            (_OWN, _CALL.replace("part.run()", "part.other()")),
            (_OWN, _CALL.replace("part.run()", "(part, 1)")),
            (_OWN, _CALL.replace("part.run()", "part.run().strip()")),
            (_OWN, _CALL.replace("return part.run()", "part.run()\n        return 3")),
            (_OWN, _CALL.replace("        {}", "        print(1)\n        {}")),
            (_OWN, _CALL.replace("def run", "async def run")),
            (_OWN, _CALL.replace("static", "class").replace("()", "(cls)", 1)),
            (_OWN, _CALL.replace("    @staticmethod\n    def run", "    def run")),
            (
                "from demo_pkg._utilities._other import DemoOther",
                _CALL.replace("DemoPart", "DemoOther"),
            ),
            ("import decimal", _CALL.replace("DemoPart", "decimal")),
        ],
        ids=[
            "other-operation",
            "other-value",
            "chained",
            "statement-after",
            "statement-before",
            "async",
            "classmethod",
            "instance",
            "other-domain",
            "library",
        ],
    )
    def test_an_authored_import_moves_to_the_top(
        self, tmp_path: Path, imported: str, method: str
    ) -> None:
        """Ruff exempts a whole folder; this law still moves authored imports."""
        tm.that(self._kept(tmp_path, imported, method), eq=False)


__all__: list[str] = ["TestsFlextInfraGeneratedCallImports"]
