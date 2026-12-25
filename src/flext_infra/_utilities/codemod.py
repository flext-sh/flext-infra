# AUTO-GENERATED FILE — Regenerate with: make check
"""Extracted facade class for codemod.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping
    from pathlib import Path

    from flext_infra import p, t


class _FlextInfraUtilitiesCodemodImportFormRules:
    """Calls to ``FlextInfraUtilitiesCodemodImportFormRules``."""

    @staticmethod
    def codemod_import_form_issues(
        root: Path, files: Iterable[Path] | None = None
    ) -> tuple[p.Infra.Issue, ...]:
        """Report every forbidden import of the governed Python sources.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._codemod import (
            FlextInfraUtilitiesCodemodImportFormRules,
        )

        part = FlextInfraUtilitiesCodemodImportFormRules
        return part.codemod_import_form_issues(root, files)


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
        """Report every import-law verdict that blocks.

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
    _FlextInfraUtilitiesCodemodImportFormRules,
    _FlextInfraUtilitiesCodemodImportLawRules,
    _FlextInfraUtilitiesCodemodProject,
    _FlextInfraUtilitiesCodemodTypeSetRules,
):
    """Facade for codemod."""


__all__: list[str] = ["FlextInfraUtilitiesCodemod"]
