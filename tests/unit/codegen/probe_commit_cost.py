"""Temporary probe: measure fixture Git commit cost. Delete after diagnosis."""

from __future__ import annotations

import faulthandler
import time
from pathlib import Path

import flext_infra
from tests import tm, u


class TestsFlextInfraProbeCommitCost:
    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.remote
    def test_probe_commit_cost(tmp_path: Path) -> None:
        """Time the fixture checkout creation and its first real commit."""
        root = u.Tests.infra_source_checkout(tmp_path)
        faulthandler.dump_traceback_later(8, repeat=False)
        started = time.monotonic()
        try:
            u.Tests.commit_git_changes(root, "probe")
        finally:
            faulthandler.cancel_dump_traceback_later()
        elapsed = time.monotonic() - started
        tm.that(elapsed, lt=15, msg=f"commit_git_changes={elapsed:.2f}s")
