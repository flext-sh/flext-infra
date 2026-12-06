"""Behavioral contracts for removing one module export.

Copyright (c) 2026 Datacosmos. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from tests import c, tm, u


class TestsFlextInfraModuleAllEntry:
    """Preserve export declarations while rejecting incomplete assignments."""

    @staticmethod
    @c.Tests.MARK.parametrize(
        ("source", "expected"),
        [
            (
                '__all__ = ["alpha", "beta"]\n',
                '__all__ = ["alpha"]\n',
            ),
            (
                '__all__\t: list[str]  =\t["alpha", "beta"]  # exports\n',
                '__all__\t: list[str]  =\t["alpha"]  # exports\n',
            ),
            (
                '__all__: list[str] = [\n    "alpha",\n    "beta",\n]\n',
                '__all__: list[str] = [\n    "alpha",\n]\n',
            ),
            (
                '__all__: list[str] = ["beta"]\n',
                "__all__: list[str] = []\n",
            ),
        ],
    )
    def test_removal_preserves_declaration_layout(
        source: str, expected: str
    ) -> None:
        """The public rewrite preserves annotations, spacing and comments."""
        tm.that(u.Infra.strip_module_all_entry(source, "beta"), eq=expected)

    @staticmethod
    def test_incomplete_annotation_keeps_later_exports() -> None:
        """A long incomplete declaration cannot consume a later assignment."""
        prefix = "__all__: list[str]" + " " * 1_048_576 + "\n"
        source = prefix + '__all__ = ["alpha", "beta"]\n'

        rewritten = u.Infra.strip_module_all_entry(source, "beta")

        tm.that(rewritten, eq=prefix + '__all__ = ["alpha"]\n')
