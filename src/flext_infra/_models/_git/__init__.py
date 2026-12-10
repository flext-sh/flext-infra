# AUTO-GENERATED FILE — Regenerate with: make check
"""Flext Infra. Models. Git package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from flext_infra._models._git.identity import FlextInfraModelsGitIdentity
    from flext_infra._models._git.worktree_facts import FlextInfraModelsGitWorktreeFacts
    from flext_infra._models._git.worktree_state import FlextInfraModelsGitWorktreeState


_LAZY_IMPORTS = {
    "FlextInfraModelsGitIdentity": ".identity",
    "FlextInfraModelsGitWorktreeFacts": ".worktree_facts",
    "FlextInfraModelsGitWorktreeState": ".worktree_state",
}
__all__ = tuple(_LAZY_IMPORTS)

install_lazy_exports(
    __name__,
    globals(),
    _LAZY_IMPORTS,
    public_exports=__all__,
)
