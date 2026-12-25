"""Legacy syntax-tree surface of the source readers that still await cutover.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT.
"""

from __future__ import annotations

from collections.abc import Sequence
from functools import cache
from typing import ClassVar

from rope.base import ast

from flext_infra import c, p, t


class FlextInfraUtilitiesRopeAnalysisTree:
    """Legacy syntax-tree surface pending complete native consumer migration.

    Importing syntax nodes from Rope still exposes AST interpretation in
    FLEXT. This surface does not satisfy the native DSL contract and must
    disappear together with its remaining consumers.
    """

    Alias: ClassVar[type[ast.alias]] = ast.alias
    AnnAssign: ClassVar[type[ast.AnnAssign]] = ast.AnnAssign
    Argument: ClassVar[type[ast.arg]] = ast.arg
    Assign: ClassVar[type[ast.Assign]] = ast.Assign
    AsyncFor: ClassVar[type[ast.AsyncFor]] = ast.AsyncFor
    AsyncFunctionDef: ClassVar[type[ast.AsyncFunctionDef]] = ast.AsyncFunctionDef
    Attribute: ClassVar[type[ast.Attribute]] = ast.Attribute
    AugAssign: ClassVar[type[ast.AugAssign]] = ast.AugAssign
    Await: ClassVar[type[ast.Await]] = ast.Await
    BinOp: ClassVar[type[ast.BinOp]] = ast.BinOp
    BitOr: ClassVar[type[ast.BitOr]] = ast.BitOr
    Break: ClassVar[type[ast.Break]] = ast.Break
    Call: ClassVar[type[ast.Call]] = ast.Call
    ClassDef: ClassVar[type[ast.ClassDef]] = ast.ClassDef
    Constant: ClassVar[type[ast.Constant]] = ast.Constant
    Continue: ClassVar[type[ast.Continue]] = ast.Continue
    ExceptHandler: ClassVar[type[ast.ExceptHandler]] = ast.ExceptHandler
    Expr: ClassVar[type[ast.Expr]] = ast.Expr
    For: ClassVar[type[ast.For]] = ast.For
    FunctionDef: ClassVar[type[ast.FunctionDef]] = ast.FunctionDef
    Global: ClassVar[type[ast.Global]] = ast.Global
    If: ClassVar[type[ast.If]] = ast.If
    Import: ClassVar[type[ast.Import]] = ast.Import
    ImportFrom: ClassVar[type[ast.ImportFrom]] = ast.ImportFrom
    JoinedStr: ClassVar[type[ast.JoinedStr]] = ast.JoinedStr
    Lambda: ClassVar[type[ast.Lambda]] = ast.Lambda
    List: ClassVar[type[ast.List]] = ast.List
    Load: ClassVar[type[ast.Load]] = ast.Load
    Module: ClassVar[type[ast.Module]] = ast.Module
    Name: ClassVar[type[ast.Name]] = ast.Name
    NamedExpr: ClassVar[type[ast.NamedExpr]] = ast.NamedExpr
    Nonlocal: ClassVar[type[ast.Nonlocal]] = ast.Nonlocal
    ParamSpec: ClassVar[type[ast.ParamSpec]] = ast.ParamSpec
    Pass: ClassVar[type[ast.Pass]] = ast.Pass
    Raise: ClassVar[type[ast.Raise]] = ast.Raise
    Return: ClassVar[type[ast.Return]] = ast.Return
    Statement: ClassVar[type[ast.stmt]] = ast.stmt
    Starred: ClassVar[type[ast.Starred]] = ast.Starred
    Store: ClassVar[type[ast.Store]] = ast.Store
    Subscript: ClassVar[type[ast.Subscript]] = ast.Subscript
    Tuple: ClassVar[type[ast.Tuple]] = ast.Tuple
    TypeVar: ClassVar[type[ast.TypeVar]] = ast.TypeVar
    TypeParameter: ClassVar[type[ast.type_param]] = ast.type_param
    TypeVarTuple: ClassVar[type[ast.TypeVarTuple]] = ast.TypeVarTuple
    Yield: ClassVar[type[ast.Yield]] = ast.Yield
    YieldFrom: ClassVar[type[ast.YieldFrom]] = ast.YieldFrom

    @staticmethod
    def parse_expression_source(source: str) -> t.Infra.AstExpression:
        """Parse one expression in the remaining legacy syntax-tree path.

        Returns:
            The parsed expression node.

        Raises:
            TypeError: If rope's untyped parser returns no expression tree.

        """
        tree = ast.parse(source, mode="eval")
        if not isinstance(tree, ast.Expression):  # untyped rope boundary
            msg = "rope parser returned no expression tree"
            raise TypeError(msg)
        return tree.body

    @staticmethod
    def unparse(node: p.Infra.RopeAstNode) -> str:
        """Unparse one rope-owned tree node through rope's surface.

        Returns:
            The source text of the node.

        Raises:
            TypeError: The node is not a native AST node.

        """
        if not isinstance(node, ast.AST):
            msg = "unparse requires a native AST node"
            raise TypeError(msg)
        return ast.unparse(node)

    @staticmethod
    def dump(node: p.Infra.RopeAstNode) -> str:
        """Return the canonical structural digest of one rope-owned node.

        Returns:
            The canonical structural digest of one rope-owned node.

        Raises:
            TypeError: The node is not a native AST node.

        """
        if not isinstance(node, ast.AST):
            msg = "dump requires a native AST node"
            raise TypeError(msg)
        return ast.dump(node)

    @staticmethod
    def fix_missing_locations(module: t.Infra.AstNode) -> t.Infra.AstNode:
        """Fill the location fields of one freshly built rope tree.

        Returns:
            The module with every missing location filled.

        """
        return ast.fix_missing_locations(module)

    @staticmethod
    def docstring(node: p.Infra.RopeAstNode) -> str | None:
        """Return the docstring of one definition node, rope's reader.

        Returns:
            The docstring of one definition node, rope's reader.

        Raises:
            TypeError: The node is not a native definition node.

        """
        if not isinstance(node, c.Infra.AST_SCOPE_OWNER_TYPES):
            msg = "docstring requires a native definition node"
            raise TypeError(msg)
        return ast.get_docstring(node)

    @staticmethod
    def child_nodes(node: p.Infra.RopeAstNode) -> Sequence[p.Infra.RopeAstNode]:
        """Return the direct children of one rope-owned tree node.

        Returns:
            The direct children of one rope-owned tree node.

        Raises:
            TypeError: The node is not a native AST node.

        """
        if not isinstance(node, ast.AST):
            msg = "child iteration requires a native AST node"
            raise TypeError(msg)
        return tuple(ast.iter_child_nodes(node))

    @staticmethod
    @cache
    def parse_module_source(source: str, filename: str = "<string>") -> ast.Module:
        """Parse one module source once per exact content through rope.

        Every reader only inspects the tree, so one rope parse serves each
        repeated query over the same source; a source that does not parse
        raises its ``SyntaxError`` on every call.

        Returns:
            The parsed module.

        """
        return ast.parse(source, filename=filename)


__all__: list[str] = ["FlextInfraUtilitiesRopeAnalysisTree"]
