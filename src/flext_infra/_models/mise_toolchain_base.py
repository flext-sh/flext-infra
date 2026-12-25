"""Declarative base for schema-loaded Mise toolchain records.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import ClassVar

from flext_cli import m

from flext_infra import t


class FlextInfraModelsMiseToolchainBase:
    """Models namespace owning the preset of schema-loaded configuration records."""

    class SchemaRecord(m.ContractModel):
        """Immutable closed records with schema coercion and verbatim text."""

        # Rendered payloads are byte contracts; preserve their final newline.
        model_config: ClassVar[t.ConfigDict] = m.ConfigDict(
            strict=True, frozen=True, str_strip_whitespace=False
        )


__all__: list[str] = ["FlextInfraModelsMiseToolchainBase"]
