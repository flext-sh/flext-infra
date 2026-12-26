"""Compose release command routes.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from flext_infra import c, infra, m, p, u


class FlextInfraReleaseRoutes:
    """Compose release command routes."""

    @staticmethod
    def release_routes() -> tuple[p.Cli.ResultCommandRoute, ...]:
        """Build the release group's native model and handler bindings.

        Returns:
            The ordered release command routes.

        """
        return u.Infra.result_routes((
            (
                c.Infra.VERB_RUN,
                "Run release orchestration CLI flow",
                m.Infra.ReleaseRunCommand,
                infra.release_run,
                "Release completed successfully",
            ),
        ))


__all__: list[str] = ["FlextInfraReleaseRoutes"]
