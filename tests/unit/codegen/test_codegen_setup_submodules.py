"""Behavioral proof for generated setup submodule bootstrapping.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import shutil
from collections.abc import Mapping
from pathlib import Path

import flext_infra
from flext_infra import config
from tests import c, m, p, tm, u

# The run-scoped template resolves a real toolchain through Make upg before any
# item starts; each scenario provisions its own physical environment frozen
# from those resolved dependency locks.
# Make test-full owns these external installer and Git integration scenarios.
pytestmark = [
    flext_infra.FlextInfraTestRunner.nodes.mark.slow,
    flext_infra.FlextInfraTestRunner.nodes.mark.remote,
]


class TestsFlextInfraCodegenSetupSubmodules:
    """Tests for ``FlextInfraCodegenSetupSubmodules``."""

    @flext_infra.FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def generated_project_template(
        resolved_make_templates: Mapping[c.Infra.MakeProfile, Path],
    ) -> Path:
        """Return the run's standalone consumer, resolved once by ``make upg``.

        Returns:
            The run's standalone consumer, resolved once by ``make upg``.

        """
        return resolved_make_templates[c.Infra.MakeProfile.STANDALONE]

    @staticmethod
    def _git(root: Path, *arguments: str) -> str:
        return tm.ok(
            u.Cli.run(["git", *arguments], m.Cli.RunRequest(cwd=root)).map(
                lambda output: output.stdout.strip()
            )
        ).strip()

    @classmethod
    def _commit_repository(cls, root: Path, branch: str, marker: str) -> None:
        root.mkdir(parents=True, exist_ok=True)
        cls._git(root, "init", "-q", "-b", branch)
        cls._git(root, "config", "user.email", "tests@flext.local")
        cls._git(root, "config", "user.name", "FLEXT Tests")
        (root / "marker.txt").write_text(marker, encoding="utf-8")
        cls._git(root, "add", "marker.txt")
        cls._git(root, "commit", "-q", "-m", marker)
        # A scenario repository publishes its integration line exactly as a
        # real clone would; the branch is a Git fact, never a checkout guess.
        cls._git(root, "update-ref", f"refs/remotes/origin/{branch}", "HEAD")

    @classmethod
    def _generated_project(cls, root: Path, template: Path) -> None:
        # Only governed source and lock inputs travel; setup creates a distinct
        # physical environment for every scenario instead of borrowing the seed.
        root.mkdir(parents=True)
        u.Tests.copy_tracked_mise_seeds(root, source_root=template)
        for relative in (
            c.Infra.MAKEFILE_FILENAME,
            c.PYPROJECT_FILENAME,
            c.Infra.UV_LOCK_FILENAME,
            c.Infra.ENVRC_FILENAME,
            c.Infra.ENVRC_LOCAL_RELPATH,
            c.Infra.CUSTOM_MAKE_FILENAME,
            config.Infra.codegen.scaffold.project.readme,
            f"{c.CONFIG_DIR_NAME}/{c.Infra.BEADS_CONFIG_FILENAME}",
            c.Infra.BEADS_METADATA_RELPATH,
        ):
            destination = root / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            _ = shutil.copy2(template / relative, destination)
        shutil.copytree(
            template / c.Infra.DEFAULT_SRC_DIR,
            root / c.Infra.DEFAULT_SRC_DIR,
            ignore=shutil.ignore_patterns("__pycache__"),
        )
        u.Tests.initialize_git_repo(root)
        tm.fail(u.Infra.runtime_environment_dir(root).exists())

    @staticmethod
    def _setup(root: Path, *, ci: bool = False) -> p.Cli.CommandOutput:
        """Invoke the generated public verb with real managed executables.

        Returns:
            The resulting ``p.Cli.CommandOutput``.

        """
        make = config.Infra.codegen.make
        environment = {"GIT_ALLOW_PROTOCOL": "file:https:ssh"}
        if ci:
            environment[make.ci.variable] = make.ci.value
        return tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "setup"],
                cwd=root,
                env=environment,
            ),
        )

    @classmethod
    def _assert_setup(cls, root: Path, *, ci: bool = False) -> p.Cli.CommandOutput:
        """Require installed metadata and activation from the real post-setup hook.

        Returns:
            The resulting ``p.Cli.CommandOutput``.

        """
        process = cls._setup(root, ci=ci)
        tm.that(
            u.Cli.process_succeeded(process.outcome),
            eq=True,
            msg=process.stdout + process.stderr,
        )
        environment = u.Infra.runtime_environment_dir(root)
        tm.ok((environment / "pyvenv.cfg").is_file())
        tm.fail(environment.is_symlink())
        tm.that(process.stdout, has="installed-runtime-verified")
        return process

    @classmethod
    def _assert_detached_recorded_gitlink(cls, project: Path) -> None:
        checkout = project / "vendor/source"
        tm.that(cls._git(checkout, "branch", "--show-current"), eq="")
        tm.that(
            cls._git(checkout, "rev-parse", "HEAD"),
            eq=cls._git(project, "rev-parse", "HEAD:vendor/source"),
        )

    @classmethod
    def _seed_unmanaged_upstream(cls, tmp_path: Path, template: Path) -> Path:
        source = tmp_path / "source"
        cls._commit_repository(source, "upstream", "foreign")
        project = tmp_path / "project"
        cls._generated_project(project, template)
        cls._add_submodule(
            project,
            source,
            "vendor/upstream",
            "upstream",
            managed=False,
        )
        return project

    @classmethod
    def _add_submodule(
        cls,
        superproject: Path,
        repository: Path,
        path: str,
        branch: str,
        *,
        managed: bool = True,
    ) -> None:
        cls._git(
            superproject,
            "-c",
            "protocol.file.allow=always",
            "submodule",
            "add",
            "-q",
            "-f",
            "-b",
            branch,
            str(repository),
            path,
        )
        cls._git(
            superproject,
            "config",
            "-f",
            ".gitmodules",
            f"submodule.{path}.flext-managed",
            str(managed).lower(),
        )
        cls._git(superproject / path, "config", "user.email", "tests@flext.local")
        cls._git(superproject / path, "config", "user.name", "FLEXT Tests")
        cls._git(superproject, "add", "-f", ".gitmodules", path)
        cls._git(superproject, "commit", "-q", "-m", f"Add {path}")

    @classmethod
    def _branch_scenario(
        cls,
        tmp_path: Path,
        template: Path,
        *,
        superproject_branch: str,
        member_branch: str,
    ) -> Path:
        """Provision a project whose member sits on the requested branch.

        Returns:
            The resulting ``Path``.

        """
        source = tmp_path / "source"
        cls._commit_repository(source, "declared-dev", "source")
        project = tmp_path / "project"
        cls._generated_project(project, template)
        cls._add_submodule(project, source, "vendor/source", "declared-dev")
        if superproject_branch != "main":
            cls._git(project, "switch", "-q", "-c", superproject_branch)
        if member_branch != "declared-dev":
            cls._git(project / "vendor/source", "switch", "-q", "-c", member_branch)
        return project

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_virgin_submodule_initializes_only_direct_owner_before_environment(
        self,
        tmp_path: Path,
        generated_project_template: Path,
    ) -> None:
        """Test virgin submodule initializes only direct owner before environment."""
        nested = tmp_path / "nested"
        child = tmp_path / "child"
        self._commit_repository(nested, "nested-dev", "nested")
        self._commit_repository(child, "child-dev", "child")
        self._add_submodule(child, nested, "nested", "nested-dev")

        source = tmp_path / "source"
        self._commit_repository(source, "source-dev", "source")
        self._add_submodule(source, child, "child", "child-dev")

        project = tmp_path / "project"
        self._generated_project(project, generated_project_template)
        self._add_submodule(project, source, "vendor/source", "source-dev")
        self._git(project, "submodule", "deinit", "-q", "-f", "--all")
        direct_marker = project / "vendor/source/marker.txt"
        nested_marker = project / "vendor/source/child/nested/marker.txt"
        # Hatchling consumes this real gitlink file while uv builds the package.
        # A setup that reaches the build before initialization fails natively.
        pyproject = project / c.PYPROJECT_FILENAME
        document = u.Tests.toml_doc(pyproject.read_text(encoding="utf-8"))
        metadata = tm.not_none(u.Cli.toml_table_child(document, "project"))
        metadata["readme"] = {
            "file": direct_marker.relative_to(project).as_posix(),
            "content-type": "text/plain",
        }
        tm.ok(u.Cli.atomic_write_text_file(pyproject, u.Cli.toml_dumps(document)))
        tm.fail(direct_marker.exists())

        self._assert_setup(project)
        self._assert_detached_recorded_gitlink(project)
        tm.fail(nested_marker.exists())

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_setup_is_repeatable_with_managed_submodule(
        self,
        tmp_path: Path,
        generated_project_template: Path,
    ) -> None:
        """Idempotent setup succeeds twice when the submodule is already valid."""
        source = tmp_path / "source"
        self._commit_repository(source, "declared-dev", "source")
        project = tmp_path / "project"
        self._generated_project(project, generated_project_template)
        self._add_submodule(project, source, "vendor/source", "declared-dev")
        self._assert_setup(project)
        self._assert_setup(project)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_submodule_setup_never_fetches_or_recurses(
        self,
        tmp_path: Path,
        generated_project_template: Path,
    ) -> None:
        """Local gitlinks remain usable with unreachable direct and nested origins."""
        nested = tmp_path / "nested"
        source = tmp_path / "source"
        self._commit_repository(nested, "nested-dev", "nested")
        self._commit_repository(source, "source-dev", "source")
        self._add_submodule(source, nested, "nested", "nested-dev")
        self._git(
            source,
            "config",
            "-f",
            ".gitmodules",
            "submodule.nested.url",
            str(tmp_path / "absent-nested-origin"),
        )
        self._git(source, "add", ".gitmodules")
        self._git(source, "commit", "-q", "-m", "Declare unreachable nested origin")
        project = tmp_path / "project"
        self._generated_project(project, generated_project_template)
        self._add_submodule(project, source, "vendor/source", "source-dev")
        checkout = project / "vendor/source"
        self._git(
            project,
            "config",
            "-f",
            ".gitmodules",
            "submodule.vendor/source.url",
            str(tmp_path / "absent-origin"),
        )
        self._git(
            checkout,
            "remote",
            "set-url",
            "origin",
            str(tmp_path / "absent-origin"),
        )
        recorded = self._git(checkout, "rev-parse", "HEAD")

        self._assert_setup(project)

        tm.that(self._git(checkout, "rev-parse", "HEAD"), eq=recorded)
        tm.fail((checkout / "nested/marker.txt").exists())

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_setup_is_repeatable_without_gitmodules(
        self,
        tmp_path: Path,
        generated_project_template: Path,
    ) -> None:
        """Repeated setup restores a removed distribution without changing the lock."""
        project = tmp_path / "project"
        self._generated_project(project, generated_project_template)
        self._assert_setup(project)
        lock = project / c.Infra.UV_LOCK_FILENAME
        before = lock.read_bytes()
        self._assert_setup(project)
        tm.that(lock.read_bytes(), eq=before)
        distribution = tm.ok(
            u.Infra.read_project_metadata_state(project)
        ).metadata.project.name
        python = str(u.Infra.runtime_python(project))
        tm.ok(
            u.Cli.run(
                [
                    u.Tests.managed_uv(),
                    "pip",
                    "uninstall",
                    "--python",
                    python,
                    distribution,
                ],
                m.Cli.RunRequest(cwd=project),
            ),
        )
        # uv may return success for an already absent distribution. Require the
        # installed runtime to confirm the transition before testing repair.
        probe = (
            "import importlib.metadata as metadata, sys\n"
            "try:\n    metadata.distribution(sys.argv[1])\n"
            "except metadata.PackageNotFoundError:\n    sys.exit(0)\n"
            "sys.exit('distribution still installed')"
        )
        absent = tm.ok(
            u.Cli.run(
                [python, "-I", "-c", probe, distribution],
                m.Cli.RunRequest(cwd=project),
            ),
        )
        tm.that(u.Cli.process_succeeded(absent.outcome), eq=True, msg=absent.stderr)
        self._assert_setup(project)
        tm.that(lock.read_bytes(), eq=before)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_ci_setup_runs_declared_post_setup_dependencies(
        self,
        tmp_path: Path,
        generated_project_template: Path,
    ) -> None:
        """Cold CI setup executes the declared hook against its installed runtime."""
        project = tmp_path / "project"
        self._generated_project(project, generated_project_template)
        make = config.Infra.codegen.make
        probe = (
            "import importlib.metadata, sys, tomllib; from pathlib import Path; "
            f'project = tomllib.loads(Path("{c.PYPROJECT_FILENAME}").read_text())'
            '["project"]; '
            'assert Path(sys.prefix) == Path("$(RUNTIME_VENV)"); '
            'assert importlib.metadata.version(project["name"]) == project["version"]; '
            'print("installed-runtime-verified")'
        )
        (project / c.Infra.CUSTOM_MAKE_FILENAME).write_text(
            ".PHONY: post-setup\npost-setup:\n"
            f'\t@test "$({make.ci.variable})" = "{make.ci.value}"\n'
            f"\t@$(UV_RUN) python -c '{probe}'\n",
            encoding="utf-8",
        )
        self._assert_setup(project, ci=True)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_content_only_submodule_is_never_initialized(
        self,
        tmp_path: Path,
        generated_project_template: Path,
    ) -> None:
        """A checkout without the config-owned marker remains untouched."""
        project = self._seed_unmanaged_upstream(tmp_path, generated_project_template)
        self._git(project, "submodule", "deinit", "-q", "-f", "--all")

        self._assert_setup(project)

        tm.fail((project / "vendor/upstream/marker.txt").exists())

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_content_only_submodule_config_and_wip_are_never_mutated(
        self,
        tmp_path: Path,
        generated_project_template: Path,
    ) -> None:
        """Setup neither synchronizes nor validates an immutable checkout."""
        project = self._seed_unmanaged_upstream(tmp_path, generated_project_template)
        checkout = project / "vendor/upstream"
        marker = checkout / "marker.txt"
        marker.write_text("foreign wip", encoding="utf-8")
        configured_url = self._git(
            project,
            "config",
            "--get",
            "submodule.vendor/upstream.url",
        )
        self._git(
            project,
            "config",
            "-f",
            ".gitmodules",
            "submodule.vendor/upstream.url",
            "https://example.test/foreign.git",
        )

        self._assert_setup(project)

        tm.that(marker.read_text(encoding="utf-8"), eq="foreign wip")
        tm.that(
            self._git(project, "config", "--get", "submodule.vendor/upstream.url"),
            eq=configured_url,
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "member_branch",
        ["declared-dev", "feature/lane", "local-work"],
    )
    def test_accepted_branch_provisions_the_environment(
        self,
        tmp_path: Path,
        generated_project_template: Path,
        member_branch: str,
    ) -> None:
        """An initialized checkout on any named lane is left untouched."""
        project = self._branch_scenario(
            tmp_path,
            generated_project_template,
            superproject_branch="feature/lane",
            member_branch=member_branch,
        )

        result = self._assert_setup(project)

        tm.ok(u.Cli.process_succeeded(result.outcome))
        tm.that(result.stderr, lacks="conflicting branch")
        tm.that(
            self._git(project / "vendor/source", "branch", "--show-current"),
            eq=member_branch,
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_lane_branch_keeps_head_and_dirty_work(
        self,
        tmp_path: Path,
        generated_project_template: Path,
    ) -> None:
        """A member on the superproject lane branch provisions without any fetch."""
        project = self._branch_scenario(
            tmp_path,
            generated_project_template,
            superproject_branch="feature/lane",
            member_branch="feature/lane",
        )
        checkout = project / "vendor/source"
        dirty = checkout / "marker.txt"
        dirty.write_text("lane wip", encoding="utf-8")
        head = self._git(checkout, "rev-parse", "HEAD")

        result = self._assert_setup(project)

        tm.ok(u.Cli.process_succeeded(result.outcome))
        tm.that(result.stderr, lacks="fetch origin")
        tm.that(self._git(checkout, "branch", "--show-current"), eq="feature/lane")
        tm.that(self._git(checkout, "rev-parse", "HEAD"), eq=head)
        tm.that(dirty.read_text(encoding="utf-8"), eq="lane wip")

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_local_changes_are_preserved_on_declared_branch(
        self,
        tmp_path: Path,
        generated_project_template: Path,
    ) -> None:
        """Test local changes are preserved on declared branch."""
        source = tmp_path / "source"
        self._commit_repository(source, "declared-dev", "source")
        project = tmp_path / "project"
        self._generated_project(project, generated_project_template)
        self._add_submodule(project, source, "vendor/source", "declared-dev")
        marker = project / "vendor/source/marker.txt"
        marker.write_text("local change", encoding="utf-8")
        result = self._assert_setup(project)

        tm.ok(u.Cli.process_succeeded(result.outcome))
        tm.that(marker.read_text(encoding="utf-8"), eq="local change")

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_declared_branch_ahead_of_gitlink_is_preserved(
        self,
        tmp_path: Path,
        generated_project_template: Path,
    ) -> None:
        """Test declared branch ahead of gitlink is preserved."""
        source = tmp_path / "source"
        self._commit_repository(source, "declared-dev", "source")
        project = tmp_path / "project"
        self._generated_project(project, generated_project_template)
        self._add_submodule(project, source, "vendor/source", "declared-dev")
        checkout = project / "vendor/source"
        advanced_marker = checkout / "advanced.txt"
        advanced_marker.write_text("fix forward", encoding="utf-8")
        self._git(checkout, "add", "advanced.txt")
        self._git(checkout, "commit", "-q", "-m", "Advance declared branch")
        advanced_head = self._git(checkout, "rev-parse", "HEAD")

        self._assert_setup(project)

        tm.that(self._git(checkout, "branch", "--show-current"), eq="declared-dev")
        tm.that(self._git(checkout, "rev-parse", "HEAD"), eq=advanced_head)
        tm.that(advanced_marker.read_text(encoding="utf-8"), eq="fix forward")

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_dirty_member_ahead_of_gitlink_is_never_refused_or_moved(
        self,
        tmp_path: Path,
        generated_project_template: Path,
    ) -> None:
        """A member committing its own change stays put ahead of the gitlink."""
        source = tmp_path / "source"
        self._commit_repository(source, "declared-dev", "source")
        project = tmp_path / "project"
        self._generated_project(project, generated_project_template)
        self._add_submodule(project, source, "vendor/source", "declared-dev")
        checkout = project / "vendor/source"
        (checkout / "advanced.txt").write_text("fix forward", encoding="utf-8")
        self._git(checkout, "add", "advanced.txt")
        self._git(checkout, "commit", "-q", "-m", "Advance declared branch")
        advanced_head = self._git(checkout, "rev-parse", "HEAD")
        staged = checkout / "staged.txt"
        staged.write_text("staged change", encoding="utf-8")
        self._git(checkout, "add", "staged.txt")

        result = self._assert_setup(project)

        tm.ok(u.Cli.process_succeeded(result.outcome))
        tm.that(result.stderr, lacks="governed member has local changes")
        tm.that(self._git(checkout, "rev-parse", "HEAD"), eq=advanced_head)
        tm.that(staged.read_text(encoding="utf-8"), eq="staged change")

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_upg_locks_in_a_member_behind_the_gitlink_are_restored_then_updated(
        self,
        tmp_path: Path,
        generated_project_template: Path,
    ) -> None:
        """A workspace relock never refuses the gitlink update: locks are restored."""
        source = tmp_path / "source"
        self._commit_repository(source, "declared-dev", "source")
        (source / "uv.lock").write_text("locked\n", encoding="utf-8")
        (source / "mise.lock").write_text("locked\n", encoding="utf-8")
        self._git(source, "add", "uv.lock", "mise.lock")
        self._git(source, "commit", "-q", "-m", "locks")
        self._git(source, "update-ref", "refs/remotes/origin/declared-dev", "HEAD")
        project = tmp_path / "project"
        self._generated_project(project, generated_project_template)
        self._add_submodule(project, source, "vendor/source", "declared-dev")
        checkout = project / "vendor/source"
        (source / "newer.txt").write_text("newer\n", encoding="utf-8")
        self._git(source, "add", "newer.txt")
        self._git(source, "commit", "-q", "-m", "newer")
        self._git(source, "update-ref", "refs/remotes/origin/declared-dev", "HEAD")
        recorded = self._git(source, "rev-parse", "HEAD")
        self._git(checkout, "fetch", "-q", "origin")
        self._git(checkout, "checkout", "-q", "origin/declared-dev")
        self._git(project, "add", "vendor/source")
        self._git(project, "commit", "-q", "-m", "advance gitlink")
        self._git(checkout, "checkout", "-q", "--detach", "HEAD~1")
        (checkout / "uv.lock").write_text("relocked\n", encoding="utf-8")
        (checkout / "mise.lock").write_text("relocked\n", encoding="utf-8")

        result = self._assert_setup(project)

        tm.ok(u.Cli.process_succeeded(result.outcome))
        tm.that(result.stderr, lacks="governed member has local changes")
        tm.that(self._git(checkout, "status", "--porcelain"), eq="")
        tm.that(self._git(checkout, "rev-parse", "HEAD"), eq=recorded)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_unmanaged_third_party_submodule_is_never_mutated(
        self,
        tmp_path: Path,
        generated_project_template: Path,
    ) -> None:
        """Test unmanaged third party submodule is never mutated."""
        source = tmp_path / "third-party-source"
        self._commit_repository(source, "vendor-main", "vendor")
        project = tmp_path / "project"
        self._generated_project(project, generated_project_template)
        self._add_submodule(
            project,
            source,
            "vendor/third-party",
            "vendor-main",
            managed=False,
        )
        checkout = project / "vendor/third-party"
        self._git(checkout, "switch", "-q", "-c", "fork-local")
        marker = checkout / "fork.patch"
        marker.write_text("third-party wip", encoding="utf-8")
        head = self._git(checkout, "rev-parse", "HEAD")

        self._assert_setup(project)

        tm.that(self._git(checkout, "branch", "--show-current"), eq="fork-local")
        tm.that(self._git(checkout, "rev-parse", "HEAD"), eq=head)
        tm.that(marker.read_text(encoding="utf-8"), eq="third-party wip")

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_same_branch_declaration_initializes_recorded_gitlink(
        self,
        tmp_path: Path,
        generated_project_template: Path,
    ) -> None:
        """Test same branch declaration initializes recorded gitlink."""
        source = tmp_path / "source"
        self._commit_repository(source, "main", "source")
        project = tmp_path / "project"
        self._generated_project(project, generated_project_template)
        self._add_submodule(project, source, "vendor/source", "main")
        self._git(
            project,
            "config",
            "-f",
            ".gitmodules",
            "submodule.vendor/source.branch",
            ".",
        )
        self._git(project, "add", ".gitmodules")
        self._git(project, "commit", "-q", "-m", "Track superproject branch")
        self._git(project, "submodule", "deinit", "-q", "-f", "--all")

        self._assert_setup(project)
        self._assert_detached_recorded_gitlink(project)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_setup_succeeds_when_gitlink_is_ahead_of_origin(
        self,
        tmp_path: Path,
        generated_project_template: Path,
    ) -> None:
        """Present pin matching HEAD must verify even when origin lags the pin."""
        source = tmp_path / "source"
        self._commit_repository(source, "declared-dev", "source")
        project = tmp_path / "project"
        self._generated_project(project, generated_project_template)
        self._add_submodule(project, source, "vendor/source", "declared-dev")
        checkout = project / "vendor/source"
        ahead = checkout / "ahead.txt"
        ahead.write_text("local ahead of origin", encoding="utf-8")
        self._git(checkout, "add", "ahead.txt")
        self._git(checkout, "commit", "-q", "-m", "ahead of origin")
        # Advance the superproject gitlink to the local tip without pushing origin.
        self._git(project, "add", "-f", "vendor/source")
        self._git(project, "commit", "-q", "-m", "pin ahead of origin")
        dirty = checkout / "dirty.txt"
        dirty.write_text("preserve me", encoding="utf-8")
        result = self._assert_setup(project)

        tm.ok(u.Cli.process_succeeded(result.outcome))
        tm.that(dirty.read_text(encoding="utf-8"), eq="preserve me")
        tm.that(self._git(checkout, "branch", "--show-current"), eq="declared-dev")
