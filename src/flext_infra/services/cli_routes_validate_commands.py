"""Validate-command CLI route ownership.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_infra import u
from flext_infra.validate import (
    FlextInfraCProfileReport,
    FlextInfraInventoryService,
    FlextInfraPytestDiagExtractor,
    FlextInfraSkillValidator,
    FlextInfraStubSupplyChain,
    FlextInfraTextPatternScanner,
    FlextInfraValidateFreshImport,
    FlextInfraValidateLazyMapFreshness,
)

if TYPE_CHECKING:
    from flext_infra import p


class FlextInfraValidationCommandRoutes:
    """Own the validate routes."""

    @staticmethod
    def validate_routes() -> tuple[p.Cli.ResultCommandRoute, ...]:
        """Build the validate group's native model and handler bindings.

        Returns:
            The ordered validate command routes.

        """
        return u.Infra.result_routes((
            (
                "cprofile-report",
                "Render a bounded cProfile report",
                FlextInfraCProfileReport,
                FlextInfraCProfileReport.execute,
                None,
            ),
            (
                "inventory",
                "Generate scripts inventory",
                FlextInfraInventoryService,
                FlextInfraInventoryService.execute,
                None,
            ),
            (
                "pytest-diag",
                "Extract pytest diagnostics",
                FlextInfraPytestDiagExtractor,
                FlextInfraPytestDiagExtractor.execute,
                None,
            ),
            (
                "scan",
                "Scan text files for patterns",
                FlextInfraTextPatternScanner,
                FlextInfraTextPatternScanner.execute,
                None,
            ),
            (
                "skill-validate",
                "Validate a skill",
                FlextInfraSkillValidator,
                FlextInfraSkillValidator.execute,
                None,
            ),
            (
                "stub-validate",
                "Validate stub supply chain",
                FlextInfraStubSupplyChain,
                FlextInfraStubSupplyChain.execute,
                None,
            ),
            (
                "fresh-import",
                "Guard 7: fresh-process import smoke test",
                FlextInfraValidateFreshImport,
                FlextInfraValidateFreshImport.execute,
                None,
            ),
            (
                "lazy-map-freshness",
                "Guard 2/3: lazy-map freshness validator",
                FlextInfraValidateLazyMapFreshness,
                FlextInfraValidateLazyMapFreshness.execute,
                None,
            ),
        ))


__all__: list[str] = ["FlextInfraValidationCommandRoutes"]
