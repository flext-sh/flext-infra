"""Behavioral contracts for removing one module export.

Copyright (c) 2026 Datacosmos. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import flext_infra
from tests import c, p, tm, u

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraModuleAllEntry:
    """Preserve export declarations while rejecting incomplete assignments."""

    SCENARIO = "module-all-entry"

    @classmethod
    def _scenario_sources(
        cls,
        fixture_tree: p.Tests.FixtureTree,
        tmp_path: Path,
        case: str,
    ) -> tuple[str, str]:
        """Read the original source and expected rewrite from physical fixtures.

        Returns:
            The source and expected text, including their original whitespace.

        """
        scenarios = fixture_tree(cls.SCENARIO, destination=tmp_path / "scenarios")
        scenario = scenarios / case
        return (
            (scenario / "source.py").read_text(encoding=c.DEFAULT_ENCODING),
            (scenario / "expected.py").read_text(encoding=c.DEFAULT_ENCODING),
        )

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "case",
        ("plain", "annotated-spacing", "multiline", "last-export"),
    )
    def test_removal_preserves_declaration_layout(
        cls,
        fixture_tree: p.Tests.FixtureTree,
        tmp_path: Path,
        case: str,
    ) -> None:
        """The public rewrite preserves annotations, spacing and comments."""
        source, expected = cls._scenario_sources(fixture_tree, tmp_path, case)

        tm.that(u.Infra.strip_module_all_entry(source, "beta"), eq=expected)

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_incomplete_annotation_keeps_later_exports(
        cls,
        fixture_tree: p.Tests.FixtureTree,
        tmp_path: Path,
    ) -> None:
        """A long incomplete declaration cannot consume a later assignment."""
        source, expected = cls._scenario_sources(
            fixture_tree,
            tmp_path,
            "incomplete-annotation",
        )
        first_line = source.splitlines()[0]
        tm.that(len(first_line) - len(first_line.rstrip(" ")), eq=1_048_576)

        rewritten = u.Infra.strip_module_all_entry(source, "beta")

        tm.that(rewritten, eq=expected)
