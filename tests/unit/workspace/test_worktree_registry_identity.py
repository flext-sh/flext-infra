"""Authenticate primary worktree identity through real Git storage metadata.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from tests import FlextInfraTestRunner, c, m, t, tm, u

pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraWorktreeRegistryIdentity:
    """A storage-only registry row requires a verified checkout and backlink."""

    @staticmethod
    def _attached(tmp_path: Path) -> tuple[Path, Path, Path]:
        source = tmp_path / "source"
        parent = tmp_path / "parent"
        source.mkdir()
        parent.mkdir()
        u.Tests.initialize_git_repo(source)
        u.Tests.initialize_git_repo(parent)
        tm.ok(
            u.Cli.run(
                (
                    c.Infra.GIT,
                    "-c",
                    "protocol.file.allow=always",
                    "submodule",
                    "add",
                    str(source),
                    "member",
                ),
                m.Cli.RunRequest(cwd=parent),
            ).map(lambda _: True),
        )
        primary = parent / "member"
        linked = tmp_path / "linked"
        tm.ok(
            u.Cli.run(
                (
                    c.Infra.GIT,
                    "worktree",
                    "add",
                    "--detach",
                    str(linked),
                    c.Infra.GIT_HEAD,
                ),
                m.Cli.RunRequest(cwd=primary),
            ).map(lambda _: True),
        )
        common = Path(
            tm.ok(
                u.Cli.run(
                    (
                        c.Infra.GIT,
                        "rev-parse",
                        c.Infra.GIT_REV_PARSE_ABSOLUTE_PATHS,
                        "--git-common-dir",
                    ),
                    m.Cli.RunRequest(cwd=linked),
                ).map(lambda output: output.stdout.strip()),
            ).strip(),
        )
        return primary, linked, common

    @staticmethod
    def _set_primary(common: Path, linked: Path, value: str) -> None:
        tm.ok(
            u.Cli.run(
                (
                    c.Infra.GIT,
                    "config",
                    "--file",
                    str(common / "config"),
                    "core.worktree",
                    value,
                ),
                m.Cli.RunRequest(cwd=linked),
            ).map(lambda _: True),
        )

    @staticmethod
    def _isolate_primary(common: Path, linked: Path, *, enabled: bool) -> None:
        """Move the primary declaration into the main worktree's own config."""
        shared = str(common / "config")
        value = u.Tests.git_capture(linked, "config", "--file", shared, "core.worktree")
        if enabled:
            u.Tests.git_run(
                linked, "config", "--file", shared, "extensions.worktreeConfig", "true"
            )
        u.Tests.git_run(
            linked,
            "config",
            "--file",
            str(common / "config.worktree"),
            "core.worktree",
            value,
        )
        u.Tests.git_run(linked, "config", "--file", shared, "--unset", "core.worktree")

    @FlextInfraTestRunner.nodes.mark.slow
    def test_per_worktree_primary_declaration_authenticates_its_checkout(
        self, tmp_path: Path
    ) -> None:
        """Git's per-worktree layer declares the primary exactly as Git resolves it."""
        primary, linked, common = self._attached(tmp_path)
        self._isolate_primary(common, linked, enabled=True)
        tm.that(
            Path(u.Tests.git_capture(primary, "rev-parse", "--show-toplevel")),
            eq=primary.resolve(),
        )

        from_linked = tm.ok(
            u.Infra.git_list_worktrees(m.Infra.GitRepoRequest(repo_root=linked)),
        )
        from_primary = tm.ok(
            u.Infra.git_list_worktrees(m.Infra.GitRepoRequest(repo_root=primary)),
        )

        tm.that(
            tuple(entry.path for entry in from_linked.entries),
            eq=(primary.resolve(), linked.resolve()),
        )
        tm.that(from_linked.entries, eq=from_primary.entries)
        for caller in (linked, primary):
            tm.that(
                tm.ok(
                    u.Infra.git_primary_worktree_root(
                        m.Infra.GitRepoRequest(repo_root=caller),
                    ),
                ).primary_root,
                eq=primary.resolve(),
            )

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("absolute", [False, True])
    def test_linked_submodule_authenticates_its_configured_primary(
        self, tmp_path: Path, *, absolute: bool
    ) -> None:
        """Relative and absolute common-config paths identify the same real checkout."""
        primary, linked, common = self._attached(tmp_path)
        if absolute:
            self._set_primary(common, linked, str(primary))
        config_before = (common / "config").read_bytes()
        pointer_before = (primary / c.Infra.GIT_DIR).read_bytes()
        registry_before = tm.ok(
            u.Cli.run(
                (c.Infra.GIT, "worktree", c.Action.LIST, "--porcelain"),
                m.Cli.RunRequest(cwd=linked),
            ).map(lambda output: output.stdout.strip()),
        )

        from_linked = tm.ok(
            u.Infra.git_list_worktrees(m.Infra.GitRepoRequest(repo_root=linked)),
        )
        from_primary = tm.ok(
            u.Infra.git_list_worktrees(m.Infra.GitRepoRequest(repo_root=primary)),
        )

        tm.that(
            tuple(entry.path for entry in from_linked.entries),
            eq=(primary.resolve(), linked.resolve()),
        )
        tm.that(from_linked.entries, eq=from_primary.entries)
        tm.that(
            tm.ok(
                u.Infra.git_primary_worktree_root(
                    m.Infra.GitRepoRequest(repo_root=linked),
                ),
            ).primary_root,
            eq=primary.resolve(),
        )
        tm.that((common / "config").read_bytes(), eq=config_before)
        tm.that((primary / c.Infra.GIT_DIR).read_bytes(), eq=pointer_before)
        tm.that(
            tm.ok(
                u.Cli.run(
                    (c.Infra.GIT, "worktree", c.Action.LIST, "--porcelain"),
                    m.Cli.RunRequest(cwd=linked),
                ).map(lambda output: output.stdout.strip()),
            ),
            eq=registry_before,
        )

    @FlextInfraTestRunner.nodes.mark.slow
    def test_member_initialization_clears_a_foreign_worktree_hint(
        self, tmp_path: Path
    ) -> None:
        """The setup writer removes a shared-config hint the registry supersedes."""
        primary, linked, common = self._attached(tmp_path)
        self._set_primary(common, linked, "../../../../../../foreign/member")

        tm.ok(
            u.Infra.git_submodule_init(
                m.Infra.GitRefRequest(
                    repo_root=primary.parent,
                    reference=primary.name,
                ),
            ),
        )

        tm.that(
            "core.worktree"
            in (common / "config").read_text(encoding=c.DEFAULT_ENCODING),
            truth=False,
        )
        resolved = tm.ok(
            u.Infra.git_primary_worktree_root(
                m.Infra.GitRepoRequest(repo_root=linked),
            ),
        ).primary_root
        tm.that(resolved.is_relative_to(tmp_path), truth=True)

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("attached", [False, True])
    def test_member_lane_uses_its_governing_superproject_declaration(
        self, tmp_path: Path, *, attached: bool
    ) -> None:
        """Attached lanes read their workspace; standalone lanes retain its binding."""
        primary, standalone, _ = self._attached(tmp_path)
        parent = primary.parent
        primary_branch = "fixture-primary-integration"
        linked_branch = "fixture-linked-integration"
        u.Tests.git_run(
            parent,
            "config",
            "--file",
            c.Infra.GITMODULES,
            "submodule.member.branch",
            primary_branch,
        )
        u.Tests.commit_git_changes(parent, "Declare the member integration branch")
        member = standalone
        expected = primary_branch
        if attached:
            workspace_lane = u.Tests.git_linked_lane(tmp_path, parent, "workspace-lane")
            member = workspace_lane / primary.name
            u.Tests.git_run(
                primary,
                "worktree",
                "add",
                "--detach",
                str(member),
                c.Infra.GIT_HEAD,
            )
            u.Tests.git_run(
                workspace_lane,
                "config",
                "--file",
                c.Infra.GITMODULES,
                "submodule.member.branch",
                linked_branch,
            )
            expected = linked_branch
        inputs = tm.ok(u.Infra.load_codegen_inputs(member))

        resolved = tm.ok(
            u.Infra.resolve_integration_branch(
                member,
                policy_branch=inputs.spec.branch_policy.integration_branch,
                inputs=inputs,
            ),
        )

        tm.that(resolved, eq=expected)

    @staticmethod
    def _branch_config(root: Path, delta: t.JsonMapping) -> None:
        """Write the local configuration layer of a real checkout."""
        path = root / "config" / c.Infra.CODEGEN_CONFIG_FILENAME
        path.parent.mkdir(exist_ok=True)
        tm.ok(u.Cli.yaml_dump(path, {"Infra": {"codegen": dict(delta)}}))

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("has_own_declaration", [False, True])
    def test_declared_branch_ignores_unconsumed_policy(
        self, tmp_path: Path, *, has_own_declaration: bool
    ) -> None:
        """Own and caller declarations precede the published-policy boundary."""
        root = u.Tests.git_repository(tmp_path)
        own, caller = "fixture/owned", "fixture/caller"
        repository: t.JsonDict = (
            {"integration": {"provider": "fixture", "branch": own}}
            if has_own_declaration
            else {}
        )
        self._branch_config(
            root,
            {
                "repository": repository,
                "layout": {"archive_root": "unrelated"},
                "branch_policy": {"integration_branch": []},
            },
        )

        result = u.Infra.resolve_integration_branch(root, declared=caller)
        tm.that(tm.ok(result), eq=own if has_own_declaration else caller)
        if not has_own_declaration:
            tm.fail(u.Infra.resolve_integration_branch(root), has="integration_branch")

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("has_own_declaration", [False, True])
    def test_branch_query_ignores_a_retired_repository_key(
        self, tmp_path: Path, *, has_own_declaration: bool
    ) -> None:
        """Only the generation inputs refuse a key that no reader declares."""
        root = u.Tests.git_repository(tmp_path)
        own, policy, retired = "fixture/owned", "fixture/policy", "retired_key"
        repository: t.JsonDict = {retired: True}
        if has_own_declaration:
            repository["integration"] = {"provider": "fixture", "branch": own}
        branch_policy: t.JsonDict = {"integration_branch": policy}
        u.Tests.git_run(root, "update-ref", f"refs/remotes/origin/{policy}", "HEAD")
        self._branch_config(
            root, {"repository": repository, "branch_policy": branch_policy}
        )

        tm.that(
            tm.ok(u.Infra.resolve_integration_branch(root)),
            eq=own if has_own_declaration else policy,
        )
        tm.fail(u.Infra.load_codegen_inputs(root), has=retired)

        repository["ci_enabled"] = "fixture"
        self._branch_config(root, {"repository": repository})
        tm.fail(u.Infra.resolve_integration_branch(root), has="ci_enabled")

    @FlextInfraTestRunner.nodes.mark.slow
    def test_published_policy_requires_the_exact_declared_ref(
        self, tmp_path: Path
    ) -> None:
        """A standalone consumer resolves only the declared published line."""
        root = u.Tests.git_repository(tmp_path)
        configured, explicit = "fixture/policy", "fixture/override"
        self._branch_config(
            root,
            {
                "layout": {"archive_root": "unrelated"},
                "branch_policy": {"integration_branch": configured},
            },
        )
        u.Tests.git_run(root, "update-ref", f"refs/remotes/origin/{configured}", "HEAD")
        tm.that(tm.ok(u.Infra.resolve_integration_branch(root)), eq=configured)
        tm.fail(
            u.Infra.resolve_integration_branch(root, policy_branch=explicit),
            has=explicit,
        )
        u.Tests.git_run(root, "tag", explicit)
        tm.that(
            tm.ok(u.Infra.resolve_integration_branch(root, policy_branch=explicit)),
            eq=explicit,
        )

    @FlextInfraTestRunner.nodes.mark.slow
    def test_follow_superproject_uses_parents_branch_declaration(
        self, tmp_path: Path
    ) -> None:
        """A dot submodule reads the parent's own configuration scope."""
        member, linked, _ = self._attached(tmp_path)
        parent = member.parent
        branch = "fixture/parent"
        u.Tests.git_run(
            parent,
            "config",
            "--file",
            c.Infra.GITMODULES,
            "submodule.member.branch",
            c.Infra.FOLLOW_SUPERPROJECT_BRANCH,
        )
        self._branch_config(
            parent,
            {
                "repository": {
                    "integration": {"provider": "fixture", "branch": branch}
                },
                "layout": {"archive_root": "unrelated"},
            },
        )
        tm.that(tm.ok(u.Infra.resolve_integration_branch(linked)), eq=branch)

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "defect",
        [
            "missing-config",
            "inactive-worktree-config",
            "empty-config",
            "foreign-storage",
            "missing-checkout",
            "gitfile",
        ],
    )
    def test_unproven_storage_primary_remains_a_failure(
        self, tmp_path: Path, defect: str
    ) -> None:
        """A missing declaration or broken binding cannot authenticate storage."""
        primary, linked, common = self._attached(tmp_path)
        if defect == "missing-config":
            tm.ok(
                u.Cli.run(
                    (
                        c.Infra.GIT,
                        "config",
                        "--file",
                        str(common / "config"),
                        "--unset",
                        "core.worktree",
                    ),
                    m.Cli.RunRequest(cwd=linked),
                ).map(lambda _: True),
            )
        elif defect == "inactive-worktree-config":
            self._isolate_primary(common, linked, enabled=False)
        elif defect == "empty-config":
            self._set_primary(common, linked, "")
        elif defect == "foreign-storage":
            foreign = tmp_path / "foreign"
            foreign.mkdir()
            u.Tests.initialize_git_repo(foreign)
            self._set_primary(common, linked, str(foreign))
        elif defect == "missing-checkout":
            self._set_primary(common, linked, str(tmp_path / "absent"))
        else:
            (primary / c.Infra.GIT_DIR).write_text(
                f"gitdir: {tmp_path / 'absent-storage'}\n",
                encoding=c.DEFAULT_ENCODING,
            )

        tm.fail(u.Infra.git_list_worktrees(m.Infra.GitRepoRequest(repo_root=linked)))
        tm.ok(linked.is_dir())

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("bare", [False, True])
    def test_regular_and_bare_registries_preserve_native_identity(
        tmp_path: Path, *, bare: bool
    ) -> None:
        """Ordinary primary rows and bare storage keep their native meaning."""
        source = tmp_path / "source"
        source.mkdir()
        u.Tests.initialize_git_repo(source)
        owner = source
        if bare:
            owner = tmp_path / "bare"
            tm.ok(
                u.Cli.run(
                    (c.Infra.GIT, "clone", "--bare", str(source), str(owner)),
                    m.Cli.RunRequest(cwd=tmp_path),
                ).map(lambda _: True),
            )
        linked = tmp_path / "linked"
        tm.ok(
            u.Cli.run(
                (
                    c.Infra.GIT,
                    "worktree",
                    "add",
                    "--detach",
                    str(linked),
                    c.Infra.GIT_HEAD,
                ),
                m.Cli.RunRequest(cwd=owner),
            ).map(lambda _: True),
        )

        report = tm.ok(
            u.Infra.git_list_worktrees(m.Infra.GitRepoRequest(repo_root=linked)),
        )

        tm.that(report.entries[0].path, eq=owner.resolve())
        tm.that(report.entries[0].bare, eq=bare)
        tm.that(report.entries[1].path, eq=linked.resolve())
