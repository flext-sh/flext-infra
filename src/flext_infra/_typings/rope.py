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
from flext_infra._typings import FlextInfraTypesRopeNative

if TYPE_CHECKING:
    from flext_infra import p


class FlextInfraTypesRope(FlextInfraTypesRopeNative):
    """Rope type aliases — accessed via t.Infra.*."""

    type RopeSourceMemberResolverFactory = Callable[
        [], p.Infra.RopeSourceMemberResolver
    ]

    type FacadeMemberKindCache = MutableMapping[
        int,
        tuple[
            p.Infra.RopePyName | p.Infra.RopePyObject,
            c.Infra.FacadeMemberKind,
        ],
    ]

    type FacadeMemberScope = tuple[
        Callable[[], p.Infra.RopeSourceMemberResolver],
        p.Infra.RopeProject,
        Mapping[str, Mapping[str, Sequence[p.Infra.RopePyObject]]] | None,
    ]

    type FacadeComponentClaims = Mapping[
        tuple[p.Infra.RopeClassObject, str],
        Sequence[tuple[str, str, p.Infra.RopeClassObject]],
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
        p.Infra.RopeSourceModule,
        FlextInfraTypesRopeNative.RopeNativeBindingIndex,
        Sequence[p.Infra.RopeProject],
    ]

    class RopeOccurrenceOptions(TypedDict, total=False):
        """Native reference search policy shared by the Rope adapters."""

        in_hierarchy: bool
        unsure: bool

    type RopeMatchFilter = Callable[
        [p.Infra.RopePyModule, p.Infra.RopeContractMatch],
        bool,
    ]


__all__: list[str] = ["FlextInfraTypesRope"]
