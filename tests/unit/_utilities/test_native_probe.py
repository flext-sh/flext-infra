"""Behavior of the native probe: the child status alone decides success.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from pathlib import Path

from tests import m, tm, u


class TestsFlextInfraUtilitiesNativeProbe:
    @staticmethod
    def test_successful_child_with_stderr_diagnostic_succeeds(tmp_path: Path) -> None:
        """A zero exit succeeds and keeps the stderr diagnostic it wrote."""
        probed = tm.ok(
            u.Infra.native_probe(
                (
                    sys.executable,
                    "-c",
                    "import sys; sys.stderr.write('warning: deprecated'); print('ok')",
                ),
                m.Cli.RunRequest(check=False, cwd=tmp_path),
            )
        )
        tm.that(u.Cli.process_succeeded(probed.outcome), eq=True)
        tm.that(probed.stdout.strip(), eq="ok")
        tm.that(probed.stderr, eq="warning: deprecated")

    @staticmethod
    def test_failed_child_fails_with_its_stderr(tmp_path: Path) -> None:
        """A non-zero exit fails and carries the child's stderr."""
        probed = u.Infra.native_probe(
            (
                sys.executable,
                "-c",
                "import sys; sys.stderr.write('refused'); sys.exit(3)",
            ),
            m.Cli.RunRequest(check=False, cwd=tmp_path),
        )
        tm.fail(probed, has="refused")

    @staticmethod
    def test_failed_silent_child_fails_with_its_stdout(tmp_path: Path) -> None:
        """A non-zero exit without stderr carries the child's stdout."""
        probed = u.Infra.native_probe(
            (sys.executable, "-c", "import sys; print('why'); sys.exit(2)"),
            m.Cli.RunRequest(check=False, cwd=tmp_path),
        )
        tm.fail(probed, has="why")
