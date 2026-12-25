"""Profile the infrastructure CLI and render focused pytest cProfile artifacts.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from importlib.metadata import EntryPoint
from pathlib import Path

from flext_infra import c, config, settings, u
from flext_infra._pytest import FlextInfraPytestClock
from flext_infra.validate import FlextInfraCProfileReport


class FlextInfraCprofileEntry:
    """Thin transport for the canonical cProfile report service."""

    @staticmethod
    def infra_main(args: Sequence[str] | None = None) -> int:
        """Admit the requested capture, then load and run the CLI inside it.

        Loading the CLI inside the capture measures its import as well. The
        process start selects this command only when the settings request a
        profile.

        Returns:
            The native CLI status.

        Raises:
            ValueError: If profiling has no destination.

        """
<<<<<<< 9664f19dbed5cc8c069d6e8c84a666c39db249cd
=======

        def dispatch() -> int:
            return int(EntryPoint(**c.Infra.PROFILED_COMMAND).load()(args))

>>>>>>> ed2c0eb8a0fcf25a2eea441679f353db989c8743
        output = settings.Infra.profile_output
        if output is None:
            msg = (
                "a profiled run requires FLEXT_INFRA_PROFILE_OUTPUT; if none was "
                "requested, this installed command is outdated: run make setup"
            )
            raise ValueError(msg)
        return FlextInfraPytestClock.profile_command(
            lambda: int(EntryPoint(**c.Infra.CLI_START_COMMANDS[False]).load()(args)),
            output,
            prepare_profile=FlextInfraCProfileReport.prepare_capture,
        )

    @staticmethod
    def main() -> int:
        """Dispatch focused or explicitly receipted profiles to the report owner.

        Returns:
            The resulting ``int``.

        Raises:
            ValueError: If the profile manifest has no repository owner.

        """
        report_root = Path.cwd().resolve() / ".reports" / "cprofile"
        profile_path = (
            Path(sys.argv[1]) if len(sys.argv) > 1 else report_root / "pytest.pstats"
        ).resolve()
        repository_root = u.Infra.nearest_project_root(
            Path.cwd().resolve(),
            profile_path,
        )
        if repository_root is None:
            msg = f"cProfile manifest owner is unresolved: {profile_path}"
            raise ValueError(msg)
        output_path = profile_path.with_suffix(".txt")
        policy = config.Infra.tooling.tools.pytest
        FlextInfraCProfileReport(
            repository_root=repository_root,
            profile=profile_path,
            output=output_path,
            sort=policy.profile_sort,
            limit=policy.profile_limit,
            run_receipt=(
                Path(sys.argv[2])
                if len(sys.argv) >= c.Infra.CPROFILE_RECEIPT_ARGUMENT_COUNT
                else None
            ),
        ).execute().unwrap()
        return 0


__all__: list[str] = ["FlextInfraCprofileEntry"]


if __name__ == "__main__":
    raise SystemExit(FlextInfraCprofileEntry.main())
