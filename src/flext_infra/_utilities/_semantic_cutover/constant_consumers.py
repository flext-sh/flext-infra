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

import ast
import operator
from collections.abc import Iterator, Mapping, MutableMapping, MutableSequence, Sequence
from pathlib import Path

from flext_cli import cli

from flext_infra import c, e, m, p, t
from flext_infra._utilities import (
    FlextInfraUtilitiesCodegenNamespace,
    FlextInfraUtilitiesProjectManagedArtifacts,
    FlextInfraUtilitiesWorkspaceSnapshot,
)
from flext_infra._utilities._rope import (
    FlextInfraUtilitiesRopeCore,
    FlextInfraUtilitiesRopeRuntimeModules,
    FlextInfraUtilitiesRopeRuntimeRefactors,
    FlextInfraUtilitiesRopeRuntimeTypes,
    FlextInfraUtilitiesRopeStructure,
)
from flext_infra._utilities._semantic_cutover import (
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
                    cls._retire_flat_constant_declarations,
                    cls._plan_constant_imports,
                ):
                    result = phase(workspace, working, project=project)
                    if result.failure:
                        return result
                    collect_edits(result.value)
        return cls._semantic_edits(
            ((path, sources[path]) for path in sorted(changes)),
            lambda path, _: (working[path], tuple(changes[path])),
            retired=retired,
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
        runtime = FlextInfraUtilitiesRopeRuntimeModules
        signatures: list[tuple[str, p.Infra.RopePyName]] = []
        for binding in (original, target):
            if (
                not FlextInfraUtilitiesRopeRuntimeTypes.assigned_name(binding)
                or len(binding.assignments) != 1
            ):
                return False
            assignment = binding.assignments[0]
            module, line = runtime.definition_location(binding)
            if (
                module is None
                or line is None
                or not isinstance(assignment.ast_node, ast.Constant)
                or not isinstance(assignment.type_hint, ast.Subscript)
            ):
                return False
            resource = module.get_resource()
            if resource is None or Path(resource.real_path) not in sources:
                return False
            scope = runtime.scope_at(
                module,
                runtime.source_offset(
                    sources[Path(resource.real_path)], assignment.ast_node
                ),
            )
            if not runtime.same_name(
                runtime.qualified_name(project, "ClassVar", module_name="typing"),
                runtime.annotation_origin(project, assignment.type_hint, scope),
            ):
                return False
            contract = runtime.annotation_origin(
                project, assignment.type_hint.slice, scope
            )
            if contract is None:
                return False
            signatures.append((ast.dump(assignment.ast_node), contract))
        return signatures[0][0] == signatures[1][0] and runtime.same_name(
            signatures[0][1], signatures[1][1]
        )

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
        for literal, reference in patterns:
            elected = ast.literal_eval(literal)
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
        for node in ast.walk(module.get_ast()):
            if not (
                isinstance(node, ast.Return) and isinstance(node.value, ast.Constant)
            ):
                continue
            value = node.value.value
            if isinstance(value, bool) or not isinstance(value, (str, int)):
                continue
            start = FlextInfraUtilitiesRopeRuntimeModules.source_offset(source, node)
            statement = ast.get_source_segment(source, node) or ""
            found[start, start + len(statement)] = value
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
        namespaces = {
            reference
            for reference, binding in public.items()
            if reference.count(".") == 1
            and FlextInfraUtilitiesRopeRuntimeTypes.abstract_class(binding.get_object())
            and binding.get_object().get_module() is owner_module
        }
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
        chains = cls._constant_member_chains(module.source_code, module.get_ast(), name)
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
