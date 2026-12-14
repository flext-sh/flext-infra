"""Execute a foreground command under the host budget.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import os
import shutil
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from flext_infra import c, config, u

if TYPE_CHECKING:
    from flext_infra import p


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
            if shutil.which(command[0], mode=os.F_OK):
                u.fatal("Command is not executable")
                return c.Infra.PROCESS_COMMAND_DENIED_EXIT_CODE
            u.fatal("Command not found")
            return c.Infra.PROCESS_COMMAND_NOT_FOUND_EXIT_CODE
        prefix = self.scope(config.Infra.execution_budget)
        u.Infra.apply_verb_budget()
        started = u.Cli.process_start(
            [*prefix, *command],
            capture=False,
            start_new_session=False,
        )
        if started.failure:
            u.fatal("Cannot launch foreground command")
            return 1
        while True:
            try:
                status = started.value.wait()
                break
            except KeyboardInterrupt:
                # The terminal already signalled the child in our foreground group.
                continue
        if status.failure:
            u.fatal(f"Cannot wait for command: {status.error}")
            return 1
        code = status.value
        if code:
            u.fatal(f"Command exited with status {code}")
        return code if code >= 0 else c.Infra.PROCESS_SIGNAL_EXIT_OFFSET - code
