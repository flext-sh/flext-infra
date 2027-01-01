"""Domain-module phase of the codemod fixed-point loop.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from flext_infra import c, p, r, u
from flext_infra.codegen import FlextInfraCodegenLazyInit


class FlextInfraCodemodLoopPhaseDomainModules:
    """Domain-module callback: ``<domain>_<part>.py`` becomes a private domain.

    Every misplaced module moves to ``_<domain>/<part>.py`` with its consumers,
    and the domain facade ``<domain>.py`` composes the parts by MRO.
    """

    name: str = c.Infra.ModCallback.DOMAIN_MODULES

    @staticmethod
    def plan(
        root: Path,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        *,
        sources: Mapping[Path, str],
    ) -> p.Result[tuple[p.Infra.CodegenFilePlan, ...]]:
        """Plan the moves, their facades and the exports they publish.

        A refused domain stops the whole batch before any module moves.

        Returns:
            The complete batch, or the domains and readers only their owner can
            settle.

        """
        project = rope_workspace.rope_project
        layout = u.Infra.domain_module_sources(root, source_project=project)
        refusals = u.Infra.domain_module_refusals(layout)
        if refusals:
            return FlextInfraCodemodLoopPhaseDomainModules._refused(root, refusals)
        files = tuple(
            plan
            for plan in rope_workspace.domain_module_projection(
                declared_files=project.source_plans,
                initializer=FlextInfraCodegenLazyInit.plan_candidate,
            ).files
            if u.Infra.codegen_file_requires_effect(plan)
        )
        if not files:
            refusals = u.Infra.domain_reader_projection(
                project, root, tuple(path for path in layout.paths if path in sources)
            )[2]
        if refusals:
            return FlextInfraCodemodLoopPhaseDomainModules._refused(root, refusals)
        return r[tuple[p.Infra.CodegenFilePlan, ...]].ok(files)

    @staticmethod
    def _refused(
        root: Path, refusals: Mapping[Path, str]
    ) -> p.Result[tuple[p.Infra.CodegenFilePlan, ...]]:
        """Report every refused domain at once.

        Returns:
            The failure naming each site and what its owner must settle.

        """
        return r[tuple[p.Infra.CodegenFilePlan, ...]].fail(
            "domain modules without one canonical layout: "
            + "; ".join(
                f"{path.relative_to(root)}: {reason}"
                for path, reason in sorted(refusals.items())
            )
        )


__all__: list[str] = ["FlextInfraCodemodLoopPhaseDomainModules"]
