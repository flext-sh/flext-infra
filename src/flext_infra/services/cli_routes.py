"""Canonical per-group lazy resolution for every flext-infra CLI route.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_infra import c

if TYPE_CHECKING:
    from flext_infra import p


class FlextInfraCliRouteService:
    """Resolve one group's CLI route table on demand, never all of them."""

    @staticmethod
    def route_table_for(
        group: str, *, command: str | None = None
    ) -> tuple[p.Cli.ResultCommandRoute, ...]:
        """Return the routes for one command group, importing only its owner.

        Returns:
            The routes for one command group, importing only its owner.

        """
        build = c.Infra.CLI_GROUP_OWNERS[group].load()
        routes: tuple[p.Cli.ResultCommandRoute, ...] = (
            build(command=command) if group == c.Infra.CLI_GROUP_CODEGEN else build()
        )
        return routes


__all__: list[str] = ["FlextInfraCliRouteService"]
