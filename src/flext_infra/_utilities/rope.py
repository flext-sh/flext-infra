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

        Returns:
            Direct assignment target names represented by one AST node.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.assignment_target_names(node)

    @staticmethod
    def line_col_range(node: p.AttributeProbe) -> tuple[int, int, int, int] | None:
        """Return ``(lineno, col_offset, end_lineno, end_col_offset)`` for an AST node.

        Returns:
            ``(lineno, col_offset, end_lineno, end_col_offset)`` for an AST node.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.line_col_range(node)

    @staticmethod
    def local_name(pyname: t.Infra.RopePyName, resource: t.Infra.RopeResource) -> bool:
        """Return whether one Rope name is defined in ``resource``.

        Returns:
            Whether one Rope name is defined in ``resource``.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.local_name(pyname, resource)

    @staticmethod
    def module_level_node(
        node: t.Infra.RopeAstNode,
        parent_map: Mapping[int, t.Infra.RopeAstNode],
    ) -> bool:
        """Return True when ``node`` is a direct child of the module body.

        Walks the parent chain; a node nested inside any ClassDef/FunctionDef is
        NOT module-level. Shared SSOT for placement detectors.

        Returns:
            True when ``node`` is a direct child of the module body.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.module_level_node(node, parent_map)

    @staticmethod
    def name_of(node: p.AttributeProbe) -> str:
        """Return ``node.id`` (Name) or ``node.attr`` (Attribute) or ``""``.

        Returns:
            ``node.id`` (Name) or ``node.attr`` (Attribute) or ``""``.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.name_of(node)

    @staticmethod
    def node_span_offsets(
        source: str,
        node: p.AttributeProbe,
    ) -> tuple[int, int] | None:
        """Resolve one AST node's start and end character offsets in source.

        Returns:
            The start and end character offsets, or ``None`` without a span.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.node_span_offsets(source, node)

    @staticmethod
    def parse_string_module(source: str) -> t.Infra.RopeSourceModule:
        """Parse ``source`` to a rope ``PyModule`` via a shared parsing project.

        Uses rope's ``libutils.get_string_module`` so callers don't need to
        manage temporary files. Parse failures raise; rope contract failures
        escape — the function never returns ``None``.

        Returns:
            The resulting ``t.Infra.RopeSourceModule``.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.parse_string_module(source)

    @staticmethod
    def resource_cache_key(
        rope_project: p.Infra.RopeProject,
        resource: p.Infra.RopeResource,
    ) -> tuple[str, str, str]:
        """Key export facts by authenticated source, not physical timestamps.

        Returns:
            The project, resource path, and authenticated source digest.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.resource_cache_key(rope_project, resource)

    @staticmethod
    def statement_target_names(statement: t.Infra.RopeAstNode) -> list[str]:
        """Extract target names from an Assign/AnnAssign/PEP-695 TypeAlias.

        Returns:
            The resulting ``list[str]``.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.statement_target_names(statement)

    @staticmethod
    def walk_ast_nodes(root: t.Infra.RopeAstNode) -> Sequence[t.Infra.RopeAstNode]:
        """Return every AST node reachable from ``root``, ``root`` included.

        Returns:
            Every AST node reachable from ``root``, ``root`` included.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.walk_ast_nodes(root)


class _FlextInfraUtilitiesRopeAnalysisExports:
    """Calls to ``FlextInfraUtilitiesRopeAnalysisExports``."""

    @staticmethod
    def assignment_docstrings_source(
        source_module: p.Infra.RopeSourceModule,
    ) -> Sequence[str]:
        """Pair native direct assignment declarations with their following strings.

        Returns:
            Assignment names followed by a string-literal expression (rope-parsed).

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.assignment_docstrings_source(source_module)

    @staticmethod
    def main_guard_entry_names(
        module: t.Infra.RopeNativeParsedModule,
    ) -> frozenset[str]:
        """Return every name called inside an ``if __name__ == "__main__"`` guard.

        A script entry point is executed by the guard, never by an
        in-repository caller, so a zero reference count never makes it a
        removal candidate.

        Returns:
            Every called name inside a main-guard region.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.main_guard_entry_names(module)

    @staticmethod
    def module_export_names_source(
        source_module: p.Infra.RopeSourceModule,
        *,
        export_options: p.Infra.ExportOptions | None = None,
    ) -> Sequence[str]:
        """Return module-local exports from one parsed source snapshot.

        Returns:
            Module-local exports from one parsed source snapshot.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.module_export_names_source(
            source_module, export_options=export_options
        )

    @staticmethod
    def public_export_names_source(
        source_module: p.Infra.RopePyModule,
    ) -> Sequence[str]:
        """Return the explicit public ABI through the bound native module's DSL.

        Returns:
            The explicit public ABI declared by one module source.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.public_export_names_source(source_module)


class _FlextInfraUtilitiesRopeAnalysisImportState:
    """Calls to ``FlextInfraUtilitiesRopeAnalysisImportState``."""

    @staticmethod
    def declared_facade_owner(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeFile,
    ) -> tuple[str, str] | None:
        """Resolve declared or missing local aliases through actual inheritance.

        Returns:
            The resulting ``tuple[str, str] | None``.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.declared_facade_owner(rope_project, resource)

    @staticmethod
    def find_definition_offset(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeFile,
        symbol: str,
    ) -> int | None:
        """Return offset of symbol's definition via semantic analysis.

        Returns:
            Offset of symbol's definition via semantic analysis.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.find_definition_offset(rope_project, resource, symbol)

    @staticmethod
    def import_provider(
        module: p.Infra.RopeSourceModule, layout: p.Infra.RopeSourceImportLayout
    ) -> str:
        """Name the module or package that one ``from`` import reads.

        An initializer is named by its package, so its first dot is itself.

        Returns:
            The absolute provider, an empty name for a plain import, or the
            relative spelling when it leaves the packages of the module.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.import_provider(module, layout)

    @staticmethod
    def inherited_facade_namespaces(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeResource,
        *,
        class_name: str,
    ) -> Sequence[str]:
        """Prove nested namespace inheritance by Rope scope and attribute identity.

        Only source-defined ``PyClass`` bases declare lexical nested scopes.
        Rope's builtin ``AbstractClass`` objects have attributes, not scopes.

        Returns:
            The resulting ``Sequence[str]``.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.inherited_facade_namespaces(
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
            The resulting ``m.Infra.ModuleSemanticState``.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.module_semantic_state_from_pymodule(
            rope_project=rope_project, resource=resource, pymodule=pymodule
        )

    @staticmethod
    def package_name_for_module(
        module_name: str,
        resource: t.Infra.RopeResource,
    ) -> str:
        """Return the dotted package prefix for one Rope module.

        Returns:
            The dotted package prefix for one Rope module.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.package_name_for_module(module_name, resource)

    @staticmethod
    def published_facade_owner(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeFile,
    ) -> tuple[str, str] | None:
        """Return only an existing class alias suitable for publication.

        Returns:
            Only an existing class alias suitable for publication.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.published_facade_owner(rope_project, resource)

    @staticmethod
    def resolve_class_bases(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeFile,
        class_name: str,
    ) -> Sequence[str]:
        """Return base class names for a given class in a module.

        Returns:
            Base class names for a given class in a module.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.resolve_class_bases(rope_project, resource, class_name)

    @staticmethod
    def resolve_class_info(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeFile,
    ) -> Sequence[p.Infra.ClassInfo]:
        """Return ClassInfo (name, line, bases) for all classes in a module.

        Returns:
            ClassInfo (name, line, bases) for all classes in a module.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.resolve_class_info(rope_project, resource)

    @staticmethod
    def resolve_class_methods(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeResource,
        class_name: str,
        *,
        include_private: bool = False,
    ) -> Mapping[str, str]:
        """Return the native callable role for each selected class method.

        Returns:
            Method names mapped to the SDK's function classification.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.resolve_class_methods(
            rope_project, resource, class_name, include_private=include_private
        )

    @staticmethod
    def resolve_declared_module_imports(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeResource,
    ) -> Mapping[str, str]:
        """Return {local_name: declared import path} without resolving re-exports.

        Returns:
            {local_name: declared import path} without resolving re-exports.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.resolve_declared_module_imports(rope_project, resource)

    @staticmethod
    def resolve_import_module(
        *,
        current_package: str,
        module_name: str,
        level: int,
    ) -> str:
        """Resolve one declared import to an absolute module name.

        Returns:
            The resulting ``str``.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.resolve_import_module(
            current_package=current_package, module_name=module_name, level=level
        )

    @staticmethod
    def resolve_module_classes(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeFile,
    ) -> Sequence[str]:
        """Return names of all classes defined in a module.

        Returns:
            Names of all classes defined in a module.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.resolve_module_classes(rope_project, resource)

    @staticmethod
    def resolve_module_semantic_state(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeFile,
    ) -> p.Infra.ModuleSemanticState:
        """Return local classes plus declared and semantic imports in one pass.

        Uses rope's ``PyModule.get_attributes()`` for class discovery and
        ``rope.refactor.importutils.get_module_imports`` for import-table
        construction. Declared base counts from the module AST ensure Rope
        has not silently omitted an unresolved superclass.

        Returns:
            Local classes plus declared and semantic imports in one pass.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.resolve_module_semantic_state(rope_project, resource)

    @staticmethod
    def resolve_semantic_module_imports(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeFile,
    ) -> Mapping[str, str]:
        """Return {local_name: fully_qualified_name} for all imports in a module.

        Returns:
            {local_name: fully_qualified_name} for all imports in a module.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.resolve_semantic_module_imports(rope_project, resource)

    @staticmethod
    def superclass_name(superclass: p.AttributeProbe) -> str:
        """Return a class name from Rope classes or inferred class instances.

        The ingress may hold any SDK semantic kind. Only a nominal Rope
        class or an exact inferred-instance object may supply a class name.

        Returns:
            The SDK class name, resolving inferred instances through their
            type.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.superclass_name(superclass)


