"""Process entrypoint for the canonical centralized flext-infra CLI.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

<<<<<<< 9664f19dbed5cc8c069d6e8c84a666c39db249cd
from importlib.metadata import EntryPoint

from flext_infra import c, settings, u
=======
from collections.abc import Sequence
from importlib.metadata import EntryPoint

from flext_cli import FlextCliUtilitiesCli

from flext_infra import c, settings
>>>>>>> ed2c0eb8a0fcf25a2eea441679f353db989c8743


class FlextInfraMain:
    """Facade for the flext-infra CLI process entrypoint."""

    @staticmethod
<<<<<<< 9664f19dbed5cc8c069d6e8c84a666c39db249cd
    def infra_main() -> int:
        """Start the CLI; the profiler loads only when the settings request it.
=======
    def infra_main(args: Sequence[str] | None = None) -> int:
        """Load and run the CLI, inside the profiler only when a run asks for it.
>>>>>>> ed2c0eb8a0fcf25a2eea441679f353db989c8743

        Returns:
            The native CLI status.

        """
<<<<<<< 9664f19dbed5cc8c069d6e8c84a666c39db249cd
        command = c.Infra.CLI_START_COMMANDS[settings.Infra.profile]
        return int(EntryPoint(**command).load()())
=======
        command = (
            c.Infra.PROFILER_COMMAND
            if settings.Infra.profile
            else c.Infra.PROFILED_COMMAND
        )
        return int(EntryPoint(**command).load()(args))
>>>>>>> ed2c0eb8a0fcf25a2eea441679f353db989c8743

    @classmethod
    def run(cls) -> None:
        """Run the sole facade-backed CLI as the whole process."""
<<<<<<< 9664f19dbed5cc8c069d6e8c84a666c39db249cd
        u.Cli.process_main(cls.infra_main)
=======
        FlextCliUtilitiesCli.process_main(cls.infra_main)
>>>>>>> ed2c0eb8a0fcf25a2eea441679f353db989c8743


if __name__ == "__main__":
    FlextInfraMain.run()


__all__: list[str] = ["FlextInfraMain"]
