"""Preserve public assertion rewrites through physical Python consumers.

Copyright (c) 2026 Datacosmos. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import runpy
from typing import TYPE_CHECKING

import flext_infra
from tests import c, tm, u

if TYPE_CHECKING:
    from tests import p


class TestsFlextInfraAssertionWalrusBindings:
    """Coincidental text cannot change the native binding of a consumer."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_rewrite_preserves_native_binding_scopes(
        fixture_tree: p.Tests.FixtureTree,
    ) -> None:
        """Execute the real input and rewritten file against a known oracle."""
        scenario = fixture_tree("assertion-walrus-bindings")
        path = scenario / "input.py"
        source = path.read_text(encoding=c.DEFAULT_ENCODING)
        expected: dict[str, tuple[int, ...]] = {
            "message": (1, 1),
            "comment": (1, 1),
            "walrus": (2, 1),
            "comprehension": (3, 3, 1),
            "lambda": (1, 4, 5, 1),
            "nested": (1, 6, 1),
        }
        tm.that(runpy.run_path(str(path))["evidence"], eq=expected)

        updated, changes = u.Infra.rewrite_test_assertions(source)
        tm.that(changes, empty=False)
        path.write_text(updated, encoding=c.DEFAULT_ENCODING)
        tm.that(runpy.run_path(str(path))["evidence"], eq=expected)
        tm.that(
            updated,
            eq=(scenario / "expected.py").read_text(encoding=c.DEFAULT_ENCODING),
        )
