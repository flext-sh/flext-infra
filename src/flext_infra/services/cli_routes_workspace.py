"""Workspace and release CLI route ownership.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from flext_infra import c, config, infra, m, p, r, t, u
from flext_infra.check import FlextInfraGateRegistry
from flext_infra.docs import FlextInfraDocAuditor, FlextInfraDocValidator
from flext_infra.workspace import (
    FlextInfraNativeSetup,
    FlextInfraWorkspaceDetector,
    FlextInfraWorkspaceEnvironmentProvenance,
    FlextInfraWorkspaceFleetGaps,
    FlextInfraWorkspaceFlextEditable,
    FlextInfraWorkspaceLockCompleteness,
    FlextInfraWorkspacePropagation,
    FlextInfraWorkspaceSetupIntegration,
)


class FlextInfraWorkspaceRoutes:
    """Own release and workspace command routes."""

    @staticmethod
    def _qualify_setup(
        params: p.Infra.NativeSetupQualificationRequest,
    ) -> p.Cli.ErasedCommandResult:
        """Execute the elected native qualification within setup.

        Returns:
            The observation count or the original setup failure.

        """
        return FlextInfraNativeSetup.qualify_pending(
            params.repository_root,
            params.pending_report,
        )

    @staticmethod
    def _editable_members(
        params: p.Infra.WorkspaceRequest,
    ) -> p.Cli.ErasedCommandResult:
        """Print eligible relative member paths from installed provenance.

        Returns:
            The eligible count or the original provenance failure.

        """
        selected = FlextInfraWorkspaceEnvironmentProvenance.editable_members(
            params.repository_root,
        )
        if selected.failure:
            return r[int].from_failure(selected)
        for repository in selected.value:
            u.Cli.emit_raw(f"{repository.path}\n")
        return r[int].ok(len(selected.value))

    @staticmethod
    def _git_identity(
        request: p.Infra.GitRepoRequest,
    ) -> p.Cli.ErasedCommandResult:
        """Publish the canonical Git checkout identity as its owning model.

        Returns:
            The checkout identity or the original resolution failure.

        """
        return u.Infra.git_identity(request).map(
            m.Infra.GitIdentityReport.model_validate
        )

    @staticmethod
    def _native_gate(params: p.Infra.NativeGateRequest) -> p.Cli.ErasedCommandResult:
        """Run the native gate under the existing admission and supervisor.

        Returns:
            The native result, preserving its exit outcome.

        """
        budget = m.Infra.RouteBudgetSpec(
            budget_seconds=params.budget_seconds,
            grace_seconds=min(
                c.Infra.TIMEOUT_KILL_AFTER_SECONDS, params.budget_seconds // 2
            ),
        )
        with u.Infra.gate_admitted(
            c.Infra.VERB_NATIVE_GATE, params.repository_root, budget
        ):
            result = u.Cli.run(
                params.argv,
                m.Cli.RunRequest(
                    check=False,
                    cwd=params.repository_root,
                    output=c.Cli.ProcessOutputMode.INHERIT,
                ),
            )
        if result.failure:
            return r[int].from_failure(result)
        return u.Infra.process_exit_result(result.value.outcome)

    @staticmethod
    def _attestation_documents(
        paths: tuple[Path, ...],
    ) -> p.Result[tuple[m.Infra.GateReceiptDocument, ...]]:
        """Read every signed receipt document, refusing the first unreadable one.

        Returns:
            The parsed documents, or the first read or parse failure.

        """
        documents: list[m.Infra.GateReceiptDocument] = []
        for path in paths:
            try:
                documents.append(
                    m.Infra.GateReceiptDocument.model_validate_json(path.read_bytes())
                )
            except (OSError, ValueError) as failure:
                return r[tuple[m.Infra.GateReceiptDocument, ...]].fail(
                    f"gate receipt document unreadable: {path}", exception=failure
                )
        return r[tuple[m.Infra.GateReceiptDocument, ...]].ok(tuple(documents))

    @staticmethod
    def _attestation_signers(
        params: p.Infra.GateAttestationVerifyRequest,
    ) -> p.Result[Path]:
        """Elect the allowed signers file the verification trusts.

        Returns:
            The requested file, or the native Git setting when absent.

        """
        if params.allowed_signers is not None:
            return r[Path].ok(params.allowed_signers)
        identity = u.Infra.git_signing_identity(
            m.Infra.GitRepoRequest(repo_root=params.repository_root)
        )
        if identity.failure:
            return r[Path].from_failure(identity)
        signers = identity.value.allowed_signers_path
        if signers is None:
            return r[Path].fail(
                "gate receipt verification requires "
                f"{c.Infra.GIT_CONFIG_ALLOWED_SIGNERS}; it is unset"
            )
        return r[Path].ok(signers)

    @staticmethod
    def _attestation_target(
        params: p.Infra.GateAttestationVerifyRequest,
    ) -> p.Result[tuple[str, str]]:
        """Resolve the receipt target: normalized origin identity and commit.

        Returns:
            The target pair, or the identity failure or the missing remote.

        """
        identity = u.Infra.git_identity(
            m.Infra.GitRepoRequest(repo_root=params.repository_root)
        )
        if identity.failure:
            return r[tuple[str, str]].from_failure(identity)
        remote = identity.value.origin_remote
        if remote is None:
            return r[tuple[str, str]].fail(
                "gate receipt verification requires an origin remote in "
                f"{params.repository_root}"
            )
        return r[tuple[str, str]].ok((
            u.Infra.git_remote_identity(remote),
            params.commit,
        ))

    @classmethod
    def _verify_attestation(
        cls,
        params: p.Infra.GateAttestationVerifyRequest,
    ) -> p.Cli.ErasedCommandResult:
        """Prove one tree from signed receipt documents before any gate runs.

        Returns:
            The number of proving gates, or the first unreadable or rejected
            document, the missing signer setting or the unproven tree.

        """
        signers = cls._attestation_signers(params)
        if signers.failure:
            return r[int].from_failure(signers)
        documents = cls._attestation_documents(params.documents)
        if documents.failure:
            return r[int].from_failure(documents)
        target = cls._attestation_target(params)
        if target.failure:
            return r[int].from_failure(target)
        proven = u.Infra.gate_receipts_verify(
            documents.value,
            params.tree,
            allowed_signers=signers.value,
            target=target.value,
        )
        if proven.failure:
            return r[int].from_failure(proven)
        return r[int].ok(len(proven.value))

    @staticmethod
    def _tests(
        params: p.Infra.WorkspaceTestsRequest,
        *,
        execution_mode: c.Infra.PytestExecutionMode = (
            c.Infra.PytestExecutionMode.GLOBAL_INCREMENTAL
        ),
    ) -> p.Cli.ErasedCommandResult:
        """Preserve the first native test status at the CLI boundary.

        Returns:
            The successful native test result or its unchanged failure.

        """
        full = execution_mode is c.Infra.PytestExecutionMode.FULL
        verb = {
            c.Infra.PytestExecutionMode.FULL: c.Infra.VERB_TEST_FULL,
            c.Infra.PytestExecutionMode.HARNESS: c.Infra.VERB_TEST_HARNESS,
        }.get(execution_mode, c.Infra.VERB_TEST)
        if full:
            u.Infra.gate_repeat_refuse(
                verb,
                params.repository_root,
                config.Infra.gate_admission.repeat.tests_full,
            )
        members = u.Infra.git_submodule_declarations(params.repository_root)
        if members.failure:
            return r[int].from_failure(members)
        budget = u.Infra.gate_admission_suite_budget(
            execution_mode, len(members.value) + 1, selected=bool(params.tests)
        )
        with u.Infra.gate_admitted_tests(
            verb, params.repository_root, budget, selection=bool(params.tests)
        ) as ticket:
            completed = infra.workspace_tests(params, execution_mode=execution_mode)
        if completed.failure:
            return r[int].from_failure(completed)
        if completed.value:
            u.Cli.framework_exit(completed.value)
        if full and ticket is not None:
            u.Infra.gate_repeat_record(ticket)
        return completed

    @classmethod
    def _tests_full(
        cls, params: p.Infra.WorkspaceTestsRequest
    ) -> p.Cli.ErasedCommandResult:
        """Run one complete native suite and record it in Testmon without selecting.

        Returns:
            The native result, preserving the first failing status.

        """
        return cls._tests(params, execution_mode=c.Infra.PytestExecutionMode.FULL)

    @classmethod
    def _tests_harness(
        cls, params: p.Infra.WorkspaceTestsRequest
    ) -> p.Cli.ErasedCommandResult:
        """Run only the harness gate markers the other test scopes deselect.

        Returns:
            The native result, preserving the first failing status.

        """
        return cls._tests(params, execution_mode=c.Infra.PytestExecutionMode.HARNESS)

    @staticmethod
    def _detect_workspace(
        params: FlextInfraWorkspaceDetector,
    ) -> p.Result[str]:
        """Expose the detected profile's wire value through the CLI transport.

        Returns:
            The profile string or the unchanged detection failure.

        """
        return FlextInfraWorkspaceDetector.execute_command(params).map(
            lambda profile: profile.value,
        )

    @staticmethod
    def _payload_json_formatter(payload: t.JsonPayload) -> str:
        """Serialize an erased command payload through the canonical JSON owner.

        Returns:
            The canonical JSON text of the payload.

        """
        return u.Cli.json_dumps(u.normalize_to_json_value(payload)).unwrap()

    @classmethod
    def _capture_gate(
        cls,
        params: p.Infra.GateCaptureRequest,
    ) -> p.Cli.ErasedCommandResult:
        """Retain the original checker process and return its unchanged status.

        Returns:
            The input or capture failure; a captured status exits with itself.

        """
        root = params.repository_root.expanduser().resolve()
        status = u.Infra.load_codegen_inputs(root).flat_map(
            lambda inputs: cls._captured_gate_status(params, inputs)
        )
        if status.success:
            u.Cli.framework_exit(status.value)
        return r[bool].from_failure(status)

    @classmethod
    def _check(
        cls,
        params: p.Infra.GateCaptureRequest,
    ) -> p.Cli.ErasedCommandResult:
        """Run every read-only validation of the check verb in one process.

        The captured checker completes its declared global prerequisites before
        other gates. The projection verdict and documentation follow; a dirty
        or changing tree is never a check condition. The commit hook token
        selects only commit-stage gates. The
        first failure stops the verb with its original status or cause. The
        verb joins the host queue first and arms the largest declared gate
        budget only once admitted; a complete check that succeeded in this
        checkout inside its repeat window is refused before it queues
        (ADR-032).

        Returns:
            True once every validation passed, or the first failure.

        """
        root = params.repository_root.expanduser().resolve()
        loaded = u.Infra.load_codegen_inputs(root)
        if loaded.failure:
            return r[bool].from_failure(loaded)
        inputs = loaded.value
        make = inputs.spec.make
        spec = FlextInfraWorkspaceDetector.load_workspace_spec(root, inputs=inputs)
        if spec.failure:
            return r[bool].from_failure(spec)
        members = spec.value.subprojects
        grace = c.Infra.TIMEOUT_KILL_AFTER_SECONDS
        complete = (
            params.phase == c.Infra.CheckPhase.COMPLETE
            and u.Infra.env_value(make.ci.variable) != make.ci.pre_commit_value
        )
        # Local convergence (gen, fix, fmt) runs inside the same admission
        # ticket as the verification, so the whole check holds one queue slot
        # (operator order 2026-12-05); CI and the commit hook converge nothing.
        converge = u.Infra.env_value(make.ci.variable) not in {
            make.ci.value,
            make.ci.pre_commit_value,
        }
        # The gate registry bounds the captured gate phase, gate by gate. A
        # complete run executes every selected gate in sequence and then
        # composes conform and documentation phases whose owners carry their
        # own native limits, so its ceiling sums the gates instead of
        # inheriting the largest single-gate budget; a converging local check
        # adds the declared ``converge`` budget.
        budget = u.Infra.gate_admission_check_budget(
            FlextInfraGateRegistry(
                project_gates=make.project_check_gates
            ).check_budget_seconds(
                make.check_gates_default,
                (root, *(root / member.path for member in members)),
                sequential=complete,
            ),
            grace,
            converge=converge,
        )
        # A converging check writes the workspace, so its admission gate is a
        # mutating one and serializes with other mutating routes per workspace.
        # The commit hook's primary check admits in the interactive class
        # (ADR-032 amendment 2026-12-11 item 3).
        admission_gate = u.Infra.gate_admission_commit_gate(
            u.Infra.gate_admission_check_gate(complete=complete, converge=converge)
        )
        if complete:
            u.Infra.gate_repeat_refuse(
                admission_gate, root, config.Infra.gate_admission.repeat.check
            )
        with u.Infra.gate_admitted(admission_gate, root, budget) as ticket:
            converged = cls._converge(root) if converge else r[int].ok(0)
            result = (
                r[bool].from_failure(converged)
                if converged.failure
                else cls._check_admitted(params, root, inputs, converge=converge)
            )
            if result.success:
                # The commit keeps its turn for the tests its hook runs next.
                u.Infra.gate_turn_keep(ticket)
        if complete and result.success:
            u.Infra.gate_repeat_record(ticket)
        return result

    @staticmethod
    def _converge(root: Path) -> p.Result[int]:
        """Run the private generation, repair and formatting convergence.

        The child ``make`` inherits the admitted ticket, so every route it
        starts runs inside the check's own queue slot. It runs under its own
        deadline (the declared ``converge`` budget plus the kill grace), so it
        cannot spend the part of the route budget the gates own.

        Returns:
            The convergence exit status, or its original failure with the
            timeout or signal preserved.

        """
        outcome = u.Cli.run(
            (c.Infra.MAKE, "-C", str(root), c.Infra.MAKE_TARGET_CONVERGE_ALL),
            m.Cli.RunRequest(
                check=False,
                cwd=root,
                timeout=(
                    config.Infra.gate_admission.converge.budget_seconds
                    + c.Infra.TIMEOUT_KILL_AFTER_SECONDS
                ),
                output=c.Cli.ProcessOutputMode.INHERIT,
            ),
        )
        if outcome.failure:
            return r[int].from_failure(outcome)
        return u.Infra.process_exit_result(outcome.value.outcome)

    @classmethod
    def _check_admitted(
        cls,
        params: p.Infra.GateCaptureRequest,
        root: Path,
        inputs: p.Infra.CodegenInputs,
        *,
        converge: bool,
    ) -> p.Cli.ErasedCommandResult:
        """Run the admitted check validations under the armed budget.

        Lock freshness runs first in every context. A context that converges
        nothing (CI and the commit hook) then compares every projection with
        its generator's read-only render, so a stale projection fails before
        any gate spends its budget (ADR-037 amendment 2026-12-20). A complete
        phase runs that same projection check once, then documentation.

        Returns:
            True once every validation passed, or the first failure.

        """
        make = inputs.spec.make
        complete = (
            params.phase == c.Infra.CheckPhase.COMPLETE
            and u.Infra.env_value(make.ci.variable) != make.ci.pre_commit_value
        )
        # Lock freshness is the read-only prerequisite of every check phase and
        # context (FLEXT ADR-030): after convergence the declarations must still
        # match the committed lock, which only `make upg` writes.
        fresh = FlextInfraWorkspaceLockCompleteness.verify_lock(root)
        if fresh.failure:
            return r[bool].from_failure(fresh)
        if complete or not converge:
            conformed = infra.codegen_conform(
                m.Infra.CodegenConformRequest(
                    root=root,
                    scope=c.Infra.CodegenConformScope.SELF,
                    mode=c.Infra.CodegenConformMode.CHECK,
                )
            )
            if conformed.failure:
                return r[bool].from_failure(conformed)
        status = cls._captured_gate_status(params, inputs)
        if status.failure:
            return r[bool].from_failure(status)
        if status.value:
            u.Cli.framework_exit(status.value)
        if not complete:
            return r[bool].ok(value=True)
        for service in (FlextInfraDocValidator, FlextInfraDocAuditor):
            documented = service(
                repository_root=root,
                output_dir=make.docs.reports_dir,
                selected_projects=(Path().as_posix(),),
            ).execute()
            if documented.failure:
                return r[bool].from_failure(documented)
        return r[bool].ok(value=True)

    @classmethod
    def _captured_gate_status(
        cls,
        params: p.Infra.GateCaptureRequest,
        inputs: p.Infra.CodegenInputs,
    ) -> p.Result[int]:
        """Capture the original checker once and return its unchanged status.

        Returns:
            The checker process's raw return code, or the capture failure.

        """
        report_output = u.Infra.env_value(
            inputs.spec.make.check_report_output_environment_variable
        )
        request = (
            params.model_copy(update={"report_output": Path(report_output)})
            if report_output
            else params
        )

        def runtime_identity(gates: Sequence[str]) -> p.Result[str]:
            return FlextInfraGateRegistry(
                project_gates=inputs.spec.make.project_check_gates
            ).runtime_identity(
                gates,
                installed_identity=(
                    FlextInfraWorkspaceEnvironmentProvenance.installed_toolchain_identity()
                ),
            )

        return u.Infra.git_capture_gate(
            request,
            inputs=inputs,
            load_inputs=u.Infra.load_codegen_inputs,
            read_runtime_identity=runtime_identity,
        ).map(lambda report: report.process.raw_return_code)

    @staticmethod
    def release_routes() -> tuple[p.Cli.ResultCommandRoute, ...]:
        """Build the release group's native model and handler bindings.

        Returns:
            The ordered release command routes.

        """
        return u.Infra.result_routes((
            (
                c.Infra.VERB_RUN,
                "Run release orchestration CLI flow",
                m.Infra.ReleaseRunCommand,
                infra.release_run,
                "Release completed successfully",
            ),
        ))

    @classmethod
    def workspace_routes(cls) -> tuple[p.Cli.ResultCommandRoute, ...]:
        """Build the workspace group's native model and handler bindings.

        The routes that format their JSON payload stay explicit; every
        other route is one data row of the shared route-table builder.

        Returns:
            The ordered workspace command routes.

        """
        return (
            m.Cli.ResultCommandRoute(
                name="qualify-setup",
                help_text="Attach elected native process observations to this setup",
                model_cls=m.Infra.NativeSetupQualificationRequest,
                handler=cls._qualify_setup,
            ),
            m.Cli.ResultCommandRoute(
                name="signing-identity",
                help_text="Inspect native public signing references without key access",
                model_cls=m.Infra.GitRepoRequest,
                handler=u.Infra.git_signing_identity,
                success_formatter=cls._payload_json_formatter,
            ),
            m.Cli.ResultCommandRoute(
                name=c.Infra.FLEET_GAPS_ROUTE_NAME,
                help_text=(
                    "Report every declared repository's hygiene gaps (dirty paths, "
                    "open PRs, unmerged branches, violation counts, standards "
                    "presence) and publish the receipt"
                ),
                model_cls=FlextInfraWorkspaceFleetGaps,
                handler=FlextInfraWorkspaceFleetGaps.execute_command,
                success_formatter=cls._payload_json_formatter,
            ),
            *u.Infra.result_routes((
                (
                    "authorize-environments",
                    "Authorize existing direnv projections in governed local checkouts",
                    m.Infra.WorkspaceRequest,
                    FlextInfraWorkspaceSetupIntegration.authorize_environments,
                    None,
                ),
                (
                    "install-hooks",
                    "Install or retire setup's managed local Git hook sections",
                    m.Infra.WorkspaceRequest,
                    FlextInfraWorkspaceSetupIntegration.install_hooks,
                    None,
                ),
                (
                    "publish-shell-activation",
                    (
                        "Publish the managed shell activation that puts the locked "
                        "Mise "
                        "and "
                        "direnv on PATH and loads the checkout environment by default"
                    ),
                    m.Infra.WorkspaceRequest,
                    FlextInfraWorkspaceSetupIntegration.publish_shell_activation,
                    None,
                ),
                (
                    c.Infra.VERB_TEST,
                    "Run native persistent incremental tests",
                    m.Infra.WorkspaceTestsRequest,
                    cls._tests,
                    None,
                ),
                (
                    c.Infra.VERB_TEST_FULL,
                    "Run the complete selected tests once and record them in Testmon",
                    m.Infra.WorkspaceTestsRequest,
                    cls._tests_full,
                    None,
                ),
                (
                    c.Infra.VERB_TEST_HARNESS,
                    "Run only the harness gate tests under their harness",
                    m.Infra.WorkspaceTestsRequest,
                    cls._tests_harness,
                    None,
                ),
                (
                    "capture-gate",
                    "Execute the original checker once and publish its receipt",
                    m.Infra.GateCaptureRequest,
                    cls._capture_gate,
                    None,
                ),
                (
                    c.Infra.VERB_NATIVE_GATE,
                    "Run one native command under the admitted gate budget",
                    m.Infra.NativeGateRequest,
                    cls._native_gate,
                    None,
                ),
                (
                    c.Infra.VERB_VERIFY_ATTESTATION,
                    (
                        "Prove one tree and commit from signed gate receipts before "
                        "any "
                        "gate runs"
                    ),
                    m.Infra.GateAttestationVerifyRequest,
                    cls._verify_attestation,
                    None,
                ),
                (
                    c.Infra.VERB_CHECK,
                    "Run every read-only validation of the check verb in one process",
                    m.Infra.GateCaptureRequest,
                    cls._check,
                    "check verb validations passed",
                ),
                (
                    "identity",
                    "Report canonical Git checkout identity",
                    m.Infra.GitRepoRequest,
                    cls._git_identity,
                    "workspace Git identity resolved",
                ),
                (
                    "editable-members",
                    "List declared members with authenticated installed editables",
                    m.Infra.WorkspaceRequest,
                    cls._editable_members,
                    None,
                ),
                (
                    c.Infra.FLEXT_EDITABLE_ROUTE_NAME,
                    (
                        "Install and record setup's FLEXT editable selection; without "
                        "--flext-root remove the receipt"
                    ),
                    m.Infra.FlextEditableRequest,
                    FlextInfraWorkspaceFlextEditable.execute_request,
                    None,
                ),
                (
                    "verify-environment",
                    "Verify live workspace editable provenance",
                    m.Infra.WorkspaceRequest,
                    FlextInfraWorkspaceEnvironmentProvenance.execute_request,
                    "workspace editable provenance verified",
                ),
                (
                    "verify-lock",
                    "Verify the committed uv.lock carries every referenced package",
                    m.Infra.WorkspaceRequest,
                    FlextInfraWorkspaceLockCompleteness.execute_request,
                    "lock completeness verified",
                ),
                (
                    "detect",
                    "Detect workspace or standalone mode",
                    FlextInfraWorkspaceDetector,
                    cls._detect_workspace,
                    None,
                ),
                (
                    "propagate",
                    "Publish this workspace's flext-infra to every member",
                    FlextInfraWorkspacePropagation,
                    infra.workspace_propagate,
                    None,
                ),
            )),
        )


__all__: list[str] = ["FlextInfraWorkspaceRoutes"]
