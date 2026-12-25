"""Rope-specific type aliases for flext-infra.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from ast import Import, ImportFrom
from collections.abc import Callable, Mapping, MutableMapping, Sequence
from pathlib import Path
from typing import Literal, TypedDict

from flext_infra import c
from flext_infra._protocols import FlextInfraProtocolsRopeRuntime
from flext_infra._typings import FlextInfraTypesRopeNative


class FlextInfraTypesRope(FlextInfraTypesRopeNative):
    """Rope type aliases — accessed via t.Infra.*."""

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

    type RopePublicationContext = tuple[
        FlextInfraProtocolsRopeRuntime.RopeSourceModule,
        FlextInfraTypesRopeNative.RopeNativeBindingIndex,
        Sequence[FlextInfraProtocolsRopeRuntime.RopeProject],
    ]
    type RopeOccurrenceFilter = Callable[
        [FlextInfraProtocolsRopeRuntime.RopeOccurrence], bool
    ]

    class RopeOccurrenceOptions(TypedDict, total=False):
        """Native reference search policy shared by the Rope adapters."""

        in_hierarchy: bool
        unsure: bool

    type RopeMatchFilter = Callable[
        [
            FlextInfraProtocolsRopeRuntime.RopePyModule,
            FlextInfraProtocolsRopeRuntime.RopeContractMatch,
        ],
        bool,
    ]


__all__: list[str] = ["FlextInfraTypesRope"]
