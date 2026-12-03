"""Every test body runs inside the suite's declared runtime context.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import pytest
from flext_cli import FlextCliSettings

from flext_infra import config
from tests import tm, u


class TestsFlextInfraSuiteRuntimeContract:
    """A body that requests no suite fixture still observes their effects."""

    @staticmethod
    def test_unrequested_suite_fixtures_reach_the_body(
        tmp_path_factory: pytest.TempPathFactory,
    ) -> None:
        """Cache home is pytest-owned, CI is cleared, publication is SCRATCH."""
        make = config.Infra.codegen.make
        cache_home = u.Infra.env_value(make.ruff_cache.data_home_environment_variable)
        tm.that(
            Path(cache_home).is_relative_to(tmp_path_factory.getbasetemp()),
            eq=True,
        )
        tm.that(u.Infra.env_value(make.ci.variable), eq="")
        tm.that(FlextCliSettings.fetch_global().cli_publish_durable, eq=False)
