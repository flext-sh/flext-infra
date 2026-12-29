"""Native SDK modules loaded only by the consuming operation.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import markdown
from markdown.extensions import toc
from pymdownx import superfences


class FlextInfraDocsNative:
    """Native modules behind the generated package export."""

    markdown = markdown
    toc = toc
    superfences = superfences


__all__: list[str] = ["FlextInfraDocsNative"]
