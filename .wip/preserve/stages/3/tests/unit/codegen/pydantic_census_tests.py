"""Public behavior of the Pydantic census owner over one real Rope workspace.

The census classifies the authenticated inventory; this test proves the
classification rows and the delegated projector parity surface without
building a second inventory or parser.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from tests import FlextInfraRopeWorkspace, FlextInfraTestRunner, c, tm, u

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraPydanticCensus:
    """Validate the Pydantic census rows through the public owners."""

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_census_classifies_models_enums_and_full_domain_literals(
        tmp_path: Path,
    ) -> None:
        """Preset models, StrEnum owners and full-domain literals stay typed."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        path = package / "sample.py"
        source = (
            "from enum import StrEnum\n"
            "from typing import Literal\n"
            "from flext_infra import m\n"
            "\n"
            "class Sample(m.BaseModel):\n"
            '    flag: Literal["a", "b"] = "a"\n'
            "\n"
            "class Colour(StrEnum):\n"
            '    RED = "red"\n'
        )
        path.write_text(source, encoding=c.DEFAULT_ENCODING)
        with FlextInfraRopeWorkspace.open_workspace(root) as workspace:
            census = u.Infra.pydantic_census(
                workspace,
                sources={path: source},
            )
        tm.that(tuple(row.name for row in census.models), eq=("Sample",))
        tm.that(tuple(row.name for row in census.enums), eq=("Colour",))
        tm.that(len(census.literals), eq=1)
        tm.that(
            census.literals[0].kind,
            eq=c.Infra.PydanticLiteralKind.FULL_DOMAIN,
        )
        tm.that(census.literals[0].values, eq=("a", "b"))
        tm.that(census.parity, eq=())

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_census_takes_only_the_model_base_as_preset(
        tmp_path: Path,
    ) -> None:
        """A base of the model family is a preset; a domain model is not."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        path = package / "sample.py"
        source = (
            "from flext_infra import m\n"
            "\n"
            "class Preset(m.Infra.FrozenArbitrary):\n"
            '    """Reads a preset."""\n'
            "\n"
            "class Domain(m.Infra.Issue):\n"
            '    """Extends a domain model."""\n'
        )
        path.write_text(source, encoding=c.DEFAULT_ENCODING)
        with FlextInfraRopeWorkspace.open_workspace(root) as workspace:
            census = u.Infra.pydantic_census(workspace, sources={path: source})
        tm.that(
            tuple((row.name, row.preset) for row in census.models),
            eq=(("Preset", "FrozenArbitrary"),),
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_census_reports_every_model_rebuild_call(
        tmp_path: Path,
    ) -> None:
        """A rebuild call is a row; a string or comment naming it is not."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        path = package / "sample.py"
        source = (
            "from flext_infra import m\n"
            "\n"
            "class Sample(m.BaseModel):\n"
            "    flag: bool = False\n"
            "\n"
            "Sample.model_rebuild()\n"
            'note = "Sample.model_rebuild()"\n'
        )
        path.write_text(source, encoding=c.DEFAULT_ENCODING)
        with FlextInfraRopeWorkspace.open_workspace(root) as workspace:
            census = u.Infra.pydantic_census(
                workspace,
                sources={path: source},
            )
        tm.that(len(census.rebuilds), eq=1)
        tm.that(census.rebuilds[0].line, eq=6)
        tm.that(census.rebuilds[0].file_path, eq=path)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_census_classifies_described_and_bare_fields(
        tmp_path: Path,
    ) -> None:
        """Field metadata carrying a description is distinguished from a bare field."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        path = package / "sample.py"
        source = (
            "from flext_infra import m\n"
            "\n"
            "class Sample(m.BaseModel):\n"
            '    described: int = m.Field(0, description="Counted")\n'
            "    bare: str = ''\n"
        )
        path.write_text(source, encoding=c.DEFAULT_ENCODING)
        with FlextInfraRopeWorkspace.open_workspace(root) as workspace:
            census = u.Infra.pydantic_census(
                workspace,
                sources={path: source},
            )
        by_name = {row.name: row for row in census.fields}
        tm.that(by_name["described"].described, eq=True)
        tm.that(by_name["described"].owner, eq="Sample")
        tm.that(by_name["bare"].described, eq=False)
        tm.that(by_name["bare"].annotation, eq="str")
