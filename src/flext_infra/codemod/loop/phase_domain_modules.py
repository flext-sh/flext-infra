"""Domain-module phase of the codemod fixed-point loop.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from flext_infra import p, r, u
from flext_infra.codegen import FlextInfraCodegenLazyInit


class FlextInfraCodemodLoopPhaseDomainModules:
    """Domain-module callback: ``<domain>_<part>.py`` becomes a private domain.

    Every misplaced module moves to ``_<domain>/<part>.py`` with its consumers,
    and the domain facade ``<domain>.py`` composes the parts by MRO.
    """

    name: str = "domain-modules"

    @staticmethod
    def plan(
        root: Path,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        *,
        sources: Mapping[Path, str],
    ) -> p.Result[tuple[p.Infra.CodegenFilePlan, ...]]:
        """Plan the moves, their facades and the exports they publish.

        Returns:
            The complete batch, or the domains and readers only their owner can
            settle.

        """
        result_type = r[tuple[p.Infra.CodegenFilePlan, ...]]
        files = tuple(
            plan
            for plan in rope_workspace.domain_module_projection(
                declared_files=rope_workspace.rope_project.source_plans,
                initializer=FlextInfraCodegenLazyInit.plan_candidate,
            ).files
            if u.Infra.codegen_file_requires_effect(plan)
        )
        if files:
            return result_type.ok(files)
        project = rope_workspace.rope_project
        layout = u.Infra.domain_module_sources(root, source_project=project)
        readers = tuple(path for path in layout.paths if path in sources)
        refusals = {
            **u.Infra.domain_module_refusals(layout),
            **u.Infra.domain_reader_projection(project, root, readers)[2],
        }
        if not refusals:
            return result_type.ok(files)
        return result_type.fail(
            "domain modules without one canonical layout: "
            + "; ".join(
                f"{path.relative_to(root)}: {reason}"
                for path, reason in sorted(refusals.items())
            )
        )


__all__: list[str] = ["FlextInfraCodemodLoopPhaseDomainModules"]