class _FlextInfraUtilitiesRopeAnalysisIntrospection:
    """Calls to ``FlextInfraUtilitiesRopeAnalysisIntrospection``."""

    @staticmethod
    def resolve_module_symbols(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeResource,
    ) -> Sequence[p.Infra.SymbolInfo]:
        """Return top-level symbols defined in one module through Rope metadata.

        Returns:
            Top-level symbols defined in one module through Rope metadata.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.resolve_module_symbols(rope_project, resource)


class _FlextInfraUtilitiesRopeAnalysisSourceScan:
    """Calls to ``FlextInfraUtilitiesRopeAnalysisSourceScan``."""

    @staticmethod
    def export_declaration_body(
        module: t.Infra.AstModule,
    ) -> Sequence[t.Infra.AstStatement]:
        """Read metadata from the module or its single class-owned root.

        A module declaration wins over class metadata; unrelated nested classes
        never contribute package exports.

        Returns:
            The statement list owning the explicit export declaration.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.export_declaration_body(module)

    @staticmethod
    def export_target_modules_source(
        source: str,
        package_name: str,
        exports: Sequence[str],
    ) -> MutableMapping[str, str]:
        """Map exports → defining module via rope's parsed-source import table.

        Returns:
            The resulting ``MutableMapping[str, str]``.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.export_target_modules_source(source, package_name, exports)

    @staticmethod
    def imported_symbol_binding_source(
        source: str,
        *,
        current_module: str,
        symbol_name: str,
        package_module: bool,
    ) -> tuple[str, str]:
        """Return ``(module, original_name)`` for one imported symbol binding.

        Returns:
            ``(module, original_name)`` for one imported symbol binding.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.imported_symbol_binding_source(
            source,
            current_module=current_module,
            symbol_name=symbol_name,
            package_module=package_module,
        )

    @staticmethod
    def lazy_export_names_source(source: str) -> Sequence[str]:
        """Return the export names an initializer's ``_LAZY_IMPORTS`` literal declares.

        Returns:
            The declared export names, empty when the module installs no map.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.lazy_export_names_source(source)

    @staticmethod
    def lazy_import_mapping_source(
        source: str,
    ) -> tuple[tuple[tuple[str, Sequence[str]], ...], Sequence[str]]:
        """Read elected installer targets, including immutable inline mappings.

        Cache parsing by exact source content, not a path or filesystem timestamp.

        Returns:
            Target modules and their export names, plus referenced map symbols.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.lazy_import_mapping_source(source)

    @staticmethod
    def lazy_public_exports_source(source: str) -> tuple[Sequence[str], str]:
        """Return lazy-loader public exports or the local symbol holding them.

        Returns:
            Lazy-loader public exports or the local symbol holding them.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.lazy_public_exports_source(source)

    @staticmethod
    def literal_string_region(
        module: p.Infra.RopeSourceModule, region: tuple[int, int]
    ) -> str | None:
        """Decode a lexer-owned string only after native constant-shape proof.

        Returns:
            The resulting ``str | None``.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.literal_string_region(module, region)

    @staticmethod
    def literal_string_sequence(node: t.Infra.RopeAstNode | None) -> Sequence[str]:
        """Return string entries from a parsed literal sequence node.

        Returns:
            String entries from a parsed literal sequence node.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.literal_string_sequence(node)

    @staticmethod
    def mapping_entries_refs(
        node: t.Infra.RopeAstNode | None,
    ) -> tuple[tuple[tuple[str, Sequence[str]], ...], Sequence[str]]:
        """Return literal mapping entries plus variable references.

        Returns:
            Literal mapping entries plus variable references.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.mapping_entries_refs(node)

    @staticmethod
    def module_assignment_strings_source(
        source_module: p.Infra.RopePyModule, name: str
    ) -> Sequence[str]:
        """Read the effective declared strings from the native binding index.

        The native reader elects the binding Python keeps: the last direct
        assignment, extended by later literal ``+=`` statements, which is the
        ``__all__`` a package's generated initializer publishes.

        Returns:
            The declared strings, or an empty sequence when absent.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.module_assignment_strings_source(source_module, name)

    @staticmethod
    def module_class_base_names(
        module: t.Infra.AstModule,
    ) -> tuple[tuple[str, tuple[str, ...], int], ...]:
        """Read class names, declared bases and lines from the module tree.

        Returns:
            Each class, its declared base spellings and line, nested included.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.module_class_base_names(module)

    @staticmethod
    def module_mapping_assignment_source(
        source: str,
        name: str,
    ) -> tuple[tuple[tuple[str, Sequence[str]], ...], Sequence[str]]:
        """Collect mapping entries and referenced names from an assignment.

        Returns:
            The resulting ``tuple[tuple[tuple[str, Sequence[str]], ...],
                Sequence[str]]``.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.module_mapping_assignment_source(source, name)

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
            The resulting ``tuple[str, ...]``.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.statement_declaration_names(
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

        The root's own sources are elected unless explicit repository roots
        bind a scoped query; members nested below the root keep their sources
        in their own listing and stay importable through the Rope project, so
        planning targets stay local to the called scope.
        ``project`` lists through a planned view instead of the snapshot engine.
        A previously elected index evolves only the supplied changed paths;
        unchanged resources keep their native module-entry identities.

        Returns:
            The resulting ``m.Infra.RopeWorkspaceIndex``.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAnalysis as Part

        return Part.index_rope_workspace(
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
            The resulting ``TypeGuard[ast.AST]``.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAst as Part

        return Part.ast_node(obj)

    @staticmethod
    def ast_parent_map(
        root: p.AttributeProbe,
    ) -> MutableMapping[int, ast.AST]:
        """Return a child-id -> parent map for the full AST reachable from ``root``.

        The shared SSOT for parent lookups across every rope detector. The
        walk visits native ``ast.AST`` nodes, so the map values keep that
        exact vocabulary.

        Returns:
            A child-id -> parent map for the full AST reachable from ``root``.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAst as Part

        return Part.ast_parent_map(root)

    @staticmethod
    def ast_type_alias_reads(tree: ast.Module) -> frozenset[str]:
        """Name what the ``type`` statements of a module read when evaluated.

        An alias value is lazy, not typing-only: it resolves its names in the
        module when ``__value__`` is read, so they need a runtime import.

        Returns:
            The names the alias values resolve in their module.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAst as Part

        return Part.ast_type_alias_reads(tree)

    @staticmethod
    def ensure_ast_node(obj: p.AttributeProbe) -> ast.AST:
        """Ensure an object is an AST node, narrowing the type.

        Returns:
            The resulting ``ast.AST``.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAst as Part

        return Part.ensure_ast_node(obj)

    @staticmethod
    def name_offsets(source: str, name: str) -> tuple[int, ...]:
        """Return every complete NAME-token offset of ``name`` in ``source``.

        Returns:
            The absolute offsets where ``name`` is a complete identifier token.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAst as Part

        return Part.name_offsets(source, name)

    @staticmethod
    def node_kind(node: p.AttributeProbe) -> str:
        """Return an AST node's class name (e.g. ``"AnnAssign"``) without importing ast.

        Returns:
            An AST node's class name (e.g. ``"AnnAssign"``) without importing ast.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeAst as Part

        return Part.node_kind(node)


