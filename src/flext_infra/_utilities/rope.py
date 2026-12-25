"""Canonical owner of the Rope utilities domain, composed from its parts.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING, overload

if TYPE_CHECKING:
    import ast
    from collections.abc import (
        Callable,
        Iterator,
        Mapping,
        MutableMapping,
        Sequence,
        Set as AbstractSet,
    )
    from contextlib import AbstractContextManager
    from pathlib import Path
    from typing import TypeGuard, TypeIs

    from flext_infra import p, t


class _FlextInfraUtilitiesRopeAnalysisAstHelpers:
    """Calls to ``FlextInfraUtilitiesRopeAnalysisAstHelpers``."""

    @staticmethod
    def assignment_target_names(node: p.AttributeProbe) -> Sequence[str]:
        """Return direct assignment target names represented by one AST node.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.assignment_target_names(node)

    @staticmethod
    def line_col_range(node: p.AttributeProbe) -> tuple[int, int, int, int] | None:
        """Return ``(lineno, col_offset, end_lineno, end_col_offset)`` for an AST node.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.line_col_range(node)

    @staticmethod
    def local_name(pyname: t.Infra.RopePyName, resource: t.Infra.RopeResource) -> bool:
        """Return whether one Rope name is defined in ``resource``.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.local_name(pyname, resource)

    @staticmethod
    def module_level_node(
        node: t.Infra.RopeAstNode,
        parent_map: Mapping[int, t.Infra.RopeAstNode],
    ) -> bool:
        """Return True when ``node`` is a direct child of the module body.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.module_level_node(node, parent_map)

    @staticmethod
    def name_of(node: p.AttributeProbe) -> str:
        """Return ``node.id`` (Name) or ``node.attr`` (Attribute) or ``""``.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.name_of(node)

    @staticmethod
    def node_span_offsets(
        source: str,
        node: p.AttributeProbe,
    ) -> tuple[int, int] | None:
        """Resolve one AST node's start and end character offsets in source.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.node_span_offsets(source, node)

    @staticmethod
    def parse_string_module(source: str) -> t.Infra.RopeSourceModule:
        """Parse ``source`` to a rope ``PyModule`` via a shared parsing project.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.parse_string_module(source)

    @staticmethod
    def resource_cache_key(
        rope_project: p.Infra.RopeProject,
        resource: p.Infra.RopeResource,
    ) -> tuple[str, str, str]:
        """Key export facts by authenticated source, not physical timestamps.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.resource_cache_key(rope_project, resource)

    @staticmethod
    def statement_target_names(statement: t.Infra.RopeAstNode) -> list[str]:
        """Extract target names from an Assign/AnnAssign/PEP-695 TypeAlias.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.statement_target_names(statement)

    @staticmethod
    def walk_ast_nodes(root: t.Infra.RopeAstNode) -> Sequence[t.Infra.RopeAstNode]:
        """Return every AST node reachable from ``root``, ``root`` included.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.walk_ast_nodes(root)


class _FlextInfraUtilitiesRopeAnalysisExports:
    """Calls to ``FlextInfraUtilitiesRopeAnalysisExports``."""

    @staticmethod
    def assignment_docstrings_source(
        source_module: p.Infra.RopeSourceModule,
    ) -> Sequence[str]:
        """Pair native direct assignment declarations with their following strings.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.assignment_docstrings_source(source_module)

    @staticmethod
    def main_guard_entry_names(
        module: t.Infra.RopeNativeParsedModule,
    ) -> frozenset[str]:
        """Return every name called inside an ``if __name__ == "__main__"`` guard.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.main_guard_entry_names(module)

    @staticmethod
    def module_export_names_source(
        source_module: p.Infra.RopeSourceModule,
        *,
        export_options: p.Infra.ExportOptions | None = None,
    ) -> Sequence[str]:
        """Return module-local exports from one parsed source snapshot.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.module_export_names_source(
            source_module, export_options=export_options
        )

    @staticmethod
    def public_export_names_source(
        source_module: p.Infra.RopePyModule,
    ) -> Sequence[str]:
        """Return the explicit public ABI through the bound native module's DSL.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.public_export_names_source(source_module)


class _FlextInfraUtilitiesRopeAnalysisImportState:
    """Calls to ``FlextInfraUtilitiesRopeAnalysisImportState``."""

    @staticmethod
    def declared_facade_owner(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeFile,
    ) -> tuple[str, str] | None:
        """Resolve declared or missing local aliases through actual inheritance.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.declared_facade_owner(rope_project, resource)

    @staticmethod
    def find_definition_offset(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeFile,
        symbol: str,
    ) -> int | None:
        """Return offset of symbol's definition via semantic analysis.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.find_definition_offset(rope_project, resource, symbol)

    @staticmethod
    def import_provider(
        module: p.Infra.RopeSourceModule, layout: p.Infra.RopeSourceImportLayout
    ) -> str:
        """Name the module or package that one ``from`` import reads.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.import_provider(module, layout)

    @staticmethod
    def inherited_facade_namespaces(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeResource,
        *,
        class_name: str,
    ) -> Sequence[str]:
        """Prove nested namespace inheritance by Rope scope and attribute identity.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.inherited_facade_namespaces(
            rope_project, resource, class_name=class_name
        )

    @staticmethod
    def module_semantic_state_from_pymodule(
        *,
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeFile,
        pymodule: t.Infra.RopePyModule,
    ) -> p.Infra.ModuleSemanticState:
        """Build semantic state from one resolved Rope module.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.module_semantic_state_from_pymodule(
            rope_project=rope_project, resource=resource, pymodule=pymodule
        )

    @staticmethod
    def package_name_for_module(
        module_name: str,
        resource: t.Infra.RopeResource,
    ) -> str:
        """Return the dotted package prefix for one Rope module.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.package_name_for_module(module_name, resource)

    @staticmethod
    def published_facade_owner(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeFile,
    ) -> tuple[str, str] | None:
        """Return only an existing class alias suitable for publication.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.published_facade_owner(rope_project, resource)

    @staticmethod
    def resolve_class_bases(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeFile,
        class_name: str,
    ) -> Sequence[str]:
        """Return base class names for a given class in a module.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.resolve_class_bases(rope_project, resource, class_name)

    @staticmethod
    def resolve_class_info(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeFile,
    ) -> Sequence[p.Infra.ClassInfo]:
        """Return ClassInfo (name, line, bases) for all classes in a module.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.resolve_class_info(rope_project, resource)

    @staticmethod
    def resolve_class_methods(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeResource,
        class_name: str,
        *,
        include_private: bool = False,
    ) -> Mapping[str, str]:
        """Return the native callable role for each selected class method.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.resolve_class_methods(
            rope_project, resource, class_name, include_private=include_private
        )

    @staticmethod
    def resolve_declared_module_imports(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeResource,
    ) -> Mapping[str, str]:
        """Return {local_name: declared import path} without resolving re-exports.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.resolve_declared_module_imports(rope_project, resource)

    @staticmethod
    def resolve_import_module(
        *,
        current_package: str,
        module_name: str,
        level: int,
    ) -> str:
        """Resolve one declared import to an absolute module name.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.resolve_import_module(
            current_package=current_package, module_name=module_name, level=level
        )

    @staticmethod
    def resolve_module_classes(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeFile,
    ) -> Sequence[str]:
        """Return names of all classes defined in a module.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.resolve_module_classes(rope_project, resource)

    @staticmethod
    def resolve_module_semantic_state(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeFile,
    ) -> p.Infra.ModuleSemanticState:
        """Return local classes plus declared and semantic imports in one pass.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.resolve_module_semantic_state(rope_project, resource)

    @staticmethod
    def resolve_semantic_module_imports(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeFile,
    ) -> Mapping[str, str]:
        """Return {local_name: fully_qualified_name} for all imports in a module.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.resolve_semantic_module_imports(rope_project, resource)

    @staticmethod
    def superclass_name(superclass: p.AttributeProbe) -> str:
        """Return a class name from Rope classes or inferred class instances.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.superclass_name(superclass)


class _FlextInfraUtilitiesRopeAnalysisIntrospection:
    """Calls to ``FlextInfraUtilitiesRopeAnalysisIntrospection``."""

    @staticmethod
    def resolve_module_symbols(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeResource,
    ) -> Sequence[p.Infra.SymbolInfo]:
        """Return top-level symbols defined in one module through Rope metadata.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.resolve_module_symbols(rope_project, resource)


class _FlextInfraUtilitiesRopeAnalysisSourceScan:
    """Calls to ``FlextInfraUtilitiesRopeAnalysisSourceScan``."""

    @staticmethod
    def export_declaration_body(
        module: t.Infra.AstModule,
    ) -> Sequence[t.Infra.AstStatement]:
        """Read metadata from the module or its single class-owned root.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.export_declaration_body(module)

    @staticmethod
    def export_target_modules_source(
        source: str,
        package_name: str,
        exports: Sequence[str],
    ) -> MutableMapping[str, str]:
        """Map exports → defining module via rope's parsed-source import table.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.export_target_modules_source(source, package_name, exports)

    @staticmethod
    def imported_symbol_binding_source(
        source: str,
        *,
        current_module: str,
        symbol_name: str,
        package_module: bool,
    ) -> tuple[str, str]:
        """Return ``(module, original_name)`` for one imported symbol binding.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.imported_symbol_binding_source(
            source,
            current_module=current_module,
            symbol_name=symbol_name,
            package_module=package_module,
        )

    @staticmethod
    def lazy_export_names_source(source: str) -> Sequence[str]:
        """Return the export names an initializer's ``_LAZY_IMPORTS`` literal declares.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.lazy_export_names_source(source)

    @staticmethod
    def lazy_import_mapping_source(
        source: str,
    ) -> tuple[tuple[tuple[str, Sequence[str]], ...], Sequence[str]]:
        """Read elected installer targets, including immutable inline mappings.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.lazy_import_mapping_source(source)

    @staticmethod
    def lazy_public_exports_source(source: str) -> tuple[Sequence[str], str]:
        """Return lazy-loader public exports or the local symbol holding them.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.lazy_public_exports_source(source)

    @staticmethod
    def literal_string_region(
        module: p.Infra.RopeSourceModule, region: tuple[int, int]
    ) -> str | None:
        """Decode a lexer-owned string only after native constant-shape proof.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.literal_string_region(module, region)

    @staticmethod
    def literal_string_sequence(node: t.Infra.RopeAstNode | None) -> Sequence[str]:
        """Return string entries from a parsed literal sequence node.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.literal_string_sequence(node)

    @staticmethod
    def mapping_entries_refs(
        node: t.Infra.RopeAstNode | None,
    ) -> tuple[tuple[tuple[str, Sequence[str]], ...], Sequence[str]]:
        """Return literal mapping entries plus variable references.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.mapping_entries_refs(node)

    @staticmethod
    def module_assignment_strings_source(
        source_module: p.Infra.RopePyModule, name: str
    ) -> Sequence[str]:
        """Read the effective declared strings from the native binding index.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.module_assignment_strings_source(source_module, name)

    @staticmethod
    def module_class_base_names(
        module: t.Infra.AstModule,
    ) -> tuple[tuple[str, tuple[str, ...], int], ...]:
        """Read class names, declared bases and lines from the module tree.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.module_class_base_names(module)

    @staticmethod
    def module_mapping_assignment_source(
        source: str,
        name: str,
    ) -> tuple[tuple[tuple[str, Sequence[str]], ...], Sequence[str]]:
        """Collect mapping entries and referenced names from an assignment.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.module_mapping_assignment_source(source, name)

    @staticmethod
    def statement_declaration_names(
        module: p.Infra.RopeSourceModule,
        region: tuple[int, int],
        *,
        include_augmented: bool = False,
        unpack_targets: bool = True,
    ) -> tuple[str, ...]:
        """Read native assignment/lazy-alias target names, including unpacking.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.statement_declaration_names(
            module,
            region,
            include_augmented=include_augmented,
            unpack_targets=unpack_targets,
        )


class _FlextInfraUtilitiesRopeAnalysisWorkspace:
    """Calls to ``FlextInfraUtilitiesRopeAnalysisWorkspace``."""

    @staticmethod
    def index_rope_workspace(
        snapshot: p.Infra.WorkspaceSnapshot,
        repository_root: Path,
        *,
        project: p.Infra.RopeProject | None = None,
        project_roots: Sequence[Path] | None = None,
        refresh: tuple[p.Infra.RopeWorkspaceIndex, Sequence[Path]] | None = None,
    ) -> p.Infra.RopeWorkspaceIndex:
        """Build a Rope workspace index as a view over the run snapshot's listing.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis

        part = FlextInfraUtilitiesRopeAnalysis
        return part.index_rope_workspace(
            snapshot,
            repository_root,
            project=project,
            project_roots=project_roots,
            refresh=refresh,
        )


