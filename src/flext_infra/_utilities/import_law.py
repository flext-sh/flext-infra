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

        Returns:
            The cycle's modules, or nothing when no import path leads back.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawGraph as Part,
        )

        return Part.import_cycle_members(module, graph)

    @staticmethod
    def import_cycle_statements(
        project: p.Infra.RopeProject,
        cycles: Mapping[str, frozenset[str]],
        modules: Mapping[Path, str],
    ) -> t.StrTuple:
        """Describe native top-level imports of the rejected cyclic candidate.

        Returns:
            Native statements and their one-based inclusive line ranges.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawGraph as Part,
        )

        return Part.import_cycle_statements(project, cycles, modules)

    @staticmethod
    def project_import_cycles(
        graph: Mapping[str, frozenset[str]],
    ) -> Mapping[str, frozenset[str]]:
        """Map each module in a runtime import cycle to its cycle's members.

        Returns:
            The resulting ``Mapping[str, frozenset[str]]``.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawGraph as Part,
        )

        return Part.project_import_cycles(graph)

    @staticmethod
    def snapshot_import_graph(
        project: p.Infra.RopeProject,
        *,
        resources: Sequence[t.Infra.RopeFile] | None = None,
    ) -> tuple[Mapping[str, frozenset[str]], Mapping[Path, str]]:
        """Read runtime imports from an immutable proposed-source Rope graph.

        A live caller supplies governed resources. An authenticated candidate
        elects its complete native Python source scope before constructing
        resources; provider receipts do not enlarge that scope. An immutable
        snapshot keeps its captured inventory, including proposed virtual modules.
        A root conftest.py that pytest loads as a plugin, not as an importable
        module, is outside the graph.

        Returns:
            The resulting ``tuple[Mapping[str, frozenset[str]], Mapping[Path,
                str]]``.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawGraph as Part,
        )

        return Part.snapshot_import_graph(project, resources=resources)


class _FlextInfraUtilitiesImportLawNormalization:
    """Calls to ``FlextInfraUtilitiesImportLawNormalization``."""

    @staticmethod
    def import_law_family_type_checking_exempt(
        node: ast.ImportFrom,
        state: p.Infra.ImportLawPass,
        family_module: str,
    ) -> bool:
        """Whether a family TYPE_CHECKING import is outside the facade ban.

        A type-checking import never executes, so it cannot create the
        runtime cycle the family ban targets (the layer-zero rationale).
        The settings/config roots keep ADR-005's stricter law.

        Returns:
            Whether the import is exempt.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawNormalization as Part,
        )

        return Part.import_law_family_type_checking_exempt(node, state, family_module)

    @staticmethod
    def import_law_layer_zero_helper(state: p.Infra.ImportLawPass, target: str) -> bool:
        """Prove an own helper against the complete native candidate dependency graph.

        Returns:
            Whether the helper has authenticated, acyclic foundation dependencies.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawNormalization as Part,
        )

        return Part.import_law_layer_zero_helper(state, target)

    @staticmethod
    def import_law_runtime_only_layer_zero(module: str, *, namespace: str) -> bool:
        """Return whether a layer-zero module is constrained at runtime only.

        The lazy loader, bootstrap dependencies and pytest plugins are layer
        zero because they execute before the facades exist; a type-checking
        import never executes, so it cannot create that cycle. The config and
        settings roots keep ADR-005's law, which bans own facades even under
        ``TYPE_CHECKING``.

        Returns:
            Whether type-checking imports are outside the module's boundary.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawNormalization as Part,
        )

        return Part.import_law_runtime_only_layer_zero(module, namespace=namespace)

    @staticmethod
    def import_violation_verdict(*files: Path) -> p.Result[bool]:
        """Refuse the forbidden imports the last plans could not repair.

        Args:
            files: The files to answer for; every recorded file when empty.

        Returns:
            Success when none remains, or every location without a lazy route.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawNormalization as Part,
        )

        return Part.import_violation_verdict(*files)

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

        Returns:
            The rewritten source, the unchanged source when the module is out
            of scope or already canonical, or the typed failure of the
            attempted pass.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawNormalization as Part,
        )

        return Part.normalize_import_source(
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

        A typed failure of ``u.Infra.MOD_MODULE_FAILURE_TYPES`` born for
        one module (its context names ``c.Infra.MOD_FAILURE_MODULE_KEY``)
        becomes the phase's failed result, so its ``error_data`` attributes
        the module. Every engine exception escapes unchanged.

        Returns:
            The declared file effects the rewrites were planned against, then
            one plan per rewritten file, as one publication cohort; or the
            first planning failure.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawNormalization as Part,
        )

        return Part.plan_import_normalization(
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
            Whether routing the module through its root would re-enter bootstrap.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawPolicy as Part,
        )

        return Part.import_bootstrap_dependency(namespace, module, import_graph)

    @staticmethod
    def import_facade_dependencies(
        module: str,
        root_exports: Mapping[str, str],
        import_graph: Mapping[str, frozenset[str]],
    ) -> frozenset[str]:
        """Return facade aliases whose providers depend on the importing module."""
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawPolicy as Part,
        )

        return Part.import_facade_dependencies(module, root_exports, import_graph)

    @staticmethod
    def import_lazy_exports(
        project_root: Path,
        package: str,
        *,
        sources: Mapping[Path, str] | None = None,
        source_project: p.Infra.RopeProject | None = None,
    ) -> Mapping[str, str] | None:
        """Map each name one owned package ``__init__`` publishes to its module.

        The package resolves under ``src/`` or the project root (internal
        tiers). Relative targets resolve against the package; a target naming
        another distribution (``flext_cli``) stays absolute. The parse is
        memoized by the existing source parser using the exact published
        content. Each lookup resolves the current file, so same-process
        publication and newly created packages cannot retain retired routes.

        Returns:
            The published name to absolute defining module mapping, or
            ``None`` when the dotted name is a module, a missing path or,
            without ``source_project``, a package of another project.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawPolicy as Part,
        )

        return Part.import_lazy_exports(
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

        Layer zero is only what the package root executes before its lazy
        exports exist: the lazy import itself. The caller supplies that fact
        from the captured native graph; no name or path grants it. A facade
        family is a direct child of its namespace; a deeper directory that
        mirrors a family name (``tests/unit/_models``) is ordinary code.

        Returns:
            The resulting ``Literal['layer0', 'family', 'consumer']``.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawPolicy as Part,
        )

        return Part.import_module_role(module, namespace=namespace, bootstrap=bootstrap)

    @staticmethod
    def import_namespace(
        project_root: Path,
        file_path: Path,
        *,
        sources: Mapping[Path, str] | None = None,
        source_project: p.Infra.RopeProject | None = None,
    ) -> tuple[Path, str] | None:
        """Return the namespace directory and dotted module of one file.

        Regular source packages and internal tiers own their root. A declared
        PEP 420 root instead delegates publication to its first regular package
        ancestor of the file, retaining the complete declared module identity.

        Returns:
            The namespace directory and the file's dotted module name, or
            ``None`` when the file belongs to no namespace of the project.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawPolicy as Part,
        )

        return Part.import_namespace(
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

        Returns:
            The package directory, or ``None`` for a module, a missing path or
            a package of another project.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawPolicy as Part,
        )

        return Part.import_package_dir(
            project_root, package, sources=sources, source_project=source_project
        )

    @staticmethod
    def module_import_layer(module: str, *, namespace: str | None = None) -> int:
        """Return the layer rank of one dotted module of a namespace.

        A module's layer is the first path segment, from its namespace
        downwards, that names a layer either directly (``settings``,
        ``config``, ``base``, ``services``, ``api``, ``cli``) or through the
        facade family it stands for (``_models`` and ``models.py`` stand for
        ``m``) or a declared layer alias binds it to (``_result`` ranks with
        ``u``); a module naming no layer sits in the ``other`` slot. Only
        private segments continue the search: the first public segment that
        names no layer ends it, so ``tests.unit._utilities`` is a test module,
        not the ``u`` layer.

        Returns:
            The index of the module's layer in the declared order.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawPolicy as Part,
        )

        return Part.module_import_layer(module, namespace=namespace)

    @staticmethod
    def pytest_plugin_modules() -> frozenset[str]:
        """Modules the installed distributions register as pytest11 plugins.

        Returns:
            The plugin module names read from installed entry-point metadata.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawPolicy as Part,
        )

        return Part.pytest_plugin_modules()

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

        Public routing requires an initializer's explicit export declaration;
        ordinary source lookup can still address a direct module binding.
        Native provider capture propagates a TypeError for a missing folder contract.

        Returns:
            The declared native binding, or no eligible publication or binding.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawPolicy as Part,
        )

        return Part.resolve_declared_binding(
            project, binding_identity, root, sources, public_only=public_only
        )


class _FlextInfraUtilitiesImportLawPolicyPublication:
    """Calls to ``FlextInfraUtilitiesImportLawPolicyPublication``."""

    @staticmethod
    def codemod_progress(message: str, due: float = 0) -> float:
        """Report active source work at the configured heartbeat interval.

        Returns:
            The next monotonic deadline for an interval progress row.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawPolicy as Part,
        )

        return Part.codemod_progress(message, due)

    @staticmethod
    def family_letter(namespace_dir: Path, file_path: Path) -> str | None:
        """Return the facade letter of the family package holding one module.

        Returns:
            The family letter, or None outside every family package.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawPolicy as Part,
        )

        return Part.family_letter(namespace_dir, file_path)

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
            True when every present destination preserves its native identity.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawPolicy as Part,
        )

        return Part.import_contract_bindings(project, rule, module, scope, offset)

    @staticmethod
    def import_contract_routes(
        project: p.Infra.RopeProject,
        rule: p.Infra.RopeContractRule,
        resources: Sequence[p.Infra.RopeResource],
        sources: Mapping[Path, str],
    ) -> Sequence[tuple[p.Infra.RopeContractRule, Sequence[p.Infra.RopeResource]]]:
        """Bind a family's new calls through its declared helper, never its facade.

        Returns:
            Contract routes grouped by their rewritten goal and native bindings.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawPolicy as Part,
        )

        return Part.import_contract_routes(project, rule, resources, sources)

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

        Returns:
            The publishing package, or None when no parent route is needed.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawPolicy as Part,
        )

        return Part.lazy_source(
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
            The published package, owner and member of a source static method.

        """
        from flext_infra._utilities._import_law import (
            FlextInfraUtilitiesImportLawPolicy as Part,
        )

        return Part.model_utility_target(project, qualified, binding=binding)


class FlextInfraUtilitiesImportLaw(
    _FlextInfraUtilitiesImportLawGraph,
    _FlextInfraUtilitiesImportLawNormalization,
    _FlextInfraUtilitiesImportLawPolicyNamespace,
    _FlextInfraUtilitiesImportLawPolicyPublication,
):
    """Compose source policy, semantic routing and import planning through MRO."""


__all__: list[str] = ["FlextInfraUtilitiesImportLaw"]
