"""Project-scope analyses: the runtime import graph and declared class scopes.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from flext_infra import c, p
from flext_infra._utilities import (
    FlextInfraUtilitiesImportLaw,
    FlextInfraUtilitiesProjectDiscovery,
    FlextInfraUtilitiesWorkspaceSnapshot,
)
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeRuntime,
    FlextInfraUtilitiesRopeRuntimeTypes,
)


class FlextInfraUtilitiesCodemodProject(FlextInfraUtilitiesImportLaw):
    """Analyze project facts the mod phases read: import graph and class scopes."""

    @classmethod
    def project_import_graph(
        cls,
        root: Path,
    ) -> tuple[Mapping[str, frozenset[str]], Mapping[Path, str]]:
        """Return the runtime import graph and the module name of each file.

        Edges come from Rope's module-level import table, which leaves
        ``if TYPE_CHECKING:`` imports and function-local imports out: only
        imports that run when the module loads can form a cycle. Each target
        is truncated to the longest module the project defines.

        Live nodes use the workspace indexer's governed inventory, not Rope's
        recursive checkout enumeration. Declared members retain their import
        roots; unrelated checkouts and managed projections are not graph nodes.

        Returns:
            The runtime import graph and the module name of each file.

        """
        resolved = root.resolve()
        with FlextInfraUtilitiesWorkspaceSnapshot.workspace_snapshot(
            resolved,
            FlextInfraUtilitiesProjectDiscovery.governed_project_roots(resolved),
        ) as snapshot:
            project = snapshot.engine
            resources = tuple(
                FlextInfraUtilitiesRopeRuntimeTypes.require_file_resource(
                    project.get_resource(path.relative_to(resolved).as_posix()),
                    path,
                )
                for member in snapshot.members
                for path in FlextInfraUtilitiesWorkspaceSnapshot.workspace_python_files(
                    snapshot, member
                )
                if path.suffix == c.Infra.EXT_PYTHON
            )
            return cls.snapshot_import_graph(project, resources=resources)

    @staticmethod
    def declared_class_scopes(
        scope: p.Infra.RopeScope,
        *,
        names: frozenset[str] | None = None,
    ) -> tuple[p.Infra.RopeScope, ...]:
        """Select direct class declarations retaining their final native binding.

        Required names filter native scopes before resolving any binding object.

        Returns:
            Class scopes owned and still published under their declaring name.

        Raises:
            ValueError: A selected declaration has no resolved final binding.

        """
        bindings = scope.get_defined_names()
        unknown = FlextInfraUtilitiesRopeRuntime.runtime_callable(
            c.Infra.ROPE_PYOBJECTS_MODULE, "get_unknown"
        )()
        selected: list[p.Infra.RopeScope] = []
        for child in scope.get_scopes():
            if child.get_kind() != c.Infra.RopeScopeKind.CLASS:
                continue
            name = child.pyobject.get_name()
            if names is not None and name not in names:
                continue
            binding = bindings.get(name)
            if binding is None or (value := binding.get_object()) == unknown:
                msg = f"class {name} has no resolved final native binding"
                raise ValueError(msg)
            if value is child.pyobject:
                selected.append(child)
        return tuple(selected)


__all__: list[str] = ["FlextInfraUtilitiesCodemodProject"]
