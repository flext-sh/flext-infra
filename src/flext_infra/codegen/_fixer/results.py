"""Result helpers for the codegen fixer service.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

from flext_infra import m, p, u

if TYPE_CHECKING:
    pass


class FlextInfraCodegenFixerResults:
    """Private result and validation helpers for codegen fixer composition."""

    _fixer_log: ClassVar[p.Logger] = u.fetch_logger(__name__)

    @staticmethod
    def _empty_result(project_name: str) -> p.Infra.AutoFixResult:
        """Empty result.

        Returns:
            The resulting ``m.Infra.AutoFixResult``.

        """
        return m.Infra.AutoFixResult(
            project=project_name,
            violations_fixed=[],
            violations_skipped=[],
            files_modified=[],
        )

    @staticmethod
    def _build_result(
        project_name: str,
        ctx: p.Infra.FixContext,
    ) -> p.Infra.AutoFixResult:
        """Build result.

        Returns:
            The resulting ``m.Infra.AutoFixResult``.

        """
        return m.Infra.AutoFixResult(
            project=project_name,
            violations_fixed=list(ctx.violations_fixed),
            violations_skipped=list(ctx.violations_skipped),
            files_modified=sorted(ctx.files_modified),
        )


__all__: list[str] = ["FlextInfraCodegenFixerResults"]
