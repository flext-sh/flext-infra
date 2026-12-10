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


_LAZY_IMPORTS = {"FlextInfraValidateSkillRuleRunner": ".rule_runner"}
__all__ = tuple(_LAZY_IMPORTS)

install_lazy_exports(
    __name__,
    globals(),
    _LAZY_IMPORTS,
    public_exports=__all__,
)
