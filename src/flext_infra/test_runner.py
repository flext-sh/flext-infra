"""Native runner SDK resolved by the generated package export.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from importlib.metadata import entry_points

import pytest
from pytest_markdown_docs import definitions, plugin
from xdist import workermanage

from flext_infra import c


class FlextInfraTestRunner:
    """Runtime objects of the pytest runner and its plugins."""

    nodes = pytest
    definitions = definitions
    markdown = plugin
    workers = workermanage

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


__all__ = ["FlextInfraTestRunner"]
