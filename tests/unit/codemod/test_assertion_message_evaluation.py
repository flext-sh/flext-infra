"""Preserve native assertion behavior through physical Python consumers.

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


class TestsFlextInfraAssertionMessageEvaluation:
    """Membership and messages retain Python's observable behavior."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_rewrite_preserves_lazy_message_evaluation(
        fixture_tree: p.Tests.FixtureTree,
    ) -> None:
        """Compare evaluation counts and failure text before and after rewriting."""
        scenario = fixture_tree("assertion-message-evaluation")
        path = scenario / "input.py"
        source = path.read_text(encoding=c.DEFAULT_ENCODING)
        expected: dict[str, tuple[int, int, str]] = {
            "f-string": (0, 1, "failure: recorded detail"),
            "F-string": (0, 1, "failure: recorded detail"),
            "literal": (0, 0, "literal message"),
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

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_membership_preserves_native_behavior(
        fixture_tree: p.Tests.FixtureTree,
    ) -> None:
        """Compare operands, containment, exceptions and messages with Python."""
        scenario = fixture_tree("assertion-membership")
        path = scenario / "input.py"
        source = path.read_text(encoding=c.DEFAULT_ENCODING)
        expected = runpy.run_path(str(path))["evidence"]
        tm.that(
            expected["contains-effects"],
            eq=("ok", ("left", "right"), "()", False),
        )
        tm.that(
            expected["both-raise"],
            eq=("LookupError", ("left",), "('left',)", False),
        )

        updated, changes = u.Infra.rewrite_test_assertions(source)
        tm.that(changes, empty=False)
        path.write_text(updated, encoding=c.DEFAULT_ENCODING)
        tm.that(runpy.run_path(str(path))["evidence"], eq=expected)
        repeated, repeated_changes = u.Infra.rewrite_test_assertions(updated)
        tm.that(repeated, eq=updated)
        tm.that(repeated_changes, empty=True)
