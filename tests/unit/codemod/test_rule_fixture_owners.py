"""Only ast-grep rules own ast-grep fixtures and the ast-grep projection.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import tempfile
from pathlib import Path

import flext_infra
from tests import tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraRuleFixtureOwners:
    """The fixture validator and the native scan receive ast-grep rules only."""

    @staticmethod
    def test_native_contract_rules_own_no_ast_grep_surface() -> None:
        """A Rope contract document never enters the ast-grep projection."""
        owner = Path(__file__).resolve().parents[3]
        with u.Infra.codemod_workspace_snapshot(owner) as snapshot:
            plan = u.Infra.codemod_rule_plan(snapshot).unwrap()
        native_rules = tuple(
            rule for rule in plan.rules if rule.native_contract is not None
        )
        native_resources = frozenset(rule.resource for rule in native_rules)
        native_ids = frozenset(rule.id for rule in native_rules)
        tm.that(native_rules, empty=False)
        tm.that(
            frozenset(u.Infra.codemod_fixture_resources(plan)) & native_resources,
            eq=frozenset(),
        )
        tm.that(
            [rule.id for rule in native_rules if u.Infra.codemod_native_eligible(rule)],
            eq=[],
        )
        with tempfile.TemporaryDirectory() as scratch:
            ruleset = u.Infra.codemod_stage_scan_ruleset(plan, Path(scratch) / "stage")
        tm.that(frozenset(ruleset.rule_ids) & native_ids, eq=frozenset())
