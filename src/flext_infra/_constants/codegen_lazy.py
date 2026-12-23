"""Lazy-init constants for the codegen package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from enum import IntEnum, StrEnum, unique
from types import MappingProxyType
from typing import TYPE_CHECKING, ClassVar

from flext_infra._constants import FlextInfraConstantsBase

if TYPE_CHECKING:
    from flext_infra import t


class FlextInfraConstantsCodegenLazy:
    """Lazy-init and export-policy constants for codegen."""

    MAX_ALIAS_LENGTH: ClassVar[int] = 2
    "Maximum length of a public facade alias."
    AUTOGEN_NOTICE: ClassVar[str] = "AUTO-GENERATED FILE — "
    "Notice every generated module carries, free of any comment syntax."
    AUTOGEN_MARKER: ClassVar[str] = f"# {AUTOGEN_NOTICE}"
    "Stable prefix that identifies every generator projection, whatever text follows."
    AUTOGEN_HEADER: ClassVar[str] = f"{AUTOGEN_MARKER}Regenerate with: make check"
    "Header opening every generator projection (ADR-037: make check regenerates)."
    LAZY_IMPORTS: ClassVar[str] = "_LAZY_IMPORTS"
    "Mapping name every generated initializer publishes its lazy exports through."
    LAZY_IMPORTS_ANNOTATION: ClassVar[str] = "dict[str, str | tuple[str, str]]"
    "Annotation of the generated literal, so an empty initializer is still typed."
    GENERATED_EXPORT_SIDECAR_RE: ClassVar[t.RegexPattern] = re.compile(
        r"^(?:_exports(?:_lazy(?:_part_[0-9]+)?)?|_lazy_exports)\.py$",
    )
    "Regex matching every generated lazy-export sidecar filename "
    "(``_exports.py``, ``_exports_lazy.py``, ``_exports_lazy_part_N.py``, "
    "``_lazy_exports.py``); legacy variants are excluded from discovery and cleanup."
    OBSOLETE_ROOT_SUPPORT_NAMES: ClassVar[frozenset[str]] = frozenset({
        "_root_exports",
        "_root_exports_parts",
        "_root_typing",
        "_root_typing_parts",
    })
    "Closed set of retired root registry module and package names."
    LAZY_BOOTSTRAP_HELPERS: ClassVar[tuple[str, ...]] = ("install_lazy_exports",)
    "The one SDK helper bound and published by the bootstrap root."
    LAZY_REMOVED_NAMES: ClassVar[frozenset[str]] = frozenset({
        "FlextLazyInstance",
        "FlextLazyMember",
        "build_lazy_import_map",
        "defer_lazy_bases",
        "defer_lazy_instances",
        "deferred_instances",
        "deferred_members",
        "merge_lazy_imports",
        "public_exports",
        "resolve_lazy_members",
    })
    "Lazy-machinery names the runtime removed; no initializer may publish them."
    MODULE_LOADERS: ClassVar[frozenset[str]] = frozenset({
        "__import__",
        "importlib.__import__",
        "importlib.import_module",
        "pkgutil.resolve_name",
    })
    "Standard functions that import a module by name; only the lazy runtime calls them."
    LAZY_EXPORT_MAPPING_ARGUMENT_INDEX: ClassVar[int] = 2
    "Positional index of the export mapping in an ``install_lazy_exports`` call."
    TEST_ONLY_SOURCE_MODULE_RE: ClassVar[t.RegexPattern] = re.compile(
        r"^(?:_?test(?:_[A-Za-z0-9_]+)?|[A-Za-z0-9_]+_tests?)\.py$",
    )
    "Test-module filenames forbidden from installable package export maps."
    INIT_PYI: ClassVar[str] = "__init__.pyi"
    "Typing stub paired with generated thin package initializers."
    ALL_SCAN_PATTERNS: ClassVar[Sequence[str]] = (
        "src/**/__init__.py",
        "tests/**/__init__.py",
        "examples/**/__init__.py",
    )
    """Glob patterns for all directories the lazy-init generator scans.

    ``scripts/`` is deliberately absent: its modules are entry points, each
    owning its own ``main``, not a package whose names a generated initializer
    should re-export.
    """
    NON_PUBLIC_LAZY_ROOTS: ClassVar[frozenset[str]] = frozenset({
        "examples",
        "scripts",
        "tests",
    })
    "Root import surfaces generated as private lazy plumbing, not public ABI."
    WRAPPER_NAMESPACE_DEPTH: ClassVar[int] = 2
    "Dotted depth of a namespace package under a governed wrapper surface."
    DUUNDER_ASSIGNMENT_FRAGMENT_DEPTH: ClassVar[int] = 3
    "Fragment depth of a module-level dunder assignment inside its class scope."
    LAZY_BOOTSTRAP_ROOT_PACKAGE: ClassVar[str] = "flext_core"
    LAZY_BOOTSTRAP_MODULE: ClassVar[str] = "flext_core.lazy"
    "Defining module imported directly only by the bootstrap root initializer."
    NATIVE_EXPORT_IDENTITY: ClassVar[str] = (
        "flext_core.flextlazy_native_export::FlextTypingNativeExport"
    )
    "Native identity of the wrapper that republishes a native value unchanged."

    LINT_TOOLS: ClassVar[t.StrSequencePairTuple] = (
        # Ruff runs with NO --select override: the project's pyproject.toml
        # (select=ALL + narrow whitelist + preview) is the ONLY rule policy.
        ("ruff", ("ruff", "check", "{file}", "--no-fix")),
        (
            "pyrefly",
            (
                "pyrefly",
                "check",
                FlextInfraConstantsBase.PYREFLY_THREADS_FLAG,
                str(FlextInfraConstantsBase.PYREFLY_SINGLE_FILE_THREADS),
                "{file}",
            ),
        ),
    )
    "Lint tool names and their CLI command templates for validation."
    LOCAL_INFERRED_SEGMENTS: ClassVar[frozenset[str]] = frozenset({
        "_constants",
        "_exceptions",
        "_models",
        "_protocols",
        "_typings",
        "_utilities",
        "constants",
        "exceptions",
        "models",
        "protocols",
        "typings",
        "utilities",
        "services",
        "docs",
        "tools",
    })
    "Module segments recognized as local inferred imports in lazy-load chain."
    PUBLIC_ROOT_ALIAS_ORDER: ClassVar[Sequence[str]] = (
        "c",
        "t",
        "p",
        "m",
        "u",
        "d",
        "e",
        "h",
        "r",
        "s",
        "x",
        "infra",
        "main",
    )
    "Canonical dependency order for public aliases and operational entry points."
    TEST_RUNTIME_ALIAS_TARGETS: ClassVar[Mapping[str, tuple[str, str]]] = (
        MappingProxyType({
            "c": ("flext_tests", "c"),
            "d": ("flext_tests", "d"),
            "e": ("flext_tests", "e"),
            "h": ("flext_tests", "h"),
            "m": ("flext_tests", "m"),
            "p": ("flext_tests", "p"),
            "r": ("flext_tests", "r"),
            "s": ("flext_tests", "s"),
            "t": ("flext_tests", "t"),
            "td": ("flext_tests", "td"),
            "tf": ("flext_tests", "tf"),
            "tk": ("flext_tests", "tk"),
            "tm": ("flext_tests", "tm"),
            "u": ("flext_tests", "u"),
            "x": ("flext_tests", "x"),
        })
    )
    "Mapping of test-only aliases to flext-tests runtime targets."
    LAZY_INIT_FIXTURES_DIR: ClassVar[str] = "_fixtures"
    "Package name whose modules are governed fixture publication owners."
    LAZY_INIT_CONSTANTS_MARKER: ClassVar[str] = "Constants"
    "Class-name marker of the facade class whose bases declare facade parents."

    @unique
    class LazyInitScore(IntEnum):
        """Publication score weights electing between two export routes."""

        FACADE_ALIAS = 100
        FAMILY_SUFFIX = 25
        FOREIGN_ALIAS = -40
        FOREIGN_FAMILY = -20
        PUBLISHED = 20
        DECLARED = 15
        SELF_NAMED = 3
        GOVERNED = 10
        BARE_ALIAS = -80

    @unique
    class LazyInitMessage(StrEnum):
        """Lazy-init planning diagnostics, rendered with ``str.format``."""

        WORKSPACE_NOT_DIR = "lazy-init workspace is not a directory: {workspace}"
        SCOPE_OUTSIDE = (
            "lazy-init repository scope is missing or outside {workspace}: {root}"
        )
        TARGET_AMBIGUOUS = "lazy-init target module is ambiguous: {module}"
        TARGET_NOT_FOUND = "lazy-init target module not found: {module}"
        CONFLICTING_PLANS = "conflicting lazy-init plans for {path}"
        PLAN_SUMMARY = "Lazy-init plan: {effects} effects"
        PUBLICATION_OWNED_BY_CONFORM = (
            "lazy-init publication is owned by codegen conform; "
            "conform must publish plan_files()"
        )
        DRIFT = "init drift detected in {count} generated artifacts: {paths}"
        VIEW_OUTSIDE = "lazy-init consumer is outside its injected source view"


__all__: list[str] = ["FlextInfraConstantsCodegenLazy"]
