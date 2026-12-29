"""Source code and detection constants for flext-infra project.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
import re
from enum import StrEnum
from typing import TYPE_CHECKING, ClassVar

if TYPE_CHECKING:
    from flext_infra import t


class FlextInfraConstantsSourceCode:
    """Source code patterns, exclusion sets, and detection constants."""

    class MergeConflictControl(StrEnum):
        """Closed Git merge-control vocabulary."""

        CURRENT = "current"
        ANCESTOR = "ancestor"
        SEPARATOR = "separator"
        INCOMING = "incoming"

    MERGE_CONFLICT_CONTROLS: ClassVar[tuple[tuple[MergeConflictControl, str], ...]] = (
        (MergeConflictControl.CURRENT, "<<<<<<< "),
        (MergeConflictControl.ANCESTOR, "||||||| "),
        (MergeConflictControl.SEPARATOR, "======="),
        (MergeConflictControl.INCOMING, ">>>>>>> "),
    )
    "Git merge-control kinds and their immutable protocol tokens."
    MERGE_CONFLICT_ENCODING: ClassVar[str] = "ascii"
    "Encoding of Git merge-control protocol tokens."
    MERGE_CONFLICT_LINE_TERMINATORS: ClassVar[str] = "\r\n"
    "Line framing accepted around Git merge-control protocol tokens."
    TOML_MULTILINE_QUOTE_LENGTH: ClassVar[int] = 3
    "Length of the multiline string delimiter in the TOML protocol."
    TOML_BARE_KEY_RE: ClassVar[t.RegexPattern] = re.compile(r"[A-Za-z0-9_-]+")
    "Regex: one TOML 1.0 bare key; every other key is quoted."
    SCRIPT_METADATA_BLOCK_RE: ClassVar[t.RegexPattern] = re.compile(
        r"(?m)^# /// (?P<type>[a-zA-Z0-9-]+)$\s(?P<content>(^#(| .*)$\s)+)^# ///$",
    )
    "PEP 723 reference grammar of one ``# /// <type>`` structured comment block."
    SCRIPT_METADATA_TYPE: ClassVar[str] = "script"
    "PEP 723 block type of inline script metadata."
    SCRIPT_METADATA_START: ClassVar[str] = "# /// "
    "Opening of a structured comment block, before its type."
    SCRIPT_METADATA_END: ClassVar[str] = "# ///"
    "Closing line of a structured comment block."
    SCRIPT_METADATA_COMMENT: ClassVar[str] = "#"
    "Comment marker of an empty structured block line."
    SCRIPT_METADATA_LINE_PREFIX: ClassVar[str] = "# "
    "Comment marker PEP 723 removes from each structured block line."

    # NOTE: the directory-exclusion vocabulary is DERIVED from the declared
    # exclusion registry (config/codegen.yaml exclusions -> CodegenConfigSpec
    # computed projections) composed with the artifact analysis_exclude flags
    # and the VCS-derived names; the former COMMON_EXCLUDED_DIRS family and
    # its parallel copies were removed with that registry.
    GITHUB_DIRNAME: ClassVar[str] = ".github"
    "Repository directory holding the forge workflows and agent projections."
    GITHUB_AGENT_PROJECTION_DIRS: ClassVar[frozenset[str]] = frozenset({
        "agents",
        "hooks",
        "instructions",
        "skills",
    })
    "GitHub provider directories owned by the agentsctl projection."

    # --- Encoding (was: class Encoding) ---
    ENCODING_DEFAULT: ClassVar[str] = "utf-8"
    "Default text encoding for file operations."

    # --- Source code template constants/parsing patterns (was: class SourceCode) ---
    TOC_START: ClassVar[str] = "<!-- TOC START -->"
    "Marker for table of contents start."
    TOC_END: ClassVar[str] = "<!-- TOC END -->"
    "Marker for table of contents end."
    GENERATED_KEY: ClassVar[str] = "@flext-generated:"
    "Header key of every governed file; its value is the declared policy."
    GENERATED_NOTICE: ClassVar[str] = "AUTO-GENERATED — DO NOT EDIT MANUALLY"
    "Notice earlier releases wrote on every generated documentation page."
    GENERATED_HEADER: ClassVar[str] = f"<!-- {GENERATED_KEY} full -->"
    "Header of a documentation page rendered whole by its template."
    FUTURE_ANNOTATIONS: ClassVar[str] = "from __future__ import annotations"
    "Standard future annotations import line."
    FUTURE_MODULE: ClassVar[str] = "__future__"
    "Compiler-directive module whose imported names never shadow a submodule."
    RUNTIME_MODEL_BASES: ClassVar[frozenset[str]] = frozenset({
        "BaseModel",
        "BaseSettings",
        "FlextModelsBase",
    })
    "Pydantic bases that resolve class-body annotations at runtime, not statically."
    ENCODING_COOKIE_RE: ClassVar[t.RegexPattern] = re.compile(
        r"^[ \t\f]*#.*?coding[:=][ \t]*[-\w.]+",
    )
    "Regex: Python source encoding cookie on a header line."
    CLASS_WITH_BASES_RE: ClassVar[t.RegexPattern] = re.compile(
        r"^class\s+(\w+)\s*\(([^)]*)\)\s*:",
        re.MULTILINE,
    )
    "Regex: ``class <name>(<bases>):`` — requires parentheses, captures bases."
    REQUIRES_PYTHON_RE: ClassVar[t.RegexPattern] = re.compile(
        r'requires-python\s*=\s*"[>!=]*(\d+)\.(\d+)',
    )
    'Regex: ``requires-python = ">=3.X"`` — captures major and minor.'
    DEPENDENCY_VERSION_OP_RE: ClassVar[t.RegexPattern] = re.compile(r"[<>=!~]")
    "Regex: dependency version operator characters (used to split a name+spec)."

    REGEX_ERROR: ClassVar[type[Exception]] = re.error
    "Centralized alias for ``re.error`` so consumers needn't import ``re``."

    TOC_BLOCK_RE: ClassVar[t.RegexPattern] = re.compile(
        r"<!-- TOC START -->.*?<!-- TOC END -->",
        re.DOTALL,
    )
    "Regex: TOC marker block (start..end), DOTALL."
    DUNDER_ALL_SINGLE_LINE_RE: ClassVar[t.RegexPattern] = re.compile(
        r"^(?P<prefix>__all__(?:\s*+:\s*+[^\n=]++)?\s*+=\s*+)\[(?P<body>[^\[\]\n]*+)\]",
        re.MULTILINE,
    )
    "Regex: single-line ``__all__ = [...]`` declaration."
    DUNDER_ALL_MULTI_LINE_RE: ClassVar[t.RegexPattern] = re.compile(
        r"^(?P<prefix>__all__(?:\s*+:\s*+[^\n=]++)?\s*+=\s*+)\[(?P<body>[^\[\]]*+)\]",
        re.MULTILINE | re.DOTALL,
    )
    "Regex: multi-line ``__all__ = [...]`` declaration (DOTALL body)."
    BLANK_LINE_RUN_RE: ClassVar[t.RegexPattern] = re.compile(r"\n{4,}")
    "Regex: 4+ consecutive newlines — collapsed to triple newline."
    LEGACY_TYPEALIAS_RE: ClassVar[t.RegexPattern] = re.compile(
        r"^(\w+)\s*:\s*TypeAlias\s*=\s*(.+)$",
        re.MULTILINE,
    )
    "Regex: legacy ``X: TypeAlias = expr`` (rewritten to PEP 695 ``type X = ...``)."

    @staticmethod
    def compile_multiline(pattern: str) -> t.RegexPattern:
        """Compile a user-supplied pattern with ``re.MULTILINE`` (centralized).

        Returns:
            The resulting ``t.RegexPattern``.

        """
        return re.compile(pattern, re.MULTILINE)

    @staticmethod
    def compile(pattern: str, *, multiline: bool = False) -> t.RegexPattern:
        """Compile an arbitrary pattern (centralized so consumers needn't import re).

        Returns:
            The resulting ``t.RegexPattern``.

        """
        return re.compile(pattern, re.MULTILINE if multiline else 0)

    @staticmethod
    def compile_class_base_with_generic(name: str) -> t.RegexPattern:
        r"""Compile ``<escaped name>(?:\[.*\])?`` for class-base + generic match.

        Returns:
            The resulting ``t.RegexPattern``.

        """
        return re.compile(rf"{re.escape(name)}(?:\[.*\])?")

    @staticmethod
    def escape(literal: str) -> str:
        """Escape ``literal`` for inclusion in a regex (centralized re.escape).

        Returns:
            The resulting ``str``.

        """
        return re.escape(literal)

    GITHUB_REPO_URL: ClassVar[str] = "https://github.com/flext-sh/flext"
    "Official GitHub repository URL for the FLEXT project."
    GITHUB_REPO_NAME: ClassVar[str] = "flext-sh/flext"
    "GitHub repository name in owner/repo format."

    # --- Lint output parsing patterns ---
    LINE_COL_RE: ClassVar[t.RegexPattern] = re.compile(r":\d+(?::\d+)?")
    "Regex: line:col or line:col:col reference in lint output."
    CODE_FRAME_RE: ClassVar[t.RegexPattern] = re.compile(r"^\s*\d+\s*[|+-]")
    "Regex: code/suggestion frame lines ('5 | code', '5 + added', '5 - removed')."
    CODE_FRAME_BODY_RE: ClassVar[t.RegexPattern] = re.compile(r"^\s*\|")
    "Regex: code frame continuation lines."
    UNUSED_IMPORT_RE: ClassVar[t.RegexPattern] = re.compile(
        r"`([^`]+)` imported but unused",
    )
    "Regex: ruff F401 unused import message, capturing the import name."
    LINT_SUMMARY_RE: ClassVar[t.RegexPattern] = re.compile(
        r"^(Found \d+ errors?\.|\[\*\] \d+ fixable .*)$",
    )
    "Regex: ruff summary line (Found N errors / N fixable)."

    # --- Reporting paths (was: class Reporting) ---
    REPORTS_DIR_NAME: ClassVar[str] = ".reports"
    "Standard directory name for report output."

    # --- Python syntax node type sets (ENFORCE-079 *_TYPES convention) ---
    AST_FUNCTION_TYPES: ClassVar[
        tuple[type[ast.FunctionDef], type[ast.AsyncFunctionDef]]
    ] = (ast.FunctionDef, ast.AsyncFunctionDef)
    "Python function definition nodes, synchronous and asynchronous."
    AST_CALLABLE_TYPES: ClassVar[
        tuple[type[ast.FunctionDef], type[ast.AsyncFunctionDef], type[ast.Lambda]]
    ] = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)
    "Python nodes that open a function scope: definitions and lambdas."
    AST_DEFINITION_TYPES: ClassVar[
        tuple[type[ast.ClassDef], type[ast.FunctionDef], type[ast.AsyncFunctionDef]]
    ] = (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
    "Python class and function definition nodes."
    DEFERRED_ATTRIBUTE_READERS: ClassVar[frozenset[str]] = frozenset({
        "attrgetter",
        "methodcaller",
    })
    "Callables that take attribute names first and the object in a later call."
    AST_ASSIGNMENT_TYPES: ClassVar[tuple[type[ast.Assign], type[ast.AnnAssign]]] = (
        ast.Assign,
        ast.AnnAssign,
    )
    "Python plain and annotated assignment statements."
    AST_IMPORT_TYPES: ClassVar[tuple[type[ast.Import], type[ast.ImportFrom]]] = (
        ast.Import,
        ast.ImportFrom,
    )
    "Python import statements, absolute and from-import."
    AST_IMPORT_OR_CLASS_TYPES: ClassVar[
        tuple[type[ast.Import], type[ast.ImportFrom], type[ast.ClassDef]]
    ] = (ast.Import, ast.ImportFrom, ast.ClassDef)
    "Python import statements and class definitions."
    AST_NAME_REFERENCE_TYPES: ClassVar[tuple[type[ast.Name], type[ast.Attribute]]] = (
        ast.Name,
        ast.Attribute,
    )
    "Python bare and dotted name references."
    AST_SEQUENCE_DISPLAY_TYPES: ClassVar[tuple[type[ast.List], type[ast.Tuple]]] = (
        ast.List,
        ast.Tuple,
    )
    "Python list and tuple displays."
    AST_TYPE_PARAM_TYPES: ClassVar[
        tuple[type[ast.TypeVar], type[ast.TypeVarTuple], type[ast.ParamSpec]]
    ] = (ast.TypeVar, ast.TypeVarTuple, ast.ParamSpec)
    "Python PEP 695 type parameter nodes."
    AST_WITH_TYPES: ClassVar[tuple[type[ast.With], type[ast.AsyncWith]]] = (
        ast.With,
        ast.AsyncWith,
    )
    "Python context-manager statements, synchronous and asynchronous."
    AST_TRY_TYPES: ClassVar[tuple[type[ast.Try], type[ast.TryStar]]] = (
        ast.Try,
        ast.TryStar,
    )
    "Python try statements, plain and exception-group."
    AST_SCOPE_OWNER_TYPES: ClassVar[
        tuple[
            type[ast.Module],
            type[ast.ClassDef],
            type[ast.FunctionDef],
            type[ast.AsyncFunctionDef],
        ]
    ] = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
    "Python nodes that own a lexical scope: module, class and function bodies."


__all__: list[str] = ["FlextInfraConstantsSourceCode"]
