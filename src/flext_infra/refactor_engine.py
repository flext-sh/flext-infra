"""Refactoring-engine runtime: a heavy capability that is its own lazy entry.

``FlextInfraRefactorEngine`` is the single owner of the refactoring engine for
the ``c/t/p/m/u`` implementation modules. It exposes the library's package
once, as ``nodes``, instead of mirroring each module or class: the ``t.Infra``
native aliases read ``FlextInfraRefactorEngine.nodes.<package>.<module>.<Class>``
when an alias value is evaluated. The submodule imports below only guarantee
that those submodules are bound on the package object. It is the only module
that imports the engine for the typing facade: the generated package
``__init__`` maps ``FlextInfraRefactorEngine`` here (PEP 562), so the engine
loads only on first access and no facade composes it (FLEXT ADR-018, no
pre-discovery: a heavy capability is a separate lazy export that never sits in
an eager MRO; ADR-028 Decision 15: the export carries the capability name).

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import rope
import rope.base.builtins
import rope.base.prefs
import rope.base.project
import rope.base.pycore
import rope.base.pyobjects
import rope.base.pyobjectsdef
import rope.base.resources
import rope.base.sourcebindings
import rope.refactor.similarfinder

_BOUND_SUBMODULES = (
    rope.base.builtins,
    rope.base.prefs,
    rope.base.project,
    rope.base.pycore,
    rope.base.pyobjects,
    rope.base.pyobjectsdef,
    rope.base.resources,
    rope.base.sourcebindings,
    rope.refactor.similarfinder,
)
"Submodules the ``t.Infra`` aliases read as attributes of ``nodes``."


class FlextInfraRefactorEngine:
    """Engine package: every class is read as ``nodes.<package>.<module>.<Class>``."""

    nodes = rope
    "The package object: submodules are read as attributes of ``nodes``."


__all__: list[str] = ["FlextInfraRefactorEngine"]
