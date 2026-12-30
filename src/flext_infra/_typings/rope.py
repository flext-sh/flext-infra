"""Rope-specific type aliases for flext-infra.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from ast import Import, ImportFrom
from collections.abc import Callable, Mapping, MutableMapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Literal, TypedDict

from flext_infra import c
from flext_infra._protocols import FlextInfraProtocolsRopeRuntime

if TYPE_CHECKING:
    from flext_infra import p


class FlextInfraTypesRope:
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

    type ConstantMoveRecord = tuple[
        Path,
        str,
        str,
        str,
        FlextInfraProtocolsRopeRuntime.RopePyName,
        tuple[int, int],
        str,
        str,
        str,
        str,
        str,
    ]
    type ConstantInsertionEntry = tuple[
        str,
        str,
        tuple[FlextInfraProtocolsRopeRuntime.RopeImportInfo, ...],
    ]
    type ConstantRelocationContext = tuple[
        FlextInfraProtocolsRopeRuntime.RopeProject,
        p.Infra.RopeProjectLayout,
        str,
        MutableMapping[str, Mapping[str, FlextInfraProtocolsRopeRuntime.RopePyName]],
        Mapping[Path, str],
        Path,
        str,
        FlextInfraProtocolsRopeRuntime.RopeSourceModule,
    ]
    type ConstantRelocationState = tuple[
        list[ConstantMoveRecord],
        MutableMapping[Path, list[ConstantInsertionEntry]],
        MutableMapping[Path, str],
        MutableMapping[tuple[Path, str], str],
        MutableMapping[tuple[Path, str], str],
        MutableMapping[str, Mapping[str, FlextInfraProtocolsRopeRuntime.RopePyName]],
    ]
    type ConstantRewriteContext = tuple[
        FlextInfraProtocolsRopeRuntime.RopeProject,
        p.Infra.RopeWorkspaceDsl,
        Mapping[str, Mapping[str, FlextInfraProtocolsRopeRuntime.RopePyName]],
        MutableMapping[Path, list[ConstantMoveRecord]],
        MutableMapping[str, list[ConstantMoveRecord]],
    ]


__all__: list[str] = ["FlextInfraTypesRope"]