class _FlextInfraUtilitiesRopeAstBindings:
    """Calls to ``FlextInfraUtilitiesRopeAstBindings``."""

    @staticmethod
    def bound_identifiers(node: ast.AST) -> tuple[str, ...]:
        """Include match, exception, import, type-parameter and scope targets.

        Returns:
            The resulting ``tuple[str, ...],``.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeAstBindings as Part,
        )

        return Part.bound_identifiers(node)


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

        ADR-028 Decisions 3-4: every declaration lives in the family that owns
        its kind, one nested class per module. The destination is the module of
        ``family`` named after the declaring module (``_models/matchers.py``
        relocates a typing to ``_typings/matchers.py``), inside the namespace
        root that hosts the family directories: ``src/<package>`` for public
        sources, the tier directory (``tests``, ``examples``, ``scripts``) for
        every other tier. Both the directory and the family come from the
        facade-family census, never from a list.

        Returns:
            The family domain module path, existing or to be scaffolded.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeClassMove as Part,
        )

        return Part.family_declaration_target_file(
            project_root=project_root, source_file=source_file, family=family
        )

    @staticmethod
    def move_class(request: p.Infra.ClassMoveRequest) -> Path:
        """Move one top-level class or return its validated preview target.

        Returns:
            The resulting ``Path``.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeClassMove as Part,
        )

        return Part.move_class(request)

    @staticmethod
    def plan_class_move(
        request: p.Infra.ClassMoveRequest,
        *,
        sources: Mapping[Path, str],
    ) -> tuple[p.Infra.SemanticMigrationEdit, ...]:
        """Preview one identity-preserving move inside a closed source inventory.

        Returns:
            The resulting ``tuple[p.Infra.SemanticMigrationEdit, ...]``.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeClassMove as Part,
        )

        return Part.plan_class_move(request, sources=sources)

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

        Native class relocation supplies reference edits. Complete module metadata
        remains in the virtual destination; concrete create/delete effects belong
        to the existing codegen publisher, never to Rope's mutable filesystem.
        A directory retains the existing class-only contract. An explicit
        ``destination_file`` relocates the complete module, including functions,
        constants and type aliases, with native resource Rename and Move changes.
        ``inputs`` holds the source texts and their physical witnesses, then the
        plans of a candidate cohort when one exists, unpublished consumers included.

        Returns:
            Authenticated file plans, or the original typed admission refusal.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeClassMove as Part,
        )

        return Part.plan_module_move(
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

        ``src/`` holds a repository's public namespaces; every other child of
        the repository root is an internal tier whose dotted names denote that
        repository's own modules only. Another repository resolves the same
        dotted name inside its own tier, so it never binds this declaration.

        Returns:
            The producer first, followed by every other project when public.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeCore as Part

        return Part.binding_projects(producer, projects, declaration)

    @staticmethod
    def import_project_roots(
        source_root: Path,
        *,
        include_consumers: bool = False,
    ) -> tuple[Path, ...]:
        """Resolve the declared source graph containing one import consumer.

        Returns:
            The containing workspace and its checked-out members, or the
            standalone root. A declared submodule that is not checked out has
            no source, so it is not a member.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeCore as Part

        return Part.import_project_roots(
            source_root, include_consumers=include_consumers
        )

    @staticmethod
    def init_rope_project(repository_root: Path) -> t.Infra.RopeProject:
        """Create a project-scoped Rope session with no disk artifacts.

        Returns:
            The resulting ``t.Infra.RopeProject``.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeCore as Part

        return Part.init_rope_project(repository_root)

    @staticmethod
    def open_import_project(
        source_root: Path,
    ) -> AbstractContextManager[t.Infra.RopeProject]:
        """Open the native project of the repository that owns ``source_root``.

        One native project per repository (ADR-028 Decision 17): the project is
        rooted at the owning repository, and every other repository of the
        declared graph resolves through Rope's native ``python_path`` as a
        provider. A workspace member, a separate workspace and a standalone
        repository are opened the same way. Invalid workspace declarations
        propagate from the declaration reader.

        Returns:
            The owning repository's native project.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeCore as Part

        return Part.open_import_project(source_root)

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
            Each ``t.Infra.RopeProject``.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeCore as Part

        return Part.open_project(
            repository_root,
            project_roots=project_roots,
            consumer_root=consumer_root,
            fscommands=fscommands,
        )

    @staticmethod
    def validate_consumer_roots(roots: tuple[Path, ...]) -> p.Result[bool]:
        """Require existing absolute checkouts before resolving production reads.

        Returns:
            Acceptance or the consumer selection failure.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeCore as Part

        return Part.validate_consumer_roots(roots)

    @staticmethod
    def workspace_overlay_project(
        root: Path,
        project_roots: tuple[Path, ...],
        *,
        declared_files: tuple[p.Infra.CodegenFilePlan, ...] = (),
        additional_source_folders: tuple[str, ...] = (),
    ) -> AbstractContextManager[p.Infra.RopeProject]:
        """Open the native source engine project that reads planned sources first.

        The live project elects the source folders, extension modules and
        Python path once; the returned project reads the declared plans before
        the live tree through the same native resolver.

        Returns:
            The overlaid native project.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeCore as Part

        return Part.workspace_overlay_project(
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

        Rope returns definition line numbers but not the column for many ``PyName``
        variants. Using ``str.find(symbol)`` is incorrect because it can match a
        substring inside another token or keyword, e.g. ``except ... as e``.
        This helper resolves the first exact identifier token equal to ``symbol``
        on the reported line for lexical callers. Inventory callers supply the
        binding: candidate tokens are resolved by Rope and compared to that exact
        binding. When a line also reads the same binding, Rope's source index
        identifies its unique write; multiple writes remain ambiguous.

        Returns:
            The absolute offset of one exact identifier token on a line.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeCorePyModule as Part,
        )

        return Part.find_identifier_offset_in_lines(
            lines, line=line, symbol=symbol, pyname=pyname
        )

    @staticmethod
    def package_initializer(
        rope_project: t.Infra.RopeProject,
        package: str,
    ) -> t.Infra.RopeSourceModule | None:
        """Elect a package's source initializer without executing it.

        The project's module finder elects the package folder, searching the
        project's source folders before its python path, and the initializer
        is parsed through the project's own view.

        Returns:
            The source initializer, or ``None`` when ``package`` is not a
            package with an initializer on the project's search path.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeCorePyModule as Part,
        )

        return Part.package_initializer(rope_project, package)

    @staticmethod
    def resolvable_module_resource(resource: t.Infra.RopeResource) -> bool:
        """Whether the resource can own a Python module for rope's resolver.

        A plain data directory (no ``__init__.py``, no sibling source module)
        owns no module: rope's ``find_module`` still reports it, and handing
        it to ``resolve_pymodule`` would fail loud on a non-PyModule.

        Returns:
            The resulting ``bool``.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeCorePyModule as Part,
        )

        return Part.resolvable_module_resource(resource)

    @staticmethod
    def resolve_module_imports(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeResource,
    ) -> t.Infra.RopeModuleImports:
        """Resolve the module import table, raising when rope cannot build it.

        Returns:
            The resulting ``t.Infra.RopeModuleImports``.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeCorePyModule as Part,
        )

        return Part.resolve_module_imports(rope_project, resource)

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

        A sibling source module takes precedence over an uninitialized data
        directory; an initialized package retains precedence over that module.

        Returns:
            The resulting ``t.Infra.RopeParsedModule``.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeCorePyModule as Part,
        )

        return Part.resolve_pymodule(rope_project, resource)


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
            The resulting ``t.Infra.RopeFile | None``.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeCoreResources as Part,
        )

        return Part.fetch_python_resource(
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

        Every yielded resource passed the ``file_resource`` predicate, so the
        element contract is the file shape with content access, not the wider
        file-or-folder resource. Authenticated projects elect scoped candidate
        sources before constructing resources for unrelated directory entries.

        Returns:
            The project's elected native Python file resources.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeCoreResources as Part,
        )

        return Part.python_resources(rope_project)

    @staticmethod
    def resolve_resource_from_path(
        rope_project: t.Infra.RopeProject,
        file_path: Path,
    ) -> t.Infra.RopeFile | None:
        """Return rope File for a filesystem Path, or None if outside project.

        ``None`` is the documented "unresolvable" outcome: the path sits
        outside the project root or does not exist on disk. Rope failures
        (resource/type contract bugs) are never converted; they escape.

        Returns:
            Rope File for a filesystem Path, or None if outside project.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeCoreResources as Part,
        )

        return Part.resolve_resource_from_path(rope_project, file_path)

    @staticmethod
    def resource_file_path(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeResource,
    ) -> Path | None:
        """Resolve one Rope resource back to an absolute filesystem path.

        Returns:
            The resulting ``Path | None``.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeCoreResources as Part,
        )

        return Part.resource_file_path(rope_project, resource)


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

        Returns:
            The full top-level def/class block named ``name``, decorators included.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeHelpers as Part

        return Part.extract_definition(source, name, kind=kind)

    @staticmethod
    def statement_line_span(statement: ast.stmt) -> tuple[int, int]:
        """Return the 1-based inclusive line span of one statement, decorators included.

        Returns:
            The 1-based inclusive line span of one statement, decorators included.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeHelpers as Part

        return Part.statement_line_span(statement)

    @staticmethod
    def top_level_definition_span(
        source: str,
        name: str,
        *,
        kind: str,
    ) -> tuple[int, int] | None:
        """Return the line span of the top-level ``kind`` definition named ``name``.

        Returns:
            The line span of the top-level ``kind`` definition named ``name``.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeHelpers as Part

        return Part.top_level_definition_span(source, name, kind=kind)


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
            The resulting ``str | None``.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeImports as Part

        return Part.add_import(rope_project, resource, from_module, names, apply=apply)

    @staticmethod
    def align_module_imports(
        *,
        rope_project: t.Infra.RopeProject,
        repository_root: Path,
        index: p.Infra.RopeWorkspaceIndex,
    ) -> p.Result[tuple[p.Infra.CodegenFilePlan, ...]]:
        """Plan absolute-form rewrites for every relative from-import.

        Package initializers are generated and render their own imports, so
        only authored modules are planned.

        Returns:
            The resulting ``p.Result[tuple[p.Infra.CodegenFilePlan, ...]]``.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeImports as Part

        return Part.align_module_imports(
            rope_project=rope_project, repository_root=repository_root, index=index
        )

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
            The resulting ``Sequence[t.Infra.RopeLocation]``.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeImports as Part

        return Part.find_occurrences(
            rope_project, resource, offset, resources=resources, options=options
        )

    @staticmethod
    def import_statement_module_name(
        import_statement: t.Infra.RopeImportStatement,
    ) -> str | None:
        """Return the declared module name, preserving relative import depth.

        Returns:
            The declared module name, preserving relative import depth.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeImports as Part

        return Part.import_statement_module_name(import_statement)

    @staticmethod
    def import_statement_names_and_aliases(
        import_statement: t.Infra.RopeImportStatement,
    ) -> Sequence[tuple[str, str | None]]:
        """Return validated imported-name pairs from one Rope import statement.

        Returns:
            Validated imported-name pairs from one Rope import statement.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeImports as Part

        return Part.import_statement_names_and_aliases(import_statement)

    @staticmethod
    def import_statements(
        module_imports: t.Infra.RopeModuleImports,
    ) -> Sequence[t.Infra.RopeImportStatement]:
        """Return validated Rope import statements from one module import collection.

        Returns:
            Validated Rope import statements from one module import collection.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeImports as Part

        return Part.import_statements(module_imports)

    @staticmethod
    def imported_module_paths(
        module_imports: t.Infra.RopeModuleImports,
        *,
        current_package: str = "",
    ) -> Sequence[str]:
        """Return runtime import targets represented by a Rope module import set.

        Returns:
            Runtime import targets represented by a Rope module import set.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeImports as Part

        return Part.imported_module_paths(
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

        The workspace name index already narrows the candidate module set to
        files that contain ``name`` textually. This helper converts that cheap
        index into concrete Rope resources so callers can still rely on Rope's
        semantic identity checks without scanning the full project, keeping the
        removal-planning resource set: package reexports stay excluded and the
        candidates narrow to the import dependents when targets are given.

        Returns:
            The resulting ``tuple[t.Infra.RopeResource, ...]``.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeImports as Part

        return Part.indexed_search_resources(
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

        Report-only callers index every surface, so ``__init__`` reexports stay
        admissible and the candidate set is not narrowed to import dependents.

        Returns:
            The resulting ``tuple[t.Infra.RopeResource, ...]``.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeImports as Part

        return Part.indexed_surface_search_resources(
            rope_workspace,
            resource=resource,
            name=name,
            definition_path=definition_path,
        )

    @staticmethod
    def location_file_path(location: t.Infra.RopeLocation) -> Path | None:
        """Resolve one Rope occurrence back to an absolute file path.

        Returns:
            The resulting ``Path | None``.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeImports as Part

        return Part.location_file_path(location)

    @staticmethod
    def normalize_imports(
        rope_project: t.Infra.RopeProject,
        *,
        file_paths: Sequence[Path],
        preserve_canonical_aliases: bool = False,
    ) -> p.Result[bool]:
        """Normalize imports with Ruff and preserve semantic facade references.

        Ruff owns removal and ordering because it understands quoted typing
        expressions, including cast arguments. Rope's unused-import pass drops
        imports used only in those expressions before Ruff can inspect them.
        Rope still resolves canonical aliases when their preservation is requested.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeImports as Part

        return Part.normalize_imports(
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

        ``r.ok(True)`` when rope produced a non-empty change set; the
        change is applied when ``apply`` is set. ``r.ok(False)`` when
        rope produced no changes (already organised). ``r.fail(reason)``
        when rope raised a refactoring/resource/type error.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeImports as Part

        return Part.organize_imports(rope_project, resource, apply=apply)

    @staticmethod
    def package_root_import_owner(project_root: Path, source_module: str) -> str | None:
        """Resolve an own-package target; foreign-package findings stay residue.

        Returns:
            The declared project package or no owned relocation target.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeImports as Part

        return Part.package_root_import_owner(project_root, source_module)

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
            Candidate source, or an admission refusal before any resource write.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeImports as Part

        return Part.plan_from_import_aliases(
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

        The project declaration owns the target. Rope owns import bindings and
        aliases; foreign-package findings remain unmodified residue.

        Returns:
            A typed source edit, no-op, or an explicit resource/ownership failure.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeImports as Part

        return Part.plan_package_root_import(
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
            The resulting ``str | None``.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeImports as Part

        return Part.remove_import_names(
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

        The parsed import nodes cover every lexical scope and exclude strings
        and comments. Rope's native factories own the resulting records without
        reparsing declarations or inferring occurrences to inventory them.

        Args:
            project: The Rope project instance.
            source: The source code to analyze.
            resource: The source owner, including for projected source bytes.

        Returns:
            A tuple of Rope import statements found in the source.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeImports as Part

        return Part.source_import_statements(project, source, resource=resource)

    @staticmethod
    def source_import_targets(
        project: p.Infra.RopeProject,
        source: str,
        *,
        resource: p.Infra.RopeResource | None = None,
    ) -> tuple[tuple[str | None, Sequence[str]], ...]:
        """Collect each declared import's module and imported names in order.

        The optional resource identifies the owner; the supplied source remains
        authoritative even when its planned bytes differ from the physical file.

        Returns:
            One ``(module, names)`` pair per import statement; ``module`` keeps
            its relative dots and is ``None`` for a plain ``import``.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeImports as Part

        return Part.source_import_targets(project, source, resource=resource)


class _FlextInfraUtilitiesRopeInline:
    """Calls to ``FlextInfraUtilitiesRopeInline``."""

    @staticmethod
    def inline_function(
        project: p.Infra.RopeProject,
        resource: p.Infra.RopeResource,
        offset: int,
    ) -> p.Result[Mapping[Path, str]]:
        """Inline one function declaration and every call, natively.

        Rope owns the rewrite: it replaces each call with the body bound to the
        call's arguments and removes the declaration. The caller keeps the
        admission proof (only sites whose arguments an inline cannot duplicate)
        and validates the resulting sources through its gates.

        Returns:
            Changed sources by real path, or Rope's original refusal.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeInline as Part

        return Part.inline_function(project, resource, offset)


class _FlextInfraUtilitiesRopeInventory:
    """Calls to ``FlextInfraUtilitiesRopeInventory``."""

    @staticmethod
    def constant_bindings(
        pymodule: t.Infra.RopePyModule,
    ) -> frozenset[tuple[int, str]]:
        """Recognize immutable declarations by typing identity, independent of case.

        Returns:
            Definition line and name pairs proven by native Rope matches.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeInventory as Part,
        )

        return Part.constant_bindings(pymodule)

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

        Finding references searches the whole workspace once per object, so a
        caller that reads the references of some kinds names them; ``None``
        asks for every kind.

        Returns:
            All same-file defined objects for one workspace module.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeInventory as Part,
        )

        return Part.objects(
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
            The resulting command value.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeMissingImports as Part,
        )

        return Part.execute(request)

    @staticmethod
    def repair(repository_root: Path, *, apply: bool = False) -> list[dict[str, str]]:
        """Repair F821 findings in one repository.

        Returns:
            One record per repaired name.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeMissingImports as Part,
        )

        return Part.repair(repository_root, apply=apply)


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

        ADR-028 Decision 10 forbids a name reached through a package or module
        object (``pkg.Name``) and a name imported from a module path. ``route``
        elects the package and name for one ``(owner, name)`` read.

        Returns:
            The candidate text and the line and reason of each read that no
            route can bind.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeModulePatch as Part,
        )

        return Part.bind_published_names(module, source, route=route)

    @staticmethod
    def candidate_module(
        module: p.Infra.RopeSourceModule, source: str
    ) -> AbstractContextManager[p.Infra.RopeSourceModule]:
        """Retain the complete candidate while binding one changed module.

        Returns:
            Each ``p.Infra.RopeSourceModule``.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeModulePatch as Part,
        )

        return Part.candidate_module(module, source)

    @staticmethod
    def ensure_from_import(
        source_module: p.Infra.RopeSourceModule, *, module: str, name: str
    ) -> str:
        """Delegate insertion and binding reuse to the native import manager.

        Returns:
            The resulting ``str``.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeModulePatch as Part,
        )

        return Part.ensure_from_import(source_module, module=module, name=name)

    @staticmethod
    def facade_letter_names_at(
        project: p.Infra.RopeProject, path: Path
    ) -> frozenset[str]:
        """Read published class aliases through their native bindings.

        Returns:
            The resulting ``frozenset[str]``.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeModulePatch as Part,
        )

        return Part.facade_letter_names_at(project, path)

    @staticmethod
    def prune_released_imports(
        original: p.Infra.RopeSourceModule,
        updated: str,
        *,
        retired: AbstractSet[str] = frozenset(),
    ) -> str:
        """Remove only the imports whose last reference an edit removed.

        A typing guard that imports nothing but released names goes whole, and
        with it the last reference to the name it tests.

        Returns:
            Rope's rewritten module, preserving previously unused imports.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeModulePatch as Part,
        )

        return Part.prune_released_imports(original, updated, retired=retired)

    @staticmethod
    def remove_runtime_alias_export(
        module: p.Infra.RopeSourceModule, *, alias: str
    ) -> str:
        """Remove one explicit alias through native export metadata.

        Returns:
            The resulting ``str``.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeModulePatch as Part,
        )

        return Part.remove_runtime_alias_export(module, alias=alias)

    @staticmethod
    def rewrite_all_declaration(
        module: p.Infra.RopeSourceModule, *, names: list[str]
    ) -> str:
        """Replace a unique literal export declaration by native source region.

        Returns:
            The resulting ``str``.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeModulePatch as Part,
        )

        return Part.rewrite_all_declaration(module, names=names)

    @staticmethod
    def runtime_alias_bindings(
        module: p.Infra.RopeSourceModule, *, alias: str
    ) -> tuple[p.Infra.RopeSourceAssignmentLayout, ...]:
        """Return direct assignments without inferring unrelated values."""
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeModulePatch as Part,
        )

        return Part.runtime_alias_bindings(module, alias=alias)

    @staticmethod
    def statement_removal(
        module: p.Infra.RopeSourceModule, statement: ast.stmt, *, text: str = ""
    ) -> p.Infra.SourceRewrite:
        """Replace whole lines of one statement with its decorators and comments.

        A comment belongs to the statement it sits on, without a blank between.

        Returns:
            The edit in Rope's own line coordinates.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeModulePatch as Part,
        )

        return Part.statement_removal(module, statement, text=text)

    @staticmethod
    def strip_type_checking_scaffold(module: p.Infra.RopeSourceModule) -> p.Result[str]:
        """Retire empty typing guards through native semantic restructuring.

        Returns:
            The native candidate text on the existing typed result boundary.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeModulePatch as Part,
        )

        return Part.strip_type_checking_scaffold(module)

    @staticmethod
    def unalias_own_package_imports(
        module: p.Infra.RopeSourceModule,
        *,
        package: str,
        source: str | None = None,
    ) -> p.Result[str]:
        """Plan imported bindings with expected refusals on the result boundary.

        ``source`` is the candidate text to canonicalize; omitted, it is the
        module's own current text on disk.

        Returns:
            Native candidate text, or a typed binding-collision/no-change refusal.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeModulePatch as Part,
        )

        return Part.unalias_own_package_imports(module, package=package, source=source)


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
            Exact literal edits, or refusal before the rename is published.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeMovePublication as Part,
        )

        return Part.class_rename_publication_edits(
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
            Exact literal edits or the original typed publication refusal.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeMovePublication as Part,
        )

        return Part.module_move_literal_edits(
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

        Rope move owns executable imports. Native binding metadata selects only
        the canonical installer and optional native MappingProxyType wrapper.
        Literal changes
        preserve keys, attributes, comments and all unrelated source bytes.

        Returns:
            Candidate source or the original typed publication refusal.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeMovePublication as Part,
        )

        return Part.rewrite_module_move_publications(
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
            Class names mapped to their first base name and logical line.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopePydantic as Part

        return Part.class_facts(workspace, path)

    @staticmethod
    def field_facts(
        workspace: p.Infra.RopeWorkspaceDsl,
        path: Path,
    ) -> Iterator[t.Infra.PydanticFieldFact]:
        """Serve every annotated class field as a native fact.

        Returns:
            Owner class, field name, annotation text and whether the field
            metadata declares a description.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopePydantic as Part

        return Part.field_facts(workspace, path)

    @staticmethod
    def literals(
        workspace: p.Infra.RopeWorkspaceDsl,
        path: Path,
    ) -> Iterator[t.Infra.PydanticLiteralFact]:
        """Serve every ``Literal`` annotation of one module as native facts.

        Returns:
            Owner name, values, classification and line per annotation.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopePydantic as Part

        return Part.literals(workspace, path)

    @staticmethod
    def member_map(node: t.Infra.RopeAstNode) -> Mapping[str, str]:
        """Flatten one module's declared members to name -> annotation text.

        Returns:
            Every nested class member, prefixed by its owning class name.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopePydantic as Part

        return Part.member_map(node)

    @staticmethod
    def model_rebuild_calls(
        workspace: p.Infra.RopeWorkspaceDsl,
        path: Path,
    ) -> Iterator[t.Infra.PydanticRebuildFact]:
        """Serve every ``model_rebuild`` call of one module as native facts.

        Returns:
            The called rebuild target and its logical line per call.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopePydantic as Part

        return Part.model_rebuild_calls(workspace, path)

    @staticmethod
    def module_from_text(source: str, filename: str) -> t.Infra.RopeAstNode:
        """Parse one in-memory module text inside the Rope family owner.

        Returns:
            The parsed module node.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopePydantic as Part

        return Part.module_from_text(source, filename)

    @staticmethod
    def preset_names() -> frozenset[str]:
        """Read preset identities from the live model facade.

        Returns:
            Every public ``m`` class that is a concrete Pydantic model.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopePydantic as Part

        return Part.preset_names()

    @staticmethod
    def tier(path: Path) -> str:
        """Resolve the facade tier letter of one source path.

        Returns:
            The tier letter, or an empty string outside a family directory.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopePydantic as Part

        return Part.tier(path)


class _FlextInfraUtilitiesRopeRuntimeAliasIndices:
    """Calls to ``FlextInfraUtilitiesRopeRuntimeAliasIndices``."""

    @staticmethod
    def annotation_alias_context() -> AbstractContextManager[None]:
        """Bind native alias identities to one candidate epoch, including nesting.

        Returns:
            A fresh index discarded even when the source pass raises.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModules as Part,
        )

        return Part.annotation_alias_context()

    @staticmethod
    def invalidate_annotation_alias_indices() -> None:
        """Discard lexical conclusions when the candidate's native resolver changes."""
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModules as Part,
        )

        Part.invalidate_annotation_alias_indices()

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

        ``install_lazy_exports`` accepts both a provider string and an explicit
        ``(provider, attribute)`` pair. An empty attribute elects the module
        itself. The same typed binding feeds source and upstream resolution;
        module-only consumers derive their projection from these bindings.
        The owning project supplies native import identities even when the
        initializer is parsed from proposed source rather than a live module.

        Returns:
            The absolute provider and exact attribute of every declared export.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModules as Part,
        )

        return Part.resolve_lazy_export_bindings(
            module, path, source, project=project, pymodule=pymodule
        )


