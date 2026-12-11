# AUTO-GENERATED FILE — Regenerate with: make check
"""Flext Infra. Utilities. Promoted package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from flext_infra._utilities._promoted.commands import (
        FlextInfraUtilitiesPromotedCommands,
    )
    from flext_infra._utilities._promoted.execution import (
        FlextInfraUtilitiesPromotedExecution,
    )
    from flext_infra._utilities._promoted.header import (
        FlextInfraUtilitiesPromotedHeader,
    )
    from flext_infra._utilities._promoted.invocation import (
        FlextInfraUtilitiesPromotedInvocation,
    )
    from flext_infra._utilities._promoted.rendering import (
        FlextInfraUtilitiesPromotedRendering,
    )
    from flext_infra._utilities._promoted.workspace import (
        FlextInfraUtilitiesPromotedWorkspace,
    )


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "FlextInfraUtilitiesPromotedCommands": ".commands",
    "FlextInfraUtilitiesPromotedExecution": ".execution",
    "FlextInfraUtilitiesPromotedHeader": ".header",
    "FlextInfraUtilitiesPromotedInvocation": ".invocation",
    "FlextInfraUtilitiesPromotedRendering": ".rendering",
    "FlextInfraUtilitiesPromotedWorkspace": ".workspace",
}
__all__ = (
    "FlextInfraUtilitiesPromotedCommands",
    "FlextInfraUtilitiesPromotedExecution",
    "FlextInfraUtilitiesPromotedHeader",
    "FlextInfraUtilitiesPromotedInvocation",
    "FlextInfraUtilitiesPromotedRendering",
    "FlextInfraUtilitiesPromotedWorkspace",
)

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
