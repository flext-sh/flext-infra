"""Selector-free Make and project-tool constants.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from enum import StrEnum
from typing import TYPE_CHECKING, ClassVar

from flext_infra._constants import FlextInfraConstantsConfig

if TYPE_CHECKING:
    from flext_infra import t


class FlextInfraConstantsMake(FlextInfraConstantsConfig):
    """One canonical vocabulary shared by generated Make and its services."""

    class HostPressureLevel(StrEnum):
        """Host memory-pressure level published by the host-budget owner."""

        NORMAL = "normal"
        HIGH = "high"
        CRITICAL = "critical"

    class PytestExecutionMode(StrEnum):
        """Keep test inventory scope distinct from dependency selection.

        GLOBAL_INCREMENTAL is FULL's scope without slow items (operator order
        2026-12-02) and uses Testmon to select impacted cases. INCREMENTAL
        retains the local/slow partition. FULL executes the complete inventory
        once and records it in Testmon under its own marker scope.
        HARNESS selects only the harness gates the other scopes deselect,
        through Testmon, under the harness that provides their inputs.
        """

        INCREMENTAL = "incremental"
        GLOBAL_INCREMENTAL = "global-incremental"
        FULL = "full"
        COVERAGE = "coverage"
        HARNESS = "harness"

        @property
        def is_global(self) -> bool:
            """Whether the inventory retains FULL's external and CI marker scope."""
            return self in {self.GLOBAL_INCREMENTAL, self.FULL, self.HARNESS}

        @property
        def is_incremental(self) -> bool:
            """Whether testmon selects impacted cases before suite execution."""
            return self in {self.INCREMENTAL, self.GLOBAL_INCREMENTAL, self.HARNESS}

        @property
        def records_testmon(self) -> bool:
            """Whether the run opens the Testmon database (selecting or not)."""
            return self.is_incremental or self is self.FULL

    MAKE_ASSIGNMENT_RE: ClassVar[t.RegexPattern] = re.compile(
        r"^[A-Za-z_][A-Za-z0-9_]*\s*(?::?:|\?|\+)?=",
    )
    MAKE_DIRECTIVE_RE: ClassVar[t.RegexPattern] = re.compile(
        r"^(?:export|unexport|override|include|-include|sinclude|vpath)\b",
    )
    MAKE_CONDITIONAL_RE: ClassVar[t.RegexPattern] = re.compile(
        r"^(?:else\b|endif\b|ifeq\b|ifneq\b|ifdef\b|ifndef\b)",
    )
    MAKE_TARGET_CONVERGE_ALL: ClassVar[str] = "_builtin_converge_all"
    "Private Make target running generation, repair and formatting to a fixed point."
    MAKE_REPOSITORY_ROOT: ClassVar[str] = "REPOSITORY_ROOT"
    "Make variable the workspace orchestrator passes to attached members."
    VERB_CLEAN: ClassVar[str] = "clean"
    VERB_VALIDATE: ClassVar[str] = "validate"
    VERB_PUBLISH: ClassVar[str] = "publish"
    VERB_RUN: ClassVar[str] = "run"
    VERB_CHECKS: ClassVar[str] = "checks"
    VERB_SONARCLOUD_SYNC: ClassVar[str] = "sonarcloud-sync"
    VERB_SONARCLOUD_ISSUES: ClassVar[str] = "sonarcloud-issues"
    VERB_SETUP: ClassVar[str] = "setup"
    VERB_CHECK: ClassVar[str] = "check"
    VERB_CHECK_FULL: ClassVar[str] = "check-full"
    VERB_TEST: ClassVar[str] = "tests"
    VERB_TEST_FULL: ClassVar[str] = "tests-full"
    ADMISSION_FULL_FORMS: ClassVar[tuple[str, ...]] = ("mod-full",)
    "Admission names of full forms without a separate public Make verb."
    VERB_TEST_HARNESS: ClassVar[str] = "tests-harness"
    VERB_NATIVE_GATE: ClassVar[str] = "native-gate"
    RUFF_UNSAFE_FIXES_FLAG: ClassVar[str] = "--unsafe-fixes"
    RUFF_CACHE_ENVIRONMENT_VARIABLE: ClassVar[str] = "RUFF_CACHE_DIR"
    """Ruff's immutable external cache-directory environment contract."""
    TEMPORARY_DIRECTORY_VARIABLE: ClassVar[str] = "TMPDIR"
    """Declared temporary root under which pytest keeps its own basetemp."""
    CLI_GROUP_CHECK: ClassVar[str] = "check"
    CLI_GROUP_CODEGEN: ClassVar[str] = "codegen"
    CLI_GROUP_DEPS: ClassVar[str] = "deps"
    CLI_GROUP_DOCS: ClassVar[str] = "docs"
    CLI_GROUP_MAINTENANCE: ClassVar[str] = "maintenance"
    CLI_GROUP_REFACTOR: ClassVar[str] = "refactor"
    CLI_GROUP_RELEASE: ClassVar[str] = "release"
    CLI_ROUTE_RELEASE: ClassVar[str] = "release run"
    CLI_GROUP_VALIDATE: ClassVar[str] = "validate"
    CLI_ROUTE_MAINTENANCE: ClassVar[str] = "maintenance run"
    CLI_GROUP_WORKSPACE: ClassVar[str] = "workspace"

    # Host-wide heavy-gate admission (FLEXT ADR-032).
    GATE_ADMISSION_STATE_PARTS: ClassVar[tuple[str, ...]] = ("flext", "gate-admission")
    GATE_ADMISSION_QUEUE_LOCK: ClassVar[str] = "queue.lock"
    GATE_ADMISSION_SEQUENCE_FILE: ClassVar[str] = "sequence"
    GATE_ADMISSION_TICKET_SUFFIX: ClassVar[str] = ".json"
    GATE_ADMISSION_LIVENESS_SUFFIX: ClassVar[str] = ".lock"
    GATE_ADMISSION_HEARTBEAT_DIVISOR: ClassVar[int] = 4
    GATE_ADMISSION_TICKET_ENV: ClassVar[str] = "FLEXT_GATE_ADMISSION_TICKET"
    GATE_ADMISSION_GENERATION: ClassVar[str] = "gen"
    GATE_ADMISSION_MODIFICATION: ClassVar[str] = "mod"
    GATE_ADMISSION_MODIFICATION_FULL: ClassVar[str] = "mod-full"
    GATE_ADMISSION_CHECK_CONVERGING: ClassVar[str] = "check-converge"
    GATE_ADMISSION_CHECK_FULL_CONVERGING: ClassVar[str] = "check-full-converge"
    GATE_ADMISSION_MUTATING_GATES: ClassVar[frozenset[str]] = frozenset({
        GATE_ADMISSION_GENERATION,
        GATE_ADMISSION_MODIFICATION,
        GATE_ADMISSION_MODIFICATION_FULL,
        GATE_ADMISSION_CHECK_CONVERGING,
        GATE_ADMISSION_CHECK_FULL_CONVERGING,
    })
    GATE_ADMISSION_FULL_GATES: ClassVar[frozenset[str]] = frozenset({
        VERB_CHECK_FULL,
        VERB_TEST_FULL,
        GATE_ADMISSION_MODIFICATION_FULL,
        GATE_ADMISSION_CHECK_FULL_CONVERGING,
    })
    GATE_ADMISSION_PRESSURE_FILE_ENV: ClassVar[str] = (
        "FLEXT_GATE_ADMISSION_PRESSURE_FILE"
    )
    GATE_ADMISSION_HISTORY_DIR: ClassVar[str] = "history"
    GATE_ADMISSION_HISTORY_SUFFIX: ClassVar[str] = ".jsonl"
    GATE_ADMISSION_REFUSED_EXIT_CODE: ClassVar[int] = 75
    # prek exports the running hook stage; the pre-push hook runs the full
    # matrix once per push by contract and is never repeat-limited.
    GATE_REPEAT_HOOK_STAGE_ENV: ClassVar[str] = "PREK_HOOK_STAGE"
    GATE_REPEAT_EXEMPT_HOOK_STAGE: ClassVar[str] = "pre-push"

    # Memory one concurrent read-only gate may need for a whole-program
    # analysis; the host's physical memory divided by it caps gate concurrency.
    GATE_MEMORY_RESERVATION_BYTES: ClassVar[int] = 6 * 1024 * 1024 * 1024
    PARALLEL_WORKER_CAP: ClassVar[int] = 4
    """Operator ceiling for concurrent workers (order 2026-12-05)."""
    TIMEOUT_COMMAND: ClassVar[str] = "timeout"
    TIMEOUT_KILL_AFTER_SECONDS: ClassVar[int] = 5

    ORCHESTRATOR_REMOVE_ENV_KEYS: ClassVar[Sequence[str]] = (
        "GNUMAKEFLAGS",
        "MAKEFLAGS",
        "MAKEFILES",
        "MAKELEVEL",
        "MAKEOVERRIDES",
        "MISE_DIR",
        "MISE_EXE",
        "MISE_ORIG_PATH",
        "MISE_SESSION",
        "MISE_SHELL",
        "MISE_SHIMS",
        "MISE_VERBOSE",
        "MFLAGS",
        "PYTHONDONTWRITEBYTECODE",
        "PYTHONPATH",
        "RUNTIME_ROOT",
        "UV_PROJECT",
        "UV_PROJECT_ENVIRONMENT",
        "VIRTUAL_ENV",
    )
    ORCHESTRATOR_ENV_NO_COLOR: ClassVar[str] = "NO_COLOR"
    ORCHESTRATOR_ENV_PATH: ClassVar[str] = "PATH"
    ORCHESTRATOR_ENV_PYTHONPATH: ClassVar[str] = "PYTHONPATH"
    ORCHESTRATOR_ENV_PATH_SEPARATOR: ClassVar[str] = ":"

    PYTEST_ENV_REPORTS: ClassVar[str] = "FLEXT_PYTEST_REPORTS_RAW"
    PYTEST_ENV_REPOSITORY_ROOT: ClassVar[str] = "PROJECT_ROOT"
    PYTEST_ENV_TARGET: ClassVar[str] = "FLEXT_PYTEST_TARGET_RAW"
    PYTEST_ENV_TARGET_FILE: ClassVar[str] = "FLEXT_PYTEST_TARGET_FILE"
    PYTEST_ENV_CI: ClassVar[str] = "CI"
    PYTEST_ENV_TESTMON_DATAFILE: ClassVar[str] = "TESTMON_DATAFILE"
    PYTEST_ENV_PYCACHE_PREFIX: ClassVar[str] = "PYTHONPYCACHEPREFIX"
    PYTEST_CACHE_DIRECTORY: ClassVar[str] = ".pytest_cache"
    SQLITE_DATABASE_SIDECAR_SUFFIXES: ClassVar[tuple[str, ...]] = (
        "-wal",
        "-shm",
        "-journal",
    )
    PYTEST_WARNING_EVENTS_SUFFIX: ClassVar[str] = ".warnings.jsonl"
    PYTEST_INHERITED_ENV_REMOVE_KEYS: ClassVar[Sequence[str]] = (
        "PYTEST_ADDOPTS",
        "PYTHONDONTWRITEBYTECODE",
        "PYTHONPATH",
    )


__all__: list[str] = ["FlextInfraConstantsMake"]
