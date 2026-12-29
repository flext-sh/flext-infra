"""Workspace submodule setup behavior through generated Make surfaces.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
import shlex
import shutil
from pathlib import Path

from tests import FlextInfraTestRunner, c, config, m, p, tm, u

pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraWorkspaceRootSetupSubmodules:
    """Prove root submodule setup initializes and syncs clean members only."""

    @staticmethod
    def _git_stdout(repository: Path, *args: str) -> str:
        process = tm.ok(
            u.Cli.run(
                [c.Infra.GIT, *args], m.Cli.RunRequest(check=False, cwd=repository)
            )
        )
        tm.ok(u.Cli.process_succeeded(process.outcome))
        return process.stdout.strip()

    def _git_state(self, repository: Path) -> tuple[str, str]:
        return (
            self._git_stdout(repository, "branch", "--show-current"),
            self._git_stdout(repository, "rev-parse", "HEAD"),
        )

    @staticmethod
    def _run_make(
        workspace: Path,
        env: dict[str, str],
        *args: str,
    ) -> p.Cli.CommandOutput:
        native_make = tm.not_none(shutil.which(c.Infra.MAKE, path=os.defpath))
        return tm.ok(
            u.Cli.run(
                [native_make, *args],
                m.Cli.RunRequest(check=False, cwd=workspace, env=env),
            ),
        )

    @classmethod
    def _run_setup(cls, workspace: Path, env: dict[str, str]) -> p.Cli.CommandOutput:
        return cls._run_make(workspace, env, "_builtin_setup_submodules")

    @classmethod
    def _render_repository_root_makefile(cls, tmp_path: Path) -> str:
        root_repository = u.Tests.repository_ref("flext")
        member = u.Tests.repository_ref(
            "flext-core",
            path=Path("flext-core"),
            role=c.Infra.MakeProfile.STANDALONE,
        )
        workspace = u.Tests.workspace_spec(
            root_repository,
            project=u.Tests.project_spec("flext"),
            subprojects=(member,),
        )
        render_root = tmp_path / "render-root"
        render_root.mkdir()
        cls._write_member_package(render_root / member.path)
        u.Tests.initialize_git_repo(render_root)
        rendered: str = u.Tests.conform_makefile_text(render_root, workspace)
        return rendered

    @staticmethod
    def _write_member_package(member: Path) -> None:
        member.mkdir()
        (member / c.PYPROJECT_FILENAME).write_text(
            "[project]\nname = 'flext-core'\nversion = '0.1.0'\n"
            'requires-python = "'
            f"{config.Infra.codegen.toolchain.python_required_version}"
            '"\ndependencies = []\n',
            encoding="utf-8",
        )
        pkg = member / "src" / "flext_core"
        pkg.mkdir(parents=True)
        (pkg / "__init__.py").write_text(
            "from __future__ import annotations\n\n__all__: list[str] = []\n",
            encoding="utf-8",
        )

    @classmethod
    def _create_member_origin(cls, tmp_path: Path) -> Path:
        member = tmp_path / "member-source"
        cls._write_member_package(member)
        u.Tests.initialize_git_repo(member)
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "checkout", "-b", "0.12.0-dev"],
                m.Cli.RunRequest(cwd=member),
            ).map(lambda _: True),
        )
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "checkout", "main"], m.Cli.RunRequest(cwd=member)
            ).map(lambda _: True)
        )
        remote_root = tmp_path / "member-remote"
        remote_root.mkdir()
        origin = u.Tests.configure_local_origin(member, remote_root)
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "push", "-u", c.Infra.GIT_ORIGIN, "0.12.0-dev"],
                m.Cli.RunRequest(cwd=member),
            ).map(lambda _: True),
        )
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "symbolic-ref", "HEAD", "refs/heads/0.12.0-dev"],
                m.Cli.RunRequest(cwd=origin),
            ).map(lambda _: True),
        )
        return origin

    def _create_uninitialized_workspace(self, tmp_path: Path, makefile: str) -> Path:
        member_origin = self._create_member_origin(tmp_path)
        source = tmp_path / "workspace-source"
        source.mkdir()
        (source / "Makefile").write_text(makefile, encoding="utf-8")
        (source / c.PYPROJECT_FILENAME).write_text(
            "[project]\nname = 'flext'\nversion = '0.1.0'\n"
            "[tool.uv.workspace]\nmembers = ['flext-core']\n",
            encoding="utf-8",
        )
        u.Tests.copy_tracked_mise_seeds(source)
        u.Tests.initialize_git_repo(source)
        tm.ok(
            u.Cli.run(
                [
                    "git",
                    "-c",
                    "protocol.file.allow=always",
                    "submodule",
                    "add",
                    "-q",
                    "-b",
                    "0.12.0-dev",
                    member_origin.as_uri(),
                    "flext-core",
                ],
                m.Cli.RunRequest(cwd=source),
            ).map(lambda _: True),
        )
        u.Tests.commit_git_changes(source, "Declare workspace project")
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "checkout", "-b", "0.12.0-dev"],
                m.Cli.RunRequest(cwd=source),
            ).map(lambda _: True),
        )
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "checkout", "main"], m.Cli.RunRequest(cwd=source)
            ).map(lambda _: True)
        )
        remote_root = tmp_path / "workspace-remote"
        remote_root.mkdir()
        workspace_origin = u.Tests.configure_local_origin(source, remote_root)
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "push", "-u", c.Infra.GIT_ORIGIN, "0.12.0-dev"],
                m.Cli.RunRequest(cwd=source),
            ).map(lambda _: True),
        )
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "symbolic-ref", "HEAD", "refs/heads/0.12.0-dev"],
                m.Cli.RunRequest(cwd=workspace_origin),
            ).map(lambda _: True),
        )
        checkout = tmp_path / "workspace-checkout"
        tm.ok(
            u.Cli.run(
                [
                    "git",
                    "clone",
                    "-q",
                    str(workspace_origin),
                    str(checkout),
                ],
                m.Cli.RunRequest(),
            ).map(lambda _: True),
        )
        return checkout

    @FlextInfraTestRunner.nodes.mark.slow
    def test_generated_setup_orders_submodules_before_first_uv(
        self,
        tmp_path: Path,
    ) -> None:
        """Native setup initializes gitlinks before recursive environment setup."""
        rendered = self._render_repository_root_makefile(tmp_path)

        tm.that(rendered, has="_setup_native_prepare: _builtin_setup_submodules")
        # The first upgrade stage aligns after its admission and hook, and before
        # it reads any member.
        toolchain = rendered.split("\n_upg_toolchain:", 1)[1].split("\n\n", 1)[0]
        order = tuple(
            toolchain.index(step)
            for step in (
                "$(MISE_NETWORK_ADMISSION)",
                "$(SELF_MAKE) pre-upg",
                "$(SELF_MAKE) _builtin_setup_submodules",
                "$(MISE_ACQUISITION)",
            )
        )
        tm.that(order, eq=tuple(sorted(order)))
        tm.that(rendered, has='$(UV) sync --frozen --project "$(RUNTIME_ROOT)"')
        tm.that(rendered, lacks="submodule update --init --recursive")
        jobs = config.Infra.codegen.make.submodule_jobs
        tm.that(
            rendered,
            has=(
                "submodule update --init --checkout --depth 1 "
                f'--single-branch --jobs "{jobs}"'
            ),
        )
        tm.that(rendered, lacks="systemd-run")

    @FlextInfraTestRunner.nodes.mark.slow
    def test_setup_discovers_an_absent_member_despite_stale_generated_membership(
        self,
        tmp_path: Path,
    ) -> None:
        """Provision a Git member before the Mise lock and roster are available."""
        rendered = self._render_repository_root_makefile(tmp_path)
        workspace = self._create_uninitialized_workspace(tmp_path, rendered)
        mise_lock = workspace / "mise.lock"
        mise_lock.unlink()
        env = os.environ.copy()
        env["GIT_ALLOW_PROTOCOL"] = "file"

        process = self._run_make(
            workspace,
            env,
            "_builtin_setup_submodules",
            "WORKSPACE_SUBPROJECTS=",
        )

        tm.that(u.Cli.process_succeeded(process.outcome), eq=True, msg=process.stderr)
        tm.fail(mise_lock.exists())
        tm.that(
            (workspace / "flext-core" / c.PYPROJECT_FILENAME).is_file(),
            eq=True,
        )
        declarations = tm.ok(u.Infra.git_submodule_declarations(workspace))
        tm.that(
            tuple(declaration.path for declaration in declarations),
            eq=(Path("flext-core"),),
        )

    @FlextInfraTestRunner.nodes.mark.slow
    def test_setup_treats_governed_paths_as_literals(self, tmp_path: Path) -> None:
        """A managed path must not select an excluded sibling through Git globbing."""
        workspace = self._create_uninitialized_workspace(
            tmp_path, self._render_repository_root_makefile(tmp_path)
        )
        literal = "flext-cor[e]"
        revision = self._git_stdout(workspace, "rev-parse", "HEAD:flext-core")
        manifest = c.Infra.GITMODULES
        url = self._git_stdout(
            workspace, "config", "-f", manifest, "submodule.flext-core.url"
        )
        for key, value in (
            ("submodule.flext-core.flext-managed", "false"),
            ("submodule.literal.path", literal),
            ("submodule.literal.url", url),
        ):
            self._git_stdout(workspace, "config", "-f", manifest, key, value)
        self._git_stdout(workspace, "add", manifest)
        self._git_stdout(
            workspace,
            "update-index",
            "--add",
            "--cacheinfo",
            f"160000,{revision},{literal}",
        )
        process = self._run_setup(
            workspace, {**os.environ, "GIT_ALLOW_PROTOCOL": "file"}
        )

        tm.that(u.Cli.process_succeeded(process.outcome), eq=True, msg=process.stderr)
        tm.ok((workspace / literal / c.PYPROJECT_FILENAME).is_file())
        tm.fail((workspace / "flext-core" / c.GIT_DIR_NAME).exists())

    @FlextInfraTestRunner.nodes.mark.slow
    def test_setup_rejects_malformed_management_before_provisioning(
        self,
        tmp_path: Path,
    ) -> None:
        """Native Git rejects malformed policy before an absent member is cloned."""
        rendered = self._render_repository_root_makefile(tmp_path)
        workspace = self._create_uninitialized_workspace(tmp_path, rendered)
        tm.ok(
            u.Cli.run(
                [
                    c.Infra.GIT,
                    "config",
                    "-f",
                    c.Infra.GITMODULES,
                    "submodule.flext-core.flext-managed",
                    "invalid-boolean",
                ],
                m.Cli.RunRequest(cwd=workspace),
            ).map(lambda _: True),
        )
        env = os.environ.copy()
        env["GIT_ALLOW_PROTOCOL"] = "file"

        process = self._run_setup(workspace, env)

        tm.fail(u.Cli.process_succeeded(process.outcome))
        tm.ok(bool(process.stderr))
        tm.fail((workspace / "flext-core" / c.GIT_DIR_NAME).exists())

    @FlextInfraTestRunner.nodes.mark.slow
    def test_setup_rejects_repeated_management_before_initializing(
        self, tmp_path: Path
    ) -> None:
        """Conflicting flags must never silently exclude an absent checkout."""
        workspace = self._create_uninitialized_workspace(
            tmp_path, self._render_repository_root_makefile(tmp_path)
        )
        for value in ("false", "true"):
            self._git_stdout(
                workspace,
                "config",
                "-f",
                c.Infra.GITMODULES,
                "--add",
                "submodule.flext-core.flext-managed",
                value,
            )

        env = {**os.environ, "GIT_ALLOW_PROTOCOL": "file"}
        process = self._run_setup(workspace, env)

        tm.that(process.outcome.raw_return_code, eq=2)
        tm.that(process.stderr, has="submodule.flext-core.flext-managed")
        tm.fail((workspace / "flext-core" / c.GIT_DIR_NAME).exists())

    @FlextInfraTestRunner.nodes.mark.slow
    def test_make_setup_initializes_once_then_leaves_present_checkout_untouched(
        self,
        tmp_path: Path,
    ) -> None:
        """Initialize the exact gitlink once; never touch a present checkout."""
        rendered = self._render_repository_root_makefile(tmp_path)
        workspace = self._create_uninitialized_workspace(tmp_path, rendered)
        env = os.environ.copy()
        env["GIT_ALLOW_PROTOCOL"] = "file"

        process = self._run_setup(workspace, env)

        tm.that(
            u.Cli.process_succeeded(process.outcome),
            eq=True,
            msg=process.stdout + process.stderr,
        )
        tm.ok((workspace / "flext-core" / c.PYPROJECT_FILENAME).is_file())
        child = workspace / "flext-core"
        state = self._git_state(child)
        gitlink = self._git_stdout(workspace, "rev-parse", "HEAD:flext-core")
        tm.that(state, eq=("", gitlink))

        second = self._run_setup(workspace, env)
        tm.ok(u.Cli.process_succeeded(second.outcome))
        tm.that(self._git_state(child), eq=state)
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "switch", "-c", "conflict"], m.Cli.RunRequest(cwd=child)
            ).map(lambda _: True)
        )
        process = self._run_setup(workspace, env)

        # An initialized checkout on its own named change lane is never
        # touched: setup only initializes gitlinks Git reports as uninitialized.
        tm.ok(u.Cli.process_succeeded(process.outcome))
        tm.that(self._git_state(child), eq=("conflict", state[1]))

    @FlextInfraTestRunner.nodes.mark.slow
    def test_setup_moves_a_clean_member_to_its_gitlink_and_refuses_a_dirty_one(
        self,
        tmp_path: Path,
    ) -> None:
        """A clean member at another commit moves; a dirty one fails loud."""
        rendered = self._render_repository_root_makefile(tmp_path)
        workspace = self._create_uninitialized_workspace(tmp_path, rendered)
        env = os.environ.copy()
        env["GIT_ALLOW_PROTOCOL"] = "file"
        env["MISE_TRUSTED_CONFIG_PATHS"] = str(workspace)
        initialized = self._run_setup(workspace, env)
        tm.that(
            u.Cli.process_succeeded(initialized.outcome),
            eq=True,
            msg=initialized.stdout + initialized.stderr,
        )
        child = workspace / "flext-core"
        gitlink = self._git_stdout(workspace, "rev-parse", "HEAD:flext-core")
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "switch", "-c", "lane"], m.Cli.RunRequest(cwd=child)
            ).map(lambda _: True)
        )
        (child / "lane.txt").write_text("lane work\n", encoding="utf-8")
        locks = (child / "mise.lock", child / "uv.lock")
        for lock in locks:
            lock.write_text("tracked lock\n", encoding="utf-8")
        u.Tests.commit_git_changes(child, "lane work")
        lane_head = self._git_stdout(child, "rev-parse", "HEAD")

        moved = self._run_setup(workspace, env)

        tm.ok(u.Cli.process_succeeded(moved.outcome), msg=moved.stderr)
        tm.that(self._git_state(child), eq=("", gitlink))
        tm.that(self._git_stdout(child, "rev-parse", "lane"), eq=lane_head)

        tm.ok(
            u.Cli.run([c.Infra.GIT, "switch", "lane"], m.Cli.RunRequest(cwd=child)).map(
                lambda _: True
            )
        )
        (child / "lane.txt").write_text("unsaved work\n", encoding="utf-8")

        refused = self._run_setup(workspace, env)

        tm.that(refused.outcome.raw_return_code, ne=0)
        tm.that(refused.stderr, has="local changes")
        tm.that(self._git_state(child), eq=("lane", lane_head))
        tm.that((child / "lane.txt").read_text(encoding="utf-8"), eq="unsaved work\n")

        (child / "lane.txt").write_text("lane work\n", encoding="utf-8")
        for lock in locks:
            lock.write_text("unsaved lock\n", encoding="utf-8")
        self._git_stdout(child, "add", "uv.lock")
        before = self._git_stdout(child, "status", "--porcelain")

        refused = self._run_setup(workspace, env)

        tm.that(refused.outcome.raw_return_code, ne=0)
        tm.that(refused.stderr, has="local changes")
        tm.that(self._git_state(child), eq=("lane", lane_head))
        tm.that(self._git_stdout(child, "status", "--porcelain"), eq=before)
        tm.that(self._git_stdout(child, "show", ":uv.lock"), eq="unsaved lock")
        for lock in locks:
            tm.that(lock.read_text(encoding="utf-8"), eq="unsaved lock\n")

    @FlextInfraTestRunner.nodes.mark.slow
    def test_setup_refuses_to_overwrite_an_ignored_member_file(
        self,
        tmp_path: Path,
    ) -> None:
        """An ignored file survives when the recorded gitlink tracks its path."""
        workspace = self._create_uninitialized_workspace(
            tmp_path, self._render_repository_root_makefile(tmp_path)
        )
        env = {**os.environ, "GIT_ALLOW_PROTOCOL": "file"}
        initialized = self._run_setup(workspace, env)
        tm.ok(u.Cli.process_succeeded(initialized.outcome), msg=initialized.stderr)
        child = workspace / "flext-core"
        path = "src/flext_core/__init__.py"
        self._git_stdout(child, "switch", "-c", "lane")
        self._git_stdout(child, "rm", path)
        (child / ".gitignore").write_text(f"/{path}\n", encoding="utf-8")
        u.Tests.commit_git_changes(child, "Ignore the local file")
        source = tmp_path / "member-source"
        self._git_stdout(source, "switch", "0.12.0-dev")
        (source / "remote.txt").write_text("remote data\n", encoding="utf-8")
        u.Tests.commit_git_changes(source, "Advance the recorded gitlink")
        target = self._git_stdout(source, "rev-parse", "HEAD")
        (source / "remote.txt").write_text("later remote data\n", encoding="utf-8")
        u.Tests.commit_git_changes(source, "Advance beyond the recorded gitlink")
        self._git_stdout(source, "push", c.Infra.GIT_ORIGIN, "0.12.0-dev")
        self._git_stdout(child, "config", "protocol.version", "0")
        self._git_stdout(
            workspace, "update-index", "--cacheinfo", f"160000,{target},flext-core"
        )
        before = self._git_state(child)
        ignored = child / path
        ignored.parent.mkdir(parents=True, exist_ok=True)
        ignored.write_text("local data\n", encoding="utf-8")
        tm.that(self._git_stdout(child, "status", "--porcelain"), eq="")

        refused = self._run_setup(workspace, env)

        tm.that(refused.outcome.raw_return_code, ne=0)
        tm.that(refused.stderr, has=path)
        tm.that(self._git_stdout(child, "cat-file", "-t", target), eq="commit")
        tm.that(self._git_state(child), eq=before)
        tm.that(ignored.read_text(encoding="utf-8"), eq="local data\n")

    @FlextInfraTestRunner.nodes.mark.slow
    def test_setup_keeps_a_dirty_member_at_its_prepared_gitlink(
        self,
        tmp_path: Path,
    ) -> None:
        """A dirty member whose HEAD is the prepared gitlink is not refused."""
        rendered = self._render_repository_root_makefile(tmp_path)
        workspace = self._create_uninitialized_workspace(tmp_path, rendered)
        env = os.environ.copy()
        env["GIT_ALLOW_PROTOCOL"] = "file"
        env["MISE_TRUSTED_CONFIG_PATHS"] = str(workspace)
        initialized = self._run_setup(workspace, env)
        tm.that(
            u.Cli.process_succeeded(initialized.outcome),
            eq=True,
            msg=initialized.stdout + initialized.stderr,
        )
        child = workspace / "flext-core"
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "switch", "-c", "lane"], m.Cli.RunRequest(cwd=child)
            ).map(lambda _: True)
        )
        (child / "lane.txt").write_text("lane work\n", encoding="utf-8")
        u.Tests.commit_git_changes(child, "lane work")
        lane_head = self._git_stdout(child, "rev-parse", "HEAD")
        self._git_stdout(
            workspace,
            "update-index",
            "--cacheinfo",
            f"160000,{lane_head},flext-core",
        )
        (child / "lane.txt").write_text("unsaved work\n", encoding="utf-8")

        process = self._run_setup(workspace, env)

        tm.that(u.Cli.process_succeeded(process.outcome), eq=True, msg=process.stderr)
        tm.that(self._git_state(child), eq=("lane", lane_head))
        tm.that((child / "lane.txt").read_text(encoding="utf-8"), eq="unsaved work\n")

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("dirty", [False, True])
    def test_a_member_commit_never_moves_its_siblings(
        self,
        tmp_path: Path,
        *,
        dirty: bool,
    ) -> None:
        """Setup run by one member's hook leaves every other lane where it is."""
        rendered = self._render_repository_root_makefile(tmp_path)
        workspace = self._create_uninitialized_workspace(tmp_path, rendered)
        env = os.environ.copy()
        env["GIT_ALLOW_PROTOCOL"] = "file"
        env["MISE_TRUSTED_CONFIG_PATHS"] = str(workspace)
        initialized = self._run_setup(workspace, env)
        tm.that(
            u.Cli.process_succeeded(initialized.outcome),
            eq=True,
            msg=initialized.stdout + initialized.stderr,
        )
        sibling = workspace / "flext-core"
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "switch", "-c", "lane"], m.Cli.RunRequest(cwd=sibling)
            ).map(lambda _: True)
        )
        (sibling / "lane.txt").write_text("lane work\n", encoding="utf-8")
        u.Tests.commit_git_changes(sibling, "lane work")
        lane = ("lane", self._git_stdout(sibling, "rev-parse", "HEAD"))
        content = "unsaved work\n" if dirty else "lane work\n"
        (sibling / "lane.txt").write_text(content, encoding="utf-8")
        invoking = {**env, "FLEXT_INVOKING_CHECKOUT": str(tmp_path / "other-member")}

        process = self._run_setup(workspace, invoking)

        tm.that(u.Cli.process_succeeded(process.outcome), eq=True, msg=process.stderr)
        tm.that(self._git_state(sibling), eq=lane)
        tm.that((sibling / "lane.txt").read_text(encoding="utf-8"), eq=content)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_setup_exempts_the_invoking_checkout_from_the_dirty_refusal(
        self,
        tmp_path: Path,
    ) -> None:
        """The member being committed is skipped, never refused as a dirty one."""
        rendered = self._render_repository_root_makefile(tmp_path)
        workspace = self._create_uninitialized_workspace(tmp_path, rendered)
        env = os.environ.copy()
        env["GIT_ALLOW_PROTOCOL"] = "file"
        env["MISE_TRUSTED_CONFIG_PATHS"] = str(workspace)
        initialized = self._run_setup(workspace, env)
        tm.that(
            u.Cli.process_succeeded(initialized.outcome),
            eq=True,
            msg=initialized.stdout + initialized.stderr,
        )
        child = workspace / "flext-core"
        (child / "lane.txt").write_text("unsaved work\n", encoding="utf-8")
        exempt = {**env, "FLEXT_INVOKING_CHECKOUT": str(child.resolve())}

        progressed = self._run_setup(workspace, exempt)

        tm.that(
            u.Cli.process_succeeded(progressed.outcome),
            eq=True,
            msg=progressed.stdout + progressed.stderr,
        )
        tm.that((child / "lane.txt").read_text(encoding="utf-8"), eq="unsaved work\n")

    @FlextInfraTestRunner.nodes.mark.slow
    def test_a_linked_lane_keeps_its_member_wip(self, tmp_path: Path) -> None:
        """A linked lane never advances its member: the member WIP is lane work."""
        rendered = self._render_repository_root_makefile(tmp_path)
        workspace = self._create_uninitialized_workspace(tmp_path, rendered)
        env = os.environ.copy()
        env["GIT_ALLOW_PROTOCOL"] = "file"
        env["MISE_TRUSTED_CONFIG_PATHS"] = str(workspace)
        tm.ok(u.Cli.process_succeeded(self._run_setup(workspace, env).outcome))
        linked = tmp_path / "linked-lane"
        self._git_stdout(
            workspace,
            "worktree",
            "add",
            "-b",
            "linked-lane",
            str(linked),
            "0.12.0-dev",
        )
        child = linked / "flext-core"
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "submodule", "update", "--init", "--", "flext-core"],
                m.Cli.RunRequest(cwd=linked, env=env),
            ).map(lambda _: True)
        )
        (child / "lane.txt").write_text("lane work\n", encoding="utf-8")
        u.Tests.commit_git_changes(child, "lane work")
        (child / "lane.txt").write_text("unsaved work\n", encoding="utf-8")
        env["MISE_TRUSTED_CONFIG_PATHS"] = f"{workspace}{os.pathsep}{linked}"

        process = self._run_setup(linked, env)

        tm.that(
            u.Cli.process_succeeded(process.outcome),
            eq=True,
            msg=process.stdout + process.stderr,
        )
        tm.that((child / "lane.txt").read_text(encoding="utf-8"), eq="unsaved work\n")

    @FlextInfraTestRunner.nodes.mark.slow
    def test_setup_refuses_relocated_git_index(self, tmp_path: Path) -> None:
        """A relocated index is refused before any gitlink is materialized."""
        workspace = self._create_uninitialized_workspace(
            tmp_path,
            self._render_repository_root_makefile(tmp_path),
        )
        env = {
            **os.environ,
            "GIT_ALLOW_PROTOCOL": "file",
            "GIT_INDEX_FILE": str(tmp_path / "relocated-index"),
        }

        process = self._run_setup(workspace, env)

        tm.that(process.outcome.raw_return_code, eq=2)
        tm.that(process.stderr, has="relocated Git index")
        tm.fail((workspace / "flext-core" / c.GIT_DIR_NAME).exists())

    @FlextInfraTestRunner.nodes.mark.slow
    def test_missing_submodule_origin_fails_without_materializing_checkout(
        self,
        tmp_path: Path,
    ) -> None:
        """A failed real Git clone stays red and leaves its gitlink uninitialized."""
        rendered = self._render_repository_root_makefile(tmp_path)
        workspace = self._create_uninitialized_workspace(tmp_path, rendered)
        missing_origin = tmp_path / "missing-member-origin"
        tm.ok(
            u.Cli.run(
                [
                    c.Infra.GIT,
                    "config",
                    "-f",
                    ".gitmodules",
                    "submodule.flext-core.url",
                    str(missing_origin),
                ],
                m.Cli.RunRequest(cwd=workspace),
            ).map(lambda _: True),
        )
        credential = "test-submodule-credential-never-log"
        env = {**os.environ, "GIT_ALLOW_PROTOCOL": "file", "GITHUB_TOKEN": credential}

        process = self._run_setup(workspace, env)

        tm.that(process.outcome.raw_return_code, eq=2)
        tm.that(process.stderr, has=str(missing_origin))
        tm.that(process.stdout + process.stderr, lacks=credential)
        tm.fail((workspace / "flext-core" / c.GIT_DIR_NAME).exists())

    @FlextInfraTestRunner.nodes.mark.slow
    def test_setup_environment_provisions_members_before_the_environment(
        self,
        tmp_path: Path,
    ) -> None:
        """Native setup provisions the gitlink before frozen sync checks the lock."""
        rendered = self._render_repository_root_makefile(tmp_path)
        tm.that(rendered, has="MAKE_PROFILE := workspace")
        workspace = self._create_uninitialized_workspace(tmp_path, rendered)
        env = {
            key: value
            for key, value in os.environ.items()
            if key not in {"SETUP_PYTHON", "CI"}
        }
        env.update({"GIT_ALLOW_PROTOCOL": "file", "UV_OFFLINE": "true"})

        process = self._run_make(
            workspace,
            env,
            "--no-print-directory",
            "_setup_native_prepare",
        )

        output = process.stdout + process.stderr
        tm.that(process.outcome.raw_return_code, eq=2, msg=output)
        tm.that(output, has=["Unable to find lockfile", "uv.lock", "--frozen"])
        tm.ok((workspace / "flext-core" / c.PYPROJECT_FILENAME).is_file())
        gitlink = self._git_stdout(workspace, "rev-parse", "HEAD:flext-core")
        tm.that(self._git_state(workspace / "flext-core"), eq=("", gitlink))
        tm.fail((workspace / "uv.lock").exists())
        tm.fail((u.Infra.runtime_environment_dir(workspace) / "pyvenv.cfg").is_file())

    @FlextInfraTestRunner.nodes.mark.slow
    def test_unexpected_git_probe_failure_preserves_cause(self, tmp_path: Path) -> None:
        """A failing submodule status probe propagates its own cause and code."""
        workspace = self._create_uninitialized_workspace(
            tmp_path,
            self._render_repository_root_makefile(tmp_path),
        )
        real_git = tm.not_none(shutil.which("git"))
        fake_bin = tmp_path / "failing-git-bin"
        fake_bin.mkdir()
        command_fragment = "submodule status"
        u.Tests.write_executable(
            fake_bin / "git",
            "#!/bin/sh\n"
            "set -eu\n"
            f'case "$*" in *{shlex.quote(command_fragment)}*)\n'
            "  printf 'injected git failure\\n' >&2\n"
            "  exit 42\n"
            "  ;;\n"
            "esac\n"
            f'exec {shlex.quote(real_git)} "$@"\n',
        )
        env = {
            **os.environ,
            "PATH": f"{fake_bin}{os.pathsep}{os.environ['PATH']}",
            "GIT_ALLOW_PROTOCOL": "file",
        }

        process = self._run_setup(workspace, env)

        tm.that(process.outcome.raw_return_code, eq=2)
        tm.that(process.stderr, has="injected git failure")
        tm.that(process.stderr, has="Error 42")
