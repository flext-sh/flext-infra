"""Preserve membership semantics through the public assertion rewriter.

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


class TestsFlextInfraAssertionMembershipEvaluation:
    """Observe original and rewritten Python, including effects before failure."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_rewrite_preserves_membership_evaluation(
        fixture_tree: p.Tests.FixtureTree,
    ) -> None:
        """Keep operand order, native truth, lazy messages and walrus bindings."""
        scenario = fixture_tree("assertion-membership-evaluation")
        path = scenario / "input.py"
        source = path.read_text(encoding=c.DEFAULT_ENCODING)
        original = runpy.run_path(str(path))["evidence"]
        tm.that(len(original), eq=24)
        truth = ("left", "right", "contains:7", "truth")
        for operator, passing, failing in (("in", True, False), ("not in", False, True)):
            for failure in ("none", "message"):
                tm.that(
                    original[f"{operator}/{passing}/{failure}"],
                    eq=((*truth, "binding:7"), ("passed", "")),
                )
            tm.that(
                original[f"{operator}/{failing}/none"],
                eq=(
                    (*truth, "message", "binding:7"),
                    ("AssertionError", "membership failure"),
                ),
            )
            tm.that(
                original[f"{operator}/{failing}/message"],
                eq=((*truth, "message", "binding:7"), ("LookupError", "message")),
            )
            for failure, prefix, binding in (
                ("left", ("left",), -1),
                ("right", ("left", "right"), 7),
                ("contains", ("left", "right", "contains:7"), 7),
                ("truth", truth, 7),
            ):
                for contained in (True, False):
                    tm.that(
                        original[f"{operator}/{contained}/{failure}"],
                        eq=((*prefix, f"binding:{binding}"), ("LookupError", failure)),
                    )

        updated, changes = u.Infra.rewrite_test_assertions(source)
        tm.that(changes, empty=False)
        tm.that(updated, lacks="assert ")
        path.write_text(updated, encoding=c.DEFAULT_ENCODING)
        tm.that(runpy.run_path(str(path))["evidence"], eq=original)
        repeated, repeated_changes = u.Infra.rewrite_test_assertions(updated)
        tm.that(repeated, eq=updated)
        tm.that(repeated_changes, empty=True)
