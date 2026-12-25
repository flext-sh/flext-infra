"""Soundness contracts for the rendered Makefile bootstrap recipes.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
import shutil
import sys
from collections.abc import Mapping
from pathlib import Path
from shlex import quote

from tests import (
    FlextInfraTestRunner,
    FlextInfraWorkspaceDetector,
    c,
    config,
    m,
    p,
    tm,
    u,
)
from tests.unit.codegen import test_mise_pin_bootstrap

pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraMakefileBootstrapSoundness:
    """Public Make preserves physical ownership and native tool configuration."""

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("profile", list(c.Infra.MakeProfile))
    def test_make_trusts_exactly_the_checkout_mise_config(
        tmp_path: Path,
        profile: c.Infra.MakeProfile,
    ) -> None:
        """Make-run Mise trusts only the checkout's own .mise.toml, never a tree.

        Premise (flext-s2ugf.2.5): Make reads the config by setting instead of
        running ``mise trust`` through the PATH Mise, so the evaluated variable
        Make exports must name each config file itself.
        """
        root, _ = u.Tests.render_make_environment(tmp_path, profile)
        inputs = tm.ok(u.Infra.load_codegen_inputs(root))
        (root / c.Infra.CUSTOM_MAKE_FILENAME).write_text(
            "$(info mise-trusted=$(MISE_TRUSTED_CONFIG_PATHS))\n",
            encoding=c.DEFAULT_ENCODING,
        )
        process = tm.ok(
            u.Tests.run_isolated_make(
                ["help"],
                cwd=root,
                env={
                    inputs.spec.make.ci.variable: inputs.spec.make.ci.local_value,
                },
            )
        )
        tm.that(
            u.Cli.process_succeeded(process.outcome),
            eq=True,
            msg=process.stdout + process.stderr,
        )
        trusted = next(
            line.removeprefix("mise-trusted=")
            for line in process.stdout.splitlines()
            if line.startswith("mise-trusted=")
        )
        entries = [Path(entry) for entry in trusted.split(os.pathsep)]
        tm.that(
            all(entry.name == c.Infra.MISE_TOML_FILENAME for entry in entries),
            eq=True,
            msg=trusted,
        )
        tm.that(
            any(entry.parent.resolve() == root.resolve() for entry in entries),
            eq=True,
            msg=trusted,
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("profile", list(c.Infra.MakeProfile))
    def test_install_recipe_survives_template_conditionals(
        tmp_path: Path,
        profile: c.Infra.MakeProfile,
    ) -> None:
        """Public help parses both branches without truncating provisioning."""
        root, _ = u.Tests.render_make_environment(tmp_path, profile)
        inputs = tm.ok(u.Infra.load_codegen_inputs(root))
        spec = tm.ok(FlextInfraWorkspaceDetector.load_workspace_spec(root))
        rendered = u.Tests.conform_makefile_text(root, spec)
        tm.ok(u.Cli.atomic_write_text_file(root / c.Infra.MAKEFILE_FILENAME, rendered))
        (root / c.Infra.CUSTOM_MAKE_FILENAME).write_text(
            "$(info install-runtime-recipe=$(value INSTALL_RUNTIME_RECIPE))\n",
            encoding=c.DEFAULT_ENCODING,
        )
        process = tm.ok(
            u.Tests.run_isolated_make(
                ["help", "OPTIONS=Y"],
                cwd=root,
                env={
                    inputs.spec.make.ci.variable: inputs.spec.make.ci.local_value,
                },
            )
        )
        tm.that(
            u.Cli.process_succeeded(process.outcome),
            eq=True,
            msg=process.stdout + process.stderr,
        )
        recipe = next(
            line
            for line in process.stdout.splitlines()
            if line.startswith("install-runtime-recipe=")
        )
        sync = '$(UV) sync --frozen --project "$(RUNTIME_ROOT)"'
        tm.that(recipe, has=sync)
        tm.that(recipe, has="--no-python-downloads $(SETUP_SYNC_ARGS)")
        tm.that(recipe, lacks="$(UV) lock")
        tm.that(recipe, lacks="--locked")
        resolver = "$(RESOLVE_DESIRED_PYTHON)"
        tm.that(recipe, has=resolver)
        tm.that(recipe, has='--python "$$desired_python"')
        tm.ok(recipe.index(resolver) < recipe.index(sync))
        for verb in ("fmt", "fix"):
            body = rendered.split(
                f"_builtin_{verb}_all: _builtin_require_environment\n", 1
            )[1].split("\n\n", 1)[0]
            tm.that(body, lacks="--gates")
            tm.that(body, has=f"--gate-set {verb} --scope")
            tm.that(body, has="--apply")
        check_body = rendered.split(
            "_builtin_check_all: _builtin_require_environment\n", 1
        )[1].split("\n\n", 1)[0]
        tm.that(
            check_body,
            has=f"{c.Infra.CLI_GROUP_WORKSPACE} {c.Infra.VERB_CHECK} --repository-root",
        )
        tm.that(check_body, has="--phase")
        tm.that(check_body, lacks="--apply")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_upg_runs_flext_infra_from_the_runtime_environment(
        tmp_path: Path,
    ) -> None:
        """Every upg flext_infra step uses the runtime interpreter; no side venv."""
        root, _ = u.Tests.render_make_environment(
            tmp_path / "upg-runtime", c.Infra.MakeProfile.STANDALONE, makefile_only=True
        )
        rendered = (root / "Makefile").read_text(encoding=c.DEFAULT_ENCODING)
        lifecycle = rendered.split("_upg_lifecycle:", 1)[1].split("\n\n", 1)[0]
        tm.that(
            rendered,
            has="override FLEXT_INFRA_PYTHON := $(RUNTIME_PYTHON)",
        )
        tm.that(
            rendered,
            has=(
                "override RUNTIME_VENV := "
                f"$(RUNTIME_ROOT)/{c.Infra.ENVIRONMENT_DIRECTORY}"
            ),
        )
        for verb in ("cooldown-admission", "upg-bounds", "verify-pin-convergence"):
            tm.that(lifecycle, has=f"$(PROJECT_FLEXT_INFRA) deps {verb}")
        tm.that(lifecycle, has="$(UV) lock --upgrade ")
        tm.ok(
            lifecycle.index("$(UV) export --frozen")
            < lifecycle.index("$(PROJECT_FLEXT_INFRA) deps cooldown-admission")
        )
        tm.that(rendered.lower(), lacks="executor")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("profile", list(c.Infra.MakeProfile))
    def test_every_native_sync_clears_the_caller_environment(
        tmp_path: Path,
        profile: c.Infra.MakeProfile,
    ) -> None:
        """Every native ``uv sync`` runs without the configured caller variables.

        The Makefile exports ``VIRTUAL_ENV`` for its own commands; a staged
        sync that inherits it makes uv warn that the live environment does
        not match the stage it targets (flext-ptnlu). The unset list is the
        configured ``make.native_environment_unset``, never a copy. The sync
        reaches it through the one ``NATIVE_ENV_UNSET`` prefix every native
        child shares, so the prefix definition is checked once.
        """
        root, _ = u.Tests.render_make_environment(tmp_path, profile, makefile_only=True)
        lines = (
            (root / c.Infra.MAKEFILE_FILENAME)
            .read_text(encoding=c.DEFAULT_ENCODING)
            .splitlines()
        )
        unset = "env" + "".join(
            f" -u {variable}"
            for variable in config.Infra.codegen.make.native_environment_unset
        )
        prefix = "override NATIVE_ENV_UNSET :="
        definitions = [line for line in lines if line.startswith(prefix)]
        tm.that(len(definitions), eq=1)
        tm.that(definitions[0].removeprefix(prefix).strip(), eq=unset)
        syncs = [line for line in lines if "$(UV) sync" in line]
        tm.that(len(syncs), eq=1)
        tm.that(
            syncs[0].split("$(UV) sync", 1)[0],
            has="$(NATIVE_ENV_UNSET)",
            msg=syncs[0],
        )

    @staticmethod
    def _reader_workspace_checkout(
        tmp_path: Path,
        *,
        associated: bool,
    ) -> tuple[Path, Path, Path, Path]:
        """Render a workspace root with one member copied from a standalone seed.

        Args:
            tmp_path: Test-scoped scratch root.
            associated: Whether the member joins the workspace instead of
                being excluded from it.

        Returns:
            The workspace root, the member checkout, the elected runtime
            owner, and the member environment directory.

        """
        root, _ = u.Tests.render_make_environment(
            tmp_path / "container",
            c.Infra.MakeProfile.WORKSPACE,
            bootstrap=True,
            shape=u.Tests.MakeEnvironmentShape(project_name="reader-owner"),
        )
        seed, _ = u.Tests.render_make_environment(
            tmp_path / "seed",
            c.Infra.MakeProfile.STANDALONE,
            bootstrap=True,
            shape=u.Tests.MakeEnvironmentShape(project_name="reader-member"),
        )
        member = root / "packages" / seed.name
        shutil.copytree(
            seed,
            member,
            symlinks=True,
            ignore=shutil.ignore_patterns(
                c.GIT_DIR_NAME, c.Infra.ENVIRONMENT_DIRECTORY
            ),
        )
        u.Tests.initialize_git_repo(member)
        relative = member.relative_to(root).as_posix()
        if associated:
            u.Tests.commit_git_changes(member, "Seed bootstrap member")
            u.Tests.WorktreeFixture.attach_submodule(
                root, member, distribution=member.name, relative_path=relative
            )
            tm.ok(u.Tests.git_run(root, "submodule", "absorbgitdirs", relative))
        document = u.Tests.toml_doc(
            (root / c.PYPROJECT_FILENAME).read_text(encoding=c.DEFAULT_ENCODING),
        )
        tool = u.Cli.toml_ensure_table(document, "tool")
        uv = u.Cli.toml_ensure_table(tool, "uv")
        uv["workspace"] = (
            {"members": [relative]}
            if associated
            else {"members": [], "exclude": [relative]}
        )
        tm.ok(
            u.Cli.atomic_write_text_file(
                root / c.PYPROJECT_FILENAME,
                u.Cli.toml_dumps(document),
            ),
        )
        elected = root if associated else member
        return root, member, elected, elected / c.Infra.ENVIRONMENT_DIRECTORY

    @FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def bootstrap_checkout(
        tmp_path: Path, *, associated: bool
    ) -> tuple[Path, Path, Path, Path, Path]:
        """Prepare the Git checkout and a native PATH without Mise.

        Returns:
            The root, member, elected owner, environment and tool directory.

        """
        checkout = TestsFlextInfraMakefileBootstrapSoundness._reader_workspace_checkout(
            tmp_path, associated=associated
        )
        isolation = tmp_path / "native-tools"
        (isolation / "home").mkdir(parents=True)
        system_tools = u.Tests.system_path_without_mise(isolation)
        optional_credential_provider = system_tools / "gh"
        if optional_credential_provider.is_symlink():
            optional_credential_provider.unlink()
        tm.that(shutil.which("gh", path=str(system_tools)), eq=None)
        return (*checkout, system_tools)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("verb", ["setup", "upg"])
    @FlextInfraTestRunner.nodes.mark.parametrize("associated", [False, True])
    def test_bootstrap_elects_git_owner_before_provisioning(
        bootstrap_checkout: tuple[Path, Path, Path, Path, Path],
        tmp_path: Path,
        verb: str,
    ) -> None:
        """The physical Git owner is elected before any tool or lock provisioning."""
        root, member, elected, environment, system_tools = bootstrap_checkout
        foreign = tmp_path / "foreign-environment"
        foreign.mkdir()
        environment.symlink_to(foreign, target_is_directory=True)
        (member / c.Infra.CUSTOM_MAKE_FILENAME).write_text(
            "$(info reader-elected-root=$(RUNTIME_ROOT))\n",
            encoding=c.DEFAULT_ENCODING,
        )
        isolation = tmp_path / "native-tools"
        native_env = (
            test_mise_pin_bootstrap.TestsFlextInfraMisePinBootstrap.environment(
                isolation
            )
        )
        for project in (root, member):
            tm.ok(
                u.Cli.run(
                    ["mise", "trust", str(project / c.Infra.MISE_TOML_FILENAME)],
                    m.Cli.RunRequest(env=native_env),
                ).map(lambda _: True),
            )
        lock_paths = tuple(
            project / relative
            for project in (root, member)
            for relative in (
                Path(c.Infra.MISE_LOCK_FILENAME),
                Path(c.Infra.UV_LOCK_FILENAME),
            )
        )
        locks = tuple(
            tm.ok(u.Cli.atomic_read_binary_file_state(path)) for path in lock_paths
        )
        process = tm.ok(
            u.Tests.run_isolated_make(
                ["-f", str(member / c.Infra.MAKEFILE_FILENAME), verb],
                cwd=root,
                env={
                    **native_env,
                    "PATH": str(system_tools),
                    c.Infra.ENV_VAR_GITHUB_ACTIONS: "",
                    config.Infra.codegen.make.ci.variable: (
                        config.Infra.codegen.make.ci.local_value
                    ),
                },
            ),
        )

        tm.that(
            process.outcome.raw_return_code,
            eq=2,
            msg=process.stdout + process.stderr,
        )
        tm.that(
            process.stdout,
            has=f"reader-elected-root={elected.resolve()}\n",
            msg=process.stdout + process.stderr,
        )
        tm.that(
            process.stderr,
            has=f"physical, not a symlink: {environment}",
            msg=process.stdout + process.stderr,
        )
        tm.that(
            tuple(
                tm.ok(u.Cli.atomic_read_binary_file_state(path)) for path in lock_paths
            ),
            eq=locks,
        )
        tm.ok(environment.is_symlink())
        tm.that(tuple(foreign.iterdir()), eq=())
        tool_home = Path(native_env["MISE_INSTALLS_DIR"])
        tm.fail((tool_home / c.Infra.UV).exists())

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "entry",
        ["spaced", "symlink", "outside-spaced", "outside-symlink"],
    )
    @staticmethod
    def test_public_make_paths_keep_the_physical_runtime_owner(
        tmp_path: Path,
        entry: str,
    ) -> None:
        """Spaces, symlinks and external callers retain the selected file's owner."""
        parent = (
            tmp_path / "checkout with spaces"
            if "spaced" in entry
            else tmp_path / "physical-checkout"
        )
        project, _ = u.Tests.render_make_environment(
            parent,
            c.Infra.MakeProfile.STANDALONE,
            bootstrap=True,
            shape=u.Tests.MakeEnvironmentShape(project_name="physical-runtime-owner"),
        )
        (project / c.Infra.CUSTOM_MAKE_FILENAME).write_text(
            "$(info physical-runtime-root=$(RUNTIME_ROOT))\n"
            "$(info physical-runtime-environment=$(RUNTIME_VENV))\n",
            encoding=c.DEFAULT_ENCODING,
        )
        invoked = project
        if "symlink" in entry:
            invoked = tmp_path / "invocation-link"
            invoked.symlink_to(project, target_is_directory=True)
        caller = invoked
        arguments = ["help"]
        if entry.startswith("outside-"):
            caller = tmp_path / "outside-caller"
            caller.mkdir()
            arguments = ["-f", str(invoked / c.Infra.MAKEFILE_FILENAME), "help"]
        ci = config.Infra.codegen.make.ci
        context_env = {
            c.Infra.ENV_VAR_GITHUB_ACTIONS: "",
            ci.variable: ci.local_value,
        }
        observed = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-I",
                    "-c",
                    (
                        "from pathlib import Path; import sys; "
                        "from flext_infra.workspace import "
                        "FlextInfraWorkspaceDetector; "
                        "context=FlextInfraWorkspaceDetector.resolution_context("
                        "Path(sys.argv[1])).unwrap(); print(context.model_dump_json())"
                    ),
                    str(invoked),
                ),
                m.Cli.RunRequest(
                    check=False,
                    cwd=caller,
                    env=context_env,
                    remove_env_keys=c.Tests.MAKE_ISOLATION_ENV_KEYS,
                ),
            ),
        )
        process = tm.ok(
            u.Tests.run_isolated_make(arguments, cwd=caller, env=context_env),
        )
        tm.that(
            u.Cli.process_succeeded(observed.outcome),
            eq=True,
            msg=observed.stdout + observed.stderr,
        )
        context = m.Infra.WorkspaceRuntimeContext.model_validate_json(observed.stdout)
        physical = project.resolve()
        environment = physical / c.Infra.ENVIRONMENT_DIRECTORY
        resolution = physical
        u.Cli.emit_raw(
            f"path context entry={entry} submitted={invoked} "
            f"caller={caller} runtime={context.runtime_root}\n",
        )
        tm.that(context.project_root, eq=physical)
        tm.that(context.runtime_root, eq=physical)
        tm.that(context.environment_path, eq=environment)
        tm.that(context.resolution_root, eq=resolution)
        tm.that(
            u.Cli.process_succeeded(process.outcome),
            eq=True,
            msg=process.stdout + process.stderr,
        )
        tm.that(process.stdout, has=f"physical-runtime-root={physical}\n")
        tm.that(
            process.stdout,
            has=f"physical-runtime-environment={environment}\n",
        )
        tm.fail(environment.exists())
        tm.fail((caller / c.Infra.ENVIRONMENT_DIRECTORY).exists())
        tm.fail((caller / c.Infra.UV_LOCK_FILENAME).exists())

    @staticmethod
    def _provisioned_native_venv(
        binary: Path,
        environment: Path,
        native_options: p.Cli.ProcessOptions,
    ) -> None:
        """Create a real native virtual environment with the managed binary.

        Args:
            binary: Managed mise binary used to create the environment.
            environment: Environment directory to provision.
            native_options: Isolation options for the native invocation.

        """
        created = tm.ok(
            u.Cli.run(
                [str(binary), "venv", "--python", sys.executable, str(environment)],
                m.Cli.RunRequest.model_validate({
                    **dict(
                        m.Cli.ProcessOptions.model_validate(
                            native_options, from_attributes=True
                        )
                    ),
                    "cwd": environment.parent,
                }),
            ),
        )
        tm.that(
            u.Cli.process_succeeded(created.outcome),
            eq=True,
            msg=created.stdout + created.stderr,
        )

    @staticmethod
    def _runtime_context_probe(
        project: Path,
        env: Mapping[str, str],
        *,
        cwd: Path,
    ) -> p.Infra.WorkspaceRuntimeContext:
        """Probe the native runtime context of one submitted project path.

        Args:
            project: Checkout whose resolution context is observed.
            env: Environment variables applied to the native invocation.
            cwd: Working directory of the native invocation.

        Returns:
            The validated runtime context reported by the detector.

        """
        observed = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-I",
                    "-c",
                    (
                        "from pathlib import Path; import sys; "
                        "from flext_infra.workspace import "
                        "FlextInfraWorkspaceDetector; "
                        "context=FlextInfraWorkspaceDetector.resolution_context("
                        "Path(sys.argv[1])).unwrap(); print(context.model_dump_json())"
                    ),
                    str(project),
                ),
                m.Cli.RunRequest(
                    check=False,
                    cwd=cwd,
                    env=env,
                    remove_env_keys=c.Tests.MAKE_ISOLATION_ENV_KEYS,
                ),
            ),
        )
        tm.that(
            u.Cli.process_succeeded(observed.outcome),
            eq=True,
            msg=observed.stdout + observed.stderr,
        )
        return m.Infra.WorkspaceRuntimeContext.model_validate_json(observed.stdout)

    @FlextInfraTestRunner.nodes.fixture
    def hosted_runtime_checkout(
        self, tmp_path: Path, *, excluded: bool
    ) -> tuple[Path, Path]:
        """Prepare a real workspace and member for hosted and local election.

        Returns:
            The provisioned workspace root and the member checkout.

        """
        root, _ = u.Tests.render_make_environment(
            tmp_path / "hosted-container",
            c.Infra.MakeProfile.WORKSPACE,
            bootstrap=True,
            shape=u.Tests.MakeEnvironmentShape(project_name="hosted-owner-root"),
        )
        member, _ = u.Tests.render_make_environment(
            tmp_path / "hosted-member-seed",
            c.Infra.MakeProfile.STANDALONE,
            bootstrap=True,
            shape=u.Tests.MakeEnvironmentShape(project_name="hosted-owner-member"),
        )
        member = member.rename(root / member.name)
        u.Tests.WorktreeFixture.attach_submodule(
            root,
            member,
            distribution=member.name,
            relative_path=member.relative_to(root).as_posix(),
        )
        u.Tests.git_run(root, "submodule", "absorbgitdirs")
        if excluded:
            document = u.Tests.toml_doc(
                (root / c.PYPROJECT_FILENAME).read_text(encoding=c.DEFAULT_ENCODING),
            )
            u.Cli.toml_ensure_table(u.Cli.toml_ensure_table(document, "tool"), "uv")[
                "workspace"
            ] = {
                "members": [],
                "exclude": [member.relative_to(root).as_posix()],
            }
            tm.ok(
                u.Cli.atomic_write_text_file(
                    root / c.PYPROJECT_FILENAME,
                    u.Cli.toml_dumps(document),
                ),
            )
        environment = root / c.Infra.ENVIRONMENT_DIRECTORY
        self._provisioned_native_venv(
            tm.ok(u.Infra.managed_mise_binary(c.Infra.UV, root)),
            environment,
            m.Cli.ProcessOptions(remove_env_keys=c.Tests.MAKE_ISOLATION_ENV_KEYS),
        )
        tm.fail(environment.is_symlink())
        tm.ok((environment / "pyvenv.cfg").is_file())
        return root, member

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("invocation", ["root", "member"])
    @FlextInfraTestRunner.nodes.mark.parametrize("excluded", [False, True])
    @FlextInfraTestRunner.nodes.mark.parametrize("hosted", [False, True])
    def test_hosted_runtime_is_independent_of_local_ci_partition(
        self,
        hosted_runtime_checkout: tuple[Path, Path],
        invocation: str,
        *,
        hosted: bool,
    ) -> None:
        """Make and the runtime API distinguish hosted isolation from local CI."""
        root, member = hosted_runtime_checkout
        member_environment = member / c.Infra.ENVIRONMENT_DIRECTORY
        tm.fail(member_environment.exists())
        project = root if invocation == "root" else member
        (project / c.Infra.CUSTOM_MAKE_FILENAME).write_text(
            "$(info elected-root=$(RUNTIME_ROOT))\n"
            "$(info elected-environment=$(RUNTIME_VENV))\n",
            encoding=c.DEFAULT_ENCODING,
        )
        ci = config.Infra.codegen.make.ci
        context_env = {
            ci.variable: ci.value,
            c.Infra.ENV_VAR_GITHUB_ACTIONS: (
                c.ParserBooleanToken.TRUE.value if hosted else ""
            ),
        }
        elected = root
        resolution = elected
        process = tm.ok(
            u.Tests.run_isolated_make(["help"], cwd=project, env=context_env),
        )
        context = self._runtime_context_probe(project, context_env, cwd=project)
        u.Cli.emit_raw(
            f"native context runtime={context.runtime_root} "
            f"environment={context.environment_path} "
            f"resolution={context.resolution_root} hosted={context.standalone}\n",
        )
        tm.that(
            u.Cli.process_succeeded(process.outcome),
            eq=True,
            msg=process.stdout + process.stderr,
        )
        tm.that(process.stdout, has=f"elected-root={elected.resolve()}\n")
        tm.that(
            process.stdout,
            has=f"elected-environment={elected / c.Infra.ENVIRONMENT_DIRECTORY}\n",
        )
        tm.that(context.project_root, eq=project.resolve())
        tm.that(context.runtime_root, eq=elected.resolve())
        tm.that(
            context.environment_path,
            eq=elected / c.Infra.ENVIRONMENT_DIRECTORY,
        )
        tm.that(context.resolution_root, eq=resolution)
        tm.that(context.standalone, eq=hosted)
        tm.fail(member_environment.exists())

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_python_project_without_python_ancestor_owns_its_runtime(
        tmp_path: Path,
    ) -> None:
        """A Git-only container supplies no Python composition or tool manifest."""
        container = tmp_path / "git-only-container"
        container.mkdir()
        u.Tests.initialize_git_repo(
            container,
            origin_url=u.Tests.repository_ref(container.name).url,
        )
        seed, _ = u.Tests.render_make_environment(
            tmp_path / "independent-seed",
            c.Infra.MakeProfile.STANDALONE,
            bootstrap=True,
            shape=u.Tests.MakeEnvironmentShape(project_name="independent-python"),
        )
        project = container / "packages" / seed.name
        shutil.copytree(
            seed,
            project,
            symlinks=True,
            ignore=shutil.ignore_patterns(
                c.GIT_DIR_NAME, c.Infra.ENVIRONMENT_DIRECTORY
            ),
        )
        binary = tm.ok(u.Infra.managed_mise_binary(c.Infra.UV, seed))
        native_options = m.Cli.ProcessOptions(
            remove_env_keys=c.Tests.MAKE_ISOLATION_ENV_KEYS,
        )
        owner = Path(
            tm.ok(
                u.Cli.run(
                    [str(binary), "workspace", "dir", "--project", str(project)],
                    m.Cli.RunRequest.model_validate({
                        **dict(native_options),
                        "cwd": project,
                    }),
                ).map(lambda output: output.stdout.strip()),
            ).strip(),
        ).resolve()
        tm.that(owner, eq=project.resolve())
        environment = project / c.Infra.ENVIRONMENT_DIRECTORY
        provisioned = tm.ok(
            u.Cli.run(
                [str(binary), "venv", "--python", sys.executable, str(environment)],
                m.Cli.RunRequest.model_validate({
                    **dict(native_options),
                    "cwd": project,
                }),
            ),
        )
        tm.that(
            u.Cli.process_succeeded(provisioned.outcome),
            eq=True,
            msg=provisioned.stdout + provisioned.stderr,
        )
        tm.fail(environment.is_symlink())
        tm.ok((environment / "pyvenv.cfg").is_file())
        (project / c.Infra.CUSTOM_MAKE_FILENAME).write_text(
            ".PHONY: post-help\npost-help:\n"
            "\t@printf 'independent-root=%s\\n' '$(RUNTIME_ROOT)'\n"
            "\t@printf 'independent-environment=%s\\n' '$(RUNTIME_VENV)'\n",
            encoding=c.DEFAULT_ENCODING,
        )
        process = tm.ok(u.Tests.run_isolated_make(["help"], cwd=project))
        tm.that(
            u.Cli.process_succeeded(process.outcome),
            eq=True,
            msg=process.stdout + process.stderr,
        )
        tm.that(process.stdout, has=f"independent-root={project.resolve()}\n")
        tm.that(
            process.stdout,
            has=f"independent-environment={environment.resolve()}\n",
        )
        context = tm.ok(FlextInfraWorkspaceDetector.resolution_context(project))
        tm.that(context.runtime_root, eq=project.resolve())
        tm.that(context.environment_path, eq=environment.resolve())
        for path in (
            container / c.PYPROJECT_FILENAME,
            container / c.Infra.MISE_TOML_FILENAME,
            container / c.Infra.MISE_LOCK_FILENAME,
            container / c.Infra.ENVIRONMENT_DIRECTORY,
        ):
            tm.fail(path.exists())

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_dangling_git_marker_rejects_ancestor_discovery(
        tmp_path: Path,
    ) -> None:
        """A malformed declared Git boundary cannot become an absent boundary."""
        outer, _ = u.Tests.render_make_environment(
            tmp_path / "outer",
            c.Infra.MakeProfile.WORKSPACE,
            bootstrap=True,
            shape=u.Tests.MakeEnvironmentShape(project_name="outer-python-root"),
        )
        boundary = outer / "broken-python-boundary"
        u.Tests.write_native_resolution_project(boundary, boundary.name)
        seed, _ = u.Tests.render_make_environment(
            tmp_path / "nested-seed",
            c.Infra.MakeProfile.STANDALONE,
            bootstrap=True,
            shape=u.Tests.MakeEnvironmentShape(project_name="nested-python-root"),
        )
        project = boundary / seed.name
        shutil.copytree(
            seed,
            project,
            symlinks=True,
            ignore=shutil.ignore_patterns(
                c.GIT_DIR_NAME, c.Infra.ENVIRONMENT_DIRECTORY
            ),
        )
        u.Tests.initialize_git_repo(
            project,
            origin_url=u.Tests.repository_ref(project.name).url,
        )
        (project / c.Infra.CUSTOM_MAKE_FILENAME).write_text(
            ".PHONY: post-help\npost-help:\n\t@printf '%s\\n' 'nested-help-executed'\n",
            encoding=c.DEFAULT_ENCODING,
        )
        baseline = tm.ok(u.Tests.run_isolated_make(["help"], cwd=project))
        tm.that(
            u.Cli.process_succeeded(baseline.outcome),
            eq=True,
            msg=baseline.stdout + baseline.stderr,
        )
        tm.that(baseline.stdout, has="nested-help-executed")
        marker = boundary / c.Infra.GIT_DIR
        marker.symlink_to(tmp_path / "missing-git-directory", target_is_directory=True)
        native_error = tm.ok(
            u.Cli.run(
                [
                    c.Infra.GIT,
                    "-C",
                    str(boundary),
                    "rev-parse",
                    "--resolve-git-dir",
                    str(marker),
                ],
                m.Cli.RunRequest(
                    check=False,
                    cwd=boundary,
                    remove_env_keys=c.Tests.MAKE_ISOLATION_ENV_KEYS,
                ),
            ),
        )
        tm.ok(native_error.outcome.raw_return_code != 0)
        tm.ok(bool(native_error.stderr.strip()))
        process = tm.ok(u.Tests.run_isolated_make(["help"], cwd=project))
        tm.ok(process.outcome.raw_return_code != 0)
        tm.that(process.stderr, has=native_error.stderr.strip())
        tm.that(process.stdout, lacks="nested-help-executed")
        context = FlextInfraWorkspaceDetector.resolution_context(project)
        tm.ok(context.failure)
        tm.ok(marker.is_symlink())
        tm.fail(marker.exists())
        tm.fail((project / c.Infra.ENVIRONMENT_DIRECTORY).exists())

    @FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def native_owner_checkout(
        tmp_path: Path,
        *,
        associated_clone: bool,
    ) -> tuple[Path, Path]:
        """Copy a standalone seed member into a fresh workspace root.

        A member with its own Git repository joins the root's Git scope as a
        submodule: the native owner election refuses a UV owner outside that
        scope (docs/guides/execution-context.md, Member Lock Composition).

        Args:
            tmp_path: Test-scoped scratch root.
            associated_clone: Whether the member is its own attached clone.

        Returns:
            The workspace root and the member checkout.

        """
        root, _ = u.Tests.render_make_environment(
            tmp_path / "container",
            c.Infra.MakeProfile.WORKSPACE,
            bootstrap=True,
            shape=u.Tests.MakeEnvironmentShape(project_name="native-owner-root"),
        )
        seed, _ = u.Tests.render_make_environment(
            tmp_path / "member-seed",
            c.Infra.MakeProfile.STANDALONE,
            bootstrap=True,
            shape=u.Tests.MakeEnvironmentShape(project_name="native-owner-member"),
        )
        member = root / "packages" / seed.name
        shutil.copytree(
            seed,
            member,
            symlinks=True,
            ignore=shutil.ignore_patterns(
                c.GIT_DIR_NAME, c.Infra.ENVIRONMENT_DIRECTORY
            ),
        )
        if associated_clone:
            relative = member.relative_to(root).as_posix()
            u.Tests.initialize_git_repo(
                member,
                origin_url=u.Tests.repository_ref(member.name).url,
            )
            u.Tests.commit_git_changes(member, "Seed native owner member")
            u.Tests.WorktreeFixture.attach_submodule(
                root, member, distribution=member.name, relative_path=relative
            )
            tm.ok(u.Tests.git_run(root, "submodule", "absorbgitdirs", relative))
        document = u.Tests.toml_doc(
            (root / c.PYPROJECT_FILENAME).read_text(encoding=c.DEFAULT_ENCODING),
        )
        tool = u.Cli.toml_ensure_table(document, "tool")
        uv = u.Cli.toml_ensure_table(tool, "uv")
        uv["workspace"] = {"members": [member.relative_to(root).as_posix()]}
        tm.ok(
            u.Cli.atomic_write_text_file(
                root / c.PYPROJECT_FILENAME,
                u.Cli.toml_dumps(document),
            ),
        )
        return root, member

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("associated_clone", [False, True])
    @staticmethod
    def test_help_observes_native_workspace_owner_without_member_environment(
        native_owner_checkout: tuple[Path, Path],
    ) -> None:
        """Make reports UV membership before a member environment exists.

        This proves owner election only. It does not qualify cold bootstrap,
        dependency provisioning or setup/upgrade delegation.
        """
        root, member = native_owner_checkout
        binary = tm.ok(u.Infra.managed_mise_binary(c.Infra.UV, root))
        native_options = m.Cli.ProcessOptions(
            remove_env_keys=c.Tests.MAKE_ISOLATION_ENV_KEYS,
        )
        owner = Path(
            tm.ok(
                u.Cli.run(
                    [str(binary), "workspace", "dir", "--project", str(member)],
                    m.Cli.RunRequest.model_validate({
                        **dict(native_options),
                        "cwd": member,
                    }),
                ).map(lambda output: output.stdout.strip()),
            ).strip(),
        ).resolve()
        tm.that(owner, eq=root.resolve())
        environment = root / c.Infra.ENVIRONMENT_DIRECTORY
        created = tm.ok(
            u.Cli.run(
                [
                    str(binary),
                    "venv",
                    "--python",
                    sys.executable,
                    str(environment),
                ],
                m.Cli.RunRequest.model_validate({
                    **dict(native_options),
                    "cwd": root,
                }),
            ),
        )
        tm.that(
            u.Cli.process_succeeded(created.outcome),
            eq=True,
            msg=created.stdout + created.stderr,
        )
        tm.fail(environment.is_symlink())
        tm.ok((environment / "pyvenv.cfg").is_file())
        member_environment = member / c.Infra.ENVIRONMENT_DIRECTORY
        tm.fail(member_environment.exists())
        (member / c.Infra.CUSTOM_MAKE_FILENAME).write_text(
            ".PHONY: post-help\npost-help:\n"
            "\t@printf 'native-runtime-root=%s\\n' '$(RUNTIME_ROOT)'\n"
            "\t@printf 'native-runtime-environment=%s\\n' '$(RUNTIME_VENV)'\n",
            encoding=c.DEFAULT_ENCODING,
        )
        parent_lock = root / c.Infra.MISE_LOCK_FILENAME
        member_lock = member / c.Infra.MISE_LOCK_FILENAME
        locks_before = (parent_lock.read_bytes(), member_lock.read_bytes())
        metadata_before = tuple(
            (project / c.PYPROJECT_FILENAME).read_bytes() for project in (root, member)
        )
        process = tm.ok(u.Tests.run_isolated_make(["help"], cwd=member))
        tm.that(
            u.Cli.process_succeeded(process.outcome),
            eq=True,
            msg=process.stdout + process.stderr,
        )
        tm.that(process.stdout, has=f"native-runtime-root={owner}\n")
        tm.that(
            process.stdout,
            has=f"native-runtime-environment={environment.resolve()}\n",
        )
        tm.fail(member_environment.exists())
        tm.that(
            (parent_lock.read_bytes(), member_lock.read_bytes()),
            eq=locks_before,
        )
        tm.that(
            tuple(
                (project / c.PYPROJECT_FILENAME).read_bytes()
                for project in (root, member)
            ),
            eq=metadata_before,
        )

    @FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def mise_scope_project(tmp_path: Path) -> Path:
        """Render the standalone checkout outside the item deadline.

        Returns:
            The rendered project checkout.

        """
        project, _ = u.Tests.render_make_environment(
            tmp_path / "project",
            c.Infra.MakeProfile.STANDALONE,
            bootstrap=True,
            shape=u.Tests.MakeEnvironmentShape(project_name="mise-project-scope"),
        )
        return project

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_public_make_preserves_native_project_mise_lock_scope(
        mise_scope_project: Path,
        tmp_path: Path,
    ) -> None:
        """The complete Make environment cannot reclassify project tools as global."""
        project = mise_scope_project
        home = tmp_path / "host-home"
        home.mkdir()
        xdg = tmp_path / "host-config"
        global_config = xdg / "mise" / "config.toml"
        global_config.parent.mkdir(parents=True)
        global_config.write_text(
            '[env]\nNATIVE_SCOPE_HOST_SENTINEL = "fixture-owned-global"\n',
            encoding=c.DEFAULT_ENCODING,
        )
        tm.fail((project / ".mise" / "config.toml").exists())
        config_report = tmp_path / "mise-config-files.json"
        lock_report = tmp_path / "mise-project-locks.json"
        (project / c.Infra.CUSTOM_MAKE_FILENAME).write_text(
            ".PHONY: post-help\npost-help:\n"
            '\t@mise -C "$(RUNTIME_ROOT)" config ls --json > '
            f"{quote(str(config_report))}\n"
            '\t@mise -C "$(RUNTIME_ROOT)" lock --sidecars --json > '
            f"{quote(str(lock_report))}\n",
            encoding=c.DEFAULT_ENCODING,
        )
        paths = (
            project / c.Infra.MISE_TOML_FILENAME,
            project / c.Infra.MISE_LOCK_FILENAME,
            project / c.PYPROJECT_FILENAME,
            global_config,
        )
        before = tuple(path.read_bytes() for path in paths)
        # The hooked help elects the runtime through the pinned release inside
        # Mise's data directory (flext-s2ugf.2.5), so only the configuration,
        # state and cache are isolated; installs stay the provisioned ones.
        mise_data = tm.ok(
            u.Infra.managed_mise_self(tm.not_none(u.Infra.project_root(Path(__file__))))
        ).parents[
            len(Path(config.Infra.codegen.toolchain.mise_bootstrap_binary).parts) - 1
        ]
        environment = {
            "HOME": str(home),
            "XDG_CONFIG_HOME": str(xdg),
            "XDG_DATA_HOME": str(tmp_path / "host-data"),
            "XDG_STATE_HOME": str(tmp_path / "host-state"),
            "XDG_CACHE_HOME": str(tmp_path / "host-cache"),
            "MISE_DATA_DIR": str(mise_data),
            "MISE_STATE_DIR": str(tmp_path / "host-state" / "mise"),
            "MISE_CACHE_DIR": str(tmp_path / "host-cache" / "mise"),
            "MISE_TRUSTED_CONFIG_PATHS": str(project),
            "GIT_CONFIG_GLOBAL": str(home / ".gitconfig"),
            "GIT_CONFIG_SYSTEM": os.devnull,
            "GIT_CONFIG_NOSYSTEM": c.ParserBooleanToken.ONE,
            "GIT_CONFIG_PARAMETERS": "",
            "GIT_CONFIG_COUNT": c.ParserBooleanToken.ZERO,
        }

        process = tm.ok(
            u.Tests.run_isolated_make(["help"], cwd=project, env=environment),
        )

        tm.that(
            u.Cli.process_succeeded(process.outcome),
            eq=True,
            msg=process.stdout + process.stderr,
        )
        native_paths: set[Path] = set()
        for row in u.Cli.json_as_sequence(
            tm.ok(
                u.Cli.json_loads(config_report.read_text(encoding=c.DEFAULT_ENCODING))
            ),
        ):
            path = u.Cli.json_as_mapping(row)["path"]
            tm.that(path, is_=str)
            if isinstance(path, str):
                native_paths.add(Path(path).resolve())
        tm.ok(project / c.Infra.MISE_TOML_FILENAME in native_paths)
        tm.fail(global_config in native_paths)
        project_locks: set[Path] = set()
        # Mise's official SidecarListing reports default project-scope lock targets
        # without resolving tools, installing packages or changing the lock.
        for row in u.Cli.json_as_sequence(
            tm.ok(u.Cli.json_loads(lock_report.read_text(encoding=c.DEFAULT_ENCODING))),
        ):
            path = u.Cli.json_as_mapping(row)["lockfile"]
            tm.that(path, is_=str)
            if isinstance(path, str):
                project_locks.add((project / path).resolve())
        tm.that(project_locks, eq={project / c.Infra.MISE_LOCK_FILENAME})
        tm.that(tuple(path.read_bytes() for path in paths), eq=before)

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "scenario", ["relative-link", "link-cycle"]
    )
    @staticmethod
    def test_public_make_authenticates_file_aliases_without_replacing_the_invoker(
        tmp_path: Path,
        scenario: str,
    ) -> None:
        """Native Make/file aliases resolve physically; a link cycle fails bounded."""
        project, _ = u.Tests.render_make_environment(
            tmp_path / "alias project",
            c.Infra.MakeProfile.STANDALONE,
            bootstrap=True,
            shape=u.Tests.MakeEnvironmentShape(project_name="make-file-alias"),
        )
        binary = Path(tm.not_none(shutil.which(c.Infra.MAKE))).resolve()
        directory = project / "bin"
        directory.mkdir()
        entry = directory / "make-entry"
        target = directory / "make-target"
        entry.symlink_to(target.name)
        target.symlink_to(
            entry.name if scenario == "link-cycle" else binary,
        )
        (project / c.Infra.CUSTOM_MAKE_FILENAME).write_text(
            "$(info physical-invoker=$(SELF_MAKE_EXECUTABLE))\n",
            encoding=c.DEFAULT_ENCODING,
        )
        arguments = ["help", f"MAKE_COMMAND={entry}"]
        if scenario == "relative-link":
            selected = project / "selected-Makefile"
            selected.symlink_to(c.Infra.MAKEFILE_FILENAME)
            arguments = [
                "-f",
                selected.name,
                "help",
                f"MAKE_COMMAND={entry.relative_to(project)}",
            ]
        process = tm.ok(
            u.Tests.run_isolated_make(arguments, cwd=project),
        )
        if scenario == "link-cycle":
            tm.that(process.outcome.raw_return_code, eq=2)
            tm.that(process.stderr, has="Cannot resolve physical GNU Make executable")
            tm.that(process.stdout, lacks="physical-invoker=")
        else:
            tm.that(
                u.Cli.process_succeeded(process.outcome),
                eq=True,
                msg=process.stdout + process.stderr,
            )
            tm.that(process.stdout, has=f"physical-invoker={binary}\n")
        tm.that(entry.readlink(), eq=Path(target.name))
        tm.that(
            target.readlink(),
            eq=Path(entry.name) if scenario == "link-cycle" else binary,
        )

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("verb", ["setup", "upg"])
    @FlextInfraTestRunner.nodes.mark.parametrize("profile", list(c.Infra.MakeProfile))
    @FlextInfraTestRunner.nodes.mark.parametrize("broken", [False, True])
    @staticmethod
    def test_borrowed_environment_blocks_bootstrap_before_effects(
        tmp_path: Path,
        verb: str,
        profile: c.Infra.MakeProfile,
        *,
        broken: bool,
    ) -> None:
        """Public provisioning rejects borrowed runtimes before bootstrap or hooks.

        The workspace case renders the root that supplies flext-infra: a
        member without a supplier is rejected earlier, by its own rule.
        """
        project, _ = u.Tests.render_make_environment(
            tmp_path,
            profile,
            shape=u.Tests.MakeEnvironmentShape(project_name=c.Infra.PKG_ROOT)
            if profile is c.Infra.MakeProfile.WORKSPACE
            else None,
        )
        environment = u.Infra.runtime_environment_dir(project)
        foreign = tmp_path / "foreign"
        if not broken:
            foreign.mkdir()
            (foreign / "owner.txt").write_bytes(b"foreign-owned bytes")
        environment.symlink_to(foreign, target_is_directory=True)
        (project / "custom.mk").write_text(
            "pre-setup pre-upg post-setup post-upg:\n\t@touch hook-effect\n",
            encoding=c.DEFAULT_ENCODING,
        )
        paths = set(project.rglob("*"))
        contents = {path: path.read_bytes() for path in paths if path.is_file()}
        process = tm.ok(u.Tests.run_isolated_make([verb], cwd=project))
        tm.that(process.outcome.raw_return_code, eq=2)
        tm.that(process.stderr, has=f"physical, not a symlink: {environment}")
        tm.that(process.stdout, lacks="github-auth")
        tm.that(set(project.rglob("*")), eq=paths)
        for path, content in contents.items():
            tm.that(path.read_bytes(), eq=content)
        tm.ok(environment.is_symlink())
        tm.that(foreign.exists(), eq=not broken)
        if not broken:
            tm.that(tuple(foreign.iterdir()), eq=(foreign / "owner.txt",))
            tm.that((foreign / "owner.txt").read_bytes(), eq=b"foreign-owned bytes")


class TestsFlextInfraToolchainProjection:
    """The preflight validates the published runtime, not a stale SSOT projection."""

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_declared_tool_missing_from_manifest_is_not_a_deadlock(
        tmp_path: Path,
    ) -> None:
        """A stale projection is skipped; the regenerating route owns the repair."""
        root, _ = u.Tests.render_make_environment(
            tmp_path / "stale-tool", c.Infra.MakeProfile.STANDALONE
        )
        manifest = root / c.Infra.MISE_TOML_FILENAME
        lines = manifest.read_text(encoding=c.DEFAULT_ENCODING).splitlines()
        manifest.write_text(
            "\n".join(line for line in lines if not line.startswith(("uv =", '"uv" =')))
            + "\n",
            encoding=c.DEFAULT_ENCODING,
        )
        resolved = tm.ok(u.Infra.resolve_declared_tools(root))
        names = {path.name for path in resolved}
        tm.that(
            "uv" in names, eq=False, msg="stale uv projection entered the preflight"
        )