class _FlextInfraUtilitiesRopeRuntimeBase:
    """Calls to ``FlextInfraUtilitiesRopeRuntimeBase``."""

    @staticmethod
    def exception_type(module_name: str, attribute: str) -> type[BaseException]:
        """Load one Rope exception class by module and name.

        Returns:
            The native exception class.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeBase as Part,
        )

        return Part.exception_type(module_name, attribute)

    @staticmethod
    def import_organizer(
        rope_project: t.Infra.RopeProject,
    ) -> p.Infra.RopeImportOrganizer:
        """Open Rope's import organizer for one project.

        Returns:
            The native organizer.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeBase as Part,
        )

        return Part.import_organizer(rope_project)

    @staticmethod
    def require_class_object(
        value: p.AttributeProbe,
        label: str = "native Rope class",
    ) -> p.Infra.RopeClassObject:
        """Admit the actual SDK class and its consumed superclass capability.

        Returns:
            The original native class by reference.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeBase as Part,
        )

        return Part.require_class_object(value, label)

    @staticmethod
    def require_named_object(
        value: p.AttributeProbe, label: str
    ) -> p.Infra.RopeNamedObject:
        """Admit name queries only on actual native class, function or module owners.

        Returns:
            The original named native object by reference.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeBase as Part,
        )

        return Part.require_named_object(value, label)

    @staticmethod
    def require_semantic_module(value: p.AttributeProbe) -> p.Infra.RopeSemanticModule:
        """Admit a fetched native builtin, package, or source semantic module.

        Returns:
            The original module exposing the native semantic capability.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeBase as Part,
        )

        return Part.require_semantic_module(value)

    @staticmethod
    def require_source_object(
        value: p.AttributeProbe,
        label: str = "native source definition",
    ) -> p.Infra.RopeSourceObject:
        """Admit source and scope capabilities only on native Python definitions.

        Returns:
            The original native definition by reference.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeBase as Part,
        )

        return Part.require_source_object(value, label)

    @staticmethod
    def rope_error_types() -> tuple[type[BaseException], ...]:
        """Return the generic Rope exception boundary.

        Returns:
            The generic Rope exception boundary.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeBase as Part,
        )

        return Part.rope_error_types()

    @staticmethod
    def rope_syntax_errors() -> tuple[type[BaseException], ...]:
        """Return exceptions that signal unparseable Python source.

        Returns:
            Exceptions that signal unparseable Python source.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeBase as Part,
        )

        return Part.rope_syntax_errors()

    @staticmethod
    def rope_unresolved_error_types() -> tuple[type[BaseException], ...]:
        """Return Rope exceptions for statically unresolved modules or attributes.

        Returns:
            Rope exceptions raised when a native lookup resolves nothing.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeBase as Part,
        )

        return Part.rope_unresolved_error_types()

    @staticmethod
    def runtime_callable(
        module_name: str,
        attribute: str,
    ) -> Callable[..., p.AttributeProbe]:
        """Load one Rope callable by module and name.

        Returns:
            The native callable.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeBase as Part,
        )

        return Part.runtime_callable(module_name, attribute)

    @staticmethod
    def runtime_errors() -> tuple[type[BaseException], ...]:
        """Return recoverable exceptions raised by Rope operations.

        Returns:
            Recoverable exceptions raised by Rope operations.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeBase as Part,
        )

        return Part.runtime_errors()

    @staticmethod
    def runtime_type(module_name: str, attribute: str) -> type[p.AttributeProbe]:
        """Load one Rope class by module and name.

        Returns:
            The native class.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeBase as Part,
        )

        return Part.runtime_type(module_name, attribute)

    @staticmethod
    def semantic_capture_region(
        module: p.Infra.RopePyModule,
        match: p.Infra.RopeContractMatch,
        name: str,
    ) -> tuple[int, int]:
        """Resolve a native scalar capture through the SDK's public region API.

        Returns:
            The capture's exact half-open source region.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeBase as Part,
        )

        return Part.semantic_capture_region(module, match, name)

    @staticmethod
    def semantic_module(value: p.AttributeProbe) -> TypeIs[p.Infra.RopeSemanticModule]:
        """Admit module attributes only on the SDK's native module lineage.

        Returns:
            Whether the native module exposes its complete semantic interface.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeBase as Part,
        )

        return Part.semantic_module(value)

    @staticmethod
    def source_declaration_region(
        module: p.Infra.RopeSourceModule,
        node: p.Infra.RopeAstNode,
    ) -> tuple[int, int]:
        """Read an opaque native node's exact region through its SDK index.

        Returns:
            The original inclusive/exclusive character offsets.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeBase as Part,
        )

        return Part.source_declaration_region(module, node)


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

        Native keyword labels remain available to the occurrence consumer.

        Returns:
            The native finder with the declared occurrence policies.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeMatching as Part,
        )

        return Part.create_occurrence_finder(
            rope_project, name, pyname, imports=imports, options=options
        )

    @staticmethod
    def lexical_occurrence_finder(
        project: p.Infra.RopeProject, name: str
    ) -> p.Infra.RopeOccurrenceFinder:
        """Find native lexical occurrences without last-binding inference.

        Args:
            project: The Rope project in which to search for occurrences.
            name: The name of the variable or function to find occurrences for.

        Returns:
            The native finder for occurrences of the specified name.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeMatching as Part,
        )

        return Part.lexical_occurrence_finder(project, name)

    @staticmethod
    def native_call_parameters(
        source: str, primary: tuple[int, int]
    ) -> tuple[Sequence[str], Sequence[tuple[str, str]]] | None:
        """Read an authored call's argument shape through native Rope Worder.

        Returns:
            Native call arguments, or None when the position is not a callee.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeMatching as Part,
        )

        return Part.native_call_parameters(source, primary)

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
            Whether any declared alternative admits the original captured node.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeMatching as Part,
        )

        return Part.semantic_capture(project, module, captured, constraints, name=name)

    @staticmethod
    def semantic_finder(
        module: p.Infra.RopePyModule,
        *,
        arguments: Mapping[str, str] | None = None,
    ) -> p.Infra.RopeSimilarFinder:
        """Create a native matcher for one immutable module and binding context.

        Rope caches matches by pattern text. A reused pattern must retain its
        identity arguments; distinct bindings require distinct wildcard names.
        Explicit arguments opt into reuse within the active immutable pass;
        callers that omit them receive a fresh matcher.

        Returns:
            Rope's identity-aware matcher for the supplied module.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeMatching as Part,
        )

        return Part.semantic_finder(module, arguments=arguments)

    @staticmethod
    def semantic_matching_context() -> AbstractContextManager[None]:
        """Retain native matchers only within one immutable semantic pass.

        Returns:
            A context whose native matcher caches cannot escape to another epoch.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeMatching as Part,
        )

        return Part.semantic_matching_context()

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
            Matched character ranges from the module's immutable source snapshot.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeMatching as Part,
        )

        return Part.semantic_regions(
            module, pattern, arguments=arguments, start=start, end=end
        )

    @staticmethod
    def word_call_regions(
        source: str, region: tuple[int, int]
    ) -> Sequence[tuple[int, int]]:
        """Collect native call facts using one Rope word finder for the region.

        Returns:
            Distinct called-word regions, with strings and comments ignored.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeMatching as Part,
        )

        return Part.word_call_regions(source, region)

    @staticmethod
    def word_finder(source: str) -> p.Infra.RopeWorder:
        """Bind the native word query contract at the SDK boundary.

        Returns:
            The typed query for this source.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeMatching as Part,
        )

        return Part.word_finder(source)

    @staticmethod
    def word_is_function_call(source: str, offset: int) -> bool:
        """Return Rope's syntactic call fact for the primary at ``offset``.

        Returns:
            Rope's syntactic call fact for the primary at ``offset``.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeMatching as Part,
        )

        return Part.word_is_function_call(source, offset)

    @staticmethod
    def word_primary_range(source: str, offset: int) -> tuple[int, int]:
        """Locate the dotted expression that holds a source offset.

        Returns:
            The start and end offsets of the expression.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeMatching as Part,
        )

        return Part.word_primary_range(source, offset)


class _FlextInfraUtilitiesRopeRuntimeModuleQueries:
    """Calls to ``FlextInfraUtilitiesRopeRuntimeModuleQueries``."""

    @staticmethod
    def concrete_data_class(candidate: p.Infra.RopePyObject | None) -> bool:
        """Distinguish a native concrete data constraint from a class constraint.

        Returns:
            Whether native class metadata excludes universal and metaclass types.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModuleQueries as Part,
        )

        return Part.concrete_data_class(candidate)

    @staticmethod
    def definition_location(
        binding: t.Infra.RopePyName,
    ) -> tuple[t.Infra.RopeParsedModule | None, int | None]:
        """Read native definition metadata, including annotation-only bindings.

        Returns:
            The original supplier and first assignment's logical declaration line.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModuleQueries as Part,
        )

        return Part.definition_location(binding)

    @staticmethod
    def extension_module_names(project: p.Infra.RopeProject) -> t.StrTuple:
        """Read native extension names through their validated structural boundary.

        Returns:
            The exact elected extension names in deterministic order.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModuleQueries as Part,
        )

        return Part.extension_module_names(project)

    @staticmethod
    def from_import(
        module_name: str,
        level: int,
        names_and_aliases: Sequence[tuple[str, str | None]],
    ) -> t.Infra.RopeFromImport:
        """Build the native relative or absolute from-import record.

        Returns:
            The native import record for the supplied module and bindings.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModuleQueries as Part,
        )

        return Part.from_import(module_name, level, names_and_aliases)

    @staticmethod
    def import_statement(
        import_info: p.Infra.RopeImportInfo,
        start_line: int,
        end_line: int,
        source: str,
    ) -> p.Infra.RopeImportStatement:
        """Construct a native statement from an authenticated Rope AST span.

        Returns:
            The native import statement with its original source coordinates.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModuleQueries as Part,
        )

        return Part.import_statement(import_info, start_line, end_line, source)

    @staticmethod
    def imported_module_resource(
        project: p.Infra.RopeProject,
        binding: p.Infra.RopeImportedName,
    ) -> p.Infra.RopeResource:
        """Resolve a declared import through its native Rope resource identity.

        Returns:
            The exact file or package resource declared by the import.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModuleQueries as Part,
        )

        return Part.imported_module_resource(project, binding)

    @staticmethod
    def native_class(
        native: p.Infra.NativeClassMetadata,
    ) -> t.Infra.RopePyObject:
        """Wrap an observed native class without requiring a module export.

        Returns:
            Rope's class object retaining the exact native identity.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModuleQueries as Part,
        )

        return Part.native_class(native)

    @staticmethod
    def native_class_primary_base(
        native: p.Infra.NativeClassMetadata,
    ) -> t.Infra.RopePyObject:
        """Resolve the native type descriptor, not an inherited class member.

        Returns:
            Rope's wrapper retaining the observed primary base identity.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModuleQueries as Part,
        )

        return Part.native_class_primary_base(native)

    @staticmethod
    def native_election(project: p.Infra.RopeProject) -> p.Infra.RopeProjectElection:
        """Capture the installed native resolver's elected source identities.

        Returns:
            The original source, extension and interpreter search election.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModuleQueries as Part,
        )

        return Part.native_election(project)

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

        ``extension_modules`` declares the compiled modules directly; when
        omitted the project derives them from the installed distributions.

        ``filter_lists`` carries the Rope filter sequences in order:
        ignored resources, source folders. The project itself declares the
        interpreter's sourceless stdlib modules. An injected filesystem owns
        the first constructor reads; otherwise native file commands remain the
        default, with FLEXT retaining publication ownership.

        Returns:
            The resulting ``t.Infra.RopeProject``.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModuleQueries as Part,
        )

        return Part.new_project(
            root,
            save_objectdb=save_objectdb,
            filter_lists=filter_lists,
            fscommands=fscommands,
            extension_modules=extension_modules,
        )

    @staticmethod
    def normal_import(
        names_and_aliases: Sequence[tuple[str, str | None]],
    ) -> t.Infra.RopeNormalImport:
        """Build Rope's native plain ``import`` record.

        Returns:
            The native ``NormalImport`` for the given names.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModuleQueries as Part,
        )

        return Part.normal_import(names_and_aliases)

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
            The overlaid project admitted at its project contract; the caller
            owns closing it.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModuleQueries as Part,
        )

        return Part.planned_project(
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
            The native core retained by the project.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModuleQueries as Part,
        )

        return Part.project_core(project)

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
            The native locations.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModuleQueries as Part,
        )

        return Part.runtime_find_occurrences(
            rope_project, resource, offset, resources=resources, options=options
        )

    @staticmethod
    def snapshot_project(
        project: p.Infra.RopeProject,
        sources: Mapping[Path, str],
        *,
        declared_files: tuple[p.Infra.CodegenFilePlan, ...] = (),
    ) -> p.Infra.RopeProject:
        """Open a Rope view of the live tree with proposed sources overlaid.

        ``sources`` are authoritative; ``declared_files`` contribute only the
        paths ``sources`` does not name.

        Returns:
            The overlaid project; the caller owns closing it.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModuleQueries as Part,
        )

        return Part.snapshot_project(project, sources, declared_files=declared_files)

    @staticmethod
    def source_import_binding(
        binding: p.Infra.RopePyName,
    ) -> p.Infra.RopePyName | None:
        """Follow native imported names to their declaring source binding.

        Returns:
            The declared binding, or None for an unresolved or cyclic import.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModuleQueries as Part,
        )

        return Part.source_import_binding(binding)

    @staticmethod
    def source_offset(
        source: str, node: p.Infra.RopeAstNode, *, end: bool = False
    ) -> int:
        """Resolve Rope AST byte coordinates to a Python source offset.

        Returns:
            The source offset where the node starts, or where it ends.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModuleQueries as Part,
        )

        return Part.source_offset(source, node, end=end)


