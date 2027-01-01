"""Generated ``mise install``: secret-bound tools and the committed lock.

Secret-bound tools follow FLEXT ADR-025 amendment 2026-12-12, item 2.

A tool that needs a secret declares its one credential variable. The generated
``mise install`` provisions it, and the reality proof checks it, only while that
variable is non-empty; otherwise it is reported NOT EXECUTED and blocks nothing.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Annotated

from tests import FlextInfraTestRunner, c, config, m, p, t, tm, u


class TestsFlextInfraMiseCredentialTools:
    """Public behavior of the toolchain install contract."""

    TOOL = "secret-bound-tool"
    SELECTOR = "github:example/secret-bound-tool"
    VARIABLE = "FLEXT_SECRET_BOUND_TOOL_TOKEN"

    class InstallRenderContext(m.Value):
        """Declared inputs of the generated tool installation."""

        toolchain: Annotated[
            m.Infra.ToolchainSpec,
            m.Field(description="Declared toolchain with a secret-bound tool"),
        ]
        install_tools: Annotated[
            tuple[str, ...],
            m.Field(description="Explicit [tools] keys the install provisions"),
        ]
        mise: Annotated[str, m.Field(description="Command standing in for Mise")]

    @classmethod
    def _entry(cls, **overrides: t.JsonValue) -> t.JsonMapping:
        """One secret-bound tool declaration in the configuration shape.

        Returns:
            The raw tool entry the toolchain model validates.

        """
        return {
            "name": cls.TOOL,
            "selector": cls.SELECTOR,
            "version": "latest",
            "form": "table",
            "credential_environment": cls.VARIABLE,
            "version_probe": {
                "binary": cls.TOOL,
                "arguments": ["--version"],
                "pattern": "^{version}$",
            },
            **overrides,
        }

    @staticmethod
    def _toolchain(*entries: t.JsonMapping) -> m.Infra.ToolchainSpec:
        """Validate the production toolchain with additional declarations.

        Returns:
            The validated toolchain.

        """
        declared = {
            name: value
            for name, value in config.Infra.codegen.toolchain.model_dump(
                mode="json"
            ).items()
            if name in m.Infra.ToolchainSpec.model_fields
        }
        declared["tools"] = [*declared["tools"], *entries]
        return u.Cli.config_decode(declared, m.Infra.ToolchainSpec)

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_secret_bound_tool_is_declared_and_projected(cls) -> None:
        """The tool stays a declared, locked key and projects its variable."""
        toolchain = cls._toolchain(cls._entry())

        tm.that(toolchain.mise_credential_tools, eq={cls.SELECTOR: cls.VARIABLE})
        tm.that(toolchain.mise_install_keys, has=cls.SELECTOR)
        tm.that(toolchain.tool_keys[cls.TOOL], eq=cls.SELECTOR)

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_declared_toolchain_has_no_dormant_tool_without_declaration(cls) -> None:
        """Only an explicit credential declaration makes a tool secret-bound."""
        toolchain = config.Infra.codegen.toolchain
        undeclared = {
            entry.selector or entry.name
            for entry in toolchain.tools
            if entry.credential_environment is None
        }

        tm.that(set(toolchain.mise_credential_tools) & undeclared, eq=set())

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "variable", ["lower_case", "1LEADING_DIGIT", "A-B"]
    )
    def test_malformed_credential_variable_fails_the_load(cls, variable: str) -> None:
        """A credential name that is not an environment variable is refused."""
        with FlextInfraTestRunner.nodes.raises(
            m.ValidationError, match="credential_environment"
        ):
            cls._toolchain(cls._entry(credential_environment=variable))

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_dependent_of_a_secret_bound_tool_must_share_its_variable(cls) -> None:
        """An always-installed tool cannot depend on a dormant one."""
        dependent = cls._entry(
            name="dependent-tool",
            selector="github:example/dependent-tool",
            depends=[cls.SELECTOR],
            credential_environment=None,
        )

        with FlextInfraTestRunner.nodes.raises(
            ValueError, match="same credential_environment"
        ):
            cls._toolchain(cls._entry(), dependent)

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_dormant_credentials_follow_the_variable(cls) -> None:
        """Empty or absent variables leave the tool dormant; a value executes it."""
        toolchain = cls._toolchain(cls._entry())
        unset: dict[str, str] = {}

        for environment in (unset, {cls.VARIABLE: ""}):
            tm.that(
                u.Infra.mise_dormant_credentials(toolchain.tools, environment),
                eq={cls.TOOL: cls.VARIABLE},
            )
        tm.that(
            u.Infra.mise_dormant_credentials(
                toolchain.tools, {cls.VARIABLE: "present"}
            ),
            eq={},
        )

    @classmethod
    def _install_project(
        cls, tmp_path: Path, mise: str = "printf '%s\\n'"
    ) -> m.Infra.ToolchainSpec:
        """Render the generated install with a recording Mise command.

        Returns:
            The toolchain whose installation was rendered.

        """
        toolchain = cls._toolchain(cls._entry())
        shutil.copyfile(
            u.Infra.codegen_templates_root(config.Infra.codegen)
            / "base"
            / "tool_bootstrap_recipe.j2",
            tmp_path / "tool_bootstrap_recipe.j2",
        )
        template = tmp_path / "install.j2"
        template.write_text(
            '{% from "tool_bootstrap_recipe.j2" import mise_install %}'
            "MISE_ENSURE := env INSTALL_ONLY=1\n"
            "MISE_SHIMS_DIR := $(CURDIR)/data/shims\n"
            "setup:\n"
            "\t@set -eu; \\\n"
            '\t{{ mise_install("$(CURDIR)", install_tools, mise, '
            "credential_tools=toolchain.mise_credential_tools) }}\n",
            encoding=c.DEFAULT_ENCODING,
        )
        (tmp_path / "Makefile").write_text(
            tm.ok(
                u.Cli.template_render(
                    template,
                    cls.InstallRenderContext(
                        toolchain=toolchain,
                        install_tools=toolchain.mise_install_keys,
                        mise=mise,
                    ),
                ),
            ),
            encoding=c.DEFAULT_ENCODING,
        )
        return toolchain

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_setup_reports_a_dormant_tool_not_executed(cls, tmp_path: Path) -> None:
        """An empty variable keeps the key out of the install and blocks nothing."""
        toolchain = cls._install_project(tmp_path)

        setup = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "setup"],
                cwd=tmp_path,
                env={cls.VARIABLE: ""},
            ),
        )

        tm.that(
            u.Cli.process_succeeded(setup.outcome),
            eq=True,
            msg=setup.stdout + setup.stderr,
        )
        installed = setup.stdout.splitlines()
        tm.that(
            setup.stdout,
            has=f"toolchain: {cls.SELECTOR} NOT EXECUTED: {cls.VARIABLE} is empty",
        )
        tm.that(installed, lacks=cls.SELECTOR)
        tm.that(installed, has=toolchain.mise_selector)

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_setup_installs_the_tool_when_its_variable_is_set(
        cls, tmp_path: Path
    ) -> None:
        """A non-empty variable adds the key to the explicit install list."""
        toolchain = cls._install_project(tmp_path)

        setup = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "setup"],
                cwd=tmp_path,
                private_env={cls.VARIABLE: t.SecretStr("present")},
            ),
        )

        tm.that(
            u.Cli.process_succeeded(setup.outcome),
            eq=True,
            msg=setup.stdout + setup.stderr,
        )
        installed = setup.stdout.splitlines()
        tm.that(setup.stdout, lacks="NOT EXECUTED")
        tm.that(installed, has=cls.SELECTOR)
        tm.that(installed, has=toolchain.mise_selector)

    @classmethod
    def _locked_project(cls, tmp_path: Path, committed: str) -> Path:
        """Commit a lock beside an install whose Mise is an external script.

        The script answers the dry run with ``PROBE_ERROR`` when it is set, and
        rewrites the lock only on an unlocked install, as Mise does.

        Returns:
            The committed lock path.

        """
        (tmp_path / "mise").write_text(
            'case " $* " in *" current "*)\n'
            '  [ -z "${INSTALL_ONLY:-}" ] || exit 2\n'
            '  echo "sample-tool 1.2.3"; exit 0 ;;\n'
            '*" --dry-run "*)\n'
            '  [ -z "${PROBE_ERROR:-}" ] && exit 0\n'
            "  printf '%s\\n' \"$PROBE_ERROR\" >&2; exit 1 ;;\n"
            "esac\n"
            "printf 'locked=%s\\n' \"$MISE_LOCKED\"\n"
            '[ "$MISE_LOCKED" = 1 ] || printf \'rewritten\\n\' > "$2/mise.lock"\n'
            'exit "${INSTALL_STATUS:-0}"\n',
            encoding=c.DEFAULT_ENCODING,
        )
        cls._install_project(tmp_path, mise='sh "$(CURDIR)/mise"')
        lock = tmp_path / c.Infra.MISE_LOCK_FILENAME
        lock.write_text(committed, encoding=c.DEFAULT_ENCODING)
        u.Tests.initialize_git_repo(tmp_path)
        return lock

    @staticmethod
    def _setup(project: Path, probe_error: str = "") -> p.Cli.CommandOutput:
        """Run the rendered install once and require its success.

        Returns:
            The recorded command outcome.

        """
        setup = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "setup"],
                cwd=project,
                env={"PROBE_ERROR": probe_error},
            ),
        )
        tm.that(
            u.Cli.process_succeeded(setup.outcome),
            eq=True,
            msg=setup.stdout + setup.stderr,
        )
        return setup

    @staticmethod
    def _head_lock(lock: Path) -> str:
        """Return the object id of the lock committed at HEAD."""
        return u.Tests.git_capture(
            lock.parent, "rev-parse", f"HEAD:./{lock.name}"
        ).strip()

    @staticmethod
    def _killed_setup_leftovers(lock: Path, head_lock: str) -> Path:
        """Leave what a setup killed during the unlocked install leaves.

        Returns:
            The backup path.

        """
        backup = lock.with_name(f"{lock.name}.committed.tmp")
        backup.write_bytes(lock.read_bytes())
        lock.with_name(f"{lock.name}.committed.head.tmp").write_text(
            head_lock, encoding=c.DEFAULT_ENCODING
        )
        lock.write_text("rewritten\n", encoding=c.DEFAULT_ENCODING)
        return backup

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_setup_restores_the_committed_lock_a_killed_setup_left(
        cls, tmp_path: Path
    ) -> None:
        """An uncommitted lock comes back after a kill during the unlocked install."""
        lock = cls._locked_project(tmp_path, "committed\n")
        lock.write_text("uncommitted\n", encoding=c.DEFAULT_ENCODING)
        backup = cls._killed_setup_leftovers(lock, cls._head_lock(lock))

        lock.unlink()
        cls._setup(tmp_path)

        tm.that(lock.read_text(encoding=c.DEFAULT_ENCODING), eq="uncommitted\n")
        tm.fail(backup.exists())

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_setup_preserves_edits_after_an_interruption(cls, tmp_path: Path) -> None:
        """Different live and saved locks require explicit reconciliation."""
        lock = cls._locked_project(tmp_path, "committed\n")
        backup = cls._killed_setup_leftovers(lock, cls._head_lock(lock))
        lock.write_text("newer edit\n", encoding=c.DEFAULT_ENCODING)
        setup = tm.ok(
            u.Tests.run_isolated_make(["--no-print-directory", "setup"], cwd=tmp_path),
        )
        tm.fail(u.Cli.process_succeeded(setup.outcome))
        tm.that(setup.stderr, has=f"{lock} and {backup}")
        tm.that(lock.read_text(encoding=c.DEFAULT_ENCODING), eq="newer edit\n")
        tm.that(backup.read_text(encoding=c.DEFAULT_ENCODING), eq="committed\n")

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_setup_restores_the_lock_on_failed_install(cls, tmp_path: Path) -> None:
        """A failed unlocked install cannot leave its lock edits behind."""
        lock = cls._locked_project(tmp_path, "committed\n")
        setup = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "setup"],
                cwd=tmp_path,
                env={
                    "PROBE_ERROR": "sample-tool@latest is not in the lockfile",
                    "INSTALL_STATUS": "7",
                },
            ),
        )
        tm.fail(u.Cli.process_succeeded(setup.outcome))
        tm.that(setup.stdout.splitlines(), has="locked=0")
        tm.that(lock.read_text(encoding=c.DEFAULT_ENCODING), eq="committed\n")

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_upgrade_archives_a_prior_backup_before_setup(cls, tmp_path: Path) -> None:
        """A strict install keeps a new pin and retires the recovery marker."""
        lock = cls._locked_project(tmp_path, "committed\n")
        lock.write_text("local pin\n", encoding=c.DEFAULT_ENCODING)
        backup = cls._killed_setup_leftovers(lock, cls._head_lock(lock))
        lock.write_text("upgraded\n", encoding=c.DEFAULT_ENCODING)
        upgrade = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "setup"],
                cwd=tmp_path,
                env={"mise_lock_strict": "1"},
            ),
        )
        tm.that(u.Cli.process_succeeded(upgrade.outcome), eq=True, msg=upgrade.stderr)
        tm.that(upgrade.stdout.splitlines(), has="locked=1")
        tm.fail(backup.exists())
        tm.fail(lock.with_name(f"{lock.name}.committed.head.tmp").exists())
        cls._setup(tmp_path)
        tm.that(lock.read_text(encoding=c.DEFAULT_ENCODING), eq="upgraded\n")
        stale = lock.with_name(f"{lock.name}.stale.tmp")
        tm.that(stale.read_text(encoding=c.DEFAULT_ENCODING), eq="local pin\n")

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_setup_drops_a_backup_older_than_the_committed_lock(
        cls, tmp_path: Path
    ) -> None:
        """A newer committed lock is never overwritten by a stale backup."""
        lock = cls._locked_project(tmp_path, "newer\n")
        backup = cls._killed_setup_leftovers(lock, "0" * 40)

        setup = cls._setup(tmp_path)

        tm.that(lock.read_text(encoding=c.DEFAULT_ENCODING), eq="rewritten\n")
        tm.fail(backup.exists())
        stale = lock.with_name(f"{lock.name}.stale.tmp")
        tm.that(stale.read_text(encoding=c.DEFAULT_ENCODING), eq="newer\n")
        tm.that(setup.stderr, has="setting the backup aside")

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_setup_installs_unlocked_only_for_a_tool_outside_the_lock(
        cls, tmp_path: Path
    ) -> None:
        """The missing tool is named and the committed lock survives the install."""
        lock = cls._locked_project(tmp_path, "committed\n")
        verdict = "sample-tool@latest is not in the lockfile"

        setup = cls._setup(tmp_path, probe_error=verdict)

        tm.that(setup.stdout.splitlines(), has="locked=0")
        tm.that(setup.stderr, has="mise.lock misses sample-tool@latest;")
        tm.that(setup.stderr, has="sample-tool 1.2.3")
        tm.that(setup.stderr, has="make upg")
        tm.that(lock.read_text(encoding=c.DEFAULT_ENCODING), eq="committed\n")
        tm.fail(lock.with_name(f"{lock.name}.committed.tmp").exists())
        tm.fail(lock.with_name(f"{lock.name}.committed.head.tmp").exists())

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_setup_stays_locked_when_the_probe_fails_for_another_reason(
        cls, tmp_path: Path
    ) -> None:
        """An unrelated probe failure is left to the locked install."""
        lock = cls._locked_project(tmp_path, "committed\n")

        setup = cls._setup(tmp_path, probe_error="network unreachable")

        tm.that(setup.stdout.splitlines(), has="locked=1")
        tm.that(setup.stderr, lacks="installing unlocked")
        tm.that(lock.read_text(encoding=c.DEFAULT_ENCODING), eq="committed\n")
