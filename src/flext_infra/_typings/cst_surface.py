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

import flext_infra


class FlextInfraTypesCst:
    """Syntax-tree type aliases published under ``t.Infra``."""

    class SyntaxTree:
        """Node classes for annotations; runtime operands read the lazy entry."""

        type AnnAssign = flext_infra.FlextInfraSyntaxTree.nodes.AnnAssign
        type Annotation = flext_infra.FlextInfraSyntaxTree.nodes.Annotation
        type Arg = flext_infra.FlextInfraSyntaxTree.nodes.Arg
        type AsName = flext_infra.FlextInfraSyntaxTree.nodes.AsName
        type Assign = flext_infra.FlextInfraSyntaxTree.nodes.Assign
        type AssignTarget = flext_infra.FlextInfraSyntaxTree.nodes.AssignTarget
        type Attribute = flext_infra.FlextInfraSyntaxTree.nodes.Attribute
        type AugAssign = flext_infra.FlextInfraSyntaxTree.nodes.AugAssign
        type BaseAssignTargetExpression = (
            flext_infra.FlextInfraSyntaxTree.nodes.BaseAssignTargetExpression
        )
        type BaseCompoundStatement = (
            flext_infra.FlextInfraSyntaxTree.nodes.BaseCompoundStatement
        )
        type BaseExpression = flext_infra.FlextInfraSyntaxTree.nodes.BaseExpression
        type BaseSmallStatement = (
            flext_infra.FlextInfraSyntaxTree.nodes.BaseSmallStatement
        )
        type BaseStatement = flext_infra.FlextInfraSyntaxTree.nodes.BaseStatement
        type CSTNode = flext_infra.FlextInfraSyntaxTree.nodes.CSTNode
        type Call = flext_infra.FlextInfraSyntaxTree.nodes.Call
        type ClassDef = flext_infra.FlextInfraSyntaxTree.nodes.ClassDef
        type Comma = flext_infra.FlextInfraSyntaxTree.nodes.Comma
        type ConcatenatedString = (
            flext_infra.FlextInfraSyntaxTree.nodes.ConcatenatedString
        )
        type Del = flext_infra.FlextInfraSyntaxTree.nodes.Del
        type DictComp = flext_infra.FlextInfraSyntaxTree.nodes.DictComp
        type EmptyLine = flext_infra.FlextInfraSyntaxTree.nodes.EmptyLine
        type FlattenSentinel[NodeT: flext_infra.FlextInfraSyntaxTree.nodes.CSTNode] = (
            flext_infra.FlextInfraSyntaxTree.nodes.FlattenSentinel[NodeT]
        )
        type FunctionDef = flext_infra.FlextInfraSyntaxTree.nodes.FunctionDef
        type GeneratorExp = flext_infra.FlextInfraSyntaxTree.nodes.GeneratorExp
        type If = flext_infra.FlextInfraSyntaxTree.nodes.If
        type Import = flext_infra.FlextInfraSyntaxTree.nodes.Import
        type ImportAlias = flext_infra.FlextInfraSyntaxTree.nodes.ImportAlias
        type ImportFrom = flext_infra.FlextInfraSyntaxTree.nodes.ImportFrom
        type ImportStar = flext_infra.FlextInfraSyntaxTree.nodes.ImportStar
        type IndentedBlock = flext_infra.FlextInfraSyntaxTree.nodes.IndentedBlock
        type Index = flext_infra.FlextInfraSyntaxTree.nodes.Index
        type Lambda = flext_infra.FlextInfraSyntaxTree.nodes.Lambda
        type List = flext_infra.FlextInfraSyntaxTree.nodes.List
        type ListComp = flext_infra.FlextInfraSyntaxTree.nodes.ListComp
        type Module = flext_infra.FlextInfraSyntaxTree.nodes.Module
        type Name = flext_infra.FlextInfraSyntaxTree.nodes.Name
        type ParamSpec = flext_infra.FlextInfraSyntaxTree.nodes.ParamSpec
        type Pass = flext_infra.FlextInfraSyntaxTree.nodes.Pass
        type RemovalSentinel = flext_infra.FlextInfraSyntaxTree.nodes.RemovalSentinel
        type SetComp = flext_infra.FlextInfraSyntaxTree.nodes.SetComp
        type SimpleStatementLine = (
            flext_infra.FlextInfraSyntaxTree.nodes.SimpleStatementLine
        )
        type SimpleString = flext_infra.FlextInfraSyntaxTree.nodes.SimpleString
        type Subscript = flext_infra.FlextInfraSyntaxTree.nodes.Subscript
        type Tuple = flext_infra.FlextInfraSyntaxTree.nodes.Tuple
        type TypeAlias = flext_infra.FlextInfraSyntaxTree.nodes.TypeAlias
        type TypeVar = flext_infra.FlextInfraSyntaxTree.nodes.TypeVar
        type TypeVarTuple = flext_infra.FlextInfraSyntaxTree.nodes.TypeVarTuple


__all__: list[str] = ["FlextInfraTypesCst"]
