"""Public evidence for declared utility-facade projection.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from tests import FlextInfraTestRunner
from tests.unit.codegen._utility_facade_projection import (
    UtilityFacadePlanning,
    UtilityFacadePublication,
)
from tests.unit.codegen._utility_facade_projection.behavior import UtilityFacadeBehavior

pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraUtilityFacadeProjection(
    UtilityFacadePlanning,
    UtilityFacadeBehavior,
    UtilityFacadePublication,
):
    """Exercise declared owner projection only through ``u.Infra``."""