class _FlextInfraUtilitiesRopeAst:
    """Calls to ``FlextInfraUtilitiesRopeAst``."""

    @staticmethod
    def ast_node(obj: p.AttributeProbe) -> TypeGuard[ast.AST]:
        """Narrow a rope-provided object to a native ``ast.AST`` node.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAst

        part = FlextInfraUtilitiesRopeAst
        return part.ast_node(obj)

    @staticmethod
    def ast_parent_map(
        root: p.AttributeProbe,
    ) -> MutableMapping[int, ast.AST]:
        """Return a child-id -> parent map for the full AST reachable from ``root``.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAst

        part = FlextInfraUtilitiesRopeAst
        return part.ast_parent_map(root)

    @staticmethod
    def ast_type_alias_reads(tree: ast.Module) -> frozenset[str]:
        """Name what the ``type`` statements of a module read when evaluated.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAst

        part = FlextInfraUtilitiesRopeAst
        return part.ast_type_alias_reads(tree)

    @staticmethod
    def ensure_ast_node(obj: p.AttributeProbe) -> ast.AST:
        """Ensure an object is an AST node, narrowing the type.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAst

        part = FlextInfraUtilitiesRopeAst
        return part.ensure_ast_node(obj)

    @staticmethod
    def name_offsets(source: str, name: str) -> tuple[int, ...]:
        """Return every complete NAME-token offset of ``name`` in ``source``.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAst

        part = FlextInfraUtilitiesRopeAst
        return part.name_offsets(source, name)

    @staticmethod
    def node_kind(node: p.AttributeProbe) -> str:
        """Return an AST node's class name (e.g. ``"AnnAssign"``) without importing ast.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAst

        part = FlextInfraUtilitiesRopeAst
        return part.node_kind(node)


class _FlextInfraUtilitiesRopeAstBindings:
    """Calls to ``FlextInfraUtilitiesRopeAstBindings``."""

    @staticmethod
    def bound_identifiers(node: ast.AST) -> tuple[str, ...]:
        """Include match, exception, import, type-parameter and scope targets.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAstBindings

        part = FlextInfraUtilitiesRopeAstBindings
        return part.bound_identifiers(node)


class _FlextInfraUtilitiesRopeClassMove:
    """Calls to ``FlextInfraUtilitiesRopeClassMove``."""

    @staticmethod
    def family_declaration_target_file(
        *,
        project_root: Path,
        source_file: Path,
        family: str,
    ) -> Path:
        """Derive the family module that carries the declaring module's domain.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeClassMove

        part = FlextInfraUtilitiesRopeClassMove
        return part.family_declaration_target_file(
            project_root=project_root, source_file=source_file, family=family
        )

    @staticmethod
    def move_class(request: p.Infra.ClassMoveRequest) -> Path:
        """Move one top-level class or return its validated preview target.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeClassMove

        part = FlextInfraUtilitiesRopeClassMove
        return part.move_class(request)

    @staticmethod
    def plan_class_move(
        request: p.Infra.ClassMoveRequest,
        *,
        sources: Mapping[Path, str],
    ) -> tuple[p.Infra.SemanticMigrationEdit, ...]:
        """Preview one identity-preserving move inside a closed source inventory.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeClassMove

        part = FlextInfraUtilitiesRopeClassMove
        return part.plan_class_move(request, sources=sources)

    @staticmethod
    def plan_module_move(
        rope_project: p.Infra.RopeProject,
        source_file: Path,
        destination_directory: Path | None = None,
        *,
        inputs: tuple[Mapping[Path, str], tuple[p.Cli.AtomicFileState, ...]]
        | tuple[
            Mapping[Path, str],
            tuple[p.Cli.AtomicFileState, ...],
            tuple[p.Infra.CodegenFilePlan, ...],
        ],
        destination_file: Path | None = None,
    ) -> p.Result[tuple[p.Infra.CodegenFilePlan, ...]]:
        """Plan a module relocation without creating its destination.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeClassMove

        part = FlextInfraUtilitiesRopeClassMove
        return part.plan_module_move(
            rope_project,
            source_file,
            destination_directory,
            inputs=inputs,
            destination_file=destination_file,
        )


class _FlextInfraUtilitiesRopeCore:
    """Calls to ``FlextInfraUtilitiesRopeCore``."""

    @staticmethod
    def binding_projects(
        producer: p.Infra.RopeProject,
        projects: Sequence[p.Infra.RopeProject],
        declaration: Path,
    ) -> tuple[p.Infra.RopeProject, ...]:
        """Elect the repository projects that can bind one native declaration.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeCore

        part = FlextInfraUtilitiesRopeCore
        return part.binding_projects(producer, projects, declaration)

    @staticmethod
    def import_project_roots(
        source_root: Path,
        *,
        include_consumers: bool = False,
    ) -> tuple[Path, ...]:
        """Resolve the declared source graph containing one import consumer.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeCore

        part = FlextInfraUtilitiesRopeCore
        return part.import_project_roots(
            source_root, include_consumers=include_consumers
        )

    @staticmethod
    def init_rope_project(repository_root: Path) -> t.Infra.RopeProject:
        """Create a project-scoped Rope session with no disk artifacts.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeCore

        part = FlextInfraUtilitiesRopeCore
        return part.init_rope_project(repository_root)

    @staticmethod
    def open_import_project(
        source_root: Path,
    ) -> AbstractContextManager[t.Infra.RopeProject]:
        """Open the native project of the repository that owns ``source_root``.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeCore

        part = FlextInfraUtilitiesRopeCore
        return part.open_import_project(source_root)

    @staticmethod
    def open_project(
        repository_root: Path,
        *,
        project_roots: Sequence[Path] | None = None,
        consumer_root: Path | None = None,
        fscommands: p.Infra.RopeProjectFiles | None = None,
    ) -> AbstractContextManager[t.Infra.RopeProject]:
        """Open one Rope project and always close it through the core boundary.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeCore

        part = FlextInfraUtilitiesRopeCore
        return part.open_project(
            repository_root,
            project_roots=project_roots,
            consumer_root=consumer_root,
            fscommands=fscommands,
        )

    @staticmethod
    def validate_consumer_roots(roots: tuple[Path, ...]) -> p.Result[bool]:
        """Require existing absolute checkouts before resolving production reads.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeCore

        part = FlextInfraUtilitiesRopeCore
        return part.validate_consumer_roots(roots)

    @staticmethod
    def workspace_overlay_project(
        root: Path,
        project_roots: tuple[Path, ...],
        *,
        declared_files: tuple[p.Infra.CodegenFilePlan, ...] = (),
        additional_source_folders: tuple[str, ...] = (),
    ) -> AbstractContextManager[p.Infra.RopeProject]:
        """Open the native source engine project that reads planned sources first.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeCore

        part = FlextInfraUtilitiesRopeCore
        return part.workspace_overlay_project(
            root,
            project_roots,
            declared_files=declared_files,
            additional_source_folders=additional_source_folders,
        )


class _FlextInfraUtilitiesRopeCorePyModule:
    """Calls to ``FlextInfraUtilitiesRopeCorePyModule``."""

    @staticmethod
    def find_identifier_offset_in_lines(
        lines: Sequence[str],
        *,
        line: int,
        symbol: str,
        pyname: t.Infra.RopePyName | None = None,
    ) -> int | None:
        """Return the absolute offset of one exact identifier token on a line.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeCorePyModule

        part = FlextInfraUtilitiesRopeCorePyModule
        return part.find_identifier_offset_in_lines(
            lines, line=line, symbol=symbol, pyname=pyname
        )

    @staticmethod
    def package_initializer(
        rope_project: t.Infra.RopeProject,
        package: str,
    ) -> t.Infra.RopeSourceModule | None:
        """Elect a package's source initializer without executing it.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeCorePyModule

        part = FlextInfraUtilitiesRopeCorePyModule
        return part.package_initializer(rope_project, package)

    @staticmethod
    def resolvable_module_resource(resource: t.Infra.RopeResource) -> bool:
        """Whether the resource can own a Python module for rope's resolver.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeCorePyModule

        part = FlextInfraUtilitiesRopeCorePyModule
        return part.resolvable_module_resource(resource)

    @staticmethod
    def resolve_module_imports(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeResource,
    ) -> t.Infra.RopeModuleImports:
        """Resolve the module import table, raising when rope cannot build it.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeCorePyModule

        part = FlextInfraUtilitiesRopeCorePyModule
        return part.resolve_module_imports(rope_project, resource)

    @staticmethod
    @overload
    def resolve_pymodule(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeFile,
    ) -> t.Infra.RopeSourceModule: ...

    @staticmethod
    @overload
    def resolve_pymodule(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeResource,
    ) -> t.Infra.RopeParsedModule: ...

    @staticmethod
    def resolve_pymodule(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeResource,
    ) -> t.Infra.RopeParsedModule:
        """Resolve modules and packages with Python's namespace precedence.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeCorePyModule

        part = FlextInfraUtilitiesRopeCorePyModule
        return part.resolve_pymodule(rope_project, resource)


class _FlextInfraUtilitiesRopeCoreResources:
    """Calls to ``FlextInfraUtilitiesRopeCoreResources``."""

    @staticmethod
    def fetch_python_resource(
        rope_project: t.Infra.RopeProject,
        file_path: Path,
        *,
        skip_protected: bool = False,
        skip_settings: bool = False,
        skip_init_py: bool = False,
    ) -> t.Infra.RopeFile | None:
        """Resolve a Python source as a Rope resource, or None when skipped.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeCoreResources

        part = FlextInfraUtilitiesRopeCoreResources
        return part.fetch_python_resource(
            rope_project,
            file_path,
            skip_protected=skip_protected,
            skip_settings=skip_settings,
            skip_init_py=skip_init_py,
        )

    @staticmethod
    def python_resources(
        rope_project: t.Infra.RopeProject,
    ) -> Sequence[t.Infra.RopeFile]:
        """Return native Python resources from their project's source election.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeCoreResources

        part = FlextInfraUtilitiesRopeCoreResources
        return part.python_resources(rope_project)

    @staticmethod
    def resolve_resource_from_path(
        rope_project: t.Infra.RopeProject,
        file_path: Path,
    ) -> t.Infra.RopeFile | None:
        """Return rope File for a filesystem Path, or None if outside project.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeCoreResources

        part = FlextInfraUtilitiesRopeCoreResources
        return part.resolve_resource_from_path(rope_project, file_path)

    @staticmethod
    def resource_file_path(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeResource,
    ) -> Path | None:
        """Resolve one Rope resource back to an absolute filesystem path.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeCoreResources

        part = FlextInfraUtilitiesRopeCoreResources
        return part.resource_file_path(rope_project, resource)


class _FlextInfraUtilitiesRopeHelpers:
    """Calls to ``FlextInfraUtilitiesRopeHelpers``."""

    @staticmethod
    def extract_definition(
        source: str,
        name: str,
        *,
        kind: str = "function",
    ) -> str | None:
        """Return the top-level def/class block named ``name``, decorators included.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeHelpers

        part = FlextInfraUtilitiesRopeHelpers
        return part.extract_definition(source, name, kind=kind)

    @staticmethod
    def statement_line_span(statement: ast.stmt) -> tuple[int, int]:
        """Return the 1-based inclusive line span of one statement, decorators included.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeHelpers

        part = FlextInfraUtilitiesRopeHelpers
        return part.statement_line_span(statement)

    @staticmethod
    def top_level_definition_span(
        source: str,
        name: str,
        *,
        kind: str,
    ) -> tuple[int, int] | None:
        """Return the line span of the top-level ``kind`` definition named ``name``.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeHelpers

        part = FlextInfraUtilitiesRopeHelpers
        return part.top_level_definition_span(source, name, kind=kind)


