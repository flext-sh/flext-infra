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
        managed = tuple(item.path.as_posix() for item in committed)

        tm.that(u.Tests.tracked_under(rendered, managed), eq=frozenset(managed))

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
            tm.that(u.Tests.tracked_under(rendered, state_files), eq=frozenset())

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
            links = tuple(
                f".{tree}/skills/{name}"
                for tree in (
                    "agents",
                    "claude",
                    "codex",
                    "cursor",
                    "gemini",
                    "opencode",
                )
                for name in (
                    "core.gc-mail",
                    "gascity.mayor",
                    "gc.mayor",
                    ".gc-skill-ownership.json",
                )
            )
            authored = tuple(
                f".agents/skills/{name}"
                for name in (
                    "project-review/SKILL.md",
                    "project.lane-ops/SKILL.md",
                    ".agents-governance.json",
                )
            )
            tm.that(
                u.Tests.tracked_under(rendered, (*links, *authored)),
                eq=frozenset(authored),
            )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_gitignore_ignores_tracker_state_and_keeps_authored_skills() -> None:
        """Every project ignores the tracker's state and its credential.

        Gas City lines stay out: the environment that enables it writes them to
        ``.git/info/exclude``. Authored skills stay trackable.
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
            for state in (".beads/state", ".beads-credential-key", ".dolt/state"):
                tm.that(u.Tests.is_tracked_under(rendered, state), eq=False)
            for marker in (".gc/", "gc-skill-ownership", "gascity."):
                tm.that(rendered, lacks=marker)
            tm.that(
                u.Tests.tracked_under(rendered, (*states, authored)),
                eq=frozenset((authored,)),
            )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_the_local_exclude_can_hide_provider_runtime_state() -> None:
        """The rendered body never re-includes what a local exclude names.

        Git reads ``.git/info/exclude`` before ``.gitignore`` and the last match
        wins, so the local lines come first here.
        """
        runtime_state = (
            ".agents/skills/runtime-probe",
            ".claude/skills/runtime-probe",
            ".codex/skills/runtime-probe",
            ".cursor/skills/runtime-probe",
            ".gemini/skills/runtime-probe",
            ".opencode/skills/runtime-probe",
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
            tm.that(u.Tests.tracked_under(policy, runtime_state), eq=frozenset())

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

        packaged = "src/probe_project/vendor/docx/document.py"
        tm.that(
            u.Tests.tracked_under(rendered, (packaged, "vendor/module.go")),
            eq=frozenset((packaged,)),
        )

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

        manifests = tuple(f"{project}/pyproject.toml" for project in projects)

        tm.that(u.Tests.tracked_under(rendered, manifests), eq=frozenset(manifests))
