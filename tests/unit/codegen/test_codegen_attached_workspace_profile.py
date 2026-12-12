"""An attached member's projection does not depend on its checkout.

ADR-038 decision 9 (operator order 2026-11-26): a repository's projections are
a function of its own declarations, so an attached member renders the same
bytes as its standalone linked worktree, and the workspace runtime provides
the tools its attached members declare.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from tests import FlextInfraCodegenConform, c, e, m, p, t, tm, u

pytestmark = c.Tests.MARK.slow


class TestsFlextInfraCodegenAttachedWorkspaceProfile:
    """Root-scope and member-scope generation agree on an attached member."""

    # Surfaces both scopes can plan; SELF-only surfaces (c.Infra.SELF_SCOPE_SURFACES,
    # such as gitignore) are rejected for the declared scope at the request.
    SURFACES = (
        c.Infra.CodegenConformSurface.MAKEFILE,
        c.Infra.CodegenConformSurface.PYPROJECT,
        c.Infra.CodegenConformSurface.WORKFLOWS,
    )

    @staticmethod
    def _attached_workspace(
        tmp_path: Path, *, member_workspace: bool = False
    ) -> tuple[Path, Path]:
        """Initialize a governed superproject with one attached member.

        Returns:
            The superproject root and the attached member checkout.

        """
        fixture = u.Tests.WorktreeFixture
        root = tmp_path / "workspace"
        member = root / "sample-member"
        beads = u.Tests.BeadsIdentity(
            workspace="sample-workspace",
            database="sample_workspace",
            issue_prefix="sample",
        )
        fixture.initialize_governed_project(root, "sample-workspace", beads=beads)
        fixture.initialize_governed_project(member, "sample-member", beads=beads)
        if member_workspace:
            child = member / "sample-child"
            fixture.initialize_governed_project(child, "sample-child", beads=beads)
            fixture.attach_submodule(
                member, child, distribution="sample-child", relative_path=child.name
            )
        fixture.attach_submodule(
            root,
            member,
            distribution="sample-member",
            relative_path="sample-member",
        )
        return root, member

    @staticmethod
    def _declare_tool(project: Path, name: str, declared: str) -> None:
        """Layer one toolchain tool over the project's codegen declaration."""
        path = project / c.CONFIG_DIR_NAME / c.Infra.CODEGEN_CONFIG_FILENAME
        document = u.Cli.yaml_load_mapping(path) if path.exists() else {}
        infra = u.Cli.json_as_mapping(document.get("Infra", {}))
        codegen = u.Cli.json_as_mapping(infra.get("codegen", {}))
        tool: t.JsonDict = {
            "name": name,
            "version": declared,
            "version_probe": {
                "binary": name,
                "arguments": ["version"],
                "pattern": "{version}",
            },
        }
        tm.ok(
            u.Cli.yaml_dump(
                path,
                {
                    **document,
                    "Infra": {
                        **infra,
                        "codegen": {**codegen, "toolchain": {"tools": [tool]}},
                    },
                },
            )
        )

    @staticmethod
    def _plan(
        request_root: Path,
        surface: c.Infra.CodegenConformSurface,
        scope: c.Infra.CodegenConformScope,
    ) -> p.Result[p.Infra.CodegenPlan]:
        """Plan one surface from one scope without writing.

        Returns:
            The generation plan, or its failure.

        """
        request = u.Tests.conform_request(
            request_root,
            what=surface,
            scope=scope,
            mode=c.Infra.CodegenConformMode.CHECK,
        )
        return FlextInfraCodegenConform.Generate(
            repository_root=request_root,
            state=m.Infra.CodegenConformState(
                repository_root=request_root,
                request=request,
            ),
        ).plan(request)

    @classmethod
    def _member_files(
        cls,
        request_root: Path,
        member: Path,
        scope: c.Infra.CodegenConformScope,
    ) -> t.MutableMappingKV[Path, str]:
        """Collect the member's planned bytes for every compared surface.

        Returns:
            The member-relative path to rendered text mapping.

        """
        files: t.MutableMappingKV[Path, str] = {}
        for surface in cls.SURFACES:
            plan = tm.ok(cls._plan(request_root, surface, scope))
            surface_files = {
                item.path.relative_to(member): u.Tests.codegen_file_text(item)
                for item in plan.files
                if item.path.is_relative_to(member)
            }
            tm.that(bool(surface_files), eq=True)
            files.update(surface_files)
        return files

    def test_attached_member_renders_identically_from_both_scopes(
        self, tmp_path: Path
    ) -> None:
        """The superproject and the member render the same member bytes."""
        root, member = self._attached_workspace(tmp_path)
        from_root = self._member_files(
            root, member, c.Infra.CodegenConformScope.DECLARED
        )
        from_member = self._member_files(
            member, member, c.Infra.CodegenConformScope.SELF
        )
        tm.that(set(from_root), has=Path(c.Infra.MAKEFILE_FILENAME))
        tm.that(from_member, eq=from_root)

    def test_attached_member_and_linked_worktree_render_identically(
        self, tmp_path: Path
    ) -> None:
        """Attachment never changes the member's standalone projection."""
        _, member = self._attached_workspace(tmp_path)
        lane = tmp_path / "lane"
        tm.ok(
<<<<<<< HEAD
            u.Cli.run((
                "git",
                "-C",
                str(member),
                "worktree",
                "add",
                "-b",
                "lane",
                str(lane),
            )).map(lambda _: True)
=======
            u.Cli.run(
                (
                    "git",
                    "-C",
                    str(member),
                    "worktree",
                    "add",
                    "-b",
                    "lane",
                    str(lane),
                ),
                m.Cli.RunRequest(),
            ).map(lambda _: True)
>>>>>>> origin/0.12.0-dev
        )
        attached = self._member_files(member, member, c.Infra.CodegenConformScope.SELF)
        linked = self._member_files(lane, lane, c.Infra.CodegenConformScope.SELF)
        tm.that(
            any(
                path.is_relative_to(c.Infra.GITHUB_WORKFLOWS_RELATIVE_PATH)
                for path in attached
            ),
            eq=True,
        )
        tm.that(linked, eq=attached)
        attached_makefile = attached[Path(c.Infra.MAKEFILE_FILENAME)]
        tm.that(
            attached_makefile,
            has=f"MAKE_PROFILE := {c.Infra.MakeProfile.STANDALONE}",
        )
        tm.that(attached_makefile, has='--repository-root "$(PROJECT_ROOT)"')

    def test_workspace_runtime_provides_attached_member_tools(
        self, tmp_path: Path
    ) -> None:
        """A tool declared by the attached workspace reaches the root runtime."""
        root, member = self._attached_workspace(tmp_path, member_workspace=True)
        self._declare_tool(member, "terraform", "1.9.8")
        plan = tm.ok(
            self._plan(
                root,
                c.Infra.CodegenConformSurface.MISE_CONFIG,
                c.Infra.CodegenConformScope.SELF,
            )
        )
        mise = next(item for item in plan.files if item.path == root / ".mise.toml")
        tm.that(u.Tests.codegen_file_text(mise), has='"terraform" = "1.9.8"')

    def test_conflicting_member_tool_version_fails_loud(self, tmp_path: Path) -> None:
        """Two effective versions of one tool name both declarations."""
        root, member = self._attached_workspace(tmp_path, member_workspace=True)
        self._declare_tool(root, "terraform", "1.9.7")
        self._declare_tool(member, "terraform", "1.9.8")
        with u.Tests.raises(
            e.OperationError, match="workspace toolchain conflict for terraform"
        ):
            self._plan(
                root,
                c.Infra.CodegenConformSurface.MISE_CONFIG,
                c.Infra.CodegenConformScope.SELF,
            )

    def test_attached_member_ignore_policy_keeps_its_own_trees(
        self, tmp_path: Path
    ) -> None:
        """An attached member never inherits the workspace-root deny-all policy."""
        root, member = self._attached_workspace(tmp_path)
        plan = tm.ok(
            self._plan(
                member,
                c.Infra.CodegenConformSurface.GITIGNORE,
                c.Infra.CodegenConformScope.SELF,
            )
        )
        rendered = next(
            u.Tests.codegen_file_text(item)
            for item in plan.files
            if item.path == member / c.Infra.GITIGNORE
        )
        tm.that(rendered.splitlines(), lacks="/*/")
        tm.that(u.Tests.is_tracked_under(rendered, "charts/new/Chart.yaml"), eq=True)
        root_plan = tm.ok(
            self._plan(
                root,
                c.Infra.CodegenConformSurface.GITIGNORE,
                c.Infra.CodegenConformScope.SELF,
            )
        )
        root_rendered = next(
            u.Tests.codegen_file_text(item)
            for item in root_plan.files
            if item.path == root / c.Infra.GITIGNORE
        )
        tm.that(root_rendered.splitlines(), has="/*/")

    def test_linked_worktree_owns_its_runtime(self, tmp_path: Path) -> None:
        """A linked lane's runtime owner is the lane checkout, not the primary."""
        _, member = self._attached_workspace(tmp_path)
        lane = tmp_path / "lane-runtime"
        tm.ok(
<<<<<<< HEAD
            u.Cli.run((
                "git",
                "-C",
                str(member),
                "worktree",
                "add",
                "-b",
                "lane-runtime",
                str(lane),
            )).map(lambda _: True)
=======
            u.Cli.run(
                (
                    "git",
                    "-C",
                    str(member),
                    "worktree",
                    "add",
                    "-b",
                    "lane-runtime",
                    str(lane),
                ),
                m.Cli.RunRequest(),
            ).map(lambda _: True)
>>>>>>> origin/0.12.0-dev
        )
        owner = tm.ok(u.Infra.runtime_owner_root(lane))
        tm.that(owner, eq=lane.resolve())