class _FlextInfraUtilitiesRopeImports:
    """Calls to ``FlextInfraUtilitiesRopeImports``."""

    @staticmethod
    def add_import(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeFile,
        from_module: str,
        names: Sequence[str],
        *,
        apply: bool = True,
    ) -> str | None:
        """Add ``from <module> import <names>`` using rope's ImportOrganizer.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeImports

        part = FlextInfraUtilitiesRopeImports
        return part.add_import(rope_project, resource, from_module, names, apply=apply)

    @staticmethod
    def align_module_imports(
        *,
        rope_project: t.Infra.RopeProject,
        repository_root: Path,
        index: p.Infra.RopeWorkspaceIndex,
    ) -> p.Result[tuple[p.Infra.CodegenFilePlan, ...]]:
        """Plan absolute-form rewrites for every relative from-import.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeImports

        part = FlextInfraUtilitiesRopeImports
        return part.align_module_imports(
            rope_project=rope_project, repository_root=repository_root, index=index
        )

    @staticmethod
    def called_part(function: p.Infra.RopeSourceFunction, package: str) -> str | None:
        """Name the part of a private domain that a generated operation calls.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeImports

        part = FlextInfraUtilitiesRopeImports
        return part.called_part(function, package)

    @staticmethod
    def find_occurrences(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeResource,
        offset: int,
        *,
        resources: Sequence[t.Infra.RopeResource] | None = None,
        options: p.Infra.RopeOccurrenceOptions | None = None,
    ) -> Sequence[t.Infra.RopeLocation]:
        """Find all occurrences of the symbol at offset across the project.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeImports

        part = FlextInfraUtilitiesRopeImports
        return part.find_occurrences(
            rope_project, resource, offset, resources=resources, options=options
        )

    @staticmethod
    def import_statement_module_name(
        import_statement: t.Infra.RopeImportStatement,
    ) -> str | None:
        """Return the declared module name, preserving relative import depth.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeImports

        part = FlextInfraUtilitiesRopeImports
        return part.import_statement_module_name(import_statement)

    @staticmethod
    def import_statement_names_and_aliases(
        import_statement: t.Infra.RopeImportStatement,
    ) -> Sequence[tuple[str, str | None]]:
        """Return validated imported-name pairs from one Rope import statement.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeImports

        part = FlextInfraUtilitiesRopeImports
        return part.import_statement_names_and_aliases(import_statement)

    @staticmethod
    def import_statements(
        module_imports: t.Infra.RopeModuleImports,
    ) -> Sequence[t.Infra.RopeImportStatement]:
        """Return validated Rope import statements from one module import collection.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeImports

        part = FlextInfraUtilitiesRopeImports
        return part.import_statements(module_imports)

    @staticmethod
    def imported_module_paths(
        module_imports: t.Infra.RopeModuleImports,
        *,
        current_package: str = "",
    ) -> Sequence[str]:
        """Return runtime import targets represented by a Rope module import set.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeImports

        part = FlextInfraUtilitiesRopeImports
        return part.imported_module_paths(
            module_imports, current_package=current_package
        )

    @staticmethod
    def indexed_search_resources(
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        *,
        resource: t.Infra.RopeResource,
        name: str,
        definition_path: Path,
        dependent_import_targets: Sequence[str] = (),
    ) -> tuple[t.Infra.RopeResource, ...]:
        """Build the reachability resource set for semantic occurrence searches.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeImports

        part = FlextInfraUtilitiesRopeImports
        return part.indexed_search_resources(
            rope_workspace,
            resource=resource,
            name=name,
            definition_path=definition_path,
            dependent_import_targets=dependent_import_targets,
        )

    @staticmethod
    def indexed_surface_search_resources(
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        *,
        resource: t.Infra.RopeResource,
        name: str,
        definition_path: Path,
    ) -> tuple[t.Infra.RopeResource, ...]:
        """Build the report-only resource set that spans package reexports.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeImports

        part = FlextInfraUtilitiesRopeImports
        return part.indexed_surface_search_resources(
            rope_workspace,
            resource=resource,
            name=name,
            definition_path=definition_path,
        )

    @staticmethod
    def location_file_path(location: t.Infra.RopeLocation) -> Path | None:
        """Resolve one Rope occurrence back to an absolute file path.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeImports

        part = FlextInfraUtilitiesRopeImports
        return part.location_file_path(location)

    @staticmethod
    def normalize_imports(
        rope_project: t.Infra.RopeProject,
        *,
        file_paths: Sequence[Path],
        preserve_canonical_aliases: bool = False,
    ) -> p.Result[bool]:
        """Normalize imports with Ruff and preserve semantic facade references.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeImports

        part = FlextInfraUtilitiesRopeImports
        return part.normalize_imports(
            rope_project,
            file_paths=file_paths,
            preserve_canonical_aliases=preserve_canonical_aliases,
        )

    @staticmethod
    def organize_imports(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeFile,
        *,
        apply: bool,
    ) -> p.Result[bool]:
        """Organize imports for one rope resource using rope's import tools.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeImports

        part = FlextInfraUtilitiesRopeImports
        return part.organize_imports(rope_project, resource, apply=apply)

    @staticmethod
    def package_root_import_owner(project_root: Path, source_module: str) -> str | None:
        """Resolve an own-package target; foreign-package findings stay residue.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeImports

        part = FlextInfraUtilitiesRopeImports
        return part.package_root_import_owner(project_root, source_module)

    @staticmethod
    def passed_arguments(function: p.Infra.RopeSourceFunction) -> str:
        """Pass every parameter on under its own kind, without the class receiver.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeImports

        part = FlextInfraUtilitiesRopeImports
        return part.passed_arguments(function)

    @staticmethod
    def plan_from_import_aliases(
        rope_project: p.Infra.RopeProject,
        resource: p.Infra.RopeFile,
        *,
        source_module: str,
        target_module: str,
        aliases: Sequence[str],
    ) -> p.Result[str]:
        """Prepare indexed imports in their original lexical boundaries.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeImports

        part = FlextInfraUtilitiesRopeImports
        return part.plan_from_import_aliases(
            rope_project,
            resource,
            source_module=source_module,
            target_module=target_module,
            aliases=aliases,
        )

    @staticmethod
    def plan_package_root_import(
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        file_path: Path,
        *,
        source_module: str,
        aliases: Sequence[str],
    ) -> p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Plan an own-package import without publishing or rebinding foreign names.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeImports

        part = FlextInfraUtilitiesRopeImports
        return part.plan_package_root_import(
            rope_workspace, file_path, source_module=source_module, aliases=aliases
        )

    @staticmethod
    def remove_import_names(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeFile,
        from_module: str,
        names: Sequence[str],
        *,
        apply: bool = True,
    ) -> str | None:
        """Remove specific names from ``from <module> import ...``.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeImports

        part = FlextInfraUtilitiesRopeImports
        return part.remove_import_names(
            rope_project, resource, from_module, names, apply=apply
        )

    @staticmethod
    def source_import_statements(
        project: p.Infra.RopeProject,
        source: str,
        *,
        resource: p.Infra.RopeResource | None = None,
    ) -> tuple[p.Infra.RopeImportStatement, ...]:
        """Collect declared imports from Rope's parsed tree in source order.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeImports

        part = FlextInfraUtilitiesRopeImports
        return part.source_import_statements(project, source, resource=resource)

    @staticmethod
    def source_import_targets(
        project: p.Infra.RopeProject,
        source: str,
        *,
        resource: p.Infra.RopeResource | None = None,
    ) -> tuple[tuple[str | None, Sequence[str]], ...]:
        """Collect each declared import's module and imported names in order.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeImports

        part = FlextInfraUtilitiesRopeImports
        return part.source_import_targets(project, source, resource=resource)


class _FlextInfraUtilitiesRopeInline:
    """Calls to ``FlextInfraUtilitiesRopeInline``."""

    @staticmethod
    def inline_function(
        project: p.Infra.RopeProject,
        resource: p.Infra.RopeResource,
        offset: int,
    ) -> p.Result[Mapping[Path, str]]:
        """Inline one function declaration and every call, natively.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeInline

        part = FlextInfraUtilitiesRopeInline
        return part.inline_function(project, resource, offset)


class _FlextInfraUtilitiesRopeInventory:
    """Calls to ``FlextInfraUtilitiesRopeInventory``."""

    @staticmethod
    def constant_bindings(
        pymodule: t.Infra.RopePyModule,
    ) -> frozenset[tuple[int, str]]:
        """Recognize immutable declarations by typing identity, independent of case.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeInventory

        part = FlextInfraUtilitiesRopeInventory
        return part.constant_bindings(pymodule)

    @staticmethod
    def objects(
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        file_path: Path,
        *,
        include_local_scopes: bool,
        include_references: bool = True,
        reference_kinds: frozenset[str] | None = None,
    ) -> tuple[p.Infra.Object, ...]:
        """Return all same-file defined objects for one workspace module.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeInventory

        part = FlextInfraUtilitiesRopeInventory
        return part.objects(
            rope_workspace,
            file_path,
            include_local_scopes=include_local_scopes,
            include_references=include_references,
            reference_kinds=reference_kinds,
        )


class _FlextInfraUtilitiesRopeMissingImports:
    """Calls to ``FlextInfraUtilitiesRopeMissingImports``."""

    @staticmethod
    def execute(
        request: p.Infra.RefactorNamespaceEnforceInput,
    ) -> p.Result[t.Cli.ResultValue]:
        """Run the repair through the standard refactor request surface.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeMissingImports

        part = FlextInfraUtilitiesRopeMissingImports
        return part.execute(request)

    @staticmethod
    def repair(repository_root: Path, *, apply: bool = False) -> list[dict[str, str]]:
        """Repair F821 findings in one repository.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeMissingImports

        part = FlextInfraUtilitiesRopeMissingImports
        return part.repair(repository_root, apply=apply)


class _FlextInfraUtilitiesRopeModulePatch:
    """Calls to ``FlextInfraUtilitiesRopeModulePatch``."""

    @staticmethod
    def bind_published_names(
        module: p.Infra.RopeSourceModule,
        source: str,
        *,
        route: Callable[[str, str], tuple[str, str] | None],
    ) -> tuple[str, tuple[tuple[int, str], ...]]:
        """Bind every published name through the lazy package that publishes it.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeModulePatch

        part = FlextInfraUtilitiesRopeModulePatch
        return part.bind_published_names(module, source, route=route)

    @staticmethod
    def candidate_module(
        module: p.Infra.RopeSourceModule, source: str
    ) -> AbstractContextManager[p.Infra.RopeSourceModule]:
        """Retain the complete candidate while binding one changed module.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeModulePatch

        part = FlextInfraUtilitiesRopeModulePatch
        return part.candidate_module(module, source)

    @staticmethod
    def ensure_from_import(
        source_module: p.Infra.RopeSourceModule, *, module: str, name: str
    ) -> str:
        """Delegate insertion and binding reuse to the native import manager.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeModulePatch

        part = FlextInfraUtilitiesRopeModulePatch
        return part.ensure_from_import(source_module, module=module, name=name)

    @staticmethod
    def facade_letter_names_at(
        project: p.Infra.RopeProject, path: Path
    ) -> frozenset[str]:
        """Read published class aliases through their native bindings.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeModulePatch

        part = FlextInfraUtilitiesRopeModulePatch
        return part.facade_letter_names_at(project, path)

    @staticmethod
    def prune_released_imports(
        original: p.Infra.RopeSourceModule,
        updated: str,
        *,
        retired: AbstractSet[str] = frozenset(),
    ) -> str:
        """Remove only the imports whose last reference an edit removed.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeModulePatch

        part = FlextInfraUtilitiesRopeModulePatch
        return part.prune_released_imports(original, updated, retired=retired)

    @staticmethod
    def remove_runtime_alias_export(
        module: p.Infra.RopeSourceModule, *, alias: str
    ) -> str:
        """Remove one explicit alias through native export metadata.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeModulePatch

        part = FlextInfraUtilitiesRopeModulePatch
        return part.remove_runtime_alias_export(module, alias=alias)

    @staticmethod
    def rewrite_all_declaration(
        module: p.Infra.RopeSourceModule, *, names: list[str]
    ) -> str:
        """Replace a unique literal export declaration by native source region.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeModulePatch

        part = FlextInfraUtilitiesRopeModulePatch
        return part.rewrite_all_declaration(module, names=names)

    @staticmethod
    def runtime_alias_bindings(
        module: p.Infra.RopeSourceModule, *, alias: str
    ) -> tuple[p.Infra.RopeSourceAssignmentLayout, ...]:
        """Return direct assignments without inferring unrelated values."""
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeModulePatch

        part = FlextInfraUtilitiesRopeModulePatch
        return part.runtime_alias_bindings(module, alias=alias)

    @staticmethod
    def statement_removal(
        module: p.Infra.RopeSourceModule, statement: ast.stmt, *, text: str = ""
    ) -> p.Infra.SourceRewrite:
        """Replace whole lines of one statement with its decorators and comments.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeModulePatch

        part = FlextInfraUtilitiesRopeModulePatch
        return part.statement_removal(module, statement, text=text)

    @staticmethod
    def strip_type_checking_scaffold(module: p.Infra.RopeSourceModule) -> p.Result[str]:
        """Retire empty typing guards through native semantic restructuring.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeModulePatch

        part = FlextInfraUtilitiesRopeModulePatch
        return part.strip_type_checking_scaffold(module)

    @staticmethod
    def unalias_own_package_imports(
        module: p.Infra.RopeSourceModule,
        *,
        package: str,
        source: str | None = None,
    ) -> p.Result[str]:
        """Plan imported bindings with expected refusals on the result boundary.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeModulePatch

        part = FlextInfraUtilitiesRopeModulePatch
        return part.unalias_own_package_imports(module, package=package, source=source)


