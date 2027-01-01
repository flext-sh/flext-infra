"""Census-derived constant consumer cutover across declared workspace members.

Declaration owners are not constant consumers. Equal literal bytes do not prove
shared domain identity: enum vocabularies, builtin names and prose retain their
declaring contracts. Consumer rewrites exclude constant-definition sources and
must not introduce a reference to the facade being assembled. Explicit upstream
bindings and their genuine consumer defaults remain valid.
Literal rewrites replace complete native literal regions, never a prefix inside
another word or quoted payload; grammatical validity does not prove domain ownership.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import builtins
import operator
from collections.abc import Iterator, Mapping, MutableMapping, MutableSequence, Sequence
from pathlib import Path

from flext_cli import cli
from flext_core import u

from flext_infra import c, e, m, p, r, t
from flext_infra._utilities import (
    FlextInfraUtilitiesCodegenNamespace,
    FlextInfraUtilitiesProjectManagedArtifacts,
    FlextInfraUtilitiesWorkspaceSnapshot,
)
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeClassMove,
    FlextInfraUtilitiesRopeCore,
    FlextInfraUtilitiesRopeRuntimeModules,
    FlextInfraUtilitiesRopeRuntimeRefactors,
    FlextInfraUtilitiesRopeRuntimeTypes,
    FlextInfraUtilitiesRopeStructure,
)
from flext_infra._utilities._semantic_cutover import (
    FlextInfraUtilitiesDeclarationPayload,
    FlextInfraUtilitiesSemanticConstantSources,
    FlextInfraUtilitiesSemanticContracts,
    FlextInfraUtilitiesSemanticCutoverEdits,
    FlextInfraUtilitiesSemanticLiteralElection,
)


class FlextInfraUtilitiesSemanticConstantConsumers(
    FlextInfraUtilitiesSemanticCutoverEdits,
    FlextInfraUtilitiesSemanticConstantSources,
    FlextInfraUtilitiesSemanticLiteralElection,
):
    """Derive constant paths from declarations and rewrite proven bindings."""

    @classmethod
    def _producer_sources(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
    ) -> tuple[tuple[Path, str], ...]:
        """Return editable sources inside the producer root in stable order.

        Returns:
            The producer-root sources only; consumer roots supply references,
            never structural constant edits.

        """
        root = Path(workspace.repository_root).resolve()
        return tuple(
            (path, source)
            for path, source in cls._editable_sources(sources)
            if path.resolve().is_relative_to(root)
        )

    @classmethod
    def _plan_constant_consumers(
        cls,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
    ) -> p.ResultView[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Compose constant effects under their original source authority.

        Returns:
            The complete edits against the original immutable source inventory.

        """
        working = dict(sources)
        changes: MutableMapping[Path, list[str]] = {}
        retired: set[Path] = set()
        source_project = rope_workspace.rope_project

        def collect_edits(edits: Sequence[p.Infra.SemanticMigrationEdit]) -> None:
            """Accumulate phase edits against their original source witnesses."""
            for edit in edits:
                working[edit.file_path] = edit.updated_source
                changes.setdefault(edit.file_path, []).extend(edit.changes)
                if edit.retire_file:
                    retired.add(edit.file_path)

        with (
            rope_workspace.open_workspace(
                rope_workspace.repository_root,
                rope_repository_root=rope_workspace.rope_repository_root,
                source_project=source_project,
            ) as workspace,
        ):
            workspace.ambiguous_literal_recorder = (
                rope_workspace.ambiguous_literal_recorder
            )
            result = cls._constant_declarations(workspace, working)
            if result.failure:
                return result
            collect_edits(result.value)
            with FlextInfraUtilitiesWorkspaceSnapshot.workspace_planned_source_view(
                source_project, working
            ) as project:
                for phase in (
                    cls._relocate_constant_declarations,
                    cls._retire_flat_constant_declarations,
                    cls._plan_constant_imports,
                ):
                    result = phase(workspace, working, project=project)
                    if result.failure:
                        return result
                    collect_edits(result.value)
        return r[tuple[p.Infra.SemanticMigrationEdit, ...]].ok(
            tuple(
                m.Infra.SemanticMigrationEdit(
                    file_path=path,
                    original_source=sources.get(path),
                    updated_source=working[path],
                    retire_file=path in retired,
                    changes=tuple(changes[path]),
                )
                for path in sorted(changes)
                if path not in sources
                or working[path] != sources[path]
                or path in retired
            )
        )

    @classmethod
    def _retire_flat_constant_declarations(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
        *,
        project: p.Infra.RopeProject,
    ) -> p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Retire flat facts only at equivalent explicit authored class owners.

        Returns:
            Authenticated declaration retirements for the shared candidate.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        with FlextInfraUtilitiesWorkspaceSnapshot.workspace_planned_source_view(
            project, sources
        ):

            def rewrite(path: Path, source: str) -> t.Infra.TransformResult:
                convention = workspace.convention(path)
                if (
                    convention.module_policy.expected_alias != "c"
                    or not convention.package_name
                ):
                    return source, ()
                public = cls._constant_public_paths(
                    project, convention.package_name, local_namespaces_only=True
                )
                facade = public.get("c")
                if (
                    facade is None
                    or (owner_module := facade.get_object().get_module()) is None
                ):
                    return source, ()
                edits: list[p.Infra.SourceRewrite] = []
                for flat, destinations in cls._constant_destinations(
                    public, owner_module
                ).items():
                    binding = public.get(flat)
                    if binding is None:
                        continue
                    module, line = runtime.definition_location(binding)
                    if module is None or line is None:
                        continue
                    resource = module.get_module().get_resource()
                    if resource is None or resource.real_path != str(path):
                        continue
                    if len(destinations) != 1:
                        msg = (
                            f"constant has ambiguous explicit owners: "
                            f"{path}:{flat}: {destinations}"
                        )
                        raise e.ValidationError(
                            msg, context={c.Infra.MOD_FAILURE_MODULE_KEY: str(path)}
                        )
                    if not cls._equivalent_constant_declarations(
                        project, sources, binding, public[destinations[0]]
                    ):
                        continue
                    edits.extend(
                        m.Infra.SourceRewrite(
                            start=statement.start_offset,
                            end=statement.end_offset,
                            text="",
                        )
                        for statement in (
                            FlextInfraUtilitiesRopeStructure.logical_statements(source)
                        )
                        if cls._binding_statement_matches(
                            module,
                            statement,
                            binding,
                            line,
                        )
                    )
                resource = project.get_resource(
                    path.relative_to(Path(project.root.real_path)).as_posix()
                )
                return (
                    FlextInfraUtilitiesRopeRuntimeRefactors.content_change(
                        resource, source, edits
                    ).new_contents,
                    ("retired equivalent flat constants into explicit class owners",)
                    if edits
                    else (),
                )

            return cls._semantic_edits(
                cls._producer_sources(workspace, sources), rewrite
            )

    @staticmethod
    def _is_constant_family_path(path: Path) -> bool:
        """Return whether a path lives in the constants family.

        Returns:
            Whether the path is in the constants family.

        """
        namespace = FlextInfraUtilitiesCodegenNamespace
        return namespace.facade_family_of_file(path.name) == "c" or any(
            namespace.facade_family_of_directory(parent.name) == "c"
            for parent in path.parents
        )

    @staticmethod
    def _module_name_for_source(project_root: Path, path: Path) -> str:
        """Derive a module name from a repository path.

        Returns:
            The dotted module name, or an empty string when outside the root.

        """
        try:
            relative = path.resolve().relative_to(project_root.resolve())
        except ValueError:
            return ""
        parts = list(relative.parts)
        if parts and parts[0] == c.Infra.DEFAULT_SRC_DIR:
            parts = parts[1:]
        if parts and parts[-1].endswith(c.Infra.EXT_PYTHON):
            parts[-1] = parts[-1][: -len(c.Infra.EXT_PYTHON)]
        return ".".join(part for part in parts if part)

    @classmethod
    def _constant_package_for_source(
        cls,
        project: p.Infra.RopeProject,
        project_root: Path,
        path: Path,
    ) -> str:
        """Find the owning package whose public ``c`` facade serves a source.

        Returns:
            The owning import package, or an empty string.

        """
        module_name = cls._module_name_for_source(project_root, path)
        if not module_name:
            return ""
        parts = module_name.split(".")
        facade = Path(c.Infra.CONSTANTS_PY).stem
        for length in range(len(parts), 0, -1):
            candidate = ".".join(parts[:length])
            if project.find_module(f"{candidate}.{facade}") is not None:
                return candidate
        return ""

    @classmethod
    def _constant_namespace_prefix(
        cls,
        destination_module: str,
        destination_class: str,
        public: Mapping[str, p.Infra.RopePyName],
    ) -> str:
        """Resolve the exact public facade path for one destination class.

        Returns:
            The public facade prefix, such as ``c``, ``c.Cli`` or ``c.Tests``.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        for reference, binding in public.items():
            if reference == "c":
                continue
            target = binding.get_object()
            if not FlextInfraUtilitiesRopeRuntimeTypes.abstract_class(target):
                continue
            module, _line = runtime.definition_location(binding)
            if module is None:
                continue
            if (
                module.get_module().get_name() == destination_module
                and target.get_name() == destination_class
            ):
                return reference
        if destination_module.split(".", 1)[0] == c.Infra.DIR_TESTS:
            return "c.Tests" if "c.Tests" in public else "c"
        return "c"

    @classmethod
    def _constant_import_map(
        cls,
        project: p.Infra.RopeProject,
        module: p.Infra.RopePyModule,
    ) -> Mapping[str, p.Infra.RopeImportInfo]:
        """Map each imported local name to its one-alias native import.

        Returns:
            The local-name to native-import mapping.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        imports = runtime.module_imports_for_pymodule(project, module)
        mapping: MutableMapping[str, p.Infra.RopeImportInfo] = {}
        for statement in imports.imports:
            info = statement.import_info
            if isinstance(info, p.Infra.RopeFromImport):
                for imported, alias in info.names_and_aliases:
                    mapping[alias or imported] = runtime.from_import(
                        info.module_name, info.level, ((imported, alias),)
                    )
            else:
                for imported, alias in info.names_and_aliases:
                    mapping[alias or imported.split(".")[0]] = runtime.normal_import((
                        (imported, alias),
                    ))
        return mapping

    @classmethod
    def _declarative_expression_imports(
        cls,
        project: p.Infra.RopeProject,
        module: p.Infra.RopePyModule,
        expression: str,
    ) -> tuple[p.Infra.RopeImportInfo, ...] | None:
        """Prove an expression uses only literals, builtins and imported values.

        Returns:
            The native imports the expression needs, or ``None`` when the
            expression is not proven declarative.

        """
        if not expression.strip():
            return ()
        refactors = FlextInfraUtilitiesRopeRuntimeRefactors
        words = refactors.word_finder(expression)
        imported = cls._constant_import_map(project, module)
        known_builtins = frozenset(dir(builtins)) | {
            "True",
            "False",
            "None",
            "Ellipsis",
        }
        allowed_calls = frozenset({
            "frozenset",
            "tuple",
            "MappingProxyType",
            "Path",
            "compile",
        })
        ignored = cls._declarative_ignored_regions(expression)
        if ignored is None:
            return None
        needed: list[p.Infra.RopeImportInfo] = []
        offset = 0
        while offset < len(expression):
            start, end = words.get_word_range(offset)
            if start == end or end <= offset:
                offset += 1
                continue
            if any(
                ignored_start < end and start < ignored_end
                for ignored_start, ignored_end in ignored
            ):
                offset = max(end, offset + 1)
                continue
            word = expression[start:end]
            if words.is_a_function_being_called(start) and word not in allowed_calls:
                return None
            resolved = cls._declarative_word_import(
                word,
                expression[:start].rstrip(),
                imported,
                known_builtins,
            )
            if resolved is None:
                return None
            for info in resolved:
                if info not in needed:
                    needed.append(info)
            offset = max(end, offset + 1)
        return tuple(needed)

    @staticmethod
    def _declarative_word_import(
        word: str,
        previous: str,
        imported: Mapping[str, p.Infra.RopeImportInfo],
        known_builtins: frozenset[str],
    ) -> tuple[p.Infra.RopeImportInfo, ...] | None:
        """Resolve the import needed for one word of a declarative expression.

        Returns:
            The needed imports, or ``None`` when the word is refused.

        """
        if word in {"lambda", "yield", "await"}:
            return None
        if previous.endswith(".") or word in known_builtins:
            return ()
        info = imported.get(word)
        return (info,) if info is not None else None

    @classmethod
    def _relocated_constant_annotation(
        cls,
        project: p.Infra.RopeProject,
        module: p.Infra.RopePyModule,
        scope: p.Infra.RopeScope,
        source: str,
        declaration: tuple[p.Infra.RopeSourceAssignmentLayout, str],
    ) -> tuple[str, tuple[p.Infra.RopeImportInfo, ...]] | None:
        """Convert one declaration annotation to the canonical ``ClassVar`` form.

        Returns:
            The annotation text and its imports, or ``None`` when unsafe.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        layout, value_text = declaration
        if layout.annotation is None:
            try:
                observed = FlextInfraUtilitiesRopeRuntimeRefactors.compiled_constant(
                    value_text
                )
            except (SyntaxError, TypeError, ValueError):
                return "ClassVar", ()
            if observed.success and type(observed.value) in {
                str,
                bytes,
                int,
                float,
                complex,
                bool,
            }:
                return f"ClassVar[{type(observed.value).__name__}]", ()
            return "ClassVar", ()
        raw = source[layout.annotation[0] : layout.annotation[1]].strip()
        if not raw:
            return "ClassVar", ()
        head = raw.split("[", 1)[0].strip()
        bound = runtime.expression_name(scope, head) if head.isidentifier() else None
        final_name = runtime.qualified_name(project, "typing.Final")
        classvar_name = runtime.qualified_name(project, "typing.ClassVar")
        inner = raw
        if bound is not None and (
            runtime.same_name(bound, final_name)
            or runtime.same_name(bound, classvar_name)
        ):
            inner = raw[len(head) :].strip()
            if inner.startswith("[") and inner.endswith("]"):
                inner = inner[1:-1].strip()
            else:
                inner = ""
        needed = (
            cls._declarative_expression_imports(project, module, inner) if inner else ()
        )
        if needed is None:
            return None
        return (f"ClassVar[{inner}]" if inner else "ClassVar"), needed

    @staticmethod
    def _is_enum_scope(
        project: p.Infra.RopeProject,
        scope: p.Infra.RopeScope,
    ) -> bool:
        """Return whether a class scope is an enum declaration.

        Returns:
            Whether the class inherits ``enum.Enum``.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        pyobject = getattr(scope, "pyobject", None)
        if pyobject is None:
            return False
        ancestry = FlextInfraUtilitiesDeclarationPayload.class_ancestry(pyobject)
        enum_type = runtime.qualified_name(project, "enum.Enum").get_object()
        return enum_type in ancestry

    @classmethod
    def _destination_class(
        cls,
        project: p.Infra.RopeProject,
        layout: p.Infra.RopeProjectLayout,
        target: Path,
        sources: Mapping[Path, str],
    ) -> str | None:
        """Elect the constants class of a destination module.

        Returns:
            The destination class name, or ``None`` when ambiguous.

        """
        namespace = FlextInfraUtilitiesCodegenNamespace
        types = FlextInfraUtilitiesRopeRuntimeTypes
        family = namespace.facade_families()["c"]
        prefix = namespace.project_prefix(
            target,
            project_layout=layout,
            source_project=project,
        )
        preferred = (
            f"{prefix}{family.suffix}{u.derive_class_stem(target.stem.strip('_'))}"
        )
        classes: list[str] = []
        source = sources.get(target)
        resource = (
            project.get_resource(
                target.relative_to(Path(project.root.real_path).resolve()).as_posix()
            )
            if source is not None or target.is_file()
            else None
        )
        if source is not None and resource is not None:
            runtime = FlextInfraUtilitiesRopeRuntimeModules
            module = runtime.build_string_module(project, source, resource=resource)
            classes = [
                scope.pyobject.get_name()
                for scope in module.get_scope().get_scopes()
                if scope.get_kind() == c.Infra.RopeScopeKind.CLASS
            ]
        elif (
            project.find_module(
                cls._module_name_for_source(layout.project_root, target)
            )
            is not None
            and resource is not None
        ):
            module = types.require_source_module(
                project.get_pymodule(resource, force_errors=True)
            )
            classes = [
                scope.pyobject.get_name()
                for scope in module.get_scope().get_scopes()
                if scope.get_kind() == c.Infra.RopeScopeKind.CLASS
            ]
        if not classes:
            return preferred
        if preferred in classes:
            return preferred
        if len(classes) == 1:
            return classes[0]
        matches = [
            name for name in classes if name.startswith(f"{prefix}{family.suffix}")
        ]
        return matches[0] if len(matches) == 1 else None

    @classmethod
    def _binding_layout(
        cls,
        sources: Mapping[Path, str],
        binding: p.Infra.RopePyName,
        name: str,
    ) -> tuple[p.Infra.RopeSourceAssignmentLayout, str] | None:
        """Find the native assignment layout of one binding.

        Returns:
            The assignment layout and its source text, or ``None``.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        types = FlextInfraUtilitiesRopeRuntimeTypes
        module, line = runtime.definition_location(binding)
        if module is None or line is None:
            return None
        module_obj = types.require_source_module(module)
        resource = module_obj.get_resource()
        if resource is None:
            return None
        path = Path(resource.real_path)
        source = sources.get(path, module_obj.source_code)
        scope = runtime.scope_at(module_obj, module_obj.lines.get_line_start(line))
        for layout_item in module_obj.get_source_binding_index().assignment_layouts(
            scope
        ):
            if layout_item.value is None:
                continue
            if any(target_name == name for target_name, _span in layout_item.targets):
                return layout_item, source
        return None

    @classmethod
    def _constant_value_equivalent(
        cls,
        sources: Mapping[Path, str],
        origin_scope: p.Infra.RopeScope,
        origin_value: str,
        target_binding: p.Infra.RopePyName,
        target_name: str,
    ) -> bool:
        """Compare inert values and references without evaluating either side.

        Returns:
            Whether both declarations prove the same constant value.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        refactors = FlextInfraUtilitiesRopeRuntimeRefactors
        located = cls._binding_layout(sources, target_binding, target_name)
        if located is None:
            return False
        target_layout, target_source = located
        if target_layout.value is None:
            return False
        target_value = target_source[
            target_layout.value[0] : target_layout.value[1]
        ].strip()
        if origin_value == target_value:
            return True
        try:
            left = refactors.compiled_constant(origin_value)
            right = refactors.compiled_constant(target_value)
        except (SyntaxError, TypeError, ValueError):
            left = right = None
        if left is not None and right is not None and left.success and right.success:
            return type(left.value) is type(right.value) and left.value == right.value
        if all(part.isidentifier() for part in origin_value.split(".")):
            resolved = runtime.expression_name(origin_scope, origin_value)
            return resolved is not None and runtime.same_name(resolved, target_binding)
        return False

    @classmethod
    def _relocation_reference(
        cls,
        path: Path,
        layout: p.Infra.RopeProjectLayout,
        public_ref: str,
        direct_ref: str,
    ) -> tuple[str, bool]:
        """Return one reference and whether it imports the concrete owner.

        Returns:
            The replacement reference and whether direct import is required.

        """
        root = layout.package_dir
        loaded = FlextInfraUtilitiesProjectManagedArtifacts.load_codegen_inputs(
            layout.project_root
        )
        runtime_names = (
            frozenset(
                FlextInfraUtilitiesCodegenNamespace.runtime_module_names(
                    project_name=layout.project_name,
                    codegen=loaded.value.spec,
                ).values()
            )
            if loaded.success
            else frozenset()
        )
        bootstrap = (path.parent == root and path.stem in runtime_names) or (
            path.parent.name == "_models"
            and path.parent.parent == root
            and path.stem == "pydantic"
        )
        if bootstrap or cls._is_constant_family_path(path):
            return direct_ref, True
        return public_ref, False

    @classmethod
    def _constant_reference_edits(
        cls,
        project: p.Infra.RopeProject,
        module: p.Infra.RopeSourceModule,
        target: tuple[str, p.Infra.RopePyName, Sequence[tuple[int, int]]],
        replacement: str,
        facade: p.Infra.RopePyName | None,
    ) -> tuple[p.Infra.SourceRewrite, ...]:
        """Rewrite every read of one binding, preserving attribute suffixes.

        Returns:
            The native source rewrites for every proven read.

        Raises:
            e.ValidationError: When the facade ``c`` is shadowed.

        """
        source = module.source_code
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        refactors = FlextInfraUtilitiesRopeRuntimeRefactors
        resource = module.get_resource()
        if resource is None:
            return ()
        finder = refactors.create_occurrence_finder(
            project,
            target[0],
            target[1],
            imports=False,
            options=m.Infra.RopeOccurrenceOptions(in_hierarchy=False),
        )
        ignored = cls._ignored_constant_regions(source)
        edits: list[p.Infra.SourceRewrite] = []
        for occurrence in finder.find_occurrences(resource=resource):
            if occurrence.is_defined():
                continue
            if any(
                start <= occurrence.offset < end
                for start, end in (*target[2], *ignored)
            ):
                continue
            start, end = occurrence.get_word_range()
            primary_start, _primary_end = occurrence.get_primary_range()
            replace_start = (
                primary_start
                if (
                    primary_start < start
                    and source[primary_start:start].rstrip().endswith(".")
                    and all(
                        part.isidentifier()
                        for part in source[primary_start:start].rstrip(".").split(".")
                    )
                )
                else start
            )
            if facade is not None:
                scope = runtime.scope_at(module, replace_start)
                existing = scope.lookup("c")
                if existing is not None and not runtime.same_name(facade, existing):
                    msg = f"constant facade c is shadowed in {resource.real_path}"
                    raise e.ValidationError(
                        msg,
                        context={c.Infra.MOD_FAILURE_MODULE_KEY: resource.real_path},
                    )
            edits.append(
                m.Infra.SourceRewrite(
                    start=replace_start,
                    end=end,
                    text=replacement,
                )
            )
        return tuple(edits)

    @staticmethod
    def _declarative_ignored_regions(
        expression: str,
    ) -> tuple[tuple[int, int], ...] | None:
        """Read ignored expression regions, refusing f-strings.

        Returns:
            The ignored regions, or ``None`` when an f-string is present.

        """
        regions: list[tuple[int, int]] = []
        for (
            start,
            end,
            metadata,
        ) in FlextInfraUtilitiesRopeRuntimeRefactors.ignored_regions(expression):
            prefix = metadata.get("prefix")
            if isinstance(prefix, str) and "f" in prefix.casefold():
                return None
            regions.append((start, end))
        return tuple(regions)

    @staticmethod
    def _ignored_constant_regions(
        source: str,
    ) -> tuple[tuple[int, int], ...]:
        """Read ignored source regions, keeping f-string expressions editable.

        Returns:
            The non-f-string ignored regions.

        """
        regions: list[tuple[int, int]] = []
        for (
            start,
            end,
            metadata,
        ) in FlextInfraUtilitiesRopeRuntimeRefactors.ignored_regions(source):
            prefix = metadata.get("prefix")
            if isinstance(prefix, str) and "f" in prefix.casefold():
                continue
            regions.append((start, end))
        return tuple(regions)

    @classmethod
    def _relocation_scopes(
        cls,
        project: p.Infra.RopeProject,
        module: p.Infra.RopeSourceModule,
    ) -> tuple[p.Infra.RopeScope, ...]:
        """Return the module and every nested non-enum class scope.

        Returns:
            The scopes whose direct assignments may declare constants.

        """
        module_scope = module.get_scope()
        scopes: list[p.Infra.RopeScope] = (
            [module_scope]
            if getattr(module_scope, "pyobject", None) is not None
            else []
        )
        pending = list(module_scope.get_scopes())
        while pending:
            child = pending.pop()
            if (
                child.get_kind() != c.Infra.RopeScopeKind.CLASS
                or getattr(child, "pyobject", None) is None
            ):
                continue
            if cls._is_enum_scope(project, child):
                continue
            scopes.append(child)
            pending.extend(child.get_scopes())
        return tuple(scopes)

    @classmethod
    def _constant_public_name(
        cls,
        project: p.Infra.RopeProject,
        _module: p.Infra.RopeSourceModule,
        scope: p.Infra.RopeScope,
        item: p.Infra.RopeSourceAssignmentLayout,
        source: str,
    ) -> str | None:
        """Return the public c name when the declaration is a constant.

        Returns:
            The upper-case public constant name, or ``None`` when not a constant.

        """
        if len(item.targets) != 1 or item.value is None:
            return None
        original_name = item.targets[0][0]
        if original_name.startswith("__") and original_name.endswith("__"):
            return None
        if original_name == "model_config":
            return None
        is_final = False
        if original_name.isupper():
            is_final = True
        elif item.annotation is not None:
            raw = source[item.annotation[0] : item.annotation[1]].strip()
            head = raw.split("[", 1)[0].strip()
            if head.isidentifier():
                bound = FlextInfraUtilitiesRopeRuntimeModules.expression_name(
                    scope, head
                )
                is_final = (
                    bound is not None
                    and FlextInfraUtilitiesRopeRuntimeModules.same_name(
                        bound,
                        FlextInfraUtilitiesRopeRuntimeModules.qualified_name(
                            project, "typing.Final"
                        ),
                    )
                )
        if not is_final:
            return None
        binding = scope.get_names().get(original_name)
        if (
            binding is None
            or not FlextInfraUtilitiesRopeRuntimeTypes.assigned_name(binding)
            or len(binding.assignments) != 1
        ):
            return None
        public_name = original_name.lstrip("_").upper()
        return public_name if public_name.isidentifier() else None

    @classmethod
    def _constant_expression_parts(
        cls,
        project: p.Infra.RopeProject,
        module: p.Infra.RopeSourceModule,
        scope: p.Infra.RopeScope,
        source: str,
        item: p.Infra.RopeSourceAssignmentLayout,
    ) -> (
        tuple[
            str,
            str,
            tuple[p.Infra.RopeImportInfo, ...],
            str,
            int,
        ]
        | None
    ):
        """Extract a proven constant value, annotation, imports and doc text.

        Returns:
            Value, annotation, needed imports, doc text and last offset, or
            ``None`` when the declaration cannot be relocated safely.

        """
        if item.value is None:
            return None
        value_text = source[item.value[0] : item.value[1]].strip()
        if not value_text:
            return None
        value_imports = cls._declarative_expression_imports(project, module, value_text)
        if value_imports is None:
            return None
        annotation = cls._relocated_constant_annotation(
            project, module, scope, source, (item, value_text)
        )
        if annotation is None:
            return None
        annotation_text, annotation_imports = annotation
        doc_text = ""
        end_offset = item.region[1]
        match getattr(item, "attribute_docstring", None):
            case (int() as doc_start, int() as doc_end) if (
                0 <= doc_start < doc_end <= len(source)
            ):
                doc_text = source[doc_start:doc_end].strip()
                end_offset = doc_end
            case _:
                pass
        imports_needed = tuple(dict.fromkeys((*value_imports, *annotation_imports)))
        return (
            value_text,
            annotation_text,
            imports_needed,
            doc_text,
            end_offset,
        )

    @staticmethod
    def _constant_move_span(
        module: p.Infra.RopeSourceModule,
        source: str,
        item: p.Infra.RopeSourceAssignmentLayout,
        end_offset: int,
    ) -> tuple[int, int]:
        """Return the whole-line source span of one constant declaration.

        Returns:
            The start and end offsets to remove.

        """
        lines = module.lines
        start_line = lines.get_line_number(item.region[0])
        end_line = lines.get_line_number(max(item.region[0], end_offset - 1))
        start = lines.get_line_start(start_line)
        end = min(lines.get_line_end(end_line) + 1, len(source))
        return start, end

    @classmethod
    def _constant_candidate(
        cls,
        context: tuple[
            p.Infra.RopeProject,
            p.Infra.RopeProjectLayout,
            str,
            MutableMapping[str, Mapping[str, p.Infra.RopePyName]],
            Mapping[Path, str],
            Path,
            str,
            p.Infra.RopeSourceModule,
        ],
        scope: p.Infra.RopeScope,
        item: p.Infra.RopeSourceAssignmentLayout,
    ) -> (
        tuple[
            str,
            str,
            p.Infra.RopePyName,
            tuple[str, str, tuple[p.Infra.RopeImportInfo, ...], str, int],
        ]
        | None
    ):
        """Read one declared constant and prove its native relocation data.

        Returns:
            The original/public names, binding and expression parts, or ``None``.

        """
        project, module, source = context[0], context[7], context[6]
        public_name = cls._constant_public_name(project, module, scope, item, source)
        if public_name is None:
            return None
        parts = cls._constant_expression_parts(project, module, scope, source, item)
        if parts is None:
            return None
        binding = scope.get_names().get(item.targets[0][0])
        if binding is None:
            return None
        return item.targets[0][0], public_name, binding, parts

    @classmethod
    def _constant_destination(
        cls,
        context: tuple[
            p.Infra.RopeProject,
            p.Infra.RopeProjectLayout,
            str,
            MutableMapping[str, Mapping[str, p.Infra.RopePyName]],
            Mapping[Path, str],
            Path,
            str,
            p.Infra.RopeSourceModule,
        ],
    ) -> tuple[Path, str, str] | None:
        """Elect the destination module, class and dotted module name.

        Returns:
            The destination tuple, or ``None`` when it cannot be elected.

        """
        project, layout, _package, _public, sources, path, _source, _module = context
        destination = FlextInfraUtilitiesRopeClassMove.family_declaration_target_file(
            project_root=layout.project_root,
            source_file=path,
            family="c",
        )
        destination_class = cls._destination_class(
            project, layout, destination, sources
        )
        if destination_class is None:
            return None
        destination_module = cls._module_name_for_source(
            layout.project_root, destination
        )
        if not destination_module:
            return None
        return destination, destination_class, destination_module

    @classmethod
    def _public_matches(
        cls,
        package_public: Mapping[str, p.Infra.RopePyName],
        public_name: str,
    ) -> tuple[str, ...] | None:
        """Return the unique public reference with the given terminal name.

        Returns:
            A zero- or one-item tuple, or ``None`` when the name is ambiguous.

        """
        matches = [
            reference
            for reference in package_public
            if reference.rsplit(".", 1)[-1] == public_name
        ]
        if len(matches) > 1:
            matches = list(
                cls._constant_declaring_references(package_public, tuple(matches))
            )
        return tuple(matches) if len(matches) <= 1 else None

    @classmethod
    def _schedule_new_constant(
        cls,
        context: t.Infra.ConstantRelocationContext,
        state: t.Infra.ConstantRelocationState,
        destination_info: tuple[Path, str, str],
        entry: tuple[str, str, str, tuple[p.Infra.RopeImportInfo, ...]],
    ) -> str | None:
        """Record a new constant insertion unless a conflicting value exists.

        Returns:
            The public reference to the new constant, or ``None`` on conflict.

        """
        destination, destination_class, destination_module = destination_info
        public_name, value_text, entry_text, imports_needed = entry
        insertions = state[1]
        destination_classes = state[2]
        planned_values = state[3]
        planned_refs = state[4]
        key = (destination, public_name)
        if key in planned_refs:
            if planned_values[key].strip() != value_text.strip():
                return None
            return planned_refs[key]
        package_public = context[3].setdefault(
            context[2], cls._constant_public_paths(context[0], context[2])
        )
        prefix = cls._constant_namespace_prefix(
            destination_module, destination_class, package_public
        )
        public_ref = f"{prefix}.{public_name}"
        planned_refs[key] = public_ref
        planned_values[key] = value_text
        insertions.setdefault(destination, []).append((
            public_name,
            entry_text,
            imports_needed,
        ))
        destination_classes[destination] = destination_class
        return public_ref

    @classmethod
    def _elect_constant_reference(
        cls,
        context: t.Infra.ConstantRelocationContext,
        state: t.Infra.ConstantRelocationState,
        scope: p.Infra.RopeScope,
        destination_info: tuple[Path, str, str],
        entry: tuple[str, str, str, tuple[p.Infra.RopeImportInfo, ...]],
    ) -> str | None:
        """Elect the existing or new public reference for one constant.

        Returns:
            The public reference, or ``None`` when relocating is unsafe.

        """
        public_name, value_text = entry[0], entry[1]
        package_public = context[3].setdefault(
            context[2], cls._constant_public_paths(context[0], context[2])
        )
        matches = cls._public_matches(package_public, public_name)
        if matches is None:
            return None
        if matches:
            public_ref = matches[0]
            if not cls._constant_value_equivalent(
                context[4],
                scope,
                value_text,
                package_public[public_ref],
                public_name,
            ):
                return None
            return public_ref
        return cls._schedule_new_constant(
            context,
            state,
            destination_info,
            entry,
        )

    @classmethod
    def _build_constant_move(
        cls,
        context: t.Infra.ConstantRelocationContext,
        state: t.Infra.ConstantRelocationState,
        scope: p.Infra.RopeScope,
        item: p.Infra.RopeSourceAssignmentLayout,
        candidate: tuple[
            str,
            str,
            p.Infra.RopePyName,
            tuple[str, str, tuple[p.Infra.RopeImportInfo, ...], str, int],
        ],
    ) -> (
        tuple[
            Path,
            str,
            str,
            str,
            p.Infra.RopePyName,
            tuple[int, int],
            str,
            str,
            str,
            str,
            str,
        ]
        | None
    ):
        """Build one relocation record from proven declaration data.

        Returns:
            The relocation tuple, or ``None`` when its destination is unsafe.

        """
        original_name, public_name, binding, parts = candidate
        value_text = parts[0]
        destination_info = cls._constant_destination(context)
        if destination_info is None:
            return None
        destination_class = destination_info[1]
        destination_module = destination_info[2]
        entry_text = f"{public_name}: {parts[1]} = {value_text}" + (
            f"\n{parts[3]}" if parts[3] else ""
        )
        public_ref = cls._elect_constant_reference(
            context,
            state,
            scope,
            destination_info,
            (public_name, value_text, entry_text, parts[2]),
        )
        if public_ref is None:
            return None
        declaration_span = cls._constant_move_span(
            context[7], context[6], item, parts[4]
        )
        return (
            context[5],
            context[7].get_name(),
            original_name,
            public_name,
            binding,
            declaration_span,
            public_ref,
            f"{destination_class}.{public_name}",
            destination_module,
            destination_class,
            destination_module.rpartition(".")[0],
        )

    @classmethod
    def _collect_constant_moves(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        project: p.Infra.RopeProject,
        sources: Mapping[Path, str],
    ) -> tuple[
        list[
            tuple[
                Path,
                str,
                str,
                str,
                p.Infra.RopePyName,
                tuple[int, int],
                str,
                str,
                str,
                str,
                str,
            ]
        ],
        MutableMapping[Path, list[tuple[str, str, tuple[p.Infra.RopeImportInfo, ...]]]],
        MutableMapping[Path, str],
        MutableMapping[tuple[Path, str], str],
        MutableMapping[tuple[Path, str], str],
        MutableMapping[str, Mapping[str, p.Infra.RopePyName]],
    ]:
        """Collect every proven constant relocation without editing sources.

        Returns:
            Moves, insertions, destination classes, planned values/references
            and the public-constant cache.

        """
        moves: list[
            tuple[
                Path,
                str,
                str,
                str,
                p.Infra.RopePyName,
                tuple[int, int],
                str,
                str,
                str,
                str,
                str,
            ]
        ] = []
        insertions: MutableMapping[
            Path, list[tuple[str, str, tuple[p.Infra.RopeImportInfo, ...]]]
        ] = {}
        destination_classes: MutableMapping[Path, str] = {}
        planned_values: MutableMapping[tuple[Path, str], str] = {}
        planned_refs: MutableMapping[tuple[Path, str], str] = {}
        public_cache: MutableMapping[str, Mapping[str, p.Infra.RopePyName]] = {}
        state = (
            moves,
            insertions,
            destination_classes,
            planned_values,
            planned_refs,
            public_cache,
        )
        for path, _source in cls._editable_sources(sources):
            context = cls._relocation_file_context(
                workspace, project, sources, public_cache, path
            )
            if context is None:
                continue
            cls._collect_file_relocation_moves(context, state)
        return (
            moves,
            insertions,
            destination_classes,
            planned_values,
            planned_refs,
            public_cache,
        )

    @classmethod
    def _relocation_file_context(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        project: p.Infra.RopeProject,
        sources: Mapping[Path, str],
        public_cache: MutableMapping[str, Mapping[str, p.Infra.RopePyName]],
        path: Path,
    ) -> (
        tuple[
            p.Infra.RopeProject,
            p.Infra.RopeProjectLayout,
            str,
            MutableMapping[str, Mapping[str, p.Infra.RopePyName]],
            Mapping[Path, str],
            Path,
            str,
            p.Infra.RopeSourceModule,
        ]
        | None
    ):
        """Build the per-file relocation context, or ``None`` when excluded.

        Returns:
            The file context, or ``None`` for unmanaged or non-constant modules.

        """
        root = Path(project.root.real_path).resolve()
        if not path.is_relative_to(root) or cls._is_constant_family_path(path):
            return None
        layout = workspace.convention(path).project_layout
        if layout is None:
            return None
        package = cls._constant_package_for_source(project, layout.project_root, path)
        if not package:
            return None
        resource = project.get_resource(path.relative_to(root).as_posix())
        if resource is None:
            return None
        module = FlextInfraUtilitiesRopeRuntimeTypes.require_source_module(
            project.get_pymodule(resource, force_errors=True)
        )
        return (
            project,
            layout,
            package,
            public_cache,
            sources,
            path,
            sources[path],
            module,
        )

    @classmethod
    def _collect_file_relocation_moves(
        cls,
        context: t.Infra.ConstantRelocationContext,
        state: t.Infra.ConstantRelocationState,
    ) -> None:
        """Collect relocation moves from every scope of one source file."""
        project, module = context[0], context[7]
        for scope in cls._relocation_scopes(project, module):
            for item in module.get_source_binding_index().assignment_layouts(scope):
                cls._plan_constant_item(context, state, scope, item)

    @classmethod
    def _plan_constant_item(
        cls,
        context: t.Infra.ConstantRelocationContext,
        state: t.Infra.ConstantRelocationState,
        scope: p.Infra.RopeScope,
        item: p.Infra.RopeSourceAssignmentLayout,
    ) -> None:
        """Collect one constant declaration when its relocation is proven."""
        candidate = cls._constant_candidate(context, scope, item)
        if candidate is None:
            return
        move = cls._build_constant_move(context, state, scope, item, candidate)
        if move is not None:
            state[0].append(move)

    @staticmethod
    def _resolve_from_import_module(
        module: p.Infra.RopeSourceModule,
        info: p.Infra.RopeFromImport,
    ) -> str:
        """Resolve a relative or absolute ``from`` import to its dotted module.

        Returns:
            The resolved absolute dotted module name.

        """
        if info.level <= 0:
            return info.module_name
        parts = module.get_name().split(".")
        base_parts = parts[: -info.level] if info.level < len(parts) else []
        return (
            ".".join((*base_parts, info.module_name))
            if info.module_name
            else ".".join(base_parts)
        )

    @classmethod
    def _rewrite_constant_file(
        cls,
        context: t.Infra.ConstantRewriteContext,
        path: Path,
        source: str,
    ) -> tuple[
        str,
        set[str],
        set[tuple[str, str]],
        MutableMapping[str, set[str]],
    ]:
        """Rewrite references and remove declarations for one source file.

        Returns:
            Updated source, public packages, direct owners and import removals.

        """
        project = context[0]
        evidence = cls._constant_file_evidence(context, path, source)
        if evidence is None:
            return source, set(), set(), {}
        module = evidence[0]
        rewrites, public_imports, direct_imports = cls._origin_reference_rewrites(
            evidence,
            context[3].get(path, ()),
        )
        imports = FlextInfraUtilitiesRopeRuntimeModules.module_imports_for_pymodule(
            project, module
        )
        import_removals: MutableMapping[str, set[str]] = {}
        output = (
            rewrites,
            public_imports,
            direct_imports,
            import_removals,
        )
        for statement in imports.imports:
            info = statement.import_info
            if isinstance(info, p.Infra.RopeFromImport):
                module_moves = context[4].get(
                    cls._resolve_from_import_module(module, info), ()
                )
                if module_moves:
                    cls._rewrite_imported_module(
                        evidence,
                        statement,
                        module_moves,
                        output,
                    )
                continue
            for imported_module, alias in info.names_and_aliases:
                module_moves = context[4].get(imported_module, ())
                local_name = alias or (
                    imported_module if "." not in imported_module else ""
                )
                if module_moves and local_name:
                    cls._rewrite_module_alias(
                        evidence,
                        statement,
                        local_name,
                        module_moves,
                        output,
                    )
        if not rewrites and not import_removals:
            return source, public_imports, direct_imports, import_removals
        resource = project.get_resource(
            path.relative_to(Path(project.root.real_path).resolve()).as_posix()
        )
        if resource is None:
            return source, public_imports, direct_imports, import_removals
        changed = (
            cls._apply_constant_rewrites(
                project,
                resource,
                source,
                rewrites,
                (public_imports, direct_imports),
            )
            if rewrites
            else source
        )
        if import_removals:
            changed = cls._remove_module_imports(
                project, resource, changed, import_removals
            )
        return changed, public_imports, direct_imports, import_removals

    @classmethod
    def _constant_file_evidence(
        cls,
        context: t.Infra.ConstantRewriteContext,
        path: Path,
        source: str,
    ) -> (
        tuple[
            p.Infra.RopeSourceModule,
            p.Infra.RopeProjectLayout,
            p.Infra.RopePyName | None,
            str,
        ]
        | None
    ):
        """Resolve the native module, layout, facade and package of one file.

        Returns:
            The evidence tuple, or ``None`` when the file has no layout.

        """
        project, workspace, public_cache, _by_origin, _by_module = context
        root = Path(project.root.real_path).resolve()
        resource = project.get_resource(path.relative_to(root).as_posix())
        if resource is None:
            return None
        module = FlextInfraUtilitiesRopeRuntimeTypes.require_source_module(
            project.get_pymodule(resource, force_errors=True)
        )
        layout = workspace.convention(path).project_layout
        if layout is None:
            return None
        package = cls._constant_package_for_source(project, layout.project_root, path)
        source_module = (
            module
            if module.source_code == source
            else FlextInfraUtilitiesRopeRuntimeModules.build_string_module(
                project, source, resource=resource
            )
        )
        facade = public_cache.get(package, {}).get("c")
        return source_module, layout, facade, package

    @classmethod
    def _origin_reference_rewrites(
        cls,
        evidence: tuple[
            p.Infra.RopeSourceModule,
            p.Infra.RopeProjectLayout,
            p.Infra.RopePyName | None,
            str,
        ],
        origin_moves: Sequence[
            tuple[
                Path,
                str,
                str,
                str,
                p.Infra.RopePyName,
                tuple[int, int],
                str,
                str,
                str,
                str,
                str,
            ]
        ],
    ) -> tuple[
        list[p.Infra.SourceRewrite],
        set[str],
        set[tuple[str, str]],
    ]:
        """Plan reference and removal edits for constants declared in one file.

        Returns:
            Rewrites, needed public packages and direct imports.

        """
        module, layout, facade, package = evidence
        resource = module.get_resource()
        if resource is None:
            return [], set(), set()
        protected = tuple(move[5] for move in origin_moves)
        rewrites: list[p.Infra.SourceRewrite] = []
        public_imports: set[str] = set()
        direct_imports: set[tuple[str, str]] = set()
        project = module.pycore.project
        path = Path(resource.real_path)
        for move in origin_moves:
            reference, direct = cls._relocation_reference(
                path, layout, move[6], move[7]
            )
            reference_edits = cls._constant_reference_edits(
                project,
                module,
                (move[2], move[4], protected),
                reference,
                None if direct else facade,
            )
            rewrites.extend(reference_edits)
            if reference_edits:
                if direct:
                    direct_imports.add((move[8], move[9]))
                else:
                    public_imports.add(package)
            rewrites.append(
                m.Infra.SourceRewrite(
                    start=move[5][0],
                    end=move[5][1],
                    text="",
                )
            )
        cls._preserve_emptied_class_bodies(module, origin_moves, rewrites)
        return rewrites, public_imports, direct_imports

    @staticmethod
    def _preserve_emptied_class_bodies(
        module: p.Infra.RopeSourceModule,
        origin_moves: Sequence[
            tuple[
                Path,
                str,
                str,
                str,
                p.Infra.RopePyName,
                tuple[int, int],
                str,
                str,
                str,
                str,
                str,
            ]
        ],
        rewrites: list[p.Infra.SourceRewrite],
    ) -> None:
        """Insert ``pass`` when removing all constants empties a class suite."""
        source = module.source_code
        lines = module.lines
        pending_scopes: list[p.Infra.RopeScope] = [module.get_scope()]
        while pending_scopes:
            scope = pending_scopes.pop()
            pending_scopes.extend(scope.get_scopes())
            if scope.get_kind() != c.Infra.RopeScopeKind.CLASS:
                continue
            body_start = lines.get_line_start(scope.get_body_start())
            body_end = min(lines.get_line_end(scope.get_end()) + 1, len(source))
            class_moves = [
                move
                for move in origin_moves
                if body_start <= move[5][0] and move[5][1] <= body_end
            ]
            if not class_moves:
                continue
            remaining = source[body_start:body_end]
            for start, end in sorted((move[5] for move in class_moves), reverse=True):
                rel_start = start - body_start
                rel_end = end - body_start
                remaining = remaining[:rel_start] + remaining[rel_end:]
            if any(
                line.strip() and not line.strip().startswith("#")
                for line in remaining.splitlines()
            ):
                continue
            first_span = min(move[5] for move in class_moves)
            body_line = lines.get_line(scope.get_body_start())
            indent = body_line[: len(body_line) - len(body_line.lstrip())] or "    "
            for idx, edit in enumerate(rewrites):
                if (edit.start, edit.end) == first_span:
                    rewrites[idx] = m.Infra.SourceRewrite(
                        start=edit.start,
                        end=edit.end,
                        text=f"{indent}pass\n",
                    )
                    break

    @classmethod
    def _constant_owner_class(cls, binding: p.Infra.RopePyName) -> str:
        """Return the immediate declaring class name of a constant binding.

        Returns:
            The class name, or an empty string for a module-level constant.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        module, line = runtime.definition_location(binding)
        if module is None or line is None:
            return ""
        module_obj = FlextInfraUtilitiesRopeRuntimeTypes.require_source_module(module)
        scope = runtime.scope_at(module_obj, module_obj.lines.get_line_start(line))
        return (
            scope.pyobject.get_name()
            if scope.get_kind() == c.Infra.RopeScopeKind.CLASS
            else ""
        )

    @staticmethod
    def _guard_unshadowed_facade(
        module: p.Infra.RopeSourceModule,
        resource: p.Infra.RopeResource,
        offset: int,
        facade: p.Infra.RopePyName | None,
    ) -> None:
        """Raise when ``c`` is shadowed at a rewritten constant read site.

        Raises:
            e.ValidationError: When ``c`` binds to another object.

        """
        if facade is None:
            return
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        existing = runtime.scope_at(module, offset).lookup("c")
        if existing is not None and not runtime.same_name(facade, existing):
            msg = f"constant facade c is shadowed in {resource.real_path}"
            raise e.ValidationError(
                msg,
                context={c.Infra.MOD_FAILURE_MODULE_KEY: resource.real_path},
            )

    @classmethod
    def _constant_class_attribute_edits(
        cls,
        project: p.Infra.RopeProject,
        module: p.Infra.RopeSourceModule,
        target: tuple[
            str,
            p.Infra.RopePyName,
            Mapping[str, tuple[str, bool]],
            Sequence[tuple[int, int]],
        ],
        facade: p.Infra.RopePyName | None,
    ) -> tuple[tuple[p.Infra.SourceRewrite, ...], bool, frozenset[str]]:
        """Rewrite imported class/module alias attribute reads to c references.

        Returns:
            The source rewrites, whether another alias use remains, and the
            constant names rewritten.

        """
        local_name, local_binding, replacements, protected = target
        resource = module.get_resource()
        if resource is None:
            return (), False, frozenset()
        source = module.source_code
        finder = FlextInfraUtilitiesRopeRuntimeRefactors.create_occurrence_finder(
            project,
            local_name,
            local_binding,
            imports=False,
            options=m.Infra.RopeOccurrenceOptions(in_hierarchy=False),
        )
        words = FlextInfraUtilitiesRopeRuntimeRefactors.word_finder(source)
        blocked = (*protected, *cls._ignored_constant_regions(source))
        edits: list[p.Infra.SourceRewrite] = []
        other_use = False
        used: set[str] = set()
        for occurrence in finder.find_occurrences(resource=resource):
            if occurrence.is_defined() or any(
                start <= occurrence.offset < end for start, end in blocked
            ):
                continue
            resolved = cls._alias_attribute_target(
                source, words, occurrence.get_word_range()
            )
            if resolved is None or resolved[1] not in replacements:
                other_use = True
                continue
            replacement, direct = replacements[resolved[1]]
            if not direct:
                cls._guard_unshadowed_facade(module, resource, resolved[0], facade)
            edits.append(
                m.Infra.SourceRewrite(
                    start=resolved[0], end=resolved[2], text=replacement
                )
            )
            used.add(resolved[1])
        return tuple(edits), other_use, frozenset(used)

    @classmethod
    def _alias_attribute_target(
        cls,
        source: str,
        words: p.Infra.RopeWorder,
        word_range: tuple[int, int],
    ) -> tuple[int, str, int] | None:
        """Read ``.ATTR`` immediately following an alias occurrence.

        Returns:
            ``(start, attr_name, attr_end)``, or ``None`` when not an attribute read.

        """
        dot = cls._skip_chain_trivia(source, word_range[1])
        if dot >= len(source) or source[dot] != ".":
            return None
        attr_start = cls._skip_chain_trivia(source, dot + 1)
        attr_first, attr_last = words.get_word_range(attr_start)
        if attr_first != attr_start or attr_last <= attr_first:
            return None
        return word_range[0], source[attr_first:attr_last], attr_last

    @classmethod
    def _rewrite_imported_module(
        cls,
        evidence: tuple[
            p.Infra.RopeSourceModule,
            p.Infra.RopeProjectLayout,
            p.Infra.RopePyName | None,
            str,
        ],
        statement: p.Infra.RopeImportStatement,
        module_moves: Sequence[
            tuple[
                Path,
                str,
                str,
                str,
                p.Infra.RopePyName,
                tuple[int, int],
                str,
                str,
                str,
                str,
                str,
            ]
        ],
        output: tuple[
            list[p.Infra.SourceRewrite],
            set[str],
            set[tuple[str, str]],
            MutableMapping[str, set[str]],
        ],
    ) -> None:
        """Rewrite direct and class-based imports of moved constants."""
        module = evidence[0]
        info = statement.import_info
        if not isinstance(info, p.Infra.RopeFromImport):
            return
        resource = module.get_resource()
        if resource is None:
            return
        import_start = module.lines.get_line_start(statement.start_line)
        import_end = min(
            module.lines.get_line_end(statement.end_line) + 1,
            len(module.source_code),
        )
        for imported_name, alias in info.names_and_aliases:
            local_name = alias or imported_name
            local_binding = module.get_scope().get_names().get(local_name)
            if local_binding is None:
                continue
            corresponding = next(
                (move for move in module_moves if move[2] == imported_name),
                None,
            )
            if corresponding is not None:
                cls._rewrite_direct_import_constant(
                    evidence,
                    (local_name, local_binding, corresponding),
                    ((import_start, import_end),),
                    info.module_name,
                    output,
                )
                continue
            class_moves = tuple(
                move
                for move in module_moves
                if cls._constant_owner_class(move[4]) == imported_name
            )
            if class_moves:
                cls._rewrite_imported_class(
                    evidence,
                    (local_name, local_binding, info.module_name),
                    class_moves,
                    ((import_start, import_end),),
                    output,
                )

    @classmethod
    def _rewrite_direct_import_constant(
        cls,
        evidence: tuple[
            p.Infra.RopeSourceModule,
            p.Infra.RopeProjectLayout,
            p.Infra.RopePyName | None,
            str,
        ],
        imported: tuple[
            str,
            p.Infra.RopePyName,
            tuple[
                Path,
                str,
                str,
                str,
                p.Infra.RopePyName,
                tuple[int, int],
                str,
                str,
                str,
                str,
                str,
            ],
        ],
        protected: Sequence[tuple[int, int]],
        import_module_name: str,
        output: tuple[
            list[p.Infra.SourceRewrite],
            set[str],
            set[tuple[str, str]],
            MutableMapping[str, set[str]],
        ],
    ) -> None:
        """Rewrite one direct constant import to its c reference."""
        module = evidence[0]
        local_name, local_binding, move = imported
        resource = module.get_resource()
        if resource is None:
            return
        path = Path(resource.real_path)
        reference, direct = cls._relocation_reference(
            path, evidence[1], move[6], move[7]
        )
        edits = cls._constant_reference_edits(
            module.pycore.project,
            module,
            (local_name, local_binding, protected),
            reference,
            None if direct else evidence[2],
        )
        output[0].extend(edits)
        output[3].setdefault(import_module_name, set()).add(local_name)
        if edits:
            if direct:
                output[2].add((move[8], move[9]))
            else:
                output[1].add(evidence[3])

    @classmethod
    def _rewrite_imported_class(
        cls,
        evidence: tuple[
            p.Infra.RopeSourceModule,
            p.Infra.RopeProjectLayout,
            p.Infra.RopePyName | None,
            str,
        ],
        local: tuple[str, p.Infra.RopePyName, str],
        class_moves: Sequence[
            tuple[
                Path,
                str,
                str,
                str,
                p.Infra.RopePyName,
                tuple[int, int],
                str,
                str,
                str,
                str,
                str,
            ]
        ],
        protected: Sequence[tuple[int, int]],
        output: tuple[
            list[p.Infra.SourceRewrite],
            set[str],
            set[tuple[str, str]],
            MutableMapping[str, set[str]],
        ],
    ) -> None:
        """Rewrite reads through an imported class alias."""
        module = evidence[0]
        resource = module.get_resource()
        if resource is None:
            return
        path = Path(resource.real_path)
        replacements: MutableMapping[str, tuple[str, bool]] = {}
        origins: MutableMapping[str, tuple[str, str]] = {}
        for move in class_moves:
            reference, direct = cls._relocation_reference(
                path, evidence[1], move[6], move[7]
            )
            replacements[move[2]] = (reference, direct)
            origins[move[2]] = (move[8], move[9])
        edits, other_use, used = cls._constant_class_attribute_edits(
            module.pycore.project,
            module,
            (local[0], local[1], replacements, protected),
            evidence[2],
        )
        output[0].extend(edits)
        if not edits:
            return
        for name in used:
            _reference, direct = replacements[name]
            if direct:
                output[2].add(origins[name])
            else:
                output[1].add(evidence[3])
        if not other_use:
            output[3].setdefault(local[2], set()).add(local[0])

    @classmethod
    def _rewrite_module_alias(
        cls,
        evidence: tuple[
            p.Infra.RopeSourceModule,
            p.Infra.RopeProjectLayout,
            p.Infra.RopePyName | None,
            str,
        ],
        statement: p.Infra.RopeImportStatement,
        alias: str,
        module_moves: Sequence[
            tuple[
                Path,
                str,
                str,
                str,
                p.Infra.RopePyName,
                tuple[int, int],
                str,
                str,
                str,
                str,
                str,
            ]
        ],
        output: tuple[
            list[p.Infra.SourceRewrite],
            set[str],
            set[tuple[str, str]],
            MutableMapping[str, set[str]],
        ],
    ) -> None:
        """Rewrite reads through an imported module alias."""
        module = evidence[0]
        local_binding = module.get_scope().get_names().get(alias)
        if local_binding is None:
            return
        resource = module.get_resource()
        if resource is None:
            return
        path = Path(resource.real_path)
        replacements: MutableMapping[str, tuple[str, bool]] = {}
        origins: MutableMapping[str, tuple[str, str]] = {}
        for move in module_moves:
            if cls._constant_owner_class(move[4]):
                continue
            replacements[move[2]] = cls._relocation_reference(
                path, evidence[1], move[6], move[7]
            )
            origins[move[2]] = (move[8], move[9])
        if not replacements:
            return
        import_start = module.lines.get_line_start(statement.start_line)
        import_end = min(
            module.lines.get_line_end(statement.end_line) + 1,
            len(module.source_code),
        )
        edits, other_use, used = cls._constant_class_attribute_edits(
            module.pycore.project,
            module,
            (alias, local_binding, replacements, ((import_start, import_end),)),
            evidence[2],
        )
        output[0].extend(edits)
        if not edits:
            return
        for name in used:
            if replacements[name][1]:
                output[2].add(origins[name])
            else:
                output[1].add(evidence[3])
        if not other_use:
            output[3].setdefault(f"normal:{module_moves[0][1]}", set()).add(alias)

    @staticmethod
    def _apply_constant_rewrites(
        project: p.Infra.RopeProject,
        resource: p.Infra.RopeResource,
        source: str,
        rewrites: Sequence[p.Infra.SourceRewrite],
        imports: tuple[set[str], set[tuple[str, str]]],
    ) -> str:
        """Apply ordered rewrites and add the required imports.

        Returns:
            The rewired source.

        """
        ordered = tuple(
            rewrites[index]
            for index in sorted(
                range(len(rewrites)),
                key=lambda position: (
                    rewrites[position].start,
                    rewrites[position].end,
                ),
            )
        )
        changed = FlextInfraUtilitiesRopeRuntimeRefactors.content_change(
            resource, source, ordered
        ).new_contents
        public_imports, direct_imports = imports
        return (
            FlextInfraUtilitiesSemanticConstantConsumers._add_constant_imports(
                project,
                resource,
                changed,
                public_imports,
                direct_imports,
            )
            if public_imports or direct_imports
            else changed
        )

    @staticmethod
    def _index_constant_moves(
        moves: Sequence[
            tuple[
                Path,
                str,
                str,
                str,
                p.Infra.RopePyName,
                tuple[int, int],
                str,
                str,
                str,
                str,
                str,
            ]
        ],
    ) -> tuple[
        MutableMapping[
            Path,
            list[
                tuple[
                    Path,
                    str,
                    str,
                    str,
                    p.Infra.RopePyName,
                    tuple[int, int],
                    str,
                    str,
                    str,
                    str,
                    str,
                ]
            ],
        ],
        MutableMapping[
            str,
            list[
                tuple[
                    Path,
                    str,
                    str,
                    str,
                    p.Infra.RopePyName,
                    tuple[int, int],
                    str,
                    str,
                    str,
                    str,
                    str,
                ]
            ],
        ],
    ]:
        """Index relocation moves by origin path and origin module name.

        Returns:
            The path-indexed and module-indexed moves.

        """
        by_origin: MutableMapping[
            Path,
            list[
                tuple[
                    Path,
                    str,
                    str,
                    str,
                    p.Infra.RopePyName,
                    tuple[int, int],
                    str,
                    str,
                    str,
                    str,
                    str,
                ]
            ],
        ] = {}
        by_module: MutableMapping[
            str,
            list[
                tuple[
                    Path,
                    str,
                    str,
                    str,
                    p.Infra.RopePyName,
                    tuple[int, int],
                    str,
                    str,
                    str,
                    str,
                    str,
                ]
            ],
        ] = {}
        for move in moves:
            by_origin.setdefault(move[0], []).append(move)
            by_module.setdefault(move[1], []).append(move)
        return by_origin, by_module

    @classmethod
    def _rewrite_relocation_sources(
        cls,
        context: t.Infra.ConstantRewriteContext,
        sources: Mapping[Path, str],
    ) -> MutableMapping[Path, str]:
        """Rewrite every source that owns or reads a relocated constant.

        Returns:
            The updated source mapping.

        """
        root = Path(context[0].root.real_path).resolve()
        updated = dict(sources)
        for path, source in cls._editable_sources(sources):
            if path.is_relative_to(root):
                updated[path] = cls._rewrite_constant_file(context, path, source)[0]
        return updated

    @classmethod
    def _insert_relocation_destinations(
        cls,
        project: p.Infra.RopeProject,
        updated: MutableMapping[Path, str],
        insertions: Mapping[
            Path,
            list[tuple[str, str, tuple[p.Infra.RopeImportInfo, ...]]],
        ],
        destination_classes: Mapping[Path, str],
    ) -> None:
        """Insert planned constants into each destination constants module."""
        for destination, entries in insertions.items():
            destination_source = updated.get(destination)
            destination_class = destination_classes[destination]
            if destination_source is None:
                updated[destination] = cls._render_new_constants_module(
                    destination, destination_class, entries
                )
            else:
                updated[destination] = cls._insert_constants_into_module(
                    project,
                    destination,
                    destination_source,
                    destination_class,
                    entries,
                )

    @staticmethod
    def _relocation_edits(
        sources: Mapping[Path, str],
        updated: Mapping[Path, str],
    ) -> tuple[p.Infra.SemanticMigrationEdit, ...]:
        """Build the authenticated edits for every changed or created source.

        Returns:
            The relocation edits, with ``original_source=None`` for creations.

        """
        return tuple(
            m.Infra.SemanticMigrationEdit(
                file_path=path,
                original_source=sources.get(path),
                updated_source=updated[path],
                changes=("relocated constants into the c family",),
            )
            for path in sorted(updated)
            if path not in sources or updated[path] != sources[path]
        )

    @classmethod
    def _apply_constant_moves(
        cls,
        project: p.Infra.RopeProject,
        workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
        state: tuple[
            list[
                tuple[
                    Path,
                    str,
                    str,
                    str,
                    p.Infra.RopePyName,
                    tuple[int, int],
                    str,
                    str,
                    str,
                    str,
                    str,
                ]
            ],
            MutableMapping[
                Path,
                list[tuple[str, str, tuple[p.Infra.RopeImportInfo, ...]]],
            ],
            MutableMapping[Path, str],
            MutableMapping[str, Mapping[str, p.Infra.RopePyName]],
        ],
    ) -> p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Apply reference rewrites, insertions and edit construction.

        Returns:
            The signed relocation edits for the shared candidate.

        """
        moves, insertions, destination_classes, public_cache = state
        moves_by_origin, moves_by_module = cls._index_constant_moves(moves)
        context = (
            project,
            workspace,
            public_cache,
            moves_by_origin,
            moves_by_module,
        )
        updated = cls._rewrite_relocation_sources(context, sources)
        cls._insert_relocation_destinations(
            project, updated, insertions, destination_classes
        )
        return r[tuple[p.Infra.SemanticMigrationEdit, ...]].ok(
            cls._relocation_edits(sources, updated)
        )

    @classmethod
    def _relocate_constant_declarations(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
        *,
        project: p.Infra.RopeProject,
    ) -> p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Move constants declared outside the constants family into ``c``.

        Returns:
            Authenticated relocation edits for the shared candidate.

        """
        (moves, insertions, destination_classes, _values, _refs, public_cache) = (
            cls._collect_constant_moves(workspace, project, sources)
        )
        if not moves:
            return r[tuple[p.Infra.SemanticMigrationEdit, ...]].ok(())

        return cls._apply_constant_moves(
            project,
            workspace,
            sources,
            (moves, insertions, destination_classes, public_cache),
        )

    @classmethod
    def _remove_module_imports(
        cls,
        project: p.Infra.RopeProject,
        resource: p.Infra.RopeResource,
        source: str,
        removals: Mapping[str, set[str]],
    ) -> str:
        """Remove aliases from native from-imports.

        Returns:
            The source without the removed aliases.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        module = runtime.build_string_module(project, source, resource=resource)
        imports = runtime.module_imports_for_pymodule(project, module)
        for statement in imports.imports:
            info = statement.import_info
            if isinstance(info, p.Infra.RopeFromImport):
                removed = removals.get(info.module_name)
                if not removed:
                    continue
                kept = tuple(
                    (imported, alias)
                    for imported, alias in info.names_and_aliases
                    if (alias or imported) not in removed
                )
                if len(kept) == len(info.names_and_aliases):
                    continue
                statement.import_info = runtime.from_import(
                    info.module_name, info.level, kept
                )
                continue
            kept_normal: list[tuple[str, str | None]] = []
            changed_normal = False
            for imported_module, alias in info.names_and_aliases:
                local_name = alias or (
                    imported_module if "." not in imported_module else ""
                )
                removed = removals.get(f"normal:{imported_module}")
                if local_name and removed and local_name in removed:
                    changed_normal = True
                    continue
                kept_normal.append((imported_module, alias))
            if changed_normal:
                statement.import_info = runtime.normal_import(tuple(kept_normal))
        return imports.get_changed_source()

    @classmethod
    def _add_constant_imports(
        cls,
        project: p.Infra.RopeProject,
        resource: p.Infra.RopeResource,
        source: str,
        public_packages: set[str],
        direct_imports: set[tuple[str, str]],
    ) -> str:
        """Add the public ``c`` or concrete constants-owner imports.

        Returns:
            The source with the required imports.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        module = runtime.build_string_module(project, source, resource=resource)
        imports = runtime.module_imports_for_pymodule(project, module)
        for package in sorted(public_packages):
            if package:
                imports.add_import(runtime.from_import(package, 0, (("c", None),)))
        for package, class_name in sorted(direct_imports):
            imports.add_import(runtime.from_import(package, 0, ((class_name, None),)))
        imports.remove_duplicates()
        return imports.get_changed_source()

    @classmethod
    def _render_new_constants_module(
        cls,
        path: Path,
        class_name: str,
        entries: Sequence[tuple[str, str, tuple[p.Infra.RopeImportInfo, ...]]],
    ) -> str:
        """Create the destination constants-family module from its entries.

        Returns:
            The complete new module source.

        """
        imports: MutableMapping[str, str] = {
            "from typing import ClassVar": "from typing import ClassVar"
        }
        for _public_name, _entry, needed in entries:
            for info in needed:
                statement = info.get_import_statement()
                imports[statement] = statement
        import_lines = "\n".join(sorted(imports.values()))
        body = "\n\n".join(
            "\n".join(f"    {line}" for line in entry.splitlines())
            for _name, entry, _needed in entries
        )
        return (
            f'"""Constants for {path.stem.strip("_")}.\n\n'
            "Copyright (c) 2026 FLEXT Team. All rights reserved.\n"
            "SPDX-License-Identifier: MIT\n"
            '"""\n\n'
            "from __future__ import annotations\n\n"
            f"{import_lines}\n\n\n"
            f"class {class_name}:\n"
            f'    """Constants for {path.stem.strip("_")}."""\n\n'
            f"{body}\n\n\n"
            f'__all__: list[str] = ["{class_name}"]\n'
        )

    @classmethod
    def _insert_constants_into_module(
        cls,
        project: p.Infra.RopeProject,
        path: Path,
        source: str,
        class_name: str,
        entries: Sequence[tuple[str, str, tuple[p.Infra.RopeImportInfo, ...]]],
    ) -> str:
        """Insert constants into an existing constants-family class.

        Returns:
            The updated module source with its imports.

        Raises:
            RuntimeError: When the destination resource cannot be resolved.

        """
        root = Path(project.root.real_path).resolve()
        resource = project.get_resource(path.relative_to(root).as_posix())
        if resource is None:
            message = f"cannot resolve Rope resource for constants destination {path}"
            raise RuntimeError(message)
        built = FlextInfraUtilitiesRopeRuntimeModules.build_string_module(
            project, source, resource=resource
        )
        owner = FlextInfraUtilitiesRopeRuntimeTypes.require_source_object(
            built.get_attribute(class_name).get_object(), class_name
        ).get_scope()
        lines = built.lines
        body_line = lines.get_line(owner.get_body_start())
        indent = body_line[: len(body_line) - len(body_line.lstrip())] or "    "
        block_lines, needed_imports = cls._constant_entry_lines(entries, indent)
        insertion_offset = min(lines.get_line_end(owner.get_end()) + 1, len(source))
        prefix = (
            ""
            if insertion_offset == 0 or source[insertion_offset - 1] == "\n"
            else "\n"
        )
        updated = (
            source[:insertion_offset]
            + prefix
            + "\n"
            + "\n".join(block_lines)
            + "\n"
            + source[insertion_offset:]
        )
        module = FlextInfraUtilitiesRopeRuntimeModules.build_string_module(
            project, updated, resource=resource
        )
        imports = FlextInfraUtilitiesRopeRuntimeModules.module_imports_for_pymodule(
            project, module
        )
        imports.add_import(
            FlextInfraUtilitiesRopeRuntimeModules.from_import(
                "typing", 0, (("ClassVar", None),)
            )
        )
        for info in needed_imports:
            imports.add_import(info)
        imports.remove_duplicates()
        return imports.get_changed_source()

    @staticmethod
    def _constant_entry_lines(
        entries: Sequence[tuple[str, str, tuple[p.Infra.RopeImportInfo, ...]]],
        indent: str,
    ) -> tuple[list[str], list[p.Infra.RopeImportInfo]]:
        """Render constant entries and collect their required imports.

        Returns:
            The indented block lines and the flattened imports.

        """
        lines: list[str] = []
        needed: list[p.Infra.RopeImportInfo] = []
        for _public_name, entry, entry_imports in entries:
            lines.extend(f"{indent}{line}" for line in entry.splitlines())
            needed.extend(entry_imports)
        return lines, needed

    @staticmethod
    def _equivalent_constant_declarations(
        project: p.Infra.RopeProject,
        sources: Mapping[Path, str],
        original: p.Infra.RopePyName,
        target: p.Infra.RopePyName,
    ) -> bool:
        """Compare complete native inert values and ClassVar type identities.

        Returns:
            Whether both declarations preserve the complete value and type.

        """
        del project
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        structure = FlextInfraUtilitiesRopeStructure
        signatures: list[str] = []
        for binding in (original, target):
            if (
                not isinstance(binding, p.Infra.RopeAssignedName)
                or len(binding.assignments) != 1
            ):
                return False
            module, line = runtime.definition_location(binding)
            if module is None or line is None:
                return False
            module_obj = FlextInfraUtilitiesRopeRuntimeTypes.require_source_module(
                module
            )
            resource = module_obj.get_resource()
            if resource is None:
                return False
            path = Path(resource.real_path)
            source = sources.get(path)
            if source is None:
                source = module_obj.source_code
            statement = next(
                (
                    item
                    for item in structure.logical_statements(source)
                    if item.line == line
                    and item.category
                    in {
                        c.Infra.StatementCategory.ASSIGN,
                        c.Infra.StatementCategory.ANN_ASSIGN,
                    }
                ),
                None,
            )
            if statement is None:
                return False
            signatures.append(" ".join(statement.text.split()))
        return signatures[0] == signatures[1]

    @classmethod
    def _constant_declarations(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
    ) -> p.ResultView[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Delegate constants declaration policy to the shared native contract loop.

        Returns:
            Declaration edits produced by the existing Rope ChangeSet owner.

        """
        contracts = FlextInfraUtilitiesSemanticContracts
        return contracts.plan_contract_rules(
            workspace,
            sources,
            tuple(
                rule
                for rule in contracts.declared_contract_rules(workspace.repository_root)
                if rule.phase == c.Infra.SemanticCutoverPhase.CONSTANT_CONSUMERS
            ),
        )

    @classmethod
    def _plan_constant_imports(
        cls,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        sources: Mapping[Path, str],
        *,
        project: p.Infra.RopeProject,
    ) -> p.Result[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Resolve imported constants in one closed Rope graph.

        Returns:
            The complete identity-bound consumer edits.

        """
        cli.display_text(f"census: resolve constants imports in {len(sources)} modules")
        paths: MutableMapping[str, Mapping[str, p.Infra.RopePyName]] = {}
        codegen_inputs: MutableMapping[Path, p.Infra.CodegenInputs] = {}
        source_context = (rope_workspace, codegen_inputs)
        kept: list[p.Infra.AmbiguousLiteral] = []
        with FlextInfraUtilitiesWorkspaceSnapshot.workspace_planned_source_view(
            project, sources
        ):

            def rewrite(path: Path, source: str) -> t.Infra.TransformResult:
                if cls._constant_definition_source(
                    source_context, rope_workspace.convention(path)
                ):
                    return source, ()
                updated, changes = cls._rewrite_constant_consumer(
                    path, source, source_context, project, paths
                )
                reused, literal_changes = cls._reuse_literal_constants(
                    (path, updated), source_context, project, paths, kept
                )
                return reused, (*changes, *literal_changes)

            def inspected() -> Iterator[tuple[Path, str]]:
                """Publish the kept literals once every module was inspected.

                The edits owner collects refusals and raises them only after the
                last module, so a refusal never hides the literals of the others.

                Yields:
                    Every producer-root source.

                """
                yield from cls._producer_sources(rope_workspace, sources)
                if (recorder := rope_workspace.ambiguous_literal_recorder) is not None:
                    recorder(tuple(kept))

            with (
                FlextInfraUtilitiesRopeRuntimeRefactors.semantic_matching_context(),
                cls.literal_pattern_context(),
            ):
                return cls._semantic_edits(inspected(), rewrite)

    @classmethod
    def _reuse_literal_constants(
        cls,
        consumer: tuple[Path, str],
        source_context: tuple[
            p.Infra.RopeWorkspaceDsl, MutableMapping[Path, p.Infra.CodegenInputs]
        ],
        project: p.Infra.RopeProject,
        paths: MutableMapping[str, Mapping[str, p.Infra.RopePyName]],
        kept: MutableSequence[p.Infra.AmbiguousLiteral],
    ) -> t.Infra.TransformResult:
        """Admit scalar returns, singleton Literal fields and frozen predicates.

        Returns:
            Proposed source with only identity-proven literal consumer edits.

        """
        path, source = consumer
        layout = source_context[0].convention(path).project_layout
        if layout is None:
            return source, ()
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        refactors = FlextInfraUtilitiesRopeRuntimeRefactors
        resource = project.get_resource(
            path.relative_to(Path(project.root.real_path)).as_posix()
        )
        module = FlextInfraUtilitiesRopeRuntimeTypes.require_source_module(
            project.get_pymodule(resource, force_errors=True)
        )
        if module.source_code != source:
            module = runtime.build_string_module(project, source, resource=resource)
        returns = cls._literal_returns(module)
        enum_fields = any(
            refactors.semantic_regions(
                module, pattern, arguments={"literal": "name=typing.Literal"}
            )
            for pattern in (
                "${name}: ${literal}[${value}]",
                "${name}: ${literal}[${value}] = ${default}",
            )
        )
        frozen_predicates = {
            match.get_capture_region("values")
            for pattern in ("${subject} in ${values}", "${subject} not in ${values}")
            for match in refactors.semantic_finder(module, arguments={}).get_matches(
                pattern, {}
            )
        }
        if not (returns or enum_fields or frozen_predicates):
            return source, ()
        package = cls._constant_facade_package(
            cls._constant_imports(project, module), layout.package_name, path
        )
        if project.find_module(f"{package}.constants") is None:
            return source, ()
        if package not in paths:
            paths[package] = cls._constant_public_paths(project, package)
        public = paths[package]
        if not public:
            return source, ()
        contexts = tuple(
            (
                description,
                cls._elected_literals(module, matches, path, kept),
            )
            for description, matches in (
                (
                    "literal returns",
                    cls._literal_return_matches(project, module, public, returns)
                    if returns
                    else {},
                ),
                (
                    "singleton Literal fields",
                    cls._enum_annotation_matches(project, module, public, source)
                    if enum_fields
                    else {},
                ),
                (
                    "frozen set predicates",
                    cls._frozenset_membership_matches(
                        project, module, public, frozen_predicates
                    )
                    if frozen_predicates
                    else {},
                ),
            )
        )
        rewrites = tuple(
            m.Infra.SourceRewrite(
                start=start,
                end=end,
                text=(
                    (" " if source[start - 1 : start].isidentifier() else "")
                    + reference
                    + (" " if source[end : end + 1].isidentifier() else "")
                ),
            )
            for _description, matches in contexts
            for (start, end), reference in matches.items()
        )
        if not rewrites:
            return source, ()
        cls._admit_literal_facade(project, module, public["c"], rewrites, path)
        module = runtime.build_string_module(
            project,
            refactors.content_change(resource, source, rewrites).new_contents,
            resource=resource,
        )
        imports = runtime.module_imports_for_pymodule(project, module)
        imports.add_import(runtime.from_import(package, 0, [("c", None)]))
        imports.remove_duplicates()
        return imports.get_changed_source(), tuple(
            f"{description} -> {package}.c: {len(matches)} references"
            for description, matches in contexts
            if matches
        )

    @classmethod
    def _literal_return_matches(
        cls,
        project: p.Infra.RopeProject,
        module: p.Infra.RopePyModule,
        public: Mapping[str, p.Infra.RopePyName],
        returns: Mapping[tuple[int, int], str | int],
    ) -> Mapping[tuple[int, int], Sequence[str]]:
        """Match native scalar returns to every constant of the same value.

        Returns:
            Native source regions mapped to their candidate publications.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        refactors = FlextInfraUtilitiesRopeRuntimeRefactors
        matched: MutableMapping[tuple[int, int], list[str]] = {}
        for scalar in (str, int):
            typed = [item for item in returns.items() if type(item[1]) is scalar]
            if not typed:
                continue
            # Each publication is looked up by its literal value instead of
            # rescanning the whole module per catalog constant.
            candidates = cls._literal_candidates(
                cls._pass_literal_constant_patterns(
                    project,
                    public,
                    literal_type=f"__builtin__.{scalar.__name__}",
                    frozen=False,
                )
            )
            for (start, end), value in typed:
                for literal, reference in candidates.get((scalar, value), ()):
                    if cls._constant_derives_from(
                        project, public[reference], "enum.Enum"
                    ) or (
                        runtime.scope_at(module, start).get_kind()
                        != c.Infra.RopeScopeKind.FUNCTION
                    ):
                        continue
                    for region in refactors.semantic_regions(
                        module, literal, arguments={}, start=start, end=end
                    ):
                        cls._record_matched_region(matched, region, reference)
        return matched

    @staticmethod
    def _literal_candidates(
        patterns: Sequence[tuple[str, str]],
    ) -> Mapping[tuple[type[str | int], str | int], Sequence[tuple[str, str]]]:
        """Index elected scalar literal publications by their typed value.

        Returns:
            Literal source and public reference grouped by (type, value).

        """
        candidates: dict[tuple[type[str | int], str | int], list[tuple[str, str]]] = {}
        refactors = FlextInfraUtilitiesRopeRuntimeRefactors
        for literal, reference in patterns:
            text = literal.strip()
            string_value = refactors.literal_string(text)
            if string_value is not None:
                elected: str | int = string_value
            else:
                try:
                    elected = int(text.replace("_", ""))
                except ValueError:
                    continue
            if isinstance(elected, bool) or not isinstance(elected, (str, int)):
                continue
            candidates.setdefault((type(elected), elected), []).append((
                literal,
                reference,
            ))
        return candidates

    @staticmethod
    def _literal_returns(
        module: p.Infra.RopePyModule,
    ) -> Mapping[tuple[int, int], str | int]:
        """Read the ``return`` statements whose value is a str or int literal.

        The syntax tree already tells a literal from any other expression, so
        no returned value needs type inference.

        Returns:
            Each literal by its statement region, in source order.

        """
        source = module.source_code
        found: dict[tuple[int, int], str | int] = {}
        refactors = FlextInfraUtilitiesRopeRuntimeRefactors
        for scalar, literal_type in (
            ("str", "__builtin__.str"),
            ("int", "__builtin__.int"),
        ):
            arguments = {"literal": f"type={literal_type}"}
            finder = refactors.semantic_finder(module, arguments=arguments)
            for match in finder.get_matches("return ${literal}", arguments):
                start, end = match.get_region()
                literal_start, literal_end = match.get_capture_region("literal")
                raw = source[literal_start:literal_end]
                if scalar == "str":
                    value = refactors.literal_string(raw)
                    if value is None:
                        continue
                else:
                    if not raw.isdecimal():
                        continue
                    value = int(raw)
                found[start, end] = value
        return dict(sorted(found.items()))

    @staticmethod
    def _admit_literal_facade(
        project: p.Infra.RopeProject,
        module: p.Infra.RopePyModule,
        facade: p.Infra.RopePyName,
        rewrites: Sequence[p.Infra.SourceRewrite],
        path: Path,
    ) -> None:
        """Reject shadowing or a missing preceding unconditional facade import.

        Raises:
            e.ValidationError: The source does not admit the requested facade
                binding; its context names the module.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        for rewrite in rewrites:
            existing = runtime.scope_at(module, rewrite.start).lookup("c")
            if existing is not None and not runtime.same_name(facade, existing):
                message = f"literal constant facade c is shadowed in {path}"
                raise e.ValidationError(
                    message, context={c.Infra.MOD_FAILURE_MODULE_KEY: str(path)}
                )
            if isinstance(
                existing, (p.Infra.RopeImportedName, p.Infra.RopeImportedModule)
            ) and not runtime.imported_binding_precedes(
                project, module, "c", rewrite.start
            ):
                message = (
                    f"literal constant facade c has no preceding "
                    f"unconditional import in {path}"
                )
                raise e.ValidationError(
                    message, context={c.Infra.MOD_FAILURE_MODULE_KEY: str(path)}
                )

    @staticmethod
    def _record_matched_region(
        matched: MutableMapping[tuple[int, int], list[str]],
        region: tuple[int, int],
        reference: str,
    ) -> None:
        """Add one candidate constant to a matched region, each only once."""
        candidates = matched.setdefault(region, [])
        if reference not in candidates:
            candidates.append(reference)

    @classmethod
    def _frozenset_membership_matches(
        cls,
        project: p.Infra.RopeProject,
        module: p.Infra.RopePyModule,
        public: Mapping[str, p.Infra.RopePyName],
        predicates: set[tuple[int, int]],
    ) -> Mapping[tuple[int, int], Sequence[str]]:
        """Match native frozen predicates to every constant of the same value.

        Returns:
            Frozen-predicate regions mapped to their candidate publications.

        """
        refactors = FlextInfraUtilitiesRopeRuntimeRefactors
        arguments = {"frozen": "name=__builtin__.frozenset"}
        matched: MutableMapping[tuple[int, int], list[str]] = {}
        for literal_type in ("__builtin__.str", "__builtin__.int"):
            for expression, reference in cls._pass_literal_constant_patterns(
                project, public, literal_type=literal_type, frozen=True
            ):
                if cls._constant_derives_from(project, public[reference], "enum.Enum"):
                    continue
                for pattern in (expression, f"${{frozen}}({expression})"):
                    for region in refactors.semantic_regions(
                        module, pattern, arguments=arguments
                    ):
                        if region in predicates:
                            cls._record_matched_region(matched, region, reference)
        return matched

    @classmethod
    def _enum_annotation_matches(
        cls,
        project: p.Infra.RopeProject,
        module: p.Infra.RopePyModule,
        public: Mapping[str, p.Infra.RopePyName],
        source: str,
    ) -> Mapping[tuple[int, int], Sequence[str]]:
        """Match StrEnum members to singleton Literal annotations by identity.

        Returns:
            Annotation regions mapped to their candidate enum members.

        """
        refactors = FlextInfraUtilitiesRopeRuntimeRefactors
        matched: MutableMapping[tuple[int, int], list[str]] = {}
        statements = FlextInfraUtilitiesRopeStructure.logical_statements(source)
        for literal, reference in cls._pass_literal_constant_patterns(
            project, public, literal_type=c.Infra.ROPE_BUILTIN_STR_TYPE, frozen=False
        ):
            if not cls._constant_derives_from(
                project, public[reference], "enum.StrEnum"
            ):
                continue
            annotation = f"${{name}}: ${{literal}}[{literal}]"
            for pattern in (annotation, f"{annotation} = ${{default}}"):
                for start, end in refactors.semantic_regions(
                    module,
                    pattern,
                    arguments={"literal": "name=typing.Literal"},
                ):
                    if not any(
                        statement.start_offset <= start < statement.end_offset
                        and FlextInfraUtilitiesRopeStructure.target_name(statement)
                        for statement in statements
                    ):
                        continue
                    annotations = refactors.semantic_regions(
                        module,
                        f"${{literal}}[{literal}]",
                        arguments={"literal": "name=typing.Literal"},
                        start=start,
                        end=end,
                    )
                    if annotations:
                        begin, finish = min(annotations, key=operator.itemgetter(0))
                        for region in refactors.semantic_regions(
                            module, literal, arguments={}, start=begin, end=finish
                        ):
                            cls._record_matched_region(matched, region, reference)
        return matched

    @classmethod
    def _rewrite_constant_consumer(
        cls,
        path: Path,
        source: str,
        source_context: tuple[
            p.Infra.RopeWorkspaceDsl, MutableMapping[Path, p.Infra.CodegenInputs]
        ],
        project: p.Infra.RopeProject,
        paths: MutableMapping[str, Mapping[str, p.Infra.RopePyName]],
    ) -> t.Infra.TransformResult:
        """Rebind one consumer using its complete native import plan.

        Returns:
            Proposed source and descriptions of its native reference edits.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        refactors = FlextInfraUtilitiesRopeRuntimeRefactors
        layout = source_context[0].convention(path).project_layout
        if layout is None:
            return source, ()
        resource = project.get_resource(
            path.relative_to(Path(project.root.real_path)).as_posix()
        )
        module = FlextInfraUtilitiesRopeCore.resolve_pymodule(
            project,
            FlextInfraUtilitiesRopeRuntimeTypes.require_file_resource(resource, path),
        )
        statements = cls._constant_imports(project, module)
        if not cls._has_constant_imports(source_context, project, module, statements):
            return source, ()
        package = cls._constant_facade_package(statements, layout.package_name, path)
        facade_module = Path(c.Infra.CONSTANTS_PY).stem
        if project.find_module(f"{layout.package_name}.{facade_module}") is not None:
            package = layout.package_name
        if package not in paths:
            paths[package] = cls._constant_public_paths(project, package)
        plan = cls._constant_import_plan(
            project, module, statements, paths[package], path
        )
        if plan[0]:
            source = cls._apply_constant_imports(
                project, resource, source, package, plan
            )
            module = runtime.build_string_module(project, source, resource=resource)
        qualified = cls._constant_qualified_edits(module, paths[package], path)
        if qualified:
            source = refactors.content_change(resource, source, qualified).new_contents
        count = len(plan[0]) + len(qualified)
        changes = (
            (f"constant consumers -> {package}.c: {count} references",) if count else ()
        )
        return source, changes

    @classmethod
    def _apply_constant_imports(
        cls,
        project: p.Infra.RopeProject,
        resource: p.Infra.RopeResource,
        source: str,
        package: str,
        plan: tuple[tuple[p.Infra.SourceRewrite, ...], Mapping[int, set[str]]],
    ) -> str:
        """Apply correlated reference/removal edits through native import owners.

        Returns:
            Proposed source with one canonical facade import binding.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        changed = FlextInfraUtilitiesRopeRuntimeRefactors.content_change(
            resource, source, plan[0]
        )
        proposed = runtime.build_string_module(
            project, changed.new_contents, resource=resource
        )
        cleaned = cls._remove_constant_imports(project, proposed, plan[1])
        proposed = runtime.build_string_module(project, cleaned, resource=resource)
        organized = runtime.module_imports_for_pymodule(project, proposed)
        organized.add_import(runtime.from_import(package, 0, [("c", None)]))
        organized.remove_duplicates()
        return organized.get_changed_source()

    @staticmethod
    def _constant_qualified_edits(
        module: p.Infra.RopePyModule,
        public: Mapping[str, p.Infra.RopePyName],
        path: Path,
    ) -> tuple[p.Infra.SourceRewrite, ...]:
        """Qualify missing flat members beneath their proven published namespace.

        A missing terminal has no identity to compare. Only its resolved namespace
        prefix and a unique member published by that namespace's owners admit it.

        Returns:
            Native expression edits retaining aliases and unrelated lexical names.

        Raises:
            e.ValidationError: A referenced flat member has competing public
                destinations or lost its publication; its context names the
                module.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        facade = public.get("c")
        if facade is None:
            return ()
        owner_module = facade.get_object().get_module()
        if owner_module is None:
            return ()
        destinations = (
            FlextInfraUtilitiesSemanticConstantConsumers._constant_destinations(
                public, owner_module
            )
        )
        edits: list[p.Infra.SourceRewrite] = []
        qualified_facade = f"{owner_module.get_name()}.c"
        for flat, references in destinations.items():
            if flat in public:
                continue
            _root, namespace, member = flat.split(".")
            regions = FlextInfraUtilitiesRopeRuntimeRefactors.semantic_regions(
                module,
                f"${{facade}}.{namespace}.{member}",
                arguments={"facade": f"name={qualified_facade}"},
            )
            if not regions:
                continue
            if len(references) != 1:
                message = (
                    f"constant has ambiguous public owners in {path}: "
                    f"{tuple(references)}"
                )
                raise e.ValidationError(
                    message, context={c.Infra.MOD_FAILURE_MODULE_KEY: str(path)}
                )
            reference = references[0]
            if not runtime.same_name(
                public[reference],
                public[reference.rpartition(".")[0]]
                .get_object()
                .get_attributes()
                .get(member),
            ):
                message = (
                    f"constant destination lost its publication in {path}: {reference}"
                )
                raise e.ValidationError(
                    message, context={c.Infra.MOD_FAILURE_MODULE_KEY: str(path)}
                )
            for start, end in regions:
                prefix = module.source_code[start:end].rpartition(".")[0]
                edits.append(
                    m.Infra.SourceRewrite(
                        start=start,
                        end=end,
                        text=f"{prefix}.{reference.split('.')[2]}.{member}",
                    )
                )
        return tuple(edits)

    @staticmethod
    def _constant_destinations(
        public: Mapping[str, p.Infra.RopePyName],
        owner_module: p.Infra.RopeSemanticModule,
    ) -> MutableMapping[str, list[str]]:
        """Elect component destinations beneath natively published namespaces.

        Returns:
            Candidate class-owned references for each namespace member.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        namespaces: set[str] = set()
        for reference, binding in public.items():
            if reference.count(".") != 1:
                continue
            declaring, _line = runtime.definition_location(binding)
            if (
                declaring is None
                or declaring.get_module().get_name() != owner_module.get_name()
            ):
                continue
            value = binding.get_object()
            if (
                FlextInfraUtilitiesRopeRuntimeTypes.abstract_class(value)
                and value.get_module() is owner_module
            ):
                namespaces.add(reference)
        destinations: MutableMapping[str, list[str]] = {}
        for reference in public:
            match reference.split("."):
                case [facade, namespace, _, member]:
                    prefix = f"{facade}.{namespace}"
                    flat = f"{prefix}.{member}"
                    if prefix in namespaces:
                        destinations.setdefault(flat, []).append(reference)
                case _:
                    pass
        return destinations

    @classmethod
    def _has_constant_imports(
        cls,
        source_context: tuple[
            p.Infra.RopeWorkspaceDsl, MutableMapping[Path, p.Infra.CodegenInputs]
        ],
        project: p.Infra.RopeProject,
        module: p.Infra.RopePyModule,
        statements: Sequence[tuple[p.Infra.RopeFromImport, p.Infra.LogicalStatement]],
    ) -> bool:
        """Elect imported constants through their native declaration's role.

        Returns:
            Whether a resolved import declares the constants family.

        """
        workspace = source_context[0]
        bindings = FlextInfraUtilitiesRopeRuntimeModules.scope_at(module, 0).get_names()
        for info, _statement in statements:
            for name, alias in info.names_and_aliases:
                binding = bindings.get(alias or name)
                if binding is None:
                    continue
                terminal = cls._constant_terminal(
                    project, binding, f"{info.module_name}.{name}"
                )
                declaration, _line = terminal.get_definition_location()
                if declaration is None:
                    continue
                resource = declaration.get_module().get_resource()
                if resource is not None and cls._constant_definition_source(
                    source_context, workspace.convention(Path(resource.real_path))
                ):
                    return True
        return False

    @staticmethod
    def _constant_definition_source(
        source_context: tuple[
            p.Infra.RopeWorkspaceDsl, MutableMapping[Path, p.Infra.CodegenInputs]
        ],
        convention: p.Infra.RopeModuleConvention,
    ) -> bool:
        """Exclude constants and configured layer-zero owners from consumer edits.

        Returns:
            Whether this module owns declarations rather than consuming them.

        """
        workspace, codegen_inputs = source_context
        path = convention.file_path
        policy = convention.module_policy
        layout = convention.project_layout
        runtime_owner = False
        if layout is not None and path.parent == layout.package_dir:
            if layout.project_root not in codegen_inputs:
                codegen_inputs[layout.project_root] = (
                    FlextInfraUtilitiesProjectManagedArtifacts.load_codegen_inputs(
                        layout.project_root, source_project=workspace.rope_project
                    ).unwrap()
                )
            runtime_owner = path.stem in (
                FlextInfraUtilitiesCodegenNamespace.runtime_module_names(
                    project_name=layout.project_name,
                    codegen=codegen_inputs[layout.project_root].spec,
                ).values()
            )
        return (
            policy.expected_alias == "c"
            or policy.expected_family == "Constants"
            or runtime_owner
            or any(
                FlextInfraUtilitiesCodegenNamespace.facade_family_of_directory(
                    parent.name
                )
                == "c"
                for parent in path.parents
                if parent.is_relative_to(workspace.repository_root)
            )
        )

    @staticmethod
    def _constant_imports(
        project: p.Infra.RopeProject, module: p.Infra.RopePyModule
    ) -> tuple[tuple[p.Infra.RopeFromImport, p.Infra.LogicalStatement], ...]:
        """Elect declared constants imports before resolving native suppliers.

        Returns:
            Native from-import declarations participating in constant ownership.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        found: list[tuple[p.Infra.RopeFromImport, p.Infra.LogicalStatement]] = []
        for statement in FlextInfraUtilitiesRopeStructure.logical_statements(
            module.source_code
        ):
            if (
                statement.category != c.Infra.StatementCategory.FROM_IMPORT
                or statement.enclosing_kind != c.Infra.RopeScopeKind.MODULE
            ):
                continue
            parsed = runtime.build_string_module(
                project, statement.text.lstrip(), resource=module.get_resource()
            )
            for imported in runtime.module_imports_for_pymodule(
                project, parsed
            ).imports:
                info = imported.import_info
                if not isinstance(info, p.Infra.RopeFromImport):
                    continue
                if info.level:
                    continue
                parts = info.module_name.split(".")
                constants_module = (
                    FlextInfraUtilitiesCodegenNamespace.facade_family_of_file(
                        f"{parts[-1]}.py"
                    )
                    == "c"
                    or any(
                        FlextInfraUtilitiesCodegenNamespace.facade_family_of_directory(
                            part
                        )
                        == "c"
                        for part in parts
                    )
                )
                names = [
                    (name, alias)
                    for name, alias in info.names_and_aliases
                    if constants_module or name == "c"
                ]
                if not names:
                    continue
                found.append((
                    runtime.from_import(info.module_name, 0, names),
                    statement,
                ))
        return tuple(found)

    @classmethod
    def _constant_import_plan(
        cls,
        project: p.Infra.RopeProject,
        module: p.Infra.RopePyModule,
        statements: Sequence[tuple[p.Infra.RopeFromImport, p.Infra.LogicalStatement]],
        paths: Mapping[str, p.Infra.RopePyName],
        path: Path,
    ) -> tuple[tuple[p.Infra.SourceRewrite, ...], Mapping[int, set[str]]]:
        """Plan every native reference before removing its import binding.

        Returns:
            Source edits and the imported bindings they retire.

        """
        bindings = FlextInfraUtilitiesRopeRuntimeModules.scope_at(module, 0).get_names()
        rewrites: list[p.Infra.SourceRewrite] = []
        removals: MutableMapping[int, set[str]] = {}
        for info, statement in statements:
            for imported, alias in info.names_and_aliases:
                name = alias or imported
                binding = bindings.get(name)
                if binding is None:
                    continue
                binding = cls._constant_terminal(
                    project, binding, f"{info.module_name}.{imported}"
                )
                if imported == "c" and FlextInfraUtilitiesRopeRuntimeModules.same_name(
                    paths["c"], binding
                ):
                    continue
                reference = cls._constant_reference(paths, binding, path)
                if reference is None:
                    continue
                changes = cls._constant_binding_edits(
                    project, module, (name, binding), reference, paths
                )
                if not changes:
                    continue
                rewrites.extend(changes)
                removals.setdefault(statement.line, set()).add(name)
        return tuple(rewrites), removals

    @classmethod
    def _constant_binding_edits(
        cls,
        project: p.Infra.RopeProject,
        module: p.Infra.RopePyModule,
        imported: tuple[str, p.Infra.RopePyName],
        reference: str,
        paths: Mapping[str, p.Infra.RopePyName],
    ) -> tuple[p.Infra.SourceRewrite, ...]:
        """Rewrite native imported occurrences without crossing local rebindings.

        Returns:
            Proven occurrence edits, or no admissible binding retirement.

        Raises:
            ValueError: The consumer module has no source resource.
            e.ValidationError: The canonical facade binding is shadowed, the
                elected owner declares another member, or a read has no syntax
                node; its context names the module.

        """
        name, binding = imported
        if cls._constant_composition_base(module, binding):
            return ()
        resource = module.get_resource()
        if resource is None:
            message = "constant consumer module has no source resource"
            raise ValueError(message)
        finder = FlextInfraUtilitiesRopeRuntimeRefactors.create_occurrence_finder(
            project,
            name,
            binding,
            imports=False,
            options=m.Infra.RopeOccurrenceOptions(in_hierarchy=False),
        )
        occurrences = tuple(finder.find_occurrences(resource=resource))
        if any(item.is_defined() for item in occurrences):
            return ()
        chains = cls._constant_member_chains(module.source_code, None, name)
        rewrites: list[p.Infra.SourceRewrite] = []
        for occurrence in occurrences:
            scope = FlextInfraUtilitiesRopeRuntimeModules.scope_at(
                module, occurrence.offset
            )
            existing = scope.lookup("c")
            if existing is not None and not cls._constant_owner_binding(
                paths["c"], existing
            ):
                message = f"constant facade c is shadowed in {resource.real_path}"
                raise e.ValidationError(
                    message,
                    context={c.Infra.MOD_FAILURE_MODULE_KEY: resource.real_path},
                )
            start, end = occurrence.get_word_range()
            members = chains.get(start)
            if members is None:
                message = f"unproven read of {name} in {resource.real_path}"
                raise e.ValidationError(
                    message,
                    context={c.Infra.MOD_FAILURE_MODULE_KEY: resource.real_path},
                )
            if members and not cls._constant_member_preserved(
                paths[reference], binding, members
            ):
                consumed = ".".join(members)
                message = (
                    f"{reference}.{consumed} is another declaration than "
                    f"{name}.{consumed} in {resource.real_path}"
                )
                raise e.ValidationError(
                    message,
                    context={c.Infra.MOD_FAILURE_MODULE_KEY: resource.real_path},
                )
            rewrites.append(m.Infra.SourceRewrite(start=start, end=end, text=reference))
        return tuple(rewrites)

    @classmethod
    def _remove_constant_imports(
        cls,
        project: p.Infra.RopeProject,
        module: p.Infra.RopePyModule,
        removals: Mapping[int, set[str]],
    ) -> str:
        """Remove proven imports and empty suites, preserving unrelated comments.

        Returns:
            Source preserving unrelated import bindings and comments.

        Raises:
            ValueError: The consumer has no native source resource.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        resource = module.get_resource()
        if resource is None:
            message = "constant imports have no source resource"
            raise ValueError(message)
        edits: list[p.Infra.SourceRewrite] = []
        emptied: set[int] = set()
        for _native_info, statement in cls._constant_imports(project, module):
            removed = removals.get(statement.line)
            if not removed:
                continue
            parsed = runtime.build_string_module(
                project, statement.text.lstrip(), resource=resource
            )
            imports = runtime.module_imports_for_pymodule(project, parsed)
            for imported in imports.imports:
                info = imported.import_info
                if isinstance(info, p.Infra.RopeFromImport):
                    imported.import_info = runtime.from_import(
                        info.module_name,
                        info.level,
                        [
                            (name, alias)
                            for name, alias in info.names_and_aliases
                            if (alias or name) not in removed
                        ],
                    )
            changed = imports.get_changed_source().rstrip()
            if not changed:
                emptied.add(statement.line)
            indent = statement.text[: statement.indent]
            edits.append(
                m.Infra.SourceRewrite(
                    start=statement.start_offset,
                    end=statement.end_offset,
                    text=indent + changed if changed else "",
                )
            )
        edits = cls._empty_type_checking_suites(module.source_code, edits, emptied)
        changed = FlextInfraUtilitiesRopeRuntimeRefactors.content_change(
            resource, module.source_code, edits
        ).new_contents
        return cls._unused_type_checking_import(project, resource, changed)

    @staticmethod
    def _empty_type_checking_suites(
        source: str,
        edits: Sequence[p.Infra.SourceRewrite],
        emptied: frozenset[int] | set[int],
    ) -> list[p.Infra.SourceRewrite]:
        """Remove empty TYPE_CHECKING suites without stubs or comment loss.

        Returns:
            Source edits retaining the empty suites' documentation comments.

        """
        statements = FlextInfraUtilitiesRopeStructure.logical_statements(source)
        result = list(edits)
        for index, guard in enumerate(statements):
            if guard.category != c.Infra.StatementCategory.IF_GUARD:
                continue
            body: list[p.Infra.LogicalStatement] = []
            for statement in statements[index + 1 :]:
                if statement.indent <= guard.indent:
                    break
                body.append(statement)
            if not body or not all(
                item.type_checking_guarded and item.line in emptied for item in body
            ):
                continue
            end = body[-1].end_offset
            result = [
                edit for edit in result if not guard.start_offset <= edit.start < end
            ]
            comment = guard.text.partition("#")[2]
            result.append(
                m.Infra.SourceRewrite(
                    start=guard.start_offset,
                    end=end,
                    text="#" + comment if comment else "",
                )
            )
        return result

    @staticmethod
    def _unused_type_checking_import(
        project: p.Infra.RopeProject,
        resource: p.Infra.RopeResource,
        source: str,
    ) -> str:
        """Remove annotation-guard imports natively after their last reference.

        Returns:
            Proposed source without unused TYPE_CHECKING imports.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        module = runtime.build_string_module(project, source, resource=resource)
        imports = runtime.module_imports_for_pymodule(project, module)
        for statement in imports.imports:
            info = statement.import_info
            if (
                not isinstance(info, p.Infra.RopeFromImport)
                or info.module_name != "typing"
            ):
                continue
            kept: list[tuple[str, str | None]] = []
            for name, alias in info.names_and_aliases:
                if name != "TYPE_CHECKING":
                    kept.append((name, alias))
                    continue
                if FlextInfraUtilitiesRopeRuntimeRefactors.semantic_regions(
                    module,
                    "${guard}",
                    arguments={"guard": "name=typing.TYPE_CHECKING"},
                ):
                    kept.append((name, alias))
            statement.import_info = runtime.from_import(
                info.module_name, info.level, kept
            )
        return imports.get_changed_source()

    @staticmethod
    def _constant_composition_base(
        module: p.Infra.RopePyModule,
        binding: p.Infra.RopePyName,
    ) -> bool:
        """Keep native provider imports used in class composition headers.

        Returns:
            Whether the reference belongs to a class's composition header.

        """
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        for scope in runtime.scope_at(module, 0).get_scopes():
            if scope.get_kind() != c.Infra.RopeScopeKind.CLASS:
                continue
            if (
                binding.get_object()
                in FlextInfraUtilitiesRopeRuntimeTypes.require_class_object(
                    scope.pyobject, "constant facade composition"
                ).get_superclasses()
            ):
                return True
        return False

    @staticmethod
    def _constant_facade_package(
        statements: Sequence[tuple[p.Infra.RopeFromImport, p.Infra.LogicalStatement]],
        declared_package: str,
        path: Path,
    ) -> str:
        """Elect one declared facade package, rejecting competing c bindings.

        Returns:
            The package owning the consumer's canonical constants facade.

        Raises:
            e.ValidationError: Several constants facades are bound as c; its
                context names the module.

        """
        public_packages = {
            info.module_name
            for info, _source in statements
            if any(
                name == "c" and alias is None for name, alias in info.names_and_aliases
            )
        }
        if len(public_packages) > 1:
            msg = f"multiple constants facades bound as c in {path}"
            raise e.ValidationError(
                msg, context={c.Infra.MOD_FAILURE_MODULE_KEY: str(path)}
            )
        return next(iter(public_packages), declared_package)


__all__: list[str] = ["FlextInfraUtilitiesSemanticConstantConsumers"]
