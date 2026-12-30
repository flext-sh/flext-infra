"""CLI-related constants for flext-infra.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping
from importlib.metadata import EntryPoint
from types import MappingProxyType
from typing import ClassVar


class FlextInfraConstantsCli:
    """Shared CLI flag vocabularies and route tables."""

    PROCESS_SUCCESS_EXIT_CODE: ClassVar[int] = 0
    "Exit code reported by a command group that completed successfully."
    PROCESS_TIMEOUT_EXIT_CODE: ClassVar[int] = 124
    "Exit code emitted by the canonical wall-time limiter."
    PROCESS_COMMAND_NOT_FOUND_EXIT_CODE: ClassVar[int] = 127
    "POSIX shell exit code for an executable that could not be located or started."
    PROCESS_SIGNAL_EXIT_OFFSET: ClassVar[int] = 128
    "POSIX shell offset used to encode a terminating signal."
    PROCESS_EXIT_ERROR_CODE: ClassVar[str] = "EXTERNAL_PROCESS_EXIT"
    "Stable result error code for non-zero external process exits."

    _SHARED_BOOL_FLAG_VALUES: ClassVar[tuple[str, ...]] = (
        "--apply",
        "--check",
        "--check-only",
        "--dry-run",
        "--fail-fast",
        "--verbose",
        "--quiet",
        "--no-fail",
        "--no-pip-check",
        "--skip-check",
        "--skip-comments",
        "--audit",
    )
    _SHARED_VALUE_FLAG_VALUES: ClassVar[tuple[str, ...]] = (
        "--checks",
        "--docstring-min",
        "--repository-root",
        "--projects",
        "--project",
        "--module",
        "--namespace",
        "--gates",
        "--what",
        "--format",
        "--output",
        "--report",
        "--output-dir",
        "--json-output",
        "--reports-dir",
        "--ruff-args",
        "--operation",
        "--branch",
        "--base",
        "--signer",
        "--allowed-signers",
        "--expected-gates",
        "--commit-sha",
        "--output",
    )
    SHARED_BOOL_FLAGS: ClassVar[frozenset[str]] = frozenset(_SHARED_BOOL_FLAG_VALUES)
    SHARED_VALUE_FLAGS: ClassVar[frozenset[str]] = frozenset(_SHARED_VALUE_FLAG_VALUES)
    CLI_GROUP_RUN: ClassVar[str] = "run"
    CLI_GROUP_DESCRIPTIONS: ClassVar[Mapping[str, str]] = MappingProxyType({
        "check": "Lint gates and pyrefly settings management",
        "codegen": "Code generation and workspace standardization",
        "validate": "Infrastructure validators and diagnostics",
        "deps": "Dependency detection and modernization",
        "docs": "Documentation audit, fix, build, generate, validate",
        "maintenance": "Python version enforcement",
        "refactor": "Declarative refactoring and modernization",
        "release": "Release orchestration",
        CLI_GROUP_RUN: "Run a command under the host resource budget",
        "workspace": "Workspace detection, environment, and member propagation",
    })
    CLI_GROUP_OWNERS: ClassVar[Mapping[str, EntryPoint]] = MappingProxyType({
        name: EntryPoint(
            name=name, value=f"flext_infra.services:{owner}", group="flext_infra.groups"
        )
        for name, owner in (
            ("check", "FlextInfraCodegenRoutes.check_routes"),
            ("codegen", "FlextInfraCodegenRoutes.codegen_routes"),
            ("validate", "FlextInfraValidationCommandRoutes.validate_routes"),
            ("deps", "FlextInfraCodegenRoutes.deps_routes"),
            ("docs", "FlextInfraValidationRoutes.docs_routes"),
            ("maintenance", "FlextInfraValidationRoutes.maintenance_routes"),
            ("refactor", "FlextInfraRefactorRoutes.refactor_routes"),
            ("release", "FlextInfraReleaseRoutes.release_routes"),
            ("workspace", "FlextInfraWorkspaceRoutes.workspace_routes"),
        )
    })
    "The route table builder of each group, imported when the group runs."
    CLI_RUN_OWNER: ClassVar[EntryPoint] = EntryPoint(
        name=CLI_GROUP_RUN,
        value="flext_infra.services:FlextInfraRunPlatform.execute",
        group="flext_infra.groups",
    )
    "The executor of the one group that has no routes."
    CLI_PROCESS_OWNER: ClassVar[EntryPoint] = EntryPoint(
        name="process",
        value="flext_infra:u.Cli.process_main",
        group="flext_infra.cli",
    )
    "The launcher for execution as a Python module."
    CLI_GROUP_ARGUMENTS_OWNER: ClassVar[EntryPoint] = EntryPoint(
        name="group-arguments",
        value="flext_infra:u.Cli.reorder_prefixed_options",
        group="flext_infra.cli",
    )
    "The argument normalizer for commands in registered groups."


__all__: tuple[str, ...] = ("FlextInfraConstantsCli",)
