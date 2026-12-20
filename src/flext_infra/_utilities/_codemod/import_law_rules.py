"""Runtime import-cycle law over the whole project.

The runtime import graph is a verdict over the whole project: this family
reports every module of a runtime import cycle, so mod and check block on the
same facts.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from flext_infra import c, m, p
from flext_infra._utilities import (
    FlextInfraUtilitiesNamespaceConfig,
    FlextInfraUtilitiesProjectDiscovery,
)
from flext_infra._utilities._codemod import FlextInfraUtilitiesCodemodProject


class FlextInfraUtilitiesCodemodImportLawRules:
    """Report every module of a runtime import cycle."""

    @classmethod
    def codemod_import_cycle_issues(cls, root: Path) -> tuple[p.Infra.Issue, ...]:
        """Report every module the runtime import graph places in a cycle.

        The cycle is a whole-graph verdict over each governed project's
        module-level imports (ENFORCE-006): one issue per member module names
        the complete cycle, so mod and check block on the same graph.

        Returns:
            One blocking issue per module of every runtime import cycle.

        """
        resolved = root.resolve()
        issues: list[p.Infra.Issue] = []
        for project_root in FlextInfraUtilitiesProjectDiscovery.governed_project_roots(
            resolved
        ):
            if not FlextInfraUtilitiesNamespaceConfig.namespace_enabled(project_root):
                continue
            graph, modules = FlextInfraUtilitiesCodemodProject.project_import_graph(
                project_root
            )
            cycles = FlextInfraUtilitiesCodemodProject.project_import_cycles(graph)
            issues.extend(
                m.Infra.Issue(
                    file=path.relative_to(resolved).as_posix(),
                    line=1,
                    column=1,
                    code=c.Infra.CODEMOD_IMPORT_CYCLE_CODE,
                    message=(
                        f"Runtime import of `{module}` closes an import cycle "
                        f"({' -> '.join(sorted(cycles[module]))}): break it at "
                        "the module that does not own the dependency."
                    ),
                )
                for path, module in sorted(modules.items())
                if module in cycles
            )
        return tuple(issues)


__all__: list[str] = ["FlextInfraUtilitiesCodemodImportLawRules"]
