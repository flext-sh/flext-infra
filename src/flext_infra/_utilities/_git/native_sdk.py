"""Native SDK modules loaded only by the consuming operation.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import git
from git.repo import fun
from gitdb import util


class FlextInfraGitNative:
    """Native modules behind the generated package export."""

    git = git
    fun = fun
    util = util


__all__: list[str] = ["FlextInfraGitNative"]