class _FlextInfraUtilitiesRopeMovePublication:
    """Calls to ``FlextInfraUtilitiesRopeMovePublication``."""

    @staticmethod
    def class_rename_publication_edits(
        module: p.Infra.RopeSourceModule,
        *,
        identity: str,
        replacement: str,
        projects: Sequence[p.Infra.RopeProject],
    ) -> p.Result[tuple[p.Infra.SourceRewrite, ...]]:
        """Plan one owner-proven lazy publication without changing live source.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeMovePublication

        part = FlextInfraUtilitiesRopeMovePublication
        return part.class_rename_publication_edits(
            module, identity=identity, replacement=replacement, projects=projects
        )

    @staticmethod
    def module_move_literal_edits(
        module: p.Infra.RopeSourceModule,
        *,
        package: str,
        moves: Mapping[str, str],
        exports: Mapping[str, AbstractSet[str]] | None = None,
    ) -> p.Result[tuple[p.Infra.SourceRewrite, ...]]:
        """Plan the installer literals that name a relocated module.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeMovePublication

        part = FlextInfraUtilitiesRopeMovePublication
        return part.module_move_literal_edits(
            module, package=package, moves=moves, exports=exports
        )

    @staticmethod
    def rewrite_module_move_publications(
        module: p.Infra.RopeSourceModule,
        *,
        package: str,
        moves: Mapping[str, str],
        exports: Mapping[str, AbstractSet[str]] | None = None,
    ) -> p.Result[str]:
        """Retarget proven installer literals without rebuilding their module.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeMovePublication

        part = FlextInfraUtilitiesRopeMovePublication
        return part.rewrite_module_move_publications(
            module, package=package, moves=moves, exports=exports
        )


class _FlextInfraUtilitiesRopePydantic:
    """Calls to ``FlextInfraUtilitiesRopePydantic``."""

    @staticmethod
    def class_facts(
        workspace: p.Infra.RopeWorkspaceDsl,
        path: Path,
    ) -> t.Infra.PydanticClassFacts:
        """Read every class's declared base and line through the native scan.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopePydantic

        part = FlextInfraUtilitiesRopePydantic
        return part.class_facts(workspace, path)

    @staticmethod
    def field_facts(
        workspace: p.Infra.RopeWorkspaceDsl,
        path: Path,
    ) -> Iterator[t.Infra.PydanticFieldFact]:
        """Serve every annotated class field as a native fact.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopePydantic

        part = FlextInfraUtilitiesRopePydantic
        return part.field_facts(workspace, path)

    @staticmethod
    def literals(
        workspace: p.Infra.RopeWorkspaceDsl,
        path: Path,
    ) -> Iterator[t.Infra.PydanticLiteralFact]:
        """Serve every ``Literal`` annotation of one module as native facts.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopePydantic

        part = FlextInfraUtilitiesRopePydantic
        return part.literals(workspace, path)

    @staticmethod
    def member_map(node: t.Infra.RopeAstNode) -> Mapping[str, str]:
        """Flatten one module's declared members to name -> annotation text.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopePydantic

        part = FlextInfraUtilitiesRopePydantic
        return part.member_map(node)

    @staticmethod
    def model_rebuild_calls(
        workspace: p.Infra.RopeWorkspaceDsl,
        path: Path,
    ) -> Iterator[t.Infra.PydanticRebuildFact]:
        """Serve every ``model_rebuild`` call of one module as native facts.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopePydantic

        part = FlextInfraUtilitiesRopePydantic
        return part.model_rebuild_calls(workspace, path)

    @staticmethod
    def module_from_text(source: str, filename: str) -> t.Infra.RopeAstNode:
        """Parse one in-memory module text inside the Rope family owner.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopePydantic

        part = FlextInfraUtilitiesRopePydantic
        return part.module_from_text(source, filename)

    @staticmethod
    def preset_names() -> frozenset[str]:
        """Read preset identities from the live model facade.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopePydantic

        part = FlextInfraUtilitiesRopePydantic
        return part.preset_names()

    @staticmethod
    def tier(path: Path) -> str:
        """Resolve the facade tier letter of one source path.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopePydantic

        part = FlextInfraUtilitiesRopePydantic
        return part.tier(path)


class _FlextInfraUtilitiesRopeRuntimeAliasIndices:
    """Calls to ``FlextInfraUtilitiesRopeRuntimeAliasIndices``."""

    @staticmethod
    def annotation_alias_context() -> AbstractContextManager[None]:
        """Bind native alias identities to one candidate epoch, including nesting.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeModules

        part = FlextInfraUtilitiesRopeRuntimeModules
        return part.annotation_alias_context()

    @staticmethod
    def invalidate_annotation_alias_indices() -> None:
        """Discard lexical conclusions when the candidate's native resolver changes."""
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeModules

        part = FlextInfraUtilitiesRopeRuntimeModules
        part.invalidate_annotation_alias_indices()

    @staticmethod
    def resolve_lazy_export_bindings(
        module: str,
        path: Path,
        source: str,
        *,
        project: p.Infra.RopeProject,
        pymodule: p.Infra.RopeSemanticModule | None = None,
    ) -> Mapping[str, p.Infra.SourceClassReference]:
        """Read native lazy routes without losing their exported attributes.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeModules

        part = FlextInfraUtilitiesRopeRuntimeModules
        return part.resolve_lazy_export_bindings(
            module, path, source, project=project, pymodule=pymodule
        )


class _FlextInfraUtilitiesRopeRuntimeBase:
    """Calls to ``FlextInfraUtilitiesRopeRuntimeBase``."""

    @staticmethod
    def exception_type(module_name: str, attribute: str) -> type[BaseException]:
        """Load one Rope exception class by module and name.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeBase

        part = FlextInfraUtilitiesRopeRuntimeBase
        return part.exception_type(module_name, attribute)

    @staticmethod
    def import_organizer(
        rope_project: t.Infra.RopeProject,
    ) -> p.Infra.RopeImportOrganizer:
        """Open Rope's import organizer for one project.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeBase

        part = FlextInfraUtilitiesRopeRuntimeBase
        return part.import_organizer(rope_project)

    @staticmethod
    def require_class_object(
        value: p.AttributeProbe,
        label: str = "native Rope class",
    ) -> p.Infra.RopeClassObject:
        """Admit the actual SDK class and its consumed superclass capability.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeBase

        part = FlextInfraUtilitiesRopeRuntimeBase
        return part.require_class_object(value, label)

    @staticmethod
    def require_named_object(
        value: p.AttributeProbe, label: str
    ) -> p.Infra.RopeNamedObject:
        """Admit name queries only on actual native class, function or module owners.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeBase

        part = FlextInfraUtilitiesRopeRuntimeBase
        return part.require_named_object(value, label)

    @staticmethod
    def require_semantic_module(value: p.AttributeProbe) -> p.Infra.RopeSemanticModule:
        """Admit a fetched native builtin, package, or source semantic module.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeBase

        part = FlextInfraUtilitiesRopeRuntimeBase
        return part.require_semantic_module(value)

    @staticmethod
    def require_source_object(
        value: p.AttributeProbe,
        label: str = "native source definition",
    ) -> p.Infra.RopeSourceObject:
        """Admit source and scope capabilities only on native Python definitions.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeBase

        part = FlextInfraUtilitiesRopeRuntimeBase
        return part.require_source_object(value, label)

    @staticmethod
    def rope_error_types() -> tuple[type[BaseException], ...]:
        """Return the generic Rope exception boundary.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeBase

        part = FlextInfraUtilitiesRopeRuntimeBase
        return part.rope_error_types()

    @staticmethod
    def rope_syntax_errors() -> tuple[type[BaseException], ...]:
        """Return exceptions that signal unparseable Python source.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeBase

        part = FlextInfraUtilitiesRopeRuntimeBase
        return part.rope_syntax_errors()

    @staticmethod
    def rope_unresolved_error_types() -> tuple[type[BaseException], ...]:
        """Return Rope exceptions for statically unresolved modules or attributes.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeBase

        part = FlextInfraUtilitiesRopeRuntimeBase
        return part.rope_unresolved_error_types()

    @staticmethod
    def runtime_callable(
        module_name: str,
        attribute: str,
    ) -> Callable[..., p.AttributeProbe]:
        """Load one Rope callable by module and name.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeBase

        part = FlextInfraUtilitiesRopeRuntimeBase
        return part.runtime_callable(module_name, attribute)

    @staticmethod
    def runtime_errors() -> tuple[type[BaseException], ...]:
        """Return recoverable exceptions raised by Rope operations.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeBase

        part = FlextInfraUtilitiesRopeRuntimeBase
        return part.runtime_errors()

    @staticmethod
    def runtime_type(module_name: str, attribute: str) -> type[p.AttributeProbe]:
        """Load one Rope class by module and name.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeBase

        part = FlextInfraUtilitiesRopeRuntimeBase
        return part.runtime_type(module_name, attribute)

    @staticmethod
    def semantic_capture_region(
        module: p.Infra.RopePyModule,
        match: p.Infra.RopeContractMatch,
        name: str,
    ) -> tuple[int, int]:
        """Resolve a native scalar capture through the SDK's public region API.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeBase

        part = FlextInfraUtilitiesRopeRuntimeBase
        return part.semantic_capture_region(module, match, name)

    @staticmethod
    def semantic_module(value: p.AttributeProbe) -> TypeIs[p.Infra.RopeSemanticModule]:
        """Admit module attributes only on the SDK's native module lineage.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeBase

        part = FlextInfraUtilitiesRopeRuntimeBase
        return part.semantic_module(value)

    @staticmethod
    def source_declaration_region(
        module: p.Infra.RopeSourceModule,
        node: p.Infra.RopeAstNode,
    ) -> tuple[int, int]:
        """Read an opaque native node's exact region through its SDK index.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeBase

        part = FlextInfraUtilitiesRopeRuntimeBase
        return part.source_declaration_region(module, node)


