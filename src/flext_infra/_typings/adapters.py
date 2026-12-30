"""Centralized TypeAdapter instances for flext-infra.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping, MutableMapping, Sequence
from functools import partial
from operator import attrgetter
from pathlib import Path
from typing import Annotated, ClassVar

from flext_core import m, t
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name


class FlextInfraTypesAdapters:
    """SSOT TypeAdapter singletons for infrastructure validation."""

    # This alias removes the constants-to-typings cycle.
    INFRA_MAPPING_ADAPTER: ClassVar[t.TypeAdapter[t.JsonMapping]] = m.type_adapter(
        t.TypeForm(t.JsonMapping)
    )
    "Validates Mapping[str, InfraValue] - the most common infra adapter."

    MUTABLE_INFRA_MAPPING_ADAPTER: ClassVar[
        t.TypeAdapter[MutableMapping[str, t.JsonValue]]
    ] = m.type_adapter(MutableMapping[str, t.JsonValue])
    "Validates MutableMapping[str, InfraValue] for in-place mutation."

    STR_MAPPING_ADAPTER: ClassVar[t.TypeAdapter[Mapping[str, str]]] = m.type_adapter(
        Mapping[str, str],
    )
    "Validates Mapping[str, str]."

    CONTAINER_MAPPING_ADAPTER: ClassVar[
        t.TypeAdapter[Mapping[str, t.Scalar | Path]]
    ] = m.type_adapter(Mapping[str, t.Scalar | Path])
    "Validates flat scalar/path mappings (no nested containers)."

    INFRA_SEQ_ADAPTER: ClassVar[t.TypeAdapter[t.JsonList]] = m.type_adapter(
        t.TypeForm(t.JsonList)
    )
    "Validates Sequence[InfraValue]."

    STR_SEQ_ADAPTER: ClassVar[t.TypeAdapter[Sequence[str]]] = m.type_adapter(
        Sequence[str],
    )
    "Validates Sequence[str]."

    NON_EMPTY_STR_SEQ_ADAPTER: ClassVar[t.TypeAdapter[tuple[t.NonEmptyStr, ...]]] = (
        m.type_adapter(tuple[t.NonEmptyStr, ...])
    )
    "Validates tuple[t.NonEmptyStr, ...] at typed render boundaries."

    STR_ADAPTER: ClassVar[t.TypeAdapter[str]] = m.type_adapter(str)
    "Validates one string at boundaries whose upstream stubs expose Any."

    BOOL_ADAPTER: ClassVar[t.TypeAdapter[bool]] = m.type_adapter(bool)
    "Validates one boolean at boundaries whose upstream stubs expose Any."

    DISTRIBUTION_NAME_ADAPTER: ClassVar[t.TypeAdapter[str]] = m.type_adapter(
        Annotated[str, m.AfterValidator(partial(canonicalize_name, validate=True))],
    )
    "Validates one PEP 503 distribution name into its canonical identity."

    REQUIREMENT_NAME_ADAPTER: ClassVar[t.TypeAdapter[str]] = m.type_adapter(
        Annotated[
            str,
            m.AfterValidator(Requirement),
            m.AfterValidator(attrgetter("name")),
            m.AfterValidator(canonicalize_name),
        ],
    )
    "Validates one PEP 508 requirement into its canonical distribution identity."

    IGNORED_REGIONS_ADAPTER: ClassVar[
        t.TypeAdapter[Sequence[tuple[int, int, dict[str, str | None]]]]
    ] = m.type_adapter(Sequence[tuple[int, int, dict[str, str | None]]])
    "Validates the literal and comment ranges read from the native lexer."


__all__: list[str] = ["FlextInfraTypesAdapters"]
