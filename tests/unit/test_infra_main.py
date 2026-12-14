"""Tests for the centralized flext_infra CLI entrypoint.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from pathlib import Path

import flext_infra
from flext_infra import FlextInfraCli
from tests import c, m, p, t, tm, u


@flext_infra.FlextInfraTestRunner.nodes.mark.usefixtures("restore_logging")
class TestsFlextInfraInfraMain:
    """Behavior contract for test_infra_main."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("args", "status", "message"),
        [
            flext_infra.FlextInfraTestRunner.nodes.param(
                ["run", "--help"], 0, None, id="run-help"
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                ["run", "--"], 1, "expected -- COMMAND", id="run-empty"
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                ["run", "ls"], 1, "expected -- COMMAND", id="run-missing-separator"
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                [], 1, "missing command group", id="no-args"
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                ["--help"], 0, None, id="help"
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                ["unknown"], 1, "unknown group 'unknown'", id="unknown-group"
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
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
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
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
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.skipif(
        sys.platform == "win32", reason="POSIX signals"
    )
    def test_run_preserves_handled_interrupt_status() -> None:
        """Signal only the isolated runner while its child exits deliberately."""
        child = (
            "import os, signal, sys; "
            "os.kill(int(sys.argv[1]), signal.SIGINT); sys.exit(37)"
        )
        runner = (
            "import os, sys; from flext_infra import FlextInfraCli; "
            "sys.exit(FlextInfraCli.infra_main(['run', '--', sys.executable, "
            "'-c', sys.argv[1], str(os.getpid())]))"
        )
        result = u.Cli.run(
            [sys.executable, "-c", runner, child],
            m.Cli.RunRequest(check=False),
        )
        tm.that(result.value.exit_code, eq=37)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.skipif(
        sys.platform == "win32", reason="POSIX executable mode"
    )
    def test_run_non_executable_command(tmp_path: Path) -> None:
        """An existing non-executable file has shell status 126."""
        command = tmp_path / "denied"
        command.touch(mode=0o600)
        status = FlextInfraCli.infra_main(["run", "--", str(command)])
        tm.that(status, eq=126)

    @staticmethod
    def test_run_missing_command_never_logs_arguments(
        capsys: t.Tests.CaptureFixture[str],
    ) -> None:
        """A missing executable reports status 127 without the payload."""
        status = FlextInfraCli.infra_main([
            "run",
            "--",
            "flext-nonexistent-executable",
            "private-argument",
        ])
        tm.that(status, eq=c.Infra.PROCESS_COMMAND_NOT_FOUND_EXIT_CODE)
        captured = capsys.readouterr()
        tm.that("private-argument" in captured.err + captured.out, eq=False)