class _FlextInfraUtilitiesRopeRuntimeMatching:
    """Calls to ``FlextInfraUtilitiesRopeRuntimeMatching``."""

    @staticmethod
    def create_occurrence_finder(
        rope_project: t.Infra.RopeProject,
        name: str,
        pyname: t.Infra.RopePyName,
        *,
        imports: bool,
        options: p.Infra.RopeOccurrenceOptions | None = None,
    ) -> t.Infra.RopeOccurrenceFinder:
        """Delegate occurrence selection to the native SDK filters.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeMatching

        part = FlextInfraUtilitiesRopeRuntimeMatching
        return part.create_occurrence_finder(
            rope_project, name, pyname, imports=imports, options=options
        )

    @staticmethod
    def lexical_occurrence_finder(
        project: p.Infra.RopeProject, name: str
    ) -> p.Infra.RopeOccurrenceFinder:
        """Find native lexical occurrences without last-binding inference.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeMatching

        part = FlextInfraUtilitiesRopeRuntimeMatching
        return part.lexical_occurrence_finder(project, name)

    @staticmethod
    def native_call_parameters(
        source: str, primary: tuple[int, int]
    ) -> tuple[Sequence[str], Sequence[tuple[str, str]]] | None:
        """Read an authored call's argument shape through native Rope Worder.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeMatching

        part = FlextInfraUtilitiesRopeRuntimeMatching
        return part.native_call_parameters(source, primary)

    @staticmethod
    def semantic_capture(
        project: p.Infra.RopeProject,
        module: p.Infra.RopePyModule,
        captured: p.AttributeProbe | None,
        constraints: str | Sequence[str],
        *,
        name: str,
    ) -> bool:
        """Delegate capture constraints and alternatives to Rope's native matcher.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeMatching

        part = FlextInfraUtilitiesRopeRuntimeMatching
        return part.semantic_capture(project, module, captured, constraints, name=name)

    @staticmethod
    def semantic_finder(
        module: p.Infra.RopePyModule,
        *,
        arguments: Mapping[str, str] | None = None,
    ) -> p.Infra.RopeSimilarFinder:
        """Create a native matcher for one immutable module and binding context.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeMatching

        part = FlextInfraUtilitiesRopeRuntimeMatching
        return part.semantic_finder(module, arguments=arguments)

    @staticmethod
    def semantic_matching_context() -> AbstractContextManager[None]:
        """Retain native matchers only within one immutable semantic pass.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeMatching

        part = FlextInfraUtilitiesRopeRuntimeMatching
        return part.semantic_matching_context()

    @staticmethod
    def semantic_regions(
        module: p.Infra.RopePyModule,
        pattern: str,
        *,
        arguments: Mapping[str, str],
        start: int = 0,
        end: int | None = None,
    ) -> tuple[tuple[int, int], ...]:
        """Resolve source regions through Rope's identity-aware pattern matcher.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeMatching

        part = FlextInfraUtilitiesRopeRuntimeMatching
        return part.semantic_regions(
            module, pattern, arguments=arguments, start=start, end=end
        )

    @staticmethod
    def word_call_regions(
        source: str, region: tuple[int, int]
    ) -> Sequence[tuple[int, int]]:
        """Collect native call facts using one Rope word finder for the region.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeMatching

        part = FlextInfraUtilitiesRopeRuntimeMatching
        return part.word_call_regions(source, region)

    @staticmethod
    def word_finder(source: str) -> p.Infra.RopeWorder:
        """Bind the native word query contract at the SDK boundary.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeMatching

        part = FlextInfraUtilitiesRopeRuntimeMatching
        return part.word_finder(source)

    @staticmethod
    def word_is_function_call(source: str, offset: int) -> bool:
        """Return Rope's syntactic call fact for the primary at ``offset``.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeMatching

        part = FlextInfraUtilitiesRopeRuntimeMatching
        return part.word_is_function_call(source, offset)

    @staticmethod
    def word_primary_range(source: str, offset: int) -> tuple[int, int]:
        """Locate the dotted expression that holds a source offset.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeMatching

        part = FlextInfraUtilitiesRopeRuntimeMatching
        return part.word_primary_range(source, offset)


class _FlextInfraUtilitiesRopeRuntimeModuleQueries:
    """Calls to ``FlextInfraUtilitiesRopeRuntimeModuleQueries``."""

    @staticmethod
    def concrete_data_class(candidate: p.Infra.RopePyObject | None) -> bool:
        """Distinguish a native concrete data constraint from a class constraint.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModuleQueries,
        )

        part = FlextInfraUtilitiesRopeRuntimeModuleQueries
        return part.concrete_data_class(candidate)

    @staticmethod
    def definition_location(
        binding: t.Infra.RopePyName,
    ) -> tuple[t.Infra.RopeParsedModule | None, int | None]:
        """Read native definition metadata, including annotation-only bindings.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModuleQueries,
        )

        part = FlextInfraUtilitiesRopeRuntimeModuleQueries
        return part.definition_location(binding)

    @staticmethod
    def extension_module_names(project: p.Infra.RopeProject) -> t.StrTuple:
        """Read native extension names through their validated structural boundary.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModuleQueries,
        )

        part = FlextInfraUtilitiesRopeRuntimeModuleQueries
        return part.extension_module_names(project)

    @staticmethod
    def from_import(
        module_name: str,
        level: int,
        names_and_aliases: Sequence[tuple[str, str | None]],
    ) -> t.Infra.RopeFromImport:
        """Build the native relative or absolute from-import record.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModuleQueries,
        )

        part = FlextInfraUtilitiesRopeRuntimeModuleQueries
        return part.from_import(module_name, level, names_and_aliases)

    @staticmethod
    def import_statement(
        import_info: p.Infra.RopeImportInfo,
        start_line: int,
        end_line: int,
        source: str,
    ) -> p.Infra.RopeImportStatement:
        """Construct a native statement from an authenticated Rope AST span.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModuleQueries,
        )

        part = FlextInfraUtilitiesRopeRuntimeModuleQueries
        return part.import_statement(import_info, start_line, end_line, source)

    @staticmethod
    def imported_module_resource(
        project: p.Infra.RopeProject,
        binding: p.Infra.RopeImportedName,
    ) -> p.Infra.RopeResource:
        """Resolve a declared import through its native Rope resource identity.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModuleQueries,
        )

        part = FlextInfraUtilitiesRopeRuntimeModuleQueries
        return part.imported_module_resource(project, binding)

    @staticmethod
    def native_class(
        native: p.Infra.NativeClassMetadata,
    ) -> t.Infra.RopePyObject:
        """Wrap an observed native class without requiring a module export.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModuleQueries,
        )

        part = FlextInfraUtilitiesRopeRuntimeModuleQueries
        return part.native_class(native)

    @staticmethod
    def native_class_primary_base(
        native: p.Infra.NativeClassMetadata,
    ) -> t.Infra.RopePyObject:
        """Resolve the native type descriptor, not an inherited class member.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModuleQueries,
        )

        part = FlextInfraUtilitiesRopeRuntimeModuleQueries
        return part.native_class_primary_base(native)

    @staticmethod
    def native_election(project: p.Infra.RopeProject) -> p.Infra.RopeProjectElection:
        """Capture the installed native resolver's elected source identities.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModuleQueries,
        )

        part = FlextInfraUtilitiesRopeRuntimeModuleQueries
        return part.native_election(project)

    @staticmethod
    def new_project(
        root: str,
        *,
        save_objectdb: bool,
        filter_lists: tuple[Sequence[str], Sequence[str]],
        fscommands: p.Infra.RopeProjectFiles | None = None,
        extension_modules: Sequence[str] | None = None,
    ) -> t.Infra.RopeProject:
        """Create one Rope project.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModuleQueries,
        )

        part = FlextInfraUtilitiesRopeRuntimeModuleQueries
        return part.new_project(
            root,
            save_objectdb=save_objectdb,
            filter_lists=filter_lists,
            fscommands=fscommands,
            extension_modules=extension_modules,
        )

    @staticmethod
    def node_bound_names(node: ast.AST) -> frozenset[str]:
        """Name every binding one syntax node declares.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModuleQueries,
        )

        part = FlextInfraUtilitiesRopeRuntimeModuleQueries
        return part.node_bound_names(node)

    @staticmethod
    def normal_import(
        names_and_aliases: Sequence[tuple[str, str | None]],
    ) -> t.Infra.RopeNormalImport:
        """Build Rope's native plain ``import`` record.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModuleQueries,
        )

        part = FlextInfraUtilitiesRopeRuntimeModuleQueries
        return part.normal_import(names_and_aliases)

    @staticmethod
    def planned_project(
        live: p.Infra.RopeProject,
        *,
        election: p.Infra.RopeProjectElection,
        declared_files: tuple[p.Infra.CodegenFilePlan, ...] = (),
        observations: tuple[p.Cli.AtomicFileState, ...] | None = None,
        additional_source_folders: tuple[str, ...] = (),
    ) -> p.Infra.RopeProject:
        """Open the overlay owner with captured reads and declared file effects.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModuleQueries,
        )

        part = FlextInfraUtilitiesRopeRuntimeModuleQueries
        return part.planned_project(
            live,
            election=election,
            declared_files=declared_files,
            observations=observations,
            additional_source_folders=additional_source_folders,
        )

    @staticmethod
    def project_core(project: p.Infra.RopeProject) -> t.Infra.RopeNativeCore:
        """Admit the original untyped SDK result at the native boundary.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModuleQueries,
        )

        part = FlextInfraUtilitiesRopeRuntimeModuleQueries
        return part.project_core(project)

    @staticmethod
    def reading_scope(
        module: p.Infra.RopePyModule, offset: int, name: str
    ) -> p.Infra.RopeScope | None:
        """Name the scope a source position reads one name from.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModuleQueries,
        )

        part = FlextInfraUtilitiesRopeRuntimeModuleQueries
        return part.reading_scope(module, offset, name)

    @staticmethod
    def runtime_find_occurrences(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeResource,
        offset: int,
        *,
        resources: Sequence[t.Infra.RopeResource] | None,
        options: p.Infra.RopeOccurrenceOptions | None = None,
    ) -> Sequence[t.Infra.RopeLocation]:
        """Find every use of the name at a source offset.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModuleQueries,
        )

        part = FlextInfraUtilitiesRopeRuntimeModuleQueries
        return part.runtime_find_occurrences(
            rope_project, resource, offset, resources=resources, options=options
        )

    @staticmethod
    def scope_at(
        pymodule: p.Infra.RopeParsedModule,
        offset: int,
        *,
        declaration_line: int | None = None,
    ) -> p.Infra.RopeScope:
        """Return Rope's lexical scope for a source position.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModuleQueries,
        )

        part = FlextInfraUtilitiesRopeRuntimeModuleQueries
        return part.scope_at(pymodule, offset, declaration_line=declaration_line)

    @staticmethod
    def snapshot_project(
        project: p.Infra.RopeProject,
        sources: Mapping[Path, str],
        *,
        declared_files: tuple[p.Infra.CodegenFilePlan, ...] = (),
    ) -> p.Infra.RopeProject:
        """Open a Rope view of the live tree with proposed sources overlaid.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModuleQueries,
        )

        part = FlextInfraUtilitiesRopeRuntimeModuleQueries
        return part.snapshot_project(project, sources, declared_files=declared_files)

    @staticmethod
    def source_import_binding(
        binding: p.Infra.RopePyName,
    ) -> p.Infra.RopePyName | None:
        """Follow native imported names to their declaring source binding.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModuleQueries,
        )

        part = FlextInfraUtilitiesRopeRuntimeModuleQueries
        return part.source_import_binding(binding)

    @staticmethod
    def source_offset(
        source: str, node: p.Infra.RopeAstNode, *, end: bool = False
    ) -> int:
        """Resolve Rope AST byte coordinates to a Python source offset.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModuleQueries,
        )

        part = FlextInfraUtilitiesRopeRuntimeModuleQueries
        return part.source_offset(source, node, end=end)


class _FlextInfraUtilitiesRopeRuntimeModules:
    """Calls to ``FlextInfraUtilitiesRopeRuntimeModules``."""

    @staticmethod
    def annotation_alias_definition(
        binding: p.Infra.RopePyName,
    ) -> tuple[ast.TypeAlias, p.Infra.RopeScope] | None:
        """Locate one native alias identity without evaluating its deferred value.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeModules

        part = FlextInfraUtilitiesRopeRuntimeModules
        return part.annotation_alias_definition(binding)

    @staticmethod
    def annotation_assignment_outer_type(
        project: p.Infra.RopeProject,
        binding: p.Infra.RopePyName,
        *,
        path: tuple[int, ...] | None = None,
    ) -> tuple[p.Infra.RopePyName, bool] | None:
        """Resolve a native annotation identity and its value provenance.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeModules

        part = FlextInfraUtilitiesRopeRuntimeModules
        return part.annotation_assignment_outer_type(project, binding, path=path)

    @staticmethod
    def annotation_origin(
        project: p.Infra.RopeProject,
        node: ast.expr,
        scope: p.Infra.RopeScope,
        *,
        visiting: frozenset[tuple[str, int]] = frozenset(),
        path: tuple[int, ...] = (),
    ) -> p.Infra.RopePyName | None:
        """Resolve native payload types and argument paths without alias execution.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeModules

        part = FlextInfraUtilitiesRopeRuntimeModules
        return part.annotation_origin(
            project, node, scope, visiting=visiting, path=path
        )

    @staticmethod
    def build_string_module(
        rope_project: t.Infra.RopeProject | None,
        source: str,
        *,
        resource: t.Infra.RopeResource | None = None,
    ) -> t.Infra.RopeSourceModule:
        """Parse source text as a module, without a file on disk.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeModules

        part = FlextInfraUtilitiesRopeRuntimeModules
        return part.build_string_module(rope_project, source, resource=resource)

    @staticmethod
    def call_data_return_constraint(
        project: p.Infra.RopeProject,
        expression: ast.expr,
        scope: p.Infra.RopeScope,
        *,
        inferred: p.Infra.RopePyObject | None,
    ) -> bool:
        """Prove a source call's concrete data return without inventing a value.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeModules

        part = FlextInfraUtilitiesRopeRuntimeModules
        return part.call_data_return_constraint(
            project, expression, scope, inferred=inferred
        )

    @staticmethod
    def class_assignment_binding(
        binding: p.Infra.RopePyName | None,
        *,
        visited: frozenset[tuple[str, int]] = frozenset(),
        classes_only: bool = True,
    ) -> p.Infra.RopePyName | None:
        """Resolve a class alias through its native pre-assignment name view.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeModules

        part = FlextInfraUtilitiesRopeRuntimeModules
        return part.class_assignment_binding(
            binding, visited=visited, classes_only=classes_only
        )

    @staticmethod
    def expression_name(
        scope: p.Infra.RopeScope, expression: str
    ) -> p.Infra.RopePyName | None:
        """Resolve a source expression through Rope's lexical evaluator.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeModules

        part = FlextInfraUtilitiesRopeRuntimeModules
        return part.expression_name(scope, expression)

    @staticmethod
    def file_resource_at(
        rope_project: t.Infra.RopeProject, path: Path
    ) -> t.Infra.RopeFile:
        """Return the engine's file resource for one absolute source path.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeModules

        part = FlextInfraUtilitiesRopeRuntimeModules
        return part.file_resource_at(rope_project, path)

    @staticmethod
    def import_binding(
        project: p.Infra.RopeProject,
        module: p.Infra.RopeParsedModule,
        module_name: str,
        name: str | None,
        *,
        binding_scopes: Sequence[p.Infra.RopeScope] = (),
    ) -> tuple[str, str]:
        """Plan an import and use the expression elected by Rope's import owner.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeModules

        part = FlextInfraUtilitiesRopeRuntimeModules
        return part.import_binding(
            project, module, module_name, name, binding_scopes=binding_scopes
        )

    @staticmethod
    def imported_binding_precedes(
        project: p.Infra.RopeProject,
        module: p.Infra.RopePyModule,
        name: str,
        offset: int,
    ) -> bool:
        """Prove a binding is imported unconditionally before an occurrence.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeModules

        part = FlextInfraUtilitiesRopeRuntimeModules
        return part.imported_binding_precedes(project, module, name, offset)

    @staticmethod
    def imported_module_path(
        project: p.Infra.RopeProject,
        binding: p.Infra.RopeImportedName,
        *,
        resolved: MutableMapping[p.Infra.RopeImportedModule, Path] | None = None,
    ) -> Path:
        """Resolve import provenance through Rope without evaluating its target.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeModules

        part = FlextInfraUtilitiesRopeRuntimeModules
        return part.imported_module_path(project, binding, resolved=resolved)

    @staticmethod
    def lexical_scope(scope: p.Infra.RopeScope, name: str) -> p.Infra.RopeScope | None:
        """Resolve lexical names without treating inherited members as locals.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeModules

        part = FlextInfraUtilitiesRopeRuntimeModules
        return part.lexical_scope(scope, name)

    @staticmethod
    def module_imports_for_pymodule(
        rope_project: t.Infra.RopeProject,
        pymodule: t.Infra.RopeParsedModule,
    ) -> t.Infra.RopeModuleImports:
        """Read the import statements of one parsed module.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeModules

        part = FlextInfraUtilitiesRopeRuntimeModules
        return part.module_imports_for_pymodule(rope_project, pymodule)

    @staticmethod
    def name_definition_resource_path(
        pymodule: t.Infra.RopeParsedModule,
        offset: int,
        *,
        expected_binding: p.Infra.RopePyName | None = None,
    ) -> str | None:
        """Resolve the defining module's on-disk path of the name at ``offset``.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeModules

        part = FlextInfraUtilitiesRopeRuntimeModules
        return part.name_definition_resource_path(
            pymodule, offset, expected_binding=expected_binding
        )

    @staticmethod
    def native_object_identity(value: p.Infra.RopePyObject) -> str:
        """Retain a native object's declaring module and complete scope path.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeModules

        part = FlextInfraUtilitiesRopeRuntimeModules
        return part.native_object_identity(value)

    @staticmethod
    def qualified_name(
        project: p.Infra.RopeProject,
        expression: str,
        *,
        module_name: str | None = None,
    ) -> p.Infra.RopePyName:
        """Resolve the same qualified identity grammar as Rope wildcards.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeModules

        part = FlextInfraUtilitiesRopeRuntimeModules
        return part.qualified_name(project, expression, module_name=module_name)

    @staticmethod
    def republished_name(name: p.Infra.RopePyName) -> p.Infra.RopePyName:
        """Name the identity a binding republishes.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeModules

        part = FlextInfraUtilitiesRopeRuntimeModules
        return part.republished_name(name)

    @staticmethod
    def resolve_symbol(
        scope: p.Infra.RopeScope,
        expression: p.Infra.RopeAstNode | str,
    ) -> p.Infra.RopePyName | None:
        """Resolve native identifier syntax or a declared identifier route.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeModules

        part = FlextInfraUtilitiesRopeRuntimeModules
        return part.resolve_symbol(scope, expression)

    @staticmethod
    def same_name(
        expected: p.Infra.RopePyName,
        actual: p.Infra.RopePyName | None,
    ) -> bool:
        """Compare native builtin identity or Rope's imported-name identity.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeModules

        part = FlextInfraUtilitiesRopeRuntimeModules
        return part.same_name(expected, actual)


