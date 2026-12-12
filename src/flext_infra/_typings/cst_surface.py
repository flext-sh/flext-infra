"""Syntax-tree type aliases (libcst-backed), declared once for the whole package.

``t.Infra.SyntaxTree`` names the syntax-tree node classes in annotation
positions by capability (ADR-028 Decision 15). Each alias value reads the
runtime class through the package's ``FlextInfraSyntaxTree`` lazy entry, and a
PEP 695 alias evaluates its value only on first read of ``__value__``:
composing ``t`` imports no libcst, and reading an alias value loads it through
the lazy entry (FLEXT ADR-018, no pre-discovery).

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import flext_infra


class FlextInfraTypesCst:
    """Syntax-tree type aliases published under ``t.Infra``."""

    class SyntaxTree:
        """Node classes for annotations; runtime operands read the lazy entry."""

        type AnnAssign = flext_infra.FlextInfraSyntaxTree.AnnAssign
        type Annotation = flext_infra.FlextInfraSyntaxTree.Annotation
        type Arg = flext_infra.FlextInfraSyntaxTree.Arg
        type AsName = flext_infra.FlextInfraSyntaxTree.AsName
        type Assign = flext_infra.FlextInfraSyntaxTree.Assign
        type AssignTarget = flext_infra.FlextInfraSyntaxTree.AssignTarget
        type Attribute = flext_infra.FlextInfraSyntaxTree.Attribute
        type AugAssign = flext_infra.FlextInfraSyntaxTree.AugAssign
        type BaseAssignTargetExpression = (
            flext_infra.FlextInfraSyntaxTree.BaseAssignTargetExpression
        )
        type BaseCompoundStatement = (
            flext_infra.FlextInfraSyntaxTree.BaseCompoundStatement
        )
        type BaseExpression = flext_infra.FlextInfraSyntaxTree.BaseExpression
        type BaseSmallStatement = flext_infra.FlextInfraSyntaxTree.BaseSmallStatement
        type BaseStatement = flext_infra.FlextInfraSyntaxTree.BaseStatement
        type CSTNode = flext_infra.FlextInfraSyntaxTree.CSTNode
        type Call = flext_infra.FlextInfraSyntaxTree.Call
        type ClassDef = flext_infra.FlextInfraSyntaxTree.ClassDef
        type Comma = flext_infra.FlextInfraSyntaxTree.Comma
        type ConcatenatedString = flext_infra.FlextInfraSyntaxTree.ConcatenatedString
        type Del = flext_infra.FlextInfraSyntaxTree.Del
        type DictComp = flext_infra.FlextInfraSyntaxTree.DictComp
        type EmptyLine = flext_infra.FlextInfraSyntaxTree.EmptyLine
        type FlattenSentinel[NodeT: flext_infra.FlextInfraSyntaxTree.CSTNode] = (
            flext_infra.FlextInfraSyntaxTree.FlattenSentinel[NodeT]
        )
        type FunctionDef = flext_infra.FlextInfraSyntaxTree.FunctionDef
        type GeneratorExp = flext_infra.FlextInfraSyntaxTree.GeneratorExp
        type If = flext_infra.FlextInfraSyntaxTree.If
        type Import = flext_infra.FlextInfraSyntaxTree.Import
        type ImportAlias = flext_infra.FlextInfraSyntaxTree.ImportAlias
        type ImportFrom = flext_infra.FlextInfraSyntaxTree.ImportFrom
        type ImportStar = flext_infra.FlextInfraSyntaxTree.ImportStar
        type IndentedBlock = flext_infra.FlextInfraSyntaxTree.IndentedBlock
        type Index = flext_infra.FlextInfraSyntaxTree.Index
        type Lambda = flext_infra.FlextInfraSyntaxTree.Lambda
        type List = flext_infra.FlextInfraSyntaxTree.List
        type ListComp = flext_infra.FlextInfraSyntaxTree.ListComp
        type Module = flext_infra.FlextInfraSyntaxTree.Module
        type Name = flext_infra.FlextInfraSyntaxTree.Name
        type ParamSpec = flext_infra.FlextInfraSyntaxTree.ParamSpec
        type Pass = flext_infra.FlextInfraSyntaxTree.Pass
        type RemovalSentinel = flext_infra.FlextInfraSyntaxTree.RemovalSentinel
        type SetComp = flext_infra.FlextInfraSyntaxTree.SetComp
        type SimpleStatementLine = flext_infra.FlextInfraSyntaxTree.SimpleStatementLine
        type SimpleString = flext_infra.FlextInfraSyntaxTree.SimpleString
        type Subscript = flext_infra.FlextInfraSyntaxTree.Subscript
        type Tuple = flext_infra.FlextInfraSyntaxTree.Tuple
        type TypeAlias = flext_infra.FlextInfraSyntaxTree.TypeAlias
        type TypeVar = flext_infra.FlextInfraSyntaxTree.TypeVar
        type TypeVarTuple = flext_infra.FlextInfraSyntaxTree.TypeVarTuple


__all__: list[str] = ["FlextInfraTypesCst"]
