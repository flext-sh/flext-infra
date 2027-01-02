# AUTO-GENERATED FILE — Regenerate with: make check
"""Canonical import-law facade over its source-owned capability parts.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import ast
    from collections.abc import Mapping, Sequence
    from pathlib import Path
    from typing import Literal

    from flext_infra import p, t


class _FlextInfraUtilitiesImportLawGraph:
    """Calls to ``FlextInfraUtilitiesImportLawGraph``."""

    @staticmethod
    def import_cycle_members(
        module: str, graph: Mapping[str, frozenset[str]]
    ) -> frozenset[str]:
        """Return the members of the runtime import cycle ``module`` closes.

        The part documents the rest.

        """
        from flext_infra._utilities._import_law import FlextInfraUtilitiesImportLawGraph

        part = FlextInfraUtilitiesImportLawGraph
        return part.import_cycle_members(module, graph)

    @staticmethod
    def import_cycle_statements(
        project: p.Infra.RopeProject,
        cycles: Mapping[str, frozenset[str]],
        modules: Mapping[Path, str],
    ) -> t.StrTuple:
        """Describe native top-level imports of the rejected cyclic candidate.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._import_law import FlextInfraUtilitiesImportLawGraph

        part = FlextInfraUtilitiesImportLawGraph
        return part.import_cycle_statements(project, cycles, modules)

    @staticmethod
    def import_law_reaches(
        project: p.Infra.RopeProject,
        module: str,
        forbidden: frozenset[str],
    ) -> bool:
        """Return whether opening ``module`` loads a forbidden top-level library.

        The part documents the rest.

        """
        from flext_infra._utilities._import_law import FlextInfraUtilitiesImportLawGraph

        part = FlextInfraUtilitiesImportLawGraph
        return part.import_law_reaches(project, module, forbidden)

    @staticmethod
    def project_import_cycles(
        graph: Mapping[str, frozenset[str]],
    ) -> Mapping[str, frozenset[str]]:
        """Map each module in a runtime import cycle to its cycle's members.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._import_law import FlextInfraUtilitiesImportLawGraph

        part = FlextInfraUtilitiesImportLawGraph
        return part.project_import_cycles(graph)

    @staticmethod
    def requested_import_graph(
        project: p.Infra.RopeProject,
        *,
        resources: Sequence[p.Infra.RopeFile] | None = None,
    ) -> tuple[Mapping[str, frozenset[str]], Mapping[Path, str]]:
        """Name every module and read the imports of the requested ones only.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._import_law import FlextInfraUtilitiesImportLawGraph

        part = FlextInfraUtilitiesImportLawGraph
        return part.requested_import_graph(project, resources=resources)

    @staticmethod
    def snapshot_import_graph(
        project: p.Infra.RopeProject,
        *,
        resources: Sequence[p.Infra.RopeFile] | None = None,
    ) -> tuple[Mapping[str, frozenset[str]], Mapping[Path, str]]:
        """Read runtime imports from an immutable proposed-source Rope graph.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._import_law import FlextInfraUtilitiesImportLawGraph

        part = FlextInfraUtilitiesImportLawGraph
        return part.snapshot_import_graph(project, resources=resources)


class _FlextInfraUtilitiesImportLawNormalization:
    """Calls to ``FlextInfraUtilitiesImportLawNormalization``."""

    @staticmethod
    def import_law_family_type_checking_exempt(
        node: ast.ImportFrom,
        state: p.Infra.ImportLawPass,
        family_module: str,
    ) -> bool:
        """Whether a family TYPE_CHECKING import is outside the facade ban.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawNormalization,
        )

        part = FlextInfraUtilitiesImportLawNormalization
        return part.import_law_family_type_checking_exempt(node, state, family_module)

    @staticmethod
    def import_law_layer_zero_helper(state: p.Infra.ImportLawPass, target: str) -> bool:
        """Prove an own helper against the complete native candidate dependency graph.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawNormalization,
        )

        part = FlextInfraUtilitiesImportLawNormalization
        return part.import_law_layer_zero_helper(state, target)

    @staticmethod
    def import_law_runtime_only_layer_zero(module: str, *, namespace: str) -> bool:
        """Return whether a layer-zero module is constrained at runtime only.

        The part documents the rest.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawNormalization,
        )

        part = FlextInfraUtilitiesImportLawNormalization
        return part.import_law_runtime_only_layer_zero(module, namespace=namespace)

    @staticmethod
    def import_violation_verdict(*files: Path) -> p.Result[bool]:
        """Refuse, or only warn, what no plan could repair.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawNormalization,
        )

        part = FlextInfraUtilitiesImportLawNormalization
        return part.import_violation_verdict(*files)

    @staticmethod
    def normalize_import_source(
        *,
        project_root: Path,
        file_path: Path,
        source: str,
        import_graph: Mapping[str, frozenset[str]] | None = None,
        sources: Mapping[Path, str] | None = None,
    ) -> p.Result[str]:
        """Return the canonical form of one module.

        The part documents the rest.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawNormalization,
        )

        part = FlextInfraUtilitiesImportLawNormalization
        return part.normalize_import_source(
            project_root=project_root,
            file_path=file_path,
            source=source,
            import_graph=import_graph,
            sources=sources,
        )

    @staticmethod
    def plan_import_normalization(
        project_root: Path,
        files: Sequence[Path],
        *,
        sources: Mapping[Path, str],
        declared_files: tuple[p.Infra.CodegenFilePlan, ...],
        snapshot: p.Infra.WorkspaceSnapshot,
    ) -> p.Result[tuple[p.Infra.CodegenFilePlan, ...]]:
        """Plan import rewrites at this phase's declared result boundary.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawNormalization,
        )

        part = FlextInfraUtilitiesImportLawNormalization
        return part.plan_import_normalization(
            project_root,
            files,
            sources=sources,
            declared_files=declared_files,
            snapshot=snapshot,
        )


class _FlextInfraUtilitiesImportLawPolicyNamespace:
    """Calls to ``FlextInfraUtilitiesImportLawPolicyNamespace``."""

    @staticmethod
    def import_bootstrap_dependency(
        namespace: str,
        module: str,
        import_graph: Mapping[str, frozenset[str]],
    ) -> bool:
        """Identify modules the root executes before lazy exports are installed.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawPolicy,
        )

        part = FlextInfraUtilitiesImportLawPolicy
        return part.import_bootstrap_dependency(namespace, module, import_graph)

    @staticmethod
    def import_facade_dependencies(
        module: str,
        root_exports: Mapping[str, str],
        import_graph: Mapping[str, frozenset[str]],
    ) -> frozenset[str]:
        """Return facade aliases whose providers depend on the importing module."""
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawPolicy,
        )

        part = FlextInfraUtilitiesImportLawPolicy
        return part.import_facade_dependencies(module, root_exports, import_graph)

    @staticmethod
    def import_lazy_exports(
        project_root: Path,
        package: str,
        *,
        sources: Mapping[Path, str] | None = None,
        source_project: p.Infra.RopeProject | None = None,
    ) -> Mapping[str, str] | None:
        """Map each name one owned package ``__init__`` publishes to its module.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawPolicy,
        )

        part = FlextInfraUtilitiesImportLawPolicy
        return part.import_lazy_exports(
            project_root, package, sources=sources, source_project=source_project
        )

    @staticmethod
    def import_module_role(
        module: str,
        *,
        namespace: str | None = None,
        bootstrap: bool = False,
    ) -> Literal["layer0", "family", "consumer"]:
        """Classify a module from its bootstrap fact and the family vocabulary.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawPolicy,
        )

        part = FlextInfraUtilitiesImportLawPolicy
        return part.import_module_role(module, namespace=namespace, bootstrap=bootstrap)

    @staticmethod
    def import_namespace(
        project_root: Path,
        file_path: Path,
        *,
        sources: Mapping[Path, str] | None = None,
        source_project: p.Infra.RopeProject | None = None,
    ) -> tuple[Path, str] | None:
        """Return the namespace directory and dotted module of one file.

        The part documents the rest.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawPolicy,
        )

        part = FlextInfraUtilitiesImportLawPolicy
        return part.import_namespace(
            project_root, file_path, sources=sources, source_project=source_project
        )

    @staticmethod
    def import_package_dir(
        project_root: Path,
        package: str,
        *,
        sources: Mapping[Path, str] | None = None,
        source_project: p.Infra.RopeProject | None = None,
    ) -> Path | None:
        """Return the directory of one dotted package the project owns.

        The part documents the rest.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawPolicy,
        )

        part = FlextInfraUtilitiesImportLawPolicy
        return part.import_package_dir(
            project_root, package, sources=sources, source_project=source_project
        )

    @staticmethod
    def import_package_open(module: str, package: str) -> bool:
        """Judge whether a module may import from one package of its project.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawPolicy,
        )

        part = FlextInfraUtilitiesImportLawPolicy
        return part.import_package_open(module, package)

    @staticmethod
    def lazy_export_routes(package: str, init: Path, source: str) -> Mapping[str, str]:
        """Map each name one package initializer publishes to its module.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawPolicy,
        )

        part = FlextInfraUtilitiesImportLawPolicy
        return part.lazy_export_routes(package, init, source)

    @staticmethod
    def module_import_layer(module: str, *, namespace: str | None = None) -> int:
        """Return the layer rank of one dotted module of a namespace.

        The part documents the rest.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawPolicy,
        )

        part = FlextInfraUtilitiesImportLawPolicy
        return part.module_import_layer(module, namespace=namespace)

    @staticmethod
    def pytest_plugin_modules() -> frozenset[str]:
        """Modules the installed distributions register as pytest11 plugins.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawPolicy,
        )

        part = FlextInfraUtilitiesImportLawPolicy
        return part.pytest_plugin_modules()

    @staticmethod
    def resolve_declared_binding(
        project: p.Infra.RopeProject,
        binding_identity: tuple[str, str],
        root: Path,
        sources: Mapping[Path, str],
        *,
        public_only: bool = False,
    ) -> p.Infra.RopePyName | None:
        """Follow the existing native lazy routes without losing tuple aliases.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawPolicy,
        )

        part = FlextInfraUtilitiesImportLawPolicy
        return part.resolve_declared_binding(
            project, binding_identity, root, sources, public_only=public_only
        )

    @staticmethod
    def ruff_per_file_ignores(
        project_root: Path,
        document: p.Infra.ToolConfigDocument,
        *,
        source_project: p.Infra.RopeProject | None = None,
    ) -> t.JsonDict:
        """Compose the declared rows with one exact row per generated subfacade.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawPolicy,
        )

        part = FlextInfraUtilitiesImportLawPolicy
        return part.ruff_per_file_ignores(
            project_root, document, source_project=source_project
        )

    @staticmethod
    def subfacade_modules(
        project_root: Path,
        *,
        source_project: p.Infra.RopeProject | None = None,
    ) -> tuple[Path, ...]:
        """List the generated subfacades that import only their subfolder inline.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawPolicy,
        )

        part = FlextInfraUtilitiesImportLawPolicy
        return part.subfacade_modules(project_root, source_project=source_project)

    @staticmethod
    def subfacade_subfolder(module: str) -> str | None:
        """Name the private subfolder a subfacade module may own.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawPolicy,
        )

        part = FlextInfraUtilitiesImportLawPolicy
        return part.subfacade_subfolder(module)