class _FlextInfraUtilitiesRopeRuntimeRefactors:
    """Calls to ``FlextInfraUtilitiesRopeRuntimeRefactors``."""

    @staticmethod
    def attribute_read_proofs(
        project: p.Infra.RopeProject,
        resource: p.Infra.RopeResource,
        function: p.Infra.RopeSourceFunction,
        resolver: p.Infra.RopeSourceMemberResolver,
    ) -> tuple[p.Infra.RopeAttributeReadProof, ...]:
        """Prove attribute reads in declarations against one elected source view.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeRefactors

        part = FlextInfraUtilitiesRopeRuntimeRefactors
        return part.attribute_read_proofs(project, resource, function, resolver)

    @staticmethod
    def change_set_members(
        value: p.AttributeProbe,
        invalid_result: str,
    ) -> p.Result[Sequence[p.Infra.RopeChangeContents]]:
        """Validate a native content-change list once at the Rope SDK boundary.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeRefactors

        part = FlextInfraUtilitiesRopeRuntimeRefactors
        return part.change_set_members(value, invalid_result)

    @staticmethod
    def compiled_constant(source: str) -> p.Result[p.AttributeProbe]:
        """Read a primitive compiler constant without executing authored source.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeRefactors

        part = FlextInfraUtilitiesRopeRuntimeRefactors
        return part.compiled_constant(source)

    @staticmethod
    def content_change(
        resource: p.Infra.RopeResource,
        source: str,
        rewrites: Sequence[p.Infra.SourceRewrite],
    ) -> p.Infra.RopeChangeContents:
        """Preview checked, disjoint edits through Rope's change machinery.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeRefactors

        part = FlextInfraUtilitiesRopeRuntimeRefactors
        return part.content_change(resource, source, rewrites)

    @staticmethod
    def create_move(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeResource,
        offset: int | None,
    ) -> t.Infra.RopeMoveGlobal:
        """Open Rope's mover for the global declared at a source offset.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeRefactors

        part = FlextInfraUtilitiesRopeRuntimeRefactors
        return part.create_move(rope_project, resource, offset)

    @staticmethod
    def ignored_regions(
        source: str,
    ) -> tuple[tuple[int, int, Mapping[str, str | None]], ...]:
        """Read complete literal and comment ranges from Rope's native lexer.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeRefactors

        part = FlextInfraUtilitiesRopeRuntimeRefactors
        return part.ignored_regions(source)

    @staticmethod
    def inline_variable_changes(
        project: p.Infra.RopeProject,
        resource: p.Infra.RopeResource,
        offset: int,
        *,
        resources: Sequence[p.Infra.RopeResource],
        remove: bool = True,
    ) -> p.Infra.RopeChangeSet:
        """Plan assigned-name inlining with native occurrence and import handling.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeRefactors

        part = FlextInfraUtilitiesRopeRuntimeRefactors
        return part.inline_variable_changes(
            project, resource, offset, resources=resources, remove=remove
        )

    @staticmethod
    def literal_string(source: str) -> str | None:
        """Decode native string escapes without evaluating source callbacks.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeRefactors

        part = FlextInfraUtilitiesRopeRuntimeRefactors
        return part.literal_string(source)

    @staticmethod
    def method_transfer_changes(
        project: p.Infra.RopeProject,
        transfer: p.Infra.RopeMethodTransfer,
        paths: Sequence[Path],
        resolver: p.Infra.RopeSourceMemberResolver,
        *,
        match_filter: Callable[[p.Infra.RopeOccurrence], bool] | None = None,
    ) -> p.Infra.RopeChangeSet | None:
        """Delegate existing-class method ownership to the native SDK batch.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeRefactors

        part = FlextInfraUtilitiesRopeRuntimeRefactors
        return part.method_transfer_changes(
            project, transfer, paths, resolver, match_filter=match_filter
        )

    @staticmethod
    def move_binding_changes(
        project: p.Infra.RopeProject,
        origin: p.Infra.RopeResource,
        origin_offset: int,
        destination: p.Infra.RopeResource,
        *,
        options: p.Infra.RopeMoveOptions,
    ) -> p.Infra.RopeChangeSet:
        """Delegate a resolved declaration to its native class or global mover.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeRefactors

        part = FlextInfraUtilitiesRopeRuntimeRefactors
        return part.move_binding_changes(
            project, origin, origin_offset, destination, options=options
        )

    @staticmethod
    def move_class_changes(
        project: p.Infra.RopeProject,
        origin: p.Infra.RopeResource,
        origin_offset: int,
        destination: p.Infra.RopeResource,
        *,
        options: p.Infra.RopeMoveOptions,
    ) -> p.Infra.RopeChangeSet:
        """Delegate nested-class transfer to its native SDK owner without effects.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeRefactors

        part = FlextInfraUtilitiesRopeRuntimeRefactors
        return part.move_class_changes(
            project, origin, origin_offset, destination, options=options
        )

    @staticmethod
    def preserved_receiver_reference_filter(
        project: p.Infra.RopeProject,
        public_routes: Sequence[tuple[str, str]],
    ) -> Callable[[p.Infra.RopeOccurrence], bool]:
        """Retain explicitly observed public receivers during native relocation.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeRefactors

        part = FlextInfraUtilitiesRopeRuntimeRefactors
        return part.preserved_receiver_reference_filter(project, public_routes)

    @staticmethod
    def reindent_source(source: str, amount: int) -> str:
        """Move source indentation while retaining every multiline literal value.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeRefactors

        part = FlextInfraUtilitiesRopeRuntimeRefactors
        return part.reindent_source(source, amount)

    @staticmethod
    def rename_all_changes(
        projects: Sequence[p.Infra.RopeProject],
        resource: p.Infra.RopeResource,
        offset: int | None,
        new_name: str,
        *,
        sources: Mapping[Path, str],
    ) -> tuple[tuple[p.Infra.RopeProject, p.Infra.RopeChangeSet], ...]:
        """Preview every elected project before any publication or Project.do.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeRefactors

        part = FlextInfraUtilitiesRopeRuntimeRefactors
        return part.rename_all_changes(
            projects, resource, offset, new_name, sources=sources
        )

    @staticmethod
    def rename_changes(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeResource,
        offset: int | None,
        new_name: str,
        *,
        options: p.Infra.RopeRenameOptions,
    ) -> t.Infra.RopeChangeSet:
        """Plan the rename of the name at a source offset.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeRefactors

        part = FlextInfraUtilitiesRopeRuntimeRefactors
        return part.rename_changes(
            rope_project, resource, offset, new_name, options=options
        )

    @staticmethod
    def restructure_changes(
        rope_project: p.Infra.RopeProject,
        request: p.Infra.RopeRestructureRequest,
    ) -> p.Infra.RopeChangeSet:
        """Plan Rope 1.14 semantic changes without invoking Project.do.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeRefactors

        part = FlextInfraUtilitiesRopeRuntimeRefactors
        return part.restructure_changes(rope_project, request)

    @staticmethod
    def signature_addition_changes(
        project: p.Infra.RopeProject,
        addition: p.Infra.RopeSignatureAddition,
        paths: Sequence[Path],
    ) -> p.Infra.RopeChangeSet:
        """Propagate one required keyword through native declaration identities.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeRefactors

        part = FlextInfraUtilitiesRopeRuntimeRefactors
        return part.signature_addition_changes(project, addition, paths)

    @staticmethod
    def signature_removal_changes(
        project: p.Infra.RopeProject,
        removal: p.Infra.RopeSignatureRemoval,
        paths: Sequence[Path],
    ) -> p.Infra.RopeChangeSet | None:
        """Retire a body-free parameter through native signature propagation.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeRefactors

        part = FlextInfraUtilitiesRopeRuntimeRefactors
        return part.signature_removal_changes(project, removal, paths)

    @staticmethod
    def signature_replacement_changes(
        project: p.Infra.RopeProject,
        removal: p.Infra.RopeSignatureRemoval,
        paths: Sequence[Path],
    ) -> p.Infra.RopeChangeSet | None:
        """Replace exact parameter reads through native semantic restructuring.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeRefactors

        part = FlextInfraUtilitiesRopeRuntimeRefactors
        return part.signature_replacement_changes(project, removal, paths)

    @staticmethod
    def unwrap_class_rewrites(
        source: str,
        layout: p.Infra.ClassBlockLayout,
    ) -> tuple[p.Infra.SourceRewrite, ...]:
        """Remove one Rope-resolved header without changing literal payloads.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeRefactors

        part = FlextInfraUtilitiesRopeRuntimeRefactors
        return part.unwrap_class_rewrites(source, layout)


