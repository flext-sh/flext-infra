# AUTO-GENERATED FILE — Regenerate with: make check
"""Flext Infra.validate. Skill package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from flext_infra.validate._skill.rule_runner import (
        FlextInfraValidateSkillRuleRunner,
    )


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "FlextInfraValidateSkillRuleRunner": ".rule_runner",
}
__all__ = ("FlextInfraValidateSkillRuleRunner",)

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