class _FlextInfraUtilitiesImportLawPolicyPublication:
    """Calls to ``FlextInfraUtilitiesImportLawPolicyPublication``."""

    @staticmethod
    def codemod_progress(message: str, due: float = 0) -> float:
        """Report active source work at the configured heartbeat interval.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawPolicy,
        )

        part = FlextInfraUtilitiesImportLawPolicy
        return part.codemod_progress(message, due)

    @staticmethod
    def family_letter(namespace_dir: Path, file_path: Path) -> str | None:
        """Return the facade letter of the family package holding one module.

        The part documents the rest.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawPolicy,
        )

        part = FlextInfraUtilitiesImportLawPolicy
        return part.family_letter(namespace_dir, file_path)

    @staticmethod
    def import_contract_bindings(
        project: p.Infra.RopeProject,
        rule: p.Infra.RopeContractRule,
        module: p.Infra.RopePyModule,
        scope: p.Infra.RopeScope,
        offset: int,
    ) -> bool:
        """Prove each destination and its preceding unconditional import.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawPolicy,
        )

        part = FlextInfraUtilitiesImportLawPolicy
        return part.import_contract_bindings(project, rule, module, scope, offset)

    @staticmethod
    def import_contract_routes(
        project: p.Infra.RopeProject,
        rule: p.Infra.RopeContractRule,
        resources: Sequence[p.Infra.RopeResource],
        sources: Mapping[Path, str],
    ) -> Sequence[tuple[p.Infra.RopeContractRule, Sequence[p.Infra.RopeResource]]]:
        """Bind a family's new calls through its declared helper, never its facade.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawPolicy,
        )

        part = FlextInfraUtilitiesImportLawPolicy
        return part.import_contract_routes(project, rule, resources, sources)

    @staticmethod
    def lazy_source(
        scope: p.Infra.ImportLawScope,
        module: str,
        name: str,
        *,
        source_project: p.Infra.RopeProject,
        sources: Mapping[Path, str] | None = None,
    ) -> str | None:
        """Return the nearest package that lazily publishes one leaf object.

        The part documents the rest.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawPolicy,
        )

        part = FlextInfraUtilitiesImportLawPolicy
        return part.lazy_source(
            scope, module, name, source_project=source_project, sources=sources
        )

    @staticmethod
    def model_utility_target(
        project: p.Infra.RopeProject,
        qualified: str,
        *,
        binding: p.Infra.RopePyName | None = None,
    ) -> tuple[str, str, str] | None:
        """Prove a model helper's native static identity and lazy publication.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawPolicy,
        )

        part = FlextInfraUtilitiesImportLawPolicy
        return part.model_utility_target(project, qualified, binding=binding)


