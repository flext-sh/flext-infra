"""Worktree discovery types an orphan registration for its consumers.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import shutil
from pathlib import Path

import flext_infra
from flext_infra import FlextInfraWorktreeService
from tests import c, m, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraGitOrphanWorktreeRegistration:
    """Prove a registration whose checkout directory is gone is typed, not pruned."""

    @staticmethod
    def _orphan(tmp_path: Path) -> tuple[Path, Path]:
        repository = u.Tests.git_repository(tmp_path)
        orphan = tmp_path / "orphan-lane"
        _ = u.Tests.git_run(repository, "worktree", "add", "-b", "orphan", str(orphan))
        shutil.rmtree(orphan)
        return repository, orphan.resolve()

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_listing_types_the_orphan_and_status_on_it_fails_typed(
        self,
        tmp_path: Path,
    ) -> None:
        """Listing keeps every entry; a status probe fails as r.Fail with OSError."""
        repository, orphan = self._orphan(tmp_path)
        request = m.Infra.GitRepoRequest(repo_root=repository)

        u.ensure_structlog_configured()
        with u.structlog().testing.capture_logs() as log_entries:
            report = tm.ok(u.Infra.git_list_worktrees(request))
        warnings = [
            entry
            for entry in log_entries
            if entry.get("event") == "stale_worktree_registration"
        ]
        tm.that(len(warnings), eq=1)
        tm.that(warnings[0]["log_level"], eq="warning")
        again = tm.ok(u.Infra.git_list_worktrees(request))

        tm.that(len(report.entries), eq=2)
        tm.that(len(again.entries), eq=2)
        by_path = {entry.path: entry for entry in again.entries}
        tm.that(by_path[orphan].prunable, none=False)
        tm.that(by_path[repository.resolve()].prunable, none=True)
        tm.that(again.porcelain, has=str(orphan))
        status = u.Infra.git_status(m.Infra.GitStatusRequest(repo_root=orphan))
        tm.that(status.failure, truth=True)
        tm.that(status.error, has="cannot open git repository")
        tm.that(isinstance(status.exception, OSError), truth=True)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_new_lane_names_the_stale_registration_and_never_prunes(
        self,
        tmp_path: Path,
    ) -> None:
        """A lane over a stale registration fails and points to an explicit prune."""
        repository, orphan = self._orphan(tmp_path)

        tm.fail(
            FlextInfraWorktreeService(
                repository_root=repository,
                operation=c.Infra.WorktreeOperation.ADD,
                branch="orphan",
                base=c.Infra.GIT_HEAD,
                apply_changes=True,
            ).execute(),
            has="git worktree prune",
        )
        listed = tm.ok(
            u.Infra.git_list_worktrees(m.Infra.GitRepoRequest(repo_root=repository)),
        )
        tm.that({entry.path for entry in listed.entries}, has=orphan)
