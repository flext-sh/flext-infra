"""FLEXT infrastructure workspace checker.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import shlex
import threading
from collections.abc import Mapping, MutableMapping, Sequence
from contextvars import copy_context
from pathlib import Path
from typing import ClassVar, override

from flext_infra import c, m, p, r, s, t, u
from flext_infra.check import (
    FlextInfraCheckWorkspace,
    FlextInfraGateRegistry,
    FlextInfraWorkspaceCheckGates,
)
from flext_infra.workspace import FlextInfraRuntimeDependencyCollector


class FlextInfraWorkspaceChecker(
    s[bool],
    FlextInfraWorkspaceCheckGates,
    FlextInfraCheckWorkspace,
):
    """Run workspace quality gates and generate reports.

    The native scope planner and gate registry also own the global inventory
    used to publish and admit coverage proof; admission never executes gates.
    """

    _repository_root: Path
    _registry: FlextInfraGateRegistry
    _default_reports_dir: Path
    model_config: ClassVar[t.ConfigDict] = m.ConfigDict(
        validate_by_name=True,
        validate_by_alias=True,
        arbitrary_types_allowed=True,
    )

    class ScopeFacts:
        """One invocation's Git scope facts, read from Git once and shared.

        The invocation builds one instance and injects it as
        ``p.Infra.GitScopeFacts``; every consumer then shares each repository's
        worktree root and tracked inventory. The instance holds no fact beyond
        the invocation that owns it.
        """

        def __init__(self) -> None:
            """Start with no fact read; each one is read on first request."""
            self._lock = threading.Lock()
            self._repo_roots: MutableMapping[str, str | None] = {}
            self._repo_paths: MutableMapping[str, Sequence[str]] = {}
            self._scopes: MutableMapping[str, Sequence[str] | None] = {}

        def tracked_scope_relative_paths(
            self,
            scope_root: Path,
        ) -> Sequence[str] | None:
            """Return tracked scope-relative paths, read once per scope.

            Returns:
                Tracked paths relative to ``scope_root`` or ``None`` outside Git.

            """
            scope = str(scope_root.resolve())
            with self._lock:
                if scope in self._scopes:
                    return self._scopes[scope]
                if scope not in self._repo_roots:
                    self._repo_roots[scope] = u.Infra.git_repo_root(scope)
                repo_root = self._repo_roots[scope]
                scoped: Sequence[str] | None = None
                if repo_root is not None:
                    if repo_root not in self._repo_paths:
                        self._repo_paths[repo_root] = (
                            u.Infra.git_tracked_repo_relative_paths(repo_root)
                        )
                    scoped = u.Infra.scope_relative_paths(
                        scope,
                        repo_root,
                        self._repo_paths[repo_root],
                    )
                self._scopes[scope] = scoped
                return scoped

    @override
    def model_post_init(self, __context: Mapping[str, t.Scalar] | None, /) -> None:
        """Initialize private gate state from validated service fields."""
        super().model_post_init(__context)
        self._repository_root = self.repository_root
        u.Cli.info("check: registry initialization start")
        self._registry = FlextInfraGateRegistry(
            project_gates=u.Infra
            .load_codegen_policy(self.repository_root)
            .unwrap()
            .make.project_check_gates
        )
        self._default_reports_dir = u.Cli.resolve_report_dir(
            self._repository_root,
            c.Infra.PROJECT,
            c.Infra.VERB_CHECK,
        )
        u.Cli.info("check: registry initialization complete")

    @staticmethod
    def parse_tool_args(raw: str | None) -> Sequence[str]:
        """Parse extra gate arguments passed as a shell-style string.

        Returns:
            The resulting ``Sequence[str]``.

        """
        if raw is None:
            return list[str]()
        return [item for item in shlex.split(raw) if item]

    def resolve_gates(self, gates: Sequence[str]) -> p.Result[list[str]]:
        """Validate exact, unique requested gate names without normalization.

        Returns:
            The resulting ``p.Result[list[str]]``.

        """
        if not gates:
            return r[list[str]].fail("ERROR: at least one quality gate is required")
        resolved: list[str] = []
        for gate in gates:
            if not gate or gate != gate.strip():
                return r[list[str]].fail(f"ERROR: invalid gate name {gate!r}")
            if gate not in self._registry.gate_ids:
                return r[list[str]].fail(f"ERROR: unknown gate '{gate}'")
            if gate in resolved:
                return r[list[str]].fail(f"ERROR: duplicate gate '{gate}'")
            resolved.append(gate)
        return r[list[str]].ok(list(resolved))

    @override
    def execute(self) -> p.Result[bool]:
        """Execute.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        return r[bool].fail("Use execute_command() directly")

    def execute_payload(
        self, params: p.Infra.RunCommand, *, source_checkout: Path | None = None
    ) -> p.Result[bool]:
        """Execute quality gates from the canonical check command payload.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        return self._execute_payload(params, source_checkout=source_checkout)

    def execute_report(
        self, params: p.Infra.RunCommand
    ) -> p.Result[p.Infra.CheckReportSummary]:
        """Return this invocation's typed facts, retaining failed gate verdicts."""
        return self._execute_report(params)

    def execute_integrity(self, params: p.Infra.RunCommand) -> p.Result[bool]:
        """Select runtime and declared project integrity in the same checker.

        Returns:
            Success flag of the integrity check execution.

        """
        policy = u.Infra.load_codegen_policy(params.repository_root).unwrap().make
        gates = (
            c.Infra.RUNTIME_INTEGRITY,
            *(gate.name for gate in policy.project_check_gates if gate.integrity),
        )
        return self._execute_payload(params.model_copy(update={"gates": gates}))

    def _execute_payload(
        self,
        params: p.Infra.RunCommand,
        *,
        source_checkout: Path | None = None,
    ) -> p.Result[bool]:
        """Judge the typed report produced by the one native execution.

        Returns:
            Success flag from the summarized project results.

        """
        report = self._execute_report(params, source_checkout=source_checkout)
        if report.failure:
            return r[bool].from_failure(report)
        if not report.value.complete:
            return r[bool].fail("quality check target accounting is incomplete")
        return self._summarize_project_results(
            report.value.results, report.value.targets
        )

    def _execute_report(
        self,
        params: p.Infra.RunCommand,
        *,
        source_checkout: Path | None = None,
    ) -> p.Result[p.Infra.CheckReportSummary]:
        """Execute the native gates in the declared repository's owned runtime.

        Returns:
            The complete native checker result.

        """
        phase = params.phase
        selected_files_result = self._resolve_selected_files(params)
        if selected_files_result.failure:
            return r[p.Infra.CheckReportSummary].from_failure(selected_files_result)
        selected_files = selected_files_result.value
        project_targets_result = self._resolve_project_targets(params, selected_files)
        if project_targets_result.failure:
            return r[p.Infra.CheckReportSummary].from_failure(project_targets_result)
        project_targets = project_targets_result.value
        # An omitted gate selection resolves the requested gate set from the
        # typed Make spec at runtime, never from a generated projection.
        requested = self._resolve_requested_gates(params, phase=phase)
        if requested.failure:
            return r[p.Infra.CheckReportSummary].from_failure(requested)
        gates = requested.value
        destination = params.report_output
        before = (
            None
            if destination is None
            else u.Cli.atomic_read_binary_file_state(
                destination, required=False
            ).unwrap()
            if destination.is_absolute() and destination.parent.is_dir()
            else None
        )
        refusal = self._report_output_refusal(destination, before)
        if refusal is not None:
            return r[p.Infra.CheckReportSummary].fail(refusal)
        if selected_files:
            u.Cli.info(
                f"file-gate: source={selected_files[0]} gates={gates} "
                "selection=CLI:check run --gates"
            )
        # The declared RUNTIME_ROOT owns the runtime, else the Git-elected
        # owner; a target outside a checkout is a typed failure, never raised.
        runtime = u.Infra.invocation_runtime_root(
            source_checkout or params.repository_root
        )
        if runtime.failure:
            return r[p.Infra.CheckReportSummary].from_failure(runtime)
        runtime_root = runtime.value
        gate_ctx = m.Infra.GateContext(
            repository_root=params.repository_root,
            source_checkout=source_checkout,
            runtime_root=runtime_root,
            reports_dir=params.reports_dir_path,
            apply_fixes=params.apply,
            check_only=params.check_only,
            fail_fast=params.fail_fast,
            ruff_args=tuple(self.parse_tool_args(params.ruff_args)),
            selected_files=selected_files,
            runtime_dependency_collector=FlextInfraRuntimeDependencyCollector(
                python=u.Infra.runtime_python(
                    params.repository_root, runtime_root=runtime_root
                ),
                development_only=(),
            ),
            # Applicability and every gate of this invocation share each
            # repository's Git scope facts instead of re-reading Git.
            scope_facts=FlextInfraWorkspaceChecker.ScopeFacts(),
        )
        return self.run_projects_report(
            project_targets,
            gates,
            gate_ctx,
            report_output_state=before,
            phase=phase,
        )

    @staticmethod
    def _resolve_requested_gates(
        params: p.Infra.RunCommand, *, phase: c.Infra.CheckPhase
    ) -> p.Result[Sequence[str]]:
        """Bind primary admission to its exact unfiltered policy.

        The repository scope is not a filter: the commit hook and CI select
        the invoked repository itself, while local runs keep the global
        workspace admission. Every other selection stays closed in primary.

        Returns:
            The declared inventory or the first invalid phase selection.

        """
        make = u.Infra.load_codegen_policy(params.repository_root).unwrap().make
        gates = u.Infra.selected_check_gates(make, params.gate_set, phase=phase)
        if phase == c.Infra.CheckPhase.PRIMARY:
            if any((
                params.file is not None,
                params.projects,
                params.gate_set != c.Infra.CheckGateSet.CHECK,
                params.apply,
                params.check_only,
                params.ruff_args is not None,
            )):
                return r[Sequence[str]].fail(
                    "primary check requires unfiltered read-only check scope"
                )
            if params.gates and tuple(params.gates) != gates:
                return r[Sequence[str]].fail(
                    "primary check gates differ from check_prerequisite_gates"
                )
        return r[Sequence[str]].ok(params.gates or gates)

    @staticmethod
    def _report_output_refusal(
        destination: Path | None,
        before: p.Cli.AtomicFileState | None,
    ) -> str | None:
        """Refuse a report destination this invocation cannot exclusively own.

        Returns:
            Why the destination is refused, or ``None`` for an absent or
            exclusively ownable destination.

        """
        if destination is None:
            return None
        if before is None:
            return (
                "check report output requires an absolute path in an existing directory"
            )
        if before.content is not None:
            return f"check report output already exists: {destination}"
        return None

    @classmethod
    def _resolve_selected_files(
        cls,
        params: p.Infra.RunCommand,
    ) -> p.Result[tuple[Path, ...]]:
        """Resolve the optional ``--file`` selection into one repository file.

        Returns:
            The resulting ``p.Result[tuple[Path, ...]]``.

        """
        if params.file is None:
            return r[tuple[Path, ...]].ok(())
        if not params.gates:
            return r[tuple[Path, ...]].fail(
                "--file requires explicit canonical --gates selection"
            )
        requested = u.Infra.normalize_sequence_values(params.projects)
        if (
            params.apply
            or params.ruff_args is not None
            or (requested and tuple(requested) != (".",))
        ):
            return r[tuple[Path, ...]].fail(
                "file-gate requires read-only local selection without tool overrides",
            )
        return cls._resolve_repository_file(params.repository_root, params.file)

    @staticmethod
    def _resolve_repository_file(
        repository_root: Path,
        raw: str,
    ) -> p.Result[tuple[Path, ...]]:
        """Resolve a literal repository-relative source file without symlinks.

        Returns:
            The resulting ``p.Result[tuple[Path, ...]]``.

        """
        relative = Path(raw)
        if (
            not raw
            or raw != raw.strip()
            or relative.is_absolute()
            or any(part in {"", ".", ".."} for part in raw.split("/"))
        ):
            return r[tuple[Path, ...]].fail(
                f"invalid literal repository-relative FILE: {raw!r}"
            )
        root = repository_root.resolve(strict=True)
        selected = root / relative
        current = root
        for part in relative.parts:
            current /= part
            if current.is_symlink():
                return r[tuple[Path, ...]].fail(
                    f"FILE has a symlink component: {current}"
                )
        if (
            not selected.is_file()
            or not selected.resolve(strict=True).is_relative_to(root)
            or selected.suffix not in {".py", ".pyi"}
        ):
            return r[tuple[Path, ...]].fail(
                f"FILE is not an existing repository file: {selected}"
            )
        return r[tuple[Path, ...]].ok((selected,))

    @staticmethod
    def _summarize_project_results(
        results: Sequence[p.Infra.ProjectResult],
        project_targets: Sequence[p.Infra.CheckProjectTarget],
    ) -> p.Result[bool]:
        """Fail unless every requested project executed and passed.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        if len(results) != len(project_targets):
            return r[bool].fail(
                "quality checks did not execute every requested project: "
                f"{len(results)}/{len(project_targets)}",
            )
        failed_projects = [project for project in results if not project.passed]
        if failed_projects:
            failed_names = ", ".join(project.project for project in failed_projects)
            total_findings = sum(
                len(execution.issues)
                for project in failed_projects
                for execution in project.gates.values()
            )
            return r[bool].fail(
                f"quality checks failed for: {failed_names} "
                f"({total_findings} findings; see the check summary and reports)",
            )
        return r[bool].ok(value=True)

    @staticmethod
    def _resolve_project_targets(
        params: p.Infra.RunCommand,
        selected_files: tuple[Path, ...],
    ) -> p.Result[Sequence[p.Infra.CheckProjectTarget]]:
        """Resolve the selected projects from the declared workspace topology.

        An omitted selection covers only the invoked repository under scope
        ``self``. Scope ``all`` adds every governed member the workspace
        declares in ``.gitmodules``, resolved by the workspace detector, so a
        workspace verb processes all members in one pass. A literal file
        selects only its deepest declared project owner.

        Returns:
            The resulting ``p.Result[Sequence[p.Infra.CheckProjectTarget]]``.

        """
        if selected_files:
            discovered = u.Infra.resolve_projects(params.repository_root, ())
            if discovered.failure:
                return r[Sequence[p.Infra.CheckProjectTarget]].from_failure(
                    discovered,
                )
            owners = [
                project
                for project in discovered.value
                if selected_files[0].is_relative_to(project.path)
            ]
            if not owners:
                return r[Sequence[p.Infra.CheckProjectTarget]].fail(
                    f"FILE has no declared project owner: {selected_files[0]}",
                )
            owner = max(owners, key=lambda project: len(project.path.parts))
            return r[Sequence[p.Infra.CheckProjectTarget]].ok((
                m.Infra.CheckProjectTarget(name=owner.name, path=owner.path),
            ))
        requested = u.Infra.normalize_sequence_values(params.projects)
        if requested:
            return r[Sequence[p.Infra.CheckProjectTarget]].ok(
                tuple(
                    m.Infra.CheckProjectTarget(
                        name=project_name,
                        path=params.repository_root / project_name,
                    )
                    for project_name in requested
                ),
            )
        return FlextInfraWorkspaceChecker._scoped_targets(params)

    @staticmethod
    def _scoped_targets(
        params: p.Infra.RunCommand,
    ) -> p.Result[Sequence[p.Infra.CheckProjectTarget]]:
        """Resolve an omitted project selection from the requested scope.

        Returns:
            The invoked repository under ``self``; it and every governed
            member under ``all``.

        """
        result_type = r[Sequence[p.Infra.CheckProjectTarget]]
        root_target = m.Infra.CheckProjectTarget(
            name=params.repository_root.name,
            path=params.repository_root,
        )
        # The contract stores enum values; StrEnum members compare equal.
        scope = c.Infra.CodegenConformScope(params.scope)
        if scope is c.Infra.CodegenConformScope.SELF:
            return result_type.ok((root_target,))
        if scope is not c.Infra.CodegenConformScope.ALL:
            return result_type.fail(
                f"check run accepts scope self or all, not {scope.value}",
            )
        return u.Infra.repository_operation_targets(
            params.repository_root,
            scope,
        ).map(
            lambda targets: tuple(
                m.Infra.CheckProjectTarget(
                    name=target.root.name,
                    path=target.root,
                )
                for target in targets
                if target.managed is not False
            ),
        )

    def plan_global_targets(
        self,
        gates: Sequence[str],
        ctx: p.Infra.GateContext | None = None,
    ) -> p.Result[tuple[p.Infra.CheckProjectTarget, ...]]:
        """Plan global coverage through native topology and applicability only.

        Producer and receipt admission share this plan. No gate is executed and
        no report is written; the caller retains the original selection facts.

        Returns:
            The complete canonical project and applicable-gate inventory.

        """
        result_type = r[tuple[p.Infra.CheckProjectTarget, ...]]
        resolved = self.resolve_gates(gates)
        if resolved.failure:
            return result_type.from_failure(resolved)
        projects = self._scoped_targets(
            m.Infra.RunCommand(
                repository_root=self._repository_root,
                scope=c.Infra.CodegenConformScope.ALL,
            ),
        )
        if projects.failure:
            return result_type.from_failure(projects)
        context = ctx or m.Infra.GateContext(
            repository_root=self._repository_root,
            reports_dir=self._default_reports_dir,
            scope_facts=FlextInfraWorkspaceChecker.ScopeFacts(),
        )
        return result_type.ok(
            tuple(
                m.Infra.CheckProjectTarget(
                    name=project.path.name,
                    path=project.path.resolve(),
                    applicable_gates=self._registry.applicable_gate_ids(
                        resolved.value, project.path, context
                    ),
                )
                for project in projects.value
            ),
        )

    def format(self, project_dir: Path) -> p.Result[p.Infra.GateResult]:
        """Run format checks for one project.

        Returns:
            The resulting ``p.Result[p.Infra.GateResult]``.

        """
        return r[p.Infra.GateResult].ok(
            self._run_gate(c.Infra.FORMAT, project_dir).result,
        )

    def lint(self, project_dir: Path) -> p.Result[p.Infra.GateResult]:
        """Run lint checks for one project.

        Returns:
            The resulting ``p.Result[p.Infra.GateResult]``.

        """
        return r[p.Infra.GateResult].ok(
            self._run_gate(c.Infra.LINT, project_dir).result,
        )

    def run_project(
        self,
        project: str,
        gates: Sequence[str],
    ) -> p.Result[Sequence[p.Infra.ProjectResult]]:
        """Run selected gates for one project.

        Returns:
            The resulting ``p.Result[Sequence[p.Infra.ProjectResult]]``.

        """
        return self.run_projects([project], list(gates))

    def run_projects(
        self,
        projects: Sequence[str] | Sequence[p.Infra.CheckProjectTarget],
        gates: Sequence[str],
        ctx: p.Infra.GateContext | None = None,
    ) -> p.Result[Sequence[p.Infra.ProjectResult]]:
        """Expose project results from the same invocation-owned report.

        Returns:
            The project results of the invocation report.

        """
        return self.run_projects_report(projects, gates, ctx).map(
            lambda summary: summary.results
        )

    def run_projects_report(
        self,
        projects: Sequence[str] | Sequence[p.Infra.CheckProjectTarget],
        gates: Sequence[str],
        ctx: p.Infra.GateContext | None = None,
        report_output_state: p.Cli.AtomicFileState | None = None,
        *,
        phase: c.Infra.CheckPhase = c.Infra.CheckPhase.COMPLETE,
    ) -> p.Result[p.Infra.CheckReportSummary]:
        """Run selected gates in one exclusively owned invocation report directory.

        The context carries the report base, the fail-fast policy and the
        invocation's shared facts; without one the checker's defaults apply.
        Unfiltered checking captures each exact repository's native identity
        before its first gate and retains it through subsequent gate phases.

        Returns:
            The resulting ``p.Result[Sequence[p.Infra.ProjectResult]]``.

        """
        u.Cli.info(f"check: selection start phase={phase.value}")
        selection = self._resolve_report_selection(projects, gates)
        if selection.failure:
            return r[p.Infra.CheckReportSummary].from_failure(selection)
        gates, targets = selection.value
        u.Cli.info(
            f"check: selection complete projects={len(targets)} gates={len(gates)}"
        )
        effective_ctx = ctx or m.Infra.GateContext(
            repository_root=self._repository_root,
            reports_dir=self._default_reports_dir,
            fail_fast=c.Infra.CHECK_FAIL_FAST_DEFAULT,
            scope_facts=FlextInfraWorkspaceChecker.ScopeFacts(),
        )
        unfiltered = not any((
            effective_ctx.source_checkout is not None,
            effective_ctx.selected_files,
            effective_ctx.ruff_args,
            effective_ctx.apply_fixes,
            effective_ctx.check_only,
        ))
        u.Cli.info(f"check: preparation start identity={unfiltered}")
        preparation = self._prepare_report_invocation(
            targets, effective_ctx, capture_identity=unfiltered
        )
        if preparation.failure:
            return r[p.Infra.CheckReportSummary].from_failure(preparation)
        targets, effective_ctx = preparation.value
        u.Cli.info(f"check: preparation complete projects={len(targets)}")
        prerequisites = tuple(
            gate
            for gate in u.Infra
            .load_codegen_policy(self._repository_root)
            .unwrap()
            .make.check_prerequisite_gates
            if gate in gates and not effective_ctx.apply_fixes
        )
        admission_gates = prerequisites or gates
        pending_gates = tuple(gate for gate in gates if gate not in admission_gates)
        targets = self._targets_for_gates(targets, admission_gates, effective_ctx)
        reached: dict[Path, p.Infra.ProjectResult] = {}
        current_summary = m.Infra.CheckReportSummary.model_validate({
            "phase": (phase),
            "requested_gates": (gates),
            "pending_gates": (pending_gates),
            "targets": (targets),
            "results": (()),
            "selected_files": (tuple(effective_ctx.selected_files)),
        })

        def publish_summary(summary: p.Infra.CheckReportSummary) -> None:
            """Retain this invocation's current facts through the existing writers."""
            nonlocal current_summary, report_output_state
            if report_output_state is not None:
                # The external publication fence runs before the first gate too:
                # a competing destination cannot authorize any gate effects.
                report_output_state = self._publish_invocation_summary(
                    summary,
                    report_output_state,
                )
            self._write_reports(effective_ctx.reports_dir, summary).unwrap()
            current_summary = summary

        publish_summary(current_summary)

        def publish_progress(project_dir: Path, project: p.Infra.ProjectResult) -> None:
            reached[project_dir.resolve()] = project
            publish_summary(
                m.Infra.CheckReportSummary.model_validate({
                    "phase": (phase),
                    "requested_gates": (gates),
                    "pending_gates": (pending_gates),
                    "targets": (targets),
                    "results": (
                        tuple(
                            reached[target.path]
                            for target in targets
                            if target.path in reached
                        )
                    ),
                    "selected_files": (tuple(effective_ctx.selected_files)),
                }),
            )

        effective_ctx = effective_ctx.model_copy(
            update={"check_progress": publish_progress}
        )
        # Elect each phase before it runs; pending gates are never counted
        # as executed, even when prerequisite diagnostics stop admission.
        outcome = (
            self._run_prerequisite_checks(targets, admission_gates, effective_ctx)
            if prerequisites and not effective_ctx.fail_fast
            else self._run_project_phase(
                targets,
                admission_gates,
                effective_ctx,
                fail_fast=effective_ctx.fail_fast,
            )
        )
        outcome, targets, pending_gates = self._run_cost_phases(
            targets, (gates, pending_gates), effective_ctx, outcome
        )
        global_targets: tuple[p.Infra.CheckProjectTarget, ...] | None = None
        if not pending_gates and unfiltered:
            global_plan = self.plan_global_targets(gates, effective_ctx)
            if global_plan.failure:
                return r[p.Infra.CheckReportSummary].from_failure(global_plan)
            global_targets = global_plan.value
        summary = m.Infra.CheckReportSummary.model_validate({
            "phase": (phase),
            "requested_gates": (gates),
            "pending_gates": (pending_gates),
            "targets": (targets),
            "results": (tuple(outcome.results)),
            "selected_files": (tuple(effective_ctx.selected_files)),
            "global_targets": (global_targets),
        })
        # Preserve a changed returned result without repeating an identical
        # last-gate or zero-applicable-gate publication.
        if summary != current_summary:
            publish_summary(summary)
        self._print_summary(effective_ctx.reports_dir, outcome, summary)
        return u.Infra.quality_ledger_record(self._repository_root, summary).map(
            lambda _: summary
        )

    def _run_cost_phases(
        self,
        targets: tuple[p.Infra.CheckProjectTarget, ...],
        selection: tuple[Sequence[str], tuple[str, ...]],
        ctx: p.Infra.GateContext,
        outcome: p.Infra.LoopOutcome,
    ) -> tuple[
        p.Infra.LoopOutcome, tuple[p.Infra.CheckProjectTarget, ...], tuple[str, ...]
    ]:
        """Run the pending gates in phases ordered by declared check budget.

        Cheapest evidence first (ADR-032 "Fail early"): gates sharing one
        declared budget form a phase, phases run from the smallest budget up,
        so the long gates start only after every faster gate passed. A failed,
        incomplete or interrupted phase ends the verb before the next one,
        and the applicable gates it never reached stay pending.

        Returns:
            The last outcome, the elected targets and the gates not executed.

        """
        gates, pending_gates = selection
        projects = tuple(target.path for target in targets)
        budgets = {
            gate: self._registry.check_budget_seconds((gate,), projects)
            for gate in pending_gates
        }
        if pending_gates:
            targets = self._targets_for_gates(targets, gates, ctx)
            applicable_gates = {
                gate for target in targets for gate in target.applicable_gates
            }
            pending_gates = tuple(
                gate for gate in pending_gates if gate in applicable_gates
            )
        phases = tuple(
            tuple(gate for gate in pending_gates if budgets[gate] == budget)
            for budget in sorted({budgets[gate] for gate in pending_gates})
        )
        for phase_gates in phases:
            if (
                outcome.failed
                or len(outcome.results) != len(targets)
                or any(
                    execution.interrupted
                    for project in outcome.results
                    for execution in project.gates.values()
                )
            ):
                break
            pending_gates = tuple(
                gate for gate in pending_gates if gate not in phase_gates
            )
            outcome = self._run_project_phase(
                targets,
                phase_gates,
                ctx,
                fail_fast=ctx.fail_fast,
                previous=outcome,
            )
        return outcome, targets, pending_gates

    @staticmethod
    def _prepare_report_invocation(
        targets: tuple[p.Infra.CheckProjectTarget, ...],
        ctx: p.Infra.GateContext,
        *,
        capture_identity: bool,
    ) -> p.Result[tuple[tuple[p.Infra.CheckProjectTarget, ...], p.Infra.GateContext]]:
        """Capture ordered pre-gate identities before reserving the report leaf.

        Independent native reads share the existing check worker bound. Every
        worker joins before gates start or the original capture failure escapes.

        Returns:
            Original or identity-bearing targets and the exclusively owned context.

        """
        result_type = r[
            tuple[tuple[p.Infra.CheckProjectTarget, ...], m.Infra.GateContext]
        ]
        if capture_identity:
            captured: list[p.Infra.CheckProjectTarget] = []
            with u.Infra.bounded_pool(len(targets), items=len(targets)) as pool:
                futures = tuple(
                    pool.submit(
                        copy_context().run, u.Infra.exact_worktree_root, target.path
                    )
                    for target in targets
                )
                for target, future in zip(targets, futures, strict=True):
                    identity = future.result()
                    if identity.failure:
                        return result_type.from_failure(identity)
                    captured.append(
                        target.model_copy(update={"source_identity": identity.value})
                    )
            targets = tuple(captured)
        dir_ensure = u.Cli.ensure_dir(ctx.reports_dir)
        if dir_ensure.failure:
            return result_type.from_failure(dir_ensure)
        # One invocation owns one report leaf: concurrent checks never
        # overwrite each other's receipt.
        ctx = ctx.model_copy(update={"reports_dir": ctx.reports_dir / u.generate_id()})
        ctx.reports_dir.mkdir(exist_ok=False)
        return result_type.ok((targets, ctx))

    def _resolve_report_selection(
        self,
        projects: Sequence[str] | Sequence[p.Infra.CheckProjectTarget],
        gates: Sequence[str],
    ) -> p.Result[tuple[t.StrTuple, tuple[p.Infra.CheckProjectTarget, ...]]]:
        """Resolve runnable report inputs before creating invocation effects.

        Returns:
            Validated gates and the original immutable project target tuple.

        """
        result_type = r[tuple[t.StrTuple, tuple[p.Infra.CheckProjectTarget, ...]]]
        resolved_gates = self.resolve_gates(gates)
        if resolved_gates.failure:
            return result_type.from_failure(resolved_gates)
        targets = self._project_targets(projects)
        if not targets:
            return result_type.fail("quality check selected no projects")
        unrunnable = [
            str(target.path / c.PYPROJECT_FILENAME)
            for target in targets
            if not (target.path / c.PYPROJECT_FILENAME).is_file()
        ]
        if unrunnable:
            return result_type.fail(
                "quality check selected projects without a pyproject: "
                + ", ".join(unrunnable),
            )
        return result_type.ok((tuple(resolved_gates.value), targets))

    def _targets_for_gates(
        self,
        targets: Sequence[p.Infra.CheckProjectTarget],
        gates: Sequence[str],
        ctx: p.Infra.GateContext,
    ) -> tuple[p.Infra.CheckProjectTarget, ...]:
        """Elect the declared gate population for one project phase.

        Returns:
            Normalized project targets with the phase's applicable gates.

        """
        return tuple(
            m.Infra.CheckProjectTarget(
                name=target.path.name,
                path=target.path.resolve(),
                applicable_gates=(
                    gates
                    if ctx.selected_files
                    else self._registry.applicable_gate_ids(gates, target.path, ctx)
                ),
                source_identity=target.source_identity,
            )
            for target in targets
        )

    def _project_targets(
        self,
        projects: Sequence[str] | Sequence[p.Infra.CheckProjectTarget],
    ) -> tuple[p.Infra.CheckProjectTarget, ...]:
        """Return typed project targets from public names or internal selections.

        Returns:
            Typed project targets from public names or internal selections.

        """
        return tuple(
            m.Infra.CheckProjectTarget(
                name=project,
                path=self._repository_root / project,
            )
            if isinstance(project, str)
            else project
            for project in projects
        )


__all__: list[str] = ["FlextInfraWorkspaceChecker"]