class _FlextInfraUtilitiesRopeRuntimeModules:
    """Calls to ``FlextInfraUtilitiesRopeRuntimeModules``."""

    @staticmethod
    def annotation_alias_definition(
        binding: p.Infra.RopePyName,
    ) -> tuple[ast.TypeAlias, p.Infra.RopeScope] | None:
        """Locate one native alias identity without evaluating its deferred value.

        Returns:
            The unique declaration and lexical scope, or None without native proof.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModules as Part,
        )

        return Part.annotation_alias_definition(binding)

    @staticmethod
    def annotation_assignment_outer_type(
        project: p.Infra.RopeProject,
        binding: p.Infra.RopePyName,
        *,
        path: tuple[int, ...] | None = None,
    ) -> tuple[p.Infra.RopePyName, bool] | None:
        """Resolve a native annotation identity and its value provenance.

        ``path`` selects a payload argument through the native declaration's
        Annotated and alias bindings; None retains its written outer identity.

        Returns:
            The native identity and RHS provenance, or None without proof.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModules as Part,
        )

        return Part.annotation_assignment_outer_type(project, binding, path=path)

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
            The native type identity, or None when no safe origin is proven.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModules as Part,
        )

        return Part.annotation_origin(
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

        Without a project the module resolves no import of another module.

        Returns:
            The native source module.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModules as Part,
        )

        return Part.build_string_module(rope_project, source, resource=resource)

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
            Whether its native return annotation excludes class identities.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModules as Part,
        )

        return Part.call_data_return_constraint(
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
            The proven native alias, or None for an ambiguous lexical binding.
            Kind queries may include value origins; binding queries retain them.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModules as Part,
        )

        return Part.class_assignment_binding(
            binding, visited=visited, classes_only=classes_only
        )

    @staticmethod
    def expression_name(
        scope: p.Infra.RopeScope, expression: str
    ) -> p.Infra.RopePyName | None:
        """Resolve a source expression through Rope's lexical evaluator.

        Returns:
            The resolved identity, or None when Rope cannot establish one.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModules as Part,
        )

        return Part.expression_name(scope, expression)

    @staticmethod
    def file_resource_at(
        rope_project: t.Infra.RopeProject, path: Path
    ) -> t.Infra.RopeFile:
        """Return the engine's file resource for one absolute source path.

        A path inside the project root is a project resource and follows its
        overlay; a path outside it is an external file the engine reads as is.

        Returns:
            The file resource of ``path``.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModules as Part,
        )

        return Part.file_resource_at(rope_project, path)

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

        ``name=None`` elects the module binding rather than a member binding.

        Returns:
            The resulting ``tuple[str, str]``.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModules as Part,
        )

        return Part.import_binding(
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
            Whether Rope's module import inventory proves runtime availability.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModules as Part,
        )

        return Part.imported_binding_precedes(project, module, name, offset)

    @staticmethod
    def imported_module_path(
        project: p.Infra.RopeProject,
        binding: p.Infra.RopeImportedName,
        *,
        resolved: MutableMapping[p.Infra.RopeImportedModule, Path] | None = None,
    ) -> Path:
        """Resolve import provenance through Rope without evaluating its target.

        Generated initializers may still await publication. Their content is
        not required to identify which module an authored import names.
        A caller may retain resolutions for the same native import objects
        within its source observation.

        Returns:
            The resulting ``Path``.

        A ``ValueError`` propagates from ``imported_module_resource`` when the
        imported module is unresolved or the import has no declared module
        location.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModules as Part,
        )

        return Part.imported_module_path(project, binding, resolved=resolved)

    @staticmethod
    def lexical_scope(scope: p.Infra.RopeScope, name: str) -> p.Infra.RopeScope | None:
        """Resolve lexical names without treating inherited members as locals.

        Returns:
            The native declaring scope, including global interpreter builtins.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModules as Part,
        )

        return Part.lexical_scope(scope, name)

    @staticmethod
    def module_imports_for_pymodule(
        rope_project: t.Infra.RopeProject,
        pymodule: t.Infra.RopeParsedModule,
    ) -> t.Infra.RopeModuleImports:
        """Read the import statements of one parsed module.

        Returns:
            The native import inventory of the module's source.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModules as Part,
        )

        return Part.module_imports_for_pymodule(rope_project, pymodule)

    @staticmethod
    def name_definition_resource_path(
        pymodule: t.Infra.RopeParsedModule,
        offset: int,
        *,
        expected_binding: p.Infra.RopePyName | None = None,
    ) -> str | None:
        """Resolve the defining module's on-disk path of the name at ``offset``.

        Imported chains (``ImportedName``/``ImportedModule``) resolve through
        to their foreign definition; a builtin, dynamic, or unresolvable name
        resolves to ``None`` so callers can refuse unsafe rewrites.
        When supplied, ``expected_binding`` must match through Rope's existing
        name-identity comparator before the defining path is returned.

        Returns:
            The resulting ``str | None``.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModules as Part,
        )

        return Part.name_definition_resource_path(
            pymodule, offset, expected_binding=expected_binding
        )

    @staticmethod
    def native_object_identity(value: p.Infra.RopePyObject) -> str:
        """Retain a native object's declaring module and complete scope path.

        Returns:
            The module and qualified path separated by ``::``, or an empty
            identity when the native object has no supported declaration.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModules as Part,
        )

        return Part.native_object_identity(value)

    @staticmethod
    def qualified_name(
        project: p.Infra.RopeProject,
        expression: str,
        *,
        module_name: str | None = None,
    ) -> p.Infra.RopePyName:
        """Resolve the same qualified identity grammar as Rope wildcards.

        Args:
            project: The Rope project instance.
            expression: The dotted expression representing the attribute path.
            module_name: Optional explicit module name to resolve the
                expression against.

        Returns:
            The declaration reached through the native module object graph.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModules as Part,
        )

        return Part.qualified_name(project, expression, module_name=module_name)

    @staticmethod
    def republished_name(name: p.Infra.RopePyName) -> p.Infra.RopePyName:
        """Name the identity a binding republishes.

        A native-export wrapper declaration denotes the value it wraps; every
        other binding denotes itself.

        Returns:
            The wrapped value's binding, or ``name`` itself.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModules as Part,
        )

        return Part.republished_name(name)

    @staticmethod
    def resolve_symbol(
        scope: p.Infra.RopeScope,
        expression: p.Infra.RopeAstNode | str,
    ) -> p.Infra.RopePyName | None:
        """Resolve native identifier syntax or a declared identifier route.

        Missing bindings retain their native absence. Hierarchy and integrity
        errors propagate to the caller's repository result boundary unchanged.

        Returns:
            The resulting ``p.Infra.RopePyName | None``.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModules as Part,
        )

        return Part.resolve_symbol(scope, expression)

    @staticmethod
    def same_name(
        expected: p.Infra.RopePyName,
        actual: p.Infra.RopePyName | None,
    ) -> bool:
        """Compare native builtin identity or Rope's imported-name identity.

        Returns:
            The resulting ``bool``.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModules as Part,
        )

        return Part.same_name(expected, actual)

    @staticmethod
    def scope_at(
        pymodule: p.Infra.RopeParsedModule,
        offset: int,
        *,
        declaration_line: int | None = None,
    ) -> p.Infra.RopeScope:
        """Return Rope's lexical scope for a source position.

        Returns:
            Rope's lexical scope for a source position.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeModules as Part,
        )

        return Part.scope_at(pymodule, offset, declaration_line=declaration_line)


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

        Imports use Rope's native identities, lazy exports use their literal
        installer route, class members use the captured C3 resolver, and the
        effective getter must be a builtin. Arbitrary descriptors refuse.

        Returns:
            Snapshot-bound evidence for every executed declaration attribute.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeRefactors as Part,
        )

        return Part.attribute_read_proofs(project, resource, function, resolver)

    @staticmethod
    def change_set_members(
        value: p.AttributeProbe,
        invalid_result: str,
    ) -> p.Result[Sequence[p.Infra.RopeChangeContents]]:
        """Validate a native content-change list once at the Rope SDK boundary.

        Returns:
            Typed content changes, or a failure for malformed lists or members.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeRefactors as Part,
        )

        return Part.change_set_members(value, invalid_result)

    @staticmethod
    def compiled_constant(source: str) -> p.Result[p.AttributeProbe]:
        """Read a primitive compiler constant without executing authored source.

        Returns:
            The resulting ``p.Result[p.AttributeProbe]``.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeRefactors as Part,
        )

        return Part.compiled_constant(source)

    @staticmethod
    def content_change(
        resource: p.Infra.RopeResource,
        source: str,
        rewrites: Sequence[p.Infra.SourceRewrite],
    ) -> p.Infra.RopeChangeContents:
        """Preview checked, disjoint edits through Rope's change machinery.

        Returns:
            The resulting ``p.Infra.RopeChangeContents``.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeRefactors as Part,
        )

        return Part.content_change(resource, source, rewrites)

    @staticmethod
    def create_move(
        rope_project: t.Infra.RopeProject,
        resource: t.Infra.RopeResource,
        offset: int | None,
    ) -> t.Infra.RopeMoveGlobal:
        """Open Rope's mover for the global declared at a source offset.

        Returns:
            The native mover.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeRefactors as Part,
        )

        return Part.create_move(rope_project, resource, offset)

    @staticmethod
    def ignored_regions(
        source: str,
    ) -> tuple[tuple[int, int, Mapping[str, str | None]], ...]:
        """Read complete literal and comment ranges from Rope's native lexer.

        Returns:
            The resulting ``tuple[tuple[int, int, Mapping[str, str |
                None]], ...]``.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeRefactors as Part,
        )

        return Part.ignored_regions(source)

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
            The SDK's unapplied content changes, with literal payloads untouched.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeRefactors as Part,
        )

        return Part.inline_variable_changes(
            project, resource, offset, resources=resources, remove=remove
        )

    @staticmethod
    def literal_string(source: str) -> str | None:
        """Decode native string escapes without evaluating source callbacks.

        Returns:
            The resulting ``str | None``.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeRefactors as Part,
        )

        return Part.literal_string(source)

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
            Native unapplied changes, or None for an already completed transfer.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeRefactors as Part,
        )

        return Part.method_transfer_changes(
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
            Native unapplied changes retaining the source binding's kind.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeRefactors as Part,
        )

        return Part.move_binding_changes(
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
            The native unapplied changes, preserving its first refusal.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeRefactors as Part,
        )

        return Part.move_class_changes(
            project, origin, origin_offset, destination, options=options
        )

    @staticmethod
    def preserved_receiver_reference_filter(
        project: p.Infra.RopeProject,
        public_routes: Sequence[tuple[str, str]],
    ) -> Callable[[p.Infra.RopeOccurrence], bool]:
        """Retain explicitly observed public receivers during native relocation.

        Returns:
            The occurrence predicate for references that may be rewritten.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeRefactors as Part,
        )

        return Part.preserved_receiver_reference_filter(project, public_routes)

    @staticmethod
    def reindent_source(source: str, amount: int) -> str:
        """Move source indentation while retaining every multiline literal value.

        Args:
            source: The source code whose indentation is to be adjusted.
            amount: Spaces to add or remove from each line's indentation.

        Returns:
            The source code with adjusted indentation.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeRefactors as Part,
        )

        return Part.reindent_source(source, amount)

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
            Native per-project changes, including module resource moves.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeRefactors as Part,
        )

        return Part.rename_all_changes(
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
            The native unapplied changes.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeRefactors as Part,
        )

        return Part.rename_changes(
            rope_project, resource, offset, new_name, options=options
        )

    @staticmethod
    def restructure_changes(
        rope_project: p.Infra.RopeProject,
        request: p.Infra.RopeRestructureRequest,
    ) -> p.Infra.RopeChangeSet:
        """Plan Rope 1.14 semantic changes without invoking Project.do.

        Args:
            rope_project: Native Rope project owning the restructured sources.
            request: Immutable native pattern, admission, and import policies.

        Returns:
            The resulting ``p.Infra.RopeChangeSet``.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeRefactors as Part,
        )

        return Part.restructure_changes(rope_project, request)

    @staticmethod
    def signature_addition_changes(
        project: p.Infra.RopeProject,
        addition: p.Infra.RopeSignatureAddition,
        paths: Sequence[Path],
    ) -> p.Infra.RopeChangeSet:
        """Propagate one required keyword through native declaration identities.

        Returns:
            Unapplied native changes over the captured consumer resources.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeRefactors as Part,
        )

        return Part.signature_addition_changes(project, addition, paths)

    @staticmethod
    def signature_removal_changes(
        project: p.Infra.RopeProject,
        removal: p.Infra.RopeSignatureRemoval,
        paths: Sequence[Path],
    ) -> p.Infra.RopeChangeSet | None:
        """Retire a body-free parameter through native signature propagation.

        Returns:
            Unapplied native changes, or None when the parameter is retired.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeRefactors as Part,
        )

        return Part.signature_removal_changes(project, removal, paths)

    @staticmethod
    def signature_replacement_changes(
        project: p.Infra.RopeProject,
        removal: p.Infra.RopeSignatureRemoval,
        paths: Sequence[Path],
    ) -> p.Infra.RopeChangeSet | None:
        """Replace exact parameter reads through native semantic restructuring.

        Returns:
            Unapplied native changes, or None when the parameter is retired.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeRefactors as Part,
        )

        return Part.signature_replacement_changes(project, removal, paths)

    @staticmethod
    def unwrap_class_rewrites(
        source: str,
        layout: p.Infra.ClassBlockLayout,
    ) -> tuple[p.Infra.SourceRewrite, ...]:
        """Remove one Rope-resolved header without changing literal payloads.

        The body statements own the dedent width and the wrapper docstring, so
        both derive from the logical facts instead of being passed alongside.

        Returns:
            The resulting ``tuple[p.Infra.SourceRewrite, ...],``.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeRefactors as Part,
        )

        return Part.unwrap_class_rewrites(source, layout)


class _FlextInfraUtilitiesRopeRuntimeScopes:
    """Calls to ``FlextInfraUtilitiesRopeRuntimeScopes``."""

    @staticmethod
    def native_occurrence(value: p.AttributeProbe) -> TypeGuard[p.Infra.RopeOccurrence]:
        """Admit occurrences through their native SDK identity.

        Returns:
            Whether the value belongs to Rope's occurrence implementation.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeTypes as Part,
        )

        return Part.native_occurrence(value)

    @staticmethod
    def native_scope(value: p.AttributeProbe) -> TypeGuard[p.Infra.RopeScope]:
        """Admit lexical scopes through their native SDK ancestry.

        Returns:
            Whether the object belongs to Rope's declared Scope hierarchy.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeTypes as Part,
        )

        return Part.native_scope(value)

    @staticmethod
    def source_binding_index(
        value: p.AttributeProbe,
    ) -> TypeGuard[t.Infra.RopeNativeBindingIndex]:
        """Check the installed Rope class before using its native index queries.

        Returns:
            Whether the value is Rope's source binding index.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeTypes as Part,
        )

        return Part.source_binding_index(value)


