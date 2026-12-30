"""Native runner SDK resolved by the generated package export.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import pytest
from pytest_markdown_docs import definitions, plugin
from xdist import workermanage


class FlextInfraTestRunner:
    """Runtime objects of the pytest runner and its plugins."""

    nodes = pytest
    definitions = definitions
    markdown = plugin
    workers = workermanage


__all__ = ["FlextInfraTestRunner"]
