"""Automatic cure of proven-duplicate objects and manual plans for the rest.

The census rope inventory proves which module-level object is defined two or
more times (``DuplicateGroup``); jscpd proves which code blocks are clones.
Neither unified anything: this engine is the cure. Identity-proven groups whose
definitions are byte-identical and reference no free name evaluate to one
shared object, so the engine keeps the elected owner, deletes every copy,
rebinds the copy consumers' imports to the owner module, and publishes the
joined rewrite through the journaled transaction under the lint, pyrefly and
fresh-import gates. Every other duplicate — free references, generated
modules, published exports, unsupported consumer forms, structural jscpd
clones — becomes a typed manual assisted-cure plan; the engine writes nothing
for those.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping, MutableMapping, MutableSet, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, ClassVar, override

from flext_infra import c, m, p, r, u
from flext_infra.check import FlextInfraWorkspaceChecker
from flext_infra.refactor import FlextInfraRefactorCensus
from flext_infra.transformers import FlextInfraTransformersSemantic

if TYPE_CHECKING:
    from collections.abc import Callable


class FlextInfraCodemodDuplicateApply(
    FlextInfraRefactorCensus,
):
    """Unify identity-proven duplicate objects; plan every structural clone.

    The owner is the definition in the lowest workspace layer (repository root
    first, then declared member order), ties broken by the existing consumer
    count and finally by path and line. The cure publishes through the
    journaled semantic transaction, so a rejected gate leaves the sources
    byte-identical and the failure loud.
    """

    name: ClassVar[str] = "duplicate-apply"

    # ---------------------------------------------------------------- surface

    @classmethod
    def census_duplicates(
        cls,
        root: Path,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        groups: Sequence[p.Infra.DuplicateGroup],
        *,
        apply: bool,
    ) -> p.Result[p.Infra.DuplicateCureOutcome]:
        """Plan every duplicate and publish only a complete trivial candidate.

        Returns:
            The resulting ``p.Result[p.Infra.DuplicateCureOutcome]``.

        """
        planned = cls.plan_census(
            root,
            rope_workspace,
            groups,
            sources={
                Path(resource.real_path): resource.read()
                for resource in rope_workspace.rope_project.get_python_files()
            },
        )
        if planned.failure:
            return r[p.Infra.DuplicateCureOutcome].from_failure(planned)
        outcome, deletions = planned.value
        if not apply or not outcome.edits or outcome.plans:
            return r[p.Infra.DuplicateCureOutcome].ok(outcome)
        published = cls._publish(
            root,
            rope_project=rope_workspace.rope_project,
            working={edit.file_path: edit.updated_source for edit in outcome.edits},
            edits=outcome.edits,
            deletions=deletions,
        )
        if published.failure:
            return r[p.Infra.DuplicateCureOutcome].from_failure(published)
        return r[p.Infra.DuplicateCureOutcome].ok(outcome)

    @classmethod
    def plan_census(
        cls,
        root: Path,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        groups: Sequence[p.Infra.DuplicateGroup],
        *,
        sources: Mapping[Path, str],
    ) -> p.Result[
        tuple[p.Infra.DuplicateCureOutcome, tuple[p.Infra.DuplicateDeletion, ...]]
    ]:
        """Retain every native cure effect and manual diagnostic without publishing.

        Returns:
            The retained cure outcome with its deletions, or the first failure.

        """
        workspace_index = rope_workspace.workspace_index
        with (
            u.Infra.workspace_planned_source_view(
                rope_workspace.rope_project, sources
            ) as snapshot,
            type(rope_workspace).open_workspace(
                root,
                rope_repository_root=Path(snapshot.root.real_path),
                source_project=snapshot,
                workspace_index=workspace_index,
            ) as planning_workspace,
        ):
            return cls._plan_census_sources(
                root, planning_workspace, groups, sources=sources
            )

    @classmethod
    def _plan_census_sources(
        cls,
        root: Path,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        groups: Sequence[p.Infra.DuplicateGroup],
        *,
        sources: Mapping[Path, str],
    ) -> p.Result[
        tuple[p.Infra.DuplicateCureOutcome, tuple[p.Infra.DuplicateDeletion, ...]]
    ]:
        """Elect cures and every residual diagnostic on one frozen native workspace.

        Returns:
            The elected cure outcome with its deletions, or the first failure.

        """
        for path, source in sources.items():
            if rope_workspace.source(path) != source:
                return r[
                    tuple[
                        m.Infra.DuplicateCureOutcome,
                        tuple[p.Infra.DuplicateDeletion, ...],
                    ]
                ].fail(
                    f"duplicate planning workspace differs from its "
                    f"working view: {path}"
                )
        layers = cls._project_layers(root)
        working: MutableMapping[Path, str] = {}
        edits: list[p.Infra.SemanticMigrationEdit] = []
        plans: list[p.Infra.DuplicateCurePlan] = []
        deletions: list[p.Infra.DuplicateDeletion] = []
        bindings = 0
        for group in groups:
            if not cls._definitions_within(root, group):
                return r[
                    tuple[
                        m.Infra.DuplicateCureOutcome,
                        tuple[p.Infra.DuplicateDeletion, ...],
                    ]
                ].fail(
                    f"duplicate declaration is outside its selected "
                    f"target: {group.name}"
                )
            if not group.value_identical and not group.semantic_candidate:
                # A shared name with different payloads is a homonym, not a
                # duplicate: the census classifies it as "payloads differ" and
                # there is no cure to plan, because deleting either binding
                # would change the program.
                continue
            planned = cls._plan_group(
                rope_workspace,
                group,
                layers=layers,
                working=working,
            )
            if not isinstance(planned, p.Infra.DuplicateGroupCure):
                plans.append(planned)
                continue
            for edit in planned.edits:
                if sources.get(edit.file_path) != edit.original_source:
                    return r[
                        tuple[
                            m.Infra.DuplicateCureOutcome,
                            tuple[p.Infra.DuplicateDeletion, ...],
                        ]
                    ].fail(
                        f"duplicate effect is outside its immutable "
                        f"working view: {edit.file_path}"
                    )
            edits.extend(planned.edits)
            cls._collect_working(working, planned.edits)
            deletions.extend(
                m.Infra.DuplicateDeletion(
                    path=copy.definition.path,
                    name=group.name,
                    line=copy.definition.item.line,
                    project=copy.definition.item.project,
                )
                for copy in planned.copies
            )
            bindings += sum(len(copy.consumer_files) for copy in planned.copies)
        plans.extend(cls._jscpd_plans(root, layers=layers))
        return r[
            tuple[p.Infra.DuplicateCureOutcome, tuple[p.Infra.DuplicateDeletion, ...]]
        ].ok((
            m.Infra.DuplicateCureOutcome.model_validate({
                "edits": (tuple(edits)),
                "plans": (tuple(plans)),
                "files_changed": (len(edits)),
                "copies_removed": (len(deletions)),
                "bindings_rewired": (bindings),
            }),
            tuple(deletions),
        ))

    # -------------------------------------------------------------- planning

    @staticmethod
    def _definitions_within(root: Path, group: p.Infra.DuplicateGroup) -> bool:
        """Return whether every definition of one group lives under the target.

        Returns:
            Whether every definition path resolves inside ``root``.

        """
        return all(
            Path(item.file_path).resolve().is_relative_to(root)
            for item in group.definitions
        )

    @classmethod
    def _plan_group(
        cls,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        group: p.Infra.DuplicateGroup,
        *,
        layers: Mapping[Path, int],
        working: MutableMapping[Path, str],
    ) -> p.Infra.DuplicateCurePlan | p.Infra.DuplicateGroupCure:
        """Plan one group either as a trivial cure or as a manual plan.

        Returns:
            A ``m.Infra.DuplicateGroupCure`` for the trivial tier or a typed plan.

        """
        definitions = cls._definitions(rope_workspace, group, layers=layers)
        blocker = cls._trivial_blocker(rope_workspace, group, definitions)
        if blocker is not None:
            return cls._group_plan(group, definitions, blocker)
        cure = cls._consumer_cure(rope_workspace, definitions)
        if isinstance(cure, str):
            return cls._group_plan(group, definitions, cure)
        if cure.owner.definition.path in working:
            return cls._group_plan(
                group,
                definitions,
                "owner module is already planned by another group in this run",
            )
        edits: list[p.Infra.SemanticMigrationEdit] = []
        for copy in cure.copies:
            if copy is cure.owner:
                continue
            overlapping = (copy.definition.path, *copy.consumer_files)
            if any(path in working for path in overlapping):
                return cls._group_plan(
                    group,
                    definitions,
                    "a copy or its consumers are already planned by another "
                    "group in this run",
                )
            copy_edits = cls._copy_edits(rope_workspace, group, cure.owner, copy)
            if isinstance(copy_edits, str):
                return cls._group_plan(group, definitions, copy_edits)
            edits.extend(copy_edits)
        return m.Infra.DuplicateGroupCure.model_validate({
            "owner": (cure.owner),
            "copies": (tuple(copy for copy in cure.copies if copy is not cure.owner)),
            "edits": (tuple(edits)),
        })

    @classmethod
    def _trivial_blocker(
        cls,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        group: p.Infra.DuplicateGroup,
        definitions: Sequence[p.Infra.DuplicateDefinition],
    ) -> str | None:
        """Return why the group is outside the trivial contract, or ``None``.

        Returns:
            The blocking reason, or ``None`` when the group is trivially
            curable up to its consumer forms.

        """
        if not group.value_identical:
            return "definitions are not value-identical by the rope fingerprint"
        if len({definition.body for definition in definitions}) != 1:
            return "definition bodies are not byte-identical"
        for definition in definitions:
            blocker = cls._definition_blocker(rope_workspace, definition)
            if blocker is not None:
                return blocker
        star = cls._star_importers(rope_workspace, group)
        if star:
            return f"a module star-imports the copy: {star[0]}"
        return None

    @classmethod
    def _definition_blocker(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        definition: p.Infra.DuplicateDefinition,
    ) -> str | None:
        """Return why one definition is outside the trivial contract.

        Returns:
            The blocking reason, or ``None`` when the definition is a pure
            module-level declaration the cure may delete.

        """
        checks: Sequence[tuple[bool, str]] = (
            (
                definition.source.startswith(c.Infra.AUTOGEN_MARKER),
                "a definition lives in a generated module",
            ),
            (
                bool(c.Infra.GENERATED_EXPORT_SIDECAR_RE.match(definition.path.name)),
                "a definition lives in a generated export sidecar",
            ),
            (
                cls._is_published_export(
                    definition.item,
                    source_project=workspace.rope_project,
                ),
                "a definition is a published package export",
            ),
            (
                definition.item.scope_path != definition.item.name,
                "a definition is not module-level",
            ),
            (
                definition.item.kind not in c.Infra.DUPLICATE_TRIVIAL_KINDS,
                (
                    "definition kind is outside the trivial contract: "
                    f"{definition.item.kind}"
                ),
            ),
            (
                not cls._statement_is_pure(workspace.rope_project, definition),
                (
                    "a definition references a free name or an impure call, "
                    "so byte identity is not value identity"
                ),
            ),
        )
        return next((reason for blocked, reason in checks if blocked), None)

    @staticmethod
    @override
    def _is_published_export(
        item: p.Infra.Object,
        *,
        source_project: p.Infra.RopeProject,
    ) -> bool:
        """Keep package-published definitions outside automatic duplicate removal.

        Returns:
            Whether an ancestor initializer explicitly publishes the native binding.

        """
        if item.scope_path != item.name:
            return False
        module = u.Infra.require_source_module(
            source_project.get_pymodule(
                u.Infra.file_resource_at(source_project, Path(item.file_path))
            )
        )
        binding = module.get_scope().get_names()[item.name]
        package_name = item.module_name.rpartition(".")[0]
        package_dir = Path(item.file_path).parent
        while package_name:
            resource = u.Infra.file_resource_at(
                source_project, package_dir / c.Infra.INIT_PY
            )
            if resource.exists():
                initializer = u.Infra.require_source_module(
                    source_project.get_pymodule(resource)
                )
                if any(
                    u.Infra.same_name(
                        binding,
                        u.Infra.expression_name(initializer.get_scope(), export_name),
                    )
                    for export_name in u.Infra.public_export_names_source(initializer)
                ):
                    return True
            package_name = package_name.rpartition(".")[0]
            package_dir = package_dir.parent
        return False

    @classmethod
    def _definitions(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        group: p.Infra.DuplicateGroup,
        *,
        layers: Mapping[Path, int],
    ) -> Sequence[p.Infra.DuplicateDefinition]:
        """Read every group definition with its exact statement body.

        Returns:
            The resulting definitions ordered by file and line.

        """
        definitions: list[p.Infra.DuplicateDefinition] = []
        for item in group.definitions:
            path = Path(item.file_path).resolve()
            source = workspace.source(path)
            statement = cls._definition_statement(workspace.rope_project, source, item)
            definitions.append(
                m.Infra.DuplicateDefinition.model_validate({
                    "item": (item),
                    "path": (path),
                    "source": (source),
                    "statement": (statement),
                    "body": (
                        cls._statement_body(statement, source)
                        if statement is not None
                        else ""
                    ),
                    "consumers": (item.references_count),
                    "layer": (cls._layer_of(path, layers)),
                }),
            )
        return sorted(
            definitions,
            key=lambda definition: (
                definition.path.as_posix(),
                definition.item.line,
            ),
        )

    @staticmethod
    def _definition_statement(
        project: p.Infra.RopeProject,
        source: str,
        item: p.Infra.Object,
    ) -> p.Infra.LogicalStatement | None:
        """Return the module-level statement that defines one inventory object.

        Returns:
            The Rope declaration region, or ``None`` for a nonlocal binding.

        """
        module = u.Infra.build_string_module(project, source)
        scope = module.get_scope()
        binding = scope.get_defined_names().get(item.name)
        if binding is None:
            return None
        owner, line = binding.get_definition_location()
        if owner is not module or line != item.line:
            return None
        statements = u.Infra.logical_statements(source)
        statement = next(
            (
                row
                for row in statements
                if row.line == line
                and row.enclosing_kind == c.Infra.RopeScopeKind.MODULE
            ),
            None,
        )
        if statement is None:
            return None
        for child in scope.get_scopes():
            if child.pyobject is not binding.get_object():
                continue
            start, _stop = child.get_region()
            end_line = child.get_end()
            end = sum(len(text) for text in source.splitlines(keepends=True)[:end_line])
            return statement.model_copy(
                update={
                    "line": source.count("\n", 0, start) + 1,
                    "end_line": end_line,
                    "start_offset": start,
                    "end_offset": end,
                    "text": source[start:end],
                },
            )
        return statement

    @staticmethod
    def _statement_body(statement: p.Infra.LogicalStatement | None, source: str) -> str:
        """Return the exact source text of one definition statement.

        Returns:
            The resulting ``str``.

        """
        if statement is None:
            return ""
        return source[statement.start_offset : statement.end_offset]

    @staticmethod
    def _binding_is_unifiable(
        module: p.Infra.RopePyModule, definition: p.Infra.DuplicateDefinition
    ) -> bool:
        """Return whether the definition name resolves to one module binding.

        Returns:
            Whether the module scope exposes the definition name exactly once
            so purity analysis can reason about a single binding.

        """
        module_scope = module.get_scope()
        binding = module_scope.get_defined_names().get(definition.item.name)
        return not (
            binding is None
            or (
                isinstance(binding, p.Infra.RopeAssignedName)
                and len(binding.assignments) != 1
            )
        )

    @classmethod
    def _statement_is_pure(
        cls, project: p.Infra.RopeProject, definition: p.Infra.DuplicateDefinition
    ) -> bool:
        """Return whether the statement is byte-identity-safe to unify.

        Every loaded name must be a builtin and every call must invoke one of
        the pure builtin constructors, so the copied text cannot read a module
        context (``__name__``), an imported global, or a side-effectful
        factory that would make equal text mean different values in two
        modules.

        Returns:
            Whether the statement is a pure module-level definition.

        """
        statement = definition.statement
        if statement is None:
            return False
        module = u.Infra.build_string_module(project, definition.source)
        if not cls._binding_is_unifiable(module, definition):
            return False
        targets = frozenset(
            row.start_offset + len(row.text) - len(row.text.lstrip())
            for row in u.Infra.logical_statements(definition.source)
            if row.category
            in {c.Infra.StatementCategory.ASSIGN, c.Infra.StatementCategory.ANN_ASSIGN}
            and statement.start_offset <= row.start_offset < statement.end_offset
            and u.Infra.target_name(row)
        )
        builtins = u.Infra.require_semantic_module(
            project.get_module("builtins")
        ).get_attributes()
        for start, stop in u.Infra.semantic_regions(
            module,
            "${duplicate_expression}",
            arguments={},
            start=statement.start_offset,
            end=statement.end_offset,
        ):
            expression = definition.source[start:stop]
            if expression.isidentifier() and start not in targets:
                scope = u.Infra.scope_at(module, start)
                actual = u.Infra.expression_name(scope, expression)
                expected = builtins.get(expression)
                if expected is None or not u.Infra.same_name(expected, actual):
                    return False
                if (
                    u.Infra.word_is_function_call(definition.source, start)
                    and expression not in c.Infra.DUPLICATE_PURE_CONSTRUCTORS
                ):
                    return False
            elif "." in expression and u.Infra.word_is_function_call(
                definition.source, stop - 1
            ):
                return False
        return True

    @classmethod
    def _star_importers(
        cls,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        group: p.Infra.DuplicateGroup,
    ) -> Sequence[str]:
        """Return the workspace modules that star-import a copy module.

        Returns:
            The resulting ``Sequence[str]``.

        """
        copy_modules = {
            item.module_name for item in group.definitions if item.module_name
        }
        importers: list[str] = []
        for resource in rope_workspace.rope_project.get_python_files():
            path = Path(resource.real_path).resolve()
            imports = u.Infra.resolve_module_imports(
                rope_workspace.rope_project, resource
            )
            for statement in u.Infra.import_statements(imports):
                star = u.Infra.import_statement_module_name(
                    statement
                ) in copy_modules and any(
                    name == "*"
                    for name, _alias in u.Infra.import_statement_names_and_aliases(
                        statement
                    )
                )
                if star:
                    importers.append(path.as_posix())
        return tuple(sorted(importers))

    # ------------------------------------------------------------- consumers

    @classmethod
    def _consumer_cure(
        cls,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        definitions: Sequence[p.Infra.DuplicateDefinition],
    ) -> p.Infra.DuplicateGroupCure | str:
        """Partition every copy's rope occurrences into rewritable consumers.

        Returns:
            The trivial cure with its elected owner, or the reason the
            consumer forms exceed the trivial contract.

        """
        cure_copies: list[p.Infra.DuplicateCopyCure] = []
        for definition in definitions:
            located = cls._located_occurrences(rope_workspace, definition)
            if isinstance(located, str):
                return located
            consumer_files: list[Path] = []
            in_module_uses = 0
            for path, line in located:
                if path == definition.path and line == definition.item.line:
                    continue
                if path == definition.path:
                    in_module_uses += 1
                    continue
                generated = rope_workspace.source(path).startswith(
                    c.Infra.AUTOGEN_MARKER
                )
                if generated or c.Infra.GENERATED_EXPORT_SIDECAR_RE.match(path.name):
                    return f"a consumer is generated: {path}"
                if not cls._consumer_is_rebindable(
                    rope_workspace,
                    path,
                    line,
                    name=definition.item.name,
                    module=definition.item.module_name,
                ):
                    return (
                        f"consumer {path}:{line} does not rebind the copy "
                        "through its import"
                    )
                if path not in consumer_files:
                    consumer_files.append(path)
            cure_copies.append(
                m.Infra.DuplicateCopyCure.model_validate({
                    "definition": (definition),
                    "consumer_files": (tuple(sorted(consumer_files))),
                    "in_module_uses": (in_module_uses),
                }),
            )
        owner = min(
            cure_copies,
            key=lambda copy: (
                copy.definition.layer,
                -(
                    len(copy.consumer_files)
                    + copy.in_module_uses
                    + copy.definition.consumers
                ),
                copy.definition.path.as_posix(),
                copy.definition.item.line,
            ),
        )
        return m.Infra.DuplicateGroupCure.model_validate({
            "owner": (owner),
            "copies": (tuple(cure_copies)),
            "edits": (()),
        })

    @classmethod
    def _located_occurrences(
        cls,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        definition: p.Infra.DuplicateDefinition,
    ) -> Sequence[tuple[Path, int]] | str:
        """Locate every rope occurrence of one definition's binding.

        Returns:
            ``(file, line)`` pairs, or the reason the definition cannot be
            located in its module.

        """
        resource = rope_workspace.resource(definition.path)
        if resource is None:
            return f"definition is not a rope resource: {definition.path}"
        lines = definition.source.splitlines(keepends=True)
        offset = u.Infra.find_identifier_offset_in_lines(
            lines,
            line=definition.item.line,
            symbol=definition.item.name,
        )
        if offset is None:
            return (
                f"definition identifier unavailable: "
                f"{definition.path}:{definition.item.line}"
            )
        hits = u.Infra.find_occurrences(rope_workspace.rope_project, resource, offset)
        located: list[tuple[Path, int]] = []
        for hit in hits:
            path = u.Infra.location_file_path(hit)
            line = getattr(hit, "lineno", None)
            if path is None or not isinstance(line, int):
                return f"rope occurrence is not locatable for {definition.path}"
            located.append((path, line))
        return located

    @classmethod
    def _consumer_is_rebindable(
        cls,
        workspace: p.Infra.RopeWorkspaceDsl,
        path: Path,
        line: int,
        *,
        name: str,
        module: str,
    ) -> bool:
        """Return whether one consumer occurrence rebinds through its import.

        The trivial tier rewrites ``from <copy module> import <name>`` — one
        alias moved by the rope import owner, whatever else the statement
        imports. So the occurrence is rewritable exactly when it is the alias
        site of such an import or a plain name read bound by one; module
        attribute reads, relative imports and star bindings leave the trivial
        tier with the group.

        Returns:
            Whether the consumer occurrence rebinds as an import.

        """
        resource = workspace.resource(path)
        if resource is None:
            return False
        resource = u.Infra.require_file_resource(resource, path)
        imports = u.Infra.resolve_module_imports(workspace.rope_project, resource)
        imported = False
        for statement in u.Infra.import_statements(imports):
            if u.Infra.import_statement_module_name(statement) != module:
                continue
            if not any(
                original == name
                for original, _alias in u.Infra.import_statement_names_and_aliases(
                    statement
                )
            ):
                continue
            imported = True
            if statement.start_line <= line < statement.end_line:
                return True
        if not imported:
            return False
        pymodule = u.Infra.resolve_pymodule(workspace.rope_project, resource)
        lines = pymodule.source_code.splitlines(keepends=True)
        start = sum(len(text) for text in lines[: line - 1])
        end = start + len(lines[line - 1])
        return any(
            pymodule.source_code[first:last].isidentifier()
            for first, last in u.Infra.semantic_regions(
                pymodule,
                "${duplicate_consumer}",
                arguments={"duplicate_consumer": f"name={module}.{name}"},
                start=start,
                end=end,
            )
        )

    # ----------------------------------------------------------------- edits

    @classmethod
    def _copy_edits(
        cls,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        group: p.Infra.DuplicateGroup,
        owner: p.Infra.DuplicateCopyCure,
        copy: p.Infra.DuplicateCopyCure,
    ) -> Sequence[p.Infra.SemanticMigrationEdit] | str:
        """Plan one copy's deletion plus its consumer and in-module rebinds.

        Returns:
            The resulting edits, or the reason the copy cannot be rewritten.

        """
        owner_module = owner.definition.item.module_name
        if not owner_module:
            return f"owner module name is unresolved: {owner.definition.path}"
        if copy.definition.path == owner.definition.path:
            return "owner and copy share one definition"
        deletion = cls._deletion_edit(rope_workspace, group.name, owner_module, copy)
        if isinstance(deletion, str):
            return deletion
        consumer_edits = cls._consumer_edits(
            rope_workspace,
            name=group.name,
            owner_module=owner_module,
            copy=copy,
        )
        if isinstance(consumer_edits, str):
            return consumer_edits
        return (deletion, *consumer_edits)

    @classmethod
    def _deletion_edit(
        cls,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        name: str,
        owner_module: str,
        copy: p.Infra.DuplicateCopyCure,
    ) -> p.Infra.SemanticMigrationEdit | str:
        """Plan one copy module's statement deletion and its in-module rebind.

        Returns:
            The resulting edit, or the reason the copy cannot be rewritten.

        """
        copy_file = copy.definition.path
        resource = rope_workspace.resource(copy_file)
        if resource is None:
            return f"copy is not a rope resource: {copy_file}"
        original = copy.definition.source
        if copy.in_module_uses:
            rebound = u.Infra.add_import(
                rope_workspace.rope_project,
                resource,
                owner_module,
                (name,),
                apply=False,
            )
            if rebound is None:
                return f"in-module owner import did not plan: {copy_file}"
            updated = cls._remove_statement(
                rope_workspace.rope_project, resource, rebound, copy.definition
            )
            if updated is None:
                return f"copy statement vanished while planning: {copy_file}"
        else:
            updated = cls._remove_statement(
                rope_workspace.rope_project, resource, original, copy.definition
            )
            if updated is None:
                return f"copy statement did not match while planning: {copy_file}"
        detail = (
            (
                f"deleted duplicate {name} from {copy_file} in favour of "
                f"owner {owner_module}"
            ),
        )
        return m.Infra.SemanticMigrationEdit(
            file_path=copy_file,
            original_source=original,
            updated_source=updated,
            changes=detail,
        )

    @classmethod
    def _consumer_edits(
        cls,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        *,
        name: str,
        owner_module: str,
        copy: p.Infra.DuplicateCopyCure,
    ) -> Sequence[p.Infra.SemanticMigrationEdit] | str:
        """Rebind every consumer import of one copy onto the owner module.

        Returns:
            The resulting edits, or the reason a consumer cannot be rewritten.

        """
        copy_module = copy.definition.item.module_name
        edits: list[p.Infra.SemanticMigrationEdit] = []
        for consumer in copy.consumer_files:
            consumer_resource = rope_workspace.resource(consumer)
            if consumer_resource is None:
                return f"consumer is not a rope resource: {consumer}"
            planned = u.Infra.plan_from_import_aliases(
                rope_workspace.rope_project,
                consumer_resource,
                source_module=copy_module,
                target_module=owner_module,
                aliases=(name,),
            )
            if planned.failure:
                return f"consumer import did not plan: {consumer}: {planned.error}"
            detail = (f"rebound {name} from {copy_module} to owner {owner_module}",)
            edits.append(
                m.Infra.SemanticMigrationEdit(
                    file_path=consumer,
                    original_source=consumer_resource.read(),
                    updated_source=planned.value,
                    changes=detail,
                ),
            )
        return edits

    @classmethod
    def _remove_statement(
        cls,
        project: p.Infra.RopeProject,
        resource: p.Infra.RopeResource,
        source: str,
        definition: p.Infra.DuplicateDefinition,
    ) -> str | None:
        """Delete one definition statement from its module source.

        Returns:
            The rewritten source, or ``None`` when the statement no longer
            matches the planned definition.

        """
        if not definition.body or source.count(definition.body) != 1:
            return None
        start = source.index(definition.body)
        declaration_line = (
            source.count("\n", 0, start)
            + 1
            + definition.item.line
            - (
                definition.statement.line
                if definition.statement is not None
                else definition.item.line
            )
        )
        item = definition.item.model_copy(update={"line": declaration_line})
        statement = cls._definition_statement(project, source, item)
        if statement is None or cls._statement_body(statement, source) != (
            definition.body
        ):
            return None
        change = u.Infra.content_change(
            resource,
            source,
            (
                m.Infra.SourceRewrite(
                    start=statement.start_offset,
                    end=statement.end_offset,
                    text="",
                ),
            ),
        )
        return u.Infra.normalize_top_level_spacing(change.new_contents)

    @staticmethod
    def _collect_working(
        working: MutableMapping[Path, str],
        edits: Sequence[p.Infra.SemanticMigrationEdit],
    ) -> None:
        """Compose validated edits into the shared working map.

        Raises:
            ValueError: If two plans disagree about one file's base, or a
                plan declares a creation a duplicate cure never performs.

        """
        for edit in edits:
            original = edit.original_source
            if original is None:
                msg = f"duplicate cure plans never create files: {edit.file_path}"
                raise ValueError(msg)
            current = working.setdefault(edit.file_path, original)
            if current != original:
                msg = f"duplicate cure plans disagree for {edit.file_path}"
                raise ValueError(msg)
            working[edit.file_path] = edit.updated_source

    # --------------------------------------------------------------- publish

    @classmethod
    def _publish(
        cls,
        root: Path,
        *,
        rope_project: p.Infra.RopeProject,
        working: Mapping[Path, str],
        edits: Sequence[p.Infra.SemanticMigrationEdit],
        deletions: Sequence[p.Infra.DuplicateDeletion],
    ) -> p.Result[bool]:
        """Normalize every planned source and publish the journaled batch.

        Returns:
            The resulting ``p.Result[bool]``.

        Raises:
            ValueError: If source changed after semantic preflight.

        """
        plans: list[p.Infra.CodegenFilePlan] = []
        for path in sorted(working):
            state = u.Cli.atomic_read_binary_file_state(path, required=True).unwrap()
            original = next(
                edit.original_source for edit in edits if edit.file_path == path
            )
            if (
                state.content is None
                or state.content.decode(c.DEFAULT_ENCODING) != original
            ):
                msg = f"source changed after duplicate-cure preflight: {path}"
                raise ValueError(msg)
            plans.append(
                m.Infra.CodegenFilePlan(
                    project=(u.Infra.project_root(path) or root).resolve(),
                    path=path.resolve(),
                    before=state,
                    desired_content=working[path].encode(c.DEFAULT_ENCODING),
                    desired_mode=state.mode,
                    owner=cls.name,
                ),
            )

        def verify(published_root: Path) -> p.Result[bool]:
            """Prove the published rewrite, then run its joint consumer gates.

            Returns:
                The resulting ``p.Result[bool]``.

            """
            residue = cls._published_residue(
                rope_project,
                edits,
                deletions,
                source_root=root,
                published_root=published_root,
            )
            if residue is not None:
                return r[bool].fail(residue)
            return FlextInfraWorkspaceChecker(
                repository_root=published_root,
            ).execute_payload(
                m.Infra.RunCommand(
                    repository_root=published_root,
                    projects=cls._publication_projects(root, plans),
                    reports_dir=str(
                        m.Infra.RunCommand(repository_root=root).reports_dir_path
                    ),
                    gates=(c.Infra.LINT, c.Infra.PYREFLY, c.Infra.FRESH_IMPORT),
                ),
                source_checkout=root,
            )

        return FlextInfraTransformersSemantic.publish_semantic_artifact_plans(
            plans,
            repository_root=root,
            options=m.Infra.SemanticPublicationOptions(
                validator=verify,
                projection_roots=tuple(sorted(u.Infra.governed_project_roots(root))),
            ),
        ).map(bool)

    @staticmethod
    def _publication_projects(
        root: Path,
        plans: Sequence[p.Infra.CodegenFilePlan],
    ) -> tuple[str, ...]:
        """Collect the governed projects affected by the publication batch.

        Returns:
            Sorted, unique project paths relative to the repository root.

        """
        projects: set[str] = set()
        for plan in plans:
            project = u.Infra.project_root(plan.path)
            if project is not None:
                projects.add(str(project.relative_to(root)))
        return tuple(sorted(projects))

    @classmethod
    def _published_residue(
        cls,
        project: p.Infra.RopeProject,
        edits: Sequence[p.Infra.SemanticMigrationEdit],
        deletions: Sequence[p.Infra.DuplicateDeletion],
        *,
        source_root: Path,
        published_root: Path,
    ) -> str | None:
        """Return the first planned rewrite the published sources contradict.

        The publication validates a previewed candidate tree before any live
        file changes, so every planned path is read at its place under
        ``published_root``.

        Returns:
            The residue description, or ``None`` when the published bytes
            carry every planned deletion and rebind.

        """
        base = source_root.resolve()
        for deletion in deletions:
            published = (
                published_root / Path(deletion.path).resolve().relative_to(base)
            ).read_text(encoding=c.DEFAULT_ENCODING)
            module = u.Infra.build_string_module(project, published)
            scope = module.get_scope()
            if deletion.name in scope.get_defined_names():
                return f"published source still defines the copy: {deletion.path}"
        for edit in edits:
            published = (
                published_root / Path(edit.file_path).resolve().relative_to(base)
            ).read_text(encoding=c.DEFAULT_ENCODING)
            if published != edit.updated_source and not cls._normalized_equal(
                published,
                edit.updated_source,
            ):
                return (
                    f"published source does not carry the planned rewrite: "
                    f"{edit.file_path}"
                )
        return None

    @staticmethod
    def _normalized_equal(published: str, planned: str) -> bool:
        """Compare published and planned sources ignoring blank-line layout.

        The publication normalizes each file with the real Ruff configuration,
        so the published bytes may differ from the planned text in import
        order and blank-line runs only. Blank-line-insensitive equality keeps
        that normalization visible without re-running the formatter.

        Returns:
            Whether the two sources agree modulo blank lines.

        """
        published_lines = [line for line in published.splitlines() if line.strip()]
        planned_lines = [line for line in planned.splitlines() if line.strip()]
        return published_lines == planned_lines

    # ----------------------------------------------------------------- plans

    @classmethod
    def _group_plan(
        cls,
        group: p.Infra.DuplicateGroup,
        definitions: Sequence[p.Infra.DuplicateDefinition],
        reason: str,
    ) -> p.Infra.DuplicateCurePlan:
        """Build the manual assisted-cure plan of one non-trivial group.

        Returns:
            The resulting ``m.Infra.DuplicateCurePlan``.

        """
        owner = min(
            definitions,
            key=lambda definition: (
                definition.layer,
                -definition.consumers,
                definition.path.as_posix(),
                definition.item.line,
            ),
        )
        edits = [
            m.Infra.DuplicateCureEdit(
                file_path=owner.path,
                line=owner.item.line,
                action=c.Infra.DUPLICATE_KEEP_ACTION,
                detail=f"keep owner {owner.item.module_name}.{group.name}",
            ),
        ]
        edits.extend(
            m.Infra.DuplicateCureEdit(
                file_path=copy.path,
                line=copy.item.line,
                action=c.Infra.DUPLICATE_DELETE_ACTION,
                detail=(
                    "unify into the owner and delete this definition of "
                    f"{group.name} after rewiring its consumers"
                ),
            )
            for copy in definitions
            if copy is not owner
        )
        return m.Infra.DuplicateCurePlan(
            name=group.name,
            kind=group.kind,
            origin="census",
            reason=reason,
            owner_file_path=owner.path,
            owner_line=owner.item.line,
            owner_project=owner.item.project,
            edits=tuple(edits),
        )

    @classmethod
    def _jscpd_plans(
        cls,
        root: Path,
        *,
        layers: Mapping[Path, int],
    ) -> tuple[p.Infra.DuplicateCurePlan, ...]:
        """Plan every semantic jscpd clone the engine does not auto-unify.

        Returns:
            The resulting plans; an absent report yields none.

        Raises:
            ValueError: If the jscpd report exists but does not validate.

        """
        report_path = (
            root / c.Infra.JSCPD_REPORT_DIRNAME / c.Infra.JSCPD_REPORT_FILENAME
        )
        if not report_path.is_file():
            return ()
        parsed = u.Cli.json_loads(report_path.read_text(encoding=c.DEFAULT_ENCODING))
        if parsed.failure:
            msg = f"jscpd report is not parseable: {report_path}: {parsed.error}"
            raise ValueError(msg)
        validated = u.validate_value(
            m.Infra.JscpdReport,
            u.Cli.json_as_mapping(parsed.value),
        )
        if validated.failure:
            msg = f"jscpd report is not a typed report: {report_path}"
            raise ValueError(msg)
        plans: list[p.Infra.DuplicateCurePlan] = []
        seen: set[str] = set()
        for report_duplicate in validated.value.duplicates:
            plan = cls._semantic_clone_plan(
                report_duplicate,
                seen=seen,
                layers=layers,
            )
            if plan is not None:
                plans.append(plan)
        return tuple(plans)

    @classmethod
    def _semantic_clone_plan(
        cls,
        report_duplicate: p.Infra.JscpdDuplicate,
        *,
        seen: MutableSet[str],
        layers: Mapping[Path, int],
    ) -> p.Infra.DuplicateCurePlan | None:
        """Plan one jscpd clone; jscpd's own passes own what counts as one.

        Returns:
            The resulting plan, or ``None`` when the clone is a double-scan
            mirror or already seen.

        """
        first = report_duplicate.first_file
        second = report_duplicate.second_file
        sides = (
            (first, cls._side_file_name(first), cls._side_span_key(first)),
            (second, cls._side_file_name(second), cls._side_span_key(second)),
        )
        if sides[0][2] == sides[1][2]:
            return None
        mirror = "|".join(sorted((sides[0][2], sides[1][2])))
        if mirror in seen:
            return None
        seen.add(mirror)
        owner_side, other_side = sorted(sides, key=cls._side_layer_key(layers))
        return cls._clone_plan(report_duplicate.lines, owner_side, other_side)

    @staticmethod
    def _side_file_name(side: p.Infra.JscpdFile) -> str:
        """Return the typed clone side's on-disk file name.

        jscpd names markdown-embedded code blocks ``<file>:<language>``; the
        range belongs to that embedded block, and ownership to the real file.

        Returns:
            The clone side's file name without any virtual suffix.

        """
        raw = side.name
        file_name, separator, _language = raw.rpartition(":")
        return file_name if separator and file_name and "." in file_name else raw

    @classmethod
    def _side_span_key(cls, side: p.Infra.JscpdFile) -> str:
        """Return the typed clone side's on-disk span identity.

        Returns:
            The clone side's ``<file>:<start-line>:<end-line>`` identity.

        """
        name = cls._side_file_name(side)
        return f"{name}:{side.start_location.line}:{side.end_location.line}"

    @staticmethod
    def _side_layer_key(
        layers: Mapping[Path, int],
    ) -> Callable[[tuple[p.Infra.JscpdFile, str, str]], tuple[int, str]]:
        """Order one clone side by its containing project layer and path.

        Returns:
            The sort key over ``(side, name, span)`` triples.

        """

        def key(side: tuple[p.Infra.JscpdFile, str, str]) -> tuple[int, str]:
            """Layer then path.

            Returns:
                The resulting ``tuple[int, str]``.

            """
            return (
                FlextInfraCodemodDuplicateApply._layer_of(Path(side[1]), layers),
                side[1],
            )

        return key

    @classmethod
    def _clone_plan(
        cls,
        lines: int,
        owner_side: tuple[p.Infra.JscpdFile, str, str],
        other_side: tuple[p.Infra.JscpdFile, str, str],
    ) -> p.Infra.DuplicateCurePlan:
        """Build one manual plan for a structural two-sided jscpd clone.

        Returns:
            The resulting ``m.Infra.DuplicateCurePlan``.

        """

        def side_line(side: p.Infra.JscpdFile) -> int:
            """Start line.

            Returns:
                The resulting ``int``.

            """
            return side.start_location.line

        return m.Infra.DuplicateCurePlan(
            name=Path(owner_side[1]).name,
            kind="clone",
            origin="jscpd",
            reason=(
                "structural clone: automated extraction has no proven owner, "
                "captured-binding, and consumer-rebinding contract"
            ),
            owner_file_path=Path(owner_side[1]),
            owner_line=side_line(owner_side[0]),
            edits=(
                m.Infra.DuplicateCureEdit(
                    file_path=Path(owner_side[1]),
                    line=side_line(owner_side[0]),
                    action=c.Infra.DUPLICATE_KEEP_ACTION,
                    detail=(
                        f"extend this owner block ({owner_side[2]}, {lines} "
                        "lines) and rewire the clone's consumers onto a "
                        "shared helper"
                    ),
                ),
                m.Infra.DuplicateCureEdit(
                    file_path=Path(other_side[1]),
                    line=side_line(other_side[0]),
                    action=c.Infra.DUPLICATE_DELETE_ACTION,
                    detail=(
                        f"delete the clone block ({other_side[2]}) after the "
                        "manual rewire"
                    ),
                ),
            ),
        )

    # ---------------------------------------------------------------- layers

    @classmethod
    def _project_layers(cls, root: Path) -> Mapping[Path, int]:
        """Order the workspace projects from the most shared layer down.

        The repository root itself is layer ``-1``; declared members follow
        their declaration order, so the lowest index is the most shared layer.

        Returns:
            The resulting mapping of project root to layer index.

        """
        resolved = root.resolve()
        layers: MutableMapping[Path, int] = {resolved: -1}
        for index, project in enumerate(u.Infra.discover_project_roots(resolved)):
            layers.setdefault(project.resolve(), index)
        return layers

    @staticmethod
    def _layer_of(path: Path, layers: Mapping[Path, int]) -> int:
        """Return the lowest layer whose project root contains ``path``.

        Returns:
            The containing layer index, or the unowned layer past the last.

        """
        containing = [
            (project, layer)
            for project, layer in layers.items()
            if path.is_relative_to(project)
        ]
        if not containing:
            return len(layers)
        return max(containing, key=lambda item: len(item[0].parts))[1]


__all__: list[str] = ["FlextInfraCodemodDuplicateApply"]
