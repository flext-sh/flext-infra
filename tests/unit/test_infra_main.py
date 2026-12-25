"""Tests for the centralized flext_infra CLI entrypoint.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys

from tests import (
    FlextInfraCli,
    FlextInfraRunPlatform,
    FlextInfraTestRunner,
    c,
    config,
    m,
    p,
    t,
    tm,
    u,
)


@FlextInfraTestRunner.nodes.mark.usefixtures("restore_logging")
class TestsFlextInfraInfraMain:
    """Behavior contract for test_infra_main."""

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("args", "status", "message"),
        [
            FlextInfraTestRunner.nodes.param(["run", "--help"], 0, None, id="run-help"),
            FlextInfraTestRunner.nodes.param(
                ["run", "--"], 1, "expected -- COMMAND", id="run-empty"
            ),
            FlextInfraTestRunner.nodes.param(
                ["run", "ls"], 1, "expected -- COMMAND", id="run-missing-separator"
            ),
            FlextInfraTestRunner.nodes.param(
                [], 1, "missing command group", id="no-args"
            ),
            FlextInfraTestRunner.nodes.param(["--help"], 0, None, id="help"),
            FlextInfraTestRunner.nodes.param(
                ["unknown"], 1, "unknown group 'unknown'", id="unknown-group"
            ),
            FlextInfraTestRunner.nodes.param(
                ["workspace"],
                1,
                "missing subcommand for group 'workspace'",
                id="missing-subcommand",
            ),
        ],
    )
    def test_main_finalizes_input_status_once(
        args: t.StrSequence,
        status: int,
        message: str | None,
        capsys: t.Tests.CaptureFixture[str],
    ) -> None:
        """Keep help and status while each failed exit emits one native FATAL."""
        records: list[p.LoggingRecord] = []
        u.configure_structlog(
            settings=m.StructlogOptions(
                async_logging=False, observers=(records.append,)
            ),
        )

        tm.that(FlextInfraCli.infra_main(args), eq=status)

        captured = capsys.readouterr()
        tm.that(captured.out, has="Usage:")
        terminal = [
            record for record in records if record.level == c.LogLevel.CRITICAL.lower()
        ]
        if message is None:
            tm.that(terminal, eq=[])
            return
        tm.that(len(terminal), eq=1)
        tm.that(terminal[0].message, eq=message)
        tm.that(terminal[0].context["error_code"], eq=c.ErrorCode.VALIDATION_ERROR)
        tm.that(terminal[0].exception, none=True)
        tm.that(captured.err, has=message)

    @staticmethod
    def test_main_help_lists_core_groups(
        capsys: t.Tests.CaptureFixture[str],
    ) -> None:
        """Test main help lists core groups."""
        tm.that(FlextInfraCli.infra_main(["--help"]), eq=0)
        out = capsys.readouterr().out
        for group in ("check", "codegen", "docs", "refactor", "run", "workspace"):
            tm.that(out, has=group)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("args", "printed"),
        [
            FlextInfraTestRunner.nodes.param(["--help"], "Groups", id="help"),
            FlextInfraTestRunner.nodes.param(
                ["run", "--", "echo", "child output"],
                "child output",
                id="run",
                marks=FlextInfraTestRunner.nodes.mark.slow,
            ),
        ],
    )
    def test_a_light_command_opens_no_utility_letter_or_heavy_library(
        args: t.StrSequence, printed: str
    ) -> None:
        """Listing the groups, or running a command, opens none of the tooling."""
        started = (
            "import sys\n"
            "from flext_infra import FlextInfraMain\n"
            f"status = FlextInfraMain.infra_main({args!r})\n"
            "unused = ('flext_infra.models', 'flext_infra.utilities',"
            " 'flext_infra.services.cli_routes_codegen', 'git', 'libcst', 'pytest',"
            " 'rope')\n"
            "print('loaded', [name for name in unused if name in sys.modules])\n"
            "own = [name for name in sys.modules if name.startswith('flext_infra')]\n"
            "print('under the limit', len(own) < 200)\n"
            "sys.exit(status)\n"
        )
        done = tm.ok(u.Cli.run((sys.executable, "-c", started)))
        tm.that(done.stdout, has=printed)
        tm.that(done.stdout, has="loaded []")
        tm.that(done.stdout, has="under the limit True")

    @staticmethod
    def test_every_described_group_names_its_owner() -> None:
        """A group the help lists always has one owner to load."""
        owners = (*c.Infra.CLI_GROUP_OWNERS.values(), c.Infra.CLI_RUN_OWNER)
        tm.that(
            {owner.name for owner in owners}, eq=set(c.Infra.CLI_GROUP_DESCRIPTIONS)
        )
        for owner in owners:
            tm.that(callable(owner.load()), eq=True, msg=owner.name)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_run_preserves_child_arguments_and_status() -> None:
        """Keep child flags, literal variables and empty arguments intact."""
        result = u.Cli.run(
            [
                sys.executable,
                "-m",
                "flext_infra",
                "run",
                "--",
                sys.executable,
                "-c",
                (
                    "import os, sys; print(sys.argv[1:]); "
                    "sys.exit(37 if os.name == 'nt' or "
                    "os.getsid(0) != os.getpid() else 1)"
                ),
                "--help",
                "$HOME",
                "two words",
                "",
            ],
            m.Cli.RunRequest(check=False),
        )
        tm.that(result.value.exit_code, eq=37)
        tm.that(result.value.stdout.strip(), eq="['--help', '$HOME', 'two words', '']")

    @staticmethod
    def test_run_missing_command_never_logs_arguments(
        capsys: t.Tests.CaptureFixture[str],
    ) -> None:
        """A missing executable logs status 127 without the payload."""
        status = FlextInfraCli.infra_main([
            "run",
            "--",
            "flext-nonexistent-executable",
            "private-argument",
        ])
        tm.that(status, eq=c.Infra.PROCESS_COMMAND_NOT_FOUND_EXIT_CODE)
        captured = capsys.readouterr()
        tm.that(captured.err, has=c.LogLevel.CRITICAL.lower())
        tm.that("private-argument" in captured.err + captured.out, eq=False)

    @staticmethod
    def test_run_warns_outside_the_output_of_the_child(
        monkeypatch: t.Tests.MonkeyPatch, capsys: t.Tests.CaptureFixture[str]
    ) -> None:
        """A platform without kernel limits is reported on stderr only."""
        monkeypatch.setattr(sys, "platform", "freebsd14")
        tm.that(
            FlextInfraRunPlatform.scope(config.Infra.execution_budget), eq=list[str]()
        )
        captured = capsys.readouterr()
        tm.that(captured.out, eq="")
        tm.that(captured.err, has="Running without verified kernel resource limits")