class _FlextInfraUtilitiesRopeRuntimeScopes:
    """Calls to ``FlextInfraUtilitiesRopeRuntimeScopes``."""

    @staticmethod
    def native_occurrence(value: p.AttributeProbe) -> TypeGuard[p.Infra.RopeOccurrence]:
        """Admit occurrences through their native SDK identity.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeTypes

        part = FlextInfraUtilitiesRopeRuntimeTypes
        return part.native_occurrence(value)

    @staticmethod
    def native_scope(value: p.AttributeProbe) -> TypeGuard[p.Infra.RopeScope]:
        """Admit lexical scopes through their native SDK ancestry.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeTypes

        part = FlextInfraUtilitiesRopeRuntimeTypes
        return part.native_scope(value)

    @staticmethod
    def source_binding_index(
        value: p.AttributeProbe,
    ) -> TypeGuard[t.Infra.RopeNativeBindingIndex]:
        """Check the installed Rope class before using its native index queries.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeTypes

        part = FlextInfraUtilitiesRopeRuntimeTypes
        return part.source_binding_index(value)


class _FlextInfraUtilitiesRopeRuntimeTypes:
    """Calls to ``FlextInfraUtilitiesRopeRuntimeTypes``."""

    @staticmethod
    def abstract_class(value: p.AttributeProbe) -> TypeGuard[p.Infra.RopeClassObject]:
        """Return whether ``value`` is a Rope abstract class object.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeTypes

        part = FlextInfraUtilitiesRopeRuntimeTypes
        return part.abstract_class(value)

    @staticmethod
    def assigned_name(
        value: p.AttributeProbe,
    ) -> TypeGuard[t.Infra.RopeAssignedName]:
        """Recognize the SDK's name bound by an assignment.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeTypes

        part = FlextInfraUtilitiesRopeRuntimeTypes
        return part.assigned_name(value)

    @staticmethod
    def defined_name(value: p.AttributeProbe) -> bool:
        """Return whether ``value`` is a Rope defined name.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeTypes

        part = FlextInfraUtilitiesRopeRuntimeTypes
        return part.defined_name(value)

    @staticmethod
    def file_resource(value: p.AttributeProbe) -> TypeGuard[t.Infra.RopeFile]:
        """Recognize the SDK's file resource.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeTypes

        part = FlextInfraUtilitiesRopeRuntimeTypes
        return part.file_resource(value)

    @staticmethod
    def from_import_info(
        value: p.AttributeProbe,
    ) -> TypeGuard[t.Infra.RopeFromImport]:
        """Recognize the SDK's ``from x import y`` statement.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeTypes

        part = FlextInfraUtilitiesRopeRuntimeTypes
        return part.from_import_info(value)

    @staticmethod
    def imported_module(
        value: p.AttributeProbe,
    ) -> TypeGuard[p.Infra.RopeImportedModule]:
        """Prove native module-import provenance without evaluating the module.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeTypes

        part = FlextInfraUtilitiesRopeRuntimeTypes
        return part.imported_module(value)

    @staticmethod
    def imported_name(value: p.AttributeProbe) -> TypeGuard[p.Infra.RopeImportedName]:
        """Return whether ``value`` is a Rope imported name.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeTypes

        part = FlextInfraUtilitiesRopeRuntimeTypes
        return part.imported_name(value)

    @staticmethod
    def instance_object(
        value: p.AttributeProbe,
    ) -> TypeGuard[t.Infra.RopePyObject]:
        """Return whether ``value`` is a Rope inferred instance of a class.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeTypes

        part = FlextInfraUtilitiesRopeRuntimeTypes
        return part.instance_object(value)

    @staticmethod
    def normal_import_info(
        value: p.AttributeProbe,
    ) -> TypeGuard[t.Infra.RopeNormalImport]:
        """Recognize the SDK's ``import x`` statement.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeTypes

        part = FlextInfraUtilitiesRopeRuntimeTypes
        return part.normal_import_info(value)

    @staticmethod
    def parameter_name(value: p.AttributeProbe) -> bool:
        """Return whether ``value`` is a Rope parameter name.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeTypes

        part = FlextInfraUtilitiesRopeRuntimeTypes
        return part.parameter_name(value)

    @staticmethod
    def py_class(value: p.AttributeProbe) -> TypeGuard[p.Infra.RopeSourceClass]:
        """Return whether ``value`` is a Rope class declared in Python source.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeTypes

        part = FlextInfraUtilitiesRopeRuntimeTypes
        return part.py_class(value)

    @staticmethod
    def py_function(value: p.AttributeProbe) -> TypeGuard[p.Infra.RopeSourceFunction]:
        """Identify a native source function retaining its callable role.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeTypes

        part = FlextInfraUtilitiesRopeRuntimeTypes
        return part.py_function(value)

    @staticmethod
    def pymodule(value: p.AttributeProbe) -> TypeIs[t.Infra.RopeParsedModule]:
        """Accept every rope module-like object: modules and packages.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeTypes

        part = FlextInfraUtilitiesRopeRuntimeTypes
        return part.pymodule(value)

    @staticmethod
    def require_declared_source_module(
        project: p.Infra.RopeProject, module: str
    ) -> p.Infra.RopeSourceModule:
        """Admit the source module that declares one dotted module or package.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeTypes

        part = FlextInfraUtilitiesRopeRuntimeTypes
        return part.require_declared_source_module(project, module)

    @staticmethod
    def require_file_resource(
        value: p.AttributeProbe,
        label: str | Path,
    ) -> t.Infra.RopeFile:
        """Narrow one Rope resource to the file shape or refuse the input.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeTypes

        part = FlextInfraUtilitiesRopeRuntimeTypes
        return part.require_file_resource(value, label)

    @staticmethod
    def require_parsed_module(value: p.AttributeProbe) -> p.Infra.RopeParsedModule:
        """Admit native parsed modules through the existing runtime predicate.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeTypes

        part = FlextInfraUtilitiesRopeRuntimeTypes
        return part.require_parsed_module(value)

    @staticmethod
    def require_source_module(value: p.AttributeProbe) -> p.Infra.RopeSourceModule:
        """Admit the native source-bearing module at the shared runtime boundary.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeTypes

        part = FlextInfraUtilitiesRopeRuntimeTypes
        return part.require_source_module(value)

    @staticmethod
    def source_module(value: p.AttributeProbe) -> TypeIs[p.Infra.RopeSourceModule]:
        """Recognize the SDK's source-bearing module, including string modules.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeTypes

        part = FlextInfraUtilitiesRopeRuntimeTypes
        return part.source_module(value)

    @staticmethod
    def unresolved_witness(
        value: p.AttributeProbe,
    ) -> TypeGuard[p.Infra.RopeUnresolvedBase]:
        """Return whether ``value`` is an unresolved base witness.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeRuntimeTypes

        part = FlextInfraUtilitiesRopeRuntimeTypes
        return part.unresolved_witness(value)


class _FlextInfraUtilitiesRopeSource:
    """Calls to ``FlextInfraUtilitiesRopeSource``."""

    @staticmethod
    def find_import_insert_position(
        lines: Sequence[str],
        *,
        past_existing: bool = True,
    ) -> int:
        """Return the module-level line index where an import may be inserted.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeSource

        part = FlextInfraUtilitiesRopeSource
        return part.find_import_insert_position(lines, past_existing=past_existing)

    @staticmethod
    def parse_import_names(names_str: str) -> t.StrPairSequence:
        """Parse ``A, B as C`` into ``[(name, bound), ...]``.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeSource

        part = FlextInfraUtilitiesRopeSource
        return part.parse_import_names(names_str)

    @staticmethod
    def rewrite_source_at_offsets(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeFile,
        changes: Sequence[tuple[int, int, str]],
        *,
        apply: bool = True,
    ) -> str:
        """Apply offset-based edits (start, end, replacement) to source.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeSource

        part = FlextInfraUtilitiesRopeSource
        return part.rewrite_source_at_offsets(
            rope_project, resource, changes, apply=apply
        )

    @staticmethod
    def source_content_rewrites(
        original: str,
        updated: str,
    ) -> tuple[p.Infra.SourceRewrite, ...]:
        """Bound character comparisons to lines that changed.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeSource

        part = FlextInfraUtilitiesRopeSource
        return part.source_content_rewrites(original, updated)


