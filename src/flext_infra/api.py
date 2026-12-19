"""Public API facade for flext-infra.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from copy import deepcopy
from functools import partial
from pathlib import Path
from time import monotonic
from typing import TYPE_CHECKING, ClassVar, override

from flext_infra import FlextInfraTestRunner, c, check, m, p, r, s, t, u, workspace
from flext_infra._conform import FlextInfraConformWiring
from flext_infra._preview import FlextInfraPreviewWiring
from flext_infra._utilities import FlextInfraUtilitiesReleaseForge
from flext_infra.codegen import (
    FlextInfraCodegenCensus,
    FlextInfraCodegenConform,
    FlextInfraCodegenFixer,
)
from flext_infra.codemod import FlextInfraApplyRenames, FlextInfraModTextGateEngine
from flext_infra.codemod._rename import FlextInfraCodemodRenameSymbols
from flext_infra.release import FlextInfraReleaseOrchestrator
from flext_infra.services import (
    FlextInfraCandidateBootstrapService,
    FlextInfraCodegenHandlers,
    FlextInfraModHandlers,
)
from flext_infra.validate import FlextInfraNamespaceValidator, FlextInfraPytestRunner

if TYPE_CHECKING:
    from flext_infra.docs import FlextInfraDocFormatter
    from flext_infra.workspace import FlextInfraWorkspacePropagation


class FlextInfra(
    FlextInfraConformWiring,
    FlextInfraPreviewWiring,
    FlextInfraCodegenHandlers,
    FlextInfraModHandlers,
    s[t.JsonDict],
):
    """Thin public FLEXT facade over infra services."""

    app_name: ClassVar[str] = "flext-infra"

    def bootstrap_candidate(
        self,
        request: p.Infra.CandidateBootstrapCommand,
    ) -> p.Result[bool]:
        """Compose typed declarations, conform planner and one atomic publisher.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        identity = u.Infra.exact_worktree_root(
            request.repository_root.expanduser().absolute(),
        )
        if identity.failure:
            return r[bool].from_failure(identity)
        source_root = identity.value.repo_root
        inputs = u.Infra.load_codegen_inputs(source_root)
        if inputs.failure:
            return r[bool].from_failure(inputs)
        observed = workspace.FlextInfraWorkspaceDetector.load_workspace_spec(
            source_root,
            inputs=inputs.value,
        )
        if observed.failure:
            return r[bool].from_failure(observed)
        ports = self.codegen_conform_collaborators()
        return FlextInfraCandidateBootstrapService(
            planner_factory=lambda root: FlextInfraCodegenConform.Generate(
                repository_root=root,
                state=m.Infra.CodegenConformState(
                    repository_root=root,
                    ports=ports,
                ),
                runtime_settings=self.settings,
                initial_context=self.context,
            ),
        ).execute(source_root, observed.value, request)

    def rope_workspace(
        self,
        repository_root: Path | None = None,
        rope_repository_root: Path | None = None,
    ) -> p.Infra.RopeWorkspaceDsl:
        """Open the public Rope workspace DSL directly from the facade.

        Returns:
            The resulting ``p.Infra.RopeWorkspaceDsl``.

        """
        # NOTE (multi-agent, flext-wkii.17.24): Rope reads its source policy
        # directly from config.Infra at the service boundary.

        resolved_root = (
            self.repository_root if repository_root is None else repository_root
        )
        session = workspace.FlextInfraRopeWorkspace.open_workspace(
            resolved_root, rope_repository_root=rope_repository_root
        )
        session.semantic_rename_planner = FlextInfraCodemodRenameSymbols
        session.model_envelope_checker = partial(
            FlextInfraModHandlers.model_envelope_diagnostics, session.repository_root
        )
        return session

    @staticmethod
    def check(request: p.Infra.RunCommand) -> p.Result[bool]:
        """Compose one shared Rope cycle and execute every requested gate.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        return check.FlextInfraWorkspaceChecker(
            repository_root=request.repository_root,
        ).execute_payload(request)

    @staticmethod
    def check_integrity(request: p.Infra.RunCommand) -> p.Result[bool]:
        """Run the same check engine over its declared runtime-integrity subset.

        Returns:
            p.Result[bool]: the integrity verdict of the declared subset.

        """
        return check.FlextInfraWorkspaceChecker(
            repository_root=request.repository_root
        ).execute_integrity(request)

    @staticmethod
    def check_report(
        request: p.Infra.RunCommand,
    ) -> p.Result[p.Infra.CheckReportSummary]:
        """Collect typed invocation facts; each gate retains its actual verdict.

        Returns:
            p.Result[p.Infra.CheckReportSummary]: the collected check report.

        """
        return check.FlextInfraWorkspaceChecker(
            repository_root=request.repository_root
        ).execute_report(request)

    @staticmethod
    def codegen_census(request: p.Infra.CodegenCommand) -> p.Result[str]:
        """Run the read-only census within the facade-owned Rope lifecycle.

        Returns:
            The resulting ``p.Result[str]``.

        """
        return FlextInfraCodegenCensus(
            repository_root=request.repository_root,
            apply_changes=request.apply,
            check_only=request.check_only,
            dry_run=request.dry_run,
            output_format=request.output_format,
        ).execute()

    @staticmethod
    def codegen_auto_fix(request: p.Infra.CodegenAutoFixCommand) -> p.Result[str]:
        """Run namespace fixes within the facade-owned Rope lifecycle.

        Returns:
            The resulting ``p.Result[str]``.

        """
        return FlextInfraCodegenFixer(
            repository_root=request.repository_root,
            apply_changes=request.apply,
            check_only=request.check_only,
            dry_run=request.dry_run,
            output_format=request.output_format,
            selected_projects=request.projects,
            rules_only=request.rules_only,
        ).execute()

    def release_run(self, request: p.Infra.ReleaseRunCommand) -> p.Result[bool]:
        """Run one release phase with the facade-wired conform ports.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        return FlextInfraReleaseOrchestrator(
            repository_root=request.repository_root,
            apply_changes=request.apply_changes,
            check_only=request.check_only,
            dry_run=request.dry_run,
            output_format=request.output_format,
            project_filter=request.project_filter,
            report_path=request.report_path,
            output_dir=request.output_dir,
            selected_projects=request.projects,
            phase=request.phase,
            index=request.index,
            pr_title=request.pr_title,
            conform_collaborators=self.codegen_conform_collaborators(),
            release_forge=FlextInfraUtilitiesReleaseForge,
        ).execute()

    def workspace_propagate(
        self,
        command: FlextInfraWorkspacePropagation,
    ) -> p.Result[bool]:
        """Propagate to every member with the facade-wired conform ports.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        return command.model_copy(
            update={"conform_collaborators": self.codegen_conform_collaborators()},
        ).execute()

    def docs_format(self, command: FlextInfraDocFormatter) -> p.Result[bool]:
        """Format docs through the facade-bound markdown format gate.

        Returns:
            The resulting ``p.Result[bool]``.

        """
        return command.model_copy(
            update={"format_gate": self.markdown_format_gate},
        ).execute()

    @staticmethod
    def apply_renames(
        request: p.Infra.ApplyRenamesInput,
    ) -> p.Result[p.Infra.ApplyRenamesReport]:
        """Compose and run one explicitly supplied CSV rename campaign.

        Returns:
            The resulting ``p.Result[p.Infra.ApplyRenamesReport]``.

        """
        return FlextInfraApplyRenames().run(request)

    @staticmethod
    def validate_namespace(
        request: p.Infra.NamespaceValidateCommand,
    ) -> p.Result[p.Infra.ValidationReport]:
        """Validate one project against the rule catalog.

        Returns:
            The resulting ``p.Result[p.Infra.ValidationReport]``.

        """
        return FlextInfraNamespaceValidator(
            repository_root=request.repository_root,
        ).build_report()

    @staticmethod
    def mod_selection(request: p.Infra.ModCommand) -> p.Result[bool]:
        """Validate a mod selection before the route queues (ADR-032 fail early).

        A selector-free run converges the complete active catalog (ADR-028
        Decision 18 item 2); a selection only narrows the focus. Laws must be
        claimed by an active owner; authored rule IDs must exist in a governed
        repository's authored or text-rule catalog. Generated IDs (``<shape>--...``)
        are proved by the exact plan selection.

        Returns:
            Acceptance, the catalog failure, or the unknown-selection failure.

        """
        if request.rule_ids is not None:
            root = u.Infra.resolve_repository_root_or_cwd(request.repository_root)
            return FlextInfra._mod_rule_selection(root, request.rule_ids)
        if request.laws is None:
            return r[bool].ok(value=True)
        catalog = u.Infra.enforcement_catalog()
        if catalog.failure:
            return r[bool].from_failure(catalog)
        unknown = frozenset(request.laws).difference(
            claim.id for claim in catalog.value.claims if claim.active
        )
        if unknown:
            return r[bool].fail(
                "refactor mod --laws names laws no active owner claims: "
                + ", ".join(sorted(unknown))
            )
        return r[bool].ok(value=True)

    @staticmethod
    def _mod_rule_selection(root: Path, rule_ids: Sequence[str]) -> p.Result[bool]:
        """Authenticate a text-only selection or the IDs owned by the rule plans.

        Returns:
            Selection accepted or the first catalog or unknown-ID failure.

        """
        text_rules = FlextInfraModTextGateEngine.load_rules(root)
        if text_rules.failure:
            return r[bool].from_failure(text_rules)
        if frozenset(rule_ids).issubset(rule.rule_id for rule in text_rules.value):
            return r[bool].ok(value=True)
        authored: set[str] = set()
        for project in u.Infra.governed_project_roots(root):
            planned = u.Infra.codemod_compose_rule_plan(
                project, {project: None}, catalogs={}
            )
            if planned.failure:
                return r[bool].from_failure(planned)
            authored.update(rule.id for rule in planned.value.rules)
        if not frozenset(rule_ids).issubset(authored):
            for project in u.Infra.governed_project_roots(root):
                with u.Infra.codemod_workspace_snapshot(project) as snapshot:
                    native = u.Infra.codemod_rule_plan(snapshot)
                if not native.failure:
                    authored.update(rule.id for rule in native.value.rules)
        unknown = sorted(
            rule_id
            for rule_id in rule_ids
            if rule_id not in authored
            and c.Infra.CODEMOD_GENERATED_ID_SEPARATOR not in rule_id
        )
        if unknown:
            return r[bool].fail(
                "unknown codemod rule IDs: " + ", ".join(unknown),
                error_code=c.ErrorCode.NOT_FOUND,
            )
        return r[bool].ok(value=True)

    @staticmethod
    def _mod_selected_roots(
        root: Path,
        request: p.Infra.ModCommand,
        governed: frozenset[Path],
    ) -> p.Result[frozenset[Path]]:
        """Resolve ``projects`` into governed repository roots before any run.

        Returns:
            Every governed root without ``projects``, the selected roots, or
            the first resolution or out-of-workspace failure.

        """
        if not request.projects:
            return r[frozenset[Path]].ok(governed)
        resolved = u.Infra.resolve_projects(root, tuple(request.projects))
        if resolved.failure:
            return r[frozenset[Path]].from_failure(resolved)
        selected = frozenset(project.path.resolve() for project in resolved.value)
        outside = selected.difference(governed)
        if outside:
            return r[frozenset[Path]].fail(
                "mod --projects selects repositories outside the governed "
                f"workspace: {tuple(sorted(str(item) for item in outside))}"
            )
        return r[frozenset[Path]].ok(selected)

    @staticmethod
    def _mod_repository_order(
        root: Path,
        governed: frozenset[Path],
    ) -> p.Result[tuple[Sequence[str], Mapping[str, Path]]]:
        """Order the governed repositories by their declared dependencies.

        Returns:
            The distributions in dependency order with each repository root,
            or the input, workspace or declaration-mismatch failure.

        """
        result_type = r[tuple[Sequence[str], Mapping[str, Path]]]
        inputs = u.Infra.load_codegen_inputs(root)
        if inputs.failure:
            return result_type.from_failure(inputs)
        observed = workspace.FlextInfraWorkspaceDetector.load_workspace_spec(
            root, inputs=inputs.value
        )
        if observed.failure:
            return result_type.from_failure(observed)
        return u.Infra.workspace_dependency_roots(
            root,
            (observed.value.repository, *observed.value.subprojects),
            governed=governed,
        ).map_error(lambda error: f"mod {error}")

    @staticmethod
    def _mod_child_request(
        request: p.Infra.ModCommand,
        repository_root: Path,
        *,
        root: Path,
    ) -> p.Infra.ModCommand:
        """Scope one repository run of a workspace mod request.

        Returns:
            The original request for the workspace root, otherwise the same
            selection bound to ``repository_root`` without ``projects``.

        """
        if repository_root == root:
            return request
        return m.Infra.ModCommand(
            repository_root=repository_root,
            projects=None,
            verbose=request.verbose,
            check=request.check,
            dry_run_mode=request.dry_run_mode,
            rename_plan=request.rename_plan,
            consumer_roots=request.consumer_roots,
            rule_id=request.rule_id,
            rule_ids=request.rule_ids,
            laws=request.laws,
        )

    @override
    def mod(
        self,
        request: p.Infra.ModCommand,
        progress: p.Infra.ModProgress,
        *,
        prepared: t.Infra.ModPreparation[p.Infra.ModCommand] | None = None,
    ) -> p.Result[t.Cli.ResultValue]:
        """Compose repository codemod runs in the declared dependency order.

        Declared failures arrive as typed Results: a typed failure born for
        one module is converted at its mod phase boundary, where
        ``c.Infra.MOD_FAILURE_MODULE_KEY`` attributes it for quarantine. Every
        other exception escapes raw with its traceback. ``projects`` selects
        exactly those repositories and an unknown name fails before any run.
        A mutating run stops at its first failed prerequisite; later
        repositories are not reported as executed. A check or dry-run mutates
        nothing, so every selected repository runs and one aggregated failure
        names each failing repository. A selector-free run converges the
        complete active catalog; laws, rule IDs, one rule or a rename plan
        only narrow the focus (ADR-028 Decision 18 item 2). The CLI prepares
        singular selections before it queues. Each repository expands laws
        into its own planned rules. A supplied preparation must match the
        validated request and physical root it was elected for.

        Returns:
            The project resolution failure, the first repository failure for a mutating
            run, the aggregated failure naming every failing repository for
            check/dry-run, or acceptance of every selected run.

        """
        if prepared is None:
            selection = self.prepare_mod(request, progress)
            if selection.failure:
                return r[t.Cli.ResultValue].from_failure(selection)
            prepared = selection.value
        bound_request, bound_root, _operations = prepared
        if bound_request != request or bound_root != (
            u.Infra.resolve_repository_root_or_cwd(request.repository_root)
        ):
            return r[t.Cli.ResultValue].fail(
                "prepared mod request does not match the execution request"
            )
        return self._run_mod(prepared, progress)

    def prepare_mod(
        self,
        request: p.Infra.ModCommand,
        progress: p.Infra.ModProgress,
        *,
        require_valid_selection: bool = False,
    ) -> p.Result[t.Infra.ModPreparation[p.Infra.ModCommand]]:
        """Elect the repositories and prepare a singular selection before admission.

        Direct inspections retain failed selections for the combined verdict.
        A mutating request or strict CLI preflight stops at the first refusal.

        Returns:
            The operations and selection verdicts in declared dependency order.

        """
        outcome = r[t.Infra.ModPreparation[p.Infra.ModCommand]]
        bound_request = deepcopy(request)
        root = u.Infra.resolve_repository_root_or_cwd(bound_request.repository_root)
        governed = frozenset(u.Infra.governed_project_roots(root))
        selected = self._mod_selected_roots(root, bound_request, governed)
        if selected.failure:
            return outcome.from_failure(selected)
        repositories: tuple[tuple[str | None, Path], ...]
        if governed == frozenset({root}):
            repositories = ((None, root),)
        else:
            order = self._mod_repository_order(root, governed)
            if order.failure:
                return outcome.from_failure(order)
            ordered, by_distribution = order.value
            repositories = tuple(
                (distribution, by_distribution[distribution])
                for distribution in ordered
                if by_distribution[distribution] in selected.value
            )
        operations: list[tuple[str | None, Path, p.Result[t.Infra.ModOperation]]] = []
        for distribution, repository_root in repositories:
            child = self._mod_child_request(bound_request, repository_root, root=root)
            operation = (
                self.prepare_mod_rule(child, progress)
                if child.rule_id is not None
                else r[t.Infra.ModOperation].ok(partial(super().mod, child, progress))
            )
            if operation.failure and (require_valid_selection or bound_request.apply):
                return outcome.from_failure(operation)
            operations.append((distribution, repository_root, operation))
        return outcome.ok((bound_request, root, tuple(operations)))

    @staticmethod
    def _run_mod(
        prepared: t.Infra.ModPreparation[p.Infra.ModCommand],
        progress: p.Infra.ModProgress,
    ) -> p.Result[t.Cli.ResultValue]:
        """Run the prepared repository commands in their original dependency order.

        Returns:
            The first apply failure or the combined inspection verdict.

        """
        request, _root, operations = prepared
        failures: list[tuple[str, str]] = []
        for distribution, repository_root, operation in operations:
            if distribution is not None:
                progress.emit(f"mod: repository {distribution} root={repository_root}")
            completed = (
                r[t.Cli.ResultValue].from_failure(operation)
                if operation.failure
                else operation.value()
            )
            if distribution is None:
                return completed
            if completed.success:
                continue
            if request.apply:
                return completed
            failures.append((distribution, completed.error or "mod failed"))
        if failures:
            return r[t.Cli.ResultValue].fail(
                f"mod failed in {len(failures)} repositories: "
                + "; ".join(f"{name}: {error}" for name, error in failures)
            )
        return r[t.Cli.ResultValue].ok(value=True)

    @staticmethod
    def mod_text(request: p.Infra.ModTextCommand) -> p.Result[t.Cli.ResultValue]:
        """Compose the standalone authenticated text-rule replay.

        Returns:
            The resulting ``p.Result[t.Cli.ResultValue]``.

        """
        root = u.Infra.resolve_repository_root_or_cwd(request.repository_root)
        return FlextInfraModTextGateEngine.run(
            root, apply=request.apply, rule_ids=request.rule_ids
        )

    @staticmethod
    def mod_text_candidate(
        request: p.Infra.ModTextCommand,
    ) -> p.Result[t.Cli.ResultValue]:
        """Replay one repository-declared candidate using this healthy provider.

        Returns:
            The resulting ``p.Result[t.Cli.ResultValue]``.

        """
        source_root = u.Infra.resolve_repository_root_or_cwd(request.repository_root)
        observed = workspace.FlextInfraWorkspaceDetector.load_workspace_spec(
            source_root
        )
        if observed.failure:
            return r[t.Cli.ResultValue].from_failure(observed)
        targets = observed.value.candidate_bootstrap_targets
        if len(targets) != 1:
            return r[t.Cli.ResultValue].fail(
                "mod-text-candidate requires exactly one candidate_bootstrap_target",
            )
        # Non-strict: a missing declared worktree is graded by the exact-root
        # owner's typed failure instead of escaping as FileNotFoundError.
        identity = u.Infra.exact_worktree_root(
            (source_root / targets[0].path).resolve(),
        )
        if identity.failure:
            return r[t.Cli.ResultValue].from_failure(identity)
        return FlextInfraModTextGateEngine.run(
            identity.value.repo_root,
            apply=request.apply,
        )

    @staticmethod
    def _project_captured_runtime(
        resolved: Path,
        root: Path,
    ) -> p.Result[tuple[p.Infra.CodegenInputs, p.Infra.WorkspaceRuntimeContext]]:
        """Load the root codegen policy and elect the workspace runtime context.

        Args:
            resolved: Resolved project working directory.
            root: Resolved Git repository root.

        Returns:
            The captured inputs with their elected runtime, or the first failure.

        """
        captured = u.Infra.load_codegen_inputs(root)
        if captured.failure:
            return r[
                tuple[p.Infra.CodegenInputs, p.Infra.WorkspaceRuntimeContext]
            ].from_failure(captured)
        runtime = workspace.FlextInfraWorkspaceDetector.resolution_context(resolved)
        if runtime.failure:
            return r[
                tuple[p.Infra.CodegenInputs, p.Infra.WorkspaceRuntimeContext]
            ].from_failure(runtime)
        return r[tuple[p.Infra.CodegenInputs, p.Infra.WorkspaceRuntimeContext]].ok(
            (captured.value, runtime.value),
        )

    @staticmethod
    def _project_workspace_target(
        root: Path,
        captured: p.Infra.CodegenInputs,
    ) -> p.Result[tuple[p.Infra.WorkspaceSpec, p.Infra.RepositoryConformTarget]]:
        """Load the workspace spec and resolve its conform target.

        Args:
            root: Resolved Git repository root.
            captured: Loaded codegen inputs.

        Returns:
            The workspace spec with its conform target, or the first failure.

        """
        observed = workspace.FlextInfraWorkspaceDetector.load_workspace_spec(
            root,
            inputs=captured,
        )
        if observed.failure:
            return r[
                tuple[p.Infra.WorkspaceSpec, p.Infra.RepositoryConformTarget]
            ].from_failure(observed)
        target = workspace.FlextInfraWorkspaceDetector.conform_target(
            root,
            observed.value,
            inputs=captured,
        )
        if target.failure:
            return r[
                tuple[p.Infra.WorkspaceSpec, p.Infra.RepositoryConformTarget]
            ].from_failure(target)
        return r[tuple[p.Infra.WorkspaceSpec, p.Infra.RepositoryConformTarget]].ok(
            (observed.value, target.value),
        )

    @staticmethod
    def workspace_tests(
        request: p.Infra.WorkspaceTestsRequest,
        *,
        execution_mode: c.Infra.PytestExecutionMode = (
            c.Infra.PytestExecutionMode.GLOBAL_INCREMENTAL
        ),
        fixture: p.Infra.PytestFixture | None = None,
    ) -> p.Result[int]:
        """Execute native tests in the selected project contexts.

        Ordinary test failures retain their original first status while every
        selected repository is reached. Interruptions and infrastructure errors
        stop dispatch with their native status; configuration failures escape.
        Each member runs on its own suite clock, started when it is dispatched:
        a shared clock left every later member only the budget its
        predecessors did not spend.
        FULL executes the complete applicable suite once in each project context
        and records it in Testmon without selecting, warming the incremental run.
        A declared selection runs exactly its entries, slow-marked items
        included, in this repository through that same runner.
        A declared marker narrows only the harness scope to that harness gate.
        A qualified fixture binds a single project to its private working checkout.

        Returns:
            The first failing native test status, or zero after every success.

        """
        started_at_monotonic = monotonic()
        if (
            request.marker is not None
            and execution_mode != c.Infra.PytestExecutionMode.HARNESS
        ):
            return r[int].fail(
                f"tests marker narrows only the harness scope: {execution_mode}"
            )
        resolved_context = FlextInfra.project_context(request.repository_root)
        if resolved_context.failure:
            return r[int].from_failure(resolved_context)
        context = resolved_context.value
        if request.scope == c.Infra.CodegenConformScope.SELF or fixture is not None:
            return FlextInfra._workspace_tests_project(
                request, context, execution_mode, started_at_monotonic, fixture
            )
        members = FlextInfra._workspace_test_members(context)
        if members.failure:
            return r[int].from_failure(members)
        selections = (
            FlextInfra._workspace_tests_selections(
                request.tests,
                members.value,
                workspace_root=context.runtime.runtime_root,
            )
            if request.tests
            else r[Mapping[str, tuple[str, ...]]].ok({})
        )
        if selections.failure:
            return r[int].from_failure(selections)
        return FlextInfra._workspace_tests_members(
            request,
            members.value,
            selections.value,
            execution_mode,
        )

    @staticmethod
    def _workspace_tests_members(
        request: p.Infra.WorkspaceTestsRequest,
        members: Sequence[tuple[str, Path, p.Infra.WorkspaceProjectContext]],
        selections: Mapping[str, tuple[str, ...]],
        execution_mode: c.Infra.PytestExecutionMode,
    ) -> p.Result[int]:
        """Run the selected members and retain the first ordinary failure.

        A declared selection runs only its owning members, each entry included
        regardless of its slow marker; without one every member runs.

        Returns:
            The first failing native test status, or zero after every success.

        """
        # A member owning no harness gate is an empty harness scope; the run
        # still fails when no member executed a harness item.
        harness = execution_mode == c.Infra.PytestExecutionMode.HARNESS
        status, executed = 0, not harness
        for distribution, selected, project in members:
            entries = selections.get(distribution, ())
            if request.tests and not entries:
                continue
            u.Cli.info(f"tests: repository {distribution} root={selected}")
            outcome = FlextInfraPytestRunner.execute_project_context(
                project,
                started_at_monotonic=monotonic(),
                execution_mode=(
                    c.Infra.PytestExecutionMode.FULL
                    if request.tests
                    else execution_mode
                ),
                target_selection=entries,
                harness_marker=request.marker,
            )
            u.Cli.info(f"tests: repository {distribution} exit={outcome}")
            if harness and outcome == c.Infra.PytestExitCode.NO_TESTS_COLLECTED:
                continue
            executed = True
            if outcome:
                if outcome != FlextInfraTestRunner.nodes.ExitCode.TESTS_FAILED:
                    return r[int].ok(outcome)
                if not status:
                    status = outcome
        return r[int].ok(
            status if executed else int(c.Infra.PytestExitCode.NO_TESTS_COLLECTED)
        )

    @staticmethod
    def _workspace_tests_selections(
        tests: Sequence[str],
        members: Sequence[tuple[str, Path, p.Infra.WorkspaceProjectContext]],
        *,
        workspace_root: Path,
    ) -> p.Result[Mapping[str, tuple[str, ...]]]:
        """Attribute every declared selection entry to its one owning member.

        An entry is a workspace-relative path (``<member>/tests/...`` or the
        submitted repository's own ``tests/...``) with an optional pytest node
        id. Each member receives the entry relative to its own repository root,
        so its native runner validates a path that exists inside its test root.

        Returns:
            The entries per distribution, or the first unattributable entry.

        """
        outcome = r[Mapping[str, tuple[str, ...]]]
        owned: dict[str, list[str]] = {}
        for entry in tests:
            declared, separator, node = entry.partition("::")
            candidate = workspace_root / Path(declared)
            elected = max(
                (
                    (len(project.identity.repo_root.parts), distribution, project)
                    for distribution, _root, project in members
                    if candidate.is_relative_to(project.identity.repo_root)
                ),
                default=None,
            )
            if elected is None or not candidate.exists():
                return outcome.fail(
                    f"test selection must name a governed member's test path: {entry}",
                )
            _depth, distribution, project = elected
            relative = candidate.relative_to(project.identity.repo_root).as_posix()
            owned.setdefault(distribution, []).append(
                f"{relative}::{node}" if separator else relative
            )
        return outcome.ok({name: tuple(entries) for name, entries in owned.items()})

    @staticmethod
    def _workspace_tests_project(
        request: p.Infra.WorkspaceTestsRequest,
        context: p.Infra.WorkspaceProjectContext,
        execution_mode: c.Infra.PytestExecutionMode,
        started_at_monotonic: float,
        fixture: p.Infra.PytestFixture | None,
    ) -> p.Result[int]:
        """Bind a caller-qualified fixture to one explicitly selected project.

        Returns:
            The original native test status or a fixture scope failure.

        """
        if fixture is not None:
            if request.scope != c.Infra.CodegenConformScope.SELF:
                return r[int].fail("a pytest fixture requires explicit self scope")
            current = m.Infra.WorkspaceProjectContext.model_validate(context)
            context = current.model_copy(update={"pytest_fixture": fixture})
        return r[int].ok(
            FlextInfraPytestRunner.execute_project_context(
                context,
                started_at_monotonic=started_at_monotonic,
                execution_mode=(
                    c.Infra.PytestExecutionMode.FULL
                    if request.tests
                    else execution_mode
                ),
                target_selection=request.tests,
                harness_marker=request.marker,
            )
        )

    @staticmethod
    def _workspace_test_members(
        context: p.Infra.WorkspaceProjectContext,
    ) -> p.Result[Sequence[tuple[str, Path, p.Infra.WorkspaceProjectContext]]]:
        """Resolve every governed member's context in dependency order.

        Returns:
            ``(distribution, root, context)`` per governed member, the submitted
            repository reusing ``context``, or the first resolution failure.

        """
        root = context.identity.repo_root
        workspace_root = context.runtime.runtime_root
        spec = workspace.FlextInfraWorkspaceDetector.load_workspace_spec(
            workspace_root,
        )
        if spec.failure:
            return r[
                Sequence[tuple[str, Path, p.Infra.WorkspaceProjectContext]]
            ].from_failure(spec)
        observed = spec.value
        governed = frozenset(u.Infra.governed_project_roots(workspace_root))
        ordered_roots = u.Infra.workspace_dependency_roots(
            workspace_root,
            (observed.repository, *observed.subprojects),
            governed=governed,
        ).map_error(lambda error: f"tests {error}")
        if ordered_roots.failure:
            return r[
                Sequence[tuple[str, Path, p.Infra.WorkspaceProjectContext]]
            ].from_failure(ordered_roots)
        ordered, by_distribution = ordered_roots.value
        return r.traverse(
            ordered,
            lambda distribution: (
                r[p.Infra.WorkspaceProjectContext].ok(context)
                if by_distribution[distribution] == root
                else FlextInfra.project_context(by_distribution[distribution])
            ).map(
                lambda project: (distribution, by_distribution[distribution], project)
            ),
            exceptions=(),
        )

    @staticmethod
    def project_context(cwd: Path) -> p.Result[p.Infra.WorkspaceProjectContext]:
        """Derive Git, workspace, and effective project facts from ``cwd``.

        Returns:
            The resulting ``p.Result[p.Infra.WorkspaceProjectContext]``.

        """
        resolved = cwd.expanduser().resolve()
        if not resolved.is_dir():
            return r[p.Infra.WorkspaceProjectContext].fail(
                f"project context cwd is not a directory: {resolved}",
            )
        identity = u.Infra.git_identity(m.Infra.GitRepoRequest(repo_root=resolved))
        if identity.failure:
            return r[p.Infra.WorkspaceProjectContext].from_failure(identity)
        root = identity.value.repo_root
        captured_runtime = FlextInfra._project_captured_runtime(resolved, root)
        if captured_runtime.failure:
            return r[p.Infra.WorkspaceProjectContext].from_failure(captured_runtime)
        captured, runtime = captured_runtime.value
        workspace_target = FlextInfra._project_workspace_target(root, captured)
        if workspace_target.failure:
            return r[p.Infra.WorkspaceProjectContext].from_failure(workspace_target)
        workspace, target = workspace_target.value
        return r[p.Infra.WorkspaceProjectContext].ok(
            m.Infra.WorkspaceProjectContext(
                cwd=resolved,
                identity=m.Infra.GitIdentityReport.model_validate(identity.value),
                workspace=m.Infra.WorkspaceSpec.model_validate(workspace),
                target=m.Infra.RepositoryConformTarget.model_validate(target),
                governed=True,
                runtime=m.Infra.WorkspaceRuntimeContext.model_validate(runtime),
            ),
        )

    @override
    def execute(self) -> p.Result[t.JsonDict]:
        """Execute a lightweight facade health report.

        Returns:
            The resulting ``p.Result[t.JsonDict]``.

        """
        report: t.JsonDict = {
            "service": "flext-infra",
            "status": "ok",
            "repository_root": str(self.repository_root),
            "apply_changes": self.apply_changes,
        }
        return r[t.JsonDict].ok(report)


infra: FlextInfra = FlextInfra.fetch_global()
"""Shared FlextInfra facade instance."""


__all__: list[str] = ["FlextInfra", "infra"]
