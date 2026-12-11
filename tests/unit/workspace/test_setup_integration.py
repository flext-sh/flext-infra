"""Exercise local setup integration through real Git, Mise, prek and direnv.

Copyright (c) 2026 Datacosmos. All rights reserved.
Author: Marlon Costa <marlon.costa@datacosmos.com.br>
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
import shutil
import sys
from io import StringIO
from pathlib import Path

from flext_infra import FlextInfraConfig, config
from tests import FlextInfraCli, FlextInfraNativeSetup, c, m, p, tm, u

pytestmark = c.Tests.MARK.slow


class TestsFlextInfraSetupIntegration:
    """Public workspace routes preserve local owners and native failures."""

    @staticmethod
    def _checkout(tmp_path: Path) -> Path:
        root, _ = u.Tests.render_make_environment(
            tmp_path, c.Infra.MakeProfile.STANDALONE
        )
        hooks = root / ".git" / "hooks"
        hooks.mkdir(parents=True, exist_ok=True)
        u.Tests.git_run(root, "config", "core.hooksPath", str(hooks))
        return root

    @staticmethod
    def _run(
        root: Path,
        command: str,
        *,
        remote: bool = False,
        mise_data: Path | None = None,
        log_level: str | None = None,
    ) -> p.Cli.CommandOutput:
        policy = config.Infra.codegen.make.ci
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
                m.Cli.RunRequest.model_validate({
                    **dict(
                        m.Cli.ProcessOptions.model_validate(
                            m.Cli.ProcessOptions(
                                env={
                                    policy.variable: "",
                                    policy.remote_variable: policy.remote_value
                                    if remote
                                    else "",
                                    **(
                                        {"MISE_DATA_DIR": str(mise_data)}
                                        if mise_data is not None
                                        else {}
                                    ),
                                },
                                remove_env_keys=("PREK_HOOK_STAGE",),
                            ),
                            from_attributes=True,
                        )
                    ),
                    "cwd": Path(__file__).resolve().parents[3],
                    "timeout": c.Infra.TIMEOUT_SHORT,
                    "check": False,
                }),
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
                (c.Infra.GIT, "init", str(member)),
                m.Cli.RunRequest(cwd=root, check=True),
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
        foreign = b"printf 'foreign\\n' > foreign-hook-ran\n"
        hook.write_bytes(c.Infra.SETUP_HOOK_SHEBANG + foreign)
        backup = hooks / "pre-commit.backup"
        backup.write_bytes(self._managed())
        retired = hooks / "pre-push"
        retired.write_bytes(self._managed(b"printf retained\n"))

        for _ in range(2):
            process = self._run(root, "install-hooks")
            tm.that(process.outcome.raw_return_code, eq=0, msg=process.stderr)
        content = hook.read_bytes()
        tm.that(content.count(c.Infra.SETUP_HOOK_BEGIN), eq=1)
        tm.ok(content.endswith(foreign))
        tm.ok(os.access(hook, os.X_OK))
        tm.fail(backup.exists())
        tm.that(retired.read_bytes(), eq=b"#!/bin/sh\nprintf retained\n")
        executed = tm.ok(
            u.Cli.run((str(hook),), m.Cli.RunRequest(cwd=root, check=False))
        )
        tm.that(executed.outcome.raw_return_code, eq=0, msg=executed.stderr)
        tm.that(executed.stdout, has=str(root))
        tm.that((root / "foreign-hook-ran").read_text(), eq="foreign\n")

        (root / "foreign-hook-ran").unlink()
        self._configuration(root, entry="false")
        failed = tm.ok(u.Cli.run((str(hook),), m.Cli.RunRequest(cwd=root, check=False)))
        tm.that(failed.outcome.raw_return_code, ne=0)
        tm.fail((root / "foreign-hook-ran").exists())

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
                    m.Cli.RunRequest.model_validate({
                        **dict(
                            m.Cli.ProcessOptions.model_validate(
                                m.Cli.ProcessOptions(
                                    env={
                                        "MISE_DATA_DIR": str(mise_data),
                                        c.Infra.MISE_CEILING_PATHS: str(root.parent),
                                    },
                                ),
                                from_attributes=True,
                            )
                        ),
                        "cwd": root,
                        "timeout": c.Infra.TIMEOUT_SHORT,
                        "check": False,
                    }),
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

        tm.that(process.outcome.raw_return_code, eq=0, msg=process.stderr)
        tm.that(
            (process.stdout + process.stderr).count("hooks skipped (no validator)"),
            eq=1,
        )
        tm.that(hook.read_bytes(), eq=c.Infra.SETUP_HOOK_SHEBANG + foreign)
        tm.that(backup.read_bytes(), eq=b"foreign backup\n")
        tm.fail(legacy.exists())
        tm.fail((mise_data / "installs").exists())

    @c.Tests.MARK.usefixtures("restore_logging")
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
        tm.that(installed.outcome.raw_return_code, eq=0, msg=installed.stderr)
        refs = "refs/heads/main 111 refs/heads/preserve/checkpoint 222\n"

        process = tm.ok(
            u.Cli.run(
                (str(hook), "origin", "unused"),
                m.Cli.RunRequest.model_validate({
                    **dict(
                        m.Cli.ProcessOptions.model_validate(
                            m.Cli.ProcessOptions(input_data=refs), from_attributes=True
                        )
                    ),
                    "cwd": sibling,
                    "check": False,
                }),
            )
        )

        tm.that(process.outcome.raw_return_code, eq=0, msg=process.stderr)
        tm.that((sibling / "received-hook-stdin").read_text(), eq=refs)
        tm.that((sibling / "invoked-worktree").read_text().strip(), eq=str(sibling))
        tm.fail((root / "received-hook-stdin").exists())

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
        tm.that(process.outcome.raw_return_code, eq=0, msg=process.stderr)
        tm.ok(hook.is_file())
        tm.fail((root / "absent").exists())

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
        tm.that(process.outcome.raw_return_code, eq=0, msg=process.stderr)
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
                    m.Cli.RunRequest(
                        cwd=checkout,
                        output=c.Cli.ProcessOutputMode.TEXT,
                        check=True,
                    ),
                ).map(lambda out: out.stdout.strip())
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
                m.Cli.RunRequest(cwd=excluded, check=False),
            )
        )
        tm.that(refused.outcome.raw_return_code, ne=0)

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

    def test_remote_runner_has_no_local_integration_effects(
        self, tmp_path: Path
    ) -> None:
        """Native CI context never installs workstation hooks or authorizes direnv."""
        root = self._checkout(tmp_path)
        self._validator(root)
        for command in ("install-hooks", "authorize-environments"):
            process = self._run(root, command, remote=True)
            tm.that(process.outcome.raw_return_code, eq=0, msg=process.stderr)
        tm.fail((root / ".git" / "hooks" / "pre-commit").exists())

    @staticmethod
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
