"""Public u.Infra Git facet - index staging and ancestry facts.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from flext_infra import FlextInfraTestRunner
from tests import c, m, tm, u

pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraGitFacetIndexFacts:
    """Prove index staging and ancestry through the public facet."""

    @staticmethod
    def test_is_ancestor_fails_on_unknown_commitish(tmp_path: Path) -> None:
        """An unresolvable side is a failure, never a silent negative."""
        repository = u.Tests.git_repository(tmp_path)

        result = u.Infra.git_is_ancestor(
            m.Infra.GitAncestryRequest(
                repo_root=repository,
                ancestor="deadbeefdeadbeefdeadbeefdeadbeefdeadbeef",
            ),
        )

        tm.that(result.failure, truth=True)
        tm.that(result.error, none=False)

    @staticmethod
    def test_has_staged_changes_tracks_the_index(tmp_path: Path) -> None:
        """The staged probe distinguishes a staged delta from a clean index."""
        repository = u.Tests.git_repository(tmp_path)
        request = m.Infra.GitRepoRequest(repo_root=repository)

        tm.fail(tm.ok(u.Infra.git_has_staged_changes(request)).value)

        (repository / "staged.txt").write_text("staged\n", encoding="utf-8")
        tm.fail(tm.ok(u.Infra.git_has_staged_changes(request)).value)

        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "add", "staged.txt"], m.Cli.RunRequest(cwd=repository)
            ).map(lambda _: True),
        )
        tm.ok(tm.ok(u.Infra.git_has_staged_changes(request)).value)

        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "commit", "-m", "staged"],
                m.Cli.RunRequest(cwd=repository),
            ).map(lambda _: True),
        )
        tm.fail(tm.ok(u.Infra.git_has_staged_changes(request)).value)

    @staticmethod
    def test_add_paths_stages_a_tracked_deletion(tmp_path: Path) -> None:
        """A tracked deletion is staged by the same path operation as a write."""
        repository = u.Tests.git_repository(tmp_path)
        retired = repository / "retired.txt"
        retired.write_text("retired\n", encoding="utf-8")
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "add", "retired.txt"], m.Cli.RunRequest(cwd=repository)
            ).map(lambda _: True),
        )
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "commit", "-m", "retired"],
                m.Cli.RunRequest(cwd=repository),
            ).map(lambda _: True),
        )
        retired.unlink()
        tm.ok(
            u.Infra.git_add_paths(
                m.Infra.GitPathsRequest(repo_root=repository, paths=("retired.txt",))
            )
        )
        tm.ok(
            u.Infra.git_has_staged_changes(m.Infra.GitRepoRequest(repo_root=repository))
        )
        tm.fail(
            tm.ok(
                u.Infra.git_is_tracked(
                    m.Infra.GitRelativePathRequest(
                        repo_root=repository,
                        relative_path="retired.txt",
                    )
                )
            ).value
        )
