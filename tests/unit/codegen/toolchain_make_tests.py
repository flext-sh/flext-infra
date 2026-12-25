"""Runtime contract for recursive GNU Make in generated projects.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

from tests import FlextInfraTestRunner, c, config, m, tm, u


class TestsFlextInfraToolchainMake:
    """The generated Makefile recurses through the system-owned GNU Make."""

    @staticmethod
    def _render_project(project: Path) -> None:
        """Render the canonical standalone Makefile into ``project``."""
        workspace = u.Tests.standalone_workspace(project)
        u.Tests.copy_tracked_mise_seeds(project)
        (project / c.Infra.MAKEFILE_FILENAME).write_text(
            u.Tests.conform_makefile_text(project, workspace),
            encoding=c.DEFAULT_ENCODING,
        )

    @FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def rendered_project(tmp_path: Path) -> Path:
        """Render the standalone Makefile before the measured test call.

        Returns:
            The project root.

        """
        project = tmp_path / "project"
        TestsFlextInfraToolchainMake._render_project(project)
        return project

    @FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def bootstrap_failure_project(tmp_path: Path) -> tuple[Path, Path]:
        """Render the real project before its bootstrap executable is damaged.

        Returns:
            The project root and its admitted native Mise executable.

        """
        native = tm.ok(
            u.Infra.managed_mise_self(tm.not_none(u.Infra.project_root(Path(__file__))))
        )
        pinned = tm.ok(
            u.Cli.run([str(native), "--version"], m.Cli.RunRequest()).map(
                lambda output: output.stdout.strip()
            )
        ).split()[0]
        project = tmp_path / "project"
        directory = project / c.CONFIG_DIR_NAME
        directory.mkdir(parents=True)
        tm.ok(
            u.Cli.yaml_dump(
                directory / c.Infra.CODEGEN_CONFIG_FILENAME,
                {"Infra": {"codegen": {"toolchain": {"mise_version": pinned}}}},
            ),
        )
        TestsFlextInfraToolchainMake._render_project(project)
        return project, native

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_setup_preserves_a_present_bootstrap_failure(
        tmp_path: Path,
        bootstrap_failure_project: tuple[Path, Path],
    ) -> None:
        """A damaged executable stops setup before acquisition can replace its error."""
        project, native = bootstrap_failure_project
        toolchain = tm.ok(u.Infra.load_codegen_policy(project)).toolchain
        storage = tmp_path / "mise-data"
        bootstrap = storage / (
            toolchain.mise_bootstrap_binary + (".exe" if os.name == "nt" else "")
        )
        bootstrap.parent.mkdir(parents=True)
        with native.open("rb") as stream:
            damaged = stream.read(8)
        bootstrap.write_bytes(damaged)
        bootstrap.chmod(0o755)
        observed = tm.ok(
            u.Cli.run(
                ["/bin/sh", "-c", '"$1" --version', "sh", str(bootstrap)],
                m.Cli.RunRequest(check=False, cwd=project),
            ),
        )
        tm.fail(u.Cli.process_succeeded(observed.outcome))

        setup = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "setup"],
                cwd=project,
                env={
                    c.Infra.MISE_BOOTSTRAP_STORAGE_ROOT_VARIABLE: str(storage),
                    "https_proxy": "http://127.0.0.1:9",
                    "HTTPS_PROXY": "http://127.0.0.1:9",
                },
            ),
        )

        tm.fail(u.Cli.process_succeeded(setup.outcome))
        tm.that(setup.stderr, has=f"Error {observed.outcome.raw_return_code}")
        tm.that(setup.stderr, lacks="curl:")
        tm.that(bootstrap.read_bytes(), eq=damaged)
        tm.that(tuple(bootstrap.parent.iterdir()), eq=(bootstrap,))

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("database_inspection", [False, True])
    def test_public_make_keeps_native_recursion_when_path_shadows_bare_invoker(
        tmp_path: Path,
        *,
        database_inspection: bool,
    ) -> None:
        """A bare MAKE_COMMAND must not recurse into a tool-manager shim."""
        project = tmp_path / "shadowed project"
        TestsFlextInfraToolchainMake._render_project(project)
        native_make = Path(
            tm.not_none(shutil.which(c.Infra.MAKE, path=os.defpath))
        ).resolve()
        shim_dir = tmp_path / "shims"
        shim_dir.mkdir()
        shim = shim_dir / c.Infra.MAKE
        shim.symlink_to(Path(sys.executable).resolve())
        environment = {"PATH": os.pathsep.join((str(shim_dir), os.defpath))}
        flags = ["-pn"] if database_inspection else []
        if database_inspection:
            environment.update({"CI": "true", "GITHUB_ACTIONS": "true"})
        process = tm.ok(
            u.Cli.run(
                [str(native_make), *flags, "help", f"MAKE_COMMAND={c.Infra.MAKE}"],
                m.Cli.RunRequest(
                    check=False,
                    cwd=project,
                    env=environment,
                    remove_env_keys=c.Tests.MAKE_ISOLATION_ENV_KEYS,
                ),
            )
        )

        tm.that(
            u.Cli.process_succeeded(process.outcome),
            eq=True,
            msg=process.stdout + process.stderr,
        )
        profile = c.Infra.MakeProfile.STANDALONE.value
        tm.that(process.stdout, has=f"[{profile}]")
        if database_inspection:
            tm.that(process.stdout, has=f"SELF_MAKE_EXECUTABLE := {native_make}")
            tm.that(process.stdout, lacks="ADMISSION_SYSTEMD_RUN :=")
        tm.that(shim.resolve(), eq=Path(sys.executable).resolve())

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("source", ["xdg", "home"])
    def test_bootstrap_mise_follows_the_mise_data_dir_fallbacks(
        tmp_path: Path,
        source: str,
    ) -> None:
        """Without MISE_DATA_DIR the pinned release lives under Mise's default data dir.

        XDG_DATA_HOME/mise when set, else HOME/<posix_data_home>/mise; never the
        shared ~/.local/bin/mise (flext-s2ugf.2.5).
        """
        project = tmp_path / "project"
        TestsFlextInfraToolchainMake._render_project(project)
        toolchain = config.Infra.codegen.toolchain
        home = tmp_path / "home"
        environment = {"HOME": str(home), "MISE_DATA_DIR": ""}
        if source == "xdg":
            data_home = tmp_path / "xdg-data"
            environment["XDG_DATA_HOME"] = str(data_home)
        else:
            data_home = home / toolchain.mise_bootstrap.posix_data_home
            environment["XDG_DATA_HOME"] = ""
        process = tm.ok(
            u.Cli.run(
                [c.Infra.MAKE, "-pn", "help"],
                m.Cli.RunRequest(
                    check=False,
                    cwd=project,
                    env=environment,
                    remove_env_keys=c.Tests.MAKE_ISOLATION_ENV_KEYS,
                ),
            )
        )

        expected = (
            data_home
            / toolchain.mise_bootstrap.data_dir_name
            / toolchain.mise_bootstrap_binary
        )
        tm.that(
            process.stdout,
            has=f"BOOTSTRAP_MISE := {expected}\n",
            msg=process.stdout[-2000:] + process.stderr,
        )
        tm.that(process.stdout, lacks="/.local/bin/mise")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "version", ["../../escape", "a/b", ".."]
    )
    def test_bootstrap_binary_rejects_path_traversal(version: str) -> None:
        """A version that would leave the data dir is rejected before rendering."""
        toolchain = config.Infra.codegen.toolchain.model_copy(
            update={"mise_version": version},
        )
        with FlextInfraTestRunner.nodes.raises(ValueError, match="must not traverse"):
            _ = toolchain.mise_bootstrap_binary

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("signal", "token"),
        [
            ({"GITHUB_ACTIONS": "true"}, "value"),
            ({"PREK_HOOK_STAGE": "pre-commit"}, "pre_commit_value"),
            ({"PREK_HOOK_STAGE": "pre-push"}, "local_value"),
        ],
    )
    def test_bare_verb_detects_its_context_natively(
        tmp_path: Path,
        signal: dict[str, str],
        token: str,
    ) -> None:
        """A bare verb derives its CI context from native signals (ADR-037)."""
        project = tmp_path / "project"
        TestsFlextInfraToolchainMake._render_project(project)
        ci = config.Infra.codegen.make.ci
        process = tm.ok(
            u.Cli.run(
                [c.Infra.MAKE, "-pn", "help"],
                m.Cli.RunRequest(
                    check=False,
                    cwd=project,
                    env={
                        ci.variable: "caller-value",
                        "GITHUB_ACTIONS": "",
                        "PREK_HOOK_STAGE": "",
                        "CHECK_PHASE": "complete",
                        **signal,
                    },
                    remove_env_keys=c.Tests.MAKE_ISOLATION_ENV_KEYS,
                ),
            )
        )

        tm.that(
            u.Cli.process_succeeded(process.outcome),
            eq=True,
            msg=process.stdout + process.stderr,
        )
        tm.that(process.stdout, has=f"{ci.variable} := {getattr(ci, token)}\n")
        # An inherited phase never selects the complete check in these contexts.
        tm.that(process.stdout, has="CHECK_PHASE := primary\n")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_unrelated_hook_stage_keeps_caller_context(tmp_path: Path) -> None:
        """A hook stage that selects no CI token leaves the caller's phase alone."""
        project = tmp_path / "project"
        TestsFlextInfraToolchainMake._render_project(project)
        ci = config.Infra.codegen.make.ci
        process = tm.ok(
            u.Cli.run(
                [c.Infra.MAKE, "-pn", "help"],
                m.Cli.RunRequest(
                    check=False,
                    cwd=project,
                    env={
                        ci.variable: "caller-value",
                        "GITHUB_ACTIONS": "",
                        "PREK_HOOK_STAGE": "commit-msg",
                        "CHECK_PHASE": "complete",
                    },
                    remove_env_keys=c.Tests.MAKE_ISOLATION_ENV_KEYS,
                ),
            )
        )

        tm.that(
            u.Cli.process_succeeded(process.outcome),
            eq=True,
            msg=process.stdout + process.stderr,
        )
        tm.that(process.stdout, has=f"{ci.variable} = caller-value\n")
        tm.that(process.stdout, has="CHECK_PHASE = complete\n")
        tm.that(process.stdout, lacks=f"{ci.variable} := ")
        tm.that(process.stdout, lacks="CHECK_PHASE := primary\n")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_setup_never_precompiles_bytecode(tmp_path: Path) -> None:
        """Setup leaves bytecode to first import on every runner and job."""
        project = tmp_path / "project"
        TestsFlextInfraToolchainMake._render_project(project)
        for runner, workflow, job in (
            ("github-hosted", "docs", "docs-quality"),
            ("github-hosted", "release", "publish"),
            ("self-hosted", "ci", "ci"),
        ):
            output = tm.ok(
                u.Cli.run(
                    [c.Infra.MAKE, "-pn", "help"],
                    m.Cli.RunRequest(
                        cwd=project,
                        env={
                            "GITHUB_ACTIONS": "true",
                            "RUNNER_ENVIRONMENT": runner,
                            "GITHUB_JOB": job,
                            "GITHUB_REPOSITORY": "example/project",
                            "GITHUB_WORKFLOW_REF": (
                                f"example/project/.github/workflows/{workflow}.yml@refs/heads/dev"
                            ),
                        },
                        remove_env_keys=c.Tests.MAKE_ISOLATION_ENV_KEYS,
                    ),
                )
            )
            args = next(
                line.split()
                for line in output.stdout.splitlines()
                if line.startswith("SETUP_SYNC_ARGS := ")
            )
            tm.that(args, lacks="--compile-bytecode")
            tm.that(args, has=["--all-groups", "--all-extras", "--no-editable"])

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("workflow", "admitted"), [("infra-maintenance", True), ("ci", False)]
    )
    def test_ci_relocks_for_the_isolated_maintenance_workflow(
        tmp_path: Path, workflow: str, *, admitted: bool
    ) -> None:
        """Only the comment workflow of flext-infra may upgrade in CI."""
        project = tmp_path / "project"
        workspace = u.Tests.standalone_workspace(project, "flext-infra")
        u.Tests.copy_tracked_mise_seeds(project)
        (project / c.Infra.MAKEFILE_FILENAME).write_text(
            u.Tests.conform_makefile_text(project, workspace),
            encoding=c.DEFAULT_ENCODING,
        )
        process = tm.ok(
            u.Cli.run(
                [c.Infra.MAKE, "_upg_release_supported"],
                m.Cli.RunRequest(
                    check=False,
                    cwd=project,
                    env={
                        "GITHUB_ACTIONS": "true",
                        "GITHUB_EVENT_NAME": "issue_comment",
                        "GITHUB_JOB": "infra-maintenance",
                        "GITHUB_REF": "refs/heads/dev",
                        "GITHUB_REPOSITORY": "example/project",
                        "GITHUB_WORKFLOW_REF": (
                            f"example/project/.github/workflows/{workflow}.yml@refs/heads/dev"
                        ),
                    },
                    remove_env_keys=c.Tests.MAKE_ISOLATION_ENV_KEYS,
                ),
            )
        )
        evidence = process.stdout + process.stderr
        tm.that(u.Cli.process_succeeded(process.outcome), eq=admitted, msg=evidence)
        if not admitted:
            tm.that(evidence, has="forbidden in CI")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("workflow", "job", "release_lock", "admitted"),
        [
            ("release", "version", "1", True),
            ("release", "version", "", False),
            ("release", "publish", "1", False),
            ("ci", "version", "1", False),
        ],
    )
    def test_ci_relocks_only_for_the_release_version_job(
        rendered_project: Path,
        workflow: str,
        job: str,
        release_lock: str,
        *,
        admitted: bool,
    ) -> None:
        """CI refuses every upgrade except the relock of the stamping job."""
        process = tm.ok(
            u.Cli.run(
                [
                    c.Infra.MAKE,
                    "_upg_release_supported",
                    f"UPG_RELEASE_LOCK={release_lock}",
                ],
                m.Cli.RunRequest(
                    check=False,
                    cwd=rendered_project,
                    env={
                        "GITHUB_ACTIONS": "true",
                        "GITHUB_EVENT_NAME": "push",
                        "GITHUB_JOB": job,
                        "GITHUB_REF": "refs/heads/dev",
                        "GITHUB_REPOSITORY": "example/project",
                        "GITHUB_WORKFLOW_REF": (
                            f"example/project/.github/workflows/{workflow}.yml@refs/heads/dev"
                        ),
                    },
                    remove_env_keys=c.Tests.MAKE_ISOLATION_ENV_KEYS,
                ),
            )
        )

        evidence = process.stdout + process.stderr
        tm.that(u.Cli.process_succeeded(process.outcome), eq=admitted, msg=evidence)
        if not admitted:
            tm.that(evidence, has="forbidden in CI")
