"""Execute a foreground command under the host budget.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import shutil
from collections.abc import Callable
from dataclasses import dataclass

from flext_cli import FlextCliUtilities

from flext_infra import c, config, p
from flext_infra._utilities import FlextInfraUtilitiesExecutionBudget


@dataclass(frozen=True, slots=True)
class FlextInfraRunService:
    """Delegate resource enforcement through the injected platform port."""

    scope: Callable[[p.Infra.ExecutionBudgetSpec], list[str]]

    def execute(self, command: list[str]) -> int:
        """Inherit terminal and working directory without logging payload arguments.

        Returns:
            The command status using shell conventions for missing tools and signals.

        """
        if not shutil.which(command[0]):
            FlextCliUtilities.fatal("Command not found or not executable")
            return c.Infra.PROCESS_COMMAND_NOT_FOUND_EXIT_CODE
        prefix = self.scope(config.Infra.execution_budget)
        FlextInfraUtilitiesExecutionBudget.apply_verb_budget()
        started = FlextCliUtilities.Cli.process_start(
            [*prefix, *command],
            capture=False,
            start_new_session=False,
        )
        if started.failure:
            FlextCliUtilities.fatal("Cannot launch foreground command")
            return 1
        status = started.value.wait()
        if status.failure:
            FlextCliUtilities.fatal(f"Cannot wait for command: {status.error}")
            return 1
        code = status.value
        if code:
            FlextCliUtilities.fatal(f"Command exited with status {code}")
        return code if code >= 0 else c.Infra.PROCESS_SIGNAL_EXIT_OFFSET - code


__all__: list[str] = ["FlextInfraRunService"]
