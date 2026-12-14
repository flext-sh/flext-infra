"""Shared future-import rewrites for namespace refactors.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_cli import u

import flext_infra
from flext_infra import _utilities
from flext_infra._utilities import FlextInfraUtilitiesRefactorNamespaceCommon

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path


class FlextInfraUtilitiesRefactorNamespaceFlext(
    FlextInfraUtilitiesRefactorNamespaceCommon,
):
    """Helpers for future-import rewrites."""

    @staticmethod
    def rewrite_missing_future_annotations(*, py_files: Sequence[Path]) -> None:
        """Rewrite missing future annotations.

        Raises:
            RuntimeError: If ``write_result.failure``.
            ValueError: If refusing future-annotations rewrite outside project.

        """
        for file_path in py_files:
            project_root = (_utilities.FlextInfraUtilitiesDiscovery).project_root(
                file_path
            )
            resolved_file = file_path.resolve()
            if project_root is None or not resolved_file.is_relative_to(
                project_root.resolve(),
            ):
                msg = (
                    f"refusing future-annotations rewrite outside project: {file_path}"
                )
                raise ValueError(msg)
            if resolved_file.name == flext_infra.c.Infra.PY_TYPED:
                continue
            source = resolved_file.read_text(encoding=flext_infra.c.DEFAULT_ENCODING)
            updated = FlextInfraUtilitiesRefactorNamespaceFlext.plan_future_annotations(
                source
            )
            if updated == source:
                continue
            write_result = u.Cli.files_write_text(
                resolved_file,
                updated,
            )
            if write_result.failure:
                msg = write_result.error or f"failed to rewrite {resolved_file}"
                raise RuntimeError(msg)

    @classmethod
    def plan_future_annotations(cls, source: str) -> str:
        """Return the existing future-import rewrite without publishing it."""
        lines = source.splitlines()
        if flext_infra.c.Infra.FUTURE_ANNOTATIONS in source or not lines:
            return source
        rewritten = cls.insert_import_lines(
            lines=lines,
            imports=["", flext_infra.c.Infra.FUTURE_ANNOTATIONS, ""],
        )
        return "\n".join(rewritten).rstrip() + "\n"


__all__: list[str] = ["FlextInfraUtilitiesRefactorNamespaceFlext"]
