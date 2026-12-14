"""Strict validation for semantic compatibility-alias cutovers.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_infra import _utilities
from flext_infra._utilities import _rope

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path


class FlextInfraUtilitiesCompatibilityAliasValidation:
    """Reject ambiguous bindings, exports, and post-cutover residue."""

    @staticmethod
    def require_static_compatibility_alias_exports(
        source: str,
        file_path: Path,
        aliases: frozenset[str],
    ) -> None:
        """Reject dynamic export ownership before changing an alias owner.

        Raises:
            ValueError: If dynamic __all__ blocks alias cutover in.

        """
        if not aliases:
            return
        module = (_rope.FlextInfraUtilitiesRopeRuntimeModules).build_string_module(
            None, source
        )
        sequence = module.get_source_binding_index().assignment_string_sequence(
            "__all__"
        )
        if sequence is None:
            return
        if sequence == () and "__all__" in source:
            msg = f"dynamic __all__ blocks alias cutover in {file_path}"
            raise ValueError(msg)

    @staticmethod
    def require_zero_compatibility_alias_residue(
        source: str,
        file_path: Path,
        *,
        qualified_aliases: Mapping[str, str],
        exported_aliases: frozenset[str],
    ) -> None:
        """Require removed identities and their literal exports to disappear.

        Raises:
            ValueError: If qualified alias residue; or if alias export residue in.

        """
        module = (_rope.FlextInfraUtilitiesRopeRuntimeModules).build_string_module(
            None, source
        )
        sequence = module.get_source_binding_index().assignment_string_sequence(
            "__all__"
        )
        if sequence is not None and any(
            alias in sequence for alias in exported_aliases
        ):
            msg = f"alias export residue in {file_path}"
            raise ValueError(msg)
        residue = sorted(
            _utilities.FlextInfraUtilitiesQualifiedNames.qualified_name_residue(
                source,
                qualified_aliases,
            ),
        )
        if residue:
            msg = f"qualified alias residue {residue[0]} in {file_path}"
            raise ValueError(msg)


__all__: list[str] = ["FlextInfraUtilitiesCompatibilityAliasValidation"]