class _FlextInfraUtilitiesRopeRuntimeTypes:
    """Calls to ``FlextInfraUtilitiesRopeRuntimeTypes``."""

    @staticmethod
    def abstract_class(value: p.AttributeProbe) -> TypeGuard[p.Infra.RopeClassObject]:
        """Return whether ``value`` is a Rope abstract class object.

        Returns:
            Whether ``value`` is a Rope abstract class object.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeTypes as Part,
        )

        return Part.abstract_class(value)

    @staticmethod
    def assigned_name(
        value: p.AttributeProbe,
    ) -> TypeGuard[t.Infra.RopeAssignedName]:
        """Recognize the SDK's name bound by an assignment.

        Returns:
            Whether an assignment binds the name.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeTypes as Part,
        )

        return Part.assigned_name(value)

    @staticmethod
    def defined_name(value: p.AttributeProbe) -> bool:
        """Return whether ``value`` is a Rope defined name.

        Returns:
            Whether ``value`` is a Rope defined name.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeTypes as Part,
        )

        return Part.defined_name(value)

    @staticmethod
    def file_resource(value: p.AttributeProbe) -> TypeGuard[t.Infra.RopeFile]:
        """Recognize the SDK's file resource.

        Returns:
            Whether the value is a file rather than a folder or another object.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeTypes as Part,
        )

        return Part.file_resource(value)

    @staticmethod
    def from_import_info(
        value: p.AttributeProbe,
    ) -> TypeGuard[t.Infra.RopeFromImport]:
        """Recognize the SDK's ``from x import y`` statement.

        Returns:
            Whether the value describes an import of names from a module.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeTypes as Part,
        )

        return Part.from_import_info(value)

    @staticmethod
    def imported_module(
        value: p.AttributeProbe,
    ) -> TypeGuard[p.Infra.RopeImportedModule]:
        """Prove native module-import provenance without evaluating the module.

        Returns:
            Whether the binding exposes the native module import contract.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeTypes as Part,
        )

        return Part.imported_module(value)

    @staticmethod
    def imported_name(value: p.AttributeProbe) -> TypeGuard[p.Infra.RopeImportedName]:
        """Return whether ``value`` is a Rope imported name.

        Returns:
            Whether ``value`` is a Rope imported name.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeTypes as Part,
        )

        return Part.imported_name(value)

    @staticmethod
    def instance_object(
        value: p.AttributeProbe,
    ) -> TypeGuard[t.Infra.RopePyObject]:
        """Return whether ``value`` is a Rope inferred instance of a class.

        Rope infers a typed value (``facade: Facade = Facade()``) as an exact
        ``PyObject`` whose type is the declared class; classes, functions and
        modules are ``PyObject`` subclasses and never match.

        Returns:
            Whether ``value`` is a Rope inferred class instance.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeTypes as Part,
        )

        return Part.instance_object(value)

    @staticmethod
    def normal_import_info(
        value: p.AttributeProbe,
    ) -> TypeGuard[t.Infra.RopeNormalImport]:
        """Recognize the SDK's ``import x`` statement.

        Returns:
            Whether the value describes an import of whole modules.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeTypes as Part,
        )

        return Part.normal_import_info(value)

    @staticmethod
    def parameter_name(value: p.AttributeProbe) -> bool:
        """Return whether ``value`` is a Rope parameter name.

        Returns:
            Whether ``value`` is a Rope parameter name.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeTypes as Part,
        )

        return Part.parameter_name(value)

    @staticmethod
    def py_class(value: p.AttributeProbe) -> TypeGuard[p.Infra.RopeSourceClass]:
        """Return whether ``value`` is a Rope class declared in Python source.

        Builtin classes (``Exception``, ``object``) are abstract classes too,
        but they have no source scope.

        Returns:
            Whether ``value`` is a Rope source-declared class object.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeTypes as Part,
        )

        return Part.py_class(value)

    @staticmethod
    def py_function(value: p.AttributeProbe) -> TypeGuard[p.Infra.RopeSourceFunction]:
        """Identify a native source function retaining its callable role.

        Returns:
            Whether ``value`` is the SDK's source-defined function object.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeTypes as Part,
        )

        return Part.py_function(value)

    @staticmethod
    def pymodule(value: p.AttributeProbe) -> TypeIs[t.Infra.RopeParsedModule]:
        """Accept every rope module-like object: modules and packages.

        ``find_module`` resolves an installed third-party package to its
        folder resource and ``get_pymodule`` returns a ``PyPackage`` for it,
        which is rope's ``_PyModule`` sibling of ``PyModule`` — never a
        ``PyModule`` instance. External base resolution
        (``pydantic.BaseModel`` and friends) must read attributes through
        packages exactly like through modules, so both shapes satisfy the
        contract.

        Returns:
            The resulting ``TypeIs[t.Infra.RopeParsedModule]``.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeTypes as Part,
        )

        return Part.pymodule(value)

    @staticmethod
    def require_declared_source_module(
        project: p.Infra.RopeProject, module: str
    ) -> p.Infra.RopeSourceModule:
        """Admit the source module that declares one dotted module or package.

        Rope answers a package name with its ``PyPackage`` folder object, which
        carries no source; the declaration of a package is its ``__init__.py``,
        so a folder resolves to that file before admission.

        Returns:
            The native source module declaring ``module``.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeTypes as Part,
        )

        return Part.require_declared_source_module(project, module)

    @staticmethod
    def require_file_resource(
        value: p.AttributeProbe,
        label: str | Path,
    ) -> t.Infra.RopeFile:
        """Narrow one Rope resource to the file shape or refuse the input.

        Single owner for the ``get_resource`` result consumers read content
        from: every caller that treats a project resource as a module file
        narrows through here instead of restating the predicate and refusal.

        Returns:
            The resulting ``t.Infra.RopeFile``.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeTypes as Part,
        )

        return Part.require_file_resource(value, label)

    @staticmethod
    def require_parsed_module(value: p.AttributeProbe) -> p.Infra.RopeParsedModule:
        """Admit native parsed modules through the existing runtime predicate.

        Returns:
            The original module exposing the parsed-module contract.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeTypes as Part,
        )

        return Part.require_parsed_module(value)

    @staticmethod
    def require_source_module(value: p.AttributeProbe) -> p.Infra.RopeSourceModule:
        """Admit the native source-bearing module at the shared runtime boundary.

        Returns:
            The original native source module.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeTypes as Part,
        )

        return Part.require_source_module(value)

    @staticmethod
    def source_module(value: p.AttributeProbe) -> TypeIs[p.Infra.RopeSourceModule]:
        """Recognize the SDK's source-bearing module, including string modules.

        Returns:
            Whether the value is a native source module rather than a package.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeTypes as Part,
        )

        return Part.source_module(value)

    @staticmethod
    def unresolved_witness(
        value: p.AttributeProbe,
    ) -> TypeGuard[p.Infra.RopeUnresolvedBase]:
        """Return whether ``value`` is an unresolved base witness.

        Rope dc15 keeps an ``UnresolvedBase`` in its MRO position by policy
        (TypedDict synthetic bases, staged renames): the witness occupies
        its slot, contributes no ancestors and never matches a first-party
        declaration. Classification consumers skip witnesses instead of
        rejecting the class that carries them.

        Returns:
            Whether ``value`` is an unresolved base witness.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeRuntimeTypes as Part,
        )

        return Part.unresolved_witness(value)


class _FlextInfraUtilitiesRopeSource:
    """Calls to ``FlextInfraUtilitiesRopeSource``."""

    @staticmethod
    def find_import_insert_position(
        lines: Sequence[str],
        *,
        past_existing: bool = True,
    ) -> int:
        """Return the module-level line index where an import may be inserted.

        The position is derived from parsed statements rather than scanned
        lines. A line scan cannot see that a match belongs to a continuation or
        to an indented suite, so it returned positions inside a parenthesized
        import list and inside ``if TYPE_CHECKING:``; inserting a column-zero
        statement at either point produced a file that no longer parses.

        Only top-level imports move the position. ``past_existing`` places it
        after the last of them; otherwise it lands after the module docstring
        and the ``__future__`` imports, before the first regular import.

        A module whose first statement is neither a docstring nor an import
        pins the position just above that statement: returning 0 would insert
        above comment-only header lines (shebang, encoding) and corrupt them.

        ``lines`` may or may not carry trailing newlines (callers feed both
        ``splitlines()`` and ``splitlines(keepends=True)``), so separators are
        normalized here: a ``"".join`` collapse would hand ``ast.parse`` one
        broken line.

        Returns:
            The module-level line index where an import may be inserted.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeSource as Part

        return Part.find_import_insert_position(lines, past_existing=past_existing)

    @staticmethod
    def parse_import_names(names_str: str) -> t.StrPairSequence:
        """Parse ``A, B as C`` into ``[(name, bound), ...]``.

        Returns:
            The resulting ``t.StrPairSequence``.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeSource as Part

        return Part.parse_import_names(names_str)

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
            The resulting ``str``.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeSource as Part

        return Part.rewrite_source_at_offsets(
            rope_project, resource, changes, apply=apply
        )

    @staticmethod
    def source_content_rewrites(
        original: str,
        updated: str,
    ) -> tuple[p.Infra.SourceRewrite, ...]:
        """Bound character comparisons to lines that changed.

        Returns:
            Ordered edits that turn the original source into the updated source.

        """
        from flext_infra._utilities._rope import FlextInfraUtilitiesRopeSource as Part

        return Part.source_content_rewrites(original, updated)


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
            The absolute provider and exact attribute of every declared export.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeSourceBasesAliases as Part,
        )

        return Part.lazy_export_bindings(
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
            Alias name to absolute provider module path.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeSourceBasesAliases as Part,
        )

        return Part.lazy_module_aliases(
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

        A provider class is indexed at its native declaration line. Unreferenced
        module-level provider classes remain qualified declarations, not fabricated
        lineages. A captured class owns its nested declaration identities.

        Returns:
            The module's explicit lexical bindings, including value shadowing.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeSourceBasesInventory as Part,
        )

        return Part.inventory(request, definitions, provider=provider)

    @staticmethod
    def source_provider(
        request: p.Infra.SourceBindingInventoryRequest,
        *,
        provider: t.Infra.RopePyModule | None = None,
    ) -> t.Infra.RopeSourceModule:
        """Elect one native provider for the exact captured source.

        An explicitly supplied mismatched provider raises ValueError with its
        captured-origin evidence.

        Returns:
            The matching cached module or a module built from the captured bytes.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeSourceBasesInventory as Part,
        )

        return Part.source_provider(request, provider=provider)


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
            The consistent ordered ancestors.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeSourceBasesRuntime as Part,
        )

        return Part.merge_class_lineages(lineages, message=message)

    @staticmethod
    def source_class_order(
        project: p.Infra.RopeProject,
        sources: Mapping[str, tuple[Path, str]],
        declarations: Sequence[p.Infra.SourceClassReference],
    ) -> t.StrTuple:
        """Order declared owners by their strict source-backed C3.

        A generated facade's previous base order is an output, never an input
        authority. Resolution failures in the declared owners fail loudly.

        Returns:
            The declaration spellings in consistent precedence order.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeSourceBasesRuntime as Part,
        )

        return Part.source_class_order(project, sources, declarations)

    @staticmethod
    def source_class_orders(
        project: p.Infra.RopeProject,
        sources: Mapping[str, tuple[Path, str]],
        groups: Sequence[Sequence[p.Infra.SourceClassReference]],
    ) -> tuple[t.StrTuple, ...]:
        """Order several declaration groups through one source resolver.

        Every group shares the resolver's memoized resolutions and
        linearizations, so a pass asking many questions over the same
        captured sources resolves each ancestor once.

        Returns:
            Each group's declaration spellings in consistent precedence order.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeSourceBasesRuntime as Part,
        )

        return Part.source_class_orders(project, sources, groups)

    @staticmethod
    def source_member_binding(
        project: p.Infra.RopeProject,
        qualified: str | p.Infra.SourceClassReference,
        *,
        sources: Mapping[str, tuple[Path, str]] | None = None,
    ) -> p.Infra.RopePyName:
        """Resolve the first declared member along its authenticated native C3 order.

        Typed base references resolve the class itself. Planned sources retain
        their original mapping; native resolution failures propagate unchanged.

        Returns:
            The member binding belonging to the exact source or external owner.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeSourceBasesRuntime as Part,
        )

        return Part.source_member_binding(project, qualified, sources=sources)

    @staticmethod
    def source_member_resolver(
        project: p.Infra.RopeProject,
        *,
        sources: Mapping[str, tuple[Path, str]],
    ) -> p.Infra.RopeSourceMemberResolver:
        """Bind reusable native member lookup to an immutable source mapping.

        Returns:
            The existing resolver's member operation for this source view.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeSourceBasesRuntime as Part,
        )

        return Part.source_member_resolver(project, sources=sources)

    @staticmethod
    def source_member_resolver_factory(
        project: p.Infra.RopeProject,
        *,
        sources: Mapping[str, tuple[Path, str]],
    ) -> t.Infra.RopeSourceMemberResolverFactory:
        """Construct the existing resolver lazily once for this captured operation.

        Returns:
            The operation-local factory; construction failures escape unchanged.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeSourceBasesRuntime as Part,
        )

        return Part.source_member_resolver_factory(project, sources=sources)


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

        Parameters:
            spec: The module's indexing context with injected inventories.
            statements: The module or class body to index.
            bindings: The mutable binding map the statements extend.
            scope: The dotted nesting prefix of the statements.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeSourceBindingCollector as Part,
        )

        Part.collect(spec, statements, bindings, scope)

    @staticmethod
    def subscript_rebind_target(
        target: ast.Subscript,
    ) -> p.Infra.SubscriptRebind | None:
        """Return the typed rebind rule for one subscript target, or None.

        The subscript's value expression is either a plain name
        (``_control_char_table[...]``) or a rooted attribute chain
        (``_sys.modules[...]``); any other shape is not a recognized
        rebind target.

        Returns:
            The typed rule, or None when the shape is unsupported.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeSourceBindingCollector as Part,
        )

        return Part.subscript_rebind_target(target)

    @staticmethod
    def type_checking_test(test: ast.expr) -> bool:
        """Return whether one condition gate is the TYPE_CHECKING constant.

        Returns:
            True for the bare name and for the ``typing`` /
            ``typing_extensions`` attribute forms.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeSourceBindingCollector as Part,
        )

        return Part.type_checking_test(test)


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
            Whether the imported binding chain stays stable at its origin.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeStructure as Part,
        )

        return Part.chain_imported_binding(project, binding, sources, visited=visited)

    @staticmethod
    def class_base_names(statement: p.Infra.LogicalStatement) -> t.Infra.StrSet:
        """Return terminal base-class names from a class header.

        Returns:
            Terminal base-class names from a class header.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeStructure as Part,
        )

        return Part.class_base_names(statement)

    @staticmethod
    def header_name(text: str) -> str:
        """Return the declared name from a ``class``/``def`` header line.

        Returns:
            The declared name from a ``class``/``def`` header line.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeStructure as Part,
        )

        return Part.header_name(text)

    @staticmethod
    def implementation_calls(
        module: p.Infra.RopePyModule,
        scope: p.Infra.RopeScope,
        namespace: str,
    ) -> list[p.Infra.RopePyObject]:
        """Resolve calls only within the native callable's source region.

        Rope's word finder identifies calls without walking the module again;
        its source-position lookup preserves lexical aliases and shadowing.
        The binding index excludes nested declarations from this callable.

        Returns:
            Native helper declarations reachable from calls in the scope.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeStructure as Part,
        )

        return Part.implementation_calls(module, scope, namespace)

    @staticmethod
    def implementation_owner_modules(
        project: p.Infra.RopeProject,
        condition: p.Infra.PrimitiveOwnerCondition,
    ) -> t.Infra.RopeImplementationPaths:
        """Derive a primitive's implementation from native definitions and MRO.

        Imported consumers do not enter this closure. Source-defined helper
        calls in the primitive's own namespace and actual declaring-class bases
        do; a same-spelled local symbol cannot substitute for a native owner.

        Returns:
            The declaring module paths of the implementation owner closure.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeStructure as Part,
        )

        return Part.implementation_owner_modules(project, condition)

    @staticmethod
    def logical_statements(source: str) -> Sequence[p.Infra.LogicalStatement]:
        """Return Rope logical regions with scope and TYPE_CHECKING context.

        Returns:
            Rope logical regions with scope and TYPE_CHECKING context.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeStructure as Part,
        )

        return Part.logical_statements(source)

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
            The resulting ``bool``.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeStructure as Part,
        )

        return Part.single_reaching_binding(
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
            The declarations of the expression's spelling at the scope frame.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeStructure as Part,
        )

        return Part.single_reaching_declarations(module, scope, expression)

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

        ``frame`` carries the Rope project, the module owning the expression,
        and the lexical scope the expression resolves in.

        Returns:
            The resulting ``bool``.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeStructure as Part,
        )

        return Part.stable_binding_chain(
            frame, expression, offset, sources, visited=visited
        )

    @staticmethod
    def target_name(statement: p.Infra.LogicalStatement) -> str:
        """Return a simple assignment/annotation target name, or empty.

        Returns:
            A simple assignment/annotation target name, or empty.

        """
        from flext_infra._utilities._rope import (
            FlextInfraUtilitiesRopeStructure as Part,
        )

        return Part.target_name(statement)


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
    """Rope utilities domain owner composing every declared Rope part by MRO."""


__all__: list[str] = ["FlextInfraUtilitiesRope"]
