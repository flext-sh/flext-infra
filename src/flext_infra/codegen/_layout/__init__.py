# AUTO-GENERATED FILE — Regenerate with: make check
"""Flext Infra.codegen. Layout package.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_core.lazy import install_lazy_exports

if TYPE_CHECKING:
    from flext_infra.codegen._layout.apply import FlextInfraCodegenLayoutApply
    from flext_infra.codegen._layout.files import FlextInfraCodegenLayoutFiles
    from flext_infra.codegen._layout.gitignore import FlextInfraCodegenLayoutGitignore
    from flext_infra.codegen._layout.plan import FlextInfraCodegenLayoutPlan


_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {
    "FlextInfraCodegenLayoutApply": ".apply",
    "FlextInfraCodegenLayoutFiles": ".files",
    "FlextInfraCodegenLayoutGitignore": ".gitignore",
    "FlextInfraCodegenLayoutPlan": ".plan",
}
__all__ = (
    "FlextInfraCodegenLayoutApply",
    "FlextInfraCodegenLayoutFiles",
    "FlextInfraCodegenLayoutGitignore",
    "FlextInfraCodegenLayoutPlan",
)

install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)
