"""Orchestrate the workspace check.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from flext_infra import c, config, infra, m, p, r, u
from flext_infra.check import FlextInfraGateRegistry
from flext_infra.docs import FlextInfraDocAuditor, FlextInfraDocValidator
from flext_infra.services._workspace import FlextInfraWorkspaceGateCapture
from flext_infra.workspace import FlextInfraWorkspaceLockCompleteness


class FlextInfraWorkspaceCheck:
    """Orchestrate the workspace check."""

    @classmethod
    def check(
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
        spec = u.Infra.load_workspace_spec(root, inputs=inputs)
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
        status = FlextInfraWorkspaceGateCapture.captured_gate_status(params, inputs)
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


__all__: list[str] = ["FlextInfraWorkspaceCheck"]
