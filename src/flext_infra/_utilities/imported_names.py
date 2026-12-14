"""LibCST codemod retargeting of authenticated imported names.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_infra._utilities import _semantic_cutover

if TYPE_CHECKING:
    from collections.abc import Callable


class FlextInfraUtilitiesImportedNames:
    """Load the concrete syntax adapter only for a requested rewrite."""

    @staticmethod
    def retarget_imported_names(
        source: str,
        owner: str,
        paths: tuple[str, str],
        *,
        member_target: Callable[[str], tuple[str, str] | None] | None = None,
    ) -> str:
        """Rewire proven imported names to an authenticated public member.

        Returns:
            Source with native import management and no lexical capture.

        """
        adapter = _semantic_cutover.FlextInfraUtilitiesSemanticCutoverPrivateImportCst
        return adapter.retarget_imported_names(
            source, owner, paths, member_target=member_target
        )


__all__: list[str] = ["FlextInfraUtilitiesImportedNames"]
