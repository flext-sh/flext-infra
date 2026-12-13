"""Centralized constants for the check subpackage.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
import re
from collections.abc import Mapping, Sequence
from enum import StrEnum, unique
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING, ClassVar

from flext_core import c

from flext_infra._constants import FlextInfraConstantsConfig
from flext_infra._pytest import FlextInfraPytestProfileChild

if TYPE_CHECKING:
    from flext_infra import t


class FlextInfraConstantsCheck(FlextInfraConstantsConfig):
    """Check infrastructure constants."""

    AST_GREP_DOCS_URL: ClassVar[str] = "https://ast-grep.github.io/"
    LINT: ClassVar[str] = "lint"
    FORMAT: ClassVar[str] = "format"
    # The one finding the formatter itself must satisfy: a surviving E501
    # after the format pass means the destination's width is unsatisfiable.
    FORMATTER_UNSATISFIED_CODE: ClassVar[str] = "E501"
    MARKDOWN: ClassVar[str] = "markdown"
    MARKDOWN_FORMAT: ClassVar[str] = "markdown-format"
    MARKDOWN_CODE: ClassVar[str] = "markdown-code"
    SMELLS: ClassVar[str] = "smells"
    CUBIC: ClassVar[str] = "cubic"
    FRESH_IMPORT: ClassVar[str] = "fresh-import"
    CONFLICT_MARKERS: ClassVar[str] = "conflict-markers"
    DEPS: ClassVar[str] = "deps"
    RUNTIME_INTEGRITY: ClassVar[str] = "runtime-integrity"
    # Runtime-integrity component proving uv.lock matches its manifest.
    LOCK_FRESHNESS: ClassVar[str] = "lock-freshness"
    # Runtime-integrity component proving the installed .venv matches uv.lock.
    ENVIRONMENT_SYNC: ClassVar[str] = "environment-sync"
    # Native ``uv sync --check`` and ``uv lock --check`` exit for an outdated
    # environment or lock; any other uv error keeps its own native message.
    ENVIRONMENT_STALE_EXIT_CODE: ClassVar[int] = 1
    LOCK_STALE_REMEDY: ClassVar[str] = (
        "uv.lock does not match the declared requirements; only `make upg`"
        " changes requirements and locks, run `make upg`."
    )
    UPG_REPAIR_GATE_IDS: ClassVar[tuple[str, ...]] = (DEPS,)
    """Repairs that change resolution metadata: only ``make upg`` applies them,
    in the same pass that locks, so ``make check`` never drifts a lock."""
    # Repair named when a runtime-integrity component reports its known defect.
    RUNTIME_INTEGRITY_REMEDIES: ClassVar[Mapping[str, str]] = MappingProxyType({
        ENVIRONMENT_SYNC: (
            "installed environment does not match uv.lock; run `make setup`."
        ),
    })
    ENFORCEMENT_CATALOG: ClassVar[str] = "enforcement-catalog"
    PYDANTIC_CENSUS: ClassVar[str] = "pydantic-census"

    GATE_TOOLS_BY_KIND: ClassVar[
        Mapping[
            FlextInfraConstantsConfig.GateKind,
            Mapping[
                str,
                tuple[str, str, bool, bool, FlextInfraConstantsConfig.GateStage],
            ],
        ]
    ] = MappingProxyType({
        FlextInfraConstantsConfig.GateKind.EXTERNAL: MappingProxyType({
            "lint": (
                "Ruff Linter",
                "https://docs.astral.sh/ruff/",
                True,
                True,
                FlextInfraConstantsConfig.GateStage.COMMIT,
            ),
            "format": (
                "Ruff Formatter",
                "https://docs.astral.sh/ruff/formatter/",
                False,
                True,
                FlextInfraConstantsConfig.GateStage.COMMIT,
            ),
            "security": (
                "Bandit",
                "https://bandit.readthedocs.io/",
                False,
                False,
                FlextInfraConstantsConfig.GateStage.CI,
            ),
            "markdown": (
                "rumdl",
                "https://rumdl.dev/",
                True,
                False,
                FlextInfraConstantsConfig.GateStage.COMMIT,
            ),
            "markdown-format": (
                "rumdl",
                "https://rumdl.dev/",
                False,
                False,
                FlextInfraConstantsConfig.GateStage.COMMIT,
            ),
            "markdown-code": (
                "Ruff",
                "https://docs.astral.sh/ruff/",
                True,
                False,
                FlextInfraConstantsConfig.GateStage.COMMIT,
            ),
            "duplication": (
                "jscpd",
                "https://github.com/kucherenko/jscpd",
                False,
                False,
                FlextInfraConstantsConfig.GateStage.PUSH,
            ),
            CUBIC: (
                "cubic",
                "https://www.cubic.dev",
                False,
                False,
                FlextInfraConstantsConfig.GateStage.CI,
            ),
        }),
        FlextInfraConstantsConfig.GateKind.TYPE_CHECKER: MappingProxyType({
            "pyrefly": (
                "Pyrefly",
                "https://github.com/facebook/pyrefly",
                False,
                True,
                FlextInfraConstantsConfig.GateStage.CI,
            ),
        }),
        FlextInfraConstantsConfig.GateKind.INFRA: MappingProxyType({
            RUNTIME_INTEGRITY: (
                "Flext Runtime Integrity",
                "internal://flext-infra/runtime-integrity",
                False,
                False,
                FlextInfraConstantsConfig.GateStage.PUSH,
            ),
            CONFLICT_MARKERS: (
                "Git Conflict Markers",
                "internal://flext-infra/conflict-markers",
                False,
                False,
                FlextInfraConstantsConfig.GateStage.COMMIT,
            ),
            "loc-cap": (
                "scc",
                "https://github.com/boyter/scc",
                False,
                False,
                FlextInfraConstantsConfig.GateStage.PUSH,
            ),
            ENFORCEMENT_CATALOG: (
                "Flext Static Enforcement Catalog",
                "internal://flext-infra/enforcement-catalog",
                False,
                False,
                FlextInfraConstantsConfig.GateStage.PUSH,
            ),
            PYDANTIC_CENSUS: (
                "Flext Pydantic Domain Census",
                "internal://flext-infra/pydantic-census",
                False,
                False,
                FlextInfraConstantsConfig.GateStage.PUSH,
            ),
            FRESH_IMPORT: (
                "Flext Fresh-Process Import Gate",
                "internal://flext-infra/fresh-import",
                False,
                False,
                FlextInfraConstantsConfig.GateStage.PUSH,
            ),
            DEPS: (
                "Flext Dependency Declaration Gate",
                "internal://flext-infra/deps",
                True,
                False,
                FlextInfraConstantsConfig.GateStage.PUSH,
            ),
            "index-declarations": (
                "Flext Index Declarations Gate",
                "internal://flext-infra/index-declarations",
                False,
                False,
                FlextInfraConstantsConfig.GateStage.PUSH,
            ),
            SMELLS: (
                "Flext Code Smell Detector",
                "internal://flext-infra/smells",
                False,
                False,
                FlextInfraConstantsConfig.GateStage.PUSH,
            ),
            "codemod": (
                "ast-grep",
                AST_GREP_DOCS_URL,
                False,
                True,
                FlextInfraConstantsConfig.GateStage.PUSH,
            ),
            "layout": (
                "Flext Project Layout Gate",
                "internal://flext-infra/layout",
                False,
                False,
                FlextInfraConstantsConfig.GateStage.PUSH,
            ),
            "direnv": (
                "Flext Direnv Environment Contract Gate",
                "internal://flext-infra/direnv",
                False,
                False,
                FlextInfraConstantsConfig.GateStage.PUSH,
            ),
        }),
    })
    """Sole gate registry; each gate is declared once under its catalog owner.

    Each row carries the gate's SARIF tool identity (name, URL), its
    ``make check`` repair policy, whether the checker accepts one declared file
    via the file-gate verbs, and the earliest approval stage its cost admits
    (``GateStage``), from which every context's check partition derives.
    """
    GATE_ENFORCES: ClassVar[Mapping[str, t.StrTuple]] = MappingProxyType({
        "markdown-code": ("ENFORCE-021",),
        "pyrefly": ("ENFORCE-053",),
    })
    """Enforcement law ids a registered gate claims as a whole.

    The enforcement catalog derives from these claims beside the other owners'
    declarations; a claim by an unregistered gate is inactive.
    """
    # Ratchet that only goes down: a fix-bearing rule claims its law, then this
    # count drops in the same change.
    ENFORCEMENT_UNCLAIMED_FIX_RULES: ClassVar[int] = 125
    """Active packaged ast-grep rules that carry a ``fix`` and claim no law."""
    GATE_KINDS: ClassVar[Mapping[str, FlextInfraConstantsConfig.GateKind]] = (
        MappingProxyType({
            gate: kind for kind, tools in GATE_TOOLS_BY_KIND.items() for gate in tools
        })
    )
    GATE_STAGES: ClassVar[Mapping[str, FlextInfraConstantsConfig.GateStage]] = (
        MappingProxyType({
            gate: tool[4]
            for tools in GATE_TOOLS_BY_KIND.values()
            for gate, tool in tools.items()
        })
    )
    """Earliest approval stage of every built-in gate, read from its row."""
    TYPE_CHECKER_GATES: ClassVar[frozenset[str]] = frozenset(
        GATE_TOOLS_BY_KIND[FlextInfraConstantsConfig.GateKind.TYPE_CHECKER],
    )
    SARIF_TOOL_INFO: ClassVar[Mapping[str, tuple[str, str]]] = MappingProxyType({
        gate: (tool[0], tool[1])
        for tools in GATE_TOOLS_BY_KIND.values()
        for gate, tool in tools.items()
    })
    ALLOWED_GATES: ClassVar[frozenset[str]] = frozenset(SARIF_TOOL_INFO)
    CANONICAL_GATE_IDS: ClassVar[tuple[str, ...]] = tuple(SARIF_TOOL_INFO)
    CANONICAL_FIXABLE_GATE_IDS: ClassVar[tuple[str, ...]] = tuple(
        gate
        for tools in GATE_TOOLS_BY_KIND.values()
        for gate, tool in tools.items()
        if tool[2]
    )
    """Independent repair policy; formatting remains owned by Make fmt and
    resolution metadata by Make upg (``UPG_REPAIR_GATE_IDS``)."""
    CANONICAL_FILE_GATE_IDS: ClassVar[tuple[str, ...]] = tuple(
        gate
        for tools in GATE_TOOLS_BY_KIND.values()
        for gate, tool in tools.items()
        if tool[3]
    )
    """Gates whose checker accepts one declared file via ``make <verb>-file``."""

    CHECK_FAIL_FAST_DEFAULT: ClassVar[bool] = False
    """Run every independent quality gate unless fail-fast is requested."""
    SCAN_RACE_ATTEMPTS: ClassVar[int] = 3
    """Capture attempts before a concurrent-source-change race fails loud."""
    SCAN_RACE_BACKOFF_SECONDS: ClassVar[float] = 1.0
    """Pause between capture attempts losing the concurrent-write race."""
    UNION_GATE_MIN_PROJECTS: ClassVar[int] = 2
    """Project count from which a multi-root gate runs once over their union."""
    SERVICE_FAIL_FAST: ClassVar[bool] = True
    """Stop mutating service workflows at the first failed project or rule."""
    NATIVE_CODE_WITNESS_MARSHAL_VERSION: ClassVar[int] = 2
    """Complete CPython code encoding without reference or interning flags."""
    NATIVE_TUPLE_REPEAT_LIMIT: ClassVar[int] = 255
    """Largest literal repeat count read as closed tuple constructor data."""

    PYTEST_SELECTED_COLLECTION_OPTION: ClassVar[str] = "--flext-selected-collection"
    PYTEST_SUITE_STOP_OPTION: ClassVar[str] = "--flext-suite-stop-monotonic"
    PYTEST_CASE_TIMEOUT_DISABLED_SECONDS: ClassVar[int] = 0
    """Native pytest-timeout sentinel disabling per-item deadlines."""
    PYTEST_WORKER_RESTARTS_DISABLED: ClassVar[int] = 0
    """Native xdist sentinel prohibiting replacement of crashed workers."""
    PYTEST_TESTMON_ACTIVATION_DESTS: ClassVar[tuple[str, ...]] = (
        "testmon",
        "testmon_noselect",
        "testmon_nocollect",
        "testmon_forceselect",
    )
    """pytest-testmon option destinations that open its SQLite datafile."""
    PYTEST_TESTMON_DISABLE_DEST: ClassVar[str] = "no-testmon"
    """pytest-testmon option destination that overrides every activation."""
    PYTEST_COLLECTION_MANIFEST_OPTION: ClassVar[str] = "--flext-collection-manifest"
    PYTEST_CONFIG_RECEIPTS_OPTION: ClassVar[str] = "--flext-config-receipts"
    """Directory of typed config receipts that Testmon records per test."""
    PYTEST_BENCHMARK_STORAGE_OPTION: ClassVar[str] = "--benchmark-storage"
    """Native pytest-benchmark storage option for private phase output."""
    PYTEST_CONFIG_RECEIPT_SUFFIX: ClassVar[str] = ".sha256"
    """Suffix of one config leaf receipt (Testmon fingerprints it as one block)."""
    PYTEST_CONFIG_RECEIPT_DEPTH: ClassVar[int] = 3
    """Attribute depth of a typed config leaf (root.namespace.file.section)."""
    PYTEST_CONFIG_WHOLE_READS: ClassVar[frozenset[str]] = frozenset({
        "__dict__",
        "__getstate__",
        "__pydantic_serializer__",
        "model_copy",
        "model_dump",
        "model_dump_json",
    })
    """Attributes through which a model node is read as a whole."""
    PYTEST_CONFIG_SPAWN_EVENTS: ClassVar[frozenset[str]] = frozenset({
        "os.fork",
        "os.posix_spawn",
        "os.spawn",
        "os.system",
        "subprocess.Popen",
    })
    """Audit events that start a child process able to read config itself."""
    PYTEST_TESTMON_COLLECT_PLUGIN: ClassVar[str] = "TestmonCollect"
    """Name under which pytest-testmon registers its recording plugin."""
    PYTEST_WORKER_COLLECTION_KEY: ClassVar[str] = "flext_collection_manifest"
    """Native xdist worker-output key carrying the observed manifest as JSON."""
    PYTEST_PROFILE_PROCESS_DIRECTORY_ENV: ClassVar[str] = (
        "FLEXT_PYTEST_PROFILE_PROCESS_DIRECTORY"
    )
    PYTEST_PROFILE_CHILD_ROOT_ENV: ClassVar[str] = "FLEXT_PYTEST_PROFILE_CHILD_ROOT"
    PYTEST_SELECTION_PROFILE_FILENAME: ClassVar[str] = "testmon-selection.pstats"
    PYTEST_INVENTORY_PROFILE_FILENAME: ClassVar[str] = "testmon-inventory.pstats"
    PYTEST_PROFILE_CLOCK_MODULE: ClassVar[str] = "flext_infra._pytest.clock"
    PYTEST_PROFILE_BOOTSTRAP: ClassVar[str] = (
        FlextInfraPytestProfileChild.bootstrap_stub(PYTEST_PROFILE_CLOCK_MODULE)
    )
    PYTEST_PROFILE_LAUNCHER: ClassVar[str] = FlextInfraPytestProfileChild.launcher_stub(
        PYTEST_PROFILE_CLOCK_MODULE,
        PYTEST_PROFILE_CHILD_ROOT_ENV,
        PYTEST_PROFILE_PROCESS_DIRECTORY_ENV,
    )
    """Parent-free ``python -c`` payloads projected from their real owner.

    ``FlextInfraPytestProfileChild`` owns the child transport and renders
    these stubs from its live module, class and method identities, so the
    embedded transport logic has exactly one authored source. The launcher
    accepts ``<output.pstats> <pytest args...>`` and enables run-owned
    startup instrumentation for descendants, including pytester children,
    while still executing the existing site customization. The stdlib
    loader resolves the clock without importing the parent package.
    Pytest installs assertion rewriting before any plugin package is
    imported; its ``SystemExit`` still sets the native exit status.
    """

    @unique
    class SarifSchema(StrEnum):
        """Supported SARIF schema identities."""

        V2_1_0 = "https://raw.githubusercontent.com/oasis-tcs/sarif-spec/main/Schemata/sarif-schema-2.1.0.json"

    @unique
    class SarifVersion(StrEnum):
        """Supported SARIF format versions."""

        V2_1_0 = "2.1.0"

    @unique
    class GateSeverity(StrEnum):
        """Severity levels accepted by gate output parsers."""

        ERROR = "error"
        WARNING = "warning"
        NOTE = "note"

    @unique
    class CheckPhase(StrEnum):
        """Distinct source-admission and complete-check evidence partitions."""

        PRIMARY = "primary"
        COMPLETE = "complete"

    @unique
    class CheckGateSet(StrEnum):
        """Gate inventory a Make verb asks the checker to resolve at runtime.

        ``check`` resolves the CI or local partition from the declared CI
        token, ``fix`` the repair-capable gates, ``fmt`` the formatter gates
        and ``upg`` the resolution-metadata repairs, so no generated projection
        enumerates a gate id.
        """

        CHECK = "check"
        FIX = "fix"
        FMT = "fmt"
        UPG = "upg"

    @unique
    class EnforcementEngine(StrEnum):
        """Owner engine whose declaration claims an enforcement law id."""

        AST_GREP = "ast-grep"
        RUFF = "ruff"
        GATE = "gate"
        CODEGEN = "codegen"

    ACCESSOR_PREFIX_UTIL_ID: ClassVar[str] = "accessor-forbidden-prefix"
    "Generated ast-grep util projecting tooling accessor-policy prefixes."
    RUFF_SELECT_ALL: ClassVar[str] = "ALL"

    @unique
    class ToolOutcome(StrEnum):
        """How a completed tool run ended, read from its exit and its report.

        ``CLEAN`` and ``FINDINGS`` are runs the tool completed; only ``ERROR``
        (a status the tool does not declare, a timeout, a signal, or a findings
        status with nothing reported) breaks a repair verb. Findings stay
        reported and are enforced by ``make check``
        (operator-rulings-2026-10-01-lint-automation, ruling d).
        """

        CLEAN = "clean"
        FINDINGS = "findings"
        ERROR = "error"

    @unique
    class LintFixRecipe(StrEnum):
        """Repair the lint gate applies to a finding Ruff reports without a fix.

        The tooling owner maps each Ruff rule name to one recipe; ``make check``
        applies Ruff's own fixes first and then the recipe of every finding
        left, so no rule code or repair text lives in the gate.
        """

        RETURNS_SECTION = "returns-section"
        YIELDS_SECTION = "yields-section"
        RAISES_SECTION = "raises-section"
        EXTRANEOUS_RAISES = "extraneous-raises"
        SUMMARY_DOCSTRING = "summary-docstring"
        COPYRIGHT_NOTICE = "copyright-notice"
        STATIC_METHOD = "static-method"
        NORMALIZE_IMPORTS = "normalize-imports"
        WRAP_LONG_LINE = "wrap-long-line"

    SERVICE_BASE_ROOTS: ClassVar[frozenset[str]] = frozenset({"FlextService", "s"})
    """Roots whose service operations remain public instance methods (ADR-019).

    Core discovery excludes static methods, class methods and properties.
    """

    CHECK_REPORT_MARKDOWN_FILENAME: ClassVar[str] = "check-report.md"
    "Human-readable check report written beside the SARIF report."
    CHECK_REPORT_SARIF_FILENAME: ClassVar[str] = "check-report.sarif"
    "SARIF 2.1.0 check report: the machine-readable findings owner of ``check run``."
    CHECK_PROFILE_FILENAME: ClassVar[str] = "check.pstats"
    "Optional native profile of the captured checker in its invocation directory."
    CHECK_REPORT_RELATIVE_PATH: ClassVar[Path] = Path(CHECK_REPORT_SARIF_FILENAME)
    "Repository-relative path to the latest check receipt."
    TEST_REPORT_RELATIVE_PATH: ClassVar[Path] = Path("test-report.json")
    "Repository-relative path to the latest test receipt."
    RUFF_FORMAT_FILE_RE: ClassVar[t.RegexPattern] = re.compile(
        r"^\s*-->\s*(.+?):\d+:\d+\s*$",
    )
    MARKDOWN_RE: ClassVar[t.RegexPattern] = re.compile(
        r"^(?P<file>.*?):(?P<line>\d+):(?P<col>\d+):\s+\[(?P<code>MD\d+)\]\s+(?P<msg>.*)$",
    )
    MARKDOWN_FIXED_SUFFIX: ClassVar[str] = "[fixed]"
    "rumdl text-output suffix marking a finding its mutating pass repaired."
    MARKDOWN_PROJECTED_BLOCK_MASK: ClassVar[str] = "<!-- -->"
    "Lint-neutral line replacing each inner line of a foreign projected block."
    MARKDOWN_STDIN_BATCH_SEPARATOR: ClassVar[str] = "\0"
    "rumdl ``--stdin-batch`` delimiter after each path and after each content."
    MARKDOWN_MKDOCS_NESTED_ITEM_RULE: ClassVar[str] = "MD007"
    "rumdl rule reporting a bullet nested below its ordered parent's MkDocs column."
    MARKDOWN_MKDOCS_ITEM_CONTENT_RULE: ClassVar[str] = "MD077"
    "rumdl rule reporting loose item content below its owner's MkDocs column."
    MARKDOWN_MKDOCS_LIST_RULES: ClassVar[tuple[str, ...]] = (
        MARKDOWN_MKDOCS_NESTED_ITEM_RULE,
        MARKDOWN_MKDOCS_ITEM_CONTENT_RULE,
    )
    (
        "Phase order of the ``make check`` re-indent: a nested item moves before "
        "the content whose column its new position sets."
    )
    MARKDOWN_MKDOCS_LIST_INDENT: ClassVar[int] = 4
    "Python-Markdown ``tab_length``: an item's blocks sit four columns per level."
    MARKDOWN_LIST_MAX_MARKER_GAP: ClassVar[int] = 4
    (
        "CommonMark: past four spaces after a marker the text is indented code, "
        "so the item's content starts one column after the marker."
    )
    MARKDOWN_PER_FILE_FLAVOR_TABLE: ClassVar[str] = "per-file-flavor"
    "rumdl native table mapping path globs to their Markdown flavor."
    MARKDOWN_MKDOCS_FLAVOR: ClassVar[str] = "mkdocs"
    "rumdl flavor of documents rendered by MkDocs (Python-Markdown)."
    MARKDOWN_LIST_MARKER_RE: ClassVar[t.RegexPattern] = re.compile(
        r"(?P<indent> *)(?P<marker>\d{1,9}[.)]|[-+*])(?P<gap> *)(?P<text>.*)",
        re.ASCII,
    )
    "CommonMark list item opening a line: indentation, marker, gap, text."
    MARKDOWN_PARAGRAPH_INTERRUPTIONS: ClassVar[tuple[t.RegexPattern, ...]] = (
        re.compile(r" *(?:>|#{1,6}(?: |$)|`{3}|~{3})"),
        re.compile(r" *[-=]+ *$"),
        re.compile(r" *(?:[*_] *){3,}$"),
    )
    "CommonMark block starts (quote, heading, fence; setext underline; thematic"
    " break) that end a paragraph instead of continuing it lazily."
    MARKDOWN_FORMAT_DIFF_HEADERS: ClassVar[tuple[str, str]] = ("--- ", "+++ ")
    MARKDOWN_FORMAT_RE: ClassVar[t.RegexPattern] = re.compile(
        # Prettier applies terminal SGR styling to the warning label in CI.
        r"^\[(?:\x1b\[[0-9;]*m)*warn(?:\x1b\[[0-9;]*m)*\]"
        r"\s+(?P<file>\S+\.md)\s*$",
        re.MULTILINE,
    )
    (
        "``rumdl fmt --check`` unified-diff header pair naming one file the "
        "formatter would rewrite; consecutive lines carry the same path."
    )
    RUFF_COMPLETED_EXIT_CODES: ClassVar[frozenset[int]] = frozenset({0, 1})
    "Ruff exit statuses of a completed run (clean, or diagnostics reported)."
    MARKDOWN_CODE_LANGUAGE: ClassVar[str] = "python"
    "Fence language prefix (``python``, ``python3``) the embedded-code gates own."
    MARKDOWN_CODE_HIDDEN_LANGUAGES: ClassVar[frozenset[str]] = frozenset({"", "tex"})
    "Unlabeled or mistyped fence languages hiding Python; a declared ``text`` stays."
    MARKDOWN_CODE_PYTHON_DECLARATIONS: ClassVar[tuple[type[ast.AST], ...]] = (
        ast.Import,
        ast.ImportFrom,
        ast.FunctionDef,
        ast.AsyncFunctionDef,
        ast.ClassDef,
    )
    "AST nodes that make a fence body Python source rather than prose or data."
    MARKDOWN_CODE_HIDDEN_FENCE_MESSAGE: ClassVar[str] = (
        "compiling Python is hidden behind a `{language}` fence; label it "
        "`python` so this gate validates it (fix via `make check`)"
    )
    "Gate diagnostic for Python hidden behind a neutral fence language."
    MARKDOWN_CODE_BROKEN_FENCE_MESSAGE: ClassVar[str] = (
        "embedded Python fence does not compile; fix the example or tag a "
        "non-Python fragment with its real language"
    )
    "Gate diagnostic for a Python fence that does not compile."
    MARKDOWN_CODE_DOCTEST_PROMPT: ClassVar[str] = ">>>"
    "Interactive prompt every stdlib doctest example starts with."
    MARKDOWN_CODE_SOURCE_FORMAT: ClassVar[str] = "{}_b{}.py"
    "Temp-file name for one extracted block: sanitized doc path plus block index."
    MARKDOWN_CODE_SKIP_MARKER: ClassVar[str] = "notest"
    (
        "Existing fence marker (pytest-markdown-docs) "
        "opting a block out of code validation."
    )
    MARKDOWN_CODE_SOURCE_RE: ClassVar[t.RegexPattern] = re.compile(
        r"(?P<file>[^\s/:]+_b\d+\.py)(?::(?P<line>\d+))?",
    )
    "Extracted-source name (``MARKDOWN_CODE_SOURCE_FORMAT``) inside any ruff line."
    VALID_GATE_SEVERITIES: ClassVar[frozenset[str]] = frozenset(GateSeverity)
    "Severity levels accepted by gate output parsers — derived from GateSeverity."
    BANDIT_RESULTS_KEY: ClassVar[str] = "results"
    PYREFLY_ERRORS_KEY: ClassVar[str] = "errors"
    PYREFLY_ZERO_ERRORS_RECEIPT: ClassVar[str] = "INFO 0 errors"
    "Exact successful stderr receipt emitted by Pyrefly's per-file check."

    SCC_BINARY: ClassVar[str] = "scc"
    CLI_DIRENV: ClassVar[str] = "direnv"
    DIRENV_EXIT_STATUS_LINE: ClassVar[str] = "direnv: error exit status"
    "Generic trailer direnv prints after a failing .envrc; never the cause."
    SCC_PYTHON_LANG: ClassVar[str] = "Python"
    "scc language key the 200-LOC cap enforces; "
    "templates (.j2/.mk), schemas (.json), and config (.yml/.toml) are not modules."

    # --- qlty smells gate (code-smell architecture violations) SSOT ---
    QLTY_BINARY: ClassVar[str] = "qlty"
    QLTY_CONFIG_DIRNAME: ClassVar[str] = ".qlty"
    QLTY_CONFIG_FILENAME: ClassVar[str] = "qlty.toml"
    SMELLS_QLTY_ARGS: ClassVar[Sequence[str]] = (
        "smells",
        "--sarif",
        "--include-tests",
        "--no-snippets",
        "--quiet",
        "--no-upgrade-check",
    )
    "Smells scan arguments; the gate appends explicit targets, scanned in full."
    SMELLS_RULE_PREFIX: ClassVar[str] = "qlty:"

    # --- cubic AI-review gate SSOT ---
    CUBIC_BINARY: ClassVar[str] = "cubic"
    "Cubic executable name resolved from the process PATH."
    CUBIC_API_KEY_ENV: ClassVar[str] = "CUBIC_API_KEY"
    "Headless credential variable cubic reads; the gate never stores it."
    CUBIC_REVIEW_ARGS: ClassVar[Sequence[str]] = ("review", "-b", "--json")
    "Branch review with base auto-detection, one JSON object on stdout."
    CUBIC_FINDINGS_EXIT_CODE: ClassVar[int] = 1
    "Exit status cubic uses when the review reports findings."
    CUBIC_HEADLESS_ENV: ClassVar[Mapping[str, str]] = MappingProxyType({
        "CUBIC_DISABLE_AUTOUPDATE": "1",
        "CUBIC_DISABLE_LSP_DOWNLOAD": "1",
        "CUBIC_DISABLE_GIT_AI": "true",
    })
    "Deterministic headless flags: mise owns the pinned CLI, not auto-update."
    # --- jscpd duplication gate SSOT (flext-infra owns the
    # jscpd plugin behind one centralized `make check` verb; its config is
    # rendered from this typed SSOT at scan time, never a hand-maintained file).
    JSCPD_BINARY: ClassVar[str] = "jscpd"
    (
        "Provisioned by mise from codegen.toolchain.tools entry 'jscpd'; "
        "never a runner or a version here."
    )

    JSCPD_MODE: ClassVar[str] = "strict"
    JSCPD_MIN_LINES: ClassVar[int] = 10
    "Minimum lines for a clone (R2: 10 lines = 62 tokens per consumption-law.md)."
    JSCPD_MIN_TOKENS: ClassVar[int] = 62
    "Minimum tokens for a clone (R2: 10 lines ≈ 62 tokens)."
    JSCPD_THRESHOLD_PERCENT: ClassVar[int] = 0
    "Zero tolerance — every owned clone is an error."
    JSCPD_SCOPE_DIRNAMES: ClassVar[Sequence[str]] = (
        "src",
        "tests",
        "scripts",
        "examples",
        "templates",
        "config",
    )
    (
        "Canonical scope: source, tests, scripts, examples, "
        "templates, config (R2 consumer+family)."
    )
    JSCPD_REPORT_DIRNAME: ClassVar[str] = ".reports/jscpd"
    JSCPD_CONFIG_FILENAME: ClassVar[str] = ".jscpd.generated.json"
    JSCPD_REPORT_FILENAME: ClassVar[str] = "jscpd-report.json"
    JSCPD_REPORTERS: ClassVar[Sequence[str]] = (
        "json",
        "sarif",
    )
    (
        "Native jscpd 5.x reporters: JSON feeds the typed evidence pipeline; "
        "SARIF feeds the coordinated multi-session review surface. Both are "
        "written beside each other in the shared report directory."
    )
    JSCPD_FORMAT_EXTENSIONS: ClassVar[Mapping[str, Sequence[str]]] = MappingProxyType({
        "python": ("py", "pyi"),
        "yaml": ("yaml", "yml"),
        "django": ("j2",),
        "markdown": ("md",),
    })
    (
        "Declared scan languages and their extensions: the jscpd include set. "
        "Python sources, declared YAML trees, Jinja projections and Markdown "
        "documentation parsed in place; every other language (Dockerfiles, "
        "shell, JSON) is outside the gate by declaration, never by an ignore "
        "list."
    )
    # Lint-Rule Change Freeze record (FLEXT ADR-028 Decision 16, amended
    # 2026-12-12): operator authorization of 2026-12-12 for key
    # JSCPD_FORMAT_EXTENSIONS; old value (python, yaml, j2); new value
    # (python, yaml, j2, markdown); reason: make the duplication gate catch
    # duplicated documentation. The scan scope keys are unchanged.
    # NOTE: JSCPD_IGNORE_PATTERNS was removed: the duplication gate derives
    # its ignore list from the declared sgconfig fixture topology, the
    # generated-surface and snapshot declarations, the artifact
    # resolver_owned emission type, and the declared exclusion registry
    # (parameterized case fixtures, part containers, helper modules).
    # No hand-maintained pattern list remains.

    # --- Extended duplication gate (R2 consumer+family scope) ---
    JSCPD_CONSUMER_FAMILY_SCOPE: ClassVar[bool] = True
    "When true, extend scan scope to consumer+family via [tool.flext.project] keys."
    JSCPD_STRUCTURAL_BAN_FORMS: ClassVar[bool] = True
    (
        "When true, ban structural forms only for mechanisms "
        "with published canonical owner."
    )

    # --- Manual-command blocker (AGENTS.md `Build & Test`) SSOT ---
    MANUAL_CMD_BLOCKED_TOOLS: ClassVar[frozenset[str]] = frozenset({
        "ruff",
        "pytest",
        "pyrefly",
    })
    MANUAL_CMD_BLOCKED_GIT: ClassVar[frozenset[str]] = frozenset({
        "commit",
        "add",
        "push",
        "tag",
    })
    MANUAL_CMD_REWRITE_TOOLS: ClassVar[frozenset[str]] = frozenset({"ast-grep"})
    MANUAL_CMD_RUNNERS: ClassVar[frozenset[str]] = frozenset({"python", "python3"})
    MANUAL_CMD_UV_RUN_VALUE_OPTIONS: ClassVar[frozenset[str]] = frozenset({
        "--default-index",
        "--directory",
        "--env-file",
        "--extra",
        "--find-links",
        "--from",
        "--group",
        "--index",
        "--index-url",
        "--index-strategy",
        "--keyring-provider",
        "--link-mode",
        "--no-extra",
        "--no-group",
        "--only-group",
        "--package",
        "--prerelease",
        "--project",
        "--python",
        "--python-platform",
        "--resolution",
        "--with",
        "--with-editable",
        "--with-requirements",
    })
    "``uv run`` options that consume the following token before the real command."
    MANUAL_CMD_WRAPPERS: ClassVar[frozenset[str]] = frozenset({
        "env",
        "time",
        "nohup",
        "xargs",
        "sudo",
        c.HandlerType.COMMAND,
        "nice",
        "ionice",
        "stdbuf",
    })
    MANUAL_CMD_REWRITE_FLAGS: ClassVar[frozenset[str]] = frozenset({
        "--rewrite",
        "-U",
        "--update-all",
    })
    MANUAL_CMD_SEGMENT_RE: ClassVar[t.RegexPattern] = re.compile(
        r"&&|\|\||;|\||\n|`|\$\(",
    )

    # --- Net-LOC-delta validator (§3.5) SSOT ---
    REFACTOR_COMMIT_LABELS: ClassVar[frozenset[str]] = frozenset({
        "refactor",
        "deduplicate",
        "cleanup",
        "yagni",
        "simplify",
    })


__all__: list[str] = ["FlextInfraConstantsCheck"]
