"""Package-scope SSOT facts: facade-family packages and imported top modules.

The facade-family packages a project owns are read statically from the
facade-family declarations, and imported top modules from the shared Rope
binding index; no project module is imported.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from pathlib import Path

from flext_infra import c, p, t
from flext_infra._utilities import FlextInfraUtilitiesWorkspaceSnapshot
from flext_infra._utilities._pyproject import FlextInfraUtilitiesPyprojectConform
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeCore,
    FlextInfraUtilitiesRopeRuntime,
    FlextInfraUtilitiesRopeSourceBasesAliases,
)


class FlextInfraUtilitiesCodemodNativePackage:
    """Derive facade-family packages and the top modules a project imports."""

    @staticmethod
    def codemod_exact_names_rule(names: Sequence[str]) -> t.JsonDict:
        """Match a captured identifier that is exactly one of ``names``.

        Returns:
            A native ``regex`` rule, or the never-matching rule for no names.

        """
        if not names:
            return {"regex": c.Infra.CODEMOD_NEVER_MATCH_REGEX}
        alternatives = "|".join(re.escape(name) for name in sorted(set(names)))
        return {"regex": rf"^(?:{alternatives})$"}

    @classmethod
    def codemod_provider_aliases(
        cls,
        snapshot: p.Infra.WorkspaceSnapshot,
        package: str,
    ) -> frozenset[str]:
        """Read the package's declared runtime aliases through the native source.

        Returns:
            Its one-letter lazy aliases, without package execution.

        Raises:
            ValueError: If an elected native initializer has no source resource.

        """
        observed = snapshot.provider_aliases.get(package)
        if observed is not None:
            return observed
        module = FlextInfraUtilitiesRopeCore.package_initializer(
            snapshot.engine, package
        )
        if module is None:
            return frozenset()
        resource = module.get_resource()
        if resource is None:
            message = f"installed package initializer has no resource: {package}"
            raise ValueError(message)
        routes = FlextInfraUtilitiesRopeSourceBasesAliases.lazy_module_aliases(
            package,
            Path(resource.real_path),
            module.source_code,
            project=snapshot.engine,
            pymodule=module,
        )
        aliases = frozenset(
            alias for alias in routes if len(alias) == 1 and alias.islower()
        )
        snapshot.provider_aliases[package] = aliases
        return aliases

    @staticmethod
    def _codemod_binding_index(
        snapshot: p.Infra.WorkspaceSnapshot, path: Path
    ) -> p.Infra.RopeSourceBindingIndex:
        """Rope's source binding index of one snapshot module.

        Returns:
            The index Rope builds over the module's one parse.

        """
        FlextInfraUtilitiesWorkspaceSnapshot.workspace_source(snapshot, path)
        return FlextInfraUtilitiesRopeRuntime.require_source_module(
            FlextInfraUtilitiesRopeCore.resolve_pymodule(
                snapshot.engine,
                FlextInfraUtilitiesRopeRuntime.file_resource_at(snapshot.engine, path),
            )
        ).get_source_binding_index()

    @classmethod
    def codemod_imported_top_modules(
        cls, snapshot: p.Infra.WorkspaceSnapshot, project: Path
    ) -> t.StrTuple:
        """Top-level packages the project's modules import absolutely.

        Returns:
            The sorted distinct top-level module names.

        """
        root = project.resolve()
        if root in snapshot.absolute_import_roots:
            return snapshot.absolute_import_roots[root]
        snapshots = FlextInfraUtilitiesWorkspaceSnapshot
        imported: set[str] = set()
        for path in snapshots.workspace_python_files(snapshot, root):
            imported.update(
                cls._codemod_binding_index(snapshot, path).absolute_import_roots()
            )
        snapshot.absolute_import_roots[root] = tuple(sorted(imported))
        return snapshot.absolute_import_roots[root]

    @classmethod
    def codemod_facade_packages(
        cls, snapshot: p.Infra.WorkspaceSnapshot, project: Path
    ) -> t.StrTuple:
        """The own package and every imported package publishing facade aliases.

        A package whose generated lazy exports publish runtime aliases is a
        FLEXT facade package wherever it is installed, the same verdict the
        import law reaches; any other imported package is a library.

        Returns:
            The sorted facade package names the project reaches.

        """
        own = FlextInfraUtilitiesPyprojectConform.project_package_name(
            project.absolute()
        )
        return tuple(
            sorted({
                own,
                *(
                    module
                    for module in cls.codemod_imported_top_modules(snapshot, project)
                    if module != own and cls.codemod_provider_aliases(snapshot, module)
                ),
            })
        )


__all__: list[str] = ["FlextInfraUtilitiesCodemodNativePackage"]
