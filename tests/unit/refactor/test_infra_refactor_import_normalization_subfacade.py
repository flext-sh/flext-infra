"""Only a generated subfacade imports inside a function, from its own subfolder.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from tests import FlextInfraTestRunner, c, tm, u
from tests.unit.refactor.import_normalization_support import (
    TestsFlextInfraRefactorImportNormalizationSupport,
)

pytestmark = FlextInfraTestRunner.nodes.mark.slow

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraRefactorImportNormalizationSubfacade(
    TestsFlextInfraRefactorImportNormalizationSupport,
):
    """Observe the authorized form and its refusals through the public engine."""

    OWN = "from demo_pkg._utilities._xlsx import DemoSheet"
    SIBLING = "from demo_pkg._utilities._docx import DemoPage"
    NESTED = "from demo_pkg._utilities._xlsx._cell import DemoCell"
    THIRD_PARTY = "from decimal import Decimal"

    @classmethod
    def _domains(cls, tmp_path: Path) -> tuple[Path, Path]:
        """Add private domains with lazy initializers to the demo package.

        Returns:
            The project root and the ``_utilities`` family directory.

        """
        project, package = cls._project(tmp_path)
        family = package / "_utilities"
        for domain, name in (
            ("_xlsx", "DemoSheet"),
            ("_xlsx/_cell", "DemoCell"),
            ("_docx", "DemoPage"),
        ):
            cls._lazy_init(family / domain, {name: ".render"})
            (family / domain / "render.py").write_text(
                f"class {name}:\n    pass\n\n\n__all__ = [{name!r}]\n",
                encoding=c.DEFAULT_ENCODING,
            )
        return project, family

    @staticmethod
    def _module(statement: str, name: str) -> str:
        """Render one generated module whose only function imports and reads one name.

        Returns:
            The module source.

        """
        return (
            f"{c.Infra.AUTOGEN_HEADER}\n"
            "from __future__ import annotations\n\n\n"
            "class DemoFacade:\n"
            "    @staticmethod\n"
            "    def render() -> object:\n"
            f"        {statement}\n\n"
            f"        return {name}()\n\n\n"
            '__all__: list[str] = ["DemoFacade"]\n'
        )

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_subfacade_keeps_the_import_of_its_own_subfolder(
        cls, tmp_path: Path
    ) -> None:
        """The authorized form is already canonical, so nothing is rewritten."""
        project, family = cls._domains(tmp_path)
        source = cls._module(cls.OWN, "DemoSheet")

        normalized = u.Infra.normalize_import_source(
            project_root=project, file_path=family / "xlsx.py", source=source
        )

        tm.ok(normalized, eq=source)

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_method_of_a_nested_class_keeps_the_import(cls, tmp_path: Path) -> None:
        """The authorization covers every method a generated subfacade declares."""
        project, family = cls._domains(tmp_path)
        source = (
            f"{c.Infra.AUTOGEN_HEADER}\n"
            "from __future__ import annotations\n\n\n"
            "class DemoFacade:\n"
            "    class Sheet:\n"
            "        def __new__(cls) -> object:\n"
            f"            {cls.OWN}\n\n"
            "            return DemoSheet()\n\n\n"
            '__all__: list[str] = ["DemoFacade"]\n'
        )

        normalized = u.Infra.normalize_import_source(
            project_root=project, file_path=family / "xlsx.py", source=source
        )

        tm.ok(normalized, eq=source)

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_every_family_keeps_the_import_of_its_own_subfolder(
        cls, tmp_path: Path
    ) -> None:
        """The authorization names every private family, not only utilities."""
        project, family = cls._domains(tmp_path)
        models = family.with_name("_models")
        cls._lazy_init(models / "_xlsx", {"DemoSheet": ".render"})
        (models / "_xlsx/render.py").write_text(
            'class DemoSheet:\n    pass\n\n\n__all__ = ["DemoSheet"]\n',
            encoding=c.DEFAULT_ENCODING,
        )
        source = cls._module(cls.OWN.replace("_utilities", "_models"), "DemoSheet")

        normalized = u.Infra.normalize_import_source(
            project_root=project, file_path=models / "xlsx.py", source=source
        )

        tm.ok(normalized, eq=source)

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_typing_twin_of_the_inline_import_stays_under_its_guard(
        cls, tmp_path: Path
    ) -> None:
        """A name annotated under the guard never pulls the subfolder to the top."""
        project, family = cls._domains(tmp_path)
        source = (
            cls
            ._module(cls.OWN, "DemoSheet")
            .replace(
                "annotations\n\n\n",
                "annotations\n\nfrom typing import TYPE_CHECKING\n\n"
                f"if TYPE_CHECKING:\n    {cls.OWN}\n\n\n",
            )
            .replace("-> object", "-> DemoSheet")
        )

        normalized = u.Infra.normalize_import_source(
            project_root=project, file_path=family / "xlsx.py", source=source
        )

        tm.ok(normalized, eq=source)

    @classmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("module", "statement", "name"),
        [
            ("xlsx.py", SIBLING, "DemoPage"),
            ("xlsx.py", THIRD_PARTY, "Decimal"),
            ("helper.py", OWN, "DemoSheet"),
            ("_xlsx/other.py", OWN, "DemoSheet"),
            ("_xlsx/cell.py", NESTED, "DemoCell"),
        ],
        ids=[
            "sibling-subfolder",
            "library",
            "other-module",
            "inside-the-subfolder",
            "nested-subfolder",
        ],
    )
    @FlextInfraTestRunner.nodes.mark.slow
    def test_every_other_inline_import_is_hoisted(
        cls, tmp_path: Path, module: str, statement: str, name: str
    ) -> None:
        """Outside the authorized form an import leaves the function."""
        project, family = cls._domains(tmp_path)

        rewritten = cls._normalize(
            project, family / module, cls._module(statement, name)
        )

        tm.that(rewritten, lacks=f"        {statement}")
        tm.that(rewritten, has=f"\n{statement.partition(' import ')[0]}")

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_authored_module_beside_a_subfolder_is_hoisted(
        cls, tmp_path: Path
    ) -> None:
        """The place alone authorizes nothing: only the generator writes the form."""
        project, family = cls._domains(tmp_path)
        source = cls._module(cls.OWN, "DemoSheet").removeprefix(
            f"{c.Infra.AUTOGEN_HEADER}\n"
        )

        rewritten = cls._normalize(project, family / "xlsx.py", source)

        tm.that(rewritten, lacks=f"        {cls.OWN}")
        tm.that(rewritten, has=f"\n{cls.OWN}")


__all__: list[str] = ["TestsFlextInfraRefactorImportNormalizationSubfacade"]
