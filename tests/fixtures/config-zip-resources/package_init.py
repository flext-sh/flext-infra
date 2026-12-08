"""Configuration namespace loaded through Python's ZIP importer.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from flext_infra import FlextInfraConfig


class FixtureConfig(FlextInfraConfig):
    """Declare the package that owns the configuration resource."""
