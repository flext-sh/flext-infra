"""Project-selection mixin for flext-infra service bases.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING

import flext_infra

if TYPE_CHECKING:
    from collections.abc import Callable

    from flext_infra import p


class FlextInfraBaseProjects:
    """Private project-selection behavior for project-scoped services."""

    if TYPE_CHECKING:
        selected_projects: Sequence[str] | None

    @property
    def root(self) -> Path:
        """Repository root supplied by the composed service base."""
        raise NotImplementedError

    @property
    def project_names(self) -> Sequence[str] | None:
        """Normalized selected project names."""
        return flext_infra.u.Infra.normalize_sequence_values(self.selected_projects)

    @property
    def project_dirs(self) -> Sequence[Path] | None:
        """Resolve selected project directories relative to the repository root."""
        names = flext_infra.u.Infra.normalize_sequence_values(self.selected_projects)
        if names is None:
            return None
        return [self.root / name for name in names]

    def run_scoped_docs(
        self,
        repository_root: Path,
        *,
        output_dir: Path | str | None,
        handler: Callable[[p.Infra.DocScope], p.Infra.DocsPhaseReport],
        projects: Sequence[str] | None = None,
    ) -> p.Result[Sequence[p.Infra.DocsPhaseReport]]:
        """Run one docs phase across the resolved governed scopes.

        Returns:
            The resulting ``p.Result[Sequence[p.Infra.DocsPhaseReport]]``.

        """
        return flext_infra.u.Infra.run_scoped(
            repository_root,
            projects=self.selected_projects if projects is None else projects,
            output_dir=flext_infra.u.Cli.resolve_optional_path(
                output_dir,
                default=Path(flext_infra.c.Infra.DEFAULT_DOCS_OUTPUT_DIR),
            ),
            handler=handler,
        )


__all__: list[str] = ["FlextInfraBaseProjects"]
