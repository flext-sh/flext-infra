"""Native Rope SDK aliases independent of structural protocol declarations.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from rope.base import (
    builtins,
    prefs,
    project,
    pycore,
    pyobjects,
    pyobjectsdef,
    resources,
    sourcebindings,
)
from rope.refactor import similarfinder


class FlextInfraTypesRopeNative:
    """Native modules resolved only when an SDK alias is evaluated."""

    builtins = builtins
    prefs = prefs
    project = project
    pycore = pycore
    pyobjects = pyobjects
    pyobjectsdef = pyobjectsdef
    resources = resources
    sourcebindings = sourcebindings
    similarfinder = similarfinder


__all__: list[str] = ["FlextInfraTypesRopeNative"]
