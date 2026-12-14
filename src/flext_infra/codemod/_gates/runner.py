"""Path ownership for codemod gates.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path


class FlextInfraModGateRunner:
    """Order governed paths by depth."""

    @staticmethod
    def _path_depth(path: Path) -> int:
        """Return path depth for deterministic deepest-owner selection.

        Returns:
            Path depth for deterministic deepest-owner selection.

        """
        return len(path.parts)


__all__: list[str] = ["FlextInfraModGateRunner"]
