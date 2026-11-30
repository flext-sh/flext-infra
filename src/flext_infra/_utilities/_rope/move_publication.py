"""Native publication-token changes participating in source refactorings.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
import importlib.util
from collections.abc import Mapping, Set as AbstractSet
from pathlib import Path

from flext_cli import u

from flext_infra import c, p, r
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
        """Rename class publication tokens proven against the native snapshot.

        Returns:
            Exact literal edits, or a refusal before any source is published.

        """
        result_type = r[tuple[p.Infra.SourceRewrite, ...]]
        original = identity.rsplit("::", maxsplit=1)[-1].rsplit(".", maxsplit=1)[-1]
        selected = cls._class_publication_bindings(module, identity)
        if selected.failure:
            return result_type.from_failure(selected)
        if not selected.value:
            return result_type.ok(())
        edits: dict[tuple[int, int], p.Infra.SourceRewrite] = {}
        covered: set[str] = set()
        metadata: list[ast.expr] = []
        for mapping, linked_calls in cls._class_publication_mappings(
            module, selected.value
        ):
            planned = cls._class_publication_mapping_edits(
                module, mapping, selected.value, original, replacement
            )
            if planned.failure:
                return result_type.from_failure(planned)
            covered.update(planned.value)
            edits.update(
                ((edit.start, edit.end), edit)
                for changes in planned.value.values()
                for edit in changes
            )
            if original in planned.value:
                metadata.extend(
                    keyword.value
                    for call in linked_calls
                    for keyword in call.keywords
                    if keyword.arg in {"public_exports", "deferred_members"}
                )
        if covered != set(selected.value):
            return result_type.fail(
                "Selected class publication has no supported native mapping edits"
            )
        if original in selected.value:
            metadata.extend(
                node.value
                for node in module.get_ast().body
                if isinstance(node, ast.Assign | ast.AnnAssign)
                and node.value is not None
                and any(
                    isinstance(target, ast.Name) and target.id == "__all__"
                    for target in (
                        node.targets if isinstance(node, ast.Assign) else (node.target,)
                    )
                )
            )
            published = cls._class_publication_metadata_edits(
                module, metadata, original, replacement
            )
            if published.failure:
                return result_type.from_failure(published)
            edits.update(((edit.start, edit.end), edit) for edit in published.value)
        return result_type.ok(tuple(edits.values()))

    @staticmethod
    def _class_publication_bindings(
        module: p.Infra.RopeSourceModule,
        identity: str,
    ) -> p.Result[Mapping[str, p.Infra.SourceClassReference]]:
        """Select class exports by complete native identity without eager imports.

        Returns:
            Proven publication routes, or refusal of an incomplete source identity.

        """
        result_type = r[Mapping[str, p.Infra.SourceClassReference]]
        resource = module.get_resource()
        if resource is None or not identity or "::" not in identity:
            return result_type.fail(
                "Class publication requires a native source identity"
            )
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        package = module.get_name().removesuffix(".__init__")
        references = runtime.resolve_lazy_export_bindings(
            package,
            Path(resource.real_path),
            module.source_code,
            project=module.pycore.project,
            pymodule=module,
        )
        original = identity.rsplit("::", maxsplit=1)[-1].rsplit(".", maxsplit=1)[-1]
        candidates = {
            key: reference
            for key, reference in references.items()
            if reference.attributes
            and (key == original or reference.attributes == (original,))
        }
        if not candidates:
            return result_type.ok({})
        resolver = (
            FlextInfraUtilitiesRopeSourceBasesRuntime.source_member_resolver_factory(
                module.pycore.project,
                sources={package: (Path(resource.real_path), module.source_code)},
            )()
        )
        declaration = runtime.qualified_name(
            module.pycore.project,
            identity.partition("::")[2],
            module_name=identity.partition("::")[0],
        )
        return result_type.ok({
            key: reference
            for key, reference in candidates.items()
            if runtime.native_object_identity(resolver(reference).get_object())
            == identity
            and runtime.same_name(
                declaration,
                runtime.qualified_name(
                    module.pycore.project,
                    ".".join(reference.attributes),
                    module_name=reference.target,
                ),
            )
        })

    @classmethod
    def _class_publication_mappings(
        cls,
        module: p.Infra.RopeSourceModule,
        selected: Mapping[str, p.Infra.SourceClassReference],
    ) -> tuple[tuple[p.Infra.RopeSourceStringMapping, tuple[ast.Call, ...]], ...]:
        """Associate native mappings only with elected module-scope installer calls.

        Returns:
            Mapping declarations with their authenticated publication calls.

        """
        index = module.get_source_binding_index()
        calls = tuple(
            (node, node.func)
            for node in ast.walk(module.get_ast())
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and module.get_scope().get_inner_scope_for_line(node.lineno).get_kind()
            == c.Infra.RopeScopeKind.MODULE
        )
        admitted: list[
            tuple[p.Infra.RopeSourceStringMapping, tuple[ast.Call, ...]]
        ] = []
        for callee in {function.id for _call, function in calls}:
            for mapping in index.string_mapping_arguments(
                callee, c.Infra.LAZY_EXPORT_MAPPING_ARGUMENT_INDEX
            ):
                if (
                    not cls._canonical_installer(mapping)
                    or mapping.entries is None
                    or not any(
                        key in selected for key, _values, _regions in mapping.entries
                    )
                ):
                    continue
                linked_calls = tuple(
                    call
                    for call, function in calls
                    if function.id == callee
                    and len(call.args) > c.Infra.LAZY_EXPORT_MAPPING_ARGUMENT_INDEX
                    and cls._publication_installer_binding(
                        FlextInfraUtilitiesRopeRuntimeModules.resolve_symbol(
                            module.get_scope(), function
                        )
                    )
                    and (
                        argument := cls._class_publication_expression(
                            module,
                            call.args[c.Infra.LAZY_EXPORT_MAPPING_ARGUMENT_INDEX],
                            unwrap=True,
                        )
                    )
                    is not None
                    and index.lines[argument] == mapping.region
                )
                if linked_calls:
                    admitted.append((mapping, linked_calls))
        return tuple(admitted)

    @classmethod
    def _class_publication_mapping_edits(
        cls,
        module: p.Infra.RopeSourceModule,
        mapping: p.Infra.RopeSourceStringMapping,
        selected: Mapping[str, p.Infra.SourceClassReference],
        original: str,
        replacement: str,
    ) -> p.Result[Mapping[str, tuple[p.Infra.SourceRewrite, ...]]]:
        """Plan key-owned token changes from one admitted native mapping.

        Returns:
            Exact edits by covered publication, or an admission/collision refusal.

        """
        result_type = r[Mapping[str, tuple[p.Infra.SourceRewrite, ...]]]
        entries = cls._mapping_entries(mapping)
        if entries.failure:
            return result_type.from_failure(entries)
        literal = next(
            (
                node
                for node in ast.walk(module.get_ast())
                if isinstance(node, ast.Dict)
                and module.get_source_binding_index().lines[node] == mapping.region
            ),
            None,
        )
        if literal is None:
            return result_type.fail("Class publication lacks native key spans")
        keys = [key for key, _values, _regions in entries.value]
        planned: dict[str, tuple[p.Infra.SourceRewrite, ...]] = {}
        for entry in entries.value:
            if entry[0] not in selected or not cls._class_publication_entry_matches(
                module, entry, selected[entry[0]]
            ):
                continue
            if keys.count(entry[0]) != 1:
                return result_type.fail("Selected class publication key is ambiguous")
            if entry[0] == original and replacement in keys:
                return result_type.fail("Class publication destination is occupied")
            changed = cls._class_publication_entry_edits(
                module, literal, entry, original, replacement
            )
            if changed.failure:
                return result_type.from_failure(changed)
            planned[entry[0]] = changed.value
        return result_type.ok(planned)

    @staticmethod
    def _class_publication_entry_matches(
        module: p.Infra.RopeSourceModule,
        entry: tuple[str, tuple[str, ...], tuple[tuple[int, int], ...]],
        reference: p.Infra.SourceClassReference,
    ) -> bool:
        """Require this entry to retain the route whose identity was proven.

        Returns:
            Whether the provider and explicit attribute match the selected route.

        """
        if len(entry[1]) not in {1, 2}:
            return False
        provider = entry[1][0]
        absolute = (
            importlib.util.resolve_name(
                provider, module.get_name().removesuffix(".__init__")
            )
            if provider.startswith(".")
            else provider
        )
        attribute = entry[1][1] if len(entry[1]) > 1 else entry[0]
        return absolute == reference.target and (attribute,) == reference.attributes

    @classmethod
    def _class_publication_entry_edits(
        cls,
        module: p.Infra.RopeSourceModule,
        literal: ast.Dict,
        entry: tuple[str, tuple[str, ...], tuple[tuple[int, int], ...]],
        original: str,
        replacement: str,
    ) -> p.Result[tuple[p.Infra.SourceRewrite, ...]]:
        """Plan a proven key and attribute without changing an explicit alias.

        Returns:
            The native identifier edits, or refusal of a missing key region.

        """
        result_type = r[tuple[p.Infra.SourceRewrite, ...]]
        tokens: list[tuple[int, int]] = []
        if entry[0] == original:
            key_node = next(
                (
                    node
                    for node in literal.keys
                    if isinstance(node, ast.Constant) and node.value == original
                ),
                None,
            )
            if key_node is None:
                return result_type.fail("Class publication key has no native span")
            start, end = module.get_source_binding_index().lines[key_node]
            if start is None or end is None:
                return result_type.fail("Class publication key has no native span")
            tokens.append((start, end))
        if len(entry[1]) > 1 and entry[1][1] == original:
            tokens.append(entry[2][1])
        return result_type.ok(
            tuple(
                cls._class_publication_literal_edit(
                    module.source_code, region, original, replacement
                )
                for region in tokens
            )
        )

    @classmethod
    def _class_publication_metadata_edits(
        cls,
        module: p.Infra.RopeSourceModule,
        expressions: list[ast.expr],
        original: str,
        replacement: str,
    ) -> p.Result[tuple[p.Infra.SourceRewrite, ...]]:
        """Retarget the selected name in authenticated publication sequences.

        Returns:
            Native metadata edits, or refusal of unsupported literal ownership.

        """
        result_type = r[tuple[p.Infra.SourceRewrite, ...]]
        edits: dict[tuple[int, int], p.Infra.SourceRewrite] = {}
        index = module.get_source_binding_index()
        for expression in expressions:
            value = cls._class_publication_expression(module, expression)
            if isinstance(value, ast.Constant) and value.value is None:
                continue
            if not isinstance(value, ast.List | ast.Tuple | ast.Set) or not all(
                isinstance(item, ast.Constant) and isinstance(item.value, str)
                for item in value.elts
            ):
                return result_type.fail(
                    "Class publication metadata is not a literal sequence"
                )
            for item in value.elts:
                if (
                    not isinstance(item, ast.Constant)
                    or not isinstance(item.value, str)
                    or item.value != original
                ):
                    continue
                start, end = index.lines[item]
                if start is None or end is None:
                    return result_type.fail(
                        "Class publication metadata has no native span"
                    )
                edit = cls._class_publication_literal_edit(
                    module.source_code, (start, end), item.value, replacement
                )
                edits[edit.start, edit.end] = edit
        return result_type.ok(tuple(edits.values()))

    @staticmethod
    def _class_publication_expression(
        module: p.Infra.RopeSourceModule,
        expression: ast.expr,
        *,
        unwrap: bool = False,
    ) -> ast.expr | None:
        """Follow single local assignments using the already parsed native nodes.

        Returns:
            The original expression node, or no unique local source ownership.

        """
        visited: set[int] = set()
        while id(expression) not in visited:
            visited.add(id(expression))
            if isinstance(expression, ast.Name):
                binding = FlextInfraUtilitiesRopeRuntimeModules.resolve_symbol(
                    module.get_scope(), expression
                )
                if (
                    not FlextInfraUtilitiesRopeRuntimeTypes.assigned_name(binding)
                    or len(binding.assignments) != 1
                    or binding.get_definition_location()[0] is not module
                ):
                    return None
                assigned = binding.assignments[0].ast_node
                if not isinstance(assigned, ast.expr):
                    return None
                expression = assigned
            elif (
                unwrap
                and isinstance(expression, ast.Call)
                and len(expression.args) == 1
                and not expression.keywords
            ):
                expression = expression.args[0]
            else:
                return expression
        return None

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
        mapping: p.Infra.RopeSourceStringMapping,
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
