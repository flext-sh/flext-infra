"""Native publication-token changes participating in source refactorings.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import importlib.util
from collections.abc import Mapping, Set as AbstractSet
from pathlib import Path

from flext_cli import u

from flext_infra import c, m, p, r, t
from flext_infra._models import FlextInfraModelsTransformers
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeRuntimeModules,
    FlextInfraUtilitiesRopeRuntimeRefactors,
    FlextInfraUtilitiesRopeRuntimeTypes,
    FlextInfraUtilitiesRopeSourceBasesRuntime,
)


class FlextInfraUtilitiesRopeMovePublication:
    """Keep lazy publications inside the native source transaction."""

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
        for mapping in index.string_mapping_arguments(
            "install_lazy_exports", c.Infra.LAZY_EXPORT_MAPPING_ARGUMENT_INDEX
        ):
            if not cls._canonical_installer(mapping):
                continue
            literals = cls._mapping_edits(
                mapping, package=package, moves=moves, exports=exports, edits=edits
            )
            if literals.failure:
                return r[str].from_failure(literals)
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
    def class_rename_publication_edits(
        cls,
        module: p.Infra.RopeSourceModule,
        *,
        identity: str,
        replacement: str,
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
        original = identity.rpartition("::")[2].rsplit(".", maxsplit=1)[-1]
        mappings = cls._class_publication_mappings(module, index)
        if original in module.source_code and any(
            mapping.entries is None for mapping in mappings
        ):
            return result_type.fail("Class publication has an ambiguous native mapping")

        edits: tuple[p.Infra.SourceRewrite, ...] = ()
        for mapping in mappings:
            keys = cls._class_publication_keys(module, mapping, identity)
            if not keys:
                continue
            if len(mappings) != 1:
                refusal = "Class publication requires one owned installer"
            elif not cls._owns_class_publication_namespace(module, mapping):
                refusal = "Class publication requires the current module namespace"
            else:
                entries = cls._mapping_entries(mapping)
                if entries.failure:
                    return result_type.from_failure(entries)
                cls._require_exclusive_literal(
                    module, index, mapping.region, mapping.argument_region
                )
                edits = cls._class_publication_edits(
                    module, index, mapping, keys, (original, replacement)
                )
                break
            return result_type.fail(refusal)
        return result_type.ok(edits)

    @classmethod
    def _class_publication_mappings(
        cls, module: p.Infra.RopeSourceModule, index: t.Infra.RopeNativeBindingIndex
    ) -> tuple[t.Infra.RopeNativeStringMapping, ...]:
        """Select module-scope calls by the installer's native import provenance.

        Returns:
            The authenticated installer mapping facts from the source snapshot.

        """
        scope = module.get_scope()
        return tuple(
            mapping
            for mapping in index.string_mapping_arguments(
                "install_lazy_exports",
                c.Infra.LAZY_EXPORT_MAPPING_ARGUMENT_INDEX,
                keyword="lazy_imports",
                sequence_keywords=("public_exports", "deferred_members"),
                argument_selectors=(0, 1, "module_name", "module_globals"),
            )
            if mapping.structural_scope is scope
            and cls._class_publication_installer(mapping)
        )

    @staticmethod
    def _class_publication_installer(mapping: t.Infra.RopeNativeStringMapping) -> bool:
        """Authenticate direct imports and qualified calls with the same supplier.

        Returns:
            Whether the binding denotes the declared absolute lazy installer.

        """
        types = FlextInfraUtilitiesRopeRuntimeTypes
        binding = mapping.callee_binding
        if not types.native_name(binding):
            return False
        modules = (
            c.Infra.LAZY_BOOTSTRAP_ROOT_PACKAGE,
            c.Infra.LAZY_BOOTSTRAP_MODULE,
        )
        if mapping.callee_member is None:
            return (
                types.imported_name(binding)
                and binding.imported_name == "install_lazy_exports"
                and binding.imported_module.module_name in modules
                and binding.imported_module.level == 0
            )
        return (
            mapping.callee_member == "install_lazy_exports"
            and types.imported_module(binding)
            and binding.module_name in modules
            and binding.level == 0
        )

    @staticmethod
    def _owns_class_publication_namespace(
        module: p.Infra.RopeSourceModule, mapping: t.Infra.RopeNativeStringMapping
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
        if len(module_names) != 1 or len(namespaces) != 1:
            return False
        namespace = namespaces[0]
        binding = namespace.binding
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        return (
            module_names[0].name == "__name__"
            and module_names[0].call_arity is None
            and "__name__" not in module.get_scope().get_defined_names()
            and namespace.call_arity == (0, 0)
            and FlextInfraUtilitiesRopeRuntimeTypes.native_name(binding)
            and runtime.same_name(
                runtime.qualified_name(
                    module.pycore.project, "globals", module_name="builtins"
                ),
                binding,
            )
        )

    @classmethod
    def _class_publication_keys(
        cls,
        module: p.Infra.RopeSourceModule,
        mapping: t.Infra.RopeNativeStringMapping,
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
        if len(values) not in {1, 2}:
            message = "Class publication requires a provider or provider/attribute pair"
            raise ValueError(message)
        provider, *attributes = values
        attribute = attributes[0] if attributes else key
        return m.Infra.SourceClassReference(
            target=importlib.util.resolve_name(provider, package),
            attributes=(attribute,) if attribute else (),
            qualified_base=f"{package}.{key}",
        )

    @classmethod
    def _class_publication_edits(
        cls,
        module: p.Infra.RopeSourceModule,
        index: t.Infra.RopeNativeBindingIndex,
        mapping: t.Infra.RopeNativeStringMapping,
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
        if original in keys and (
            replacement in names
            or replacement in module.get_scope().get_defined_names()
        ):
            message = "Class publication destination is occupied"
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
            tokens.update(
                cls._class_publication_metadata(module, index, mapping, rename)
            )
        return tuple(
            cls._class_publication_literal_edit(
                module.source_code, span, original, replacement
            )
            for span in sorted(tokens)
        )

    @classmethod
    def _class_publication_metadata(
        cls,
        module: p.Infra.RopeSourceModule,
        index: t.Infra.RopeNativeBindingIndex,
        mapping: t.Infra.RopeNativeStringMapping,
        rename: tuple[str, str],
    ) -> tuple[tuple[int, int], ...]:
        """Preserve metadata outside the selected installer and refuse shared literals.

        Returns:
            The original identifier tokens belonging to the selected call.

        Raises:
            ValueError: Metadata ownership, literal shape, or destination is ambiguous.

        """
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
                module, index, argument.region, argument.argument_region
            )
            regions.extend(selected)

        # The installer replaces any previous __all__. A later write belongs
        # to its own declaration, so it cannot authorize rewriting the call.
        call_region = mapping.call_region
        if call_region is None:
            message = "Class publication requires an owned installer region"
            raise ValueError(message)
        for assignment in index.assignment_layouts(
            name="__all__", include_string_tokens=True
        ):
            if assignment.region[0] < call_region[1] or assignment.value is None:
                continue
            if assignment.string_tokens is None or any(
                name in rename for name, _span in assignment.string_tokens
            ):
                message = "Class publication __all__ has a separate later owner"
                raise ValueError(message)
        return tuple(regions)

    @staticmethod
    def _require_exclusive_literal(
        module: p.Infra.RopeSourceModule,
        index: t.Infra.RopeNativeBindingIndex,
        literal: tuple[int, int],
        argument: tuple[int, int] | None,
    ) -> None:
        """Prove a literal use or a single-use chain of native local bindings.

        Raises:
            ValueError: A source literal has shared, ambiguous, or untracked uses.

        """
        resource = module.get_resource()
        message = "Class publication literal is shared or has no unique source owner"
        if argument is None or resource is None:
            raise ValueError(message)
        if argument[0] <= literal[0] < literal[1] <= argument[1]:
            return
        assignments = index.assignment_layouts()
        runtime = FlextInfraUtilitiesRopeRuntimeModules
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
            definition = elected[0].targets[0][1]
            uses = tuple(
                location
                for location in runtime.runtime_find_occurrences(
                    module.pycore.project,
                    resource,
                    definition[0],
                    resources=None,
                    in_hierarchy=False,
                )
                if not (
                    location.resource is not None
                    and location.resource.real_path == resource.real_path
                    and definition[0] <= location.offset < definition[1]
                )
            )
            if len(uses) != 1:
                break
            use = uses[0]
            if use.resource is None or use.resource.real_path != resource.real_path:
                break
            offset = use.offset
            if offset <= lower:
                break
            if argument[0] <= offset < argument[1]:
                return
            lower, upper = offset, offset + 1
        raise ValueError(message)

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

    @classmethod
    def _canonical_installer(cls, mapping: p.Infra.RopeSourceStringMapping) -> bool:
        """Return whether the mapping feeds the canonical lazy-export installer.

        Returns:
            True only for the bootstrap module's absolute installer binding.

        """
        return cls._publication_installer_binding(mapping.callee_binding)

    @staticmethod
    def _publication_installer_binding(
        installer: p.Infra.RopePyName | None,
    ) -> bool:
        """Authenticate the canonical installer without evaluating its module.

        Returns:
            Whether native import metadata names the bootstrap installer.

        """
        return (
            FlextInfraUtilitiesRopeRuntimeTypes.imported_name(installer)
            and installer.imported_name == "install_lazy_exports"
            and installer.imported_module.module_name == c.Infra.LAZY_BOOTSTRAP_MODULE
            and installer.imported_module.level == 0
        )

    @staticmethod
    def _mapping_entries(
        mapping: p.Infra.RopeSourceStringMapping | t.Infra.RopeNativeStringMapping,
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
            FlextInfraUtilitiesRopeRuntimeTypes.native_name(wrapper)
            and FlextInfraUtilitiesRopeRuntimeTypes.imported_name(wrapper)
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
