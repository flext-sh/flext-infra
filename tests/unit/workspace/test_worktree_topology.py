"""Worktree update and nested-child topology behavior.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra import FlextInfraWorktreeService
from tests import c, m, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraWorktreeTopology(u.Tests.WorktreeFixture):
    """Group cohesive worktree behavior."""

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_update_merges_the_requested_base_with_an_explicit_merge_commit(
        self,
        tmp_path: Path,
    ) -> None:
        """Update preserves lane ancestry through the canonical no-ff merge.

        UPDATE resolves the lane from Git's registry.
        """
        repository = self._repository(tmp_path)
        branch = "feature/update"
        lane = self.native_lane(repository, branch)
        (repository / "owner.txt").write_text("owner\n", encoding="utf-8")
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "add", "owner.txt"], m.Cli.RunRequest(cwd=repository)
            ).map(lambda _: True)
        )
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "commit", "-m", "test: advance update base"],
                m.Cli.RunRequest(cwd=repository),
            ).map(lambda _: True),
        )
        base = tm.ok(
            u.Infra.git_repository_head(m.Infra.GitRepoRequest(repo_root=repository)),
        ).oid
        tm.that(
            tm.ok(
                u.Infra.git_primary_worktree_root(
                    m.Infra.GitRepoRequest(repo_root=lane),
                ),
            ).primary_root,
            eq=repository.resolve(),
        )

        updated = tm.ok(
            FlextInfraWorktreeService(
                repository_root=lane,
                operation=c.Infra.WorktreeOperation.UPDATE,
                branch=branch,
                base=base,
                apply_changes=True,
            ).execute(),
        )

        tm.that(updated, eq=str(lane))
        updated_head = tm.ok(
            u.Infra.git_repository_head(m.Infra.GitRepoRequest(repo_root=lane)),
        ).oid
        tm.fail(updated_head == base)
        parents = tm.ok(
            u.Cli.run(
                [
                    c.Infra.GIT,
                    "rev-list",
                    "--parents",
                    "-n",
                    c.ParserBooleanToken.ONE,
                    "HEAD",
                ],
                m.Cli.RunRequest(cwd=lane),
            ).map(lambda output: output.stdout.strip()),
        ).split()
        tm.that(parents, length=3)
        tm.that(parents, has=base)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_child_lane_nests_under_its_epic_container(self, tmp_path: Path) -> None:
        """A child lane is namespaced by the epic lane that owns it.

        ADD materializes the child under the epic's container, on its own
        branch at the requested base, and Git registers it for that branch.
        """
        repository = self._repository(tmp_path)
        epic_branch = "feature/epic-alpha"
        epic = self.native_lane(repository, epic_branch)
        child_branch = "feature/child-one"

        child = Path(
            tm.ok(
                FlextInfraWorktreeService(
                    repository_root=repository,
                    operation=c.Infra.WorktreeOperation.ADD,
                    branch=child_branch,
                    base=epic_branch,
                    epic_lane=epic,
                    apply_changes=True,
                ).execute(),
            ),
        )

        tm.that(child, eq=epic / c.Infra.WORKTREES_DIRNAME / "child-one")
        tm.that(child.is_dir(), truth=True)
        tm.that(
            tm.ok(FlextInfraWorktreeService.registered_lane(repository, child_branch)),
            eq=child,
        )
        tm.that(
            tm.ok(
                u.Infra.git_repository_head(m.Infra.GitRepoRequest(repo_root=child)),
            ).oid,
            eq=tm.ok(
                u.Infra.git_repository_head(m.Infra.GitRepoRequest(repo_root=epic)),
            ).oid,
        )
