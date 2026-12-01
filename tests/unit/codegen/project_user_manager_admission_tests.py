"""Host admission names an unreachable systemd user manager as the cause.

Each scenario renders a real generated Makefile and runs ``make help`` with a
fake ``systemd-run`` first on ``PATH``, so the admission wrapper meets the
host condition under test through its public Make entry point.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
from pathlib import Path

from flext_infra import config
from tests import c, tm, u

pytestmark = c.Tests.MARK.slow

_FAKE_SYSTEMD_RUN = """#!/bin/sh
if [ -n "$FAKE_SYSTEMD_RUN_MARKER" ]; then : > "$FAKE_SYSTEMD_RUN_MARKER"; fi
if [ -n "$FAKE_SYSTEMD_RUN_FAIL" ]; then echo "$FAKE_SYSTEMD_RUN_FAIL" >&2; exit 1; fi
while [ "$#" -gt 0 ] && [ "$1" != "--" ]; do shift; done
shift
exec "$@"
"""


class TestsFlextInfraCodegenUserManagerAdmission:
    """The admission wrapper probes the user manager before adopting it."""

    @staticmethod
    def _run_help(tmp_path: Path, env: dict[str, str]) -> tuple[int, str]:
        root, _ = u.Tests.render_make_environment(
            tmp_path, c.Infra.MakeProfile.STANDALONE
        )
        fake_bin = tmp_path / "fake-bin"
        fake_bin.mkdir()
        fake = fake_bin / "systemd-run"
        fake.write_text(_FAKE_SYSTEMD_RUN, encoding="utf-8")
        fake.chmod(0o755)
        path = f"{fake_bin}{os.pathsep}{os.environ['PATH']}"
        process = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "help"],
                cwd=root,
                env={"PATH": path, **env},
            )
        )
        return (0 if u.Cli.process_succeeded(process.outcome) else 1), process.stderr

    @staticmethod
    @c.Tests.MARK.parametrize(
        "cause",
        [
            "Failed to connect to bus: No medium found",
            "Failed to connect to bus: $HOME \"quoted\" 'single' $(oops)",
        ],
    )
    def test_unreachable_user_manager_fails_with_its_cause(
        tmp_path: Path, cause: str
    ) -> None:
        """A bus failure is reported verbatim instead of a misleading error."""
        status, stderr = TestsFlextInfraCodegenUserManagerAdmission._run_help(
            tmp_path, {"FAKE_SYSTEMD_RUN_FAIL": cause}
        )
        tm.that(status, eq=1)
        tm.that(stderr, has=f"reachable systemd user manager: {cause}")
        tm.that(stderr, lacks="Cannot resolve physical GNU Make")

    @staticmethod
    def test_reachable_user_manager_runs_the_verb(tmp_path: Path) -> None:
        """A working user manager keeps the verb admitted."""
        status, stderr = TestsFlextInfraCodegenUserManagerAdmission._run_help(
            tmp_path, {}
        )
        tm.that(stderr, lacks="reachable systemd user manager")
        tm.that(status, eq=0)

    @staticmethod
    def test_ci_never_probes_the_user_manager(tmp_path: Path) -> None:
        """CI skips host admission, so the probe never runs."""
        marker = tmp_path / "probed"
        ci = config.Infra.codegen.make.ci
        TestsFlextInfraCodegenUserManagerAdmission._run_help(
            tmp_path,
            {ci.variable: ci.value, "FAKE_SYSTEMD_RUN_MARKER": str(marker)},
        )
        tm.that(marker.exists(), eq=False)
