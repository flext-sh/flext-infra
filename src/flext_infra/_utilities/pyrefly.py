"""Canonical Pyrefly target selection utilities.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_cli import u

import flext_infra

if TYPE_CHECKING:
    from collections.abc import Sequence

    from flext_infra import p


if TYPE_CHECKING:
    from pathlib import Path


class FlextInfraUtilitiesPyrefly:
    """Own target selection shared by quality gates and refactor automation."""

    @staticmethod
    def pyrefly_target_args(
        project_dir: Path,
        discovered_dirs: Sequence[str],
        *,
        selected_files: tuple[Path, ...],
    ) -> Sequence[str]:
        """Preserve native literal-file selection and discovery exclusions.

        Validated ``GateContext.selected_files`` carries explicit selection intent.
        Pyrefly's positional-file contract ignores config exclusions unless CLI
        exclusions are supplied. Discovery alone retransmits those exclusions to
        keep generated and vendored trees outside its discovered roots.

        Returns:
            The resulting ``Sequence[str]``.

        """
        if selected_files:
            return discovered_dirs
        parsed = u.Cli.toml_read_document(
            project_dir / flext_infra.c.PYPROJECT_FILENAME
        )
        document = parsed.value if parsed.success else None
        tool = (
            None
            if document is None
            else u.Cli.toml_table_child(document, flext_infra.c.Infra.TOOL)
        )
        pyrefly = (
            None
            if tool is None
            else u.Cli.toml_table_child(tool, flext_infra.c.Infra.PYREFLY)
        )
        excludes = (
            ()
            if pyrefly is None
            else u.Cli.toml_as_string_list(
                u.Cli.toml_item_child(pyrefly, flext_infra.c.Infra.PROJECT_EXCLUDES),
            )
        )
        return (
            *discovered_dirs,
            *(
                argument
                for glob in excludes
                for argument in (
                    flext_infra.c.Infra.PYREFLY_PROJECT_EXCLUDES_FLAG,
                    glob,
                )
            ),
        )

    @staticmethod
    def pyrefly_project_excludes(
        declared_globs: Sequence[str],
        *,
        codegen: p.Infra.CodegenConfigSpec,
    ) -> Sequence[str]:
        """Compose Pyrefly exclusions with the shared analysis artifact catalog.

        Every analyzer consumes the same declared file and directory patterns,
        excluding declared ephemeral tool output, not generated source ownership.

        Returns:
            The sorted, deduplicated ``project-excludes`` values.

        """
        return sorted({*declared_globs, *codegen.analyzer_exclude_globs})


__all__: list[str] = ["FlextInfraUtilitiesPyrefly"]
