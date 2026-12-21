"""Native CLI profiling preserves current evidence across SIGTERM handlers.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import cProfile
import io
import pstats
import signal
import sys
from pathlib import Path

import flext_infra
from flext_infra import FlextInfraFlextInfraPytest
from tests import c, m, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraCProfileInterruption:
    """Exercise publication and continuation through real Python processes."""

    @staticmethod
    def test_sigterm_cleanup_preserves_replaced_staging_identity(
        tmp_path: Path,
    ) -> None:
        """Keep the handler failure primary without deleting a new cleanup inode."""
        output = tmp_path / "profile.pstats"
        script = (
            c.Infra.PYTEST_PROFILE_BOOTSTRAP + "import os, signal\n"
            "from flext_tests import tm\n"
            "output = Path(sys.argv[1])\n"
            "sum(range(3))\n"
            "clock.FlextInfraPytestClock.publish_profile(profile, output)\n"
            "before = output.read_bytes()\n"
            "staging = []\n"
            "def native(signum, frame):\n"
            "    raise RuntimeError('original native failure')\n"
            "signal.signal(signal.SIGTERM, native)\n"
            "clock.FlextInfraPytestClock.register_signal_checkpoint(profile, output)\n"
            "def interrupt(name, arguments):\n"
            "    if name == 'tempfile.mkstemp':\n"
            "        staging.append(Path(arguments[0]))\n"
            "    if name == 'marshal.dumps':\n"
            "        staging[0].rename(staging[0].with_suffix('.retained'))\n"
            "        staging[0].write_bytes(b'foreign inode')\n"
            "        os.kill(os.getpid(), signal.SIGTERM)\n"
            "sys.addaudithook(interrupt)\n"
            "try:\n"
            "    clock.FlextInfraPytestClock.publish_profile(profile, output)\n"
            "except RuntimeError as failure:\n"
            "    assert str(failure) == 'original native failure'\n"
            "    assert 'profile staging cleanup failed' "
            "in '\\n'.join(failure.__notes__)\n"
            "else:\n"
            "    tm.reject('native failure was lost')\n"
            "assert len(staging) == 1, staging\n"
            "assert staging[0].read_bytes() == b'foreign inode'\n"
            "assert output.read_bytes() == before\n"
        )
        result = tm.ok(
            u.Cli.run(
                (sys.executable, "-c", script, str(output)),
                m.Cli.RunRequest(check=False, cwd=tmp_path),
            )
        )
        tm.ok(u.Cli.process_succeeded(result.outcome), msg=result.stderr)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("status", [0, 7])
    def test_public_command_retains_status_and_profile(
        tmp_path: Path, status: int
    ) -> None:
        """The flat public owner publishes readable invocation-owned evidence."""
        output = tmp_path / "command.pstats"
        tm.that(
            FlextInfraFlextInfraPytest.profile_command(lambda: status, output),
            eq=status,
        )
        tm.that(
            pstats.Stats(str(output)).get_stats_profile().func_profiles,
            truth=True,
        )
        retained = tuple(tmp_path.glob("command-*.pstats"))
        tm.that(len(retained), eq=1)
        tm.ok(retained[0].samefile(output))

    @staticmethod
    def test_public_command_preserves_first_exception(tmp_path: Path) -> None:
        """A destination occupied at publication cannot replace the command failure."""
        failure = RuntimeError("command failed")
        occupied = tmp_path / "command.pstats"
        occupied.mkdir()

        def command() -> int:
            raise failure

        with flext_infra.FlextInfraTestRunner.nodes.raises(RuntimeError) as raised:
            FlextInfraFlextInfraPytest.profile_command(command, occupied)
        tm.ok(raised.value is failure)
        tm.that(
            "\n".join(failure.__notes__),
            has=[
                "profile finalization failed",
                "previous profile artifact is not a regular file",
            ],
        )
        tm.ok(occupied.is_dir())

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.usefixtures("profiling_enabled")
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "handler", ["default", "raise", "return", "ignore", "module"]
    )
    def test_cli_termination_replaces_stale_report_and_preserves_previous_run(
        profile_cli_project: Path,
        handler: str,
    ) -> None:
        """The report path follows interrupted work without hiding native SIGTERM."""
        reports = profile_cli_project / c.Infra.REPORTS_DIR_NAME
        reports.mkdir()
        output = reports / "profile.pstats"
        previous_profile = cProfile.Profile()
        previous_profile.runcall(sum, range(3))
        previous_profile.dump_stats(str(output))
        original = output.read_bytes()
        consumer = (
            "import os, runpy, signal, sys\n"
            "def prior_handler(signum, frame):\n"
            + (
                "    raise RuntimeError('native handler failure')\n"
                if handler == "raise"
                else "    return\n"
            )
            + (
                "signal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
                if handler == "ignore"
                else "signal.signal(signal.SIGTERM, prior_handler)\n"
                if handler not in {"default", "module"}
                else ""
            )
            + "def terminate_import(event, arguments):\n"
            "    if event == 'exec' and arguments[0].co_filename.endswith(\n"
            "        '/flext_infra/cli.py'\n"
            "    ):\n"
            "        os.kill(os.getpid(), signal.SIGTERM)\n"
            "sys.addaudithook(terminate_import)\n"
            "os.environ['FLEXT_INFRA_PROFILE_OUTPUT'] = sys.argv[1]\n"
            "sys.argv = ['flext_infra', '--help']\n"
            + (
                "runpy.run_module('flext_infra', run_name='__main__')\n"
                if handler == "module"
                else "from flext_infra import FlextInfraFlextInfraCprofile\n"
                "sys.exit(FlextInfraFlextInfraCprofile.infra_main())\n"
            )
        )
        terminated = tm.ok(
            u.Cli.run(
                (sys.executable, "-c", consumer, str(output)),
                m.Cli.RunRequest(check=False, cwd=profile_cli_project),
            )
        )
        expected = {
            "default": -signal.SIGTERM,
            "module": c.Cli.SIGNAL_EXIT_OFFSET + signal.SIGTERM,
            "raise": 1,
            "return": 0,
            "ignore": 0,
        }
        tm.that(
            terminated.outcome.raw_return_code,
            eq=expected[handler],
            msg=terminated.stderr,
        )
        tm.fail(terminated.outcome.timed_out)
        tm.that(terminated.stderr, has="terminate_import")
        checkpoints = tuple(reports.glob("profile-*.checkpoint.pstats"))
        previous = tuple(reports.glob("profile.previous-*.checkpoint.pstats"))
        tm.that(len(checkpoints), eq=1)
        tm.that(len(previous), eq=1)
        tm.that(previous[0].read_bytes(), eq=original)
        tm.that(output.read_bytes(), ne=original)
        tm.that(checkpoints[0].samefile(output), eq=handler == "default")
        rendered = io.StringIO()
        measured = pstats.Stats(str(output), stream=rendered)
        measured.print_stats("importlib")
        tm.that(rendered.getvalue(), has="import_module")
        for retained in reports.glob("*.pstats"):
            tm.that(
                pstats.Stats(str(retained)).get_stats_profile().func_profiles,
                truth=True,
            )
        if handler == "raise":
            tm.that(terminated.stderr, has="RuntimeError: native handler failure")
            tm.that(terminated.stderr, lacks="FileExistsError")
        elif handler in {"return", "ignore"}:
            rendered.truncate(0)
            rendered.seek(0)
            measured.print_stats(r"/flext_infra/services/cli_dispatch\.py:\d+\(main\)")
            tm.that(rendered.getvalue(), has="(main)")
        if handler != "default":
            completed = tuple(
                path
                for path in reports.glob("profile-*.pstats")
                if path != checkpoints[0]
            )
            final_previous = tuple(
                path
                for path in reports.glob("profile.previous-*.pstats")
                if path != previous[0]
            )
            tm.that(len(completed), eq=1)
            tm.that(len(final_previous), eq=1)
            tm.ok(completed[0].samefile(output))
            tm.ok(final_previous[0].samefile(checkpoints[0]))
