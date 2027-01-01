"""Real cold-workspace upgrades materialize gitlinks before Python resolution.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from tests import FlextInfraTestRunner, c, m, p, r, tm, u

pytestmark = [
    FlextInfraTestRunner.nodes.mark.slow,
    FlextInfraTestRunner.nodes.mark.remote,
]

if TYPE_CHECKING:
    from collections.abc import Mapping


class TestsFlextInfraCodegenUpgWorkspace:
    """Upgrade a real workspace with an indexed, uninitialized member."""

    @staticmethod
    def _routed_origins(origins: Mapping[str, Path]) -> Mapping[str, str]:
        """Serve each declared HTTPS member identity from its local origin.

        Returns:
            The Make environment that materializes members without a network.

        """
        return {
            **u.Tests.route_declared_origins({"GIT_CONFIG_COUNT": "0"}, origins),
            "GIT_ALLOW_PROTOCOL": "file:https:ssh",
        }

    @staticmethod
    def _declared_member_checkout(
        root: Path,
        tmp_path: Path,
    ) -> tuple[str, Path, p.Infra.RepositoryRef]:
        """Attach a governed origin member and capture its indexed gitlink.

        Args:
            root: Workspace root receiving the submodule.
            tmp_path: Test-scoped scratch root hosting the member origin.

        Returns:
            The recorded gitlink of the member, its checkout path, and the
            member repository reference.

        """
        member = u.Tests.repository_ref("fixture-member", path=Path("fixture-member"))
        source = tmp_path / "member-origin"
        beads = u.Tests.beads_project(member.name)
        u.Tests.WorktreeFixture.initialize_governed_project(
            source,
            member.distribution,
            beads=u.Tests.BeadsIdentity(
                workspace=beads.workspace,
                database=beads.database,
                issue_prefix=beads.issue_prefix,
            ),
        )
        branch = u.Tests.checkout_integration(source)
        u.Tests.git_bootstrap(
            root,
            (
                "-c",
                "protocol.file.allow=always",
                "-c",
                f"url.{source.as_uri()}.insteadOf={member.url}",
                "submodule",
                "add",
                "-b",
                branch,
                member.url,
                member.path.as_posix(),
            ),
        )
        u.Tests.git_bootstrap(
            root,
            (
                "config",
                "-f",
                c.Infra.GITMODULES,
                f"submodule.{member.path.as_posix()}.flext-managed",
                c.ParserBooleanToken.TRUE,
            ),
        )
        u.Tests.git_bootstrap(root, ("add", c.Infra.GITMODULES, member.path.as_posix()))
        u.Tests.git_bootstrap(root, ("commit", "-m", "Declare real workspace member"))
        gitlink = tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "rev-parse", f"HEAD:{member.path.as_posix()}"],
                m.Cli.RunRequest(cwd=root),
            ).map(lambda output: output.stdout.strip()),
        ).strip()
        return gitlink, root / member.path, member

    @staticmethod
    def _author_infra_source(root: Path) -> None:
        """Author the infrastructure source an existing project must declare.

        Generated development requirements never speak for the checkout: source
        detection reads authored declarations only.

        Args:
            root: Workspace root whose project file declares the source.

        """
        path = root / c.PYPROJECT_FILENAME
        live = path.read_text(encoding=c.DEFAULT_ENCODING)
        document = tm.not_none(u.Cli.toml_parse_text(live))
        u.Cli.toml_sync_value(
            u.Cli.toml_ensure_table(document, "project"),
            "dependencies",
            [
                *u.Tests.toml_strings_at(live, "project", "dependencies"),
                u.Tests.flext_source(),
            ],
        )
        path.write_text(u.Cli.toml_dumps(document), encoding=c.DEFAULT_ENCODING)

    @staticmethod
    def _added_member_checkout(root: Path, tmp_path: Path) -> Path:
        """Attach an additional governed member the Makefile does not declare.

        Args:
            root: Workspace root receiving the submodule.
            tmp_path: Test-scoped scratch root hosting the member origin.

        Returns:
            The checkout path of the additionally attached member.

        """
        added = u.Tests.repository_ref("added-member", path=Path("added-member"))
        added_source = tmp_path / "added-origin"
        added_beads = u.Tests.beads_project(added.name)
        u.Tests.WorktreeFixture.initialize_governed_project(
            added_source,
            added.distribution,
            beads=u.Tests.BeadsIdentity(
                workspace=added_beads.workspace,
                database=added_beads.database,
                issue_prefix=added_beads.issue_prefix,
            ),
        )
        added_branch = u.Tests.checkout_integration(added_source)
        u.Tests.git_bootstrap(
            root,
            (
                "-c",
                "protocol.file.allow=always",
                "-c",
                f"url.{added_source.as_uri()}.insteadOf={added.url}",
                "submodule",
                "add",
                "-b",
                added_branch,
                added.url,
                added.path.as_posix(),
            ),
        )
        u.Tests.git_bootstrap(
            root,
            (
                "config",
                "-f",
                c.Infra.GITMODULES,
                f"submodule.{added.path.as_posix()}.flext-managed",
                c.ParserBooleanToken.TRUE,
            ),
        )
        u.Tests.commit_git_changes(root, "Declare additional governed member")
        return root / added.path

    @FlextInfraTestRunner.nodes.mark.slow
    def test_upg_materializes_member_before_resolving_workspace_lock(
        self,
        tmp_path: Path,
    ) -> None:
        """Test upg materializes member before resolving workspace lock."""
        root, _ = u.Tests.render_make_environment(
            tmp_path,
            c.Infra.MakeProfile.WORKSPACE,
            bootstrap=True,
            shape=u.Tests.MakeEnvironmentShape(project_name=c.Infra.PKG_ROOT),
        )
        self._author_infra_source(root)
        gitlink, checkout, member = self._declared_member_checkout(root, tmp_path)
        repository = u.Tests.repository_ref(
            root.name,
            role=c.Infra.MakeProfile.WORKSPACE,
        )
        workspace = u.Tests.workspace_spec(
            repository,
            project=u.Tests.project_spec(repository.name),
            subprojects=(member,),
        )
        plan = u.Tests.conform_plan(root, workspace)
        artifacts = tuple(
            artifact
            for artifact in plan.files
            if artifact.path
            in {root / c.Infra.MAKEFILE_FILENAME, root / c.PYPROJECT_FILENAME}
        )
        tm.that(len(artifacts), eq=2)
        tm.ok(
            u.Tests.materialize_codegen_plans(
                r[tuple[p.Infra.CodegenFilePlan, ...]].ok(artifacts),
            ),
        )
        u.Tests.git_bootstrap(root, ("submodule", "deinit", "--force", "--all"))
        checkout = root / member.path
        tm.fail((checkout / c.PYPROJECT_FILENAME).exists())
        tm.fail((root / c.Infra.UV_LOCK_FILENAME).exists())
        custom = root / c.Infra.CUSTOM_MAKE_FILENAME
        custom.write_text(
            custom.read_text(encoding="utf-8") + "post-upg:\n"
            '\t@$(UV) lock --check --project "$(RUNTIME_ROOT)"\n'
            '\t@printf "hook-native-lock-satisfied %s\\n" "$(RUNTIME_ROOT)"\n',
            encoding="utf-8",
        )

        process = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "upg"],
                cwd=root,
                env=self._routed_origins({member.url: tmp_path / "member-origin"}),
            ),
        )

        tm.that(
            u.Cli.process_succeeded(process.outcome),
            eq=True,
            msg=process.stdout + process.stderr,
        )
        tm.ok((checkout / c.PYPROJECT_FILENAME).is_file())
        tm.that(
            tm.ok(
                u.Cli.run(
                    [c.Infra.GIT, "rev-parse", "HEAD"], m.Cli.RunRequest(cwd=checkout)
                ).map(lambda output: output.stdout.strip()),
            ).strip(),
            eq=gitlink,
        )
        locked = u.Tests.toml_payload((root / c.Infra.UV_LOCK_FILENAME).read_text())
        tm.that(
            u.Cli.JSON_LIST_ADAPTER.validate_python(
                u.Tests.toml_mapping(locked["manifest"])["overrides"]
            ),
            has={
                "name": member.distribution,
                "editable": member.path.as_posix(),
            },
        )
        tm.that(
            (u.Infra.runtime_environment_dir(root) / "pyvenv.cfg").is_file(),
            eq=True,
        )
        tm.fail((checkout / ".venv").exists())
        tm.ok((checkout / c.Infra.UV_LOCK_FILENAME).is_file())
        tm.that(process.stdout, has=f"hook-native-lock-satisfied {root}")

        # The running Makefile does not name this new Git member: the inventory
        # is read from Git, so the same Makefile forms the member's own lock.
        added_checkout = self._added_member_checkout(root, tmp_path)
        tm.fail((added_checkout / c.Infra.UV_LOCK_FILENAME).exists())
        expanded = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "upg"],
                cwd=root,
                env=self._routed_origins({
                    member.url: tmp_path / "member-origin",
                    u.Tests.repository_ref("added-member").url: (
                        tmp_path / "added-origin"
                    ),
                }),
            ),
        )
        tm.that(
            u.Cli.process_succeeded(expanded.outcome),
            eq=True,
            msg=expanded.stdout + expanded.stderr,
        )
        tm.ok((root / c.Infra.UV_LOCK_FILENAME).is_file())
        tm.that(expanded.stdout, has=f"hook-native-lock-satisfied {root}")
        for project in (checkout, added_checkout):
            tm.ok((project / c.Infra.UV_LOCK_FILENAME).is_file())
        tm.fail((added_checkout / ".venv").exists())