class _FlextInfraUtilitiesImportLawPolicyUpstream:
    """Calls to ``FlextInfraUtilitiesImportLawPolicyUpstream``."""

    @staticmethod
    def elect_letter_upstream(
        project: p.Infra.RopeProject,
        location: tuple[Path, str, str],
        candidates: Mapping[str, p.Infra.RopeSourceClass],
        consumed: tuple[p.Infra.RopePyObject, Sequence[t.StrTuple]],
    ) -> p.Result[str]:
        """Elect the package one module imports a facade letter from.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawPolicy,
        )

        part = FlextInfraUtilitiesImportLawPolicy
        return part.elect_letter_upstream(project, location, candidates, consumed)

    @staticmethod
    def letter_exposes(
        facade: p.Infra.RopePyObject,
        candidate: p.Infra.RopePyObject,
        paths: Sequence[t.StrTuple],
    ) -> bool:
        """Prove that a candidate facade serves every member unchanged.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawPolicy,
        )

        part = FlextInfraUtilitiesImportLawPolicy
        return part.letter_exposes(facade, candidate, paths)

    @staticmethod
    def letter_upstream_candidates(
        project: p.Infra.RopeProject,
        namespace: str,
        letter: str,
        facade: p.Infra.RopePyObject,
    ) -> Mapping[str, p.Infra.RopeSourceClass]:
        """Find the direct foreign parents of a package's own facade.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawPolicy,
        )

        part = FlextInfraUtilitiesImportLawPolicy
        return part.letter_upstream_candidates(project, namespace, letter, facade)

    @staticmethod
    def letter_upstream_rule(family: str) -> p.Infra.RopeLetterUpstreamRule | None:
        """Return the catalogue row that governs one facade family.

        The part documents the rest.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawPolicy,
        )

        part = FlextInfraUtilitiesImportLawPolicy
        return part.letter_upstream_rule(family)

    @staticmethod
    def letter_upstreams_enforced(
        project: p.Infra.RopeProject, file_path: Path, family: str
    ) -> bool:
        """Decide whether one project repairs its letters or only reports them.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawPolicy,
        )

        part = FlextInfraUtilitiesImportLawPolicy
        return part.letter_upstreams_enforced(project, file_path, family)


class FlextInfraUtilitiesImportLaw(
    _FlextInfraUtilitiesImportLawGraph,
    _FlextInfraUtilitiesImportLawNormalization,
    _FlextInfraUtilitiesImportLawPolicyNamespace,
    _FlextInfraUtilitiesImportLawPolicyPublication,
    _FlextInfraUtilitiesImportLawPolicyUpstream,
):
    """Compose source policy, semantic routing and import planning through MRO."""


__all__: list[str] = ["FlextInfraUtilitiesImportLaw"]
