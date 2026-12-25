"""Extracted facade class for codemod.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from pathlib import Path

    from flext_infra import p, t


class _FlextInfraUtilitiesCodemodImportLawRules:
    """Calls to ``FlextInfraUtilitiesCodemodImportLawRules``."""

    @staticmethod
    def codemod_import_cycle_issues(root: Path) -> tuple[p.Infra.Issue, ...]:
        """Report every module the runtime import graph places in a cycle.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._codemod import (
            FlextInfraUtilitiesCodemodImportLawRules,
        )

        part = FlextInfraUtilitiesCodemodImportLawRules
        return part.codemod_import_cycle_issues(root)

    @staticmethod
    def codemod_import_law_issues(root: Path) -> tuple[p.Infra.Issue, ...]:
        """Report every whole-project import-law verdict.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._codemod import (
            FlextInfraUtilitiesCodemodImportLawRules,
        )

        part = FlextInfraUtilitiesCodemodImportLawRules
        return part.codemod_import_law_issues(root)

    @staticmethod
    def codemod_service_isolation_issues(root: Path) -> tuple[p.Infra.Issue, ...]:
        """Report services and tests that import outside the isolation law.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._codemod import (
            FlextInfraUtilitiesCodemodImportLawRules,
        )

        part = FlextInfraUtilitiesCodemodImportLawRules
        return part.codemod_service_isolation_issues(root)


class _FlextInfraUtilitiesCodemodNativePackage:
    """Calls to ``FlextInfraUtilitiesCodemodNativePackage``."""

    @staticmethod
    def codemod_exact_names_rule(names: Sequence[str]) -> t.JsonDict:
        """Match a captured identifier that is exactly one of ``names``.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._codemod import (
            FlextInfraUtilitiesCodemodNativePackage,
        )

        part = FlextInfraUtilitiesCodemodNativePackage
        return part.codemod_exact_names_rule(names)

    @staticmethod
    def codemod_facade_packages(
        snapshot: p.Infra.WorkspaceSnapshot, project: Path
    ) -> t.StrTuple:
        """The own package and every imported package publishing facade aliases.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._codemod import (
            FlextInfraUtilitiesCodemodNativePackage,
        )

        part = FlextInfraUtilitiesCodemodNativePackage
        return part.codemod_facade_packages(snapshot, project)

    @staticmethod
    def codemod_imported_top_modules(
        snapshot: p.Infra.WorkspaceSnapshot, project: Path
    ) -> t.StrTuple:
        """Top-level packages the project's modules import absolutely.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._codemod import (
            FlextInfraUtilitiesCodemodNativePackage,
        )

        part = FlextInfraUtilitiesCodemodNativePackage
        return part.codemod_imported_top_modules(snapshot, project)

    @staticmethod
    def codemod_provider_aliases(
        snapshot: p.Infra.WorkspaceSnapshot,
        package: str,
    ) -> frozenset[str]:
        """Read the package's declared runtime aliases through the native source.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._codemod import (
            FlextInfraUtilitiesCodemodNativePackage,
        )

        part = FlextInfraUtilitiesCodemodNativePackage
        return part.codemod_provider_aliases(snapshot, package)


class _FlextInfraUtilitiesCodemodProject:
    """Calls to ``FlextInfraUtilitiesCodemodProject``."""

    @staticmethod
    def declared_class_scopes(
        scope: p.Infra.RopeScope,
        *,
        names: frozenset[str] | None = None,
    ) -> tuple[p.Infra.RopeScope, ...]:
        """Select direct class declarations retaining their final native binding.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._codemod import FlextInfraUtilitiesCodemodProject

        part = FlextInfraUtilitiesCodemodProject
        return part.declared_class_scopes(scope, names=names)

    @staticmethod
    def project_import_graph(
        root: Path,
    ) -> tuple[Mapping[str, frozenset[str]], Mapping[Path, str]]:
        """Return the runtime import graph and the module name of each file.

        The part documents the rest.

        """
        from flext_infra._utilities._codemod import FlextInfraUtilitiesCodemodProject

        part = FlextInfraUtilitiesCodemodProject
        return part.project_import_graph(root)


class _FlextInfraUtilitiesCodemodRulesDistributions:
    """Calls to ``FlextInfraUtilitiesCodemodRulesDistributions``."""

    @staticmethod
    def codemod_runtime_distributions(root: Path) -> Mapping[str, t.StrTuple]:
        """Map import packages to the distributions of the project's own runtime.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._codemod import (
            FlextInfraUtilitiesCodemodRulesDistributions,
        )

        part = FlextInfraUtilitiesCodemodRulesDistributions
        return part.codemod_runtime_distributions(root)

    @staticmethod
    def codemod_target_environment(
        root: Path,
    ) -> p.Result[p.Infra.PythonEnvironmentObservation]:
        """Observe the TARGET repository's own provisioned Python environment.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._codemod import (
            FlextInfraUtilitiesCodemodRulesDistributions,
        )

        part = FlextInfraUtilitiesCodemodRulesDistributions
        return part.codemod_target_environment(root)

    @staticmethod
    def project_requirements(
        root: Path,
    ) -> p.Result[tuple[str, Sequence[str]]]:
        """Read the name and the runtime requirements a project declares.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._codemod import (
            FlextInfraUtilitiesCodemodRulesDistributions,
        )

        part = FlextInfraUtilitiesCodemodRulesDistributions
        return part.project_requirements(root)


class _FlextInfraUtilitiesCodemodTypeSetRules:
    """Calls to ``FlextInfraUtilitiesCodemodTypeSetRules``."""

    @staticmethod
    def codemod_compat_marker(klass: type, name: str) -> str | None:
        """Return the compat message a class attribute's annotation carries.

        The part documents the rest.

        """
        from flext_infra._utilities._codemod import (
            FlextInfraUtilitiesCodemodTypeSetRules,
        )

        part = FlextInfraUtilitiesCodemodTypeSetRules
        return part.codemod_compat_marker(klass, name)

    @staticmethod
    def codemod_compat_rules(
        snapshot: p.Infra.WorkspaceSnapshot, project: Path
    ) -> Mapping[str, t.JsonMapping]:
        """Render the rule that fails and rewires reads of compat-marked names.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._codemod import (
            FlextInfraUtilitiesCodemodTypeSetRules,
        )

        part = FlextInfraUtilitiesCodemodTypeSetRules
        return part.codemod_compat_rules(snapshot, project)

    @staticmethod
    def codemod_type_set_rules(
        snapshot: p.Infra.WorkspaceSnapshot, project: Path
    ) -> Mapping[str, t.JsonMapping]:
        """Render the type-set rule of the project's constants facade.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._codemod import (
            FlextInfraUtilitiesCodemodTypeSetRules,
        )

        part = FlextInfraUtilitiesCodemodTypeSetRules
        return part.codemod_type_set_rules(snapshot, project)


class FlextInfraUtilitiesCodemod(
    _FlextInfraUtilitiesCodemodImportLawRules,
    _FlextInfraUtilitiesCodemodNativePackage,
    _FlextInfraUtilitiesCodemodProject,
    _FlextInfraUtilitiesCodemodRulesDistributions,
    _FlextInfraUtilitiesCodemodTypeSetRules,
):
    """Facade for codemod."""


__all__: list[str] = ["FlextInfraUtilitiesCodemod"]
