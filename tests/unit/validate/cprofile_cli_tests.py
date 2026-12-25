"""Real CLI startup and profile-publication failure contracts.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import io
import pstats
import sys
from pathlib import Path

from tests import FlextInfraTestRunner, c, m, t, tm, u

pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraCProfileCli:
    """Exercise native CLI processes independently of report rendering."""

    @staticmethod
    def test_an_ordinary_run_never_loads_the_profiler(
        profile_cli_project: Path,
    ) -> None:
        """The declared console command pays for the profiler only on request."""
        consumer = (
            "import atexit, sys\n"
            "from importlib.metadata import entry_points\n"
            "names = ('cProfile', 'flext_infra.cprofile', 'flext_infra._cprofile')\n"
            "atexit.register(lambda: print(\n"
            "    'loaded', [name for name in names if name in sys.modules],\n"
            "    file=sys.stderr))\n"
            "(script,) = entry_points(group='console_scripts', name='flext-infra')\n"
            "sys.argv = ['flext-infra', '--help']\n"
            "sys.exit(script.load()())\n"
        )
        ran = tm.ok(
            u.Cli.run(
                (sys.executable, "-c", consumer),
                m.Cli.RunRequest(
                    cwd=profile_cli_project,
                    remove_env_keys=(
                        "FLEXT_INFRA_PROFILE",
                        "FLEXT_INFRA_PROFILE_OUTPUT",
                    ),
                ),
            )
        )
        tm.that(ran.stderr, has="loaded []")

    @staticmethod
    def test_an_outdated_installed_command_names_its_repair(
        profile_cli_project: Path,
    ) -> None:
        """The command of an older installation opens the profiler directly."""
        module, _, target = c.Infra.PROFILER_COMMAND["value"].partition(":")
        consumer = (
            f"from {module} import {target.partition('.')[0]} as owner\n"
            "owner.infra_main(['--help'])"
        )
        ran = tm.ok(
            u.Cli.run(
                (sys.executable, "-c", consumer),
                m.Cli.RunRequest(
                    check=False,
                    cwd=profile_cli_project,
                    remove_env_keys=(
                        "FLEXT_INFRA_PROFILE",
                        "FLEXT_INFRA_PROFILE_OUTPUT",
                    ),
                ),
            )
        )
        tm.fail(u.Cli.process_succeeded(ran.outcome))
        tm.that(ran.stderr, has="run make setup")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.usefixtures("profiling_enabled")
    def test_cli_profiles_retain_each_run_and_measure_startup(
        profile_cli_project: Path,
    ) -> None:
        """Repeated public CLI launches preserve raw runs including CLI imports."""
        output = profile_cli_project / c.Infra.REPORTS_DIR_NAME / "profile.pstats"
        original: bytes | None = None
        for _ in range(2):
            tm.ok(
                u.Cli.run(
                    (sys.executable, "-m", "flext_infra", "--help"),
                    m.Cli.RunRequest(
                        cwd=profile_cli_project,
                        env={"FLEXT_INFRA_PROFILE_OUTPUT": str(output)},
                    ),
                ).map(lambda _: True)
            )
            profiles = sorted(output.parent.glob("profile-*.pstats"))
            if original is None:
                tm.that(len(profiles), eq=1)
                original = profiles[0].read_bytes()
            else:
                tm.that(len(profiles), eq=2)
                tm.ok(original in (path.read_bytes() for path in profiles))
                previous = tuple(output.parent.glob("profile.previous-*.pstats"))
                tm.that(len(previous), eq=1)
                tm.that(previous[0].read_bytes(), eq=original)
            tm.that(
                output.read_bytes() in (path.read_bytes() for path in profiles), eq=True
            )
            for profile in profiles:
                rendered = io.StringIO()
                pstats.Stats(str(profile), stream=rendered).print_stats(
                    r"/flext_infra/cli\.py:\d+\(<module>\)"
                )
                tm.that(rendered.getvalue(), has="(<module>)")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.usefixtures("profiling_enabled")
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "arguments",
        [("--help",), ("validate", "cprofile-report", "--invalid-profile-option")],
    )
    def test_profile_publication_failure_preserves_the_native_cli_status(
        profile_cli_project: Path, arguments: t.StrTuple
    ) -> None:
        """A destination failing at publication cannot replace the CLI status.

        The entrypoint admits the destination parent before the command runs;
        a destination occupied by a directory fails only when publishing.
        """
        occupied = profile_cli_project / c.Infra.REPORTS_DIR_NAME / "occupied.pstats"
        occupied.mkdir(parents=True)
        reference = tm.ok(
            u.Cli.run(
                (sys.executable, "-m", "flext_infra", *arguments),
                m.Cli.RunRequest(
                    check=False,
                    cwd=profile_cli_project,
                    remove_env_keys=(
                        "FLEXT_INFRA_PROFILE",
                        "FLEXT_INFRA_PROFILE_OUTPUT",
                    ),
                ),
            )
        )
        profiled = tm.ok(
            u.Cli.run(
                (sys.executable, "-m", "flext_infra", *arguments),
                m.Cli.RunRequest(
                    check=False,
                    cwd=profile_cli_project,
                    env={"FLEXT_INFRA_PROFILE_OUTPUT": str(occupied)},
                ),
            )
        )
        tm.that(profiled.stdout, eq=reference.stdout)
        tm.that(profiled.stderr, has="previous profile artifact is not a regular file")
        if u.Cli.process_succeeded(reference.outcome):
            tm.fail(u.Cli.process_succeeded(profiled.outcome))
        else:
            tm.that(
                profiled.outcome.raw_return_code, eq=reference.outcome.raw_return_code
            )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.usefixtures("profiling_enabled")
    def test_profile_publication_failure_keeps_the_original_cli_exception(
        profile_cli_project: Path,
    ) -> None:
        """A closed native stdout raises first; a real flush failure remains a note."""
        occupied = profile_cli_project / c.Infra.REPORTS_DIR_NAME / "occupied.pstats"
        occupied.mkdir(parents=True)
        consumer = (
            "import runpy, sys\n"
            "from flext_cli import cli\n"
            "from flext_infra import FlextInfraCli\n"
            "sys.stdout.close()\n"
            "module = sys.argv[1]\n"
            "sys.argv = sys.argv[1:]\n"
            "runpy.run_module(module, run_name='__main__')\n"
        )
        reference = tm.ok(
            u.Cli.run(
                (sys.executable, "-c", consumer, "flext_infra", "--help"),
                m.Cli.RunRequest(
                    check=False,
                    cwd=profile_cli_project,
                    remove_env_keys=(
                        "FLEXT_INFRA_PROFILE",
                        "FLEXT_INFRA_PROFILE_OUTPUT",
                    ),
                ),
            )
        )
        profiled = tm.ok(
            u.Cli.run(
                (sys.executable, "-c", consumer, "flext_infra", "--help"),
                m.Cli.RunRequest(
                    check=False,
                    cwd=profile_cli_project,
                    env={"FLEXT_INFRA_PROFILE_OUTPUT": str(occupied)},
                ),
            )
        )
        tm.fail(u.Cli.process_succeeded(reference.outcome))
        tm.that(
            profiled.outcome.raw_return_code,
            eq=reference.outcome.raw_return_code,
            msg=reference.stderr + profiled.stderr,
        )
        tm.that(reference.stderr, lacks="KeyboardInterrupt")
        for executed in (reference, profiled):
            tm.fail(executed.outcome.timed_out)
            tm.that(executed.outcome.forwarded_signal, eq=None)
        tm.that(reference.stderr, has="ValueError: I/O operation on closed file.")
        primary_trace, secondary_trace = profiled.stderr.split(
            "profile finalization failed:\n", maxsplit=1
        )
        tm.that(primary_trace, has="ValueError: I/O operation on closed file.")
        tm.that(primary_trace, lacks="previous profile artifact")
        tm.that(secondary_trace, has="previous profile artifact is not a regular file")
        tm.that(secondary_trace, lacks="ValueError: I/O operation on closed file.")
