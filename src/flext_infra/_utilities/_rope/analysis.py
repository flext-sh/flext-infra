"""Semantic Rope analysis helpers, composed from private domain partials.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from flext_infra._utilities._rope._analysis import (
    FlextInfraUtilitiesRopeAnalysisBase,
    FlextInfraUtilitiesRopeAnalysisIntrospection,
    FlextInfraUtilitiesRopeAnalysisWorkspace,
)


class FlextInfraUtilitiesRopeAnalysis(
    FlextInfraUtilitiesRopeAnalysisBase,
    FlextInfraUtilitiesRopeAnalysisIntrospection,
    FlextInfraUtilitiesRopeAnalysisWorkspace,
):
    """Rope-backed semantic analysis helpers."""


__all__: list[str] = ["FlextInfraUtilitiesRopeAnalysis"]
