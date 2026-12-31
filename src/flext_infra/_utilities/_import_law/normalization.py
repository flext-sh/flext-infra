"""Canonical FLEXT import-law enforcement engine.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
import difflib
import itertools
from collections.abc import Callable, Collection, Mapping, MutableMapping, Sequence
from contextlib import ExitStack
from functools import cache, partial
from pathlib import Path
from typing import ClassVar

from flext_cli import u

from flext_infra import c, config, m, p, r, t
from flext_infra._utilities import (
    FlextInfraUtilitiesCodegenFilePlan,
    FlextInfraUtilitiesCodegenNamespace,
    FlextInfraUtilitiesDiscovery,
    FlextInfraUtilitiesProjectDiscovery,
    FlextInfraUtilitiesWorkspaceSnapshot,
)
from flext_infra._utilities._import_law import (
    FlextInfraUtilitiesImportLawGraph,
    FlextInfraUtilitiesImportLawPlacement,
    FlextInfraUtilitiesImportLawRoutes,
)
from flext_infra._utilities._rope import (
    FlextInfraRopeNativeProject,
    FlextInfraUtilitiesRopeAnalysis,
    FlextInfraUtilitiesRopeCore,
    FlextInfraUtilitiesRopeModulePatch,
    FlextInfraUtilitiesRopeRuntime,
    FlextInfraUtilitiesRopeSourceBasesAliases,
    FlextInfraUtilitiesRopeSourceBasesRuntime,
)
from flext_infra._utilities._semantic_cutover import (
    FlextInfraUtilitiesSemanticCutoverOwnMro,
)


class FlextInfraUtilitiesImportLawNormalization(
    FlextInfraUtilitiesImportLawRoutes,
    FlextInfraUtilitiesImportLawPlacement,
    FlextInfraUtilitiesImportLawGraph,
):
    """Rewrite one module's imports into the FLEXT import law.

    The law (operator-ruling-2026-10-08-import-law), applied to every module
    of a namespace (the source package or an internal tier such as
    ``tests``) except the generated package initializers:

    1. Every import lives at module level; ``try/except ImportError`` guards
       become plain imports. Only a function of a generated subfacade may
       import, and only from the lazy ``__init__`` of the subfolder it owns.
    2. Imports follow the tooling layer order (settings, config, c, p, t, p, m,
       u, other, base, services, api, cli). An enclosing facade that depends on
       its fragment is also a reverse edge, even at the same layer, and so is an
       import whose provider imports this module back. A reverse
       import read only in annotations moves under ``if TYPE_CHECKING:``; a
       runtime read keeps its place and its finding for repair.
    3. A root alias (facade and operational letters, ``config``,
       ``settings``, names the namespace root re-exports) binds through the
       module's own namespace root; facade modules keep the letters they
       declare; family packages and runtime facade dependencies retain their
       external providers, and settings/config modules keep their own law.
    4. A concrete object binds through the nearest package ``__init__`` that
       publishes it lazily.
    5. A root alias the module reads but binds nowhere is imported from its
       namespace root; an alias imported from the module's own root that the
       module also defines is dropped.

    ``make mod`` runs it over every governed file; the ``make check`` lint
    recipe ``normalize-imports`` runs it over each file Ruff reports for
    ``import-outside-top-level``, so both verbs converge on one fixed point.
    """

    # Shared totals for one pass. Deferred classes keep one diagnostic row;
    # the pass owner emits the aggregate without repeating every class.
    _annotation_classified: ClassVar[t.Infra.MutableSetOf[tuple[str, str, int]]] = set()
    _annotation_deferred: ClassVar[t.Infra.MutableSetOf[tuple[str, str, int]]] = set()
    # Names no package publishes; the rule row's severity covers them.
    _import_violations: ClassVar[t.Infra.MutableSetOf[tuple[Path, str]]] = set()
    # Taken names and generated-source drift; they fail whatever that severity.
    _fatal_violations: ClassVar[t.Infra.MutableSetOf[tuple[Path, str]]] = set()

    @classmethod
    def _import_law_annotation_summary(cls) -> None:
        """Emit one aggregate annotation-classification row and reset totals."""
        if not cls._annotation_classified:
            return
        u.Cli.info(
            "annotation classification summary "
            f"modules={len({module for module, _, _ in cls._annotation_classified})} "
            f"classes={len(cls._annotation_classified)} "
            f"deferred={len(cls._annotation_deferred)}"
        )
        cls._annotation_classified.clear()
        cls._annotation_deferred.clear()

    @classmethod
    def plan_import_normalization(
        cls,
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
        attempt = r.safe(
            cls._plan_import_normalization_phase,
            exceptions=FlextInfraUtilitiesWorkspaceSnapshot.MOD_MODULE_FAILURE_TYPES,
        )(
            project_root,
            files,
            sources=sources,
            declared_files=declared_files,
            snapshot=snapshot,
        )
        if attempt.failure:
            return r[tuple[p.Infra.CodegenFilePlan, ...]].from_failure(attempt)
        return attempt.value

    @classmethod
    def _plan_import_normalization_phase(
        cls,
        root: Path,
        files: Sequence[Path],
        *,
        sources: Mapping[Path, str],
        declared_files: tuple[p.Infra.CodegenFilePlan, ...],
        snapshot: p.Infra.WorkspaceSnapshot,
    ) -> p.Result[tuple[p.Infra.CodegenFilePlan, ...]]:
        """Plan import rewrites against the working sources.

        Returns:
            The declared file effects, then one plan per rewritten file, or the
            first planning failure.

        """
        result_type = r[tuple[p.Infra.CodegenFilePlan, ...]]
        root = root.resolve()
        initializer_effects = {
            plan.path: plan
            for plan in declared_files
            if FlextInfraUtilitiesCodegenFilePlan.codegen_file_requires_effect(plan)
        }
        # Read before the plan binds the same engine.
        unplanned_graph = (
            cls._import_law_tree_graph(snapshot, root, sources)
            if initializer_effects
            else None
        )
        with ExitStack() as stack:
            source_project = stack.enter_context(
                FlextInfraUtilitiesWorkspaceSnapshot.workspace_planned_source_view(
                    snapshot.engine,
                    {
                        path: text
                        for path, text in sources.items()
                        if path not in initializer_effects
                    },
                    declared_files=tuple(initializer_effects.values()),
                )
            )
            stack.enter_context(source_project.frozen_layout())
            owned, sources = cls._import_law_populations(
                source_project, snapshot, root, sources.keys() | initializer_effects
            )
            paths = tuple(sorted(sources))
            graph = cls.snapshot_import_graph(
                source_project,
                resources=cls._import_law_import_resources(source_project, paths),
            )
            import_graph, modules = graph
            member_resolver = (
                FlextInfraUtilitiesRopeSourceBasesRuntime.source_member_resolver(
                    source_project,
                    sources={
                        module: (path, sources[path])
                        for path, module in modules.items()
                        if path in sources
                    },
                )
            )
            runtime_diagnostics: dict[str, t.StrTuple] = {}
            plans = cls._import_law_plan_import_sources(
                location=(root, tuple(sorted(owned.intersection(files)))),
                sources=sources,
                snapshot=snapshot,
                native=(source_project, import_graph, member_resolver),
                runtime_diagnostics=runtime_diagnostics,
            )
            if plans.failure:
                return plans
            # The first graph already includes the proposed initializers.
            if plans.value:
                stack.enter_context(
                    FlextInfraUtilitiesWorkspaceSnapshot.workspace_planned_source_view(
                        source_project, {}, declared_files=plans.value
                    )
                )
                graph = cls.snapshot_import_graph(
                    source_project,
                    resources=cls._import_law_import_resources(source_project, paths),
                )
            if message := cls._import_law_cycle_message(
                (root, source_project),
                graph,
                owned,
                before=import_graph if unplanned_graph is None else unplanned_graph,
                runtime_diagnostics=runtime_diagnostics,
            ):
                return result_type.fail(message)
            return result_type.ok(
                FlextInfraUtilitiesCodegenFilePlan.codegen_compose_file_plans(
                    (*initializer_effects.values(), *plans.value), ordered=True
                )
            )

    @classmethod
    def _import_law_tree_graph(
        cls,
        snapshot: p.Infra.WorkspaceSnapshot,
        root: Path,
        sources: Mapping[Path, str],
    ) -> Mapping[str, frozenset[str]]:
        """Read the runtime imports of the tree without the plan.

        Returns:
            The import graph of the working sources, with no declared effects.

        """
        with FlextInfraUtilitiesWorkspaceSnapshot.workspace_planned_source_view(
            snapshot.engine, sources
        ) as tree:
            _, texts = cls._import_law_populations(tree, snapshot, root, sources.keys())
            resources = cls._import_law_import_resources(tree, tuple(sorted(texts)))
            return cls.snapshot_import_graph(tree, resources=resources)[0]

    @staticmethod
    def _import_law_populations(
        project: p.Infra.RopeProject,
        snapshot: p.Infra.WorkspaceSnapshot,
        root: Path,
        captured: Collection[Path],
    ) -> tuple[frozenset[Path], Mapping[Path, str]]:
        """Separate the modules a pass plans from those it can read.

        The captured inventory owns the planned population. A governed module
        the caller does not plan (a quarantined one) still declares what the
        others import, unless it has no import name. Tracked modules the scan
        targets exclude stay unread: this run never observed them. Every read
        uses the candidate view, so a retired or moved provider stays absent.

        Returns:
            The planned modules, and the text of every readable one.

        """
        listed = frozenset(
            FlextInfraUtilitiesWorkspaceSnapshot.workspace_python_files(
                snapshot, root, project=project
            )
        )
        owned = listed.intersection(captured)
        readable = owned
        if unplanned := listed - owned:
            discovery = FlextInfraUtilitiesProjectDiscovery
            readable |= {
                path
                for target in discovery.governed_scan_targets(
                    root, source_project=project
                )
                if (path := root / target) in unplanned
                and discovery.module_name_for_file(
                    path, project_root=root, source_project=project
                )
            }
        return owned, {path: project.source_text(path) for path in readable}

    @classmethod
    def _import_law_cycle_message(
        cls,
        location: tuple[Path, p.Infra.RopeProject],
        snapshot_graph: tuple[Mapping[str, frozenset[str]], Mapping[Path, str]],
        owned: Collection[Path],
        *,
        before: Mapping[str, frozenset[str]],
        runtime_diagnostics: Mapping[str, t.StrTuple],
    ) -> str | None:
        """Describe refused cycles using the verified candidate's native graph.

        Every cycle among the planned modules is refused. A cycle that needs an
        unplanned module is refused only when the plan closes it: one that
        ``before`` already holds never stops the modules around it.

        Returns:
            The cycle diagnostic, or None when no cycle is refused.

        """
        root, project = location
        graph, modules = snapshot_graph
        planned = frozenset(module for path, module in modules.items() if path in owned)
        existing = cls.project_import_cycles(before)
        cycles = {
            **cls.project_import_cycles({
                module: graph[module] & planned for module in planned
            }),
            **{
                module: members
                for module, members in cls.project_import_cycles(graph).items()
                if not members <= existing.get(module, frozenset())
            },
        }
        if not cycles:
            return None
        statements = cls.import_cycle_statements(project, cycles, modules)
        reads = tuple(
            (module, runtime_diagnostics.get(module, ())) for module in sorted(cycles)
        )
        edges = tuple(
            (module, tuple(sorted(graph[module] & cycles[module])))
            for module in sorted(cycles)
        )
        return (
            f"canonical imports retain runtime dependency cycles in {root}: "
            f"{sorted({tuple(sorted(group)) for group in cycles.values()})}"
            f"; candidate_cycle_edges={edges}"
            f"; candidate_top_level_imports={statements}"
            f"; normalizer_runtime_reads={reads}"
        )

    @classmethod
    def _import_law_import_resources(
        cls, project: p.Infra.RopeProject, paths: Sequence[Path]
    ) -> tuple[p.Infra.RopeFile, ...]:
        """Elect only the given sources through their candidate native resources.

        Args:
            project: The native project providing the candidate resources.
            paths: The sequence of file paths to resolve into native resources.

        Returns:
            Native resources of the selected source cohort.

        Raises:
            ValueError: If a declared source is absent from its candidate view.

        """
        resources: list[p.Infra.RopeFile] = []
        for path in paths:
            resource = FlextInfraUtilitiesRopeCore.resolve_resource_from_path(
                project, path
            )
            if resource is None:
                message = f"import source is absent from its candidate view: {path}"
                raise ValueError(message)
            resources.append(resource)
        return tuple(resources)

    @classmethod
    def _import_law_plan_import_sources(
        cls,
        *,
        location: tuple[Path, Sequence[Path]],
        sources: Mapping[Path, str],
        snapshot: p.Infra.WorkspaceSnapshot,
        native: tuple[
            p.Infra.RopeProject,
            Mapping[str, frozenset[str]],
            p.Infra.RopeSourceMemberResolver,
        ],
        runtime_diagnostics: MutableMapping[str, t.StrTuple] | None = None,
    ) -> p.Result[tuple[p.Infra.CodegenFilePlan, ...]]:
        """Normalize one elected cohort through its shared source resolver.

        Args:
            location: A pair of the project root and the sequence of file paths to
              normalize.
            sources: A mapping from file paths to their source content.
            snapshot: The workspace snapshot capturing the current state of the files.
            native: A triple containing the source project, the import graph, and the
              member resolver.
            runtime_diagnostics: Optional evidence sink for rejected candidates.

        Returns:
            Import plans retaining their original authenticated file states.

        """
        project_root, files = location
        source_project, import_graph, member_resolver = native
        result_type = r[tuple[p.Infra.CodegenFilePlan, ...]]
        plans: list[p.Infra.CodegenFilePlan] = []
        cls._import_violations -= {
            entry for entry in cls._import_violations if entry[0] in files
        }
        cls._fatal_violations -= {
            entry for entry in cls._fatal_violations if entry[0] in files
        }
        view = cls._import_law_view(
            (project_root, sources, source_project), import_graph
        )
        for path in files:
            source = sources[path]
            if source.startswith(c.Infra.AUTOGEN_MARKER):
                continue
            normalized = cls._import_law_normalize_source(
                location=(project_root, path),
                source=source,
                view=view,
                member_resolver=member_resolver,
                runtime_diagnostics=runtime_diagnostics,
            )
            if normalized.failure:
                return result_type.from_failure(normalized)
            if normalized.value == source:
                continue
            normalized_source = normalized.value
            before = (
                r[p.Cli.AtomicFileState].ok(snapshot.sources[path].state)
                if path in snapshot.sources
                else FlextInfraUtilitiesCodegenFilePlan.codegen_target_snapshot(path)
            )
            if before.failure:
                return result_type.from_failure(before)
            plans.append(
                m.Infra.CodegenFilePlan(
                    project=project_root,
                    path=path,
                    before=before.value,
                    desired_content=normalized_source.encode(c.DEFAULT_ENCODING),
                    desired_mode=before.value.mode
                    if before.value.content is not None
                    else config.Infra.codegen.modes.file_default,
                    owner="import-normalization",
                )
            )
        cls._import_law_annotation_summary()
        cls._publication_scan_summary()
        # The repairs publish first; the verdict answers for the rest.
        verdict = r[bool].ok(value=True) if plans else cls.import_violation_verdict()
        return verdict.map(lambda _: tuple(plans))

    @classmethod
    def import_violation_verdict(cls, *files: Path) -> p.Result[bool]:
        """Refuse, or only warn, what no plan could repair.

        A taken name and a generated source that differs from the law always
        fail; a name no package publishes follows the rule row's severity.

        Args:
            files: The files to answer for; every recorded file when empty.

        Returns:
            Success, or every location when one always fails or the row's
            severity is ``error``.

        """
        drained = {
            violation
            for violation in cls._import_violations | cls._fatal_violations
            if not files or violation[0] in files
        }
        fatal = drained & cls._fatal_violations
        cls._import_violations -= drained
        cls._fatal_violations -= drained
        violations = sorted(text for _, text in drained)
        warns = any(
            owner.callback == c.Infra.ModCallback.IMPORT_NORMALIZATION
            and owner.refusal_severity == "warning"
            for owner in config.Infra.refactor_csv_campaigns.owners
        )
        if fatal or (violations and not warns):
            return r[bool].fail(
                "forbidden imports have no lazy package route:\n"
                + "\n".join(violations)
            )
        for location in violations:
            u.Cli.warning(location)
        return r[bool].ok(value=True)

    @classmethod
    def normalize_import_source(
        cls,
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
        with ExitStack() as stack:
            origin = stack.enter_context(
                FlextInfraUtilitiesRopeCore.open_import_project(project_root)
            )
            candidate = dict(sources or {})
            candidate[file_path] = source
            project = FlextInfraUtilitiesRopeRuntime.snapshot_project(origin, candidate)
            stack.callback(project.close)
            observed_graph, modules = cls.requested_import_graph(project)
            working_sources = {path: project.source_text(path) for path in modules}
            members = FlextInfraUtilitiesRopeSourceBasesRuntime.source_member_resolver(
                project,
                sources={
                    module: (path, working_sources[path])
                    for path, module in modules.items()
                },
            )
            normalized = cls._import_law_normalize_source(
                location=(project_root, file_path),
                source=source,
                view=cls._import_law_view(
                    (project_root, working_sources, project),
                    observed_graph if import_graph is None else import_graph,
                ),
                member_resolver=members,
            )
            cls._import_law_annotation_summary()
            cls._publication_scan_summary()
            verdict = cls.import_violation_verdict(file_path)
            if normalized.failure:
                return normalized
            # A repair comes back first; the verdict answers for the rest.
            if verdict.failure and normalized.value == source:
                return r[str].from_failure(verdict)
            graph = observed_graph
            if normalized.value != source:
                stack.enter_context(
                    FlextInfraUtilitiesWorkspaceSnapshot.workspace_planned_source_view(
                        project, {file_path: normalized.value}
                    )
                )
                graph, _ = cls.requested_import_graph(project)
            # One module's rewrite changes only its own edges, so every cycle
            # it can cause contains it; the others belong to the whole check.
            if group := cls.import_cycle_members(modules.get(file_path, ""), graph):
                return r[str].fail(
                    f"canonical imports retain runtime dependency cycles in "
                    f"{project_root}: {sorted(group)}",
                )
            return r[str].ok(value=normalized.value)

    @classmethod
    def _import_law_view(
        cls,
        native: tuple[Path, Mapping[Path, str], p.Infra.RopeProject],
        graph: Mapping[str, frozenset[str]],
    ) -> p.Infra.ImportLawView:
        """Bind route resolution and cross-module reads to one source view.

        Returns:
            Shared inputs for the elected modules and all their rewrites.

        """
        root, sources, project = native
        first_party = frozenset(
            FlextInfraUtilitiesDiscovery.first_party_namespaces(
                path=root, source_project=project
            )
        )
        return m.Infra.ImportLawView(
            graph=graph,
            sources=sources,
            project=project,
            binding_reads=cls._import_law_binding_reads(*native),
            first_party=first_party,
            route=cache(partial(cls._import_law_published_route, native)),
        )

    @classmethod
    def _import_law_normalize_source(
        cls,
        *,
        location: tuple[Path, Path],
        source: str,
        view: p.Infra.ImportLawView,
        member_resolver: p.Infra.RopeSourceMemberResolver | None = None,
        runtime_diagnostics: MutableMapping[str, t.StrTuple] | None = None,
    ) -> p.Result[str]:
        """Normalize against the caller's existing native inventory when supplied.

        Returns:
            The canonical source, the unchanged source at the fixed point, or
            the first typed classification failure of the normalization pass.

        """
        prepared = cls._import_law_initial_pass_state(
            location, source, view, member_resolver=member_resolver
        )
        if prepared.failure:
            return r[str].from_failure(prepared)
        state, current = prepared.value
        if state is None:
            return r[str].ok(value=source)
        history = [current]
        for _ in range(c.Infra.IMPORT_NORMALIZATION_MAX_PASSES):
            updated = cls._import_law_one_pass(
                state,
                current,
                sources=view.sources,
                rope_project=view.project,
                member_resolver=member_resolver,
            )
            if updated.success and updated.value == current != history[0]:
                updated = cls._clean_typing_scaffold(
                    view.project,
                    state.scope.file_path,
                    current,
                )
            if updated.failure:
                return updated
            if updated.value == current:
                break
            current = updated.value
            history.append(current)
            state = cls._import_law_refreshed_tree(
                state,
                current,
                member_resolver=member_resolver,
            )
        else:
            drift = "".join(
                line
                for before, after in itertools.pairwise(history[-3:])
                for line in difflib.unified_diff(
                    before.splitlines(keepends=True),
                    after.splitlines(keepends=True),
                    n=1,
                )
            )
            return r[str].fail(
                f"{state.scope.file_path}: import normalization has no "
                f"validated fixed point; its last two passes changed:\n{drift}",
            )
        if runtime_diagnostics is not None:
            runtime_diagnostics[state.scope.module] = (
                cls._import_law_runtime_diagnostics(state)
            )
        if set(location[1].relative_to(location[0]).parts).intersection(
            config.Infra.codegen.generated_sources
        ):
            cls._fatal_violations |= cls._generated_source_violations(
                location[1], source, current
            )
            return r[str].ok(value=source)
        return r[str].ok(value=current)

    @staticmethod
    def _generated_source_violations(
        path: Path, source: str, canonical: str
    ) -> frozenset[tuple[Path, str]]:
        """Locate what only the compiler of a generated source may repair.

        Returns:
            One violation per region where the source differs from the law.

        """
        before = source.splitlines()
        regions = difflib.SequenceMatcher(
            a=before, b=canonical.splitlines(), autojunk=False
        ).get_opcodes()
        return frozenset(
            (
                path,
                (
                    f"{path}:{start + 1}: generated source; repair its generator: "
                    f"{' '.join(before[start:end]).strip()}"
                ),
            )
            for tag, start, end, _, _ in regions
            if tag != "equal"
        )

    @classmethod
    def _import_law_initial_pass_state(
        cls,
        location: tuple[Path, Path],
        source: str,
        view: p.Infra.ImportLawView,
        *,
        member_resolver: p.Infra.RopeSourceMemberResolver | None,
    ) -> p.Result[tuple[p.Infra.ImportLawPass | None, str]]:
        """Elect the namespace, authenticate the candidate and build one pass.

        Returns:
            The initial pass state with its cleaned current text, an empty
            state for an out-of-scope source, or the typed failure of an
            unauthenticated or unroutable candidate.

        """
        project_root, file_path = location
        project = view.project
        located = (
            None
            if file_path.name == c.Infra.INIT_PY
            else cls.import_namespace(
                project_root, file_path, sources=view.sources, source_project=project
            )
        )
        if located is None:
            return r[tuple[p.Infra.ImportLawPass | None, str]].ok(
                value=(None, source),
            )
        namespace_dir, module = located
        namespace = FlextInfraUtilitiesProjectDiscovery.package_name_for_dir(
            namespace_dir, project_root=project_root, source_project=project
        )
        root_exports = cls.import_lazy_exports(
            project_root, namespace, sources=view.sources, source_project=project
        )
        if root_exports is None:
            return r[tuple[p.Infra.ImportLawPass | None, str]].fail(
                f"{namespace_dir} is a namespace without an owned package init",
            )
        # The lazy import itself loads before any package export exists.
        bootstrap = cls.import_bootstrap_dependency(namespace, module, view.graph)
        candidate = cls._import_law_candidate_module(
            project,
            file_path,
            source,
            (namespace, root_exports),
            route=None
            if bootstrap
            else partial(view.route, namespace.partition(".")[0]),
        )
        if candidate.failure:
            return r[tuple[p.Infra.ImportLawPass | None, str]].from_failure(candidate)
        tree = cls._import_law_pass_module(
            project, file_path, candidate.value
        ).get_ast()
        parents = FlextInfraUtilitiesRopeAnalysis.ast_parent_map(tree)
        deferred = cls._import_law_deferred_class_lines(
            tree, parents, module, member_resolver
        )
        return r[tuple[p.Infra.ImportLawPass | None, str]].ok(
            value=(
                m.Infra.ImportLawPass(
                    scope=m.Infra.ImportLawScope(
                        project_root=project_root.resolve(),
                        file_path=file_path,
                        namespace_dir=namespace_dir,
                        module=module,
                        layer=cls.module_import_layer(module, namespace=namespace),
                        own_exports=cls._import_law_declared_exports(tree),
                        facade_dependencies=cls.import_facade_dependencies(
                            module,
                            root_exports,
                            view.graph,
                        ),
                        cycle=cls.import_cycle_members(module, view.graph),
                        family_letter=cls.family_letter(namespace_dir, file_path),
                        bootstrap_dependency=bootstrap,
                        generated=source.startswith(c.Infra.AUTOGEN_MARKER),
                    ),
                    tree=tree,
                    imports=cls._import_law_iter_imports(tree),
                    first_party=view.first_party | {namespace.partition(".")[0]},
                    view=view,
                    parents=parents,
                    bindings=cls._module_bindings(tree),
                    root_exports=root_exports,
                    deferred_class_lines=deferred,
                    runtime_reads=cls._import_law_runtime_read_index(
                        tree, parents, deferred
                    ),
                ),
                candidate.value,
            )
        )

    @staticmethod
    def _import_law_pass_module(
        project: p.Infra.RopeProject, path: Path, source: str
    ) -> p.Infra.RopeSourceModule:
        """Reuse the captured module until a rewrite changes its source.

        Returns:
            The native module for this exact version of the file.

        """
        resource = FlextInfraUtilitiesRopeRuntime.file_resource_at(project, path)
        native = FlextInfraUtilitiesRopeCore.resolve_pymodule(project, resource)
        if source == native.source_code:
            return native
        return FlextInfraUtilitiesRopeRuntime.build_string_module(
            project, source, resource=resource
        )

    @classmethod
    def _import_law_refreshed_tree(
        cls,
        state: p.Infra.ImportLawPass,
        current: str,
        *,
        member_resolver: p.Infra.RopeSourceMemberResolver | None,
    ) -> p.Infra.ImportLawPass:
        """Re-parse the evolved candidate so the next pass owns its live lines.

        The pass state's tree, parent map and bindings describe the source
        this normalization started from; every accepted rewrite invalidates
        the line numbers the next pass plans against. The loop therefore
        refreshes exactly the tree-derived fields between passes, keeping
        namespace-level facts (scope identity, root exports) as elected.

        Returns:
            The pass state bound to the refreshed module.

        """
        tree = cls._import_law_pass_module(
            state.view.project,
            state.scope.file_path,
            current,
        ).get_ast()
        parents = FlextInfraUtilitiesRopeAnalysis.ast_parent_map(tree)
        deferred = cls._import_law_deferred_class_lines(
            tree, parents, state.scope.module, member_resolver
        )
        return state.model_copy(
            update={
                "tree": tree,
                "imports": cls._import_law_iter_imports(tree),
                "parents": parents,
                "bindings": cls._module_bindings(tree),
                "scope": state.scope.model_copy(
                    update={"own_exports": cls._import_law_declared_exports(tree)},
                ),
                "deferred_class_lines": deferred,
                "runtime_reads": cls._import_law_runtime_read_index(
                    tree, parents, deferred
                ),
            },
        )

    @classmethod
    def _import_law_candidate_module(
        cls,
        project: p.Infra.RopeProject,
        file_path: Path,
        source: str,
        publication: tuple[str, Mapping[str, str]],
        *,
        route: Callable[
            [str, str, frozenset[t.StrTuple] | None], tuple[str, str] | None
        ]
        | None,
    ) -> p.Result[str]:
        """Authenticate the candidate against its native module and clean it.

        Returns:
            The candidate text with every published name bound through its lazy
            package, its own-package imports unaliased and its TYPE_CHECKING
            scaffold stripped, or the typed authentication failure.

        """
        resource = FlextInfraUtilitiesRopeRuntime.file_resource_at(project, file_path)
        native = FlextInfraUtilitiesRopeCore.resolve_pymodule(project, resource)
        if native.source_code != source:
            return r[str].fail(
                f"Import normalization source differs from its candidate: {file_path}",
            )
        namespace, exports = publication
        current = source
        if route is not None:
            if file_path.parent.name == "_utilities":
                deferred = cls._operation_imports(native, namespace, exports)
                if deferred.failure:
                    return deferred
                current = deferred.value
            # A routed module object leaves no alias behind, so the reads bind
            # first: its original name may be taken in this very module.
            current, violations = (
                FlextInfraUtilitiesRopeModulePatch.bind_published_names(
                    native, current, route=route
                )
            )
            for line, reason, taken in violations:
                recorded = cls._fatal_violations if taken else cls._import_violations
                recorded.add((file_path, f"{file_path}:{line}: {reason}"))
        unaliased = FlextInfraUtilitiesRopeModulePatch.unalias_own_package_imports(
            native, package=namespace, source=current
        )
        if unaliased.failure:
            return unaliased
        return cls._clean_typing_scaffold(project, file_path, unaliased.value)

    @classmethod
    def _operation_imports(
        cls,
        module: p.Infra.RopeSourceModule,
        namespace: str,
        exports: Mapping[str, str],
    ) -> p.Result[str]:
        """Return package reads for lazy providers imported by a previous pass."""
        index = module.get_source_binding_index()
        edits: list[p.Infra.SourceRewrite] = []
        for layout, direct, guarded in index.import_contexts():
            if layout.module_name != namespace or not direct or guarded or layout.level:
                continue
            kept: list[str] = []
            for name, alias, span in layout.aliases:
                provider = exports.get(name)
                if (
                    not provider
                    or name in c.Infra.ALIAS_NAMES
                    or not cls.import_law_reaches(
                        module.pycore.project, provider, c.Infra.OPERATION_IMPORTS
                    )
                ):
                    kept.append(module.source_code[slice(*span)])
                    continue
                bound = alias or name
                refs = index.name_references(bound)
                if (
                    not refs
                    or index.quoted_annotation_references(bound)
                    or len(index.import_bindings().get(bound, ())) != 1
                    or any(
                        ref.context.access != "read"
                        or ref.context.structural_scope.get_kind()
                        != c.Infra.RopeScopeKind.FUNCTION
                        or ref.context.environment.lookup(namespace) is not None
                        for ref in refs
                    )
                ):
                    return r[str].fail(
                        f"{module.get_name()}: cannot defer {bound} from {provider} at "
                        f"module load"
                    )
                edits.extend(
                    m.Infra.SourceRewrite(
                        start=ref.start, end=ref.end, text=f"{namespace}.{name}"
                    )
                    for ref in refs
                )
            if len(kept) != len(layout.aliases):
                text = f"import {namespace}"
                if kept:
                    text += f"\nfrom {namespace} import {', '.join(kept)}"
                edits.append(
                    m.Infra.SourceRewrite(
                        start=layout.region[0], end=layout.region[1], text=text
                    )
                )
        return r[str].ok(
            FlextInfraUtilitiesRopeRuntime.changed_source(module.source_code, edits)
            if edits
            else module.source_code
        )

    @classmethod
    def _import_law_published_route(
        cls,
        native: tuple[Path, Mapping[Path, str], p.Infra.RopeProject],
        reader: str,
        owner: str,
        name: str,
        reads: frozenset[t.StrTuple] | None = frozenset(),
    ) -> tuple[str, str] | None:
        """Elect the lazy package and name that publish ``owner.name``.

        A name of ``reader``, the root package of the reading module, enters
        through the package that publishes it. Another package is entered through
        its root, also when the same project owns both: by the same name, or by
        the root facade whose MRO composes the class. Only the project that
        owns the package may read a name its root does not serve, through the
        nearest public package that publishes it (ADR-028 Decision 10 item 1).

        A facade stands for the class only where it answers every read as the
        class does. ``reads`` holds the member path of each read, empty for the
        class itself. An empty ``reads`` lets the MRO alone decide. ``None`` asks
        for the name the class itself declares, where the reading module already
        binds the letter that ``owner`` publishes to another object.

        Returns:
            The package and the published name, an empty name when the reader
            has no route to it, or ``None`` when ``owner`` belongs to
            no lazy package or does not publish the declared name.

        """
        if reads is None:
            return cls._import_law_declared_name(native, owner, name)
        project_root, sources, project = native
        exports = partial(
            cls.import_lazy_exports,
            project_root,
            sources=sources,
            source_project=project,
        )
        root = owner.partition(".")[0]
        if root == reader:
            surface = exports(owner)
            if surface is not None:
                published, package = name in surface, owner
            else:
                package = owner.rpartition(".")[0]
                surface = (exports(package) if package else None) or {}
                published = surface.get(name) == owner
            if (
                reads
                and published
                and package == owner
                and cls.import_law_reaches(
                    project, surface[name], c.Infra.OPERATION_IMPORTS
                )
            ):
                # A from-import here would resolve a lazy export at module load.
                published = False
            return (package, name) if published else None
        surface = exports(root)
        if not surface or owner == root:
            return (root, name) if surface and name in surface else None

        def resolve(module: str, attribute: str) -> p.Infra.RopePyName | None:
            return cls.resolve_declared_binding(
                project, (module, attribute), project_root, sources
            )

        if project.find_module(owner) is None:
            home = cls._published_module_home(resolve(*owner.rsplit(".", 1)))
            return (
                cls._import_law_published_route(native, reader, home, name, reads)
                if home
                else None
            ) or (root, "")
        wanted = resolve(owner, name)
        runtime = FlextInfraUtilitiesRopeRuntime
        if wanted is None or runtime.semantic_module(wanted.get_object()):
            return None
        served = name in surface and runtime.same_name(wanted, resolve(root, name))
        composers = {
            export: facade
            for export in (() if served else surface)
            if (binding := resolve(root, export)) is not None
            and isinstance(facade := binding.get_object(), p.Infra.RopeSourceClass)
            and wanted.get_object() in facade.get_mro()
            and all(
                cls._facade_keeps_member(wanted.get_object(), facade, path)
                for path in reads
            )
        }
        composer = next(
            (
                export
                for export, facade in composers.items()
                if facade.get_name() == export
                and all(facade in other.get_mro() for other in composers.values())
            ),
            name if served else "",
        )
        # Only the project that owns the package may enter below its root.
        parts = (
            owner.split(".")
            if not composer
            and cls.import_package_dir(
                project_root, root, sources=sources, source_project=project
            )
            is not None
            else []
        )
        # Only the same object counts: a package may publish a namesake.
        nearest = (
            (package, name)
            for size in range(len(parts), 1, -1)
            if not any(part.startswith("_") for part in parts[:size])
            and name in (exports(package := ".".join(parts[:size])) or {})
            and runtime.same_name(wanted, resolve(package, name))
        )
        return next(nearest, (root, composer))

    @classmethod
    def _import_law_declared_name(
        cls,
        native: tuple[Path, Mapping[Path, str], p.Infra.RopeProject],
        package: str,
        name: str,
    ) -> tuple[str, str] | None:
        """Elect the name that the class behind a published letter declares.

        ADR-028 Decision 10 names a facade by the class its owner declares, so
        the same package serves the class where the letter is taken.

        Returns:
            The package and the declared class name, or ``None`` when the package
            does not publish that same class by its own name.

        """
        project_root, sources, project = native
        letter = cls.resolve_declared_binding(
            project, (package, name), project_root, sources
        )
        facade = None if letter is None else letter.get_object()
        if not isinstance(facade, p.Infra.RopeSourceClass):
            return None
        declared = facade.get_name()
        surface = cls.import_lazy_exports(
            project_root, package, sources=sources, source_project=project
        )
        if declared not in (surface or {}):
            return None
        served = cls.resolve_declared_binding(
            project, (package, declared), project_root, sources
        )
        same = served is not None and served.get_object() is facade
        return (package, declared) if same else None

    @classmethod
    def _facade_keeps_member(
        cls,
        composed: p.Infra.RopePyObject,
        facade: p.Infra.RopeSourceClass,
        path: t.StrTuple,
    ) -> bool:
        """Report whether ``facade`` answers one read as ``composed`` does.

        A subclass is another object, so a read of the class itself (a call, a
        base, an annotation, a value) never moves to it. A class method reaches
        the whole class, so it moves only when the facade overrides nothing. A
        nested class that the facade extends is followed along the path.

        Returns:
            Whether the read reaches the same declaration through the facade.

        """
        before, after = composed.get_attributes(), facade.get_attributes()
        source, target = (
            members.get(path[0]) if path else None for members in (before, after)
        )
        if source is None or target is None:
            return False
        same = FlextInfraUtilitiesRopeRuntime.same_name
        member, extended = source.get_object(), target.get_object()
        if same(source, target):
            return not (
                isinstance(member, p.Infra.RopeSourceFunction)
                and member.get_kind() == "classmethod"
            ) or all(
                before.get(name) is after.get(name)
                or (
                    (held := before.get(name)) is not None
                    and same(held, after.get(name))
                )
                for name in (*before, *c.Infra.CONSTRUCTOR_MEMBERS)
            )
        return (
            isinstance(member, p.Infra.RopeSourceClass)
            and isinstance(extended, p.Infra.RopeSourceClass)
            and member in extended.get_mro()
            and cls._facade_keeps_member(member, extended, path[1:])
        )

    @staticmethod
    def _published_module_home(bound: p.Infra.RopePyName | None) -> str:
        """Name the source module that a published module object stands for.

        A module may publish a module object it imports from another place. A
        compiled module has no source, so no route can follow it.

        Returns:
            The module's own name, or an empty name without a source module.

        """
        home = None if bound is None else bound.get_object()
        if (
            home is None
            or not FlextInfraUtilitiesRopeRuntime.semantic_module(home)
            or home.get_resource() is None
        ):
            return ""
        return home.get_name()

    @staticmethod
    def _clean_typing_scaffold(
        project: p.Infra.RopeProject, file_path: Path, source: str
    ) -> p.Result[str]:
        """Retire unused typing guards and bindings in the current candidate.

        Returns:
            The candidate text after native typing cleanup or its failure.

        """
        resource = FlextInfraUtilitiesRopeRuntime.file_resource_at(project, file_path)
        native = FlextInfraUtilitiesRopeCore.resolve_pymodule(project, resource)
        with FlextInfraUtilitiesRopeModulePatch.candidate_module(
            native, source
        ) as candidate:
            return FlextInfraUtilitiesRopeModulePatch.strip_type_checking_scaffold(
                candidate
            )

    @classmethod
    def _import_law_deferred_class_lines(
        cls,
        tree: ast.Module,
        parents: Mapping[int, ast.AST],
        module: str,
        member_resolver: p.Infra.RopeSourceMemberResolver | None,
    ) -> frozenset[int]:
        """Collect class lines whose native ancestry defers their annotations.

        Returns:
            Lines of positively proven deferred class declarations.

        """
        if member_resolver is None or not cls._import_law_defers_annotations(tree):
            return frozenset()
        lines: set[int] = set()
        for node in ast.walk(tree):
            if not isinstance(node, ast.ClassDef) or not any(
                isinstance(statement, ast.AnnAssign) for statement in node.body
            ):
                continue
            attributes = [node.name]
            parent = parents.get(id(node))
            while isinstance(parent, ast.ClassDef):
                attributes.append(parent.name)
                parent = parents.get(id(parent))
            qualified = m.Infra.SourceClassReference(
                target=module, attributes=tuple(reversed(attributes))
            )
            deferred = parent is tree and member_resolver.class_defers_annotations(
                qualified
            )
            classification = (
                module,
                ".".join(qualified.attributes),
                node.lineno,
            )
            cls._annotation_classified.add(classification)
            if deferred:
                cls._annotation_deferred.add(classification)
                u.Cli.info(
                    f"annotation classification deferred module={module} "
                    f"class={'.'.join(qualified.attributes)} line={node.lineno}"
                )
                lines.add(node.lineno)
        return frozenset(lines)

    @classmethod
    def _import_law_runtime_diagnostics(
        cls, state: p.Infra.ImportLawPass
    ) -> t.StrTuple:
        """Describe the existing classifier's reads without changing placement.

        Returns:
            Binding positions and their existing lexical classification context.

        """
        evidence: list[str] = []
        for node in state.imports:
            for alias in node.names:
                bound = alias.asname or alias.name.partition(".")[0]
                for read in state.runtime_reads.get(bound, ()):
                    context: list[str] = []
                    child: ast.AST = read
                    parent = state.parents.get(id(read))
                    while parent is not None:
                        if isinstance(parent, ast.ClassDef):
                            context.append(
                                f"class={parent.name}:{parent.lineno},"
                                "deferred="
                                f"{parent.lineno in state.deferred_class_lines}"
                            )
                        elif isinstance(parent, ast.AnnAssign):
                            context.append(
                                f"annotation={parent.lineno}"
                                if child is parent.annotation
                                else f"assignment-value={parent.lineno}"
                            )
                        elif isinstance(parent, c.Infra.AST_FUNCTION_TYPES):
                            context.append(f"function={parent.name}:{parent.lineno}")
                        child, parent = parent, state.parents.get(id(parent))
                    evidence.append(
                        f"{bound}@{read.lineno}:{read.col_offset + 1} "
                        f"parent={type(state.parents[id(read)]).__name__} "
                        f"context={tuple(context)}"
                    )
        return tuple(evidence)

    @classmethod
    def _import_law_unalias_candidate(
        cls,
        state: p.Infra.ImportLawPass,
        source: str,
        rope_project: p.Infra.RopeProject | None,
    ) -> p.Result[str]:
        """Canonicalize own-package import aliases on the current candidate.

        The alias rewrite runs on every pass, not only on the initial text: a
        pass that made an import absolute exposes it to the own-package
        unalias, and the fixed point must include that effect.

        Returns:
            The candidate with its own-package aliases resolved, the unchanged
            candidate, or the first typed refusal.

        """
        if rope_project is None:
            return r[str].ok(value=source)
        namespace = FlextInfraUtilitiesProjectDiscovery.package_name_for_dir(
            state.scope.namespace_dir,
            project_root=state.scope.project_root,
            source_project=rope_project,
        )
        resource = FlextInfraUtilitiesRopeRuntime.file_resource_at(
            rope_project, state.scope.file_path
        )
        native = FlextInfraUtilitiesRopeCore.resolve_pymodule(rope_project, resource)
        return FlextInfraUtilitiesRopeModulePatch.unalias_own_package_imports(
            native, package=namespace, source=source
        )

    @classmethod
    def _import_law_one_pass(
        cls,
        state: p.Infra.ImportLawPass,
        source: str,
        *,
        sources: Mapping[Path, str] | None = None,
        rope_project: p.Infra.RopeProject | None = None,
        member_resolver: p.Infra.RopeSourceMemberResolver | None = None,
    ) -> p.Result[str]:
        """Apply the first rewrite category that changes the module.

        Every category's edits are computed against the text they mutate, so
        categories never share a pass; the caller re-parses between passes.

        Returns:
            The rewritten source, the unchanged source at the pass's fixed
            point, or the first typed classification failure of the attempted
            categories. An overlapping-edit ``ValueError`` raised by the
            first rewrite propagates unchanged.

        """
        canonical = cls._import_law_unalias_candidate(state, source, rope_project)
        if canonical.failure or canonical.value != source:
            return canonical
        repaired = cls._import_law_own_family_candidate(
            state, source, member_resolver=member_resolver
        )
        if repaired.failure or repaired.value != source:
            return repaired
        boundary = cls._import_law_validate_import_boundary(state)
        if boundary.failure:
            return r[str].from_failure(boundary)
        return cls._import_law_first_rewrite(
            state,
            source,
            sources=sources,
            rope_project=rope_project,
            member_resolver=member_resolver,
        )

    @classmethod
    def _import_law_first_rewrite(
        cls,
        state: p.Infra.ImportLawPass,
        source: str,
        *,
        sources: Mapping[Path, str] | None,
        rope_project: p.Infra.RopeProject | None,
        member_resolver: p.Infra.RopeSourceMemberResolver | None,
    ) -> p.Result[str]:
        """Apply the first rewrite category that plans a change.

        Every category's edits are computed against the text they mutate, so
        categories never share a pass; the caller re-parses between passes.

        Returns:
            The rewritten source, the unchanged source at the pass's fixed
            point, or the first typed classification failure of the attempted
            categories.

        Raises:
            ValueError: If one category plans overlapping edits.

        """
        lines = source.splitlines()
        index = cls._import_law_pass_module(
            cls._import_law_native_project((rope_project, member_resolver)),
            state.scope.file_path,
            source,
        ).get_source_binding_index()
        builders: tuple[
            Callable[[], p.Result[tuple[tuple[int, int, Sequence[str]], ...]]], ...
        ] = (
            lambda: r[tuple[tuple[int, int, Sequence[str]], ...]].ok(
                value=tuple(cls._import_law_relative_import_edits(state, lines)),
            ),
            lambda: r[tuple[tuple[int, int, Sequence[str]], ...]].ok(
                value=index.import_guard_edits(c.Infra.IMPORT_LAW_GUARD_ERRORS),
            ),
            lambda: r[tuple[tuple[int, int, Sequence[str]], ...]].ok(
                value=tuple(cls._import_law_root_alias_binding_edits(state, lines)),
            ),
            lambda: cls._import_law_placement_edits(state, lines, index).map(tuple),
            lambda: r[tuple[tuple[int, int, Sequence[str]], ...]].ok(
                value=tuple(
                    cls._import_law_route_edits(
                        state,
                        lines,
                        sources=sources,
                        rope_project=rope_project,
                        member_resolver=member_resolver,
                    ),
                ),
            ),
            lambda: r[tuple[tuple[int, int, Sequence[str]], ...]].ok(
                value=tuple(cls._import_law_layer_order_edits(state, lines)),
            ),
        )
        for build in builders:
            edits = build()
            if edits.failure:
                return r[str].from_failure(edits)
            planned = edits.value
            if not planned:
                continue
            applied = cls._import_law_apply_edits(source, planned)
            if applied is None:
                msg = f"{state.scope.file_path}: overlapping import-law edits {planned}"
                raise ValueError(msg)
            if applied != source:
                transition = cls._import_law_validate_transition(
                    state, applied, planned
                )
                if transition.failure:
                    return r[str].from_failure(transition)
                return r[str].ok(value=applied)
        return r[str].ok(value=source)

    @staticmethod
    def _import_law_validate_transition(
        state: p.Infra.ImportLawPass,
        candidate: str,
        edits: Sequence[tuple[int, int, Sequence[str]]],
    ) -> p.Result[bool]:
        """Preserve the first syntax failure with its exact line-edit transition.

        Returns:
            Whether the candidate parses, or its typed syntax failure.

        """
        try:
            FlextInfraRopeNativeProject.validate_python_candidate(
                state.scope.file_path, candidate
            )
        except SyntaxError as exc:
            line = exc.lineno or 1
            context = candidate.splitlines()[max(0, line - 4) : line + 1]
            return r[bool].fail(
                f"{state.scope.file_path}: rewrite produced an invalid candidate "
                f"at line {line}: {exc.msg}; edits={edits}; "
                f"candidate_lines={context}",
            )
        return r[bool].ok(value=True)

    @classmethod
    def _import_law_own_family_candidate(
        cls,
        state: p.Infra.ImportLawPass,
        source: str,
        *,
        member_resolver: p.Infra.RopeSourceMemberResolver | None,
    ) -> p.Result[str]:
        """Elect only native identity-preserving own-family member replacements.

        Returns:
            A corrective candidate for the next validated pass, the unchanged
            source when nothing is elected, or the typed failure of an
            unroutable elected reference.

        """
        scope = state.scope
        if scope.family_letter is None:
            return r[str].ok(value=source)
        elected = cls._import_law_own_family_imports(state)
        if not elected:
            return r[str].ok(value=source)
        if member_resolver is None:
            return r[str].fail(
                "Own-family repair requires native source identity; use make mod",
            )
        routes: dict[t.StrTuple, tuple[str, str, str]] = {}
        upstream: dict[str, str] = {}
        for bound, (module, name) in elected.items():
            providers = cls._import_law_own_family_binding_providers(
                state,
                (bound, module, name),
                routes,
                member_resolver=member_resolver,
            )
            if providers.failure:
                return r[str].from_failure(providers)
            if providers.value:
                upstream[bound] = next(iter(providers.value))
        cls._import_law_own_family_annotations(state.tree, scope.file_path)
        with FlextInfraUtilitiesWorkspaceSnapshot.workspace_candidate_project(
            Path(state.view.project.root.real_path),
            planned_sources={scope.file_path: source},
            source_project=state.view.project,
        ) as project:
            return r[str].ok(
                value=FlextInfraUtilitiesSemanticCutoverOwnMro.rewrite_own_family_members(
                    (project, scope.file_path, source),
                    routes,
                    {bound: route[0] for bound, route in elected.items()},
                    local_module=scope.module,
                    upstream=upstream,
                ),
            )

    @classmethod
    def _import_law_own_family_binding_providers(
        cls,
        state: p.Infra.ImportLawPass,
        binding: tuple[str, str, str],
        routes: MutableMapping[t.StrTuple, tuple[str, str, str]],
        *,
        member_resolver: p.Infra.RopeSourceMemberResolver,
    ) -> p.Result[frozenset[str]]:
        """Route every consumed facade path of one elected own-family binding.

        Declaring routes are recorded in ``routes``; paths declared upstream
        contribute the upstream package that publishes the letter.

        Returns:
            The upstream provider the binding still needs, empty when an
            existing import serves it, or the typed failure of an unroutable
            or ambiguous reference.

        """
        scope = state.scope
        bound, module, name = binding
        paths = cls._import_law_consumed_facade_paths(state, bound)
        if not paths:
            return r[frozenset[str]].fail(
                "Own-family facade-value reads have no declaring route: "
                f"path={scope.file_path} binding={bound} "
                f"provider={module}.{name} "
                f"published_by={state.root_exports.get(name)}",
            )
        providers: set[str] = set()
        members: dict[str, p.Infra.RopePyName] = {}
        for path in paths:
            qualified = f"{module}.{name}.{'.'.join(path)}"
            route = cls._import_law_own_family_route(
                state,
                qualified,
                path[-1],
                member_resolver=member_resolver,
            )
            if route is None:
                # Declared upstream: the route keeps the letter, bound to
                # the upstream package that publishes it (ADR-028 D10).
                member = member_resolver(qualified)
                members[".".join((name, *path))] = member
                providers.add(
                    cls._import_law_upstream_letter_provider(state, member, name)
                )
                continue
            if any(
                owner == route[1] and provider != route[0]
                for provider, owner, _ in routes.values()
            ):
                return r[frozenset[str]].fail(
                    "Own-family exports have competing declaring owners: "
                    f"path={scope.file_path} owner={route[1]}",
                )
            routes[bound, *path] = route
        elect = partial(
            cls._import_law_most_derived_provider,
            state,
            letter=name,
            members=members,
            member_resolver=member_resolver,
        )
        if len(providers) > 1 and (derived := elect(providers)) is not None:
            providers = {derived}
        if len(providers) > 1:
            return r[frozenset[str]].fail(
                "Own-family upstream routes need more than one provider: "
                f"path={scope.file_path} binding={bound} "
                f"providers={sorted(providers)}",
            )
        return r[frozenset[str]].ok(
            value=frozenset(
                provider
                for provider in providers
                if not cls._import_law_bound_from_upstream(
                    state, (bound, name), provider, elect=elect
                )
            )
        )

    @classmethod
    def _import_law_own_family_imports(
        cls, state: p.Infra.ImportLawPass
    ) -> Mapping[str, tuple[str, str]]:
        """Elect root imports that the existing own-family boundary rejects.

        Returns:
            Native lookup module and original imported name per lexical binding.

        Raises:
            ValueError: More than one elected import binds the same name.

        """
        scope = state.scope
        if scope.family_letter is None:
            return {}
        family = FlextInfraUtilitiesCodegenNamespace.facade_families()[
            scope.family_letter
        ]
        definitions = cls._import_law_local_definitions(state.tree)
        imports: dict[str, tuple[str, str]] = {}
        for node in state.imports:
            if (
                not isinstance(node, ast.ImportFrom)
                or node.level
                or node.module is None
                or node.module != scope.namespace
            ):
                continue
            for alias in node.names:
                provider = state.root_exports.get(alias.name, "")
                if provider not in {
                    f"{scope.namespace}.{family.module}",
                    f"{scope.namespace}.{scope.family_letter}",
                }:
                    continue
                bound = alias.asname or alias.name
                if provider == scope.module and bound in definitions:
                    continue
                if bound in imports:
                    message = "Own-family repair has competing imports; use make mod"
                    raise ValueError(message)
                imports[bound] = node.module, alias.name
        return imports

    @classmethod
    def _import_law_own_family_route(
        cls,
        state: p.Infra.ImportLawPass,
        qualified: str,
        member: str,
        *,
        member_resolver: p.Infra.RopeSourceMemberResolver,
    ) -> tuple[str, str, str] | None:
        """Prove a member and its declaring owner share native identities.

        A member declared in the module itself is spelled through its local
        class; one declared in another module of the own package through that
        module's family package; one declared upstream keeps the letter route.

        Returns:
            Import target (the module itself for a local owner), declaring
            owner and relative member path; ``None`` for an upstream member.

        Raises:
            ValueError: The native member or exported owner changes identity.

        """
        project = state.view.project
        before = member_resolver(qualified)
        holder, owners = cls._import_law_own_family_owner(before)
        declaring = holder.get_name()
        namespace = state.scope.namespace
        if declaring != namespace and not declaring.startswith(f"{namespace}."):
            return None
        suffix = ".".join((*owners[1:], member))
        if declaring == state.scope.module:
            after = member_resolver(f"{declaring}.{owners[0]}.{suffix}")
            if not FlextInfraUtilitiesRopeRuntime.same_name(before, after):
                message = "Own-family local spelling changes native identity"
                raise ValueError(message)
            return declaring, owners[0], suffix
        module = declaring.rpartition(".")[0]
        cls._import_law_own_family_publication(state, project, module, owners[0])
        exported = member_resolver(
            m.Infra.SourceClassReference(target=module, attributes=(owners[0],))
        )
        declared = holder.get_scope().get_defined_names().get(owners[0])
        after = member_resolver(f"{module}.{owners[0]}.{suffix}")
        if (
            declared is None
            or not FlextInfraUtilitiesRopeRuntime.same_name(exported, declared)
            or not FlextInfraUtilitiesRopeRuntime.same_name(before, after)
        ):
            message = (
                "Own-family replacement changes native identity: "
                f"path={state.scope.file_path} original={qualified} "
                f"replacement={module}.{owners[0]}.{suffix} "
                f"declared_owner={declared is not None}"
            )
            raise ValueError(message)
        return module, owners[0], suffix

    @classmethod
    def _import_law_most_derived_provider(
        cls,
        state: p.Infra.ImportLawPass,
        providers: set[str],
        *,
        letter: str,
        members: Mapping[str, p.Infra.RopePyName],
        member_resolver: p.Infra.RopeSourceMemberResolver,
    ) -> str | None:
        """Elect the provider whose letter already composes every other's.

        ``u.Cli.*`` is declared in flext-cli and ``u.Infra.*`` in flext-infra,
        yet flext-infra's ``u`` extends flext-cli's: one import of the most
        derived letter serves every consumed path. A letter that redefines a
        consumed member would change what the module reads: it is not elected.

        Returns:
            The provider whose letter MRO holds every other provider's letter
            and publishes each consumed member unchanged, or ``None`` when no
            single provider does.

        """
        project = state.view.project
        letters: dict[str, p.Infra.RopePyObject] = {}
        for provider in providers:
            binding = cls.resolve_declared_binding(
                project,
                (provider, letter),
                state.scope.project_root,
                state.view.sources,
            )
            if binding is None:
                return None
            letters[provider] = binding.get_object()
        for provider, published in letters.items():
            if not isinstance(published, p.Infra.RopeSourceClass):
                continue
            mro = published.get_mro()
            if all(other in mro for other in letters.values()) and all(
                FlextInfraUtilitiesRopeRuntime.same_name(
                    member, member_resolver(f"{provider}.{path}")
                )
                for path, member in members.items()
            ):
                return provider
        return None

    @classmethod
    def _import_law_upstream_letter_provider(
        cls,
        state: p.Infra.ImportLawPass,
        binding: p.Infra.RopePyName,
        letter: str,
    ) -> str:
        """Elect the upstream package that publishes the letter for a member.

        The provider is the deepest enclosing package of the member's declaring
        module whose native publication binds the letter.

        Returns:
            The upstream package name.

        Raises:
            ValueError: No enclosing package publishes the letter.

        """
        project = state.view.project
        holder, _owners = cls._import_law_own_family_owner(binding)
        parts = holder.get_name().split(".")
        for size in range(len(parts) - 1, 0, -1):
            package = ".".join(parts[:size])
            if cls.resolve_declared_binding(
                project,
                (package, letter),
                state.scope.project_root,
                state.view.sources,
            ):
                return package
        message = (
            f"No upstream package publishes letter {letter} for "
            f"{holder.get_name()}: {state.scope.file_path}"
        )
        raise ValueError(message)

    @classmethod
    def _import_law_bound_from_upstream(
        cls,
        state: p.Infra.ImportLawPass,
        binding: tuple[str, str],
        provider: str,
        *,
        elect: Callable[[set[str]], str | None],
    ) -> bool:
        """Return whether an import already binds the name to what serves it.

        Three imports do: the provider itself; an ancestor package that
        lazy-exports the name, whose demotion would oscillate against the
        routing that hoists published names; and another upstream whose letter
        ``elect`` proves to serve the same members, a used letter that stays
        (ADR-028 Decision 10).

        Returns:
            Whether one existing absolute import serves ``bound``.

        """
        bound, letter = binding
        return any(
            isinstance(node, ast.ImportFrom)
            and not node.level
            and node.module is not None
            and any((alias.asname or alias.name) == bound for alias in node.names)
            and (
                provider == node.module
                or provider.startswith(f"{node.module}.")
                or (
                    node.module != state.scope.namespace
                    and any(
                        alias.name == letter and (alias.asname or alias.name) == bound
                        for alias in node.names
                    )
                    and elect({node.module, provider}) == node.module
                )
            )
            for node in state.imports
        )

    @staticmethod
    def _import_law_own_family_owner(
        binding: p.Infra.RopePyName,
    ) -> tuple[p.Infra.RopeParsedModule, t.StrTuple]:
        """Read enclosing native class scopes at the exact declaration location.

        Returns:
            Declaring native module and nonempty outer-to-inner class path.

        Raises:
            ValueError: The declaration is unresolved or not in a class.

        """
        holder, line = binding.get_definition_location()
        if holder is None or line is None:
            message = "Own-family member declaration is unresolved"
            raise ValueError(message)
        scope = holder.get_scope().get_inner_scope_for_line(line)
        if scope.get_start() == line:
            scope = scope.parent
        owners: list[str] = []
        while scope is not None and scope.get_kind() == "Class":
            owners.append(scope.pyobject.get_name())
            scope = scope.parent
        if not owners:
            message = "Own-family member has no declaring class"
            raise ValueError(message)
        return holder, tuple(reversed(owners))

    @staticmethod
    def _import_law_own_family_publication(
        state: p.Infra.ImportLawPass,
        project: p.Infra.RopeProject,
        module: str,
        owner: str,
    ) -> None:
        """Authenticate the nearest native package's lazy publication.

        Raises:
            TypeError: The native publisher is not a package resource.
            ValueError: No non-self lazy export publishes the declaring owner.

        """
        published = FlextInfraUtilitiesRopeRuntime.require_semantic_module(
            project.get_module(module)
        )
        resource = published.get_resource()
        if not isinstance(resource, p.Infra.RopeRoot):
            message = "Own-family owner has no native publishing package; use make mod"
            raise TypeError(message)
        init = resource.get_child(c.Infra.INIT_PY)
        path = Path(init.real_path).resolve()
        source = (
            state.view.sources[path]
            if path in state.view.sources
            else FlextInfraUtilitiesRopeRuntime.require_file_resource(init, path).read()
        )
        routes = FlextInfraUtilitiesRopeSourceBasesAliases.lazy_export_bindings(
            module, path, source, project=project, pymodule=published
        )
        if owner not in routes or module == state.scope.module:
            message = (
                "Own-family owner has no non-self lazy export; use make mod: "
                f"{state.scope.file_path} owner={owner} module={module}"
            )
            raise ValueError(message)

    @classmethod
    def _import_law_own_family_annotations(
        cls, tree: ast.Module, file_path: Path
    ) -> None:
        """Reject quoted annotations outside this bounded corrective category.

        Raises:
            ValueError: An annotation requires canonical structural rewriting.

        """
        for node in ast.walk(tree):
            annotation = (
                node.annotation
                if isinstance(node, (ast.AnnAssign, ast.arg))
                else node.returns
                if isinstance(node, c.Infra.AST_FUNCTION_TYPES)
                else node.value
                if isinstance(node, ast.TypeAlias)
                else None
            )
            if annotation is not None and any(
                isinstance(part, ast.Constant) and isinstance(part.value, str)
                for part in cls._type_expression_nodes(annotation)
            ):
                message = (
                    "Own-family quoted annotations require make mod: "
                    f"{file_path}:{annotation.lineno}"
                )
                raise ValueError(message)

    @staticmethod
    def _type_expression_nodes(annotation: ast.expr) -> Sequence[ast.AST]:
        """Return the nodes of an annotation that are type expressions.

        Call arguments (``Field(description="...")``) and ``Literal[...]``
        members are values, never quoted forward references.

        Returns:
            The annotation's type-expression nodes.

        """
        nodes: list[ast.AST] = []
        pending: list[ast.AST] = [annotation]
        while pending:
            node = pending.pop()
            nodes.append(node)
            if isinstance(node, ast.Call):
                continue
            if isinstance(node, ast.Subscript) and (
                (isinstance(node.value, ast.Name) and node.value.id == "Literal")
                or (
                    isinstance(node.value, ast.Attribute)
                    and node.value.attr == "Literal"
                )
            ):
                continue
            pending.extend(ast.iter_child_nodes(node))
        return nodes

    @classmethod
    def _import_law_outside_boundary(
        cls,
        state: p.Infra.ImportLawPass,
        node: ast.Import | ast.ImportFrom,
        *,
        runtime_only: bool,
    ) -> bool:
        """Return whether one import is outside the dependency boundary check.

        A relative import is validated by the next pass after its absolute
        rewrite; a type-checking import never executes, so it is outside a
        runtime-only layer-zero boundary.

        Returns:
            Whether the boundary validator skips the import.

        """
        if isinstance(node, ast.ImportFrom) and node.level:
            return True
        return runtime_only and cls._import_law_inside_type_checking(
            node, state.parents
        )

    @staticmethod
    def _import_law_layer_zero_direct_leaf(
        state: p.Infra.ImportLawPass,
        target: str,
    ) -> bool:
        """Allow a layer-zero module to import a leaf directly.

        A leaf is a module file. A descendant package re-enters its lazy
        initializer, so it is never a direct leaf import.

        Returns:
            Whether the target is a non-root module of the module's own
            namespace and the module keeps direct leaf imports.

        """
        scope = state.scope
        if not scope.bootstrap_dependency or target == scope.namespace:
            return False
        initializer = scope.namespace_dir.joinpath(
            *target.removeprefix(f"{scope.namespace}.").split("."), c.Infra.INIT_PY
        )
        return initializer not in state.view.sources and not initializer.is_file()

    @classmethod
    def _import_law_validate_import_boundary(
        cls, state: p.Infra.ImportLawPass
    ) -> p.Result[bool]:
        """Reject forbidden dependencies before hoisting, deferral or routing.

        Returns:
            Whether the module passes the dependency boundary, or its first
            typed dependency failure.

        """
        scope = state.scope
        role = cls.import_module_role(
            scope.module,
            namespace=scope.namespace,
            bootstrap=scope.bootstrap_dependency,
        )
        runtime_only = role == "layer0" and cls.import_law_runtime_only_layer_zero(
            scope.module, namespace=scope.namespace
        )
        for node in state.imports:
            if cls._import_law_outside_boundary(state, node, runtime_only=runtime_only):
                continue
            for alias in node.names:
                target = (
                    node.module or ""
                    if isinstance(node, ast.ImportFrom)
                    else alias.name
                )
                if target != scope.namespace and not target.startswith(
                    f"{scope.namespace}."
                ):
                    continue
                if role == "layer0":
                    if cls.import_law_layer_zero_helper(
                        state, target
                    ) or cls._import_law_layer_zero_direct_leaf(state, target):
                        continue
                    return r[bool].fail(
                        f"{scope.file_path}: layer-zero module imports its own "
                        f"namespace: {target}",
                    )
                if role != "family" or scope.family_letter is None:
                    continue
                provider = (
                    state.root_exports.get(alias.name, "")
                    if isinstance(node, ast.ImportFrom) and target == scope.namespace
                    else target
                )
                family = FlextInfraUtilitiesCodegenNamespace.facade_families()[
                    scope.family_letter
                ]
                if provider not in {
                    f"{scope.namespace}.{family.module}",
                    f"{scope.namespace}.{scope.family_letter}",
                } or (
                    isinstance(node, ast.ImportFrom)
                    and cls.import_law_family_type_checking_exempt(
                        node, state, family.module
                    )
                ):
                    continue
                if (
                    isinstance(node, ast.ImportFrom)
                    and target == scope.namespace
                    and cls._import_law_enclosing_scope(node, state.parents) is None
                    and any(
                        isinstance(statement, c.Infra.AST_ASSIGNMENT_TYPES)
                        and (alias.asname or alias.name)
                        in cls._module_bindings(
                            ast.Module(body=[statement], type_ignores=[]),
                        )
                        for statement in state.tree.body
                    )
                ):
                    # The existing binding repair removes this redundant import.
                    continue
                return r[bool].fail(
                    f"{scope.file_path}: family imports its own facade: "
                    f"{target}.{alias.name}",
                )
        return r[bool].ok(value=True)

    @classmethod
    def import_law_family_type_checking_exempt(
        cls,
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
        if not cls._import_law_inside_type_checking(node, state.parents):
            return False
        stem = family_module.split(".", maxsplit=1)[0]
        return not any(
            stem == root or stem.startswith(f"{root}_")
            for root in c.Infra.IMPORT_LAW_ROOT_SINGLETONS
        )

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
        parts = module.split(".")[len(namespace.split(".")) :]
        stem = parts[0].lstrip("_") if parts else ""
        return not any(
            stem == root or stem.startswith(f"{root}_")
            for root in c.Infra.IMPORT_LAW_ROOT_SINGLETONS
        )

    @classmethod
    def import_law_layer_zero_helper(
        cls, state: p.Infra.ImportLawPass, target: str
    ) -> bool:
        """Prove an own helper against the complete native candidate dependency graph.

        Returns:
            Whether the helper has authenticated, acyclic foundation dependencies.

        Raises:
            ValueError: If the native candidate inventory is missing, cyclic,
                or a module is absent from the candidate.

        """
        graph: dict[str, frozenset[str]] = {}
        pending = [target]
        while pending:
            module = pending.pop()
            if module in graph:
                continue
            edges = cls._layer_zero_module_edges(state, module)
            if edges is None:
                return False
            graph[module] = edges
            pending.extend(edges - graph.keys())
        if cls.project_import_cycles(graph):
            message = f"layer-zero helper retains candidate dependency cycles: {target}"
            raise ValueError(message)
        return True

    @classmethod
    def _layer_zero_module_edges(
        cls, state: p.Infra.ImportLawPass, module: str
    ) -> frozenset[str] | None:
        """Resolve one module's authenticated foundation dependencies.

        Returns:
            The module's edges, or ``None`` when the module rejects the
            layer-zero contract.

        Raises:
            ValueError: If the module is absent or has a self dependency.

        """
        if module == state.scope.namespace:
            return None
        parsed = FlextInfraUtilitiesRopeRuntime.require_parsed_module(
            state.view.project.get_module(module)
        )
        resource = parsed.get_resource()
        if isinstance(resource, p.Infra.RopeRoot) and resource.has_child(
            c.Infra.INIT_PY
        ):
            # A package's source is its initializer, read through Rope's
            # public resource and module API.
            resource = resource.get_child(c.Infra.INIT_PY)
            parsed = FlextInfraUtilitiesRopeRuntime.require_parsed_module(
                state.view.project.get_pymodule(resource)
            )
        if (
            resource is None
            or Path(resource.real_path).resolve() not in state.view.sources
        ):
            message = f"layer-zero helper is absent from the candidate: {module}"
            raise ValueError(message)
        if cls.import_module_role(module, namespace=state.scope.namespace) == "family":
            return None
        tree = state.tree if module == state.scope.module else parsed.get_ast()
        edges = cls._import_law_layer_zero_edges(state, module, tree)
        if edges is None:
            return None
        if module in edges:
            message = f"layer-zero helper has a self dependency: {module}"
            raise ValueError(message)
        return edges

    @classmethod
    def _import_law_layer_zero_edges(
        cls, state: p.Infra.ImportLawPass, module: str, tree: ast.Module
    ) -> frozenset[str] | None:
        """Read native helper dependencies, including type-checking-only imports.

        Returns:
            Own candidate edges, or None for a facade dependency.

        """
        project = state.view.project
        edges: set[str] = set()
        runtime_only = cls.import_law_runtime_only_layer_zero(
            state.scope.module, namespace=state.scope.namespace
        )
        if tree is state.tree:
            parents, imports = state.parents, state.imports
        else:
            parents = FlextInfraUtilitiesRopeAnalysis.ast_parent_map(tree)
            imports = cls._import_law_iter_imports(tree)
        for node in imports:
            if isinstance(node, ast.ImportFrom) and node.module == "__future__":
                continue  # Compiler features do not load a schema dependency.
            if runtime_only and cls._import_law_inside_type_checking(node, parents):
                continue
            if isinstance(node, ast.ImportFrom) and node.level:
                provider = ".".join(module.split(".")[: -node.level])
                provider = f"{provider}.{node.module}" if node.module else provider
            else:
                provider = node.module or "" if isinstance(node, ast.ImportFrom) else ""
            for alias in node.names:
                dependency = (
                    provider if isinstance(node, ast.ImportFrom) else alias.name
                )
                if dependency != state.scope.namespace and not dependency.startswith(
                    f"{state.scope.namespace}."
                ):
                    # External providers (stdlib, foundation libraries, compiled
                    # extensions) carry no own candidate edge; Rope reports no
                    # module for their variables, so they are never resolved.
                    continue
                native = (
                    FlextInfraUtilitiesRopeRuntime
                    .qualified_name(
                        project,
                        alias.name,
                        module_name=dependency,
                    )
                    .get_object()
                    .get_module()
                    if isinstance(node, ast.ImportFrom)
                    else FlextInfraUtilitiesRopeRuntime.require_semantic_module(
                        project.get_module(dependency)
                    )
                )
                if native is None:
                    return None
                identity = FlextInfraUtilitiesProjectDiscovery.module_name_for_provider(
                    native, source_project=project
                )
                if (
                    identity == state.scope.namespace
                    or identity.startswith(f"{state.scope.namespace}.")
                ) and cls.import_module_role(identity) == "family":
                    return None
                edges.add(dependency)
        return frozenset(edges)

    @staticmethod
    def _import_law_declared_exports(tree: ast.Module) -> frozenset[str]:
        """Return the names one module declares in its literal ``__all__``.

        Returns:
            The resulting ``frozenset[str]``.

        """
        for node in tree.body:
            target = (
                node.targets[0]
                if isinstance(node, ast.Assign) and len(node.targets) == 1
                else node.target
                if isinstance(node, ast.AnnAssign)
                else None
            )
            value = (
                node.value if isinstance(node, c.Infra.AST_ASSIGNMENT_TYPES) else None
            )
            if (
                isinstance(target, ast.Name)
                and target.id == "__all__"
                and isinstance(value, c.Infra.AST_SEQUENCE_DISPLAY_TYPES)
            ):
                return frozenset(
                    element.value
                    for element in value.elts
                    if isinstance(element, ast.Constant)
                    and isinstance(element.value, str)
                )
        return frozenset()


__all__: list[str] = ["FlextInfraUtilitiesImportLawNormalization"]
