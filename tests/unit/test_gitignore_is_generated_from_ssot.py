"""Tests that this repository's ``.ignore`` is reproducible from config.

The generator filters the shared policy by the repository profile. Workspace
roots receive the ordered whitelist while standalone projects receive only
universal ignore sections. This test follows that same typed topology instead
of freezing the workspace projection into every repository.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from tests import FlextInfraTestRunner, c, config, tm, u

# Real ignore-policy verification dominates this module; measured 2.058 s at
# load5 55 against the 2 s ordinary budget (flext-0eqr6).
pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraGitignoreIsGeneratedFromSsot:
    """Tests for ``FlextInfraGitignoreIsGeneratedFromSsot``."""

    @staticmethod
    def _repository_root() -> Path:
        """Return the workspace root that owns this checkout.

        Returns:
            The workspace root that owns this checkout.

        """
        return Path(__file__).resolve().parents[2]

    @staticmethod
    def _is_allowed_by_policy(rendered: str, relative_path: str) -> bool:
        """Return whether one policy snapshot keeps *relative_path* trackable.

        Returns:
            Whether one policy snapshot keeps *relative_path* trackable.

        """
        return u.Tests.is_tracked_under(rendered, relative_path)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_every_managed_file_survives_the_ignore_policy(self) -> None:
        """No committed managed artifact is ignored by the shipped policy.

        ``codegen conform`` creates every entry of ``managed_files`` and then
        verifies the tree through git. A whitelist that blocks one of those
        paths makes the artifact untrackable, so conform re-reports it as a new
        file on every run and the whole transaction never converges.
        """
        committed = config.Infra.codegen.managed_file_specs
        rendered = (
            "\n".join(u.Tests.ignore_patterns_for(self._repository_root())) + "\n"
        )
        blocked = tuple(
            item.path.as_posix()
            for item in committed
            if not self._is_allowed_by_policy(rendered, item.path.as_posix())
        )

        tm.that(blocked, eq=())

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_openmoat_host_policy_is_ignored_in_infra_and_consumers(
        infra_project_root: Path,
    ) -> None:
        """Keep host policy projections untracked in Infra and its consumers."""
        source = tm.ok(
            u.Infra.render_project_gitignore(
                config.Infra.codegen,
                profile=c.Infra.MakeProfile.STANDALONE,
                project_name=config.Infra.name,
                project_dir=infra_project_root,
            ),
        )
        consumer = tm.ok(
            u.Infra.render_project_gitignore(
                config.Infra.codegen,
                profile=c.Infra.MakeProfile.STANDALONE,
                project_name="probe-project",
            ),
        )
        policy = ".moat/policy.yaml"
        tm.that(u.Tests.is_tracked_under(source, policy), eq=False)
        tm.that(u.Tests.is_tracked_under(consumer, policy), eq=False)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_session_plugin_state_is_ignored_in_every_profile() -> None:
        """State a session plugin writes beside the sources is never trackable."""
        state_files = (
            ".code-review-graph/write.lock",
            ".cto-toolkit/learning/patterns.jsonl",
            ".harnesskit/session-logs/session.json",
            ".mimosa/hook-state/state.json",
            ".omo/state.json",
            ".sisyphus/state.json",
            ".zcode/plans/plan.md",
        )
        workspace = u.Tests.workspace_spec(u.Tests.repository_ref("probe-root"))
        for profile in (
            c.Infra.MakeProfile.STANDALONE,
            c.Infra.MakeProfile.WORKSPACE,
        ):
            rendered = tm.ok(
                u.Infra.render_project_gitignore(
                    config.Infra.codegen,
                    profile=profile,
                    project_name="probe-root",
                    workspace=workspace,
                ),
            )
            trackable = tuple(
                path for path in state_files if u.Tests.is_tracked_under(rendered, path)
            )
            tm.that(trackable, eq=())

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_runtime_skill_links_are_ignored_in_every_provider_tree() -> None:
        """A runtime skill link is never trackable; an authored skill stays so."""
        workspace = u.Tests.workspace_spec(u.Tests.repository_ref("probe-root"))
        for profile in (
            c.Infra.MakeProfile.STANDALONE,
            c.Infra.MakeProfile.WORKSPACE,
        ):
            rendered = tm.ok(
                u.Infra.render_project_gitignore(
                    config.Infra.codegen,
                    profile=profile,
                    project_name="probe-root",
                    workspace=workspace,
                ),
            )
            for tree in ("agents", "claude", "codex", "cursor", "gemini", "opencode"):
                skills = f".{tree}/skills"
                for name in (
                    "core.gc-mail",
                    "gascity.mayor",
                    "gc.mayor",
                    ".gc-skill-ownership.json",
                ):
                    tm.that(
                        u.Tests.is_tracked_under(rendered, f"{skills}/{name}"),
                        eq=False,
                    )
            for authored in (
                "project-review/SKILL.md",
                "project.lane-ops/SKILL.md",
                ".agents-governance.json",
            ):
                tm.that(
                    u.Tests.is_tracked_under(rendered, f".agents/skills/{authored}"),
                    eq=True,
                )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_tracker_runtime_state_is_ignored_in_every_profile() -> None:
        """Tracker state lives in the project at runtime and is never trackable.

        Operator order 2026-12-25, which replaces the one of 2026-12-17: the
        host writes this state in the project, outside Git, and the generated
        ignore file lists it. Authored skills stay trackable.
        """
        workspace = u.Tests.workspace_spec(u.Tests.repository_ref("probe-root"))
        for profile in (
            c.Infra.MakeProfile.STANDALONE,
            c.Infra.MakeProfile.WORKSPACE,
        ):
            rendered = tm.ok(
                u.Infra.render_project_gitignore(
                    config.Infra.codegen,
                    profile=profile,
                    project_name="probe-root",
                    workspace=workspace,
                ),
            )
            for state in (
                ".beads/config.yaml",
                ".beads/metadata.json",
                ".beads/state",
                ".beads-credential-key",
                ".dolt/noms/manifest",
                ".dolt/state",
                ".gc/settings.json",
            ):
                tm.that(u.Tests.is_tracked_under(rendered, state), eq=False)
            tm.that(
                u.Tests.is_tracked_under(
                    rendered,
                    ".opencode/skills/project-review/SKILL.md",
                ),
                eq=True,
            )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_the_local_exclude_can_hide_provider_runtime_state() -> None:
        """The rendered body never re-includes what a local exclude names.

        Git reads ``.git/info/exclude`` before ``.gitignore`` and the last match
        wins, so the local lines come first here.
        """
        runtime_state = (
            ".agents/skills/core.gc-probe",
            ".claude/skills/core.gc-probe",
            ".codex/skills/core.gc-probe",
            ".cursor/skills/core.gc-probe",
            ".gemini/skills/core.gc-probe",
            ".opencode/skills/core.gc-probe",
        )
        workspace = u.Tests.workspace_spec(u.Tests.repository_ref("probe-root"))
        for profile in (
            c.Infra.MakeProfile.STANDALONE,
            c.Infra.MakeProfile.WORKSPACE,
        ):
            rendered = tm.ok(
                u.Infra.render_project_gitignore(
                    config.Infra.codegen,
                    profile=profile,
                    project_name="probe-root",
                    workspace=workspace,
                ),
            )
            policy = "\n".join((*runtime_state, rendered))
            trackable = tuple(
                path for path in runtime_state if u.Tests.is_tracked_under(policy, path)
            )
            tm.that(trackable, eq=())

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_vendored_package_directory_is_trackable() -> None:
        """A vendored tree inside the package stays tracked and therefore packaged.

        Why (flext-f6gqq): hatchling honours .ignore, so an unanchored
        ``vendor/`` rule silently dropped ``src/<pkg>/vendor`` from the wheel
        while still ignoring the root-level vendor tree it was meant for.
        """
        rendered = tm.ok(
            u.Infra.render_project_gitignore(
                config.Infra.codegen,
                profile=c.Infra.MakeProfile.STANDALONE,
                project_name="probe-project",
            ),
        )

        tm.that(
            u.Tests.is_tracked_under(
                rendered,
                "src/probe_project/vendor/docx/document.py",
            ),
            eq=True,
        )
        tm.fail(u.Tests.is_tracked_under(rendered, "vendor/module.go"))

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_declared_projects_are_trackable_under_the_rendered_policy() -> None:
        """A project declared in the manifest is trackable in the rendered body.

        The workspace policy denies every top-level directory (``/*`` and
        ``/*/``), so a governed project only becomes trackable when the whitelist
        is derived from the live topology. Arbitrary project paths are used —
        including a nested one, whose every ancestor must be unignored — so the
        contract holds for any manifest instead of freezing today's projects.
        """
        projects = ("probe-project", "nested/probe-project")
        workspace = u.Tests.workspace_spec(
            u.Tests.repository_ref("probe-root"),
            subprojects=tuple(
                u.Tests.repository_ref(
                    Path(item).name,
                    path=Path(item),
                    role=c.Infra.MakeProfile.STANDALONE,
                )
                for item in projects
            ),
        )

        rendered = tm.ok(
            u.Infra.render_project_gitignore(
                config.Infra.codegen,
                profile=c.Infra.MakeProfile.WORKSPACE,
                project_name="probe-root",
                workspace=workspace,
            ),
        )

        blocked = tuple(
            project
            for project in projects
            if not u.Tests.is_tracked_under(rendered, f"{project}/pyproject.toml")
        )

        tm.that(blocked, eq=())
