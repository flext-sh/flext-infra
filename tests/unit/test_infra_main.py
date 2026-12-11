"""Tests for the centralized flext_infra CLI entrypoint.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from flext_infra import FlextInfraCli
from tests import c, m, p, t, tm, u


@c.Tests.MARK.usefixtures("restore_logging")
class TestsFlextInfraInfraMain:
    """Behavior contract for test_infra_main."""

    @staticmethod
    @c.Tests.MARK.parametrize(
        ("args", "status", "message"),
        [
            u.Tests.param([], 1, "missing command group", id="no-args"),
            u.Tests.param(["--help"], 0, None, id="help"),
            u.Tests.param(
                ["unknown"], 1, "unknown group 'unknown'", id="unknown-group"
            ),
            u.Tests.param(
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
        for group in ("check", "codegen", "docs", "refactor", "workspace"):
            tm.that(out, has=group)
