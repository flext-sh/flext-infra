"""The collected suite is not part of what one test's garbage collection scans.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import gc

from tests import t, tm


class TestsFlextInfraPytestCollectedHeap:
    """Observe the collector from inside a test the runner collected."""

    @staticmethod
    def test_the_collector_does_not_scan_the_collected_items(
        request: t.Tests.FixtureRequest,
    ) -> None:
        """A full collection inside a test never visits the suite's own items."""
        scanned = {id(value) for value in gc.get_objects()}

        tm.that({id(item) for item in request.session.items} & scanned, empty=True)
