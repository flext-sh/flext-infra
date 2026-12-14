"""Rule ownership checks for the Rope migration.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from flext_infra import p


class FlextInfraUtilitiesCodemodNativeCascade:
    """Keep uncovered syntax checks visible to the caller."""

    @staticmethod
    def unmigrated_syntax_rules(plan: p.Infra.CodemodRulePlan) -> tuple[str, ...]:
        """List rules with neither an executed path validator nor a native contract."""
        return tuple(
            rule.id
            for rule in plan.rules
            if rule.owned_path_suffix is None and rule.native_contract is None
        )


__all__: list[str] = ["FlextInfraUtilitiesCodemodNativeCascade"]
