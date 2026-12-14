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

import flext_infra
from flext_infra import _protocols, _typings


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
        [], _protocols.FlextInfraProtocolsRopeRuntime.RopeSourceMemberResolver
    ]

    type FacadeMemberKindCache = MutableMapping[
        int,
        tuple[
            _protocols.FlextInfraProtocolsRopeRuntime.RopePyName
            | _protocols.FlextInfraProtocolsRopeRuntime.RopePyObject,
            flext_infra.c.Infra.FacadeMemberKind,
        ],
    ]

    type FacadeMemberScope = tuple[
        Callable[
            [], _protocols.FlextInfraProtocolsRopeRuntime.RopeSourceMemberResolver
        ],
        _protocols.FlextInfraProtocolsRopeRuntime.RopeProject,
        Mapping[
            str,
            Mapping[
                str, Sequence[_protocols.FlextInfraProtocolsRopeRuntime.RopePyObject]
            ],
        ]
        | None,
    ]

    type FacadeComponentClaims = Mapping[
        tuple[_protocols.FlextInfraProtocolsRopeRuntime.RopeClassObject, str],
        Sequence[
            tuple[str, str, _protocols.FlextInfraProtocolsRopeRuntime.RopeClassObject]
        ],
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

    type RopeProject = _protocols.FlextInfraProtocolsRopeRuntime.RopeProject
    type RopeResource = _protocols.FlextInfraProtocolsRopeRuntime.RopeResource
    type RopeImportLookup = MutableMapping[tuple[str, str, int], RopeResource | None]
    type CodemodImportWalkNode = (
        tuple[Path, tuple[tuple[str, RopeResource], ...]] | None
    )
    type CodemodCatalogRead = tuple[
        Sequence[_protocols.FlextInfraProtocolsRefactorAstGrep.CodemodRule],
        Mapping[Path, Sequence[t.JsonMapping]],
    ]
    type CodemodCatalogLedger = MutableMapping[tuple[str, Path], CodemodCatalogRead]
    type CodemodImportWalkMemo = tuple[
        RopeImportLookup, MutableMapping[str, CodemodImportWalkNode]
    ]
    type RopeFile = _protocols.FlextInfraProtocolsRopeRuntime.RopeFile
    type RopeRoot = _protocols.FlextInfraProtocolsRopeRuntime.RopeRoot
    type RopeLocation = _protocols.FlextInfraProtocolsRopeRuntime.RopeLocation
    type RopeSemanticModule = (
        _protocols.FlextInfraProtocolsRopeRuntime.RopeSemanticModule
    )
    type RopeParsedModule = _protocols.FlextInfraProtocolsRopeRuntime.RopeParsedModule
    type RopePyModule = _protocols.FlextInfraProtocolsRopeRuntime.RopePyModule
    type RopeSourceModule = _protocols.FlextInfraProtocolsRopeRuntime.RopeSourceModule
    type RopePublicationContext = tuple[
        RopeSourceModule,
        RopeNativeBindingIndex,
        Sequence[RopeProject],
    ]
    type RopePyName = _protocols.FlextInfraProtocolsRopeRuntime.RopePyName
    type RopeAssignedName = _protocols.FlextInfraProtocolsRopeRuntime.RopeAssignedName
    type RopePyObject = _protocols.FlextInfraProtocolsRopeRuntime.RopePyObject
    type RopeAstNode = _protocols.FlextInfraProtocolsRopeRuntime.RopeAstNode
    type RopeScope = _protocols.FlextInfraProtocolsRopeRuntime.RopeScope
    type RopeFromImport = _protocols.FlextInfraProtocolsRopeRuntime.RopeFromImport
    type RopeNormalImport = _protocols.FlextInfraProtocolsRopeRuntime.RopeNormalImport
    type RopeImportInfo = _protocols.FlextInfraProtocolsRopeRuntime.RopeImportInfo
    type RopeImportStatement = (
        _protocols.FlextInfraProtocolsRopeRuntime.RopeImportStatement
    )
    type RopeModuleImports = _protocols.FlextInfraProtocolsRopeRuntime.RopeModuleImports
    type RopeChangeSet = _protocols.FlextInfraProtocolsRopeRuntime.RopeChangeSet
    type RopeMoveGlobal = _protocols.FlextInfraProtocolsRopeRuntime.RopeMoveGlobal
    type RopeOccurrence = _protocols.FlextInfraProtocolsRopeRuntime.RopeOccurrence
    type RopeOccurrenceFinder = (
        _protocols.FlextInfraProtocolsRopeRuntime.RopeOccurrenceFinder
    )
    type RopeOccurrenceFilter = Callable[[RopeOccurrence], bool]
    type RopeBindingIndex = (
        _protocols.FlextInfraProtocolsRopeRuntime.RopeSourceBindingIndex
    )

    type RopeTransformFn = Callable[
        [RopeProject, RopeResource],
        tuple[str, Sequence[str]],
    ]
    type RopeMatchFilter = Callable[
        [RopePyModule, _protocols.FlextInfraProtocolsRopeRuntime.RopeContractMatch],
        bool,
    ]


__all__: list[str] = ["FlextInfraTypesRope"]
