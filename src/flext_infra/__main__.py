"""Process entrypoint for the canonical centralized flext-infra CLI.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Sequence
from importlib.metadata import EntryPoint

from flext_cli import FlextCliUtilitiesCli

from flext_infra import c, settings


class FlextInfraMain:
    """Facade for the flext-infra CLI process entrypoint."""

    @staticmethod
    def infra_main(args: Sequence[str] | None = None) -> int:
        """Load and run the CLI, inside the profiler only when a run asks for it.

        Returns:
            The native CLI status.

        """
        command = (
            c.Infra.PROFILER_COMMAND
            if settings.Infra.profile
            else c.Infra.PROFILED_COMMAND
        )
        return int(EntryPoint(**command).load()(args))

    @classmethod
    def run(cls) -> None:
        """Run the sole facade-backed CLI as the whole process."""
        FlextCliUtilitiesCli.process_main(cls.infra_main)


if __name__ == "__main__":
    FlextInfraMain.run()


__all__: list[str] = ["FlextInfraMain"]
