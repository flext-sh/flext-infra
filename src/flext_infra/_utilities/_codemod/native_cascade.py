"""Rule ownership checks for the Rope migration."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from flext_infra import p


class FlextInfraUtilitiesCodemodNativeCascade:
    """Keep uncovered syntax checks visible to the caller."""

    @staticmethod
    def unmigrated_syntax_rules(plan: p.Infra.CodemodRulePlan) -> tuple[str, ...]:
        """List rules that have neither a path validator nor a relocation owner."""
        return tuple(
            rule.id
            for rule in plan.rules
            if rule.owned_path_suffix is None and rule.relocation is None
        )


__all__: list[str] = ["FlextInfraUtilitiesCodemodNativeCascade"]
