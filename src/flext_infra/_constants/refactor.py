"""Constants namespace for flext_infra.refactor.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from enum import StrEnum, unique
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING, ClassVar

from flext_core import c

from flext_infra._constants import (
    FlextInfraConstantsCensus,
    FlextInfraConstantsSourceCode,
)

if TYPE_CHECKING:
    from flext_infra import t


class FlextInfraConstantsRefactor:
    """Shared constants for refactor modules."""

    MOD_FAILURE_MODULE_KEY: ClassVar[str] = "module_path"
    (
        "``error_data`` key a mod planner sets to attribute its failure to one"
        " source module; the loop quarantines that module and continues."
    )
    MOD_FAILURE_CAUSES_KEY: ClassVar[str] = "module_causes"
    (
        "``error_data`` key a mod planner sets to attribute one failure to"
        " several source modules, each mapped to its own cause."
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
    AMBIGUOUS_LITERALS_REPORT_RELATIVE_PATH: ClassVar[Path] = (
        Path(FlextInfraConstantsSourceCode.REPORTS_DIR_NAME)
        / "refactor"
        / "ambiguous-literals.json"
    )
    "Literals the latest mod run kept because no rule proves their constant."
    LAZY_ENGINE_DOMAINS: ClassVar[Mapping[str, tuple[str, str]]] = MappingProxyType({
        "flext_cli._utilities._xlsx": ("openpyxl", "Cli"),
    })
    "Private utility package to engine distribution import and type namespace."
    OPERATION_IMPORTS: ClassVar[frozenset[str]] = frozenset({
        "jsonschema",
        "markdown_it",
    })
    "Libraries reached through a lazy package only when the operation runs."
    IMPORT_NORMALIZATION_MAX_PASSES: ClassVar[int] = 24
    "Fixed-point pass ceiling for import normalization."
    IMPORT_LAW_OTHER_LAYER: ClassVar[str] = "other"
    "Import-layer slot of a module whose path names no declared layer."
    ROPE_ALIAS_VALUE: ClassVar[str] = "type-alias-value"
    ROPE_FIELD_ANNOTATION: ClassVar[str] = "variable-annotation"
    ROPE_TYPE_PARAMETER: ClassVar[str] = "type-parameter-expression"
    ROPE_ANNOTATION_ROLES: ClassVar[frozenset[str]] = frozenset({
        "parameter-annotation",
        "return-annotation",
        ROPE_FIELD_ANNOTATION,
        ROPE_TYPE_PARAMETER,
    })
    IMPORT_LAW_ANNOTATION_READERS: ClassVar[frozenset[str]] = frozenset({
        "get_type_hints",
        "get_annotations",
    })
    "Readers that evaluate a module's postponed annotations at runtime."
    IMPORT_LAW_FAMILY_BASE_FILE: ClassVar[str] = "base.py"
    "File name of a private family's leaf base module."
    IMPORT_LAW_ROOT_SINGLETONS: ClassVar[frozenset[str]] = frozenset({
        "config",
        "settings",
    })
    "Root singletons and import layers of the config/settings law (ADR-005)."
    IMPORT_LAW_GUARD_ERRORS: ClassVar[tuple[type[ImportError], ...]] = (
        ImportError,
        ModuleNotFoundError,
    )
    "Exceptions whose handlers make a ``try`` around imports an import guard."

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
    class FamilyFlattenOperation(StrEnum):
        """Closed semantic operations admitted by installed family rules."""

        FLATTEN_SINGLE_WRAPPER = "flatten-single-wrapper"

    @unique
    class FamilyCollisionPolicy(StrEnum):
        """Closed member-name collision policies for family transformations."""

        PREFIX_WRAPPER = "prefix-wrapper"

    """Sole authority mapping one finding class to its report count field.

    Every count writer and validator derives from this map; adding a class
    member extends this map once, never a second hand-written list.
    """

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

    @unique
    class RopeContractOperation(StrEnum):
        """Closed operations admitted by the native contract catalog."""

        RESTRUCTURE = "restructure"
        MATERIALIZE_DELEGATIONS = "materialize-delegations"
        MATERIALIZE_FACADE_SURFACE = "materialize-facade-surface"
        NORMALIZE_EXHAUSTIVE_ENUM = "normalize-exhaustive-enum"
        NORMALIZE_MODEL_ENVELOPES = "normalize-model-envelopes"
        NORMALIZE_OPAQUE_MUTABLE_PORTS = "normalize-opaque-mutable-ports"
        RELOCATE_TYPING_DECLARATION = "relocate-typing-declaration"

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

    @unique
    class ModCallback(StrEnum):
        """Callbacks that ``make mod`` runs by their public selector."""

        PRODUCTION_USAGE = "production-usage"
        IMPORT_NORMALIZATION = "import-normalization"
        DOMAIN_MODULES = "domain-modules"
        FACADE_COMPONENTS = "facade-components"
        DUPLICATE_APPLY = "duplicate-apply"
        CENSUS_INLINE = "census-inline"
        ACCESSOR_RENAME = "accessor-rename"
        CLI_RUNTIME_MIGRATION = "cli-runtime-migration"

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
    # Issue code of a module the project's runtime import graph places in a
    # cycle (ENFORCE-006); the graph, not a syntax rule, decides it.
    CODEMOD_IMPORT_CYCLE_CODE: ClassVar[str] = "ban-cyclic-import"
    # Issue code of an import outside the one canonical lazy form.
    CODEMOD_IMPORT_FORM_CODE: ClassVar[str] = "ban-noncanonical-import"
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
    # Rope restructure argument that types a capture by one builtin class:
    # Rope evaluates builtins through its ``__builtins__`` namespace.
    ROPE_BUILTIN_TYPE_CONSTRAINT_PREFIX: ClassVar[str] = "type=__builtins__."
    "Catalog directory of fixture values for the stable generated utilities."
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

    NAMESPACE_PYTEST_MODULE_PREFIX: ClassVar[str] = "test_"
    "Pytest module prefix exempt from production loose-object structure checks."
    NAMESPACE_PYTEST_MODULE_SUFFIXES: ClassVar[frozenset[str]] = frozenset({
        "_test.py",
        "_tests.py",
    })
    "Pytest module suffixes exempt from production loose-object structure checks."
    NAMESPACE_PYTEST_CONFTEST_MODULE: ClassVar[str] = "conftest.py"
    "Pytest plugin module whose public names are hooks and fixtures."

    # --- Symbol/identifier patterns ---
    IDENTIFIER_PATTERN: ClassVar[t.RegexPattern] = re.compile(r"\b[A-Za-z_]\w*\b")
    "Regex: Python identifier word boundary match."
    MEMBER_DOT_PATTERN: ClassVar[t.RegexPattern] = re.compile(r"\s*\.\s*")
    "Regex: the dot of a member read, which brackets may put on another line."
    CONSTRUCTOR_MEMBERS: ClassVar[tuple[str, ...]] = ("__new__", "__init__")
    "Members a call of a class runs, also when no source class declares them."
    PUBLICATION_FORMS: ClassVar[tuple[str, ...]] = (
        "an operation of the root facade, composed by its MRO",
        "a class declared in a root module",
        "a port of the root protocols",
    )
    "The forms, in election order, by which a package root publishes a capability."


__all__: list[str] = ["FlextInfraConstantsRefactor"]
