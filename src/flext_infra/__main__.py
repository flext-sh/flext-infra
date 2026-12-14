"""Process entrypoint for the canonical centralized flext-infra CLI.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from pathlib import Path

from flext_cli.help_projection import FlextCliHelpProjection

import flext_infra


class FlextInfraMain:
    """Facade for the flext-infra CLI process entrypoint."""

    @staticmethod
    def render_help() -> bool:
        """Render static help only in the default process environment.

        Returns:
            Whether the command has already completed.

        """
        return FlextCliHelpProjection.emit(
            Path(__file__).with_name("cli-help.json"),
            sys.argv[1:],
            dynamic_prefixes=("FLEXT_", "_FLEXT_INFRA_COMPLETE", "GITHUB_ACTIONS"),
        )

    @staticmethod
    def dispatch() -> int:
        """Run the installed script with its native exit contract.

        Returns:
            The command status.

        """
        if FlextInfraMain.render_help():
            return 0
        return flext_infra.FlextInfraCli.infra_main()

    @staticmethod
    def run() -> None:
        """Run the sole facade-backed CLI as the whole process."""
        if not FlextInfraMain.render_help():
            flext_infra.u.Cli.process_main(flext_infra.FlextInfraCli.infra_main)


if __name__ == "__main__":
    FlextInfraMain.run()
