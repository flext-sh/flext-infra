"""Native publication-token changes participating in source refactorings.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import importlib.util
from collections.abc import Mapping, Sequence, Set as AbstractSet
from pathlib import Path

from flext_cli import u
from rope.base.sourcebindings import SourceBindingIndex, SourceStringMapping

from flext_infra import c, m, p, r
from flext_infra._models import FlextInfraModelsTransformers
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeRuntimeModules,
    FlextInfraUtilitiesRopeRuntimeRefactors,
    FlextInfraUtilitiesRopeRuntimeTypes,
    FlextInfraUtilitiesRopeSourceBasesRuntime,
)


class FlextInfraUtilitiesRopeMovePublication:
    """Keep lazy publication providers inside the native source transaction."""

    @classmethod
    def rewrite_module_move_publications(
        cls,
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
        edits: dict[tuple[int, int], p.Infra.SourceRewrite] = {}
        index = module.get_source_binding_index()
        imported = cls._import_provider_edits(
            index, package=package, moves=moves, edits=edits
        )
        if imported.failure:
            return r[str].from_failure(imported)
        literals = cls.module_move_literal_edits(
            module, package=package, moves=moves, exports=exports
        )
        if literals.failure:
            return r[str].from_failure(literals)
        edits.update({(edit.start, edit.end): edit for edit in literals.value})
        if not edits:
            return r[str].ok(module.source_code)
        resource = module.get_resource()
        if resource is None:
            return r[str].fail("Lazy publication move requires a source resource")
        changed = FlextInfraUtilitiesRopeRuntimeRefactors.content_change(
            resource, module.source_code, tuple(edits.values())
        )
        return r[str].ok(changed.new_contents)

    @classmethod
    def module_move_literal_edits(
        cls,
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
        edits: dict[tuple[int, int], p.Infra.SourceRewrite] = {}
        for mapping in module.get_source_binding_index().string_mapping_arguments(
            "install_lazy_exports", c.Infra.LAZY_EXPORT_MAPPING_ARGUMENT_INDEX
        ):
            if not cls._canonical_installer(mapping):
                continue
            literals = cls._mapping_edits(
                mapping, package=package, moves=moves, exports=exports, edits=edits
            )
            if literals.failure:
                return r[tuple[p.Infra.SourceRewrite, ...]].from_failure(literals)
        return r[tuple[p.Infra.SourceRewrite, ...]].ok(tuple(edits.values()))

    @classmethod
    def class_rename_publication_edits(
        cls,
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
        result_type = r[tuple[p.Infra.SourceRewrite, ...]]
        if module.get_resource() is None or "::" not in identity:
            return result_type.fail(
                "Class publication requires a native source identity"
            )
        index = module.get_source_binding_index()
        if not FlextInfraUtilitiesRopeRuntimeTypes.source_binding_index(index):
            return result_type.fail(
                "Class publication requires the native binding index"
            )
        mappings = cls._class_publication_mappings(module, index)
        if any(mapping.entries is None for mapping in mappings):
            return result_type.fail("Class publication has an ambiguous native mapping")

        selected = next(
            (
                (mapping, keys)
                for mapping in mappings
                if (keys := cls._class_publication_keys(module, mapping, identity))
            ),
            None,
        )
        if selected is None:
            return result_type.ok(())
        if len(mappings) != 1:
            return result_type.fail("Class publication requires one owned installer")
        return cls._plan_owned_publication(
            (module, index, projects), *selected, identity, replacement
        )

    @classmethod
    def _plan_owned_publication(
        cls,
        context: tuple[
            p.Infra.RopeSourceModule,
            SourceBindingIndex,
            Sequence[p.Infra.RopeProject],
        ],
        mapping: SourceStringMapping,
        keys: frozenset[str],
        identity: str,
        replacement: str,
    ) -> p.Result[tuple[p.Infra.SourceRewrite, ...]]:
        """Admit one identified publication before preparing all literal edits.

        Returns:
            The complete edits or a refusal for the selected publication.

        """
        module, index, projects = context
        result_type = r[tuple[p.Infra.SourceRewrite, ...]]
        original = identity.rpartition("::")[2].rsplit(".", maxsplit=1)[-1]
        if original in keys:
            attributes = module.get_attributes()
            if replacement in attributes or any(
                key == replacement for key, _values, _spans in mapping.entries or ()
            ):
                return result_type.fail("Class publication destination is occupied")
            masked = attributes.get(original)
            if (
                masked is not None
                and FlextInfraUtilitiesRopeRuntimeModules.native_object_identity(
                    masked.get_object()
                )
                != identity
            ):
                return result_type.fail("Class publication masks a different binding")
        if not cls._owns_class_publication_installer(module, index, mapping):
            return result_type.fail(
                "Class publication requires one preceding installer binding"
            )
        if not cls._owns_class_publication_namespace(module, index, mapping):
            return result_type.fail(
                "Class publication requires the current module namespace"
            )
        entries = cls._mapping_entries(mapping)
        if entries.failure:
            return result_type.from_failure(entries)
        cls._require_exclusive_literal(
            module, index, projects, mapping.region, mapping.argument_region
        )
        return result_type.ok(
            cls._class_publication_edits(
                context, mapping, keys, (original, replacement)
            )
        )

    @classmethod
    def _class_publication_mappings(
        cls, module: p.Infra.RopeSourceModule, index: SourceBindingIndex
    ) -> tuple[SourceStringMapping, ...]:
        """Select module-scope calls declared by the native import layouts.

        Returns:
            Candidate mapping facts whose binding is admitted by the owner.

        """
        scope = module.get_scope()
        installer = "install_lazy_exports"
        direct, qualified = cls._publication_installer_aliases(index, scope)
        word = cls._publication_word_finder(module)
        selected: dict[tuple[int, int], SourceStringMapping] = {}
        for name in sorted({installer, *direct}):
            for mapping in index.string_mapping_arguments(
                name,
                c.Infra.LAZY_EXPORT_MAPPING_ARGUMENT_INDEX,
                keyword="lazy_imports",
                sequence_keywords=("public_exports",),
                argument_selectors=(0, 1, "module_name", "module_globals"),
            ):
                region = mapping.call_region
                if region is None or mapping.structural_scope is not scope:
                    continue
                local = word.get_word_at(region[0])
                if (mapping.callee_member is None and local in direct) or (
                    mapping.callee_member == installer and local in qualified
                ):
                    selected[region] = mapping
        return tuple(selected.values())

    @staticmethod
    def _publication_installer_aliases(
        index: SourceBindingIndex, scope: p.Infra.RopeScope
    ) -> tuple[frozenset[str], frozenset[str]]:
        """Read installer names that can remain after a competing binding.

        Returns:
            The declared direct names and module qualifiers from native imports.

        """
        providers = (
            c.Infra.LAZY_BOOTSTRAP_ROOT_PACKAGE,
            c.Infra.LAZY_BOOTSTRAP_MODULE,
        )
        installer = "install_lazy_exports"
        layouts = tuple(
            layout
            for layout in index.import_layouts()
            if index.context_at(layout.region[0]).structural_scope is scope
        )
        return (
            frozenset(
                installer if imported == "*" else alias or imported
                for layout in layouts
                if layout.level == 0 and layout.module_name in providers
                for imported, alias, _region in layout.aliases
                if imported in {installer, "*"}
            ),
            frozenset(
                alias or imported.partition(".")[0]
                for layout in layouts
                if layout.module_region is None
                for imported, alias, _region in layout.aliases
                if imported in providers
            )
            | frozenset(
                alias or imported
                for layout in layouts
                if layout.level == 0 and layout.module_name is not None
                for imported, alias, _region in layout.aliases
                if f"{layout.module_name}.{imported}" == c.Infra.LAZY_BOOTSTRAP_MODULE
            ),
        )

    @staticmethod
    def _publication_word_finder(
        module: p.Infra.RopeSourceModule,
    ) -> p.Infra.RopeWorder:
        """Read the selected native operand without parsing the source again.

        Returns:
            The existing Rope word query for this snapshot.

        Raises:
            TypeError: The SDK did not supply its word query contract.

        """
        word = FlextInfraUtilitiesRopeRuntimeModules.runtime_callable(
            "rope.base.worder", "Worder"
        )(module.source_code)
        if not isinstance(word, p.Infra.RopeWorder):
            message = "Class publication requires the native word finder"
            raise TypeError(message)
        return word

    @staticmethod
    def _class_publication_installer(
        mapping: SourceStringMapping,
    ) -> p.Infra.RopeImportedName | p.Infra.RopeImportedModule | None:
        """Authenticate direct installer imports and qualified root-namespace calls.

        Returns:
            The import binding for the declared absolute installer, if proven.

        """
        types = FlextInfraUtilitiesRopeRuntimeTypes
        binding = mapping.callee_binding
        modules = (
            c.Infra.LAZY_BOOTSTRAP_ROOT_PACKAGE,
            c.Infra.LAZY_BOOTSTRAP_MODULE,
        )
        if mapping.callee_member is None:
            if (
                types.imported_name(binding)
                and binding.imported_name == "install_lazy_exports"
                and binding.imported_module.module_name in modules
                and binding.imported_module.level == 0
            ):
                return binding
            return None
        if mapping.callee_member != "install_lazy_exports":
            return None
        if types.imported_module(binding):
            return (
                binding
                if binding.module_name == c.Infra.LAZY_BOOTSTRAP_ROOT_PACKAGE
                and binding.level == 0
                else None
            )
        return None

    @classmethod
    def _owns_class_publication_installer(
        cls,
        module: p.Infra.RopeSourceModule,
        index: SourceBindingIndex,
        mapping: SourceStringMapping,
    ) -> bool:
        """Require a unique import already in effect at the selected call.

        Returns:
            Whether the installer was imported unconditionally before its use.

        """
        region = mapping.call_region
        if (
            region is None
            or (supplier := cls._class_publication_installer(mapping)) is None
        ):
            return False
        local = cls._publication_word_finder(module).get_word_at(region[0])
        if not cls._preceding_publication_import(module, index, local, region[0]):
            return False
        if mapping.callee_member is None:
            return True
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        installed_module = supplier.get_object()
        unknown = runtime.runtime_callable("rope.base.pyobjects", "get_unknown")()
        finder = FlextInfraUtilitiesRopeRuntimeRefactors.lexical_occurrence_finder(
            module.pycore.project, mapping.callee_member
        )
        for item in finder.find_occurrences(pymodule=module):
            context = index.context_at(item.offset)
            if (
                context.access not in {"write", "delete"}
                or item.get_primary_range() == item.get_word_range()
                or (
                    item.offset >= region[0]
                    and context.structural_scope is module.get_scope()
                )
            ):
                continue
            if not cls._is_independent_installer_write(
                module, index, item, installed_module, unknown
            ):
                return False
        return True

    @classmethod
    def _is_independent_installer_write(
        cls,
        module: p.Infra.RopeSourceModule,
        index: SourceBindingIndex,
        occurrence: p.Infra.RopeOccurrence,
        installed_module: p.Infra.RopePyObject,
        unknown: p.AttributeProbe,
    ) -> bool:
        """Prove a preceding, stable binding to an unrelated receiver.

        Returns:
            Whether the write has a distinct receiver with established provenance.

        """
        primary = occurrence.get_primary_and_pyname()
        if primary is None or (binding := primary[0]) is None:
            return False
        receiver = binding.get_object()
        if (
            receiver is installed_module
            or receiver is unknown
            or installed_module is unknown
            or index.context_at(occurrence.offset).structural_scope
            is not module.get_scope()
        ):
            return False
        word = cls._publication_word_finder(module)
        name = word.get_splitted_primary_before(occurrence.get_word_range()[1])[0]
        if not name.isidentifier():
            return False
        types = FlextInfraUtilitiesRopeRuntimeTypes
        if types.imported_module(binding) or types.imported_name(binding):
            return cls._preceding_publication_import(
                module, index, name, occurrence.offset
            )
        match index.assignment_layouts(name=name, resolve_values=True):
            case (layout,):
                pass
            case _:
                return False
        return (
            layout.kind in {"Assign", "AnnAssign"}
            and len(layout.targets) == 1
            and layout.region[1] <= occurrence.offset
            and cls._publication_binding_writes(
                module, index, name, region=(0, len(module.source_code))
            )
            == (layout.targets[0][1][0],)
            and (value := layout.value) is not None
            and word.get_word_range(value[0]) == value
            and (provider := layout.value_binding) is not None
            and (types.imported_module(provider) or types.imported_name(provider))
            and provider.get_object() is receiver
            and cls._preceding_publication_import(
                module, index, word.get_word_at(value[0]), value[0]
            )
        )

    @classmethod
    def _preceding_publication_import(
        cls,
        module: p.Infra.RopeSourceModule,
        index: SourceBindingIndex,
        name: str,
        before: int,
    ) -> bool:
        """Prove one source import and no competing module binding at the call.

        Returns:
            Whether the import uniquely supplies the selected local name.

        """
        scope = module.get_scope()
        layouts = tuple(
            layout
            for layout in index.import_layouts()
            if index.context_at(layout.region[0]).structural_scope is scope
        )
        imports = tuple(
            layout.region
            for layout in layouts
            for imported, alias, _region in layout.aliases
            if (
                alias
                or (
                    imported.partition(".")[0]
                    if layout.module_region is None
                    else imported
                )
            )
            == name
        )
        return (
            len(imports) == 1
            and imports[0][1] <= before
            and any(
                fragment.depth == 1 and (fragment.start, fragment.end) == imports[0]
                for fragment in index.fragments
            )
            and not any(
                imports[0][1] <= layout.region[0] < before
                and any(imported == "*" for imported, _alias, _region in layout.aliases)
                for layout in layouts
            )
            and not cls._publication_binding_writes(
                module, index, name, region=(0, before)
            )
        )

    @staticmethod
    def _publication_binding_writes(
        module: p.Infra.RopeSourceModule,
        index: SourceBindingIndex,
        name: str,
        *,
        region: tuple[int, int],
    ) -> tuple[int, ...]:
        """Read module writes in the interval and unresolved nested writes.

        A helper can run on either side of the installer regardless of its
        definition's position. Exclude its writes only when Rope proves a local
        declaration in this source, distinct from the module binding.

        Returns:
            The lexical writes or declarations that can change the module binding.

        """
        scope = module.get_scope()
        binding = scope.get_defined_names().get(name)
        finder = FlextInfraUtilitiesRopeRuntimeRefactors.lexical_occurrence_finder(
            module.pycore.project, name
        )
        offsets: list[int] = []
        for occurrence in finder.find_occurrences(pymodule=module):
            if occurrence.get_primary_range() != occurrence.get_word_range():
                continue
            context = index.context_at(occurrence.offset)
            module_definition = (
                occurrence.is_defined() and context.structural_scope.parent is scope
            )
            if context.access not in {"write", "delete"} and not module_definition:
                continue
            if context.structural_scope is scope or module_definition:
                if not region[0] <= occurrence.offset < region[1]:
                    continue
            elif (target := context.environment.lookup(name)) is not None and (
                target is not binding
            ):
                owner, line = target.get_definition_location()
                if (
                    owner is module
                    and line is not None
                    and scope.get_inner_scope_for_line(line) is not scope
                ):
                    continue
            offsets.append(occurrence.offset)
        return tuple(offsets)

    @classmethod
    def _owns_class_publication_namespace(
        cls,
        module: p.Infra.RopeSourceModule,
        index: SourceBindingIndex,
        mapping: SourceStringMapping,
    ) -> bool:
        """Prove the installer receives this module's name and builtin globals.

        Returns:
            Whether both namespace arguments identify the edited source module.

        """
        module_names = tuple(
            argument
            for argument in mapping.arguments
            if argument.selector in {0, "module_name"}
        )
        namespaces = tuple(
            argument
            for argument in mapping.arguments
            if argument.selector in {1, "module_globals"}
        )
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        region = mapping.call_region
        scope = module.get_scope()
        return (
            region is not None
            and len(module_names) == len(namespaces) == 1
            and module_names[0].name == "__name__"
            and module_names[0].call_arity is None
            and "__name__" not in module.get_attributes()
            and not any(
                layout.region[0] < region[0]
                and index.context_at(layout.region[0]).structural_scope is scope
                and any(imported == "*" for imported, _alias, _span in layout.aliases)
                for layout in index.import_layouts()
            )
            and not cls._publication_binding_writes(
                module, index, "__name__", region=(0, region[0])
            )
            and (namespace_name := (namespace := namespaces[0]).name) is not None
            and namespace.call_arity == (0, 0)
            and namespace.binding is not None
            and namespace.binding.get_object()
            is runtime.qualified_name(
                module.pycore.project, "globals", module_name="builtins"
            ).get_object()
            and (
                (
                    namespace_name == "globals"
                    and "globals" not in module.get_attributes()
                    and not cls._publication_binding_writes(
                        module, index, "globals", region=(0, region[0])
                    )
                )
                or cls._preceding_publication_import(
                    module, index, namespace_name, region[0]
                )
            )
        )

    @classmethod
    def _class_publication_keys(
        cls,
        module: p.Infra.RopeSourceModule,
        mapping: SourceStringMapping,
        identity: str,
    ) -> frozenset[str]:
        """Select entries whose object and direct provider binding both match.

        Returns:
            Names owned by the class, excluding stable aliases at other edges.

        Raises:
            ValueError: The source resource has no owning package.

        """
        original = identity.rpartition("::")[2].rsplit(".", maxsplit=1)[-1]
        package = module.get_name().removesuffix(".__init__")
        candidates = tuple(
            (key, cls._class_publication_reference(package, key, values))
            for key, values, _regions in mapping.entries or ()
            if key == original or values[1:] == (original,)
        )
        if not candidates:
            return frozenset()
        resource = module.get_resource()
        if resource is None:
            message = "Class publication requires a native source resource"
            raise ValueError(message)
        project = module.pycore.project
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        declaration = runtime.qualified_name(
            project,
            identity.rpartition("::")[2],
            module_name=identity.partition("::")[0],
        )
        resolve = FlextInfraUtilitiesRopeSourceBasesRuntime.source_member_resolver(
            project, sources={package: (Path(resource.real_path), module.source_code)}
        )
        return frozenset(
            key
            for key, reference in candidates
            if reference.attributes
            and runtime.native_object_identity(resolve(reference).get_object())
            == identity
            and runtime.same_name(
                declaration,
                runtime.qualified_name(
                    project, reference.attributes[0], module_name=reference.target
                ),
            )
        )

    @staticmethod
    def _class_publication_reference(
        package: str, key: str, values: tuple[str, ...]
    ) -> p.Infra.SourceClassReference:
        """Read the provider and optional attribute of an indexed export.

        Returns:
            An absolute reference for the existing member resolver.

        Raises:
            ValueError: The entry has no provider or provider/attribute pair.

        """
        match values:
            case (provider,):
                attribute = key
            case (provider, attribute):
                pass
            case _:
                message = (
                    "Class publication requires a provider or provider/attribute pair"
                )
                raise ValueError(message)
        return m.Infra.SourceClassReference(
            target=importlib.util.resolve_name(provider, package),
            attributes=(attribute,) if attribute else (),
            qualified_base=f"{package}.{key}",
        )

    @classmethod
    def _class_publication_edits(
        cls,
        context: tuple[
            p.Infra.RopeSourceModule,
            SourceBindingIndex,
            Sequence[p.Infra.RopeProject],
        ],
        mapping: SourceStringMapping,
        keys: frozenset[str],
        rename: tuple[str, str],
    ) -> tuple[p.Infra.SourceRewrite, ...]:
        """Plan key, attribute and call-owned metadata tokens in one snapshot.

        Returns:
            Non-overlapping edits to the selected publication.

        Raises:
            ValueError: A publication token is ambiguous or the destination is occupied.

        """
        original, replacement = rename
        names = tuple(key for key, _values, _regions in mapping.entries or ())
        if any(names.count(key) != 1 for key in keys):
            message = "Selected class publication key is ambiguous"
            raise ValueError(message)
        tokens: set[tuple[int, int]] = set()
        for (key, values, regions), key_region in zip(
            mapping.entries or (), mapping.key_regions, strict=True
        ):
            if key not in keys:
                continue
            if key == original:
                tokens.add(key_region)
            if values[1:] == (original,):
                tokens.add(regions[1])
        if original in keys:
            tokens.update(cls._class_publication_metadata(context, mapping, rename))
        return tuple(
            cls._class_publication_literal_edit(
                context[0].source_code, span, original, replacement
            )
            for span in sorted(tokens)
        )

    @classmethod
    def _class_publication_metadata(
        cls,
        context: tuple[
            p.Infra.RopeSourceModule,
            SourceBindingIndex,
            Sequence[p.Infra.RopeProject],
        ],
        mapping: SourceStringMapping,
        rename: tuple[str, str],
    ) -> tuple[tuple[int, int], ...]:
        """Preserve metadata outside the selected installer and refuse shared literals.

        Returns:
            The original identifier tokens belonging to the selected call.

        Raises:
            ValueError: Metadata ownership, literal shape, or destination is ambiguous.

        """
        module, index, projects = context
        original, replacement = rename
        regions: list[tuple[int, int]] = []
        for argument in mapping.sequence_arguments:
            tokens = argument.tokens
            if tokens is None:
                message = "Class publication metadata is not a literal sequence"
                raise ValueError(message)
            selected = tuple(span for value, span in tokens if value == original)
            if not selected:
                continue
            if any(value == replacement for value, _span in tokens):
                message = "Class publication destination is occupied in metadata"
                raise ValueError(message)
            cls._require_exclusive_literal(
                module, index, projects, argument.region, argument.argument_region
            )
            regions.extend(selected)

        call_region = mapping.call_region
        if call_region is None:
            message = "Class publication requires an owned installer region"
            raise ValueError(message)
        cls._require_publication_metadata_owner(module, index, rename, call_region[1])
        return tuple(regions)

    @classmethod
    def _require_publication_metadata_owner(
        cls,
        module: p.Infra.RopeSourceModule,
        index: SourceBindingIndex,
        rename: tuple[str, str],
        after: int,
    ) -> None:
        """Refuse any later __all__ owner that may still publish the old name.

        Raises:
            ValueError: A later module binding could override the installed exports.

        """
        later_writes = frozenset(
            cls._publication_binding_writes(
                module,
                index,
                c.Infra.DUNDER_ALL,
                region=(after, len(module.source_code)),
            )
        )
        harmless = frozenset(
            target[0]
            for assignment in index.assignment_layouts(
                name=c.Infra.DUNDER_ALL, include_string_tokens=True
            )
            if assignment.value is None
            or (
                assignment.string_tokens is not None
                and all(name not in rename for name, _span in assignment.string_tokens)
            )
            for name, target in assignment.targets
            if name == c.Infra.DUNDER_ALL
        )
        scope = module.get_scope()
        if later_writes - harmless or any(
            layout.region[0] >= after
            and index.context_at(layout.region[0]).structural_scope is scope
            and any(
                (alias or imported) in {c.Infra.DUNDER_ALL, "*"}
                for imported, alias, _region in layout.aliases
            )
            for layout in index.import_layouts()
        ):
            message = "Class publication __all__ has a separate later owner"
            raise ValueError(message)

    @classmethod
    def _require_exclusive_literal(
        cls,
        module: p.Infra.RopeSourceModule,
        index: SourceBindingIndex,
        projects: Sequence[p.Infra.RopeProject],
        literal: tuple[int, int],
        argument: tuple[int, int] | None,
    ) -> None:
        """Prove a literal use or a single-use chain of native local bindings.

        Raises:
            ValueError: A source literal has shared, ambiguous, or untracked uses.

        """
        message = "Class publication literal is shared or has no unique source owner"
        resource = module.get_resource()
        if argument is None or resource is None:
            raise ValueError(message)
        if argument[0] <= literal[0] < literal[1] <= argument[1]:
            return
        assignments = index.assignment_layouts()
        lower, upper = literal
        while upper <= argument[1]:
            elected = tuple(
                assignment
                for assignment in assignments
                if assignment.kind in {"Assign", "AnnAssign"}
                and len(assignment.targets) == 1
                and assignment.value is not None
                and assignment.value[0] <= lower < upper <= assignment.value[1]
            )
            if len(elected) != 1:
                break
            uses = cls._publication_literal_uses(
                module, projects, elected[0].targets[0][1]
            )
            if len(uses) != 1:
                break
            ((path, offset),) = uses
            if path != resource.real_path:
                break
            if offset <= lower:
                break
            if argument[0] <= offset < argument[1]:
                return
            lower, upper = offset, offset + 1
        raise ValueError(message)

    @classmethod
    def _publication_literal_uses(
        cls,
        module: p.Infra.RopeSourceModule,
        projects: Sequence[p.Infra.RopeProject],
        definition: tuple[int, int],
    ) -> frozenset[tuple[str, int]]:
        """Check the elected declaration in every consuming project snapshot.

        Returns:
            Distinct native source uses, excluding the declaration itself.

        Raises:
            ValueError: A resource, source snapshot or use cannot be authenticated.

        """
        resource = module.get_resource()
        if resource is None:
            message = "Class publication literal has no native source resource"
            raise ValueError(message)
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        package = module.get_name().removesuffix(".__init__")
        uses: set[tuple[str, int]] = set()
        for project in dict.fromkeys((module.pycore.project, *projects)):
            candidate = cls._publication_resource(module, project, resource, package)
            if candidate is None:
                continue
            for location in runtime.runtime_find_occurrences(
                project,
                candidate,
                definition[0],
                resources=None,
                options=m.Infra.RopeOccurrenceOptions(in_hierarchy=False, unsure=False),
            ):
                if location.resource is None:
                    message = "Class publication literal has an unlocated native use"
                    raise ValueError(message)
                if (
                    location.resource.real_path != resource.real_path
                    or not definition[0] <= location.offset < definition[1]
                ):
                    uses.add((location.resource.real_path, location.offset))
        return frozenset(uses)

    @staticmethod
    def _publication_resource(
        module: p.Infra.RopeSourceModule,
        project: p.Infra.RopeProject,
        resource: p.Infra.RopeFile,
        package: str,
    ) -> p.Infra.RopeFile | None:
        """Elect the same publication source in a consuming Rope project.

        Returns:
            The authenticated resource when this project can bind the publication.

        Raises:
            ValueError: The elected source differs from the publisher snapshot.

        """
        if project is module.pycore.project:
            return resource
        package_resource = project.find_module(package)
        if package_resource is None:
            return None
        path = Path(package_resource.real_path)
        if package_resource.is_folder():
            path /= c.Infra.INIT_PY
        if path != Path(resource.real_path):
            return None
        candidate = FlextInfraUtilitiesRopeRuntimeModules.file_resource_at(
            project, path
        )
        snapshot = FlextInfraUtilitiesRopeRuntimeTypes.require_source_module(
            project.get_pymodule(candidate)
        )
        if snapshot.source_code != module.source_code:
            message = "Class publication binding differs across source snapshots"
            raise ValueError(message)
        return candidate

    @staticmethod
    def _class_publication_literal_edit(
        source: str,
        region: tuple[int, int],
        original: str,
        replacement: str,
    ) -> p.Infra.SourceRewrite:
        """Keep the native literal's quote bytes around its renamed identifier.

        Returns:
            An exact content-only edit inside the proven string token.

        Raises:
            ValueError: The selected literal has an unsupported encoded spelling.

        """
        start, end = region
        token = source[start:end]
        for quote in ('"""', "'''", '"', "'"):
            prefix, separator, suffix = token.partition(quote)
            if (
                separator
                and prefix.lower() in {"", "r", "u"}
                and suffix == original + quote
            ):
                return FlextInfraModelsTransformers.SourceRewrite(
                    start=start + len(prefix) + len(quote),
                    end=end - len(quote),
                    text=replacement,
                )
        message = "Selected class publication literal has no exact identifier span"
        raise ValueError(message)

    @staticmethod
    def _import_provider_edits(
        index: p.Infra.RopeSourceBindingIndex,
        *,
        package: str,
        moves: Mapping[str, str],
        edits: dict[tuple[int, int], p.Infra.SourceRewrite],
    ) -> p.Result[bool]:
        """Record executable import providers relocated by the module move.

        Returns:
            Successful admission or the package-escape refusal.

        """
        for declaration in index.import_layouts():
            if declaration.module_region is None:
                continue
            provider = "." * declaration.level + (declaration.module_name or "")
            if declaration.level > len(package.split(".")):
                return r[bool].fail("Module import provider escapes its package")
            absolute = (
                importlib.util.resolve_name(provider, package)
                if declaration.level
                else provider
            )
            relocated = moves.get(absolute)
            if relocated is not None:
                start, end = declaration.module_region
                edits[start, end] = FlextInfraModelsTransformers.SourceRewrite(
                    start=start, end=end, text=relocated
                )
        return r[bool].ok(value=True)

    @staticmethod
    def _canonical_installer(mapping: p.Infra.RopeSourceStringMapping) -> bool:
        """Return whether the mapping feeds the canonical lazy-export installer.

        Returns:
            True only for the bootstrap module's absolute installer binding.

        """
        installer = mapping.callee_binding
        return (
            FlextInfraUtilitiesRopeRuntimeTypes.imported_name(installer)
            and installer.imported_name == "install_lazy_exports"
            and installer.imported_module.module_name == c.Infra.LAZY_BOOTSTRAP_MODULE
            and installer.imported_module.level == 0
        )

    @staticmethod
    def _mapping_entries(
        mapping: p.Infra.RopeSourceStringMapping | SourceStringMapping,
    ) -> p.Result[tuple[tuple[str, tuple[str, ...], tuple[tuple[int, int], ...]], ...]]:
        """Read literals, optionally enclosed by the native MappingProxyType.

        Returns:
            The literal mapping entries, or the typed admission refusal.

        """
        result_type = r[
            tuple[tuple[str, tuple[str, ...], tuple[tuple[int, int], ...]], ...]
        ]
        entries = mapping.entries
        if entries is None:
            return result_type.fail("Lazy publication move requires a literal mapping")
        wrappers = mapping.wrapper_bindings
        if not wrappers:
            return result_type.ok(entries)
        if len(wrappers) != 1:
            return result_type.fail("Lazy publication move requires one native wrapper")
        wrapper = wrappers[0]
        if not (
            FlextInfraUtilitiesRopeRuntimeTypes.imported_name(wrapper)
            and wrapper.imported_name == "MappingProxyType"
            and wrapper.imported_module.module_name == "types"
            and wrapper.imported_module.level == 0
        ):
            return result_type.fail(
                "Lazy publication move requires the native MappingProxyType"
            )
        return result_type.ok(entries)

    @classmethod
    def _mapping_edits(
        cls,
        mapping: p.Infra.RopeSourceStringMapping,
        *,
        package: str,
        moves: Mapping[str, str],
        exports: Mapping[str, AbstractSet[str]] | None,
        edits: dict[tuple[int, int], p.Infra.SourceRewrite],
    ) -> p.Result[bool]:
        """Record relocated provider literals of one admitted installer mapping.

        Returns:
            Successful admission or the original typed publication refusal.

        """
        entries = cls._mapping_entries(mapping)
        if entries.failure:
            return r[bool].from_failure(entries)
        for key, values, regions in entries.value:
            if len(values) not in {1, 2}:
                return r[bool].fail(
                    "Lazy publication move requires a provider/attribute pair"
                )
            provider = values[0]
            if provider.startswith(".") and len(provider) - len(
                provider.lstrip(".")
            ) > len(package.split(".")):
                return r[bool].fail("Lazy publication provider escapes its package")
            absolute = (
                importlib.util.resolve_name(provider, package)
                if provider.startswith(".")
                else provider
            )
            relocated = moves.get(absolute)
            if relocated is None or (exports and key not in exports.get(relocated, ())):
                continue
            replacement = (
                "." + relocated[len(package) + 1 :]
                if relocated.startswith(f"{package}.")
                else relocated
            )
            literal = u.Cli.json_dumps(replacement)
            if literal.failure:
                return r[bool].from_failure(literal)
            start, end = regions[0]
            edits[start, end] = FlextInfraModelsTransformers.SourceRewrite(
                start=start, end=end, text=literal.value
            )
        return r[bool].ok(value=True)


__all__: list[str] = ["FlextInfraUtilitiesRopeMovePublication"]
