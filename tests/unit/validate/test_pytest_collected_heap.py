"""The collected suite is not part of what one test's garbage collection scans.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import gc
from itertools import repeat
from operator import is_

from tests import t, tm


class TestsFlextInfraPytestCollectedHeap:
    """Observe the collector from inside a test the runner collected."""

    @staticmethod
    def test_the_collector_does_not_scan_the_collected_items(
        request: t.Tests.FixtureRequest,
    ) -> None:
        """A full collection inside a test never visits the suite's own items."""
        scanned = any(map(is_, gc.get_objects(), repeat(request.node)))

        tm.that(scanned, eq=False)
