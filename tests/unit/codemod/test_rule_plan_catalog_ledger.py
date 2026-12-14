"""Compositions sharing one catalog ledger elect from one catalog read.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import flext_infra
from tests import c, p, t, tm, u

if TYPE_CHECKING:
    from pathlib import Path


@flext_infra.FlextInfraTestRunner.nodes.mark.usefixtures("codemod_rule_plan_runtime")
class TestsFlextInfraRulePlanCatalogLedger:
    """A provider catalog recorded in the ledger is never read again."""

    @staticmethod
    def _rule(rule_id: str) -> str:
        return (
            f"id: {rule_id}\nlanguage: Python\nseverity: warning\n"
            "rule:\n  pattern: marker = dict()\n"
        )

    @staticmethod
    def _elected(plan: p.Infra.CodemodRulePlan) -> tuple[tuple[str, str], ...]:
        return tuple((rule.id, rule.digest) for rule in plan.rules)

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_shared_ledger_keeps_a_deleted_rule_until_a_fresh_read(
        cls, tmp_path: Path
    ) -> None:
        """A rule deleted on disk stays elected through the shared ledger."""
        root = u.Tests.mk_project(
            tmp_path,
            "ledger",
            pyproject='[project]\nname = "ledger"\nversion = "0.1.0"\n',
            with_src=True,
        )
        u.Tests.declare_rules(
            root,
            {
                "ledger-kept": cls._rule("ledger-kept"),
                "ledger-dropped": cls._rule("ledger-dropped"),
            },
        )
        catalogs: t.Infra.CodemodCatalogLedger = {}
        first = tm.ok(
            u.Infra.codemod_compose_rule_plan(root, {root: None}, catalogs=catalogs)
        )
        (
            root.joinpath(c.Infra.CODEMOD_CONFIG_RELPATH).parent
            / c.Cli.RULES_DIR_NAME
            / "ledger-dropped.yml"
        ).unlink()
        again = tm.ok(
            u.Infra.codemod_compose_rule_plan(root, {root: None}, catalogs=catalogs)
        )
        fresh = tm.ok(
            u.Infra.codemod_compose_rule_plan(root, {root: None}, catalogs={})
        )
        tm.that(cls._elected(again), eq=cls._elected(first))
        tm.that("ledger-dropped" in {rule.id for rule in first.rules}, eq=True)
        tm.that("ledger-dropped" in {rule.id for rule in fresh.rules}, eq=False)
