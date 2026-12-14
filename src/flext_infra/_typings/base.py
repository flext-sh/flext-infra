"""Base typings for flext-infra project.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast as _ast
import pathlib
from collections.abc import Callable, Mapping, MutableMapping, MutableSet, Sequence
from datetime import date, datetime
from dis import Instruction
from types import (
    BuiltinFunctionType,
    ClassMethodDescriptorType,
    CodeType,
    FrameType,
    FunctionType,
    GetSetDescriptorType,
    MemberDescriptorType,
    MethodDescriptorType,
    MethodWrapperType,
    UnionType,
    WrapperDescriptorType,
)
from typing import Annotated, Literal

import flext_cli
from flext_cli import t
from jinja2.environment import (
    Environment as _JinjaEnvironment,
    Template as _JinjaTemplate,
)

import flext_infra


class FlextInfraTypesBase:
    """Base typings for flext-infra project."""

    @staticmethod
    def document_path(
        value: t.ValidationInput[flext_cli.p.BaseModel],
        info: flext_cli.p.ValidationInfo,
    ) -> t.ValidationInput[flext_cli.p.BaseModel]:
        """Decode a path token only for a declared configuration document.

        Returns:
            The document path or the unchanged input for strict validation.

        """
        context = info.context
        if (
            isinstance(value, str)
            and isinstance(context, Mapping)
            and context.get("kind") is flext_cli.c.ValidationInputKind.DOCUMENT
        ):
            return pathlib.Path(value)
        return value

    type DocumentPath = Annotated[
        pathlib.Path, flext_cli.m.BeforeValidator(FlextInfraTypesBase.document_path)
    ]
    type DocumentationLanguage = t.DocumentationLanguage
    "Supported project-local documentation presentation languages."
    type SignalHandler = Callable[[int, FrameType | None], object] | int | None
    "The stdlib SIGTERM action: a callable, SIG_DFL/SIG_IGN, or None."
    type ConfigLeafReads = tuple[Mapping[str, frozenset[str]], frozenset[str]]
    "One config node's receipts per leaf field, and all receipts under it."
    type ConfigLeafValue = (
        t.JsonValue
        | flext_cli.p.BaseModel
        | Mapping[str, t.JsonValue]
        | Sequence[t.JsonValue]
        | frozenset[str]
        | pathlib.Path
    )
    "One typed config leaf value as a model field holds it."
    type PythonMemberKind = Literal["alias", "attribute", "class", "function"]
    "How a module binds one top-level name: imported, assigned, or defined."
    type AstModule = _ast.Module
    type AstNode = _ast.AST
    "The one stdlib syntax tree of one exact module source in a generation run."
    type AstStatement = _ast.stmt
    "One statement node of a rope-parsed module tree."
    type AstExpression = _ast.expr
    "One expression node of a rope-parsed module tree."
    type AstSubscript = _ast.Subscript
    "One subscript expression node of a rope-parsed module tree."
    type AstClassDefinition = _ast.ClassDef
    "One class declaration node of a rope-parsed module tree."
    type AstFunctionDefinition = _ast.FunctionDef | _ast.AsyncFunctionDef
    "One function declaration node of a rope-parsed module tree."
    type AstFunctionArgument = _ast.arg
    "One function argument node of a rope-parsed module tree."
    type AstTypeParameter = _ast.type_param
    "One PEP 695 type parameter node of a rope-parsed module tree."
    type AstAssignment = _ast.Assign | _ast.AnnAssign
    "One plain or annotated assignment statement node of a rope-parsed tree."
    type AstImportFrom = _ast.ImportFrom
    "One ``from`` import statement node of a rope-parsed module tree."
    type AstIfStatement = _ast.If
    "One ``if`` statement node of a rope-parsed module tree."
    type AstRaiseStatement = _ast.Raise
    "One raise statement node of a rope-parsed module tree."
    type AstExpressionStatement = _ast.Expr
    "One expression statement node of a rope-parsed module tree."

    type Path = pathlib.Path
    "Unconstrained native filesystem path, independent of existence and kind."

    type MutableSetOf[ItemT] = MutableSet[ItemT]
    "An explicitly mutable set contract for operation-owned native state."

    type SettingsContainerInput = (
        t.JsonValue | tuple[t.JsonValue | tuple[t.JsonValue, ...], ...]
    )
    "Native option ingress before only its declaration containers are frozen."

    @staticmethod
    def _freeze_settings_container(
        value: FlextInfraTypesBase.SettingsContainerInput,
    ) -> FlextInfraTypesBase.SettingsContainerInput:
        """Freeze one YAML declaration container without rewriting its payload.

        Returns:
            The same container as a tuple when YAML supplied a list.

        """
        return tuple(value) if isinstance(value, list) else value

    type SettingsPairs = Annotated[
        tuple[
            Annotated[
                tuple[
                    Annotated[
                        str,
                        t.StringConstraints(
                            min_length=1,
                            strip_whitespace=False,
                            pattern=r"^\S+$",
                        ),
                    ],
                    t.JsonValue,
                ],
                flext_cli.m.BeforeValidator(_freeze_settings_container),
            ],
            ...,
        ],
        flext_cli.m.BeforeValidator(_freeze_settings_container),
    ]
    "Ordered JSON-compatible option pairs with last-declaration precedence."

    @staticmethod
    def _reject_blanket_mask(rule: str) -> str:
        """Return the bare Ruff rule name, rejecting ``ALL``, padding and codes.

        Normalizing here keeps the rendered TOML free of accidental padding: a
        padded name would otherwise reach a generated pyproject verbatim and no
        longer match the rule Ruff knows. Ruff identifies a rule by its
        kebab-case name (``line-too-long``), so a code (``E501``) is refused.

        Returns:
            The bare rule name.

        Raises:
            ValueError: If the value is blank padding, ``ALL``, or not a
                kebab-case Ruff rule name.

        """
        normalized = rule.strip()
        if not normalized:
            message = "a Ruff exemption must name a rule, not blank padding."
            raise ValueError(message)
        if normalized.upper() == "ALL":
            message = (
                "ALL is not a Ruff exemption: it masks every rule, present and "
                "future. Name each suppressed rule instead."
            )
            raise ValueError(message)
        if not (normalized.islower() and normalized.replace("-", "").isalnum()):
            message = (
                f"{normalized!r} is not a Ruff rule name: name the rule in "
                "kebab-case (line-too-long), never by its code (E501)."
            )
            raise ValueError(message)
        return normalized

    type PlanSourceTimestamp = str | date | datetime | None
    "Native YAML timestamp ingress; dates retain their original precision."
    type DocsRenderedArtifactTuple = tuple[Path, Path, str | None]
    "Rendered document destination, source, and optional project owner."

    type RegexPattern = t.RegexPattern
    "Compiled regex pattern for string matching."
    type RegexMatch = t.RegexMatch
    "Regex match object for string patterns."
    type JinjaEnvironment = _JinjaEnvironment
    "Jinja2 template rendering environment."
    type JinjaTemplate = _JinjaTemplate
    "Jinja2 template object."
    type NativeCode = CodeType
    "Exact interpreter code identity accepted by disassembly and native encoding."
    type NativeFunction = FunctionType
    "Exact interpreter function identity retaining its actual executable storage."
    type NativeBuiltinCallable = BuiltinFunctionType | MethodWrapperType
    "The two interpreter callable types with native receiver metadata."
    type NativeDescriptor = (
        GetSetDescriptorType
        | MemberDescriptorType
        | ClassMethodDescriptorType
        | MethodDescriptorType
        | WrapperDescriptorType
    )
    "Exact interpreter descriptor identities accepted by native observation."
    type NativeOperand = (
        flext_cli.p.AttributeProbe | type[flext_cli.p.AttributeProbe] | UnionType | None
    )
    "A passively observed value, including native class identities and nulls."
    type NativeType = type[flext_cli.p.AttributeProbe | UnionType]
    "Exact native type owners, including the interpreter's union type."
    type NativeClassDeclarations = Mapping[str, tuple[tuple[int, frozenset[str]], ...]]
    "Immutable compiler facts: class qualified names, source lines and stores."
    type NativeCompilationFacts = dict[tuple[bytes, str, int], NativeClassDeclarations]
    "Invocation-local class facts keyed by exact source bytes and compiler inputs."
    type NativeInstructionFacts = dict[int, tuple[NativeCode, tuple[Instruction, ...]]]
    "Immutable instructions indexed by strong native code identity."
    type NativeInvocationFacts = tuple[NativeCompilationFacts, NativeInstructionFacts]
    "The two immutable fact caches scoped to one native observation invocation."

    type InfraValue = t.JsonValue
    "Canonical infrastructure payload contract from flext-cli JSON typing."
    type FacadeFamily = str
    "Facade family identifier for FLEXT chain resolution."
    type ExpectedBase = type | str
    "Expected FLEXT base: a class or its qualified name."
    type MetricValue = t.Scalar | Path | None
    "Output metric value: scalar (str/int/float/bool/datetime), path, or null."
    type ChangeCallback = Callable[[str], None] | None
    "Optional callback invoked on transformer changes."
    type PipelineHandler = Callable[
        [flext_cli.p.Cli.PipelineStageContext],
        flext_cli.p.Result[flext_cli.p.Cli.PipelineStageResult],
    ]
    "Stage handler contract for the flext-infra check/codegen DAG pipelines."
    type PipelineHandlerMap = Mapping[str, PipelineHandler]
    "Stage-id to handler mapping used to build DAG pipeline stage specs."
    type ModOperation = Callable[[], flext_cli.p.Result[t.Cli.ResultValue]]
    "One bound mod operation after the owning catalogue has been selected."
    type ModPreparation[RequestT] = tuple[
        RequestT,
        pathlib.Path,
        tuple[tuple[str | None, pathlib.Path, flext_cli.p.Result[ModOperation]], ...],
    ]
    "The validated request, its physical root, and its ordered repository selections."
    type StrSet = set[str]
    "Mutable string set (supports .update/.intersection/etc)."
    type CanonicalValue = t.Scalar | Sequence[str]
    "Canonical governance value: scalar payload or string sequence."
    "Scalar types admitted by declarative tooling settings."

    type CensusRecord = t.HeaderMapping
    "Single census record: string keys with str|int values (name, type, usages)."

    type InfraMapping = t.JsonMapping
    "Read-only validated infra payload mapping."
    type MutableInfraMapping = MutableMapping[str, InfraValue]
    "Mutable validated infra payload mapping."
    type InfraSequence = t.JsonList
    "Read-only validated infra payload sequence."
    type RuleSelection[KindT] = tuple[KindT, t.JsonMapping]
    "One matched rule kind paired with its validated declarative payload."
    type DomainResult = flext_cli.m.BaseModel | InfraValue
    "Typed service result payload: model or validated JSON value."
    type DomainResultSequence = Sequence[DomainResult]
    "Read-only sequence of typed service result payloads."
    # ── Transformer / edit result types ──────────────────────────────

    type TransformResult = t.StrSequencePair
    "Canonical (new_source, change_descriptions) from any source transformer."
    type PrivateImportSpec = tuple[str, str, str, str, str]
    "(private module, symbol, qualified name, owner package, target reference)."
    type PrivateImportReferences = tuple[
        Mapping[Path, Sequence[PrivateImportSpec]],
        Mapping[Path, Mapping[str, tuple[str, str]]],
        Mapping[str, tuple[tuple[_ast.Module, str, str, str], ...]],
    ]
    "Resolved private-import specs, declared re-export targets, and facade owners."
    type ConstantFacadeIndex = tuple[
        Mapping[str, tuple[tuple[_ast.Module, str, str, str], ...]],
        Mapping[str, set[str]],
        Mapping[str, tuple[str, ...]],
    ]
    "Live constants facades, export identities, and declared class ancestry."
    type ConstantConsumerContext = tuple[
        _ast.Module,
        str,
        ConstantFacadeIndex,
        MutableMapping[tuple[str, str], str | None],
    ]
    "One module's constants facade selection and shared identity cache."
    type EditResult = tuple[bool, Sequence[str]]
    "Validated edit outcome: (success, report_lines)."
    type EditResultWithDescs = tuple[bool, Sequence[str], Sequence[str]]
    "(success, descriptions, report_lines) — includes what was attempted."
    type LintSnapshot[Receipt] = Mapping[str, Receipt]
    "Native gate receipts or diagnostic deltas, keyed by canonical tool name."

    # ── Protocol projection types ───────────────────────────────────

    type BootstrapProtocolPackage = tuple[
        Path,
        Mapping[Path, str],
        Mapping[Path, str],
        Mapping[Path, flext_cli.p.Cli.AtomicFileState],
        Mapping[Path, flext_cli.p.Cli.AtomicFileState],
        Sequence[tuple[str, str, tuple[str, ...]]],
    ]
    "One declared package's prepared bootstrap protocol sources and originals."

    # ── Lint policy types ────────────────────────────────────────────

    type RuffRule = Annotated[
        str,
        t.StringConstraints(min_length=1),
        flext_cli.m.AfterValidator(_reject_blanket_mask),
    ]
    """One native Ruff rule name used by repair and checking ownership.

    ``ALL``, family selectors, and rule codes are not individual rule identities.
    They cannot identify a repair or checking owner and are rejected before
    projection. Rule ownership never permits a blanket mask.
    """

    type EnforcementId = Annotated[
        str,
        t.StringConstraints(pattern=r"^ENFORCE-\d{3}$"),
    ]
    "Stable identity of one enforcement law (ENFORCE-NNN)."
    type EnforcementIds = tuple[EnforcementId, ...]
    """Law ids one owner declaration claims, in declared order.

    Order and repetition are kept so the derived catalog can reject a claim
    an owner repeats.
    """

    type DocsPhase = Literal["audit", "build", "fix", "generate", "validate"]
    "Closed string set selecting which docs orchestrator phase to execute."
    type LayoutRule = Literal["move", "retire", "prune", "gitignore", "review"]
    "Closed layout decision kinds produced by the layout engine."
    type LayoutStatus = Literal["planned", "applied", "skipped", "noop"]
    "Closed layout finding execution statuses."
    type ReleaseArtifactKind = Literal["sdist", "wheel"]
    "Closed artifact kind emitted by a release build."
    type ReleaseAbsolutePath = Annotated[
        str,
        t.StringConstraints(min_length=1, pattern=r"^(?:/|[A-Za-z]:[\\/])"),
    ]
    "Absolute POSIX or Windows path serialized in a release report."
    type ReleaseArtifactSha256 = Annotated[
        str,
        t.StringConstraints(pattern=r"^[0-9a-f]{64}$"),
    ]
    "Lowercase SHA-256 digest serialized in a release report."
    type ReleaseCommitOid = Annotated[
        str,
        t.StringConstraints(pattern=r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$"),
    ]
    "Lowercase Git SHA-1 or SHA-256 commit object identifier."
    # ── Git type aliases ────────────────────────────────────────────

    type GitOid = str
    "Canonical hex Git object identifier."
    type GitRef = str
    "Fully-qualified or short Git ref name."
    type GitPathSpec = str
    "Git pathspec string (e.g. ``:(exclude)dir``)."
    type PydanticClassFacts = Mapping[str, tuple[str, int]]
    "Class name to declared base name and logical line."
    type PydanticLiteralFact = tuple[
        str, t.StrTuple, flext_infra.c.Infra.PydanticLiteralKind, int
    ]
    "Owner name, literal values, classification and line."
    type PydanticRebuildFact = tuple[str, int]
    "Called rebuild target and logical line."
    type PydanticFieldFact = tuple[str, str, str, bool]
    "Owner class, field name, annotation text and whether it is described."


__all__: list[str] = ["FlextInfraTypesBase"]
