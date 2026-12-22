"""Constants namespace for flext_infra.refactor.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from enum import StrEnum, unique
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING, ClassVar

from flext_core import c

from flext_infra._constants import (
    FlextInfraConstantsBase,
    FlextInfraConstantsCensus,
    FlextInfraConstantsSourceCode,
)

if TYPE_CHECKING:
    from flext_infra import t


class FlextInfraConstantsRefactor:
    """Shared constants for refactor modules."""

    @unique
    class NativeRuleSeverity(StrEnum):
        """Severity values in the native scanner diagnostic wire protocol."""

        ERROR = "error"
        WARNING = "warning"
        INFO = "info"
        HINT = "hint"

    MOD_FAILURE_MODULE_KEY: ClassVar[str] = "module_path"
    (
        "``error_data`` key a mod planner sets to attribute its failure to one"
        " source module; the loop quarantines that module and continues."
    )
    MOD_WRITTEN_FILES_KEY: ClassVar[str] = "written_files"
    (
        "``error_data`` key the shared publisher sets when its failure follows"
        " files it already wrote; such a failure is never external drift."
    )
    MOD_EVIDENCE_FILE_MODE: ClassVar[int] = 0o644
    "Canonical permission bits for structured mod evidence."
    ACCESSOR_MIGRATION_REPORT_RELATIVE_PATH: ClassVar[Path] = (
        Path(FlextInfraConstantsSourceCode.REPORTS_DIR_NAME)
        / "refactor"
        / "accessor-migration.json"
    )
    "Canonical single-file evidence snapshot for the latest accessor migration."
    LINT_REPORT_COUNT_LINE: ClassVar[t.RegexPattern] = re.compile(
        r"^- lint: (?:PASS|FAIL) \((\d+) issues\)$",
        re.MULTILINE,
    )
    """The check report's generated lint line; its count is the repo's lint column."""
    IMPORT_NORMALIZATION_MAX_PASSES: ClassVar[int] = 24
    "Fixed-point pass ceiling for import normalization."
    IMPORT_LAW_OTHER_LAYER: ClassVar[str] = "other"
    "Import-layer slot of a module whose path names no declared layer."
    IMPORT_LAW_BASE_LAYER: ClassVar[str] = "base"
    "Import-layer slot every runtime alias that names no layer stands for."
    IMPORT_LAW_ROOT_SINGLETONS: ClassVar[frozenset[str]] = frozenset({
        "config",
        "settings",
    })
    "Root singletons and import layers of the config/settings law (ADR-005)."
    IMPORT_LAW_LAYER_ZERO_ROOTS: ClassVar[frozenset[str]] = frozenset({"lazy"})
    """Module roots classified layer zero: the lazy loader alone.

    The lazy loader runs before a package root installs its lazy exports, so
    it cannot import its own namespace without a cycle; it is the only
    exception (operator decision 2026-11-19). Every other module, settings and
    config included, imports through the lazy package initializer: a root
    executes only the lazy loader, so no other module re-enters the bootstrap.
    The modules the loader itself executes stay layer zero through the
    captured bootstrap closure.
    """
    IMPORT_LAW_PYTEST_PLUGIN_GROUP: ClassVar[str] = "pytest11"
    """Entry-point group whose registered modules are layer zero for pytest.

    pytest loads these plugin modules before any project facade exists, so
    they import pytest/hypothesis directly (ADR-028 Decision 10 ruling). The
    module set is read from the installed distributions, never listed.
    """
    IMPORT_LAW_GUARD_ERRORS: ClassVar[frozenset[str]] = frozenset({
        "ImportError",
        "ModuleNotFoundError",
    })
    "Exceptions whose handlers make a ``try`` around imports an import guard."
    IMPORT_LAW_FAMILY_BASE_FILE: ClassVar[str] = "base.py"
    "File name of a private family's leaf base module."

    @unique
    class ImportPlacement(StrEnum):
        """Where the import law places one imported binding."""

        RUNTIME = "runtime"
        "The module import block."
        TYPING = "typing"
        "The module ``if TYPE_CHECKING:`` block (typing-only reverse edge)."
        BOUND = "bound"
        "Nowhere new: an equal module-level import already binds it."
        STAY = "stay"
        "Its current place: a reverse runtime use or a foreign binding."

    @unique
    class ModScanCommand(StrEnum):
        """Public mod scan modes recorded in structured evidence."""

        SCAN = "scan"
        APPLY = "apply"

    @unique
    class FamilyFlattenOperation(StrEnum):
        """Closed semantic operations admitted by installed family rules."""

        FLATTEN_SINGLE_WRAPPER = "flatten-single-wrapper"

    @unique
    class FamilyCollisionPolicy(StrEnum):
        """Closed member-name collision policies for family transformations."""

        PREFIX_WRAPPER = "prefix-wrapper"

    @unique
    class ModScanFindingClass(StrEnum):
        """Mutability class derived from one rule contract."""

        ACTIONABLE = "actionable"
        DETECTION_ONLY = "detection_only"
        NON_ACTIONABLE_WITH_FIX = "non_actionable_with_fix"
        DEFERRED_SOURCE_DRIFT = "deferred_source_drift"

    """Sole authority mapping one finding class to its report count field.

    Every count writer and validator derives from this map; adding a class
    member extends this map once, never a second hand-written list.
    """

    @unique
    class CodemodRelocation(StrEnum):
        """Rope relocation a detection-only rule names in its metadata.

        The engine's own capability set: a rule declares which relocation
        repairs its findings, and the namespace phase runs that relocation
        over what the rule captured:

        - ``family-declaration``: move the declaration ``$NAME`` (a typing
          alias, a Protocol or any other class, a function, or a static or
          class method) to the module of facade family ``$FAMILY`` that
          carries the declaring module's domain, rewiring every consumer;
        - ``future-annotations``: add the future import to the file;
        - ``module-import``: hoist the matched import statement to the
          module import block;
        - ``package-root-import``: rebind ``$NAME`` from ``$MODULE`` to that
          module's top-level package;
        - ``own-package-import``: rebind ``$NAME`` from ``$MODULE`` to the
          project's own package.
        """

        FAMILY_DECLARATION = "family-declaration"
        FUTURE_ANNOTATIONS = "future-annotations"
        MODULE_IMPORT = "module-import"
        PACKAGE_ROOT_IMPORT = "package-root-import"
        OWN_PACKAGE_IMPORT = "own-package-import"

    @unique
    class RopeFunctionKind(StrEnum):
        """Native Rope kinds of a method a family relocation transfers whole."""

        STATICMETHOD = "staticmethod"
        CLASSMETHOD = "classmethod"

    PRIMITIVE_OWNER_OPERAND_COUNT: ClassVar[int] = 2
    "Exact operand count of a primitive owner: its module and public expression."

    @unique
    class FacadeMemberKind(StrEnum):
        """Kind of runtime object a facade member binds; config maps it to an owner."""

        EXCEPTION = "exception"
        ENUM = "enum"
        CONSTANT = "constant"
        PROTOCOL = "protocol"
        MODEL = "model"
        MODEL_DECLARATION = "model-declaration"
        TYPE = "type"
        FUNCTION = "function"

    FACADE_MEMBER_TYPING_MODULES: ClassVar[frozenset[str]] = frozenset({
        "typing",
        "types",
        "typing_extensions",
    })
    "Modules whose objects are typing forms (unions, literals, generic aliases)."

    @unique
    class FacadeMemberPlacement(StrEnum):
        """Whether a foreign facade member's owner already exposes it."""

        EXPOSED = "exposed"
        MISSING = "missing"

    FACADE_MEMBER_RELOCATE_SHAPE: ClassVar[str] = "relocate-facade-member"
    "Generated rule shape moving every foreign reference to its owner letter."
    FACADE_LIBRARY_MEMBER_SHAPE: ClassVar[str] = "ban-library-named-facade-member"
    "Generated rule shape banning a library-named facade member outside families."
    COMPOSITION_ROOT_COLLISION_SHAPE: ClassVar[str] = (
        "ban-composition-root-member-collision"
    )
    "Generated rule shape failing two unrelated services composed with one member."
    FACADE_MEMBER_RETIRE_SHAPE: ClassVar[str] = "retire-foreign-facade-member"
    "Generated rule shape deleting the duplicate a non-owner letter declares."
    FACADE_MEMBER_WRONG_LAYER_SHAPE: ClassVar[str] = "facade-member-wrong-layer"
    "Generated rule shape guiding a declaration whose owner binds nothing yet."
    FACADE_MEMBER_REFERENCE_VAR: ClassVar[str] = "REF"
    "Metavariable binding a ``letter.member`` reference in relocation rules."
    FACADE_MEMBER_NAME_VAR: ClassVar[str] = "NAME"
    "Metavariable binding a declared member name in retirement rules."

    FAMILY_COMPOSE_MODULES: ClassVar[Sequence[str]] = (
        "constants",
        "models",
        "protocols",
        "typings",
        "utilities",
    )
    "Public family compose module leaves the family-shape amendment sanctions."

    @unique
    class RopeContractOperation(StrEnum):
        """Closed operations admitted by the native contract catalog."""

        RESTRUCTURE = "restructure"
        MATERIALIZE_DELEGATIONS = "materialize-delegations"
        MATERIALIZE_FACADE_SURFACE = "materialize-facade-surface"
        NORMALIZE_EXHAUSTIVE_ENUM = "normalize-exhaustive-enum"
        NORMALIZE_MODEL_ENVELOPES = "normalize-model-envelopes"
        NORMALIZE_OPAQUE_MUTABLE_PORTS = "normalize-opaque-mutable-ports"

    @unique
    class SemanticCutoverPhase(StrEnum):
        """Semantic ``make mod`` cutovers planned by ``u.Infra``."""

        DECLARATION_RELOCATION = "declaration-relocation"
        CLASS_NESTING = "class-nesting"
        EXTERNAL_MODEL_OWNER = "external-model-owner"
        CONSTANT_CONSUMERS = FlextInfraConstantsCensus.CensusRule.CONSTANT_CONSUMERS
        CONTRACT_NORMALIZATION = "contract-normalization"
        COMPAT_ALIAS = "compat-alias"
        FACADE_BASE = "facade-base"
        MODEL_FIELDS = "model-fields"

    RK_FORBIDDEN_IMPORTS: ClassVar[str] = "forbidden_imports"
    RK_REDUNDANT_TYPE_TARGETS: ClassVar[str] = "redundant_type_targets"
    RK_TARGET_MODULES: ClassVar[str] = "target_modules"
    RK_MODULE_RENAMES: ClassVar[str] = "module_renames"
    RK_IMPORT_SYMBOL_RENAMES: ClassVar[str] = "import_symbol_renames"
    RK_SIGNATURE_MIGRATIONS: ClassVar[str] = "signature_migrations"
    RK_METHOD_ORDER: ClassVar[str] = "method_order"
    RK_ORDER: ClassVar[str] = "order"
    RK_ALLOW_ALIASES: ClassVar[str] = "allow_aliases"
    RK_ALLOW_TARGET_SUFFIXES: ClassVar[str] = "allow_target_suffixes"
    # Native native engine language of every generated utility rule.
    CODEMOD_PYTHON_LANGUAGE: ClassVar[str] = "Python"
    # Rust-regex pattern that matches no text: a generated utility whose
    # source of truth is empty still exists, so a referencing rule loads.
    CODEMOD_NEVER_MATCH_REGEX: ClassVar[str] = r"\b\B"
    # Separator of a generated rule id: '<shape>--<qualifier>'.
    CODEMOD_GENERATED_ID_SEPARATOR: ClassVar[str] = "--"
    # Generated rule shape that rewires an inline type set to the constant
    # declaring it: 'type-set--<constant path>'.
    CODEMOD_TYPE_SET_SHAPE: ClassVar[str] = "type-set"
    # Generated rule shape that fails and rewires every read of a constant
    # whose annotation carries the stdlib compat marker: 'compat-read'.
    CODEMOD_COMPAT_READ_SHAPE: ClassVar[str] = "compat-read"
    # Message grammar of the compat marker (operator-ruling-2026-10-24-
    # deprecated-signature-window): "compat: <old> -> <new>; fix: <rewire>".
    CODEMOD_COMPAT_MESSAGE_PATTERN: ClassVar[str] = (
        r"^compat: (?P<old>[A-Za-z_][\w.]*) -> (?P<new>[A-Za-z_][\w.]*); fix: .+$"
    )
    # Role the import-law classifier gives a layer-zero module.
    IMPORT_LAW_LAYER_ZERO_ROLE: ClassVar[str] = "layer0"
    # Generated shape of the facade boundary: a library import outside the
    # c/t/p/m/u families (ADR-028, ENFORCE-070/093).
    CODEMOD_EXTERNAL_IMPORT_SHAPE: ClassVar[str] = (
        "ban-external-import-outside-facade-family"
    )
    # Role the import-law classifier gives a facade-family module.
    IMPORT_LAW_FAMILY_ROLE: ClassVar[str] = "family"
    # Issue code of a module the project's runtime import graph places in a
    # cycle (ENFORCE-006); the graph, not a syntax rule, decides it.
    CODEMOD_IMPORT_CYCLE_CODE: ClassVar[str] = "ban-cyclic-import"
    # Issue code of a service or test importing outside the isolation law.
    CODEMOD_SERVICE_ISOLATION_CODE: ClassVar[str] = "ban-service-coupling"
    # Issue code of a pending entry that no longer violates the isolation law.
    CODEMOD_SERVICE_PENDING_CODE: ClassVar[str] = "stale-service-pending"
    # Tooling overlay one project declares, relative to its root.
    PROJECT_TOOLING_PATH: ClassVar[str] = "config/tooling.yaml"
    # Facade letters a service or a test may import (operator, 2026-12-22).
    SERVICE_ISOLATION_ALIASES: ClassVar[frozenset[str]] = frozenset({
        "c",
        "t",
        "p",
        "m",
        "u",
        "r",
        "s",
        "e",
        "h",
        "x",
    })
    # Project modules, beside the facade families, a service may import from.
    SERVICE_ISOLATION_MODULES: ClassVar[frozenset[str]] = frozenset({
        "base",
        "config",
        "settings",
    })
    # Project modules only a test may import from.
    SERVICE_ISOLATION_TEST_MODULES: ClassVar[frozenset[str]] = frozenset({
        "api",
        "cli",
    })
    # A module-level ``NAME = NEW`` binding between these identifier shapes
    # is a compatibility alias unless the module's own ``__all__`` publishes
    # NAME; dunder and private names never match.
    COMPAT_ALIAS_NAME_PATTERN: ClassVar[str] = r"^[A-Za-z][A-Za-z0-9_]+$"
    COMPAT_ALIAS_TARGET_PATTERN: ClassVar[str] = r"^[A-Za-z]\w*$"
    # FLEXT family facades (Pattern-B peers) whose letter rebind the
    # facade-base phase rewires; a Pattern-A consumer keeps its letter base.
    FACADE_FAMILY_CLASS_PATTERN: ClassVar[str] = r"^(?:Tests)?Flext[A-Z]"
    # Line prefix ``refactor mod --check`` prints before each source an
    # unpublished Rope candidate would write; the codemod gate reads it.
    CODEMOD_PENDING_PUBLICATION_PREFIX: ClassVar[str] = (
        "mod: pending semantic publication "
    )
    # Issue code of a source a pending Rope publication would rewrite.
    CODEMOD_PENDING_PUBLICATION_CODE: ClassVar[str] = "pending-semantic-publication"
    CODEMOD_CONFIG_FILENAME: ClassVar[str] = "sgconfig.yml"
    # Static rules are data under the one rule root, config/rules: the
    # rope phase data and text rules. The same relative path names a governed
    # checkout's catalog and the copy a distribution ships as <pkg>/config.
    CODEMOD_RULES_RELPATH: ClassVar[Path] = Path("config") / "rules"
    CODEMOD_ROPE_RULES_RELPATH: ClassVar[Path] = CODEMOD_RULES_RELPATH / "rope"
    # Rope contract catalogue: the packaged universal rules, then the optional
    # same-path overlay a governed repository declares for its own symbols.
    CODEMOD_ROPE_CONTRACTS_RELPATH: ClassVar[Path] = (
        CODEMOD_ROPE_RULES_RELPATH / "contracts.yaml"
    )
    # Accessor renames and field normalizations the accessor migration proves.
    CODEMOD_ROPE_ACCESSOR_MIGRATIONS_RELPATH: ClassVar[Path] = (
        CODEMOD_ROPE_RULES_RELPATH / "accessor-migrations.yaml"
    )
    CLI_RUNTIME_MIGRATION_RULE_PREFIX: ClassVar[str] = "infra-cli-runtime-migration"
    "Rule-id prefix of the retired u.Cli runtime shapes the loop migrates."
    # Static enforcement catalog: one row per enforcement law and its owners.
    # Rope restructure argument that binds a capture to one qualified identity.
    ROPE_NAME_CONSTRAINT_PREFIX: ClassVar[str] = "name="
    # Rope restructure argument that types a capture by one builtin class:
    # Rope evaluates builtins through its ``__builtins__`` namespace.
    ROPE_BUILTIN_TYPE_CONSTRAINT_PREFIX: ClassVar[str] = "type=__builtins__."
    "Catalog directory of fixture values for the stable generated utilities."
    CODEMOD_TEST_CONFIGS_KEY: ClassVar[str] = "testConfigs"
    CODEMOD_TEST_DIR_KEY: ClassVar[str] = "testDir"
    CODEMOD_SCOPE_KEY: ClassVar[str] = "scope"
    CODEMOD_SCOPE_UNIVERSAL: ClassVar[str] = "universal"
    # Declarative sed-by-list rules: one list entry drives one regex rewrite
    # across the governed scan surface with an exact expected-count receipt.
    # The sed-by-list catalogue has one declared owner per governed repository:
    # config/rules/mod/sed.yaml, whose schema the file itself documents. The
    # engine previously looked for a `text_rules.yml` that exists nowhere in
    # the tree, so the phase was wired but inert and the declared catalogue was
    # read by nothing.
    CODEMOD_TEXT_RULES_FILENAME: ClassVar[str] = "sed.yaml"
    # Declarative text-rule path derived from the filename SSOT.
    CODEMOD_TEXT_RULES_RELPATH: ClassVar[Path] = (
        CODEMOD_RULES_RELPATH / "mod" / CODEMOD_TEXT_RULES_FILENAME
    )
    CODEMOD_TEXT_RULES_KEY: ClassVar[str] = "rules"
    CODEMOD_TEXT_KEY_ID: ClassVar[str] = "id"
    CODEMOD_TEXT_KEY_DESCRIPTION: ClassVar[str] = "description"
    CODEMOD_TEXT_KEY_INCLUDE: ClassVar[str] = "include"
    CODEMOD_TEXT_KEY_EXCLUDE: ClassVar[str] = "exclude"
    CODEMOD_TEXT_KEY_DISTRIBUTIONS: ClassVar[str] = "distributions"
    CODEMOD_TEXT_KEY_FIND: ClassVar[str] = "find"
    CODEMOD_TEXT_KEY_REPLACE: ClassVar[str] = c.MergeStrategy.REPLACE
    CODEMOD_TEXT_KEY_FLAGS: ClassVar[str] = "flags"
    CODEMOD_TEXT_KEY_EXPECTED: ClassVar[str] = "expected"
    CODEMOD_TEXT_KEY_CAPTURE_EQUALS: ClassVar[str] = "capture_equals"
    CODEMOD_TEXT_KEY_RENDER: ClassVar[str] = "render"

    @unique
    class ModTextRender(StrEnum):
        """Closed renderers a text rule names instead of a replace template."""

        PROMOTED_COMMAND_HEADER = "promoted-command-header"

    CODEMOD_TEXT_FLAG_NAMES: ClassVar[Mapping[str, int]] = MappingProxyType({
        "IGNORECASE": re.IGNORECASE,
        "MULTILINE": re.MULTILINE,
        "DOTALL": re.DOTALL,
    })
    TYPING_DEFINITION_FILES: ClassVar[frozenset[str]] = frozenset({
        "constants.py",
        "_constants",
        "typings.py",
        "_typings",
        "protocols.py",
        "_protocols",
    })
    """Declaration layers where a runtime ``t`` dependency would invert layering."""
    TYPING_INLINE_UNION_CANONICAL_MAP: ClassVar[Mapping[frozenset[str], str]] = (
        MappingProxyType({
            frozenset({"str", "int", "float", "bool"}): "t.Primitives",
            frozenset({"int", "float"}): "t.Numeric",
            frozenset({"str", "int", "float", "bool", "datetime"}): "t.Scalar",
        })
    )

    RULE_TABLE_HEADERS: ClassVar[Sequence[str]] = (
        FlextInfraConstantsBase.RK_ID,
        FlextInfraConstantsBase.NAME,
        FlextInfraConstantsBase.RK_DESCRIPTION,
        FlextInfraConstantsBase.RK_ENABLED,
        FlextInfraConstantsBase.RK_SEVERITY,
    )
    # NOTE: DOMAIN_PACKAGES/PLATFORM_PACKAGES were removed: member layers
    # derive from the declared per-member `flext-layer` attribute in
    # .gitmodules through u.Infra.workspace_member_layer_names (standalone
    # = no members, same topology contract as the modernizer). The
    # violation-classification token/priority lists had zero consumers and
    # were exterminated.
    INTEGRATION_CLASS_PREFIXES: ClassVar[tuple[str, ...]] = (
        "FlextTap",
        "FlextTarget",
        "FlextDbt",
    )
    "Class name prefixes that identify integration projects."

    TYPING_FACTORY_ASSIGN_RE: ClassVar[t.RegexPattern] = re.compile(
        r"^(\w+)\s*=\s*(?:(?:\w+\.)*)?"
        r"(?:TypeVar|ParamSpec|TypeVarTuple|NewType)\s*\(",
        re.MULTILINE,
    )
    "Matches TypeVar/ParamSpec/TypeVarTuple/NewType assignments."
    MIN_METHODS_FOR_REORDER: ClassVar[int] = 2
    "Minimum method count before class method reordering is attempted."

    # --- Method category StrEnum (was: plain class MethodCategory) ---
    @unique
    class MethodCategory(StrEnum):
        """Canonical method category identifiers for FLEXT reordering."""

        MAGIC = "magic"
        PROPERTY = "property"
        STATIC = "static"
        CLASS = "class"
        PUBLIC = "public"
        PROTECTED = "protected"
        PRIVATE = "private"

    NAMESPACE_PRIVATE_BASE_MODULE: ClassVar[str] = "_base.py"
    "Private base module name allowed to host private FLEXT base contracts."
    NAMESPACE_PYTEST_MODULE_PREFIX: ClassVar[str] = "test_"
    "Pytest module prefix exempt from production loose-object structure checks."
    NAMESPACE_PYTEST_MODULE_SUFFIXES: ClassVar[frozenset[str]] = frozenset({
        "_test.py",
        "_tests.py",
    })
    "Pytest module suffixes exempt from production loose-object structure checks."
    NAMESPACE_PYTEST_CONFTEST_MODULE: ClassVar[str] = "conftest.py"
    "Pytest plugin module whose public names are hooks and fixtures."

    ACCESSOR_WARNING_PREFIXES: ClassVar[frozenset[str]] = frozenset({
        "get_",
        "set_",
        "is_",
    })
    "Public accessor prefixes to rename (drop the prefix or use a canonical name)."

    # --- Symbol/identifier patterns ---
    IDENTIFIER_PATTERN: ClassVar[t.RegexPattern] = re.compile(r"\b[A-Za-z_]\w*\b")
    "Regex: Python identifier word boundary match."


__all__: list[str] = ["FlextInfraConstantsRefactor"]
