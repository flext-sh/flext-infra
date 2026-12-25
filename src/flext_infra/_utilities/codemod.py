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

        The cycle is a whole-graph verdict over each governed project's
        module-level imports (ENFORCE-006): one issue per member module names
        the complete cycle, so mod and check block on the same graph.

        Returns:
            One blocking issue per module of every runtime import cycle.

        """
        from flext_infra._utilities._codemod import (
            FlextInfraUtilitiesCodemodImportLawRules as Part,
        )

        return Part.codemod_import_cycle_issues(root)

    @staticmethod
    def codemod_import_law_issues(root: Path) -> tuple[p.Infra.Issue, ...]:
        """Report every whole-project import-law verdict.

        Returns:
            The import cycles followed by the service isolation findings.

        """
        from flext_infra._utilities._codemod import (
            FlextInfraUtilitiesCodemodImportLawRules as Part,
        )

        return Part.codemod_import_law_issues(root)

    @staticmethod
    def codemod_service_isolation_issues(root: Path) -> tuple[p.Infra.Issue, ...]:
        """Report services and tests that import outside the isolation law.

        A service imports settings, config, base, the facade families and
        letters, public FLEXT roots and the standard library; a test adds the
        project's api and cli. ``x.py`` and ``_x/`` are one service.

        Returns:
            One issue per forbidden import and per stale pending entry.

        """
        from flext_infra._utilities._codemod import (
            FlextInfraUtilitiesCodemodImportLawRules as Part,
        )

        return Part.codemod_service_isolation_issues(root)


class _FlextInfraUtilitiesCodemodNativePackage:
    """Calls to ``FlextInfraUtilitiesCodemodNativePackage``."""

    @staticmethod
    def codemod_exact_names_rule(names: Sequence[str]) -> t.JsonDict:
        """Match a captured identifier that is exactly one of ``names``.

        Returns:
            A native ``regex`` rule, or the never-matching rule for no names.

        """
        from flext_infra._utilities._codemod import (
            FlextInfraUtilitiesCodemodNativePackage as Part,
        )

        return Part.codemod_exact_names_rule(names)

    @staticmethod
    def codemod_facade_packages(
        snapshot: p.Infra.WorkspaceSnapshot, project: Path
    ) -> t.StrTuple:
        """The own package and every imported package publishing facade aliases.

        A package whose generated lazy exports publish runtime aliases is a
        FLEXT facade package wherever it is installed, the same verdict the
        import law reaches; any other imported package is a library.

        Returns:
            The sorted facade package names the project reaches.

        """
        from flext_infra._utilities._codemod import (
            FlextInfraUtilitiesCodemodNativePackage as Part,
        )

        return Part.codemod_facade_packages(snapshot, project)

    @staticmethod
    def codemod_imported_top_modules(
        snapshot: p.Infra.WorkspaceSnapshot, project: Path
    ) -> t.StrTuple:
        """Top-level packages the project's modules import absolutely.

        Returns:
            The sorted distinct top-level module names.

        """
        from flext_infra._utilities._codemod import (
            FlextInfraUtilitiesCodemodNativePackage as Part,
        )

        return Part.codemod_imported_top_modules(snapshot, project)

    @staticmethod
    def codemod_provider_aliases(
        snapshot: p.Infra.WorkspaceSnapshot,
        package: str,
    ) -> frozenset[str]:
        """Read the package's declared runtime aliases through the native source.

        Returns:
            Its one-letter lazy aliases, without package execution.

        """
        from flext_infra._utilities._codemod import (
            FlextInfraUtilitiesCodemodNativePackage as Part,
        )

        return Part.codemod_provider_aliases(snapshot, package)


class _FlextInfraUtilitiesCodemodProject:
    """Calls to ``FlextInfraUtilitiesCodemodProject``."""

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

        """
        from flext_infra._utilities._codemod import (
            FlextInfraUtilitiesCodemodProject as Part,
        )

        return Part.declared_class_scopes(scope, names=names)

    @staticmethod
    def project_import_graph(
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
        from flext_infra._utilities._codemod import (
            FlextInfraUtilitiesCodemodProject as Part,
        )

        return Part.project_import_graph(root)


class _FlextInfraUtilitiesCodemodRulesDistributions:
    """Calls to ``FlextInfraUtilitiesCodemodRulesDistributions``."""

    @staticmethod
    def codemod_runtime_distributions(root: Path) -> Mapping[str, t.StrTuple]:
        """Map import packages to the distributions of the project's own runtime.

        Installed metadata is a fact of the TARGET repository's runtime, the
        same observation its runtime closure reads; the invoking interpreter
        is never read. A project declaring no runtime requirement installs no
        distribution of its own, so nothing is observed.

        Returns:
            The import packages and the distributions providing each.

        """
        from flext_infra._utilities._codemod import (
            FlextInfraUtilitiesCodemodRulesDistributions as Part,
        )

        return Part.codemod_runtime_distributions(root)

    @staticmethod
    def codemod_target_environment(
        root: Path,
    ) -> p.Result[p.Infra.PythonEnvironmentObservation]:
        """Observe the TARGET repository's own provisioned Python environment.

        The rule plan of a repository is elected against that repository's
        runtime (``runtime_environment_dir``), never against the invoking
        interpreter: a consumer's runtime distributions live only in the
        consumer's environment. The target interpreter reports its own
        ``sys.path`` (editable ``.pth`` entries included) and import-package
        owners, once per environment: attached members share the workspace
        environment, so the interpreter is probed once for all of them.

        Returns:
            The target observation, or the first failure: an unprovisioned
            target environment, a failed interpreter probe, or a foreign
            reported prefix.

        """
        from flext_infra._utilities._codemod import (
            FlextInfraUtilitiesCodemodRulesDistributions as Part,
        )

        return Part.codemod_target_environment(root)

    @staticmethod
    def project_requirements(
        root: Path,
    ) -> p.Result[tuple[str, Sequence[str]]]:
        """Read the name and the runtime requirements a project declares.

        Returns:
            The project name and its requirements, or the manifest failure.

        """
        from flext_infra._utilities._codemod import (
            FlextInfraUtilitiesCodemodRulesDistributions as Part,
        )

        return Part.project_requirements(root)


class _FlextInfraUtilitiesCodemodTypeSetRules:
    """Calls to ``FlextInfraUtilitiesCodemodTypeSetRules``."""

    @staticmethod
    def codemod_compat_marker(klass: type, name: str) -> str | None:
        """Return the compat message a class attribute's annotation carries.

        The marker is the stdlib PEP 702 decorator used as ``Annotated``
        metadata (``Annotated[ClassVar[...], warnings.deprecated("compat: ...")]``),
        read from the attribute's own annotation source. A class implemented
        in C (``type``, reached through a metaclass) exposes
        ``__annotations__`` as a descriptor and declares no annotation source.

        Returns:
            The marker message, or ``None`` for an unmarked attribute.

        """
        from flext_infra._utilities._codemod import (
            FlextInfraUtilitiesCodemodTypeSetRules as Part,
        )

        return Part.codemod_compat_marker(klass, name)

    @staticmethod
    def codemod_compat_rules(
        snapshot: p.Infra.WorkspaceSnapshot, project: Path
    ) -> Mapping[str, t.JsonMapping]:
        """Render the rule that fails and rewires reads of compat-marked names.

        Every attribute of any facade letter whose annotation carries the
        stdlib compat marker contributes one rewriter from its facade path to
        the new path its marker names (``u.Field`` -> ``m.Field``, for
        example); one rule covers every letter. The declaration is never matched, only
        reads are, so the marked alias survives until its last reader is gone.

        Returns:
            The single native rule document keyed by its rule id, or nothing
            when no facade marks a name.

        """
        from flext_infra._utilities._codemod import (
            FlextInfraUtilitiesCodemodTypeSetRules as Part,
        )

        return Part.codemod_compat_rules(snapshot, project)

    @staticmethod
    def codemod_type_set_rules(
        snapshot: p.Infra.WorkspaceSnapshot, project: Path
    ) -> Mapping[str, t.JsonMapping]:
        """Render the type-set rule of the project's constants facade.

        Returns:
            The single native rule document keyed by its rule id, or nothing
            when the facade declares no rewirable type set.

        """
        from flext_infra._utilities._codemod import (
            FlextInfraUtilitiesCodemodTypeSetRules as Part,
        )

        return Part.codemod_type_set_rules(snapshot, project)


class FlextInfraUtilitiesCodemod(
    _FlextInfraUtilitiesCodemodImportLawRules,
    _FlextInfraUtilitiesCodemodNativePackage,
    _FlextInfraUtilitiesCodemodProject,
    _FlextInfraUtilitiesCodemodRulesDistributions,
    _FlextInfraUtilitiesCodemodTypeSetRules,
):
    """Facade for codemod."""


__all__: list[str] = ["FlextInfraUtilitiesCodemod"]
