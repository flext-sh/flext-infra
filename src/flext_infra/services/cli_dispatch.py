"""Public command dispatch for the composed flext-infra CLI.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from collections.abc import Sequence
from typing import TYPE_CHECKING, ClassVar

from flext_cli.services import FlextCliCli, FlextCliFormatters

from flext_infra import c, r, u
from flext_infra.services import FlextInfraCliRouteService
from flext_infra.services.run import FlextInfraRunService
from flext_infra.services.run_platform import FlextInfraRunPlatform

if TYPE_CHECKING:
    from flext_infra import p


class FlextInfraCliDispatchService(
    FlextInfraCliRouteService, FlextCliCli, FlextCliFormatters
):
    """Dispatch public command groups through their typed route models."""

    app_name: ClassVar[str] = "flext-infra"
    help_flags: ClassVar[frozenset[str]] = frozenset({"-h", "--help"})
    shared_bool_flags: ClassVar[frozenset[str]] = c.Infra.SHARED_BOOL_FLAGS
    shared_value_flags: ClassVar[frozenset[str]] = c.Infra.SHARED_VALUE_FLAGS

    def main(self, args: Sequence[str] | None = None) -> int:
        """Run the centralized dispatcher.

        Returns:
            The resulting ``int``.

        """
        u.ensure_structlog_configured()
        cli_args = list(args) if args is not None else sys.argv[1:]
        if not cli_args:
            self.print_help()
            return self.finalize_result(
                r.fail(
                    "missing command group",
                    error_code=c.ErrorCode.VALIDATION_ERROR,
                ),
            )
        if cli_args[0] in self.help_flags:
            self.print_help()
            return 0
        group, group_args = cli_args[0], cli_args[1:]
        if group not in c.Infra.CLI_GROUP_DESCRIPTIONS:
            self.print_help()
            return self.finalize_result(
                r.fail(
                    f"unknown group '{group}'",
                    error_code=c.ErrorCode.VALIDATION_ERROR,
                ),
            )
        if group == c.Infra.CLI_GROUP_RUN:
            return self.run_command(group_args)
        return self.run_group(group, group_args)

    def run_command(self, args: list[str]) -> int:
        """Pass the payload through without parsing child options.

        Returns:
            The command status or an input error.

        """
        usage = "Usage: flext-infra run -- COMMAND [ARG...]"
        if len(args) == 1 and args[0] in self.help_flags:
            self.display_message(usage, c.Cli.MessageTypes.INFO)
            return 0
        if args[:1] != ["--"] or not args[1:] or not args[1]:
            self.display_message(usage, c.Cli.MessageTypes.INFO)
            return self.finalize_result(
                r.fail("expected -- COMMAND", error_code=c.ErrorCode.VALIDATION_ERROR)
            )
        return FlextInfraRunService(scope=FlextInfraRunPlatform.scope).execute(args[1:])

    def print_help(self) -> None:
        """Display the canonical command groups."""
        self.display_message(
            "Usage: flext-infra <group> [subcommand] [args...]",
            c.Cli.MessageTypes.INFO,
        )
        self.display_message("Groups", c.Cli.MessageTypes.INFO)
        for group in sorted(c.Infra.CLI_GROUP_DESCRIPTIONS):
            self.display_message(
                f"  {group:<16}{c.Infra.CLI_GROUP_DESCRIPTIONS[group]}",
                c.Cli.MessageTypes.INFO,
            )

    def normalize_group_args(self, args: Sequence[str]) -> list[str]:
        """Normalize group arguments.

        Returns:
            The resulting ``list[str]``.

        """
        return u.Cli.reorder_prefixed_options(
            args,
            bool_options=tuple(self.shared_bool_flags),
            value_options=tuple(self.shared_value_flags),
        )

    def register_group_commands(
        self, group: str, app: p.Cli.Application, *, command: str | None = None
    ) -> None:
        """Register one group's command routes."""
        self.register_result_routes(app, self.route_table_for(group, command=command))

    def run_group(self, group: str, args: Sequence[str]) -> int:
        """Execute one registered flext-cli command group.

        Returns:
            The resulting ``int``.

        """
        app = self.create_app_with_common_params(
            name=f"{self.app_name} {group}",
            help_text=c.Infra.CLI_GROUP_DESCRIPTIONS[group],
        )
        normalized_args = self.normalize_group_args(args)
        self.register_group_commands(
            group,
            app,
            command=normalized_args[0] if normalized_args else None,
        )
        if not normalized_args:
            _ = self.execute_app(
                app,
                prog_name=f"{self.app_name} {group}",
                args=["--help"],
            )
            return self.finalize_result(
                r.fail(
                    f"missing subcommand for group '{group}'",
                    error_code=c.ErrorCode.VALIDATION_ERROR,
                ),
            )
        result = self.execute_app(
            app,
            prog_name=f"{self.app_name} {group}",
            args=normalized_args,
        )
        return self.finalize_result(result)


__all__: list[str] = ["FlextInfraCliDispatchService"]
