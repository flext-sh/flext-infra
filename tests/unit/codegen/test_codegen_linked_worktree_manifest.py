"""Repository-local topology ownership inside linked worktrees.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra import config, infra
from flext_infra.codegen import FlextInfraCodegenConform
from flext_infra.workspace import FlextInfraWorkspaceDetector
from tests import c, m, tm, u


# Conform materializes a full managed tree; the real Git scenarios therefore use
# the config-owned slow budget instead of weakening the global timeout.
@flext_infra.FlextInfraTestRunner.nodes.mark.slow
class TestsFlextInfraCodegenLinkedWorktreeManifest:
    """Keep topology inputs and writes owned by the repository being conformed."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_linked_lane_keeps_its_ledger_input_and_only_writes_lane(
        tmp_path: Path,
    ) -> None:
        """Use dirty lane-local policy without reading or mutating the primary."""
        primary = tmp_path / "primary"
        primary_pyproject = u.Tests.WorktreeFixture.initialize_governed_project(
            primary,
            "fixture-project",
            beads=u.Tests.BeadsIdentity(
                workspace="primary-workspace",
                database="primary-database",
                issue_prefix="primary-prefix",
            ),
        )
        lane = tmp_path / "lane"
        tm.ok(
            u.Infra.git_add_lane_worktree(
                m.Infra.GitWorktreeAddRequest(
                    repo_root=primary,
                    lane=lane,
                    branch="bugfix/lane-local-topology",
                    base=c.Infra.GIT_HEAD,
                ),
            ),
        )
        lane_beads = u.Tests.WorktreeFixture.write_beads_project(
            lane,
            workspace="lane-workspace",
            database="lane-database",
            issue_prefix="lane-prefix",
        )
        lane_beads_bytes = lane_beads.read_bytes()
        primary_pyproject.write_text(
            f"{primary_pyproject.read_text(encoding='utf-8')}# human WIP\n",
            encoding="utf-8",
        )
        primary_snapshot = u.Tests.WorktreeFixture.repository_snapshot(primary)

        request = u.Tests.conform_request(
            lane,
            what=c.Infra.CodegenConformSurface.MAKEFILE,
            scope=c.Infra.CodegenConformScope.SELF,
            mode=c.Infra.CodegenConformMode.CHECK,
        )
        plan = tm.ok(
            FlextInfraCodegenConform.Generate(
                repository_root=lane,
                state=m.Infra.CodegenConformState(
                    repository_root=lane,
                    request=request,
                ),
            ).plan(
                request,
            ),
        )

        planned = {item.path: item for item in plan.files}
        tm.that(
            set(planned),
            eq={
                lane / item
                for item in config.Infra.codegen.templates.artifact_closure(
                    c.Infra.MAKEFILE_BOOTSTRAP_DESTINATIONS
                )
            },
        )
        makefile_plan = planned[lane / c.Infra.MAKEFILE_FILENAME]
        tm.that(
            u.Tests.codegen_file_text(makefile_plan),
            has="MAKE_PROFILE := standalone",
        )
        tm.ok(all(item.path.is_relative_to(lane) for item in plan.files))
        tm.that(
            tm.ok(FlextInfraWorkspaceDetector.resolve_repository_root(lane)),
            eq=lane.resolve(),
        )
        tm.that(lane_beads.read_bytes(), eq=lane_beads_bytes)
        tm.fail((lane / c.Infra.MAKEFILE_FILENAME).exists())
        tm.fail((primary / c.Infra.MAKEFILE_FILENAME).exists())
        tm.that(
            u.Tests.WorktreeFixture.repository_snapshot(primary),
            eq=primary_snapshot,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_declared_members_keep_their_ledger_input_and_root_topology(
        tmp_path: Path,
    ) -> None:
        """Conform members, preserve the root, and never project a ledger route."""
        root = tmp_path / "workspace"
        u.Tests.WorktreeFixture.initialize_governed_project(
            root,
            "fixture-workspace",
            beads=u.Tests.BeadsIdentity(
                workspace="root-workspace",
                database="root-database",
                issue_prefix="root-prefix",
            ),
        )
        project_names = ("fixture-alpha", "fixture-beta")
        for project_name in project_names:
            u.Tests.WorktreeFixture.initialize_governed_project(
                root / project_name,
                project_name,
                beads=u.Tests.BeadsIdentity(
                    workspace="root-workspace",
                    database="root-database",
                    issue_prefix="root-prefix",
                ),
            )
        gitmodules = u.Tests.WorktreeFixture.write_gitmodules(root, project_names)
        u.Tests.git_bootstrap(root, ("add", c.Infra.GITMODULES, *project_names))
        u.Tests.git_bootstrap(
            root,
            ("commit", "-m", "fixture: declare workspace subprojects"),
        )
        protected_bytes = {
            path: path.read_bytes()
            for path in (
                gitmodules,
                u.Infra.workspace_manifest_path(root),
                *(root / name / "config" / "beads.yaml" for name in project_names),
            )
        }

        workspace = tm.ok(FlextInfraWorkspaceDetector.load_workspace_spec(root))
        tm.that(
            tuple(project.path.as_posix() for project in workspace.subprojects),
            eq=project_names,
        )

        applied = tm.ok(
            infra.codegen_conform(
                u.Tests.conform_request(
                    root,
                    scope=c.Infra.CodegenConformScope.DECLARED,
                    mode=c.Infra.CodegenConformMode.APPLY,
                ),
            ),
        )

        tm.ok(bool(applied.written_files))
        for path, content in protected_bytes.items():
            tm.that(path.read_bytes(), eq=content)
        tm.that(
            {path.relative_to(root).parts[0] for path in applied.written_files},
            eq=set(project_names),
        )
        # Beads belongs to the environment that enables it (operator order
        # 2026-12-17): generation renders no ledger route into any member.
        for project_name in project_names:
            tm.fail((root / project_name / ".beads").exists())

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "mode", tuple(c.Infra.CodegenConformMode)
    )
    def test_declared_subproject_cannot_escape_through_a_linked_path(
        tmp_path: Path,
        mode: c.Infra.CodegenConformMode,
    ) -> None:
        """Reject a declared subproject whose path resolves outside its owner."""
        root = tmp_path / "workspace"
        outside = tmp_path / "outside-project"
        u.Tests.WorktreeFixture.initialize_governed_project(
            root,
            "fixture-workspace",
            beads=u.Tests.BeadsIdentity(
                workspace="root-workspace",
                database="root-database",
                issue_prefix="root-prefix",
            ),
        )
        u.Tests.WorktreeFixture.initialize_governed_project(
            outside,
            "linked-project",
            beads=u.Tests.BeadsIdentity(
                workspace="outside-workspace",
                database="outside-database",
                issue_prefix="outside-prefix",
            ),
        )
        (root / "linked-project").symlink_to(outside, target_is_directory=True)
        u.Tests.WorktreeFixture.write_gitmodules(root, ("linked-project",))
        outside_snapshot = u.Tests.WorktreeFixture.repository_snapshot(outside)

        result = infra.codegen_conform(
            u.Tests.conform_request(
                root,
                what=c.Infra.CodegenConformSurface.ALL,
                scope=c.Infra.CodegenConformScope.DECLARED,
                mode=mode,
            ),
        )

        tm.fail(result, has="escapes workspace root")
        tm.that(
            u.Tests.WorktreeFixture.repository_snapshot(outside),
            eq=outside_snapshot,
        )