class _FlextInfraUtilitiesRopeSourceBasesAliases:
    """Calls to ``FlextInfraUtilitiesRopeSourceBasesAliases``."""

    @staticmethod
    def lazy_export_bindings(
        module: str,
        path: Path,
        source: str,
        *,
        project: p.Infra.RopeProject,
        pymodule: p.Infra.RopeSemanticModule | None = None,
    ) -> Mapping[str, p.Infra.SourceClassReference]:
        """Delegate lazy export bindings to the owner that parses them.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeSourceBasesAliases,
        )

        part = FlextInfraUtilitiesRopeSourceBasesAliases
        return part.lazy_export_bindings(
            module, path, source, project=project, pymodule=pymodule
        )

    @staticmethod
    def lazy_module_aliases(
        module: str,
        path: Path,
        source: str,
        *,
        project: p.Infra.RopeProject,
        pymodule: p.Infra.RopeSemanticModule | None = None,
    ) -> dict[str, str]:
        """Project the provider module of every declared lazy export binding.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeSourceBasesAliases,
        )

        part = FlextInfraUtilitiesRopeSourceBasesAliases
        return part.lazy_module_aliases(
            module, path, source, project=project, pymodule=pymodule
        )


class _FlextInfraUtilitiesRopeSourceBasesInventory:
    """Calls to ``FlextInfraUtilitiesRopeSourceBasesInventory``."""

    @staticmethod
    def inventory(
        request: p.Infra.SourceBindingInventoryRequest,
        definitions: MutableMapping[str, p.Infra.SourceClassDefinition],
        *,
        provider: t.Infra.RopePyModule | None = None,
    ) -> Mapping[str, p.Infra.SourceClassReference | None]:
        """Index lexical bindings without installing a cross-module Rope overlay.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeSourceBasesInventory,
        )

        part = FlextInfraUtilitiesRopeSourceBasesInventory
        return part.inventory(request, definitions, provider=provider)

    @staticmethod
    def source_provider(
        request: p.Infra.SourceBindingInventoryRequest,
        *,
        provider: t.Infra.RopePyModule | None = None,
    ) -> t.Infra.RopeSourceModule:
        """Elect one native provider for the exact captured source.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeSourceBasesInventory,
        )

        part = FlextInfraUtilitiesRopeSourceBasesInventory
        return part.source_provider(request, provider=provider)


class _FlextInfraUtilitiesRopeSourceBasesRuntime:
    """Calls to ``FlextInfraUtilitiesRopeSourceBasesRuntime``."""

    @staticmethod
    def merge_class_lineages[TIdentity: str | tuple[str, str]](
        lineages: Sequence[Sequence[TIdentity]],
        *,
        message: str,
    ) -> tuple[TIdentity, ...]:
        """Merge declared ancestor sequences using their C3 ordering.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeSourceBasesRuntime,
        )

        part = FlextInfraUtilitiesRopeSourceBasesRuntime
        return part.merge_class_lineages(lineages, message=message)

    @staticmethod
    def source_class_order(
        project: p.Infra.RopeProject,
        sources: Mapping[str, tuple[Path, str]],
        declarations: Sequence[p.Infra.SourceClassReference],
    ) -> t.StrTuple:
        """Order declared owners by their strict source-backed C3.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeSourceBasesRuntime,
        )

        part = FlextInfraUtilitiesRopeSourceBasesRuntime
        return part.source_class_order(project, sources, declarations)

    @staticmethod
    def source_class_orders(
        project: p.Infra.RopeProject,
        sources: Mapping[str, tuple[Path, str]],
        groups: Sequence[Sequence[p.Infra.SourceClassReference]],
    ) -> tuple[t.StrTuple, ...]:
        """Order several declaration groups through one source resolver.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeSourceBasesRuntime,
        )

        part = FlextInfraUtilitiesRopeSourceBasesRuntime
        return part.source_class_orders(project, sources, groups)

    @staticmethod
    def source_member_binding(
        project: p.Infra.RopeProject,
        qualified: str | p.Infra.SourceClassReference,
        *,
        sources: Mapping[str, tuple[Path, str]] | None = None,
    ) -> p.Infra.RopePyName:
        """Resolve the first declared member along its authenticated native C3 order.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeSourceBasesRuntime,
        )

        part = FlextInfraUtilitiesRopeSourceBasesRuntime
        return part.source_member_binding(project, qualified, sources=sources)

    @staticmethod
    def source_member_resolver(
        project: p.Infra.RopeProject,
        *,
        sources: Mapping[str, tuple[Path, str]],
    ) -> p.Infra.RopeSourceMemberResolver:
        """Bind reusable native member lookup to an immutable source mapping.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeSourceBasesRuntime,
        )

        part = FlextInfraUtilitiesRopeSourceBasesRuntime
        return part.source_member_resolver(project, sources=sources)

    @staticmethod
    def source_member_resolver_factory(
        project: p.Infra.RopeProject,
        *,
        sources: Mapping[str, tuple[Path, str]],
    ) -> t.Infra.RopeSourceMemberResolverFactory:
        """Construct the existing resolver lazily once for this captured operation.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeSourceBasesRuntime,
        )

        part = FlextInfraUtilitiesRopeSourceBasesRuntime
        return part.source_member_resolver_factory(project, sources=sources)


class _FlextInfraUtilitiesRopeSourceBindingCollector:
    """Calls to ``FlextInfraUtilitiesRopeSourceBindingCollector``."""

    @staticmethod
    def collect(
        spec: p.Infra.SourceBindingCollectorSpec,
        statements: Sequence[ast.stmt],
        bindings: MutableMapping[str, p.Infra.SourceClassReference | None],
        scope: str,
    ) -> None:
        """Index each statement into ``bindings`` in declaration order.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeSourceBindingCollector,
        )

        part = FlextInfraUtilitiesRopeSourceBindingCollector
        part.collect(spec, statements, bindings, scope)

    @staticmethod
    def subscript_rebind_target(
        target: ast.Subscript,
    ) -> p.Infra.SubscriptRebind | None:
        """Return the typed rebind rule for one subscript target, or None.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeSourceBindingCollector,
        )

        part = FlextInfraUtilitiesRopeSourceBindingCollector
        return part.subscript_rebind_target(target)

    @staticmethod
    def type_checking_test(test: ast.expr) -> bool:
        """Return whether one condition gate is the TYPE_CHECKING constant.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeSourceBindingCollector,
        )

        part = FlextInfraUtilitiesRopeSourceBindingCollector
        return part.type_checking_test(test)


class _FlextInfraUtilitiesRopeStructure:
    """Calls to ``FlextInfraUtilitiesRopeStructure``."""

    @staticmethod
    def chain_imported_binding(
        project: p.Infra.RopeProject,
        binding: p.Infra.RopeImportedName,
        sources: Mapping[Path, str],
        *,
        visited: frozenset[tuple[str, str]],
    ) -> bool:
        """Follow an imported name to its defining module and continue there.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeStructure

        part = FlextInfraUtilitiesRopeStructure
        return part.chain_imported_binding(project, binding, sources, visited=visited)

    @staticmethod
    def class_base_names(statement: p.Infra.LogicalStatement) -> t.Infra.StrSet:
        """Return terminal base-class names from a class header.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeStructure

        part = FlextInfraUtilitiesRopeStructure
        return part.class_base_names(statement)

    @staticmethod
    def header_name(text: str) -> str:
        """Return the declared name from a ``class``/``def`` header line.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeStructure

        part = FlextInfraUtilitiesRopeStructure
        return part.header_name(text)

    @staticmethod
    def implementation_calls(
        module: p.Infra.RopePyModule,
        scope: p.Infra.RopeScope,
        namespace: str,
    ) -> list[p.Infra.RopePyObject]:
        """Resolve calls only within the native callable's source region.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeStructure

        part = FlextInfraUtilitiesRopeStructure
        return part.implementation_calls(module, scope, namespace)

    @staticmethod
    def implementation_owner_modules(
        project: p.Infra.RopeProject,
        condition: p.Infra.PrimitiveOwnerCondition,
    ) -> t.Infra.RopeImplementationPaths:
        """Derive a primitive's implementation from native definitions and MRO.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeStructure

        part = FlextInfraUtilitiesRopeStructure
        return part.implementation_owner_modules(project, condition)

    @staticmethod
    def logical_statements(source: str) -> Sequence[p.Infra.LogicalStatement]:
        """Return Rope logical regions with scope and TYPE_CHECKING context.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeStructure

        part = FlextInfraUtilitiesRopeStructure
        return part.logical_statements(source)

    @staticmethod
    def single_reaching_binding(
        module: p.Infra.RopePyModule,
        scope: p.Infra.RopeScope,
        expression: str,
        offset: int,
        declared_routes: Mapping[str, str] | None = None,
    ) -> bool:
        """Prove one unconditional declaration instead of Rope's last assignment.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeStructure

        part = FlextInfraUtilitiesRopeStructure
        return part.single_reaching_binding(
            module, scope, expression, offset, declared_routes
        )

    @staticmethod
    def single_reaching_declarations(
        module: p.Infra.RopePyModule,
        scope: p.Infra.RopeScope,
        expression: str,
    ) -> Sequence[tuple[p.Infra.LogicalStatement, int]]:
        """Collect the frame-local declarations competing with the expression.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeStructure

        part = FlextInfraUtilitiesRopeStructure
        return part.single_reaching_declarations(module, scope, expression)

    @staticmethod
    def stable_binding_chain(
        frame: tuple[p.Infra.RopeProject, p.Infra.RopePyModule, p.Infra.RopeScope],
        expression: str,
        offset: int,
        sources: Mapping[Path, str],
        *,
        visited: frozenset[tuple[str, str]] = frozenset(),
    ) -> bool:
        """Reject rebound receivers, intermediate owners, and imported alias chains.

        Returns:
            The result of the part.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeStructure

        part = FlextInfraUtilitiesRopeStructure
        return part.stable_binding_chain(
            frame, expression, offset, sources, visited=visited
        )

    @staticmethod
    def target_name(statement: p.Infra.LogicalStatement) -> str:
        """Return a simple assignment/annotation target name, or empty.

        The part documents the rest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeStructure

        part = FlextInfraUtilitiesRopeStructure
        return part.target_name(statement)


class FlextInfraUtilitiesRope(
    _FlextInfraUtilitiesRopeAnalysisAstHelpers,
    _FlextInfraUtilitiesRopeAnalysisExports,
    _FlextInfraUtilitiesRopeAnalysisImportState,
    _FlextInfraUtilitiesRopeAnalysisIntrospection,
    _FlextInfraUtilitiesRopeAnalysisSourceScan,
    _FlextInfraUtilitiesRopeAnalysisWorkspace,
    _FlextInfraUtilitiesRopeAst,
    _FlextInfraUtilitiesRopeAstBindings,
    _FlextInfraUtilitiesRopeClassMove,
    _FlextInfraUtilitiesRopeCore,
    _FlextInfraUtilitiesRopeCorePyModule,
    _FlextInfraUtilitiesRopeCoreResources,
    _FlextInfraUtilitiesRopeHelpers,
    _FlextInfraUtilitiesRopeImports,
    _FlextInfraUtilitiesRopeInline,
    _FlextInfraUtilitiesRopeInventory,
    _FlextInfraUtilitiesRopeMissingImports,
    _FlextInfraUtilitiesRopeModulePatch,
    _FlextInfraUtilitiesRopeMovePublication,
    _FlextInfraUtilitiesRopePydantic,
    _FlextInfraUtilitiesRopeRuntimeAliasIndices,
    _FlextInfraUtilitiesRopeRuntimeBase,
    _FlextInfraUtilitiesRopeRuntimeMatching,
    _FlextInfraUtilitiesRopeRuntimeModuleQueries,
    _FlextInfraUtilitiesRopeRuntimeModules,
    _FlextInfraUtilitiesRopeRuntimeRefactors,
    _FlextInfraUtilitiesRopeRuntimeScopes,
    _FlextInfraUtilitiesRopeRuntimeTypes,
    _FlextInfraUtilitiesRopeSource,
    _FlextInfraUtilitiesRopeSourceBasesAliases,
    _FlextInfraUtilitiesRopeSourceBasesInventory,
    _FlextInfraUtilitiesRopeSourceBasesRuntime,
    _FlextInfraUtilitiesRopeSourceBindingCollector,
    _FlextInfraUtilitiesRopeStructure,
):
    """Publish every Rope operation as a call to the part that owns it."""


__all__: list[str] = ["FlextInfraUtilitiesRope"]
