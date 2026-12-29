"""Native Rope inlining of one-call helper declarations.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from rope.base import exceptions as rope_exceptions
from rope.base.change import ChangeContents
from rope.refactor import inline

from flext_infra import p, r


class FlextInfraUtilitiesRopeInline:
    """Inline one function through Rope's native refactoring."""

    @staticmethod
    def inline_function(
        project: p.Infra.RopeProject,
        resource: p.Infra.RopeResource,
        offset: int,
    ) -> p.Result[Mapping[Path, str]]:
        """Inline one function declaration and every call, natively.

        Rope owns the rewrite: it replaces each call with the body bound to the
        call's arguments and removes the declaration. The caller keeps the
        admission proof (only sites whose arguments an inline cannot duplicate)
        and validates the resulting sources through its gates.

        Returns:
            Changed sources by real path, or Rope's original refusal.

        """
        try:
            changes = inline.create_inline(project, resource, offset).get_changes()
        except rope_exceptions.RefactoringError as error:
            return r[Mapping[Path, str]].fail(str(error))
        return r[Mapping[Path, str]].ok({
            Path(change.resource.real_path): change.new_contents
            for change in changes.changes
            if isinstance(change, ChangeContents)
        })


__all__: list[str] = ["FlextInfraUtilitiesRopeInline"]
