"""Public u.Infra Git identity: the topology-free read.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from flext_infra import FlextInfraTestRunner
from tests import m, p, tm, u

pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraGitIdentityTopology:
    """Root, HEAD and dirty without the topology scans."""

    @staticmethod
    def _spawned(
        request: p.Infra.GitRepoRequest,
        trace: Path,
        *,
        include_topology: bool,
    ) -> tuple[int, p.Infra.GitIdentityReport]:
        """Return the Git process count and the identity of one read."""
        trace.write_text("", encoding="utf-8")
        with u.Tests.env_vars_context({"GIT_TRACE2_EVENT": str(trace)}):
            report = tm.ok(
                u.Infra.git_identity(request, include_topology=include_topology)
            )
        starts = sum(
            '"event":"start"' in line
            for line in trace.read_text(encoding="utf-8").splitlines()
        )
        return starts, report

    @classmethod
    def test_topology_free_identity_matches_the_full_one_with_fewer_processes(
        cls,
        tmp_path: Path,
    ) -> None:
        """The same root, HEAD and dirty verdict, read with fewer Git processes."""
        repository = u.Tests.git_repository(tmp_path)
        request = m.Infra.GitRepoRequest(repo_root=repository)
        trace = tmp_path / "trace2.json"
        for dirty in (False, True):
            if dirty:
                (repository / "untracked.txt").write_text("x", encoding="utf-8")
            full_count, full = cls._spawned(request, trace, include_topology=True)
            lean_count, lean = cls._spawned(request, trace, include_topology=False)
            tm.that(lean.repo_root, eq=full.repo_root)
            tm.that(lean.head_oid, eq=full.head_oid)
            tm.that(lean.dirty, eq=dirty)
            tm.that(lean.dirty, eq=full.dirty)
            tm.that(lean_count, lt=full_count)
