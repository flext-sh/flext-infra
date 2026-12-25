"""Process entrypoint for the canonical centralized flext-infra CLI.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Sequence
from importlib.metadata import EntryPoint

from flext_infra import c, settings, u


class FlextInfraMain:
    """Facade for the flext-infra CLI process entrypoint."""

    @staticmethod
    def main(args: Sequence[str] | None = None) -> int:
        """Run the CLI, through the profiling launcher only when asked to.

        The selected route loads the CLI, so an admitted capture still measures
        its import and a plain run never loads the launcher.

        Returns:
            The native CLI status.

        """
        route = (
            c.Infra.PROFILE_LAUNCHER
            if settings.Infra.profile
            else c.Infra.PROFILED_COMMAND
        )
        return int(EntryPoint(**route).load()(args))

    @classmethod
    def run(cls) -> None:
        """Run the sole facade-backed CLI as the whole process."""
        u.Cli.process_main(cls.main)


if __name__ == "__main__":
    FlextInfraMain.run()
