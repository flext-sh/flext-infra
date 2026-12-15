"""Semantic private-import cutover planning.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
from collections.abc import Mapping, MutableMapping, Sequence
from typing import TYPE_CHECKING

from flext_infra import m, p, r, t
from flext_infra._utilities import (
    FlextInfraUtilitiesCodegenNamespace,
    FlextInfraUtilitiesImportLaw,
    FlextInfraUtilitiesPrivateImportAncestry,
    FlextInfraUtilitiesPrivateImportFacades,
    FlextInfraUtilitiesPrivateImportValidation,
    FlextInfraUtilitiesProjectDiscovery,
)
from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis
from flext_infra._utilities._semantic_cutover import (
    FlextInfraUtilitiesSemanticCutoverEdits,
    FlextInfraUtilitiesSemanticCutoverPrivateImportCst,
)

if TYPE_CHECKING:
    from pathlib import Path


class FlextInfraUtilitiesSemanticCutoverPrivateImports(
    FlextInfraUtilitiesSemanticCutoverPrivateImportCst,
    FlextInfraUtilitiesSemanticCutoverEdits,
):
    """Plan uniquely public cutovers for cross-owner private imports.

    The ``ban-private-import`` rule reports only private imports of another
    package; imports inside one package are absolute and stay as written.
    """

    @classmethod
    def relocate_declared_exports(
        cls,
        source: str,
        exports: Mapping[str, tuple[str, str]],
    ) -> str:
        """Keep lexical scopes and ``as`` aliases while selecting public owners.

        Returns:
            The resulting ``str``.

        """
        if not exports:
            return source
        lines = source.splitlines(keepends=True)
        replacements: list[tuple[int, int, list[str]]] = []
        for node in ast.walk(ast.parse(source)):
            if (
                not isinstance(node, ast.ImportFrom)
                or node.level
                or node.module is None
            ):
                continue
            module = node.module
            if not any(
                f"{module}.{imported.name}" in exports for imported in node.names
            ):
                continue
            first = lines[node.lineno - 1]
            indent = first[: len(first) - len(first.lstrip())]
            statements: list[str] = []
            for imported in node.names:
                destination = exports.get(f"{module}.{imported.name}")
                public_module, public_name = (
                    destination if destination is not None else (module, imported.name)
                )
                asname = imported.asname
                if asname is None and public_name != imported.name:
                    asname = imported.name
                statement = f"from {public_module} import {public_name}"
                if asname is not None and asname != public_name:
                    statement = f"{statement} as {asname}"
                statements.append(f"{indent}{statement}\n")
            replacements.append((
                node.lineno - 1,
                node.end_lineno or node.lineno,
                statements,
            ))
        for start, end, statements in reversed(replacements):
            lines[start:end] = statements
        return "".join(lines)

    @staticmethod
    def _is_type_only(
        parents: Mapping[int, t.Infra.RopeAstNode],
        node: ast.AST,
    ) -> bool:
        """Report whether one node sits inside a ``TYPE_CHECKING`` boundary.

        Returns:
            The resulting ``bool``.

        """
        parent = parents.get(id(node))
        while parent is not None:
            if (
                isinstance(parent, ast.If)
                and isinstance(parent.test, ast.Name)
                and parent.test.id == "TYPE_CHECKING"
            ):
                return True
            parent = parents.get(id(parent))
        return False

    @staticmethod
    def _imported_public_aliases(
        node: ast.ImportFrom,
        plan: p.Infra.PrivateImportRewritePlan,
    ) -> set[str]:
        """Return the facade aliases one import-from statement contributes.

        Returns:
            The resulting ``set[str]``.

        """
        aliases: set[str] = set()
        module = node.module
        if module is None:
            return aliases
        for imported in node.names:
            qualified = f"{module}.{imported.name}"
            if imported.name in plan.removals.get(module, frozenset()):
                reference = plan.replacements.get(qualified)
                if reference is not None:
                    aliases.add(reference.split(".", 1)[0])
            elif imported.name in plan.obsolete_imports.get(
                module,
                frozenset(),
            ):
                aliases.add(imported.asname or imported.name)
            elif (
                plan.public_imports.get(imported.name) == module
                and imported.asname is None
            ):
                aliases.add(imported.name)
        return aliases

    @classmethod
    def _runtime_public_aliases(
        cls,
        tree: ast.Module,
        plan: p.Infra.PrivateImportRewritePlan,
    ) -> frozenset[str]:
        """Return facades required outside a ``TYPE_CHECKING`` boundary.

        Returns:
            Facades required outside a ``TYPE_CHECKING`` boundary.

        """
        parents = FlextInfraUtilitiesRopeAnalysis.ast_parent_map(tree)
        runtime_aliases: set[str] = set()
        for node in ast.walk(tree):
            if not isinstance(node, ast.ImportFrom) or node.module is None:
                continue
            if not cls._is_type_only(parents, node):
                runtime_aliases.update(cls._imported_public_aliases(node, plan))
        return frozenset(runtime_aliases)

    @classmethod
    def _cross_owner_statements(
        cls,
        live_findings: Sequence[p.Infra.ModOccurrence],
    ) -> tuple[str, ...]:
        """Return the cross-owner private import texts among live findings.

        Returns:
            The resulting ``tuple[str, ...],``.

        """
        cross_owner_statements: list[str] = []
        for finding in live_findings:
            statement = cls._finding_statement(finding)
            if not isinstance(statement, ast.ImportFrom) or statement.level:
                continue
            if (
                FlextInfraUtilitiesPrivateImportFacades.private_owner(
                    statement.module or "",
                )
                is not None
            ):
                cross_owner_statements.append(finding.text)
        return tuple(cross_owner_statements)

    @classmethod
    def _resolved_facades(
        cls,
        cross_owner_statements: tuple[str, ...],
        sources: Mapping[Path, str],
        *,
        project: p.Infra.RopeProject,
    ) -> tuple[
        Mapping[str, tuple[tuple[ast.Module, str, str, str], ...]],
        tuple[
            Mapping[str, set[str]],
            Mapping[str, set[str]],
            Mapping[str, tuple[str, ...]],
        ],
    ]:
        """Resolve facade inventories for the cross-owner import statements.

        Returns:
            The resulting ``(facades, bindings)`` pair, where bindings carries
            ``(export bindings, declared exports, class bases)``.

        """
        facades: Mapping[
            str,
            tuple[tuple[ast.Module, str, str, str], ...],
        ] = {}
        bindings: tuple[
            Mapping[str, set[str]],
            Mapping[str, set[str]],
            Mapping[str, tuple[str, ...]],
        ] = ({}, {}, {})
        if not cross_owner_statements:
            return facades, bindings
        discovery_sources = FlextInfraUtilitiesPrivateImportFacades.reachable_sources(
            FlextInfraUtilitiesPrivateImportFacades.source_modules(sources),
            cross_owner_statements,
        )
        export_bindings, declared_exports = (
            FlextInfraUtilitiesPrivateImportFacades.declared_exports(
                discovery_sources,
                project=project,
            )
        )
        return (
            FlextInfraUtilitiesPrivateImportFacades.discover(discovery_sources),
            (
                export_bindings,
                declared_exports,
                FlextInfraUtilitiesPrivateImportAncestry.class_bases(discovery_sources),
            ),
        )

    @staticmethod
    def _import_target_reference(
        package: str,
        qualified: str,
        imported: ast.alias,
        facades: Mapping[
            str,
            tuple[tuple[ast.Module, str, str, str], ...],
        ],
        bindings: tuple[
            Mapping[str, set[str]],
            Mapping[str, set[str]],
            Mapping[str, tuple[str, ...]],
        ],
    ) -> str | None:
        """Resolve one imported private name to its public facade reference.

        Returns:
            The resulting ``str | None``.

        """
        export_bindings, _declared_exports, class_bases = bindings
        return FlextInfraUtilitiesPrivateImportFacades.facade_alias_binding(
            owners=facades.get(package, ()),
            alias=imported.asname,
        ) or FlextInfraUtilitiesPrivateImportFacades.public_reference(
            owners=facades.get(package, ()),
            package=package,
            qualified=qualified,
            bindings=export_bindings,
            class_bases=class_bases,
        )

    @staticmethod
    def _finding_is_own_family_facade(
        root: Path,
        file_path: Path,
        private_module: str,
    ) -> bool:
        """Report whether the consumer declares the imported private family facade.

        The import law binds the owning family facade (for example
        ``typings.py`` over ``_typings``) to import through its family
        package, so that own-family import is canonical and never a
        cross-owner finding; rerouting it to the namespace root would create
        a reverse runtime dependency cycle.

        Returns:
            Whether the consumer is the imported family's own facade module
            inside the same namespace.

        """
        namespace = FlextInfraUtilitiesProjectDiscovery.package_name_for_dir(
            file_path.parent,
            project_root=root,
        )
        if not namespace or not private_module.startswith(f"{namespace}."):
            return False
        private_directory = next(
            (
                part
                for part in private_module.split(".")
                if part.startswith("_") and not part.startswith("__")
            ),
            "",
        )
        family = (
            FlextInfraUtilitiesCodegenNamespace.facade_family_of_directory(
                private_directory,
            )
            if private_directory
            else None
        )
        consumer = FlextInfraUtilitiesCodegenNamespace.facade_family_of_file(
            file_path.name,
        )
        return family is not None and family == consumer

    @staticmethod
    def _finding_is_layer_zero_helper(
        root: Path,
        file_path: Path,
        private_module: str,
    ) -> bool:
        """Report whether a layer-zero module keeps its own layer-zero helper.

        ADR-005 admits a config/settings module importing a source-proven
        acyclic layer-zero helper of its own package. Routing that direct leaf
        import through the namespace root would violate the layer-zero
        boundary that owns the declaration, so the cross-owner cutover never
        touches it.

        Returns:
            Whether both the consumer and the imported helper are layer-zero
            modules of the same namespace.

        """
        namespace = FlextInfraUtilitiesProjectDiscovery.package_name_for_dir(
            file_path.parent,
            project_root=root,
        )
        if not namespace or not private_module.startswith(f"{namespace}."):
            return False
        consumer = FlextInfraUtilitiesProjectDiscovery.module_name_for_file(
            file_path, project_root=root
        )
        role = FlextInfraUtilitiesImportLaw.import_module_role
        return (
            role(consumer, namespace=namespace) == "layer0"
            and role(private_module, namespace=namespace) == "layer0"
        )

    @classmethod
    def _finding_imports_layer_zero_helper(
        cls,
        root: Path,
        finding: p.Infra.ModOccurrence,
    ) -> bool:
        """Report whether one finding is a layer-zero helper direct import.

        Returns:
            Whether the finding's statement is an absolute import of a
            same-namespace layer-zero helper by a layer-zero module.

        """
        statement = cls._finding_statement(finding)
        if not isinstance(statement, ast.ImportFrom) or statement.level:
            return False
        return cls._finding_is_layer_zero_helper(
            root,
            (root / finding.file).resolve(),
            statement.module or "",
        )

    @classmethod
    def _finding_import_specs(
        cls,
        root: Path,
        live_findings: Sequence[p.Infra.ModOccurrence],
        facades: Mapping[
            str,
            tuple[tuple[ast.Module, str, str, str], ...],
        ],
        bindings: tuple[
            Mapping[str, set[str]],
            Mapping[str, set[str]],
            Mapping[str, tuple[str, ...]],
        ],
    ) -> tuple[
        Mapping[Path, list[t.Infra.PrivateImportSpec]],
        Mapping[Path, Mapping[str, tuple[str, str]]],
    ]:
        """Resolve every live finding into its per-file import specs.

        Returns:
            The resulting ``(specs, direct specs)`` mapping pair.

        Raises:
            ValueError: If ambiguous private star import in; or if no public facade
                exposes cross-owner private import.

        """
        export_bindings, declared_exports, _class_bases = bindings
        direct_specs: MutableMapping[Path, MutableMapping[str, tuple[str, str]]] = {}
        specs: MutableMapping[Path, list[t.Infra.PrivateImportSpec]] = {}
        for finding in live_findings:
            statement = cls._finding_statement(finding)
            if not isinstance(statement, ast.ImportFrom) or statement.level:
                continue
            private_module = statement.module or ""
            package = FlextInfraUtilitiesPrivateImportFacades.private_owner(
                private_module,
            )
            if package is None:
                continue
            file_path = (root / finding.file).resolve()
            if cls._finding_is_own_family_facade(root, file_path, private_module):
                continue
            file_specs = specs.setdefault(file_path, [])
            for imported in statement.names:
                if imported.name == "*":
                    msg = f"ambiguous private star import in {finding.file}"
                    raise ValueError(msg)
                qualified = f"{private_module}.{imported.name}"
                declared = (
                    FlextInfraUtilitiesPrivateImportFacades.declared_public_reference(
                        qualified,
                        export_bindings,
                        declared_exports,
                    )
                )
                if declared is not None:
                    direct_specs.setdefault(file_path, {})[qualified] = declared
                    continue
                target_reference = cls._import_target_reference(
                    package,
                    qualified,
                    imported,
                    facades,
                    bindings,
                )
                if target_reference is None:
                    msg = (
                        f"no public facade exposes cross-owner private import "
                        f"{qualified} in {file_path}"
                    )
                    raise ValueError(msg)
                file_specs.append((
                    private_module,
                    imported.name,
                    qualified,
                    package,
                    target_reference,
                ))
        return specs, direct_specs

    @classmethod
    def _private_import_references(
        cls,
        root: Path,
        sources: Mapping[Path, str],
        findings: Sequence[p.Infra.ModOccurrence],
        *,
        project: p.Infra.RopeProject,
    ) -> t.Infra.PrivateImportReferences:
        """Resolve every reported cross-owner private import to its public owner.

        Returns:
            The resulting ``t.Infra.PrivateImportReferences``.

        """
        live_findings = tuple(
            finding
            for finding in findings
            if cls._finding_is_live(root, sources, finding)
            and not cls._finding_imports_layer_zero_helper(root, finding)
        )
        cross_owner_statements = cls._cross_owner_statements(live_findings)
        facades, bindings = cls._resolved_facades(
            cross_owner_statements,
            sources,
            project=project,
        )
        specs, direct_specs = cls._finding_import_specs(
            root,
            live_findings,
            facades,
            bindings,
        )
        return specs, direct_specs, facades

    @classmethod
    def _finding_is_live(
        cls,
        root: Path,
        sources: Mapping[Path, str],
        finding: p.Infra.ModOccurrence,
    ) -> bool:
        """Reject a preflight import already moved by an earlier semantic phase.

        Returns:
            The resulting ``bool``.

        Raises:
            ValueError: If private import source missing from inventory.

        """
        statement = cls._finding_statement(finding)
        if not isinstance(statement, ast.ImportFrom):
            return False
        path = (root / finding.file).resolve()
        source = sources.get(path)
        if source is None:
            msg = f"private import source missing from inventory: {path}"
            raise ValueError(msg)
        expected = tuple((alias.name, alias.asname) for alias in statement.names)
        return any(
            isinstance(node, ast.ImportFrom)
            and node.module == statement.module
            and node.level == statement.level
            and tuple((alias.name, alias.asname) for alias in node.names) == expected
            for node in ast.walk(ast.parse(source))
        )

    @classmethod
    def _plan_private_imports(
        cls,
        root: Path,
        sources: Mapping[Path, str],
        findings: Sequence[p.Infra.ModOccurrence],
        *,
        project: p.Infra.RopeProject,
    ) -> p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Plan binding-aware public import rewrites.

        Returns:
            The resulting ``p.Result[tuple[p.Infra.SemanticMigrationEdit], ...],``.

        """
        planned_edits = r[tuple[p.Infra.SemanticMigrationEdit, ...]]
        specs, direct_specs, facades = cls._private_import_references(
            root,
            sources,
            findings,
            project=project,
        )
        missing = sorted(str(path) for path in specs if path not in sources)
        if missing:
            return planned_edits.fail(
                f"private import source missing from inventory: {', '.join(missing)}",
            )

        def rewrite(path: Path, source: str) -> t.Infra.TransformResult:
            return cls.rewrite_private_imports(
                path,
                source,
                file_specs=specs[path],
                direct_specs=direct_specs.get(path, {}),
                facades=facades,
            )

        return cls._semantic_edits(
            tuple(item for item in cls._editable_sources(sources) if item[0] in specs),
            rewrite,
        )

    @classmethod
    def rewrite_private_imports(
        cls,
        file_path: Path,
        source: str,
        *,
        file_specs: Sequence[t.Infra.PrivateImportSpec],
        direct_specs: Mapping[str, tuple[str, str]],
        facades: Mapping[str, tuple[tuple[ast.Module, str, str, str], ...]],
    ) -> t.Infra.TransformResult:
        """Rewrite one module's private imports and prove zero residue.

        Returns:
            The resulting ``t.Infra.TransformResult``.

        Raises:
            ValueError: If ambiguous facade alias; or if ambiguous public reference for.

        """
        tree = ast.parse(source, filename=str(file_path))
        removals: MutableMapping[str, set[str]] = {}
        obsolete_imports: MutableMapping[str, set[str]] = {}
        replacements: MutableMapping[str, str] = {}
        public_imports: MutableMapping[str, str] = {}
        for private_module, symbol, qualified, package, reference in file_specs:
            facade_alias = reference.split(".", 1)[0]
            if public_imports.setdefault(facade_alias, package) != package:
                msg = (
                    f"ambiguous facade alias {facade_alias}: "
                    f"{public_imports[facade_alias]}, {package}"
                )
                raise ValueError(msg)
            if replacements.setdefault(qualified, reference) != reference:
                msg = f"ambiguous public reference for {qualified}"
                raise ValueError(msg)
            removals.setdefault(private_module, set()).add(symbol)
        for facade_alias, package in public_imports.items():
            public_root_name = FlextInfraUtilitiesPrivateImportFacades.public_root_name(
                owners=facades.get(package, ()),
                facade_alias=facade_alias,
            )
            if public_root_name is None:
                continue
            for node in ast.walk(tree):
                if (
                    isinstance(node, ast.ImportFrom)
                    and node.module == package
                    and any(
                        imported.name == public_root_name
                        and imported.asname == facade_alias
                        for imported in node.names
                    )
                ):
                    obsolete_imports.setdefault(package, set()).add(public_root_name)
                    replacements[f"{package}.{public_root_name}"] = facade_alias
        plan = m.Infra.PrivateImportRewritePlan(
            removals={key: frozenset(value) for key, value in removals.items()},
            obsolete_imports={
                key: frozenset(value) for key, value in obsolete_imports.items()
            },
            replacements=replacements,
            public_imports=public_imports,
        )
        all_removals = {
            module: removals.get(module, set()) | obsolete_imports.get(module, set())
            for module in removals.keys() | obsolete_imports.keys()
        }
        for facade_alias, package in public_imports.items():
            FlextInfraUtilitiesPrivateImportFacades.require_unshadowed_alias(
                tree,
                package,
                facade_alias,
                file_path,
                all_removals,
            )
        rewritten = cls._rewrite_private_import_source(
            cls.relocate_declared_exports(source, direct_specs),
            plan,
            runtime_public_imports=cls._runtime_public_aliases(tree, plan),
        )
        for qualified in direct_specs:
            module, _, name = qualified.rpartition(".")
            all_removals.setdefault(module, set()).add(name)
        FlextInfraUtilitiesPrivateImportValidation.require_zero_private_import_residue(
            rewritten,
            file_path=file_path,
            plan=plan,
            removals=all_removals,
        )
        return rewritten, (
            *(
                f"rewired {private} to {module}.{name}"
                for private, (module, name) in sorted(direct_specs.items())
            ),
            *(
                f"rewired {private} to {public}"
                for private, public in sorted(replacements.items())
            ),
        )


__all__: list[str] = ["FlextInfraUtilitiesSemanticCutoverPrivateImports"]
