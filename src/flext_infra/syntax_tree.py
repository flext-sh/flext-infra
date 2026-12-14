"""Syntax-tree runtime classes: a heavy capability that is its own lazy entry.

``FlextInfraSyntaxTree`` is the single owner of the syntax-tree node classes
the ``c/t/p/m/u`` implementation modules read as ``isinstance``/``issubclass``
operands and as the values of the ``t.Infra.SyntaxTree`` annotation aliases.
It exposes the backing library's node module once, as ``nodes``, instead of
mirroring each node class: operands read ``FlextInfraSyntaxTree.nodes.Name``.
It is the only module that imports the library (libcst) for the facades: the
generated package ``__init__`` maps ``FlextInfraSyntaxTree`` here (PEP 562),
so the library loads only on first access and no facade composes it (FLEXT
ADR-018, no pre-discovery: a heavy capability is a separate lazy export that
never sits in an eager MRO; ADR-028 Decision 15: the export carries the
capability name). Orchestrators and other packages reach it only through
``t``/``p``/``u``.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import ClassVar

import libcst
import libcst.metadata


class FlextInfraSyntaxTree:
    """Syntax-tree node module and node sets; annotations read t.Infra.SyntaxTree."""

    metadata = libcst.metadata
    nodes = libcst
    "The node module: every node class is read as ``nodes.<Class>``."

    IMPORT_TYPES: ClassVar[tuple[type[libcst.Import], type[libcst.ImportFrom]]] = (
        libcst.Import,
        libcst.ImportFrom,
    )
    "Import statement nodes, absolute and from-import."
    DEFINITION_TYPES: ClassVar[
        tuple[type[libcst.ClassDef], type[libcst.FunctionDef]]
    ] = (libcst.ClassDef, libcst.FunctionDef)
    "Class and function definition nodes."


__all__: list[str] = ["FlextInfraSyntaxTree"]
