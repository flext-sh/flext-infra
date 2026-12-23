"""Syntax-tree type aliases (libcst-backed), declared once for the whole package.

``t.Infra.SyntaxTree`` names the syntax-tree node classes in annotation
positions by capability (ADR-028 Decision 15). Each alias value reads the
runtime class from the node module of the package's ``FlextInfraSyntaxTree``
lazy entry (``FlextInfraSyntaxTree.nodes``), and a
PEP 695 alias evaluates its value only on first read of ``__value__``:
composing ``t`` imports no libcst, and reading an alias value loads it through
the lazy entry (FLEXT ADR-018, no pre-discovery).

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from flext_infra import FlextInfraSyntaxTree


class FlextInfraTypesCst:
    """Syntax-tree type aliases published under ``t.Infra``."""

    class SyntaxTree:
        """Node classes for annotations; runtime operands read the lazy entry."""

        type AnnAssign = FlextInfraSyntaxTree.nodes.AnnAssign
        type Annotation = FlextInfraSyntaxTree.nodes.Annotation
        type Arg = FlextInfraSyntaxTree.nodes.Arg
        type AsName = FlextInfraSyntaxTree.nodes.AsName
        type Assign = FlextInfraSyntaxTree.nodes.Assign
        type AssignTarget = FlextInfraSyntaxTree.nodes.AssignTarget
        type Attribute = FlextInfraSyntaxTree.nodes.Attribute
        type AugAssign = FlextInfraSyntaxTree.nodes.AugAssign
        type BaseAssignTargetExpression = (
            FlextInfraSyntaxTree.nodes.BaseAssignTargetExpression
        )
        type BaseCompoundStatement = FlextInfraSyntaxTree.nodes.BaseCompoundStatement
        type BaseExpression = FlextInfraSyntaxTree.nodes.BaseExpression
        type BaseSmallStatement = FlextInfraSyntaxTree.nodes.BaseSmallStatement
        type BaseStatement = FlextInfraSyntaxTree.nodes.BaseStatement
        type CSTNode = FlextInfraSyntaxTree.nodes.CSTNode
        type Call = FlextInfraSyntaxTree.nodes.Call
        type ClassDef = FlextInfraSyntaxTree.nodes.ClassDef
        type Comma = FlextInfraSyntaxTree.nodes.Comma
        type ConcatenatedString = FlextInfraSyntaxTree.nodes.ConcatenatedString
        type Del = FlextInfraSyntaxTree.nodes.Del
        type DictComp = FlextInfraSyntaxTree.nodes.DictComp
        type EmptyLine = FlextInfraSyntaxTree.nodes.EmptyLine
        type FlattenSentinel[NodeT: FlextInfraSyntaxTree.nodes.CSTNode] = (
            FlextInfraSyntaxTree.nodes.FlattenSentinel[NodeT]
        )
        type FunctionDef = FlextInfraSyntaxTree.nodes.FunctionDef
        type GeneratorExp = FlextInfraSyntaxTree.nodes.GeneratorExp
        type If = FlextInfraSyntaxTree.nodes.If
        type Import = FlextInfraSyntaxTree.nodes.Import
        type ImportAlias = FlextInfraSyntaxTree.nodes.ImportAlias
        type ImportFrom = FlextInfraSyntaxTree.nodes.ImportFrom
        type ImportStar = FlextInfraSyntaxTree.nodes.ImportStar
        type IndentedBlock = FlextInfraSyntaxTree.nodes.IndentedBlock
        type Index = FlextInfraSyntaxTree.nodes.Index
        type Lambda = FlextInfraSyntaxTree.nodes.Lambda
        type List = FlextInfraSyntaxTree.nodes.List
        type ListComp = FlextInfraSyntaxTree.nodes.ListComp
        type Module = FlextInfraSyntaxTree.nodes.Module
        type Name = FlextInfraSyntaxTree.nodes.Name
        type ParamSpec = FlextInfraSyntaxTree.nodes.ParamSpec
        type Pass = FlextInfraSyntaxTree.nodes.Pass
        type RemovalSentinel = FlextInfraSyntaxTree.nodes.RemovalSentinel
        type SetComp = FlextInfraSyntaxTree.nodes.SetComp
        type SimpleStatementLine = FlextInfraSyntaxTree.nodes.SimpleStatementLine
        type SimpleString = FlextInfraSyntaxTree.nodes.SimpleString
        type Subscript = FlextInfraSyntaxTree.nodes.Subscript
        type Tuple = FlextInfraSyntaxTree.nodes.Tuple
        type TypeAlias = FlextInfraSyntaxTree.nodes.TypeAlias
        type TypeVar = FlextInfraSyntaxTree.nodes.TypeVar
        type TypeVarTuple = FlextInfraSyntaxTree.nodes.TypeVarTuple


__all__: list[str] = ["FlextInfraTypesCst"]
