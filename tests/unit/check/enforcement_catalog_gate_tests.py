"""Public behavior of the enforcement catalog derived from its owners.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from pathlib import Path

import flext_infra
from flext_infra import config
from flext_infra.check import FlextInfraGateRegistry
from flext_infra.gates import FlextInfraGatesEnforcementCatalog
from tests import c, m, t, tm, u


class TestsFlextInfraEnforcementCatalogGate:
    """Owner claims derive the catalog; duplicate claims fail it."""

    @staticmethod
    def _provider(tmp_path: Path, rules: Sequence[t.JsonMapping]) -> Path:
        """Write one Rope contract catalogue holding the given rules.

        Returns:
            The catalogue path.

        """
        catalogue = tmp_path / c.Infra.CODEMOD_ROPE_CONTRACTS_RELPATH.name
        documents: list[t.JsonValue] = [dict(rule) for rule in rules]
        tm.ok(u.Cli.yaml_dump(catalogue, {"rules": documents}))
        return catalogue

    @staticmethod
    def _rule(rule_id: str, enforce: Sequence[str]) -> t.JsonMapping:
        """Build one rewriting Rope rule claiming the given law ids.

        Returns:
            The rule document; every Rope rule carries its rewrite goal.

        """
        return {
            "id": rule_id,
            "enforce": list(enforce),
            "phase": "contract-normalization",
            "pattern": "${receiver}.open()",
            "goal": '${receiver}.open(encoding="utf-8")',
            "arguments": {"receiver": "calls=pathlib.Path"},
        }

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_packaged_owners_derive_a_valid_catalog() -> None:
        """Every packaged claim is unique per owner and has an active owner."""
        catalog = tm.ok(u.Infra.enforcement_catalog())
        keys = [
            (claim.id, claim.engine, claim.owner, claim.code)
            for claim in catalog.claims
        ]
        tm.that(len(keys), eq=len(set(keys)))
        active = {claim.id for claim in catalog.claims if claim.active}
        tm.that({claim.id for claim in catalog.claims}, eq=active)

    @staticmethod
    # Why (suite budget): the call runs the packaged catalog gate; a loaded
    # host measured 1.09 s against the 2 s ordinary budget.
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_registry_exposes_the_catalog_gate(tmp_path: Path) -> None:
        """The registered gate passes on the packaged owners."""
        registry = FlextInfraGateRegistry.default()
        tm.ok(
            registry.get(c.Infra.ENFORCEMENT_CATALOG)
            is FlextInfraGatesEnforcementCatalog
        )
        execution = FlextInfraGatesEnforcementCatalog(tmp_path).check(
            tmp_path,
            m.Infra.GateContext(repository_root=tmp_path, reports_dir=tmp_path / "r"),
        )
        tm.ok(execution.result.passed)
        tm.that(execution.issues, length=0)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_active_rule_claim_enters_the_catalog(tmp_path: Path) -> None:
        """A claim in an active rule's metadata is part of the derived catalog."""
        cls = TestsFlextInfraEnforcementCatalogGate
        provider = cls._provider(
            tmp_path, [cls._rule("fixture-active", ["ENFORCE-900"])]
        )
        catalog = tm.ok(u.Infra.enforcement_catalog(provider))
        claimed = {
            (claim.id, claim.owner, claim.active)
            for claim in catalog.claims
            if claim.engine == c.Infra.EnforcementEngine.ROPE
        }
        tm.that(("ENFORCE-900", "fixture-active", True) in claimed, eq=True)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_repeated_claim_fails_as_duplicate(tmp_path: Path) -> None:
        """An owner that claims the same law twice fails the derivation."""
        cls = TestsFlextInfraEnforcementCatalogGate
        provider = cls._provider(
            tmp_path,
            [cls._rule("fixture-twice", ["ENFORCE-901", "ENFORCE-901"])],
        )
        error = tm.fail(u.Infra.enforcement_catalog(provider))
        tm.that(error, has="ENFORCE-901")
        tm.that(error, has="claims it twice")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_fix_rule_without_a_law_fails_with_its_id(tmp_path: Path) -> None:
        """A fix-bearing rule that claims no law exceeds the declared count."""
        cls = TestsFlextInfraEnforcementCatalogGate
        provider = cls._provider(
            tmp_path,
            [
                cls._rule("fixture-active", ["ENFORCE-900"]),
                cls._rule("fixture-unclaimed-fix", []),
            ],
        )
        error = tm.fail(u.Infra.enforcement_catalog(provider))
        tm.that(error, has="fixture-unclaimed-fix")
        tm.that(error, has="declares 0 fix-bearing rule(s)")
        tm.that(error, has="catalog produced 1")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_fix_rule_claiming_a_law_derives_the_catalog(tmp_path: Path) -> None:
        """A fix-bearing rule that claims its law leaves nothing unclaimed."""
        cls = TestsFlextInfraEnforcementCatalogGate
        provider = cls._provider(
            tmp_path,
            [cls._rule("fixture-claimed-fix", ["ENFORCE-900"])],
        )
        catalog = tm.ok(u.Infra.enforcement_catalog(provider))
        owners = {claim.owner for claim in catalog.claims if claim.id == "ENFORCE-900"}
        tm.that(owners, eq={"fixture-claimed-fix"})

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_accessor_prefix_util_projects_the_tooling_policy(
        tmp_path: Path,
    ) -> None:
        """The generated util matches exactly the declared accessor prefixes."""
        produced = u.Infra.accessor_prefix_constraints(tmp_path)
        tm.that(tuple(produced), eq=(c.Infra.ACCESSOR_PREFIX_UTIL_ID,))
        pattern = re.compile(
            str(produced[c.Infra.ACCESSOR_PREFIX_UTIL_ID]["regex"]),
        )
        prefixes = config.Infra.tooling.accessor_policy.forbidden_prefixes
        tm.ok(all(pattern.match(f"{prefix}value") for prefix in prefixes))
        tm.fail(any(pattern.match(f"x{prefix}value") for prefix in prefixes))
