"""Rope-specific type aliases for flext-infra.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from ast import ClassDef, Import, ImportFrom
from collections.abc import Callable, Mapping, MutableMapping, Sequence
from pathlib import Path
from typing import Literal

from flext_cli import t

from flext_infra import _typings, c
from flext_infra._protocols import (
    FlextInfraProtocolsRefactorAstGrep,
    FlextInfraProtocolsRopeRuntime,
)


class FlextInfraTypesRope:
    """Rope type aliases — accessed via t.Infra.*."""

    type RopeNativeCore = _typings.FlextInfraTypesRopeNative.pycore.PyCore
    type RopeNativeObject = _typings.FlextInfraTypesRopeNative.pyobjects.PyObject
    type RopeNativeProject = _typings.FlextInfraTypesRopeNative.project.Project
    type RopeNativeImportStyle = _typings.FlextInfraTypesRopeNative.prefs.ImportStyle
    type RopeNativeImportPrefs = _typings.FlextInfraTypesRopeNative.prefs.ImportPrefs
    type RopeNativeSourceModule = _typings.FlextInfraTypesRopeNative.pyobjectsdef.PyModule
    type RopeNativeParsedModule = (
        _typings.FlextInfraTypesRopeNative.pyobjectsdef.PyModule
        | _typings.FlextInfraTypesRopeNative.pyobjectsdef.PyPackage
    )
    type RopeNativeSemanticModule = (
        _typings.FlextInfraTypesRopeNative.builtins.BuiltinModule | RopeNativeParsedModule
    )
    type RopeNativeResource = _typings.FlextInfraTypesRopeNative.resources.Resource
    type RopeNativeMatch = (
        _typings.FlextInfraTypesRopeNative.similarfinder.ExpressionMatch
        | _typings.FlextInfraTypesRopeNative.similarfinder.StatementMatch
    )
    type RopeNativeBindingIndex = (
        _typings.FlextInfraTypesRopeNative.sourcebindings.SourceBindingIndex
    )
    type RopeNativeStringMapping = (
        _typings.FlextInfraTypesRopeNative.sourcebindings.SourceStringMapping
    )

    type RopeSourceMemberResolverFactory = Callable[
        [], FlextInfraProtocolsRopeRuntime.RopeSourceMemberResolver
    ]

    type FacadeMemberKindCache = MutableMapping[
        int,
        tuple[
            FlextInfraProtocolsRopeRuntime.RopePyName
            | FlextInfraProtocolsRopeRuntime.RopePyObject,
            c.Infra.FacadeMemberKind,
        ],
    ]

    type FacadeMemberScope = tuple[
        Callable[[], FlextInfraProtocolsRopeRuntime.RopeSourceMemberResolver],
        FlextInfraProtocolsRopeRuntime.RopeProject,
        Mapping[
            str, Mapping[str, Sequence[FlextInfraProtocolsRopeRuntime.RopePyObject]]
        ]
        | None,
    ]

    type FacadeComponentClaims = Mapping[
        tuple[FlextInfraProtocolsRopeRuntime.RopeClassObject, str],
        Sequence[tuple[str, str, FlextInfraProtocolsRopeRuntime.RopeClassObject]],
    ]

    type PythonImportNode = Import | ImportFrom
    type RopeSourcePath = Path
    type RopeImplementationPaths = frozenset[RopeSourcePath]
    type RopeMutablePaths = set[RopeSourcePath]
    type RopeSourceInputKind = Literal["read", "state", "isfile", "isdir", "listdir"]
    type RopeSourceInputs = set[tuple[RopeSourceInputKind, RopeSourcePath]]
    type RopeSourceInputAnswer = str | bool | tuple[str, ...] | None
    type RopeCallableSignature = tuple[
        Sequence[str],
        Sequence[str],
        str | None,
        Sequence[str],
        str | None,
        Sequence[str],
        Sequence[str | None],
        bool,
    ]
    type PythonClassNode = ClassDef

    type RopeProject = FlextInfraProtocolsRopeRuntime.RopeProject
    type RopeResource = FlextInfraProtocolsRopeRuntime.RopeResource
    type RopeImportLookup = MutableMapping[tuple[str, str, int], RopeResource | None]
    type CodemodImportWalkNode = (
        tuple[Path, tuple[tuple[str, RopeResource], ...]] | None
    )
    type CodemodCatalogRead = tuple[
        Sequence[FlextInfraProtocolsRefactorAstGrep.CodemodRule],
        Mapping[Path, Sequence[t.JsonMapping]],
    ]
    type CodemodCatalogLedger = MutableMapping[tuple[str, Path], CodemodCatalogRead]
    type CodemodImportWalkMemo = tuple[
        RopeImportLookup, MutableMapping[str, CodemodImportWalkNode]
    ]
    type RopeFile = FlextInfraProtocolsRopeRuntime.RopeFile
    type RopeRoot = FlextInfraProtocolsRopeRuntime.RopeRoot
    type RopeLocation = FlextInfraProtocolsRopeRuntime.RopeLocation
    type RopeSemanticModule = FlextInfraProtocolsRopeRuntime.RopeSemanticModule
    type RopeParsedModule = FlextInfraProtocolsRopeRuntime.RopeParsedModule
    type RopePyModule = FlextInfraProtocolsRopeRuntime.RopePyModule
    type RopeSourceModule = FlextInfraProtocolsRopeRuntime.RopeSourceModule
    type RopePublicationContext = tuple[
        RopeSourceModule,
        RopeNativeBindingIndex,
        Sequence[RopeProject],
    ]
    type RopePyName = FlextInfraProtocolsRopeRuntime.RopePyName
    type RopeAssignedName = FlextInfraProtocolsRopeRuntime.RopeAssignedName
    type RopePyObject = FlextInfraProtocolsRopeRuntime.RopePyObject
    type RopeAstNode = FlextInfraProtocolsRopeRuntime.RopeAstNode
    type RopeScope = FlextInfraProtocolsRopeRuntime.RopeScope
    type RopeFromImport = FlextInfraProtocolsRopeRuntime.RopeFromImport
    type RopeNormalImport = FlextInfraProtocolsRopeRuntime.RopeNormalImport
    type RopeImportInfo = FlextInfraProtocolsRopeRuntime.RopeImportInfo
    type RopeImportStatement = FlextInfraProtocolsRopeRuntime.RopeImportStatement
    type RopeModuleImports = FlextInfraProtocolsRopeRuntime.RopeModuleImports
    type RopeChangeSet = FlextInfraProtocolsRopeRuntime.RopeChangeSet
    type RopeMoveGlobal = FlextInfraProtocolsRopeRuntime.RopeMoveGlobal
    type RopeOccurrence = FlextInfraProtocolsRopeRuntime.RopeOccurrence
    type RopeOccurrenceFinder = FlextInfraProtocolsRopeRuntime.RopeOccurrenceFinder
    type RopeOccurrenceFilter = Callable[[RopeOccurrence], bool]
    type RopeBindingIndex = FlextInfraProtocolsRopeRuntime.RopeSourceBindingIndex

    type RopeTransformFn = Callable[
        [RopeProject, RopeResource],
        tuple[str, Sequence[str]],
    ]
    type RopeMatchFilter = Callable[
        [RopePyModule, FlextInfraProtocolsRopeRuntime.RopeContractMatch],
        bool,
    ]


__all__: list[str] = ["FlextInfraTypesRope"]
