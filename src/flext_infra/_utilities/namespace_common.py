"""Shared text/path helpers for namespace refactor utilities.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from flext_infra import c
from flext_infra._utilities._rope import FlextInfraUtilitiesRopeSource


class FlextInfraUtilitiesRefactorNamespaceCommon:
    """Shared text and path helpers for namespace refactor utilities."""

    @staticmethod
    def insert_import_lines(
        *,
        lines: Sequence[str],
        imports: Sequence[str],
        path: Path,
    ) -> Sequence[str]:
        """Insert import lines into the module at ``path``.

        Returns:
            The resulting ``Sequence[str]``.

        """
        if not imports:
            return list(lines)
        insert_idx = FlextInfraUtilitiesRopeSource.find_import_insert_position(
            lines,
            path,
            past_existing=False,
        )
        return [*lines[:insert_idx], *imports, *lines[insert_idx:]]

    @staticmethod
    def canonical_target_file(
        *,
        project_root: Path,
        source_file: Path,
        filename: str,
    ) -> Path:
        """Canonical target file.

        Returns:
            The resulting ``Path``.

        """
        parts = source_file.parts
        src_dir: str = c.Infra.DEFAULT_SRC_DIR
        if src_dir in parts:
            src_index = parts.index(src_dir)
            if src_index + 1 < len(parts):
                package_name = parts[src_index + 1]
                return project_root / src_dir / package_name / filename
        return source_file.parent / filename

    @staticmethod
    def find_top_level_block(
        *,
        lines: Sequence[str],
        header: str,
    ) -> tuple[int, int] | None:
        """Find top level block.

        Returns:
            The resulting ``tuple[int, int] | None``.

        """
        start_idx = -1
        header_idx = -1
        for idx, line in enumerate(lines):
            if line.startswith(header):
                header_idx = idx
                start_idx = idx
                break
        if start_idx < 0:
            return None
        # A decorated block owns its decorators: a move that leaves a
        # @runtime_checkable-style decorator behind orphans it over a blank
        # body (invalid syntax) and drops it from the relocated copy.
        while start_idx > 0 and lines[start_idx - 1].startswith("@"):
            start_idx -= 1
        end_idx = len(lines)
        for idx in range(header_idx + 1, len(lines)):
            line = lines[idx]
            if line and not line.startswith((" ", "\t")) and not line.startswith("#"):
                end_idx = idx
                break
        return (start_idx, end_idx)


__all__: list[str] = ["FlextInfraUtilitiesRefactorNamespaceCommon"]
