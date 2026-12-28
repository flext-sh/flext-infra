"""Workspace profile service over the repository topology.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import override

from flext_infra import c, p, r, s, u


class FlextInfraWorkspaceDetector(s[c.Infra.MakeProfile]):
    """Classify the configured repository from its governed members."""

    @override
    def execute(self) -> p.Result[c.Infra.MakeProfile]:
        """Classify from governed members, not mere vendored Git topology.

        Returns:
            The declared profile, or the first topology failure.

        """
        root = u.Infra.resolve_repository_root(self.repository_root)
        if root.failure:
            return r[c.Infra.MakeProfile].from_failure(root)
        return u.Infra.load_workspace_spec(root.value).map(
            lambda workspace: workspace.repository.role
        )


__all__: list[str] = ["FlextInfraWorkspaceDetector"]
