"""Verify that ZIP resources cannot supply filesystem configuration.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import pytest

from zip_config_fixture import FixtureConfig

with pytest.raises(TypeError, match="requires a filesystem package"):
    FixtureConfig.ssot_config_dir()
