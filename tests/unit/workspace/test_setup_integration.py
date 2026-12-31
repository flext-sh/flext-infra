"""Exercise local setup integration through real Git, Mise, prek and direnv.

Copyright (c) 2026 Datacosmos. All rights reserved.
Author: Marlon Costa <marlon.costa@datacosmos.com.br>
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
import shlex
import shutil
import sys
import time
from io import StringIO
from pathlib import Path
from typing import TYPE_CHECKING

from tests import (
    FlextInfraCli,
    FlextInfraConfig,
    FlextInfraNativeSetup,
    FlextInfraTestRunner,
    c,
    config,
    m,
    p,
    tm,
    u,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraSetupIntegration:
    """Public workspace routes preserve local owners and native failures."""

    @staticmethod
    def _checkout(tmp_path: Path) -> Path:
        root, _ = u.Tests.render_make_environment(
            tmp_path, c.Infra.MakeProfile.STANDALONE, makefile_only=True
        )
        hooks = root / ".git" / "hooks"
        hooks.mkdir(parents=True, exist_ok=True)
        u.Tests.git_run(root, "config", "core.hooksPath", str(hooks))
        return root

    @staticmethod
    def _policy_env(
        *, remote: bool = False, mise_data: Path | None = None
    ) -> Mapping[str, str]:
        """Declare the CI policy and tool store of one setup process.

        Mise colours its diagnostics whenever a CI variable is present, even
        empty, so a native control run must share this environment.

        Returns:
            The child environment overrides.

        """
        policy = config.Infra.codegen.make.ci
        return {
            policy.variable: "",
            policy.remote_variable: policy.remote_value if remote else "",
            **({} if mise_data is None else {"MISE_DATA_DIR": str(mise_data)}),
        }

    @staticmethod
    def _run(
        root: Path,
        command: str,
        *,
        remote: bool = False,
        mise_data: Path | None = None,
        log_level: str | None = None,
    ) -> p.Cli.CommandOutput:
        return tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-m",
                    "flext_infra",
                    "workspace",
                    *(("--log-level", log_level) if log_level is not None else ()),
                    command,
                    "--repository-root",
                    str(root),
                ),
                m.Cli.RunRequest(
                    check=False,
                    cwd=Path(__file__).resolve().parents[3],
                    timeout=c.Infra.TIMEOUT_SHORT,
                    env=TestsFlextInfraSetupIntegration._policy_env(
                        remote=remote, mise_data=mise_data
                    ),
                    remove_env_keys=("PREK_HOOK_STAGE",),
                ),
            )
        )

    @staticmethod
    def _validator(root: Path) -> None:
        source = (
            Path(__file__).resolve().parents[3] / c.Infra.GIT_HOOK_VALIDATOR_RELPATH
        )
        target = root / c.Infra.GIT_HOOK_VALIDATOR_RELPATH
        target.parent.mkdir(parents=True, exist_ok=True)
        _ = shutil.copy2(source, target)
        target.chmod(c.Infra.SETUP_HOOK_MODE)

    @staticmethod
    def _configuration(
        root: Path, *, entry: str = "git rev-parse --show-toplevel"
    ) -> None:
        tm.ok(
            u.Cli.yaml_dump(
                root / c.Infra.PRE_COMMIT_CONFIG_FILENAME,
                {
                    "repos": [
                        {
                            "repo": "local",
                            "hooks": [
                                {
                                    "id": "checkout-identity",
                                    "name": "Checkout identity",
                                    "entry": entry,
                                    "language": "system",
                                    "always_run": True,
                                    "pass_filenames": False,
                                    "verbose": True,
                                    "stages": ["pre-commit", "pre-push"],
                                }
                            ],
                        }
                    ]
                },
            )
        )
        u.Tests.git_run(
            root,
            "add",
            c.Infra.PRE_COMMIT_CONFIG_FILENAME,
            c.Infra.GIT_HOOK_VALIDATOR_RELPATH,
        )

    @staticmethod
    def _managed(foreign: bytes = b"") -> bytes:
        return b"".join((
            c.Infra.SETUP_HOOK_SHEBANG,
            c.Infra.SETUP_HOOK_BEGIN,
            b": ",
            c.Infra.SETUP_HOOK_MARKER,
            b"\nprintf managed\n",
            c.Infra.SETUP_HOOK_END,
            b"\n",
            foreign,
        ))

    @staticmethod
    def _member(root: Path, name: str, *, managed: bool = True) -> Path:
        member = root / name
        member.mkdir()
        tm.ok(
            u.Cli.run(
                (c.Infra.GIT, "init", str(member)), m.Cli.RunRequest(cwd=root)
            ).map(lambda _: True)
        )
        section = f"submodule.{name}"
        u.Tests.git_run(
            root, "config", "--file", ".gitmodules", f"{section}.path", name
        )
        if not managed:
            u.Tests.git_run(
                root,
                "config",
                "--file",
                ".gitmodules",
                f"{section}.flext-managed",
                "false",
            )
        return member

    @FlextInfraTestRunner.nodes.mark.slow
    def test_native_prek_preserves_foreign_sections_and_stops_on_failure(
        self, tmp_path: Path
    ) -> None:
        """The effective hooks path runs the real validator before foreign owners."""
        root = self._checkout(tmp_path)
        self._validator(root)
        self._configuration(root)
        hooks = root / "custom hooks"
        hooks.mkdir()
        u.Tests.git_run(root, "config", "core.hooksPath", str(hooks))
        hook = hooks / "pre-commit"
        foreign = (
            b"printf 'foreign\\n' > foreign-hook-ran\n"
            b"printf '%s\\n' \"${MISE_GLOBAL_CONFIG_FILE-}\" > foreign-mise-config\n"
        )
        hook.write_bytes(c.Infra.SETUP_HOOK_SHEBANG + foreign)
        backup = hooks / "pre-commit.backup"
        backup.write_bytes(self._managed())
        retired = hooks / "pre-push"
        retired.write_bytes(self._managed(b"printf retained\n"))

        for _ in range(2):
            process = self._run(root, "install-hooks")
            tm.that(
                u.Cli.process_succeeded(process.outcome), eq=True, msg=process.stderr
            )
        content = hook.read_bytes()
        tm.that(content.count(c.Infra.SETUP_HOOK_BEGIN), eq=1)
        # One hooks directory serves every worktree: the section names no
        # runner and resolves the invoking checkout's own pinned prek.
        runner = tm.ok(u.Infra.managed_mise_binary(c.Infra.SETUP_PREK_TOOL, root))
        tm.that(content, lacks=runner.as_posix().encode(c.DEFAULT_ENCODING))
        tm.ok(content.endswith(foreign))
        tm.ok(os.access(hook, os.X_OK))
        tm.fail(backup.exists())
        tm.that(retired.read_bytes(), eq=b"#!/bin/sh\nprintf retained\n")
        parent = root.parent / c.Infra.MISE_TOML_FILENAME
        parent.write_text(
            '[env]\nFLEXT_HOOK_PARENT = "untrusted"\n', encoding=c.DEFAULT_ENCODING
        )
        host_config = tmp_path / "foreign mise.toml"
        host_config.write_text("[invalid TOML\n", encoding=c.DEFAULT_ENCODING)
        local_scope = {
            c.Infra.MISE_CEILING_PATHS: str(tmp_path.parent),
            "MISE_TRUSTED_CONFIG_PATHS": str(root / c.Infra.MISE_TOML_FILENAME),
        }
        for environment in (
            local_scope,
            {
                **local_scope,
                "MISE_CONFIG_DIR": str(tmp_path),
                "MISE_GLOBAL_CONFIG_FILE": str(host_config),
                "MISE_SYSTEM_CONFIG_FILE": str(host_config),
                "MISE_SYSTEM_CONFIG_DIR": str(tmp_path),
                "MISE_OVERRIDE_CONFIG_FILENAMES": str(host_config),
                "MISE_ENV_FILE": str(host_config),
                "MISE_NO_CONFIG": "1",
            },
        ):
            executed = tm.ok(
                u.Cli.run(
                    (str(hook),),
                    m.Cli.RunRequest(check=False, cwd=root, env=environment),
                )
            )
            tm.that(
                u.Cli.process_succeeded(executed.outcome), eq=True, msg=executed.stderr
            )
            tm.that(executed.stdout, has=str(root))
        tm.that((root / "foreign-hook-ran").read_text(), eq="foreign\n")
        tm.that((root / "foreign-mise-config").read_text().strip(), eq=str(host_config))

        (root / "foreign-hook-ran").unlink()
        self._configuration(root, entry="false")
        failed = tm.ok(u.Cli.run((str(hook),), m.Cli.RunRequest(check=False, cwd=root)))
        tm.that(failed.outcome.raw_return_code, ne=0)
        tm.fail((root / "foreign-hook-ran").exists())

    @staticmethod
    def _await_pid(path: Path, *, timeout: float = 10.0) -> int:
        """Wait for a process marker file and return the recorded identifier.

        Returns:
            The process identifier written by the marker owner.

        Raises:
            AssertionError: The marker was not written before the deadline.

        """
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                content = path.read_text(encoding=c.DEFAULT_ENCODING).strip()
            except FileNotFoundError:
                content = ""
            if content:
                return int(content)
            time.sleep(0.05)
        msg = f"process marker was not written: {path}"
        raise AssertionError(msg)

    @staticmethod
    def _process_gone(pid: int, *, timeout: float = 10.0) -> bool:
        """Return whether the process disappeared before the deadline."""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                return True
            time.sleep(0.05)
        return False

    @FlextInfraTestRunner.nodes.mark.slow
    def test_validator_binds_runner_lifetime_to_the_hook(self, tmp_path: Path) -> None:
        """Terminating the hook terminates the runner instead of orphaning it."""
        root = self._checkout(tmp_path)
        self._validator(root)
        markers = tmp_path / "markers"
        markers.mkdir()
        recorded = markers / "runner.pid"
        release = markers / "runner.release"
        runner = tmp_path / "prek"
        runner.write_text(
            "#!/bin/sh\n"
            f"printf '%s\\n' \"$$\" > {shlex.quote(str(recorded))}\n"
            f"while [ ! -e {shlex.quote(str(release))} ]; do sleep 0.05; done\n",
            encoding=c.DEFAULT_ENCODING,
        )
        runner.chmod(c.Infra.SETUP_HOOK_MODE)
        process = tm.ok(
            u.Cli.process_start(
                (
                    str(root / c.Infra.GIT_HOOK_VALIDATOR_RELPATH),
                    c.Infra.SETUP_PRE_COMMIT_STAGE,
                ),
                cwd=root,
                options=m.Cli.ProcessOptions(env={"PREK": str(runner)}),
            )
        )
        try:
            runner_pid = self._await_pid(recorded)
            tm.ok(process.terminate())
            tm.ok(process.wait(timeout=c.Infra.TIMEOUT_SHORT))
            tm.ok(self._process_gone(runner_pid))
        finally:
            release.touch()

    @FlextInfraTestRunner.nodes.mark.slow
    def test_installed_hook_binds_validator_lifetime(self, tmp_path: Path) -> None:
        """Hook termination reaches the validator with and without foreign sections."""
        root = self._checkout(tmp_path)
        validator = root / c.Infra.GIT_HOOK_VALIDATOR_RELPATH
        validator.parent.mkdir(parents=True, exist_ok=True)
        validator.write_text(
            "#!/bin/sh\n"
            'markers="${FLEXT_TEST_MARKERS:?}"\n'
            'printf \'%s\\n\' "$$" > "${markers}/$1.pid"\n'
            'while [ ! -e "${markers}/$1.release" ]; do sleep 0.05; done\n',
            encoding=c.DEFAULT_ENCODING,
        )
        validator.chmod(c.Infra.SETUP_HOOK_MODE)
        hook = root / ".git" / "hooks" / "pre-commit"
        foreign_sections = (
            b"",
            b"printf foreign > foreign-hook-ran\n",
        )
        for index, foreign in enumerate(foreign_sections):
            markers = tmp_path / f"markers-{index}"
            markers.mkdir()
            release = markers / f"{c.Infra.SETUP_PRE_COMMIT_STAGE}.release"
            if foreign:
                hook.write_bytes(c.Infra.SETUP_HOOK_SHEBANG + foreign)
            installed = self._run(root, "install-hooks")
            tm.that(
                u.Cli.process_succeeded(installed.outcome),
                eq=True,
                msg=installed.stderr,
            )
            process = tm.ok(
                u.Cli.process_start(
                    (str(hook),),
                    cwd=root,
                    options=m.Cli.ProcessOptions(
                        env={"FLEXT_TEST_MARKERS": str(markers)}
                    ),
                    capture=False,
                )
            )
            try:
                validator_pid = self._await_pid(
                    markers / f"{c.Infra.SETUP_PRE_COMMIT_STAGE}.pid"
                )
                tm.ok(process.terminate())
                tm.ok(process.wait(timeout=c.Infra.TIMEOUT_SHORT))
                tm.ok(self._process_gone(validator_pid))
            finally:
                release.touch()

    @FlextInfraTestRunner.nodes.mark.slow
    def test_missing_prek_refuses_installation_without_provisioning(
        self, tmp_path: Path
    ) -> None:
        """An available validator requires native prek and preserves its failure."""
        root = self._checkout(tmp_path)
        self._validator(root)
        reader = tm.ok(u.Infra.managed_mise_self(root))
        reader_name = c.Infra.MISE + (".exe" if os.name == "nt" else "")
        native_reader = tmp_path / "native mise reader" / reader_name
        native_reader.parent.mkdir()
        _ = shutil.copy2(reader, native_reader)
        mise_data = tmp_path / "unprovisioned mise data"
        mise_data.mkdir()

        with u.Tests.env_vars_context({
            "PATH": os.pathsep.join((str(native_reader.parent), os.environ["PATH"])),
        }):
            native = tm.ok(
                u.Cli.run(
                    (
                        str(native_reader),
                        "-C",
                        str(root),
                        "which",
                        c.Infra.SETUP_PREK_TOOL,
                    ),
                    m.Cli.RunRequest(
                        check=False,
                        cwd=root,
                        timeout=c.Infra.TIMEOUT_SHORT,
                        env={
                            **self._policy_env(mise_data=mise_data),
                            c.Infra.MISE_CEILING_PATHS: str(root.parent),
                        },
                    ),
                )
            )
            tm.that(native.outcome.raw_return_code, ne=0, msg=native.stderr)
            tm.that(native.stderr, has=c.Infra.SETUP_PREK_TOOL)

            process = self._run(root, "install-hooks", mise_data=mise_data)

        tm.that(process.outcome.raw_return_code, ne=0)
        tm.that(process.stderr, has=native.stderr.strip())
        hooks = root / ".git" / "hooks"
        for stage in (c.Infra.SETUP_PRE_COMMIT_STAGE, c.Infra.SETUP_PRE_PUSH_STAGE):
            hook = hooks / stage
            tm.fail(hook.exists() or hook.is_symlink())
        installs = mise_data / "installs"
        tm.fail(installs.exists() or installs.is_symlink())

    @FlextInfraTestRunner.nodes.mark.slow
    def test_absent_validator_retires_only_managed_sections(
        self, tmp_path: Path
    ) -> None:
        """Retirement keeps foreign bytes and backups and removes legacy setup files."""
        root = self._checkout(tmp_path)
        hooks = root / ".git" / "hooks"
        hook = hooks / "pre-commit"
        foreign = b"# Beads integration\nprintf retained\n"
        hook.write_bytes(self._managed(foreign))
        legacy = hooks / "pre-push"
        legacy.write_bytes(c.Infra.SETUP_HOOK_SHEBANG + c.Infra.SETUP_HOOK_MARKER)
        backup = hooks / "pre-commit.backup"
        backup.write_bytes(b"foreign backup\n")
        mise_data = tmp_path / "unprovisioned mise data"
        mise_data.mkdir()

        process = self._run(
            root,
            "install-hooks",
            mise_data=mise_data,
            log_level=c.LogLevel.INFO,
        )

        tm.that(u.Cli.process_succeeded(process.outcome), eq=True, msg=process.stderr)
        tm.that(
            (process.stdout + process.stderr).count("hooks skipped (no validator)"),
            eq=1,
        )
        tm.that(hook.read_bytes(), eq=c.Infra.SETUP_HOOK_SHEBANG + foreign)
        tm.that(backup.read_bytes(), eq=b"foreign backup\n")
        tm.fail(legacy.exists())
        tm.fail((mise_data / "installs").exists())

    @FlextInfraTestRunner.nodes.mark.usefixtures("restore_logging")
    @FlextInfraTestRunner.nodes.mark.slow
    def test_closed_log_sink_preserves_failure_and_published_hooks(
        self, tmp_path: Path
    ) -> None:
        """A failed native sink preserves its cause after hook publication."""
        root = self._checkout(tmp_path)
        hook = root / ".git" / "hooks" / "pre-commit"
        foreign = b"# Beads integration\nprintf retained\n"
        hook.write_bytes(self._managed(foreign))

        stream = StringIO()
        service = FlextInfraCli(
            structlog_options=m.StructlogOptions(
                async_logging=False,
                handlers=(u.create_logging_handler(stream=stream),),
            ),
        )
        app = service.create_app_with_common_params(
            name="flext-infra workspace",
            help_text=c.Infra.CLI_GROUP_DESCRIPTIONS[c.Infra.CLI_GROUP_WORKSPACE],
        )
        service.register_group_commands(
            c.Infra.CLI_GROUP_WORKSPACE,
            app,
            command="install-hooks",
        )
        stream.close()

        policy = config.Infra.codegen.make.ci
        with u.Tests.env_vars_context({
            policy.variable: "",
            policy.remote_variable: "",
        }):
            result = service.execute_app(
                app,
                prog_name="flext-infra workspace",
                args=(
                    "--log-level",
                    c.LogLevel.INFO,
                    "install-hooks",
                    "--repository-root",
                    str(root),
                ),
            )

        tm.fail(result, has="closed file")
        cause = tm.not_none(result.exception)
        tm.that(cause, is_=ValueError)
        tm.that(str(cause), has="closed file")
        tm.ok(cause.__traceback__ is not None)
        tm.that(hook.read_bytes(), eq=c.Infra.SETUP_HOOK_SHEBANG + foreign)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_pre_push_uses_the_invoking_worktree_and_replays_stdin(
        self, tmp_path: Path
    ) -> None:
        """Shared hooks discover their sibling checkout and leave Git refs for Beads."""
        root = self._checkout(tmp_path)
        self._validator(root)
        u.Tests.git_run(root, "add", c.Infra.GIT_HOOK_VALIDATOR_RELPATH)
        u.Tests.git_run(root, "commit", "-m", "Declare native hook validator")
        sibling = tmp_path / "linked worktree"
        u.Tests.git_run(root, "worktree", "add", "--detach", str(sibling), "HEAD")
        local = FlextInfraConfig.config_layer_paths_for_repository(
            root, filename=c.Infra.CODEGEN_CONFIG_FILENAME
        )[-1]
        tm.ok(
            u.Cli.yaml_dump(local, {"Infra": {"codegen": {"make": {"pre_push": True}}}})
        )
        hook = root / ".git" / "hooks" / "pre-push"
        hook.write_bytes(
            b"#!/bin/sh\ncat > received-hook-stdin\n"
            b"git rev-parse --show-toplevel > invoked-worktree\n"
        )
        installed = self._run(root, "install-hooks")
        tm.that(
            u.Cli.process_succeeded(installed.outcome), eq=True, msg=installed.stderr
        )
        refs = "refs/heads/main 111 refs/heads/preserve/checkpoint 222\n"

        process = tm.ok(
            u.Cli.run(
                (str(hook), "origin", "unused"),
                m.Cli.RunRequest(check=False, cwd=sibling, input_data=refs),
            )
        )

        tm.that(u.Cli.process_succeeded(process.outcome), eq=True, msg=process.stderr)
        tm.that((sibling / "received-hook-stdin").read_text(), eq=refs)
        tm.that((sibling / "invoked-worktree").read_text().strip(), eq=str(sibling))
        tm.fail((root / "received-hook-stdin").exists())

    @FlextInfraTestRunner.nodes.mark.slow
    def test_missing_checkout_is_refused_before_hook_effects(
        self, tmp_path: Path
    ) -> None:
        """A missing governed declaration cannot disappear from the operation."""
        root = self._checkout(tmp_path)
        self._validator(root)
        u.Tests.git_run(
            root, "config", "--file", ".gitmodules", "submodule.absent.path", "absent"
        )
        hook = root / ".git" / "hooks" / "pre-commit"
        failed = self._run(root, "install-hooks")
        tm.that(failed.outcome.raw_return_code, ne=0)
        tm.that(failed.stderr, has="not initialized")
        tm.fail(hook.exists())

        u.Tests.git_run(
            root,
            "config",
            "--file",
            ".gitmodules",
            "submodule.absent.flext-managed",
            "false",
        )
        process = self._run(root, "install-hooks")
        tm.that(u.Cli.process_succeeded(process.outcome), eq=True, msg=process.stderr)
        tm.ok(hook.is_file())
        tm.fail((root / "absent").exists())

    @FlextInfraTestRunner.nodes.mark.slow
    def test_direnv_authorizes_non_python_members_with_spaces(
        self, tmp_path: Path
    ) -> None:
        """Native traversal includes non-Python members and excludes unmanaged."""
        root = self._checkout(tmp_path)
        member = self._member(root, "member with spaces")
        excluded = self._member(root, "external member", managed=False)
        for checkout in (root, member, excluded):
            (checkout / ".envrc").write_text(
                "export FLEXT_SETUP_INTEGRATION=authorized\n",
                encoding=c.DEFAULT_ENCODING,
            )
        process = self._run(root, "authorize-environments")
        tm.that(u.Cli.process_succeeded(process.outcome), eq=True, msg=process.stderr)
        tm.that(tm.ok(u.Infra.governed_checkout_roots(root)), eq=(root, member))
        direnv = tm.ok(u.Infra.managed_mise_binary("direnv", root))
        for checkout in (root, member):
            value = tm.ok(
                u.Cli.run(
                    (
                        str(direnv),
                        "exec",
                        str(checkout),
                        "printenv",
                        "FLEXT_SETUP_INTEGRATION",
                    ),
                    m.Cli.RunRequest(cwd=checkout),
                ).map(lambda output: output.stdout.strip())
            )
            tm.that(value, eq="authorized")
        refused = tm.ok(
            u.Cli.run(
                (
                    str(direnv),
                    "exec",
                    str(excluded),
                    "printenv",
                    "FLEXT_SETUP_INTEGRATION",
                ),
                m.Cli.RunRequest(check=False, cwd=excluded),
            )
        )
        tm.that(refused.outcome.raw_return_code, ne=0)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_hook_filesystem_failure_is_not_reported_as_success(
        self, tmp_path: Path
    ) -> None:
        """A directory in the hook slot remains intact and fails the public route."""
        root = self._checkout(tmp_path)
        self._validator(root)
        hook = root / ".git" / "hooks" / "pre-commit"
        hook.mkdir()
        process = self._run(root, "install-hooks")
        tm.that(process.outcome.raw_return_code, ne=0)
        tm.ok(hook.is_dir())
        tm.that(process.stderr, has="pre-commit")

    @FlextInfraTestRunner.nodes.mark.slow
    def test_remote_runner_has_no_local_integration_effects(
        self, tmp_path: Path
    ) -> None:
        """Native CI context never installs workstation hooks or authorizes direnv."""
        root = self._checkout(tmp_path)
        self._validator(root)
        for command in ("install-hooks", "authorize-environments"):
            process = self._run(root, command, remote=True)
            tm.that(
                u.Cli.process_succeeded(process.outcome), eq=True, msg=process.stderr
            )
        tm.fail((root / ".git" / "hooks" / "pre-commit").exists())

    @FlextInfraTestRunner.nodes.mark.slow
    def test_hooks_directory_under_beads_is_left_untouched(
        self, tmp_path: Path
    ) -> None:
        """Beads state is the runtime's: setup writes no hook and no lock there."""
        root = self._checkout(tmp_path)
        self._validator(root)
        hooks = root / c.Infra.BEADS_DIRNAME / "hooks"
        hooks.mkdir(parents=True)
        owned = hooks / "pre-commit"
        owned.write_bytes(self._managed())
        u.Tests.git_run(root, "config", "core.hooksPath", str(hooks))

        process = self._run(root, "install-hooks")

        tm.that(u.Cli.process_succeeded(process.outcome), eq=True, msg=process.stderr)
        tm.that(tuple(hooks.iterdir()), eq=(owned,))
        tm.that(owned.read_bytes(), eq=self._managed())

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_qualification_refusal_preserves_original_cause(tmp_path: Path) -> None:
        """An invalid receipt returns its original refusal without setup effects."""
        root = tmp_path / "checkout"
        root.mkdir()
        root = root.resolve()
        pending = root / "foreign.json"

        result = FlextInfraNativeSetup.qualify_pending(root, pending)

        tm.fail(result)
        cause = tm.not_none(result.exception)
        tm.that(cause, is_=ValueError)
        tm.that(
            str(cause),
            eq="pending setup receipt is outside the original report authority",
        )
        tm.that(result.error, eq=f"native setup qualification failed: {cause}")
        tm.ok(cause.__traceback__ is not None)
        tm.that(tuple(root.iterdir()), empty=True)
