"""Derived enforcement catalog owner.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import re
from collections import Counter
from typing import TYPE_CHECKING

import flext_infra
from flext_infra import _utilities

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from pathlib import Path

    from flext_infra import t


class FlextInfraUtilitiesEnforcementCatalog:
    """Derive the enforcement catalog from the owners that claim each law."""

    @staticmethod
    def accessor_prefix_constraints(
        _project: Path,
    ) -> Mapping[str, t.JsonMapping]:
        """Project the accessor-policy prefixes into a native ast-grep util.

        Tooling ``accessor-policy.forbidden-prefixes`` is the one owner of the
        accessor prefixes; ``ban-accessor-method-name`` matches this util
        instead of repeating them.

        Returns:
            The ``accessor-forbidden-prefix`` util keyed by its id.

        """
        prefixes = flext_infra.config.Infra.tooling.accessor_policy.forbidden_prefixes
        alternation = "|".join(re.escape(prefix) for prefix in prefixes)
        return {
            flext_infra.c.Infra.ACCESSOR_PREFIX_UTIL_ID: {
                "regex": f"^(?:{alternation})"
            },
        }

    @staticmethod
    def enforcement_catalog(
        codemod_config: Path | None = None,
    ) -> flext_infra.p.Result[flext_infra.p.Infra.EnforcementCatalog]:
        """Derive the catalog from every owner's claims, failing on the first defect.

        Claims come from native contract and owned-path ``enforce`` fields,
        the Ruff rules' ``tools.ruff.lint.enforce``, the smells checks'
        ``smells.enforce``, the gate registry's ``GATE_ENFORCES`` and codegen
        template ``enforce``. Retired renderer claims remain inactive. An
        id is valid when at least one active owner claims it. A claim the same
        owner repeats is a duplicate; an id claimed only by disabled or
        unregistered owners is an orphan.

        An active native contract that rewrites and claims no law is
        invisible to a law selection. The packaged provider declares how many
        remain in ``ENFORCEMENT_UNCLAIMED_FIX_RULES``; any other provider
        declares none. A count that differs from the declaration, in either
        direction, fails with every unclaimed rule id.

        Args:
            codemod_config: Native contract catalog to read; the packaged
                contract catalog when omitted.

        Returns:
            The derived catalog, or the first duplicate, orphan or undeclared
            unclaimed-fix defect.

        """
        result = flext_infra.r[flext_infra.p.Infra.EnforcementCatalog]
        package_root = flext_infra.config.ssot_config_dir().parent
        catalogue = (
            package_root / flext_infra.c.Infra.CODEMOD_ROPE_CONTRACTS_RELPATH
            if codemod_config is None
            else codemod_config
        )
        try:
            declared, _state = (
                _utilities.FlextInfraUtilitiesSemanticCutover.declared_contract_catalog(
                    catalogue,
                    None
                    if codemod_config is None
                    else flext_infra.u.Infra.project_root(catalogue),
                )
            )
        except (TypeError, ValueError) as exc:
            return flext_infra.e.fail_validation(
                error=exc, result_type=flext_infra.p.Infra.EnforcementCatalog
            )
        except OSError as exc:
            return flext_infra.e.fail_operation(
                error=exc, result_type=flext_infra.p.Infra.EnforcementCatalog
            )
        claims = FlextInfraUtilitiesEnforcementCatalog._claims(declared, catalogue)
        defect = FlextInfraUtilitiesEnforcementCatalog._defect(claims)
        if defect is not None:
            return result.fail(defect)
        if not claims:
            return result.fail("no owner claims any enforcement law")
        unclaimed_count = (
            flext_infra.c.Infra.ENFORCEMENT_UNCLAIMED_FIX_RULES
            if codemod_config is None
            else 0
        )
        unclaimed = sorted(
            f"{rule.id} ({catalogue})"
            for rule in declared.rules
            if not rule.enforce
        )
        if len(unclaimed) != unclaimed_count:
            return result.fail(
                f"enforcement catalog declares {unclaimed_count} fix-bearing rule(s) "
                f"without a law, catalog produced {len(unclaimed)}: "
                f"{', '.join(unclaimed)}",
            )
        return result.ok(
            flext_infra.m.Infra.EnforcementCatalog.model_validate({"claims": (claims)})
        )

    @staticmethod
    def _claims(
        declared: flext_infra.p.Infra.RopeContractRules,
        catalogue: Path,
    ) -> tuple[flext_infra.p.Infra.EnforcementClaim, ...]:
        """Collect every owner's claims in declaration order.

        Returns:
            One claim per law id an owner declares.

        """
        tooling = flext_infra.config.Infra.tooling
        enabled_ruff = FlextInfraUtilitiesEnforcementCatalog._enabled_ruff_rules()
        smells_active = flext_infra.c.Infra.SMELLS in flext_infra.c.Infra.ALLOWED_GATES
        engine = flext_infra.c.Infra.EnforcementEngine
        native = tuple(
            flext_infra.m.Infra.EnforcementClaim(
                id=law,
                engine=engine.ROPE,
                owner=rule.id,
                source=catalogue,
                active=True,
            )
            for rule in (*declared.rules, *declared.owned_paths)
            for law in rule.enforce
        )
        return native + tuple(
            flext_infra.m.Infra.EnforcementClaim(
                id=law, engine=kind, owner=owner, code=code, active=active
            )
            for kind, owner, code, active, laws in (
                *(
                    (engine.AST_GREP, entry.name, None, False, entry.enforce)
                    for entry in flext_infra.config.Infra.codegen.ast_grep.renderers
                ),
                *(
                    (engine.RUFF, rule, None, rule in enabled_ruff, laws)
                    for rule, laws in tooling.tools.ruff.lint.enforce.items()
                ),
                *(
                    (
                        engine.GATE,
                        flext_infra.c.Infra.SMELLS,
                        f"{flext_infra.c.Infra.SMELLS_RULE_PREFIX}{check}",
                        smells_active and check in tooling.smells.fix_text,
                        laws,
                    )
                    for check, laws in tooling.smells.enforce.items()
                ),
                *(
                    (
                        engine.GATE,
                        gate,
                        None,
                        gate in flext_infra.c.Infra.ALLOWED_GATES,
                        laws,
                    )
                    for gate, laws in flext_infra.c.Infra.GATE_ENFORCES.items()
                ),
                *(
                    (engine.CODEGEN, entry.destination, None, True, entry.enforce)
                    for entry in flext_infra.config.Infra.codegen.templates.entries
                ),
            )
            for law in laws
        )

    @staticmethod
    def _defect(claims: Sequence[flext_infra.p.Infra.EnforcementClaim]) -> str | None:
        """Describe the first duplicate or orphan claim.

        Returns:
            The defect, or ``None`` when every claim is unique and owned.

        """
        repeated = Counter(
            (claim.id, claim.engine, claim.owner, claim.code) for claim in claims
        )
        duplicate = next((key for key, count in repeated.items() if count > 1), None)
        if duplicate is not None:
            law, kind, owner, code = duplicate
            return f"{law}: {kind} {owner}{f' {code}' if code else ''} claims it twice"
        active_ids = frozenset(claim.id for claim in claims if claim.active)
        orphan = next(
            (claim for claim in claims if claim.id not in active_ids),
            None,
        )
        if orphan is not None:
            return (
                f"{orphan.id}: orphan claim; its only owner {orphan.engine} "
                f"{orphan.owner} is disabled or unregistered"
            )
        return None

    @staticmethod
    def _enabled_ruff_rules() -> frozenset[str]:
        """Return the claiming Ruff rules the tooling selection enables.

        A rule is enabled when the selection names it or selects ``ALL`` and
        neither the native ignore list, the operator-ruled disabled rules nor
        the delegated rule owners remove it from the lint gate.

        Returns:
            The enabled Ruff rule names among the claiming rules.

        """
        tooling = flext_infra.config.Infra.tooling
        lint = tooling.tools.ruff.lint
        selected = frozenset((
            *_utilities.FlextInfraUtilitiesNativeTooling.native_tool_strings(
                tooling, "ruff.lint", "select"
            ),
            *_utilities.FlextInfraUtilitiesNativeTooling.native_tool_strings(
                tooling, "ruff.lint", "extend-select"
            ),
        ))
        excluded = frozenset((
            *_utilities.FlextInfraUtilitiesNativeTooling.native_tool_strings(
                tooling, "ruff.lint", "ignore"
            ),
            *lint.ruling_disabled_rules,
            *lint.rule_owners,
        ))
        return frozenset(
            rule
            for rule in lint.enforce
            if rule not in excluded
            and (flext_infra.c.Infra.RUFF_SELECT_ALL in selected or rule in selected)
        )


__all__: list[str] = ["FlextInfraUtilitiesEnforcementCatalog"]
