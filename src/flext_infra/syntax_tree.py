"""Syntax-tree runtime classes: a heavy capability that is its own lazy entry.

``FlextInfraSyntaxTree`` is the single owner of the syntax-tree node classes
the ``c/t/p/m/u`` implementation modules read as ``isinstance``/``issubclass``
operands and as the values of the ``t.Infra.SyntaxTree`` annotation aliases.
It is the only module that imports the backing library (libcst) for the
facades: the generated package ``__init__`` maps ``FlextInfraSyntaxTree`` here
(PEP 562), so the library loads only on first access and no facade composes it
(FLEXT ADR-018, no pre-discovery: a heavy capability is a separate lazy export
that never sits in an eager MRO; ADR-028 Decision 15: the export carries the
capability name). Orchestrators and other packages reach it only through
``t``/``p``/``u``.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import ClassVar

import libcst


class FlextInfraSyntaxTree:
    """Syntax-tree node classes; annotations read ``t.Infra.SyntaxTree``."""

    AnnAssign = libcst.AnnAssign
    Annotation = libcst.Annotation
    Arg = libcst.Arg
    AsName = libcst.AsName
    Assign = libcst.Assign
    AssignTarget = libcst.AssignTarget
    Attribute = libcst.Attribute
    AugAssign = libcst.AugAssign
    BaseAssignTargetExpression = libcst.BaseAssignTargetExpression
    BaseCompoundStatement = libcst.BaseCompoundStatement
    BaseExpression = libcst.BaseExpression
    BaseSmallStatement = libcst.BaseSmallStatement
    BaseStatement = libcst.BaseStatement
    CSTNode = libcst.CSTNode
    Call = libcst.Call
    ClassDef = libcst.ClassDef
    Comma = libcst.Comma
    ConcatenatedString = libcst.ConcatenatedString
    Del = libcst.Del
    DictComp = libcst.DictComp
    EmptyLine = libcst.EmptyLine
    FlattenSentinel = libcst.FlattenSentinel
    FunctionDef = libcst.FunctionDef
    GeneratorExp = libcst.GeneratorExp
    If = libcst.If
    Import = libcst.Import
    ImportAlias = libcst.ImportAlias
    ImportFrom = libcst.ImportFrom
    ImportStar = libcst.ImportStar
    IndentedBlock = libcst.IndentedBlock
    Index = libcst.Index
    Lambda = libcst.Lambda
    List = libcst.List
    ListComp = libcst.ListComp
    Module = libcst.Module
    Name = libcst.Name
    ParamSpec = libcst.ParamSpec
    Pass = libcst.Pass
    RemovalSentinel = libcst.RemovalSentinel
    SetComp = libcst.SetComp
    SimpleStatementLine = libcst.SimpleStatementLine
    SimpleString = libcst.SimpleString
    Subscript = libcst.Subscript
    Tuple = libcst.Tuple
    TypeAlias = libcst.TypeAlias
    TypeVar = libcst.TypeVar
    TypeVarTuple = libcst.TypeVarTuple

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
