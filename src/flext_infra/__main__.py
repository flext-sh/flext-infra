"""Process entrypoint for the canonical centralized flext-infra CLI.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from importlib.metadata import EntryPoint

from flext_infra import c, settings, u


class FlextInfraMain:
    """Facade for the flext-infra CLI process entrypoint."""

    @staticmethod
    def infra_main() -> int:
        """Start the CLI; the profiler loads only when the settings request it.

        Returns:
            The native CLI status.

        """
        command = c.Infra.CLI_START_COMMANDS[settings.Infra.profile]
        return int(EntryPoint(**command).load()())

    @classmethod
    def run(cls) -> None:
        """Run the sole facade-backed CLI as the whole process."""
        u.Cli.process_main(cls.infra_main)


if __name__ == "__main__":
    FlextInfraMain.run()
