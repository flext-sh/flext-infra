"""Workspace and release CLI route ownership.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from flext_infra import c, check, config, docs, infra, m, p, r, t, u, workspace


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
        return workspace.FlextInfraNativeSetup.qualify_pending(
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
        selected = workspace.FlextInfraWorkspaceEnvironmentProvenance.editable_members(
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
            result = u.Cli.run_raw(
                params.argv, cwd=params.repository_root, capture=False
            )
        if result.failure:
            return r[int].from_failure(result)
        return u.Infra.process_exit_result(result.value.outcome)

    @classmethod
    def _tests_proof(
        cls,
        params: p.Infra.WorkspaceTestsRequest,
        execution_mode: c.Infra.PytestExecutionMode,
    ) -> p.Result[tuple[p.Infra.CodegenInputs | None, bool]]:
        """Consult the tree proof for the public whole-tree ``tests`` verb only.

        Returns:
            The inputs when this run proves a tree (else ``None``) and whether
            the tree is already proven, or the first failure.

        """
        result_type = r[tuple[p.Infra.CodegenInputs | None, bool]]
        if (
            execution_mode is not c.Infra.PytestExecutionMode.GLOBAL_INCREMENTAL
            or params.file is not None
        ):
            return result_type.ok((None, False))
        loaded = u.Infra.load_codegen_inputs(params.repository_root)
        if loaded.failure:
            return result_type.from_failure(loaded)
        proven = cls.gate_proven(
            params.repository_root.expanduser().resolve(),
            loaded.value,
            c.Infra.VERB_TEST,
        )
        if proven.failure:
            return result_type.from_failure(proven)
        return result_type.ok((loaded.value, proven.value))

    @classmethod
    def _tests(
        cls,
        params: p.Infra.WorkspaceTestsRequest,
        *,
        execution_mode: c.Infra.PytestExecutionMode = (
            c.Infra.PytestExecutionMode.GLOBAL_INCREMENTAL
        ),
    ) -> p.Cli.ErasedCommandResult:
        """Preserve the first native test status at the CLI boundary.

        The public ``tests`` verb alone consults and publishes the signed tree
        proof; a file-selected run proves no tree.

        Returns:
            The successful native test result or its unchanged failure.

        """
        stage = cls._tests_proof(params, execution_mode)
        if stage.failure:
            return r[int].from_failure(stage)
        proof, proven = stage.value
        if proven:
            return r[int].ok(0)
        full = execution_mode is c.Infra.PytestExecutionMode.FULL
        gate = {
            c.Infra.PytestExecutionMode.FULL: c.Infra.VERB_TEST_FULL,
            c.Infra.PytestExecutionMode.HARNESS: c.Infra.VERB_TEST_HARNESS,
        }.get(execution_mode, c.Infra.VERB_TEST)
        if full:
            u.Infra.gate_repeat_refuse(
                gate,
                params.repository_root,
                config.Infra.gate_admission.repeat.tests_full,
            )
        with u.Infra.gate_admitted(gate, params.repository_root, None) as ticket:
            completed = infra.workspace_tests(params, execution_mode=execution_mode)
        if completed.failure:
            u.Infra.gate_health_record(params.repository_root, "tests", success=False)
            return r[int].from_failure(completed)
        u.Infra.gate_health_record(params.repository_root, "tests", success=True)
        if completed.value:
            u.Cli.framework_exit(completed.value)
        if proof is not None:
            published = cls.publish_gate_proof(
                params.repository_root.expanduser().resolve(),
                proof,
                c.Infra.VERB_TEST,
            )
            if published.failure:
                return r[int].from_failure(published)
        if full:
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
        params: workspace.FlextInfraWorkspaceDetector,
    ) -> p.Result[str]:
        """Expose the detected profile's wire value through the CLI transport.

        Returns:
            The profile string or the unchanged detection failure.

        """
        return workspace.FlextInfraWorkspaceDetector.execute_command(params).map(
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
        proven = cls.gate_proven(
            root,
            inputs,
            c.Infra.VERB_CHECK,
            u.Infra.selected_check_gates(
                make, c.Infra.CheckGateSet.CHECK, phase=params.phase
            ),
        )
        if proven.failure:
            return r[bool].from_failure(proven)
        if proven.value:
            return r[bool].ok(value=True)
        spec = workspace.FlextInfraWorkspaceDetector.load_workspace_spec(
            root, inputs=inputs
        )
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
        # complete run then composes conform and documentation phases
        # whose owners carry their own native limits, so the route must not
        # inherit the largest single-gate budget as a total deadline: doing so
        # truncates a healthy complete run after the gates already passed.
        # A converging local check adds the declared ``converge`` budget to the
        # check gates' own.
        budget = (
            None
            if complete
            else u.Infra.gate_admission_check_budget(
                check.FlextInfraGateRegistry(
                    project_gates=make.project_check_gates
                ).check_budget_seconds(
                    make.check_gates_default,
                    (root, *(root / member.path for member in members)),
                ),
                grace,
                converge=converge,
            )
        )
        # A converging check writes the workspace, so its admission gate is a
        # mutating one and serializes with other mutating routes per workspace.
        admission_gate = u.Infra.gate_admission_check_gate(
            complete=complete, converge=converge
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
                else cls._check_admitted(params, root, inputs)
            )
        if complete and result.success:
            u.Infra.gate_repeat_record(ticket)
        # A workspace check proves every repository it covered, so each one's
        # heavy verbs (``make mod`` in a member) read this run's health.
        for covered in (root, *(root / member.path for member in members)):
            u.Infra.gate_health_record(covered, "check", success=result.success)
        if result.failure:
            return result
        published = cls.publish_gate_proof(
            root, inputs, c.Infra.VERB_CHECK, params.phase
        )
        return r[bool].from_failure(published) if published.failure else result

    @staticmethod
    def _converge(root: Path) -> p.Result[int]:
        """Run the private generation, repair and formatting convergence.

        The child ``make`` inherits the admitted ticket, so every route it
        starts runs inside the check's own queue slot. It runs under its own
        deadline (the declared ``converge`` budget plus the kill grace), so a
        complete check, which carries no route budget, still bounds it.

        Returns:
            The convergence exit status, or its original failure with the
            timeout or signal preserved.

        """
        outcome = u.Cli.run_raw(
            (c.Infra.MAKE, "-C", str(root), c.Infra.MAKE_TARGET_CONVERGE_ALL),
            cwd=root,
            timeout=(
                config.Infra.gate_admission.converge.budget_seconds
                + c.Infra.TIMEOUT_KILL_AFTER_SECONDS
            ),
            capture=False,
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
    ) -> p.Cli.ErasedCommandResult:
        """Run the admitted check validations under the armed budget.

        Returns:
            True once every validation passed, or the first failure.

        """
        make = inputs.spec.make
        complete = (
            params.phase == c.Infra.CheckPhase.COMPLETE
            and u.Infra.env_value(make.ci.variable) != make.ci.pre_commit_value
        )
        status = cls._captured_gate_status(params, inputs)
        if status.failure:
            return r[bool].from_failure(status)
        if status.value:
            u.Cli.framework_exit(status.value)
        if not complete:
            return r[bool].ok(value=True)
        conformed = infra.codegen_conform(
            m.Infra.CodegenConformRequest(
                root=root,
                scope=c.Infra.CodegenConformScope.SELF,
                mode=c.Infra.CodegenConformMode.CHECK,
            )
        )
        if conformed.failure:
            return r[bool].from_failure(conformed)
        for service in (docs.FlextInfraDocValidator, docs.FlextInfraDocAuditor):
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
            return check.FlextInfraGateRegistry(
                project_gates=inputs.spec.make.project_check_gates
            ).runtime_identity(
                gates,
                installed_identity=(
                    workspace.FlextInfraWorkspaceEnvironmentProvenance.installed_toolchain_identity()
                ),
            )

        return u.Infra.git_capture_gate(
            request,
            inputs=inputs,
            load_inputs=u.Infra.load_codegen_inputs,
            read_runtime_identity=runtime_identity,
        ).map(lambda report: report.process.raw_return_code)

    @staticmethod
    def _attestation_context(
        workspace_path: str,
    ) -> p.Result[p.Infra.WorkspaceRuntimeContext]:
        """Elect the runtime context for one attestation request.

        Returns:
            The elected runtime context or its first election failure.

        """
        return workspace.FlextInfraWorkspaceDetector.resolution_context(
            Path(workspace_path).expanduser().resolve()
        )

    @classmethod
    def _create_gate_attestation(
        cls,
        params: p.Infra.GateAttestationCreateRequest,
    ) -> p.Result[p.Infra.GateAttestationReport]:
        """Sign one original receipt without publishing repository state.

        Returns:
            The signed stage proof or the original verification failure.

        """
        context = cls._attestation_context(params.workspace)
        if context.failure:
            return r[p.Infra.GateAttestationReport].from_failure(context)
        return u.Infra.git_create_gate_attestation(params, context.value)

    @classmethod
    def _verify_gate_attestation(
        cls,
        params: p.Infra.GateAttestationVerifyRequest,
    ) -> p.Result[p.Infra.GateAttestationReport]:
        """Verify one signed stage proof against the elected live runtime.

        Returns:
            The verified stage proof or the original verification failure.

        """
        context = cls._attestation_context(params.workspace)
        if context.failure:
            return r[p.Infra.GateAttestationReport].from_failure(context)
        return u.Infra.git_verify_gate_attestation(params, context.value)

    @classmethod
    def _verify_tree_attestation(
        cls,
        params: p.Infra.GateTreeAttestationVerifyRequest,
    ) -> p.Result[p.Infra.GateTreeAttestationReport]:
        """Verify that signed proofs cover every required gate of one tree.

        Returns:
            One verified proof per gate, or every refusal reason.

        """
        context = cls._attestation_context(params.workspace)
        if context.failure:
            return r[p.Infra.GateTreeAttestationReport].from_failure(context)
        return u.Infra.git_verify_tree_attestation(params, context.value)

    @staticmethod
    def _signing_candidate(root: Path) -> p.Result[tuple[str, ...]]:
        """Read the declared signing trust with the tree under test and signer.

        Returns:
            The allowed-signers file, tree and signer principal; empty when no
            trust file is declared; or the first Git failure.

        """
        identity = u.Infra.git_signing_identity(m.Infra.GitRepoRequest(repo_root=root))
        if identity.failure:
            return r[tuple[str, ...]].from_failure(identity)
        allowed = identity.value.allowed_signers_path
        if allowed is None:
            return r[tuple[str, ...]].ok(())
        candidate = u.Infra.git_candidate_identity(root)
        if candidate.failure:
            return r[tuple[str, ...]].from_failure(candidate)
        return r[tuple[str, ...]].ok((str(allowed), *candidate.value))

    @classmethod
    def _tree_verdict(
        cls,
        root: Path,
        inputs: p.Infra.CodegenInputs,
        gate: str,
        inventory: Sequence[str],
    ) -> p.Result[tuple[p.Infra.GateTreeProofVerdict, ...]]:
        """Classify the tree's proofs under the CI or commit-hook token.

        Returns:
            One verdict; empty when the token or signing trust declares none
            to consult; or the first failure.

        """
        result_type = r[tuple[p.Infra.GateTreeProofVerdict, ...]]
        make = inputs.spec.make
        if u.Infra.env_value(make.ci.variable) not in {
            make.ci.value,
            make.ci.pre_commit_value,
        }:
            return result_type.ok(())
        trust = cls._signing_candidate(root)
        if trust.failure:
            return result_type.from_failure(trust)
        if not trust.value:
            return result_type.ok(())
        allowed, tree, _ = trust.value
        context = cls._attestation_context(str(root))
        if context.failure:
            return result_type.from_failure(context)
        return u.Infra.git_tree_proof_verdict(
            m.Infra.GateTreeAttestationVerifyRequest(
                workspace=str(root),
                allowed_signers=allowed,
                expected_gates=(gate,),
                revision=tree,
                required_inventory=tuple(inventory),
            ),
            context.value,
        ).map(lambda found: (found,))

    @classmethod
    def gate_proven(
        cls,
        root: Path,
        inputs: p.Infra.CodegenInputs,
        gate: str,
        inventory: Sequence[str] = (),
    ) -> p.Result[bool]:
        """Skip a CI or commit-hook gate whose exact tree already carries a proof.

        Only the CI and commit-hook tokens consult the signed tags. An absent
        proof, a proof that never requested the ``inventory`` gates the current
        token runs, or undeclared signing trust, means the gate must really
        run; a proof that exists but is refused fails the gate.

        Returns:
            True when signed tags prove the tree, False when the gate must run,
            or the verification failure.

        """
        verdict = cls._tree_verdict(root, inputs, gate, inventory)
        if verdict.failure:
            return r[bool].from_failure(verdict)
        if not verdict.value:
            return r[bool].ok(value=False)
        found = verdict.value[0]
        if found.state == c.Infra.GateTreeProofState.ABSENT:
            return r[bool].ok(value=False)
        if found.state == c.Infra.GateTreeProofState.REFUSED:
            return r[bool].fail(
                f"{gate}: tree {found.tree_sha} carries refused proofs: "
                + "; ".join(found.reasons)
            )
        u.Cli.info(
            f"{gate}: tree {found.tree_sha} already proven by "
            + ", ".join(item.tag for item in found.attestations)
        )
        return r[bool].ok(value=True)

    @staticmethod
    def _latest_bound_receipt(
        receipts: Sequence[Path],
        gate: str,
        tree: str,
        phase: c.Infra.CheckPhase | None,
    ) -> p.Result[tuple[Path, p.Infra.GateCommandEvidence]]:
        """Pick the newest receipt that binds this gate, tree and phase.

        Receipts of other trees or gates may predate the current schema, so
        identity is read first and only the ones that can bind are validated.

        Returns:
            The receipt with its evidence, or the reason none binds.

        """
        bound: list[tuple[Path, p.Infra.GateCommandEvidence]] = []
        unreadable: list[str] = []
        # Run directories are <timestamp>-<pid>: the name orders them.
        for path in sorted(receipts, key=lambda item: item.parent.name):
            raw = r.safe(path.read_bytes, exceptions=(OSError,))()
            parsed: p.Result[t.JsonValue] = (
                r[t.JsonValue].from_failure(raw)
                if raw.failure
                else u.Cli.json_loads(raw.value)
            )
            if parsed.failure:
                # An unreadable identity cannot bind this tree; keep it reported.
                unreadable.append(f"{path}: {parsed.error}")
                continue
            fields = u.Cli.json_as_mapping(parsed.value)
            if fields.get("gate") != gate or fields.get("tree_sha") != tree:
                continue
            checked = r.safe(
                m.Infra.GateCommandEvidence.model_validate_json,
                exceptions=(c.ValidationError,),
            )(raw.value)
            if checked.failure:
                return r[tuple[Path, p.Infra.GateCommandEvidence]].fail(
                    f"{path}: {checked.error}"
                )
            if phase is None or checked.value.intent.phase == phase:
                bound.append((path, checked.value))
        if not bound:
            skipped = (
                f"; unreadable receipts: {'; '.join(unreadable)}" if unreadable else ""
            )
            return r[tuple[Path, p.Infra.GateCommandEvidence]].fail(
                f"{gate}: no original receipt binds tree {tree} for this run{skipped}"
            )
        return r[tuple[Path, p.Infra.GateCommandEvidence]].ok(value=bound[-1])

    @classmethod
    def publish_gate_proof(
        cls,
        root: Path,
        inputs: p.Infra.CodegenInputs,
        gate: str,
        phase: c.Infra.CheckPhase | None = None,
    ) -> p.Result[bool]:
        """Sign the receipt of a passed local or commit-hook run for its tree.

        Declared signing trust is required to publish; without it the run keeps
        only its original receipt, as an offline producer always did. The
        receipt must bind the tree now under test and the phase that ran.

        Returns:
            True once the proof is published, False when signing is undeclared,
            or the first publication failure.

        """
        make = inputs.spec.make
        if u.Infra.env_value(make.ci.variable) == make.ci.value:
            return r[bool].ok(value=False)
        trust = cls._signing_candidate(root)
        if trust.failure:
            return r[bool].from_failure(trust)
        if not trust.value:
            return r[bool].ok(value=False)
        allowed, tree, signer = trust.value
        receipts = (root / make.gate_receipts_directory).rglob(
            c.Infra.GATE_ORIGINAL_RECEIPT_FILENAME
        )
        latest = cls._latest_bound_receipt(tuple(receipts), gate, tree, phase)
        if latest.failure:
            return r[bool].from_failure(latest)
        receipt, original = latest.value
        created = cls._create_gate_attestation(
            m.Infra.GateAttestationCreateRequest(
                workspace=str(root),
                signer=signer,
                gates=(gate,),
                receipt=receipt,
                allowed_signers=allowed,
                context_digest=original.context_digest,
                policy=original.policy,
                policy_digest=original.policy_digest,
            )
        )
        if created.failure:
            return r[bool].from_failure(created)
        u.Cli.info(f"{gate}: tree attested by {created.value.tag}")
        return r[bool].ok(value=True)

    @classmethod
    def _admit_gate_candidate(
        cls,
        params: p.Infra.GateCandidateAdmissionRequest,
    ) -> p.Result[p.Infra.GateCandidateAdmissionReport]:
        """Admit one exact candidate against a signed stage proof.

        Returns:
            The admission decision or the original verification failure.

        """
        context = cls._attestation_context(params.workspace)
        if context.failure:
            return r[p.Infra.GateCandidateAdmissionReport].from_failure(context)
        return u.Infra.git_admit_gate_candidate(params, context.value)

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
                name="create-gate-attestation",
                help_text="Sign one original receipt as an immutable stage proof",
                model_cls=m.Infra.GateAttestationCreateRequest,
                handler=cls._create_gate_attestation,
                success_formatter=cls._payload_json_formatter,
            ),
            m.Cli.ResultCommandRoute(
                name="verify-gate-attestation",
                help_text="Verify one signed stage proof against the live runtime",
                model_cls=m.Infra.GateAttestationVerifyRequest,
                handler=cls._verify_gate_attestation,
                success_formatter=cls._payload_json_formatter,
            ),
            m.Cli.ResultCommandRoute(
                name="verify-tree-attestation",
                help_text="Prove every required gate of one tree from signed tags",
                model_cls=m.Infra.GateTreeAttestationVerifyRequest,
                handler=cls._verify_tree_attestation,
                success_formatter=cls._payload_json_formatter,
            ),
            m.Cli.ResultCommandRoute(
                name="admit-gate-candidate",
                help_text="Admit an exact candidate against a signed stage proof",
                model_cls=m.Infra.GateCandidateAdmissionRequest,
                handler=cls._admit_gate_candidate,
                success_formatter=cls._payload_json_formatter,
            ),
            m.Cli.ResultCommandRoute(
                name=c.Infra.FLEET_GAPS_ROUTE_NAME,
                help_text=(
                    "Report every declared repository's hygiene gaps (dirty paths, "
                    "open PRs, unmerged branches, violation counts, standards "
                    "presence) and publish the receipt"
                ),
                model_cls=workspace.FlextInfraWorkspaceFleetGaps,
                handler=workspace.FlextInfraWorkspaceFleetGaps.execute_command,
                success_formatter=cls._payload_json_formatter,
            ),
            *u.Infra.result_routes((
                (
                    "authorize-environments",
                    "Authorize existing direnv projections in governed local checkouts",
                    m.Infra.WorkspaceRequest,
                    workspace.FlextInfraWorkspaceSetupIntegration.authorize_environments,
                    None,
                ),
                (
                    "install-hooks",
                    "Install or retire setup's managed local Git hook sections",
                    m.Infra.WorkspaceRequest,
                    workspace.FlextInfraWorkspaceSetupIntegration.install_hooks,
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
                    workspace.FlextInfraWorkspaceFlextEditable.execute_request,
                    None,
                ),
                (
                    "verify-environment",
                    "Verify live workspace editable provenance",
                    m.Infra.WorkspaceRequest,
                    workspace.FlextInfraWorkspaceEnvironmentProvenance.execute_request,
                    "workspace editable provenance verified",
                ),
                (
                    "verify-lock",
                    "Verify the committed uv.lock carries every referenced package",
                    m.Infra.WorkspaceRequest,
                    workspace.FlextInfraWorkspaceLockCompleteness.execute_request,
                    "lock completeness verified",
                ),
                (
                    "detect",
                    "Detect workspace or standalone mode",
                    workspace.FlextInfraWorkspaceDetector,
                    cls._detect_workspace,
                    None,
                ),
                (
                    "propagate",
                    "Publish this workspace's flext-infra to every member",
                    workspace.FlextInfraWorkspacePropagation,
                    infra.workspace_propagate,
                    None,
                ),
            )),
        )


__all__: list[str] = ["FlextInfraWorkspaceRoutes"]
