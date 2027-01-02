"""Release protocol behavior: plan, guard, version, and tag against real Git.

Every case drives the public CLI over a real repository whose merge commits
carry pull-request titles, exactly as GitHub leaves them when the merge commit
subject is the pull-request title.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING

from tests import (
    FlextInfraTestRunner,
    FlextInfraWorkspaceSetupIntegration,
    c,
    m,
    p,
    t,
    tm,
    u,
)

if TYPE_CHECKING:
    from collections.abc import Generator


def _release_lane_workspace(
    tmp_path: Path,
    *,
    template: Path | None = None,
) -> Path:
    """Return a pre-release workspace that can push to a local bare origin.

    A template resolved and set up once per session keeps ``make upg`` and
    ``make setup`` outside the item deadline; the lane copies that checkout.

    Returns:
        A pre-release workspace that can push to a local bare origin.

    """
    if template is None:
        workspace = u.Tests.create_release_workspace(
            tmp_path,
            version=c.Tests.RELEASE_VERSION_PRERELEASE,
        )
    else:
        workspace = tmp_path / template.name
        u.Tests.reflink_copy_tree(template, workspace)
        # direnv authorizes one path, so the setup of the template does not
        # cover its copy.
        with u.Tests.env_vars_context(
            env_vars={"MISE_TRUSTED_CONFIG_PATHS": str(workspace)}
        ):
            tm.ok(
                FlextInfraWorkspaceSetupIntegration.authorize_environments(
                    m.Infra.WorkspaceRequest(repository_root=workspace)
                )
            )
    u.Tests.commit_git_changes(workspace, "chore: seed release resolution inputs")
    local_origin = tmp_path / "remote"
    bare_origin = u.Tests.configure_local_origin(workspace, local_origin)
    provider = u.Tests.provider()
    tm.ok(
        u.Cli.run(
            [
                c.Infra.GIT,
                "remote",
                "set-url",
                "origin",
                f"{provider.base_url}/release-fixture.git",
            ],
            m.Cli.RunRequest(cwd=workspace),
        ).map(lambda _: True),
    )
    u.Tests.git_bootstrap(
        workspace,
        (
            "config",
            "--local",
            f"url.{bare_origin}.insteadOf",
            f"{provider.base_url}/release-fixture.git",
        ),
    )
    tm.ok(
        u.Cli.run(
            [
                c.Infra.GIT,
                "remote",
                "set-url",
                "--add",
                "--push",
                "origin",
                # Why: the push URL must name the bare repository itself; the
                # parent directory is not a git repository (git push exit 128).
                # The bare path is the canonical return of configure_local_origin.
                bare_origin.as_posix(),
            ],
            m.Cli.RunRequest(cwd=workspace),
        ).map(lambda _: True),
    )
    u.Tests.checkout_integration(workspace)
    return workspace


@FlextInfraTestRunner.nodes.fixture
def release_lane_copy(tmp_path: Path, release_lane_template: Path) -> Path:
    """Copy the set-up lane outside the item deadline, which times the release.

    Returns:
        This scenario's own checkout of the template.

    """
    return _release_lane_workspace(tmp_path, template=release_lane_template)


@contextmanager
def _lane_with_shim(
    tmp_path: Path,
    runtime_environment: Mapping[str, str] | None = None,
    *,
    prepared: Path | None = None,
) -> Generator[tuple[Path, Path]]:
    """Yield the release-lane fixture with the recording ``gh`` shim on PATH.

    Why: PATH is restored by the public ``env_vars_context`` facade rather
    than ``monkeypatch``, so the fixture stays inside the test utilities
    contract.

    Yields:
        The clean integration checkout and the GitHub command log.

    """
    workspace = prepared or _release_lane_workspace(tmp_path)
    gh_log = u.Tests.cli_shim(tmp_path / "bin", c.Infra.GH)
    shim_path = f"{tmp_path / 'bin'}{os.pathsep}{os.environ['PATH']}"
    with u.Tests.env_vars_context(
        env_vars={
            **(runtime_environment or {}),
            "MISE_TRUSTED_CONFIG_PATHS": str(workspace),
            "PATH": shim_path,
        }
    ):
        yield workspace, gh_log


def _apply_release_version(workspace: Path, integration: str, *arguments: str) -> None:
    """Stamp the release version once and return to the integration branch."""
    tm.that(
        u.Tests.run_release_main(
            workspace,
            "--phase",
            "version",
            "--apply",
            *arguments,
        ),
        eq=0,
    )
    tm.ok(
        u.Cli.run(
            [c.Infra.GIT, "switch", integration], m.Cli.RunRequest(cwd=workspace)
        ).map(lambda _: True)
    )


@FlextInfraTestRunner.nodes.fixture
def opened_release_lane(
    tmp_path: Path,
    hermetic_git_environment: Mapping[str, str],
    release_lane_copy: Path,
) -> Generator[Path]:
    """Open the release lane once, outside the item deadline.

    Yields:
        The integration checkout after the version phase published the lane.

    """
    with _lane_with_shim(
        tmp_path, hermetic_git_environment, prepared=release_lane_copy
    ) as (workspace, _):
        integration = u.Tests.integration_branch(workspace)
        _merge_noted_pull_request(workspace, integration)
        u.Tests.merge_pull_request(workspace, "fix: untold change")
        u.Tests.git_run(workspace, "push", c.Infra.GIT_ORIGIN, integration)
        _apply_release_version(workspace, integration)
        yield workspace


def _merge_noted_pull_request(workspace: Path, integration: str) -> None:
    """Keep release notes and merge one pull request that wrote its own."""
    config = Path(__file__).parents[3] / c.Infra.RELEASE_NOTES_CONFIG
    (workspace / config.name).write_text(
        config.read_text(encoding="utf-8"), encoding="utf-8"
    )
    u.Tests.commit_git_changes(workspace, "chore: keep release notes")
    u.Tests.git_run(workspace, "switch", "--create", "noted")
    note = workspace / c.Infra.RELEASE_NOTES_DIRECTORY / "+value.fix.md"
    note.parent.mkdir()
    note.write_text("The value is set.\n", encoding="utf-8")
    u.Tests.commit_git_changes(workspace, "work: set the value")
    u.Tests.git_run(workspace, "switch", integration)
    u.Tests.git_run(workspace, "merge", "--no-ff", "-m", "fix: set the value", "noted")


@FlextInfraTestRunner.nodes.fixture
def declared_release_lane(
    tmp_path: Path,
    hermetic_git_environment: Mapping[str, str],
    release_lane_copy: Path,
) -> Generator[Path]:
    """Open the lane of a version declared beyond the last tag, outside the deadline.

    Yields:
        The integration checkout after the version phase published the lane.

    """
    with _lane_with_shim(
        tmp_path, hermetic_git_environment, prepared=release_lane_copy
    ) as (workspace, _):
        integration = u.Tests.integration_branch(workspace)
        # The template already tags its candidate, so 0.2.0 is declared beyond it.
        tm.ok(u.Infra.replace_project_version(workspace, "0.2.0"))
        u.Tests.commit_git_changes(workspace, "chore: declare 0.2.0")
        _merge_noted_pull_request(workspace, integration)
        u.Tests.git_run(workspace, "push", c.Infra.GIT_ORIGIN, integration)
        _apply_release_version(workspace, integration)
        yield workspace


@FlextInfraTestRunner.nodes.fixture
def development_release_lane(
    tmp_path: Path,
    hermetic_git_environment: Mapping[str, str],
    release_lane_copy: Path,
) -> Generator[Path]:
    """Open the lane of a requested development line, outside the deadline.

    Yields:
        The integration checkout after the version phase published the lane.

    """
    with _lane_with_shim(
        tmp_path, hermetic_git_environment, prepared=release_lane_copy
    ) as (workspace, _):
        integration = u.Tests.integration_branch(workspace)
        _merge_noted_pull_request(workspace, integration)
        u.Tests.git_run(workspace, "push", c.Infra.GIT_ORIGIN, integration)
        _apply_release_version(workspace, integration, "--target-version", "0.2.0.dev1")
        yield workspace


@FlextInfraTestRunner.nodes.fixture
def merged_release_lane(opened_release_lane: Path) -> Path:
    """Merge the release pull request outside the item deadline.

    Returns:
        The integration checkout whose release commit awaits its tag.

    """
    subject = c.Infra.RELEASE_COMMIT_SUBJECT.format(
        version=c.Tests.RELEASE_VERSION_NEXT_CANDIDATE
    )
    u.Tests.git_run(
        opened_release_lane,
        "merge",
        "--no-ff",
        "-m",
        f"{subject} (#1)",
        c.Infra.RELEASE_BRANCH,
    )
    return opened_release_lane


# These scenarios drive real release phases over Git repositories; their
# integration harness shares the declared slow policy.
@FlextInfraTestRunner.nodes.mark.slow
class TestsFlextInfraReleaseProtocol:
    """Behavior contract for the release protocol."""

    class TestsDefaultMergeMessage:
        """A GitHub default merge message states its title in the body."""

        @staticmethod
        @FlextInfraTestRunner.nodes.mark.slow
        def test_default_merge_subject_takes_the_title_from_its_body(
            tmp_path: Path,
        ) -> None:
            """GitHub's default merge message keeps the pull-request title in the body.

            A repository left on GitHub's default (``Merge pull request #N from …``
            as the subject, the title as the body) still states its release
            information; the plan reads the title there instead of failing.
            """
            workspace = TestsFlextInfraReleaseProtocol._released_workspace(tmp_path)
            base = u.Tests.git_capture(workspace, "branch", "--show-current").strip()
            u.Tests.git_run(workspace, "switch", "--create", "lane/default-subject")
            (workspace / "LANE.md").write_text("lane\n", encoding="utf-8")
            u.Tests.commit_git_changes(workspace, "work: lane")
            u.Tests.git_run(workspace, "switch", base)
            u.Tests.git_run(
                workspace,
                "merge",
                "--no-ff",
                "-m",
                "Merge pull request #7 from owner/lane/default-subject",
                "-m",
                "fix(core): title carried in the body",
                "lane/default-subject",
            )

            result = u.Tests.run_release_main(workspace, "--phase", "plan")

            plan = TestsFlextInfraReleaseProtocol._plan(workspace)
            tm.that(result, eq=0)
            tm.that(plan.bump, eq=c.Infra.VersionBump.PATCH)
            tm.that(plan.merges, eq=("fix(core): title carried in the body",))

    class TestsMaintenanceFinalization:
        """Explicit maintenance decisions do not reinterpret historical subjects."""

        @staticmethod
        @FlextInfraTestRunner.nodes.mark.slow
        @FlextInfraTestRunner.nodes.mark.parametrize(
            ("scenario", "outcome"),
            [
                (("7.4.6", "v7.4.6", "feat: existing capability"), ("7.4.7", True)),
                (("7.4.6", "v7.4.6", "perf: existing optimization"), ("7.4.7", True)),
                (
                    ("7.4.6", "v7.4.6", "chore: existing administration"),
                    ("7.4.7", True),
                ),
                (
                    ("7.4.6", "v7.4.6", "Merge pull request #8 from x/y"),
                    ("7.4.7", True),
                ),
                (("7.4.6", "v7.4.6", "feat!: historical marker"), ("7.4.7", True)),
                (("7.4.6", "v7.4.6", ""), ("7.4.7", True)),
                (("7.4.6", "", "feat: before first release"), ("7.4.6", True)),
                (("7.4.6rc2", "", "feat!: before first release"), ("7.4.6rc2", True)),
                (("7.4.7", "v7.4.6", "chore(release): v7.4.7"), ("7.4.7", False)),
                (("7.4.7", "v7.4.6", "feat: declared ahead"), ("7.4.7", True)),
                (("7.4.7rc2", "v7.4.6", "legacy merge subject"), ("7.4.7rc2", True)),
            ],
        )
        def test_explicit_patch_finalization_preserves_opaque_history(
            tmp_path: Path,
            scenario: tuple[str, str, str],
            outcome: tuple[str, bool],
        ) -> None:
            """A selected closure releases its line without compatibility inference."""
            current, tag, subject = scenario
            workspace = u.Tests.create_release_workspace(tmp_path, version=current)
            tm.ok(
                u.Cli.yaml_dump(
                    workspace / "config" / "infra.yaml",
                    {
                        "Infra": {
                            "release": {
                                "maintenance_line": [7, 4],
                                "finalize_maintenance": True,
                            }
                        }
                    },
                )
            )
            u.Tests.checkout_integration(workspace)
            if tag:
                TestsFlextInfraReleaseProtocol._tag(workspace, tag)
            if subject:
                u.Tests.merge_pull_request(workspace, subject)
            before = u.Tests.git_capture(workspace, "log", "--format=%H:%s")
            tm.that(u.Tests.run_release_main(workspace, "--phase", "plan"), eq=0)
            plan = TestsFlextInfraReleaseProtocol._plan(workspace)
            tm.that(plan.next, eq=outcome[0])
            tm.that(
                str(plan.bump),
                eq="patch" if tag == f"v{current}" else "none",
            )
            tm.that(plan.releasable, eq=outcome[1])
            tm.that(u.Tests.git_capture(workspace, "log", "--format=%H:%s"), eq=before)
            tm.ok(u.Infra.current_workspace_version(workspace), eq=current)

        @staticmethod
        @FlextInfraTestRunner.nodes.mark.slow
        @FlextInfraTestRunner.nodes.mark.parametrize("tag", ["", "v7.4.6", "v7.4.5"])
        def test_finalization_without_line_is_rejected_in_every_branch(
            tmp_path: Path,
            capsys: t.Tests.CaptureFixture[str],
            tag: str,
        ) -> None:
            """Require a line for first, tagged and awaiting releases."""
            workspace = u.Tests.create_release_workspace(tmp_path, version="7.4.6")
            tm.ok(
                u.Cli.yaml_dump(
                    workspace / "config" / "infra.yaml",
                    {"Infra": {"release": {"finalize_maintenance": True}}},
                )
            )
            u.Tests.checkout_integration(workspace)
            if tag:
                TestsFlextInfraReleaseProtocol._tag(workspace, tag)
                u.Tests.merge_pull_request(workspace, "chore(release): v7.4.6")
            tm.that(u.Tests.run_release_main(workspace, "--phase", "plan"), ne=0)
            output = capsys.readouterr()
            tm.that(output.out + output.err, has="requires a declared maintenance line")
            tm.fail(
                (
                    workspace / ".reports/release" / c.Infra.RELEASE_PLAN_FILENAME
                ).exists()
            )

        @staticmethod
        def test_a_commit_type_cannot_start_a_major_line(
            tmp_path: Path,
            capsys: t.Tests.CaptureFixture[str],
        ) -> None:
            """A consumer map never raises X: a major line is a declared version."""
            workspace = u.Tests.create_release_workspace(tmp_path, version="7.4.6")
            tm.ok(
                u.Cli.yaml_dump(
                    workspace / "config" / "infra.yaml",
                    {"Infra": {"release": {"bump_types": {"feat": "major"}}}},
                )
            )
            u.Tests.checkout_integration(workspace)
            tm.that(u.Tests.run_release_main(workspace, "--phase", "plan"), ne=0)
            output = capsys.readouterr()
            tm.that(output.out + output.err, has="cannot start a major line")

        @staticmethod
        @FlextInfraTestRunner.nodes.mark.slow
        def test_generic_mode_uses_selected_consumer_bump_map(tmp_path: Path) -> None:
            """The generic planner uses its selected consumer's map."""
            workspace = u.Tests.create_release_workspace(tmp_path, version="7.4.6")
            tm.ok(
                u.Cli.yaml_dump(
                    workspace / "config" / "infra.yaml",
                    {"Infra": {"release": {"bump_types": {"feat": "patch"}}}},
                )
            )
            u.Tests.checkout_integration(workspace)
            TestsFlextInfraReleaseProtocol._tag(workspace, "v7.4.6")
            u.Tests.merge_pull_request(workspace, "feat: selected map scenario")
            tm.that(u.Tests.run_release_main(workspace, "--phase", "plan"), eq=0)
            tm.that(TestsFlextInfraReleaseProtocol._plan(workspace).next, eq="7.4.7")

    @staticmethod
    def _plan(workspace: Path) -> p.Infra.ReleasePlan:
        """Read the plan receipt the last ``plan`` phase wrote.

        Returns:
            The resulting ``m.Infra.ReleasePlan``.

        """
        payload = workspace / ".reports" / "release" / c.Infra.RELEASE_PLAN_FILENAME
        return m.Infra.ReleasePlan.model_validate_json(
            payload.read_text(encoding="utf-8"),
        )

    @staticmethod
    def _tag(repo: Path, tag: str) -> None:
        """Mark HEAD as an already-released version."""
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "tag", "-a", tag, "-m", tag], m.Cli.RunRequest(cwd=repo)
            ).map(lambda _: True)
        )

    @classmethod
    def _released_workspace(cls, tmp_path: Path) -> Path:
        """Return a workspace on its integration branch with ``v0.1.0`` released.

        Returns:
            A workspace on its integration branch with ``v0.1.0`` released.

        """
        workspace = u.Tests.create_release_workspace(tmp_path)
        u.Tests.checkout_integration(workspace)
        cls._tag(workspace, "v0.1.0")
        return workspace

    @staticmethod
    def _commit_merge_subject(workspace: Path, subject: str) -> None:
        """Record one empty commit whose subject a merge left on the lane."""
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "commit", "--allow-empty", "-m", subject],
                m.Cli.RunRequest(cwd=workspace),
            ).map(lambda _: True),
        )

    def _planned_release(self, workspace: Path) -> p.Infra.ReleasePlan:
        """Run the plan phase once and return its receipt.

        Returns:
            The resulting ``m.Infra.ReleasePlan``.

        """
        tm.that(u.Tests.run_release_main(workspace, "--phase", "plan"), eq=0)
        return self._plan(workspace)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_first_release_ships_the_declared_candidate(
        self,
        tmp_path: Path,
    ) -> None:
        """Without any tag the declared candidate ships; it is never finalized."""
        workspace = u.Tests.create_release_workspace(
            tmp_path,
            version=c.Tests.RELEASE_VERSION_PRERELEASE,
        )

        result = u.Tests.run_release_main(workspace, "--phase", "plan")

        plan = self._plan(workspace)
        tm.that(result, eq=0)
        tm.that(plan.next, eq=c.Tests.RELEASE_VERSION_PRERELEASE)
        tm.that(plan.previous_tag, eq=None)
        tm.ok(plan.releasable)

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("current", "tag", "subject", "outcome"),
        [
            ("3.7.2", "", "", ("3.7.2", True)),
            ("3.7.2rc3", "", "", ("3.7.2rc3", True)),
            ("3.7.2rc3", "v3.7.2rc3", "fix: repair runtime", ("3.7.2rc4", True)),
            ("3.7.3.dev0", "v3.7.2", "fix: repair runtime", ("3.7.3.dev0", False)),
            ("3.7.2", "v3.7.2", "fix: repair runtime", ("3.7.3", True)),
            ("3.7.8", "v3.7.8", "fix: independent repair", ("3.7.9", True)),
            ("3.7.2", "v3.7.2", "docs: explain runtime", ("3.7.2", False)),
        ],
    )
    def test_maintenance_release_candidates(
        self,
        tmp_path: Path,
        current: str,
        tag: str,
        subject: str,
        outcome: tuple[str, bool],
    ) -> None:
        """Explicit scenario policy permits patches and declared releases."""
        workspace = u.Tests.create_release_workspace(tmp_path, version=current)
        tm.ok(
            u.Cli.yaml_dump(
                workspace / "config" / "infra.yaml",
                {"Infra": {"release": {"maintenance_line": [3, 7]}}},
            ),
        )
        u.Tests.checkout_integration(workspace)
        if tag:
            self._tag(workspace, tag)
        if subject:
            u.Tests.merge_pull_request(workspace, subject)
        plan = self._planned_release(workspace)
        tm.that(plan.next, eq=outcome[0])
        tm.that(plan.releasable, eq=outcome[1])

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("scenario", "diagnostic_fragment"),
        [
            (("3.7.2", "v3.7.2", "feat: introduce capability"), "bump=minor"),
            (("3.7.2", "v3.7.2", "fix!: remove public capability"), "bump=minor"),
            (("3.8.1", "", ""), "allowed=3.7.x"),
            (("4.0.0rc1", "", ""), "allowed=3.7.x"),
            (("3.7.2", "v3.7.3", "fix: repair stale declaration"), "older than latest"),
            (("3.7.2rc1", "v3.7.2", ""), "older than latest"),
            (("3.8.1", "v3.7.2", "chore(release): v3.8.1"), "allowed=3.7.x"),
        ],
    )
    def test_maintenance_rejects_incompatible_candidates_without_receipt(
        self,
        tmp_path: Path,
        capsys: t.Tests.CaptureFixture[str],
        scenario: tuple[str, str, str],
        diagnostic_fragment: str,
    ) -> None:
        """No semantic bump or newer declaration is silently clamped or downgraded."""
        current, tag, subject = scenario
        workspace = u.Tests.create_release_workspace(tmp_path, version=current)
        tm.ok(
            u.Cli.yaml_dump(
                workspace / "config" / "infra.yaml",
                {"Infra": {"release": {"maintenance_line": [3, 7]}}},
            ),
        )
        u.Tests.checkout_integration(workspace)
        if tag:
            self._tag(workspace, tag)
        if subject:
            u.Tests.merge_pull_request(workspace, subject)
        tm.that(u.Tests.run_release_main(workspace, "--phase", "plan"), ne=0)
        output = capsys.readouterr()
        diagnostic = output.out + output.err
        tm.that(diagnostic, has=current)
        tm.that(diagnostic, has=diagnostic_fragment)
        if diagnostic_fragment.startswith("bump="):
            tm.that(diagnostic, has=subject)
            tm.that(diagnostic, has="allowed=3.7.x")
        tm.fail(
            (
                workspace / ".reports" / "release" / c.Infra.RELEASE_PLAN_FILENAME
            ).exists(),
        )
        tm.that(tm.ok(u.Infra.current_workspace_version(workspace)), eq=current)

    class TestsRequestedVersion:
        """A -dev, -rc or final version is taken only when it is asked for."""

        @staticmethod
        @FlextInfraTestRunner.nodes.mark.slow
        @FlextInfraTestRunner.nodes.mark.parametrize(
            ("current", "tag", "requested"),
            [
                ("0.2.0rc1", "v0.2.0rc1", "0.2.0"),
                ("0.1.0", "v0.1.0", "0.2.0.dev1"),
                ("0.2.0.dev1", "v0.1.0", "0.2.0rc0"),
            ],
            ids=["final", "development", "candidate"],
        )
        def test_the_requested_version_is_the_next_release(
            tmp_path: Path,
            current: str,
            tag: str,
            requested: str,
        ) -> None:
            """The plan takes the request and still lists the merged work."""
            workspace = u.Tests.create_release_workspace(tmp_path, version=current)
            u.Tests.checkout_integration(workspace)
            TestsFlextInfraReleaseProtocol._tag(workspace, tag)
            u.Tests.merge_pull_request(workspace, "fix: repair the line")

            result = u.Tests.run_release_main(
                workspace, "--phase", "plan", "--target-version", requested
            )

            tm.that(result, eq=0)
            plan = TestsFlextInfraReleaseProtocol._plan(workspace)
            tm.that(plan.next, eq=requested)
            tm.that(plan.merges, eq=("fix: repair the line",))
            tm.ok(plan.releasable)

        @staticmethod
        @FlextInfraTestRunner.nodes.mark.slow
        @FlextInfraTestRunner.nodes.mark.parametrize(
            "requested",
            ["0.2.0rc0", "0.2.0rc1", "0.3"],
            ids=["older", "current", "invalid"],
        )
        def test_a_request_must_move_forward(
            tmp_path: Path,
            capsys: t.Tests.CaptureFixture[str],
            requested: str,
        ) -> None:
            """A request never repeats, rewinds or misspells the declared version."""
            workspace = u.Tests.create_release_workspace(tmp_path, version="0.2.0rc1")
            u.Tests.checkout_integration(workspace)
            TestsFlextInfraReleaseProtocol._tag(workspace, "v0.2.0rc1")

            result = u.Tests.run_release_main(
                workspace, "--phase", "plan", "--target-version", requested
            )

            tm.that(result, ne=0)
            output = capsys.readouterr()
            tm.that(output.out + output.err, has=requested)
            tm.fail(
                (
                    workspace / ".reports" / "release" / c.Infra.RELEASE_PLAN_FILENAME
                ).exists()
            )

        @staticmethod
        @FlextInfraTestRunner.nodes.mark.slow
        def test_work_after_an_untagged_development_line_keeps_it(
            tmp_path: Path,
        ) -> None:
            """A repository with no tag still plans once work lands on a -dev line."""
            workspace = u.Tests.create_release_workspace(tmp_path, version="0.2.0.dev1")
            u.Tests.checkout_integration(workspace)
            TestsFlextInfraReleaseProtocol._commit_merge_subject(
                workspace, "chore(release): v0.2.0.dev1"
            )
            u.Tests.merge_pull_request(workspace, "fix: repair the line")

            result = u.Tests.run_release_main(workspace, "--phase", "plan")

            tm.that(result, eq=0)
            tm.that(
                TestsFlextInfraReleaseProtocol._plan(workspace).next, eq="0.2.0.dev1"
            )

        @staticmethod
        @FlextInfraTestRunner.nodes.mark.slow
        def test_a_development_version_is_never_tagged(
            tmp_path: Path,
            capsys: t.Tests.CaptureFixture[str],
        ) -> None:
            """The merged commit of a development line earns no tag."""
            workspace = u.Tests.create_release_workspace(tmp_path, version="0.2.0.dev1")
            u.Tests.checkout_integration(workspace)
            TestsFlextInfraReleaseProtocol._commit_merge_subject(
                workspace, "chore(release): v0.2.0.dev1"
            )

            result = u.Tests.run_release_main(workspace, "--phase", "tag", "--apply")

            tm.that(result, ne=0)
            output = capsys.readouterr()
            tm.that(output.out + output.err, has="is never tagged")
            tm.that(u.Tests.git_capture(workspace, "tag", "-l").strip(), eq="")

        @staticmethod
        @FlextInfraTestRunner.nodes.mark.slow
        def test_a_development_line_is_never_published(
            tmp_path: Path,
            capsys: t.Tests.CaptureFixture[str],
        ) -> None:
            """A direct publish of a development version reads no receipt."""
            workspace = u.Tests.create_release_workspace(tmp_path, version="0.2.0.dev1")
            u.Tests.checkout_integration(workspace)

            result = u.Tests.run_release_main(
                workspace, "--phase", "publish", "--apply"
            )

            tm.that(result, ne=0)
            output = capsys.readouterr()
            tm.that(output.out + output.err, has="is never published")

    @FlextInfraTestRunner.nodes.mark.slow
    def test_final_tag_outorders_rc_for_patch_planning(self, tmp_path: Path) -> None:
        """Merged stable and RC tags use semantic ordering, not Git refname order."""
        workspace = self._released_workspace(tmp_path)
        self._tag(workspace, "v0.1.0rc9")
        u.Tests.merge_pull_request(workspace, "fix: repair after final release")
        plan = self._planned_release(workspace)
        tm.that(plan.previous_tag, eq="v0.1.0")
        tm.that(plan.next, eq="0.1.1")

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "subject", ["fix: member repair", "feat: member feature"]
    )
    @FlextInfraTestRunner.nodes.mark.parametrize("finalize", [False, True])
    def test_attached_member_inherits_workspace_maintenance_policy(
        self,
        tmp_path: Path,
        subject: str,
        *,
        finalize: bool,
    ) -> None:
        """Git attachment elects the enclosing policy without per-member copies."""
        workspace = u.Tests.create_release_workspace(tmp_path, version="3.7.1")
        tm.ok(
            u.Cli.yaml_dump(
                workspace / "config" / "infra.yaml",
                {
                    "Infra": {
                        "release": {
                            "maintenance_line": [3, 7],
                            "finalize_maintenance": finalize,
                        }
                    }
                },
            ),
        )
        member_seed = u.Tests.WorktreeFixture.self_named_project(
            tmp_path / "member-seed" / "member-project",
            "member-project",
        )
        tm.ok(u.Infra.replace_project_version(member_seed, "3.7.8"))
        u.Tests.commit_git_changes(
            member_seed,
            c.Infra.RELEASE_COMMIT_SUBJECT.format(version="3.7.8"),
        )
        (workspace / "member").mkdir()
        member = member_seed.rename(workspace / "member" / member_seed.name)
        u.Tests.WorktreeFixture.attach_submodule(
            workspace,
            member,
            distribution=member.name,
            relative_path=member.relative_to(workspace).as_posix(),
        )
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "submodule", "absorbgitdirs"],
                m.Cli.RunRequest(cwd=workspace),
            ).map(lambda _: True),
        )
        u.Tests.checkout_integration(member)
        self._tag(member, "v3.7.8")
        u.Tests.merge_pull_request(member, subject)
        result = u.Tests.run_release_main(member, "--phase", "plan")
        if finalize or subject.startswith("fix:"):
            tm.that(result, eq=0)
            tm.that(self._plan(member).next, eq="3.7.9")
        else:
            tm.that(result, ne=0)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_first_release_ships_a_final_version_unchanged(
        self,
        tmp_path: Path,
    ) -> None:
        """A final version without a tag is released as declared, never bumped."""
        workspace = u.Tests.create_release_workspace(tmp_path)
        u.Tests.merge_pull_request(workspace, "feat: history before the first tag")

        result = u.Tests.run_release_main(workspace, "--phase", "plan")

        plan = self._plan(workspace)
        tm.that(result, eq=0)
        tm.that(plan.next, eq=c.Tests.RELEASE_VERSION_BASE)
        tm.ok(plan.releasable)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_tagged_candidate_advances_to_the_next_candidate(
        self,
        tmp_path: Path,
    ) -> None:
        """Work after a candidate's tag ships the next one, never the final."""
        workspace = u.Tests.create_release_workspace(
            tmp_path,
            version=c.Tests.RELEASE_VERSION_PRERELEASE,
        )
        u.Tests.checkout_integration(workspace)
        self._tag(workspace, "v0.1.0rc0")
        u.Tests.merge_pull_request(workspace, "fix: repair the candidate")

        result = u.Tests.run_release_main(workspace, "--phase", "plan")

        plan = self._plan(workspace)
        tm.that(result, eq=0)
        tm.that(plan.next, eq=c.Tests.RELEASE_VERSION_NEXT_CANDIDATE)
        tm.that(plan.previous_tag, eq="v0.1.0rc0")
        tm.ok(plan.releasable)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_plan_ignores_higher_tag_outside_integration_history(
        self,
        tmp_path: Path,
    ) -> None:
        """A release on an unrelated branch cannot select this lane's baseline."""
        workspace = self._released_workspace(tmp_path)
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "switch", "-c", "unrelated-release"],
                m.Cli.RunRequest(cwd=workspace),
            ).map(lambda _: True),
        )
        self._commit_merge_subject(workspace, "chore(release): v9.0.0")
        self._tag(workspace, "v9.0.0")
        u.Tests.checkout_integration(workspace)
        u.Tests.merge_pull_request(workspace, "fix: repair the integrated runtime")

        plan = self._planned_release(workspace)

        tm.that(plan.previous_tag, eq="v0.1.0")
        tm.that(plan.next, eq="0.1.1")
        tm.ok(plan.releasable)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_final_version_is_ahead_of_its_own_prerelease_tag(
        self,
        tmp_path: Path,
    ) -> None:
        """A final version whose last tag is one of its pre-releases ships as declared.

        The release triple is shared, so only a comparison that keeps the
        pre-release segment sees that ``0.1.0`` follows ``v0.1.0rc2``.
        """
        workspace = u.Tests.create_release_workspace(tmp_path)
        u.Tests.checkout_integration(workspace)
        self._tag(workspace, "v0.1.0rc2")
        self._commit_merge_subject(workspace, "Merge pull request #4 from legacy/lane")
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "fetch", c.Infra.GIT_ORIGIN],
                m.Cli.RunRequest(cwd=workspace),
            ).map(lambda _: True),
        )

        plan = self._planned_release(workspace)
        tm.that(plan.next, eq=c.Tests.RELEASE_VERSION_BASE)
        tm.that(plan.previous_tag, eq="v0.1.0rc2")
        tm.ok(plan.releasable)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_declared_version_ahead_of_the_last_tag_is_the_next_release(
        self,
        tmp_path: Path,
    ) -> None:
        """A version declared beyond the last tag was decided before the protocol.

        It ships as declared; the titles merged since the tag (including
        GitHub's default merge subjects) are not consulted.
        """
        workspace = self._released_workspace(tmp_path)
        self._commit_merge_subject(workspace, "Merge pull request #3 from legacy/lane")
        tm.ok(u.Infra.replace_project_version(workspace, "0.2.0"))
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "commit", "-am", "chore: baseline 0.2.0"],
                m.Cli.RunRequest(cwd=workspace),
            ).map(lambda _: True),
        )
        # The fixture's origin is the repository itself: refresh the remote
        # ref so the integration base carries the declared version.
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "fetch", c.Infra.GIT_ORIGIN],
                m.Cli.RunRequest(cwd=workspace),
            ).map(lambda _: True),
        )

        plan = self._planned_release(workspace)
        tm.that(plan.next, eq="0.2.0")
        tm.that(plan.bump, eq=c.Infra.VersionBump.NONE)
        tm.ok(plan.releasable)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_pull_request_titles_decide_the_bump(self, tmp_path: Path) -> None:
        """The most significant Conventional title since the last tag wins.

        Include both regular and squashed PRs on the integration line. Direct
        work without a PR suffix and nested lane merges stay out.
        """
        workspace = self._released_workspace(tmp_path)
        base = u.Tests.git_capture(workspace, "branch", "--show-current").strip()
        u.Tests.git_run(workspace, "switch", "--create", "lane/adopting")
        (workspace / "LANE.md").write_text("lane\n", encoding="utf-8")
        u.Tests.commit_git_changes(workspace, "work: lane")
        u.Tests.git_run(workspace, "switch", base)
        u.Tests.merge_pull_request(workspace, "fix(core): patch level")
        u.Tests.git_run(workspace, "switch", "lane/adopting")
        u.Tests.git_run(workspace, "merge", "--no-ff", "-m", "merge: adopt base", base)
        u.Tests.git_run(workspace, "switch", base)
        u.Tests.git_run(
            workspace,
            "merge",
            "--no-ff",
            "-m",
            "feat(cli): minor level",
            "lane/adopting",
        )
        self._commit_merge_subject(workspace, "feat!: local work referencing #12")
        squash = "fix(cli): support structured output (#12)"
        self._commit_merge_subject(workspace, squash)
        u.Tests.merge_pull_request(workspace, "[WIP] merge origin/integration")

        result = u.Tests.run_release_main(workspace, "--phase", "plan")

        plan = self._plan(workspace)
        tm.that(result, eq=0)
        tm.that(plan.next, eq="0.2.0")
        tm.that(plan.bump, eq=c.Infra.VersionBump.MINOR)
        tm.that(plan.previous_tag, eq="v0.1.0")
        tm.that(
            plan.merges,
            eq=(
                "[WIP] merge origin/integration",
                squash,
                "feat(cli): minor level",
                "fix(core): patch level",
            ),
        )

    @FlextInfraTestRunner.nodes.mark.slow
    def test_breaking_marker_never_starts_a_major(self, tmp_path: Path) -> None:
        """``!`` is a breaking change a minor carries; X is only ever declared."""
        workspace = self._released_workspace(tmp_path)
        u.Tests.merge_pull_request(workspace, "fix!: remove the legacy surface")

        tm.that(self._planned_release(workspace).next, eq="0.2.0")

    @FlextInfraTestRunner.nodes.mark.slow
    def test_non_releasing_titles_release_nothing(self, tmp_path: Path) -> None:
        """Docs and chores keep the version; the plan is not releasable."""
        workspace = self._released_workspace(tmp_path)
        u.Tests.merge_pull_request(workspace, "docs: explain the protocol")

        plan = self._planned_release(workspace)
        tm.that(plan.next, eq=plan.current)
        tm.fail(plan.releasable)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_default_github_merge_subject_fails_loud(self, tmp_path: Path) -> None:
        """A merged pull request without its title carries no release truth."""
        workspace = self._released_workspace(tmp_path)
        u.Tests.merge_pull_request(workspace, "Merge pull request #7 from x/y")

        tm.that(u.Tests.run_release_main(workspace, "--phase", "plan"), ne=0)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_manual_version_edit_is_rejected(self, tmp_path: Path) -> None:
        """A hand-edited pyproject version fails the plan, naming the commit."""
        workspace = self._released_workspace(tmp_path)
        tm.ok(u.Infra.replace_project_version(workspace, "0.1.1"))
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "commit", "-am", "chore: bump"],
                m.Cli.RunRequest(cwd=workspace),
            ).map(lambda _: True),
        )

        tm.that(u.Tests.run_release_main(workspace, "--phase", "plan"), ne=0)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_protocol_release_commit_is_accepted(self, tmp_path: Path) -> None:
        """Only the release commit may carry the version it names."""
        workspace = self._released_workspace(tmp_path)
        tm.ok(u.Infra.replace_project_version(workspace, "0.1.1"))
        subject = c.Infra.RELEASE_COMMIT_SUBJECT.format(version="0.1.1")
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "commit", "-am", subject], m.Cli.RunRequest(cwd=workspace)
            ).map(lambda _: True)
        )

        plan = self._planned_release(workspace)
        tm.that(plan.next, eq="0.1.1")
        tm.fail(plan.releasable)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_repository_declared_integration_branch_governs_the_plan(
        self,
        tmp_path: Path,
    ) -> None:
        """A consumer integrating on its own declared line plans against it.

        The workspace policy line is not published here: only the repository's
        ``repository.integration`` declaration names the base the version guard
        compares against, exactly as a consumer that integrates on ``dev``.
        """
        workspace = self._released_workspace(tmp_path)
        declared = "integration/declared-line"
        codegen = workspace / "config" / c.Infra.CODEGEN_CONFIG_FILENAME
        codegen.parent.mkdir(parents=True, exist_ok=True)
        tm.ok(
            u.Cli.yaml_dump(
                codegen,
                {
                    "Infra": {
                        "codegen": {
                            "repository": {
                                "integration": {
                                    "provider": u.Tests.provider().name,
                                    "branch": declared,
                                },
                            },
                        },
                    },
                },
            ),
        )
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "add", "config"], m.Cli.RunRequest(cwd=workspace)
            ).map(lambda _: True)
        )
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "commit", "-m", "chore: declare integration"],
                m.Cli.RunRequest(cwd=workspace),
            ).map(lambda _: True),
        )
        published = u.Tests.git_capture(
            workspace,
            "for-each-ref",
            "--format=%(refname)",
            "refs/remotes/origin",
        )
        for reference in published.split():
            tm.ok(
                u.Cli.run(
                    [c.Infra.GIT, "update-ref", "-d", reference],
                    m.Cli.RunRequest(cwd=workspace),
                ).map(lambda _: True),
            )
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "update-ref", f"refs/remotes/origin/{declared}", "HEAD"],
                m.Cli.RunRequest(cwd=workspace),
            ).map(lambda _: True),
        )
        tm.ok(u.Infra.replace_project_version(workspace, "0.1.1"))
        subject = c.Infra.RELEASE_COMMIT_SUBJECT.format(version="0.1.1")
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "commit", "-am", subject], m.Cli.RunRequest(cwd=workspace)
            ).map(lambda _: True)
        )

        plan = self._planned_release(workspace)

        tm.that(plan.next, eq="0.1.1")

    @FlextInfraTestRunner.nodes.mark.slow
    def test_merged_release_commit_awaits_its_tag_from_any_head(
        self,
        tmp_path: Path,
    ) -> None:
        """GitHub's merged form of the release commit, below HEAD, ends the plan.

        The merge appends the pull-request number to the subject, and CI plans
        on a synthetic merge commit above it; neither may reopen the release
        nor consult the titles merged before it.
        """
        workspace = self._released_workspace(tmp_path)
        self._commit_merge_subject(workspace, "Merge pull request #7 from legacy/lane")
        tm.ok(u.Infra.replace_project_version(workspace, "0.1.1"))
        merged_subject = (
            f"{c.Infra.RELEASE_COMMIT_SUBJECT.format(version='0.1.1')} (#8)"
        )
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "commit", "-am", merged_subject],
                m.Cli.RunRequest(cwd=workspace),
            ).map(lambda _: True),
        )
        self._commit_merge_subject(workspace, "Merge abc123 into def456")

        plan = self._planned_release(workspace)
        tm.that(plan.next, eq="0.1.1")
        tm.that(plan.bump, eq=c.Infra.VersionBump.NONE)
        tm.fail(plan.releasable)

    def _untagged_release_workspace(
        self, tmp_path: Path, meanwhile: str = "", adopted: str = ""
    ) -> Path:
        """Return a workspace whose HEAD is the untagged ``v0.12.2`` release commit.

        ``meanwhile`` and ``adopted`` title pull requests landed while the
        release lane was open; HEAD is then the merge that landed that lane. The
        lane ran again over ``adopted``, which its notes therefore list.

        Returns:
            A workspace released at ``v0.12.1`` carrying ``chore(release): v0.12.2``.

        """
        workspace = u.Tests.create_release_workspace(tmp_path, version="0.12.1")
        u.Tests.checkout_integration(workspace)
        u.Tests.merge_pull_request(workspace, "fix(core): already released")
        self._tag(workspace, "v0.12.1")
        u.Tests.merge_pull_request(workspace, "fix(core): awaiting release")
        line = u.Tests.git_capture(workspace, "branch", "--show-current").strip()
        if meanwhile or adopted:
            u.Tests.git_capture(workspace, "switch", "--create", "release/next")
        tm.ok(u.Infra.replace_project_version(workspace, "0.12.2"))
        subject = c.Infra.RELEASE_COMMIT_SUBJECT.format(version="0.12.2")
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "commit", "-am", subject],
                m.Cli.RunRequest(cwd=workspace),
            ).map(lambda _: True),
        )
        if adopted:
            u.Tests.git_capture(workspace, "switch", line)
            u.Tests.merge_pull_request(workspace, adopted)
            u.Tests.git_capture(workspace, "switch", "release/next")
            u.Tests.git_capture(workspace, "merge", "--no-ff", "--no-edit", line)
            self._commit_merge_subject(workspace, subject)
        if meanwhile or adopted:
            u.Tests.git_capture(workspace, "switch", line)
            if meanwhile:
                u.Tests.merge_pull_request(workspace, meanwhile)
            u.Tests.git_capture(
                workspace, "merge", "--no-ff", "-m", f"{subject} (#9)", "release/next"
            )
        return workspace

    @FlextInfraTestRunner.nodes.mark.slow
    def test_untagged_release_commit_at_head_awaits_its_tag(
        self,
        tmp_path: Path,
    ) -> None:
        """HEAD on the untagged release commit keeps the version for the tag job."""
        workspace = self._untagged_release_workspace(tmp_path)

        plan = self._planned_release(workspace)

        tm.that(plan.next, eq="0.12.2")
        tm.that(plan.bump, eq=c.Infra.VersionBump.NONE)
        tm.that(plan.merges, eq=())
        tm.fail(plan.releasable)

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("lane", "merge_title", "expected"),
        [
            (("", ""), "", ()),
            (("", ""), "feat(cli): later work", ("feat(cli): later work",)),
            (
                ("fix(core): while the lane was open", ""),
                "feat(cli): later work",
                ("feat(cli): later work", "fix(core): while the lane was open"),
            ),
            (
                ("", "fix(core): adopted by a lane rerun"),
                "feat(cli): later work",
                ("feat(cli): later work",),
            ),
        ],
    )
    def test_untagged_release_commit_with_later_work_is_superseded(
        self,
        tmp_path: Path,
        lane: tuple[str, str],
        merge_title: str,
        expected: tuple[str, ...],
    ) -> None:
        """Report only the merges the untagged release does not already list."""
        meanwhile, adopted = lane
        workspace = self._untagged_release_workspace(tmp_path, meanwhile, adopted)
        if merge_title:
            u.Tests.merge_pull_request(workspace, merge_title)
            u.Tests.merge_pull_request(workspace, "Merge abc123 into def456")
        else:
            self._commit_merge_subject(workspace, "docs: later work on the line")

        plan = self._planned_release(workspace)

        tm.that(plan.current, eq="0.12.2")
        tm.that(plan.next, eq="0.12.3")
        tm.that(plan.bump, eq=c.Infra.VersionBump.PATCH)
        tm.that(plan.previous_tag, eq="v0.12.1")
        tm.that(plan.merges, eq=expected)
        tm.ok(plan.releasable)
        tm.that(u.Tests.git_capture(workspace, "tag", "--list").split(), eq=["v0.12.1"])

    class TestsReleaseLane:
        """Release-lane phases: open the pull request and resume it idempotently."""

        @staticmethod
        def test_release_rejects_unexpected_lock_and_gitlink_changes(
            tmp_path: Path,
        ) -> None:
            """The candidate may carry only the expected root lock change."""
            root = u.Tests.create_release_workspace(tmp_path)
            lock = root / c.Infra.UV_LOCK_FILENAME
            lock.write_bytes(b"expected root lock\n")
            expected = lock.read_bytes()
            u.Tests.commit_git_changes(root, "Record release fixture lock")
            base = u.Tests.git_capture(root, "rev-parse", "HEAD").strip()
            verify = u.Infra.verify_release_locks
            tm.ok(verify(root, expected, base))

            mise = root / c.Infra.MISE_LOCK_FILENAME
            mise.write_text("unapproved lock change\n", encoding="utf-8")
            tm.fail(verify(root, expected, base))
            mise.unlink()

            u.Tests.git_capture(
                root, "update-index", "--add", "--cacheinfo", f"160000,{base},member"
            )
            tm.fail(verify(root, expected, base))
            u.Tests.git_capture(root, "commit", "-m", "Record the unauthorized gitlink")
            tm.fail(u.Infra.verify_release_committed_paths(root, base), has="gitlinks")

        @staticmethod
        @FlextInfraTestRunner.nodes.mark.slow
        @FlextInfraTestRunner.nodes.mark.usefixtures("isolated_gate_admission")
        def test_apply_opens_the_release_pull_request(
            tmp_path: Path,
            hermetic_git_environment: Mapping[str, str],
            release_lane_copy: Path,
        ) -> None:
            """Stamp, commit on the release lane, push it, and open the pull request."""
            with _lane_with_shim(
                tmp_path,
                hermetic_git_environment,
                prepared=release_lane_copy,
            ) as (workspace, gh_log):
                integration = u.Tests.integration_branch(workspace)
                # flext-core caches the parsed pyproject per process; a warm cache
                # holding the pre-stamp document must not leak into the projections.
                tm.ok(u.Infra.read_project_metadata_result(workspace))
                manifest = workspace / c.PYPROJECT_FILENAME
                expected = tm.ok(
                    u.Infra.render_project_version(
                        manifest.read_text(encoding="utf-8"),
                        c.Tests.RELEASE_VERSION_NEXT_CANDIDATE,
                    )
                )
                locks = tuple(
                    (workspace / name, (workspace / name).read_text(encoding="utf-8"))
                    for name in u.Tests.git_capture(
                        workspace,
                        "ls-files",
                        "--",
                        f"*{c.Infra.UV_LOCK_FILENAME}",
                    ).splitlines()
                )
                tm.that(locks, truth=True)

                result = u.Tests.run_release_main(
                    workspace,
                    "--phase",
                    "version",
                    "--apply",
                )

                tm.that(result, eq=0)
                tm.ok(
                    u.Infra.current_workspace_version(workspace),
                    eq=c.Tests.RELEASE_VERSION_NEXT_CANDIDATE,
                )
                tm.ok((workspace / "docs" / "CHANGELOG.md").is_file())
                head = tm.ok(
                    u.Cli.run(
                        [c.Infra.GIT, "log", "-1", "--format=%s"],
                        m.Cli.RunRequest(cwd=workspace),
                    ).map(lambda output: output.stdout.strip()),
                ).strip()
                tm.that(
                    head,
                    eq=c.Infra.RELEASE_COMMIT_SUBJECT.format(
                        version=c.Tests.RELEASE_VERSION_NEXT_CANDIDATE
                    ),
                )
                # The docs projections render the version; the release commit
                # carries them regenerated, so the lane is a `gen check` fixed point.
                # Resolution stays owned by make upg, not the version operation.
                committed = tm.ok(
                    u.Cli.run(
                        [
                            c.Infra.GIT,
                            "show",
                            "--name-only",
                            "--format=",
                            c.Infra.GIT_HEAD,
                        ],
                        m.Cli.RunRequest(cwd=workspace),
                    ).map(lambda output: output.stdout.strip()),
                )
                tm.that(manifest.read_text(encoding="utf-8"), eq=expected)
                tm.that(
                    committed,
                    has=[
                        c.PYPROJECT_FILENAME,
                        c.Infra.UV_LOCK_FILENAME,
                        "docs/index.md",
                    ],
                    lacks="Makefile",
                )
                for lock, before in locks:
                    if lock == workspace / c.Infra.UV_LOCK_FILENAME:
                        anchor = (
                            f'name = "{c.Tests.WORKSPACE_PROJECT_NAME}"\nversion = '
                        )
                        expected_lock = before.replace(
                            f'{anchor}"{c.Tests.RELEASE_VERSION_PRERELEASE}"',
                            f'{anchor}"{c.Tests.RELEASE_VERSION_NEXT_CANDIDATE}"',
                            1,
                        )
                        tm.that(expected_lock, ne=before)
                    else:
                        expected_lock = before
                        tm.that(committed, lacks=lock.relative_to(workspace).as_posix())
                    tm.that(lock.read_text(encoding="utf-8"), eq=expected_lock)
                tm.that(
                    (workspace / "docs" / "index.md").read_text(encoding="utf-8"),
                    has=f"- Version: `{c.Tests.RELEASE_VERSION_NEXT_CANDIDATE}`",
                    lacks=c.Tests.RELEASE_VERSION_PRERELEASE,
                )
                tm.that(
                    u.Infra.git_status(
                        m.Infra.GitStatusRequest(repo_root=workspace),
                    ).value.dirty,
                    eq=False,
                )
                tm.that(
                    tm.ok(
                        u.Cli.run(
                            [c.Infra.GIT, "branch", "--show-current"],
                            m.Cli.RunRequest(cwd=workspace),
                        ).map(lambda output: output.stdout.strip()),
                    ).strip(),
                    eq=c.Infra.RELEASE_BRANCH,
                )
                remote_ref = tm.ok(
                    u.Cli.run(
                        [
                            c.Infra.GIT,
                            "rev-parse",
                            f"refs/heads/{c.Infra.RELEASE_BRANCH}",
                        ],
                        m.Cli.RunRequest(cwd=tmp_path / "remote" / "origin.git"),
                    ).map(lambda output: output.stdout.strip()),
                ).strip()
                tm.that(len(remote_ref), eq=40)
                recorded = gh_log.read_text(encoding="utf-8")
                tm.that(
                    recorded,
                    has=(
                        "api --method POST repos/{owner}/{repo}/pulls "
                        f"-f base={integration} -f head={c.Infra.RELEASE_BRANCH}"
                    ),
                )
                tm.that(
                    recorded,
                    has="-f title=chore(release): "
                    f"v{c.Tests.RELEASE_VERSION_NEXT_CANDIDATE}",
                )

        @staticmethod
        @FlextInfraTestRunner.nodes.mark.slow
        @FlextInfraTestRunner.nodes.mark.usefixtures("isolated_gate_admission")
        def test_a_declared_release_after_a_tag_prints_its_notes(
            declared_release_lane: Path,
        ) -> None:
            """A declared version lists no title and is not a first release."""
            notes = u.Tests.git_capture(
                declared_release_lane,
                "show",
                f"{c.Infra.RELEASE_BRANCH}:docs/releases/v0.2.0.md",
            )

            tm.that(notes, has="- The value is set.")
            tm.that(notes, lacks="Initial tagged release")

        @staticmethod
        @FlextInfraTestRunner.nodes.mark.slow
        @FlextInfraTestRunner.nodes.mark.usefixtures("isolated_gate_admission")
        def test_rerun_continues_the_lane_without_a_second_commit(
            opened_release_lane: Path,
        ) -> None:
            """A retry from the integration branch is idempotent on the open lane."""
            integration = u.Tests.integration_branch(opened_release_lane)

            _apply_release_version(opened_release_lane, integration)

            lane_subjects = u.Tests.git_capture(
                opened_release_lane,
                "log",
                "--format=%s",
                f"{integration}..{c.Infra.RELEASE_BRANCH}",
            ).splitlines()
            tm.that(
                lane_subjects,
                eq=[
                    c.Infra.RELEASE_COMMIT_SUBJECT.format(
                        version=c.Tests.RELEASE_VERSION_NEXT_CANDIDATE
                    )
                ],
            )
            notes = u.Tests.git_capture(
                opened_release_lane,
                "show",
                f"{c.Infra.RELEASE_BRANCH}:docs/releases/"
                f"v{c.Tests.RELEASE_VERSION_NEXT_CANDIDATE}.md",
            )
            tm.that(notes, has="- The value is set.")
            tm.that(notes, lacks="set the value")
            tm.that(notes, has="untold change")
            tm.that(
                u.Tests.git_capture(
                    opened_release_lane,
                    "ls-tree",
                    "-r",
                    "--name-only",
                    c.Infra.RELEASE_BRANCH,
                    "--",
                    c.Infra.RELEASE_NOTES_DIRECTORY,
                ).strip(),
                eq="",
            )

        @staticmethod
        @FlextInfraTestRunner.nodes.mark.slow
        @FlextInfraTestRunner.nodes.mark.usefixtures("isolated_gate_admission")
        @FlextInfraTestRunner.nodes.mark.parametrize("fetched", [True, False])
        def test_an_open_request_holds_against_a_later_merge(
            development_release_lane: Path, *, fetched: bool
        ) -> None:
            """The automatic run keeps the version the lane on origin was asked for."""
            integration = u.Tests.integration_branch(development_release_lane)
            u.Tests.merge_pull_request(development_release_lane, "fix: repair")
            u.Tests.git_run(
                development_release_lane, "push", c.Infra.GIT_ORIGIN, integration
            )
            if not fetched:
                # The writing path asks origin for a lane this checkout never saw.
                for ref in (
                    f"refs/heads/{c.Infra.RELEASE_BRANCH}",
                    f"refs/remotes/{c.Infra.GIT_ORIGIN}/{c.Infra.RELEASE_BRANCH}",
                ):
                    u.Tests.git_run(development_release_lane, "update-ref", "-d", ref)

            _apply_release_version(development_release_lane, integration)

            manifest = u.Tests.git_capture(
                development_release_lane,
                "show",
                f"{c.Infra.RELEASE_BRANCH}:{c.PYPROJECT_FILENAME}",
            )
            tm.that(manifest, has='version = "0.2.0.dev1"')

        @staticmethod
        @FlextInfraTestRunner.nodes.mark.slow
        @FlextInfraTestRunner.nodes.mark.usefixtures("isolated_gate_admission")
        def test_a_pull_request_checkout_plans_the_held_request(
            development_release_lane: Path,
        ) -> None:
            """A checkout without branches or credentials still plans the held one."""
            integration = u.Tests.integration_branch(development_release_lane)
            u.Tests.merge_pull_request(development_release_lane, "fix: repair")
            u.Tests.git_run(
                development_release_lane, "push", c.Infra.GIT_ORIGIN, integration
            )
            u.Tests.git_run(development_release_lane, "switch", "--detach")
            u.Tests.git_run(
                development_release_lane,
                "branch",
                "--delete",
                "--force",
                integration,
                c.Infra.RELEASE_BRANCH,
            )

            planned = u.Tests.run_release_main(
                development_release_lane, "--phase", "plan"
            )

            tm.that(planned, eq=0)
            tm.that(
                TestsFlextInfraReleaseProtocol._plan(development_release_lane).next,
                eq="0.2.0.dev1",
            )

            u.Tests.git_run(
                development_release_lane,
                "remote",
                "set-url",
                c.Infra.GIT_ORIGIN,
                str(development_release_lane / "absent.git"),
            )
            for arguments in (("--phase", "plan"), ("--phase", "plan", "--apply")):
                offline = u.Tests.run_release_main(development_release_lane, *arguments)

                tm.that(offline, eq=0)
                tm.that(
                    TestsFlextInfraReleaseProtocol._plan(development_release_lane).next,
                    eq="0.2.0.dev1",
                )
            # A refreshing read fails when the remote cannot answer.
            tm.fail(
                u.Infra.git_lane_trailer(
                    m.Infra.GitRemoteBranchRequest(
                        repo_root=development_release_lane,
                        branch=c.Infra.RELEASE_BRANCH,
                    ),
                    f"{c.Infra.GIT_ORIGIN}/{integration}",
                    c.Infra.RELEASE_REQUEST_TRAILER,
                )
            )

        @staticmethod
        @FlextInfraTestRunner.nodes.mark.slow
        @FlextInfraTestRunner.nodes.mark.usefixtures("isolated_gate_admission")
        def test_asking_for_the_version_the_lane_carries_records_it(
            opened_release_lane: Path,
        ) -> None:
            """A request that changes no file still holds the lane."""
            integration = u.Tests.integration_branch(opened_release_lane)

            _apply_release_version(
                opened_release_lane,
                integration,
                "--target-version",
                c.Tests.RELEASE_VERSION_NEXT_CANDIDATE,
            )

            recorded = u.Tests.git_capture(
                opened_release_lane,
                "log",
                "--format=%(trailers:key=Release-Requested,valueonly)",
                f"{integration}..{c.Infra.RELEASE_BRANCH}",
            ).split()
            tm.that(recorded, eq=[c.Tests.RELEASE_VERSION_NEXT_CANDIDATE])

        @staticmethod
        @FlextInfraTestRunner.nodes.mark.slow
        @FlextInfraTestRunner.nodes.mark.usefixtures("isolated_gate_admission")
        def test_a_development_line_keeps_its_notes_for_the_release(
            development_release_lane: Path,
        ) -> None:
            """Opening a -dev line stamps the version and publishes nothing."""
            tracked = u.Tests.git_capture(
                development_release_lane,
                "ls-tree",
                "-r",
                "--name-only",
                c.Infra.RELEASE_BRANCH,
            ).splitlines()

            tm.that(
                tracked,
                has=[
                    f"{c.Infra.RELEASE_NOTES_DIRECTORY}/+value.fix.md",
                    f"{c.Infra.RELEASE_NOTES_DIRECTORY}/+line-0-2-0-dev1.internal.md",
                ],
                lacks="docs/releases/v0.2.0.dev1.md",
            )
            tm.that(
                u.Tests.git_capture(
                    development_release_lane,
                    "show",
                    f"{c.Infra.RELEASE_BRANCH}:{c.PYPROJECT_FILENAME}",
                ),
                has='version = "0.2.0.dev1"',
            )

    class TestsAdmission:
        """Version and tag admission against real Git state."""

        @staticmethod
        @FlextInfraTestRunner.nodes.mark.slow
        def test_release_version_refuses_a_dirty_checkout(
            tmp_path: Path,
            capsys: t.Tests.CaptureFixture[str],
        ) -> None:
            """The lane admits only a clean integration checkout; no receipt exists."""
            with _lane_with_shim(tmp_path) as (
                workspace,
                gh_log,
            ):
                (workspace / "stray.txt").write_text("wip\n", encoding="utf-8")
                result = u.Tests.run_release_main(
                    workspace,
                    "--phase",
                    "version",
                    "--apply",
                )
                tm.that(result, ne=0)
                output = capsys.readouterr()
                tm.that(output.out + output.err, has="requires a clean checkout")
                tm.that(
                    u.Tests.git_capture(workspace, "branch", "--show-current"),
                    eq=u.Tests.integration_branch(workspace),
                )
                tm.ok(
                    u.Infra.current_workspace_version(workspace),
                    eq=c.Tests.RELEASE_VERSION_PRERELEASE,
                )
                tm.that(gh_log.exists(), eq=False)

        @staticmethod
        @FlextInfraTestRunner.nodes.mark.slow
        def test_pull_request_title_is_validated_when_given(tmp_path: Path) -> None:
            """A CI check passes a title; only a Conventional title is accepted."""
            workspace = u.Tests.create_release_workspace(tmp_path)
            accepted = u.Tests.run_release_main(
                workspace,
                "--phase",
                "plan",
                "--pr-title",
                "feat(core): accepted",
            )
            rejected = u.Tests.run_release_main(
                workspace,
                "--phase",
                "plan",
                "--pr-title",
                "Accepted without a type",
            )
            tm.that(accepted, eq=0)
            tm.that(rejected, ne=0)

        @staticmethod
        @FlextInfraTestRunner.nodes.mark.slow
        def test_dry_run_changes_nothing(tmp_path: Path) -> None:
            """Without apply the plan is reported and the checkout is untouched."""
            workspace = _release_lane_workspace(tmp_path)
            tm.that(u.Tests.run_release_main(workspace, "--phase", "version"), eq=0)
            tm.ok(
                u.Infra.current_workspace_version(workspace),
                eq=c.Tests.RELEASE_VERSION_PRERELEASE,
            )
            tm.fail((workspace / "docs").exists())

        @staticmethod
        @FlextInfraTestRunner.nodes.mark.slow
        def test_dirty_checkout_is_refused(tmp_path: Path) -> None:
            """A release commit never absorbs unrelated working-tree changes."""
            workspace = _release_lane_workspace(tmp_path)
            (workspace / "stray.txt").write_text("wip\n", encoding="utf-8")
            tm.that(
                u.Tests.run_release_main(workspace, "--phase", "version", "--apply"),
                ne=0,
            )

        @staticmethod
        @FlextInfraTestRunner.nodes.mark.slow
        def test_non_integration_branch_is_refused(tmp_path: Path) -> None:
            """The release pull request is cut from the integration branch only."""
            workspace = u.Tests.create_release_workspace(
                tmp_path,
                version=c.Tests.RELEASE_VERSION_PRERELEASE,
            )
            tm.that(
                u.Tests.run_release_main(workspace, "--phase", "version", "--apply"),
                ne=0,
            )

        @staticmethod
        @FlextInfraTestRunner.nodes.mark.slow
        def test_nothing_to_release_is_a_clean_no_op(tmp_path: Path) -> None:
            """A tagged repository with no releasing titles opens no pull request."""
            workspace = TestsFlextInfraReleaseProtocol._released_workspace(tmp_path)
            u.Tests.merge_pull_request(workspace, "docs: nothing to ship")
            tm.that(
                u.Tests.run_release_main(workspace, "--phase", "version", "--apply"),
                eq=0,
            )
            tm.that(
                tm.ok(
                    u.Cli.run(
                        [c.Infra.GIT, "branch", "--list", c.Infra.RELEASE_BRANCH],
                        m.Cli.RunRequest(cwd=workspace),
                    ).map(lambda output: output.stdout.strip()),
                ).strip(),
                eq="",
            )

        @staticmethod
        @FlextInfraTestRunner.nodes.mark.slow
        @FlextInfraTestRunner.nodes.mark.usefixtures("isolated_gate_admission")
        def test_merged_release_commit_is_tagged_and_pushed(
            tmp_path: Path,
            merged_release_lane: Path,
        ) -> None:
            """After the release pull request merges, HEAD earns its tag once."""
            candidate = c.Tests.RELEASE_VERSION_NEXT_CANDIDATE
            for _ in ("first", "rerun"):
                tm.that(
                    u.Tests.run_release_main(
                        merged_release_lane, "--phase", "tag", "--apply"
                    ),
                    eq=0,
                )
            for repository in (merged_release_lane, tmp_path / "remote" / "origin.git"):
                tm.that(
                    u.Tests.git_capture(
                        repository, "tag", "-l", f"v{candidate}"
                    ).strip(),
                    eq=f"v{candidate}",
                )

        @staticmethod
        @FlextInfraTestRunner.nodes.mark.slow
        def test_head_without_release_commit_is_refused(tmp_path: Path) -> None:
            """Only the protocol's release commit may be tagged."""
            workspace = TestsFlextInfraReleaseProtocol._released_workspace(tmp_path)
            u.Tests.merge_pull_request(workspace, "feat: not a release commit")
            tm.that(
                u.Tests.run_release_main(workspace, "--phase", "tag", "--apply"),
                ne=0,
            )
