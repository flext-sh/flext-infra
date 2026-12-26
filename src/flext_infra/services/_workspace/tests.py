"""CLI boundary for workspace test modes.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING

from flext_infra import c, config, infra, m, p, r, u

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence


class FlextInfraWorkspaceTestRoutes:
    """Dispatch typed test requests and report the native suite status."""

    @staticmethod
    def _admit(
        params: p.Infra.WorkspaceTestsRequest,
        execution_mode: c.Infra.PytestExecutionMode,
        verb: str,
        policies: Sequence[p.Infra.PytestConfig],
        execute: Callable[[], p.Result[int]],
    ) -> p.Result[int]:
        """Run the prepared suites under their elected admission budget.

        Returns:
            The original native suite result.

        """
        selected = bool(params.tests)
        budget = u.Infra.gate_admission_suite_budget(
            execution_mode,
            policies,
            selected=selected,
        )
        with u.Infra.gate_admitted_tests(
            verb,
            params.repository_root,
            budget,
            selection=selected,
        ) as ticket:
            completed = execute()
        if (
            execution_mode is c.Infra.PytestExecutionMode.FULL
            and ticket is not None
            and completed.success
            and completed.value == 0
        ):
            u.Infra.gate_repeat_record(ticket)
        return completed

    @classmethod
    def _tests(
        cls,
        params: p.Infra.WorkspaceTestsRequest,
        execution_mode: c.Infra.PytestExecutionMode,
        verb: str,
    ) -> p.Cli.ErasedCommandResult:
        """Preserve the first native test status at the CLI boundary.

        Returns:
            The successful suite result or its original failure.

        """
        if execution_mode is c.Infra.PytestExecutionMode.FULL:
            u.Infra.gate_repeat_refuse(
                verb,
                params.repository_root,
                config.Infra.gate_admission.repeat.tests_full,
            )
        completed = infra.workspace_tests(
            params,
            execution_mode=execution_mode,
            admit=partial(cls._admit, params, execution_mode, verb),
        )
        if completed.failure:
            return r[int].from_failure(completed)
        if completed.value:
            u.Cli.framework_exit(completed.value)
        return completed

    @classmethod
    def routes(cls) -> tuple[p.Cli.ResultCommandRoute, ...]:
        """Bind each test mode to the typed workspace route builder.

        Returns:
            The three ordered test routes.

        """
        mode = c.Infra.PytestExecutionMode
        return u.Infra.result_routes(
            tuple(
                (
                    verb,
                    description,
                    m.Infra.WorkspaceTestsRequest,
                    partial(cls._tests, execution_mode=execution_mode, verb=verb),
                    None,
                )
                for execution_mode, verb, description in (
                    (
                        mode.GLOBAL_INCREMENTAL,
                        c.Infra.VERB_TEST,
                        "Run native persistent incremental tests",
                    ),
                    (
                        mode.FULL,
                        c.Infra.VERB_TEST_FULL,
                        (
                            "Run the complete selected tests once and record them in "
                            "Testmon"
                        ),
                    ),
                    (
                        mode.HARNESS,
                        c.Infra.VERB_TEST_HARNESS,
                        "Run only the harness gate tests under their harness",
                    ),
                )
            )
        )


__all__: list[str] = ["FlextInfraWorkspaceTestRoutes"]
