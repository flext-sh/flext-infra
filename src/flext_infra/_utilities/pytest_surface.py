"""pytest plugin registration lookup, declared once for the whole fleet.

``u.Infra.pytest_plugin_name`` resolves the installed entry-point name of a
module's pytest plugin. The pytest runtime itself is the ``FlextInfraTestRunner``
lazy entry, composed by no facade, so composing ``u`` imports no pytest module
(FLEXT ADR-018, no pre-discovery).

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from importlib.metadata import entry_points

from flext_infra import c


class FlextInfraUtilitiesPytest:
    """pytest plugin registration lookup published under ``u.Infra``."""

    @staticmethod
    def pytest_plugin_name(module: str) -> str:
        """Resolve a module's unique installed pytest entry-point name.

        Returns:
            The name pytest accepts through its native plugin loader.

        """
        (plugin,) = (
            entry
            for entry in entry_points(group=c.Infra.PYTEST_PLUGIN_ENTRY_POINT_GROUP)
            if entry.module == module
        )
        return plugin.name


__all__: list[str] = ["FlextInfraUtilitiesPytest"]
