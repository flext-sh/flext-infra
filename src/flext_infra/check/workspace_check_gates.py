"""Gate execution methods for workspace checker.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import time
from collections.abc import Mapping, MutableMapping, MutableSequence, Sequence
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING

from flext_cli import cli

import flext_infra
from flext_infra import c, m, p, r, u
from flext_infra.check import FlextInfraWorkspaceCheckUnion

if TYPE_CHECKING:
    from flext_infra.check import FlextInfraGateRegistry
    from flext_infra.gates import FlextInfraGates


class FlextInfraWorkspaceCheckGates(FlextInfraWorkspaceCheckUnion):
    """Workspace check gates orchestration."""

    _repository_root: Path
    _registry: FlextInfraGateRegistry
    _default_reports_dir: Path

    def _run_single_project(
        self,
        target: p.Infra.CheckProjectTarget,
        resolved_gates: Sequence[str],
        ctx: p.Infra.GateContext,
        previous: p.Infra.ProjectResult | None = None,
    ) -> p.Infra.ProjectResult:
        """Check one project after the loop has validated its target.

        Returns:
            The resulting ``m.Infra.ProjectResult``.

        """
        project_dir = target.path
        project_ctx = self._isolate_context(ctx, target)
        _ = u.Cli.ensure_dir(project_ctx.reports_dir)
        start = time.monotonic()
        project_result = self._check_project_with_ctx(
            project_dir,
            resolved_gates,
            project_ctx,
            previous,
        )
        elapsed = time.monotonic() - start
        u.Cli.status(
            c.Infra.VERB_CHECK,
            target.name,
            result=project_result.passed,
            elapsed=elapsed,
        )
        return project_result

    def _run_prerequisite_checks(
        self,
        projects: Sequence[p.Infra.CheckProjectTarget],
        gates: Sequence[str],
        ctx: p.Infra.GateContext,
    ) -> p.Infra.LoopOutcome:
        """Use the native bounded signal wave for independent read-only checks.

        Returns:
            Every project's native prerequisite executions and elapsed time.

        """
        started = time.monotonic()
        contexts = {
            target.path: self._isolate_context(ctx, target) for target in projects
        }
        results: dict[Path, p.Infra.ProjectResult] = {
            target.path: m.Infra.ProjectResult(project=target.name)
            for target in projects
        }
        sinks: dict[Path, MutableMapping[str, p.Infra.GateExecution]] = {
            target.path: {} for target in projects
        }
        for project_ctx in contexts.values():
            u.Cli.ensure_dir(project_ctx.reports_dir).unwrap()
        u.Cli.info(f"check: prerequisite planning start projects={len(projects)}")
        jobs_by_gate: dict[
            str, list[tuple[p.Infra.CheckProjectTarget, FlextInfraGates]]
        ] = {}
        for target in projects:
            requested = tuple(
                gate_id
                for gate_id in gates
                if ctx.selected_files or gate_id in target.applicable_gates
            )
            for gate in self._gate_instances(requested, mutating=False):
                jobs_by_gate.setdefault(gate.gate_id, []).append((target, gate))
        u.Cli.info(f"check: prerequisite planning complete gates={len(jobs_by_gate)}")
        for gate_id in gates:
            jobs = tuple(jobs_by_gate.get(gate_id, ()))
            if not jobs:
                continue
            u.Cli.info(
                f"check: prerequisite wave start gate={gate_id} jobs={len(jobs)}"
            )
            width = u.Infra.pool_width(
                self._prerequisite_parallelism(gate_id, len(jobs))
            )
            share = u.Infra.worker_share(width)
            outcomes = u.Cli.run_in_signal_wave(
                tuple(
                    partial(
                        self._run_gate_stage,
                        gate,
                        target.path,
                        contexts[target.path].model_copy(
                            update={"parallel_share": share}
                        ),
                        sinks[target.path],
                    )
                    for target, gate in jobs
                ),
                max_workers=u.Infra.pool_width(width),
            )
            u.Cli.info(f"check: prerequisite wave complete gate={gate_id}")
            for (target, gate), outcome in zip(jobs, outcomes, strict=True):
                execution = sinks[target.path][gate.gate_id]
                results[target.path] = results[target.path].model_copy(
                    update={
                        "gates": {**results[target.path].gates, gate.gate_id: execution}
                    }
                )
                if execution.result.passed:
                    outcome.unwrap()
                self._report_gate_execution(gate.gate_id, execution)
                if ctx.check_progress is not None:
                    ctx.check_progress(target.path, results[target.path])
        return m.Infra.LoopOutcome.model_validate({
            "results": tuple(results.values()),
            "failed": sum(
                any(not execution.result.passed for execution in result.gates.values())
                for result in results.values()
            ),
            "total_elapsed": time.monotonic() - started,
        })

    def _run_project_phase(
        self,
        projects: Sequence[p.Infra.CheckProjectTarget],
        resolved_gates: Sequence[str],
        ctx: p.Infra.GateContext,
        *,
        fail_fast: bool,
        previous: p.Infra.LoopOutcome | None = None,
    ) -> p.Infra.LoopOutcome:
        """Execute gate checks across projects, collecting results and timing.

        Retain the interrupted project's result before stopping the invocation.
        Ordinary failed verdicts keep the caller's fail-fast policy.

        Returns:
            The resulting ``m.Infra.LoopOutcome``.

        """
        # Projects are keyed by exact root: equal basenames stay distinct.
        # A previous phase ran the same ordered targets to completion.
        results: MutableMapping[Path, p.Infra.ProjectResult] = (
            {}
            if previous is None
            else dict(
                zip(
                    (target.path for target in projects),
                    previous.results,
                    strict=True,
                )
            )
        )
        total = len(projects)
        failed = 0
        loop_start = time.monotonic()
        union_gates = self._union_gate_ids(projects, resolved_gates, ctx)
        union_executions = self._run_union_gates(projects, union_gates, ctx)
        project_gates = tuple(
            gate_id for gate_id in resolved_gates if gate_id not in union_gates
        )
        for index, target in enumerate(projects, 1):
            u.Cli.progress(index, total, target.name, c.Infra.VERB_CHECK)
            project_result = self._run_single_project(
                target,
                tuple(
                    gate_id
                    for gate_id in project_gates
                    if ctx.selected_files or gate_id in target.applicable_gates
                ),
                ctx,
                results.get(target.path),
            )
            if union_gates:
                project_result = self._merged_union_result(
                    project_result,
                    (
                        *project_result.gates,
                        *(
                            gate_id
                            for gate_id in resolved_gates
                            if gate_id not in project_result.gates
                        ),
                    ),
                    {
                        gate_id: executions[target.path]
                        for gate_id, executions in union_executions.items()
                        if target.path in executions
                    },
                )
            results[target.path] = project_result
            if not project_result.gates and ctx.check_progress is not None:
                ctx.check_progress(target.path, project_result)
            project_failed = any(
                not execution.result.passed
                for execution in project_result.gates.values()
            )
            if project_failed:
                failed += 1
            if any(
                execution.interrupted for execution in project_result.gates.values()
            ) or (project_failed and fail_fast):
                break
        return m.Infra.LoopOutcome.model_validate({
            "results": tuple(results.values()),
            "failed": failed,
            "total_elapsed": (
                time.monotonic()
                - loop_start
                + (0.0 if previous is None else previous.total_elapsed)
            ),
        })

    @staticmethod
    def _gate_parallelism(stage_count: int, requested: int | None = None) -> int:
        """Bound concurrent read-only gates by the execution budget.

        Each concurrent gate may host one whole-program checker, so the budget
        memory divided by the memory reserved for one such gate, the budget CPU
        and ``max_parallel`` cap the concurrency.

        Returns:
            The number of gates that may run at once, at least one.

        """
        return u.Infra.pool_width(
            stage_count if requested is None else requested,
            items=stage_count,
            per_worker_gib=c.Infra.GATE_MEMORY_RESERVATION_BYTES
            // c.Infra.BYTES_PER_GIB,
        )

    @staticmethod
    def _prerequisite_parallelism(gate_id: str, stage_count: int) -> int:
        """Elect gate-aware concurrency without reducing admission coverage.

        Returns:
            The worker count for the gate's complete project wave.

        """
        if gate_id == c.Infra.PYREFLY:
            return FlextInfraWorkspaceCheckGates._gate_parallelism(
                stage_count,
                (
                    flext_infra.config
                ).Infra.codegen.make.check_prerequisite_pyrefly_workers,
            )
        return FlextInfraWorkspaceCheckGates._gate_parallelism(stage_count)

    def _gate_ctx(self, reports_dir: Path | None = None) -> p.Infra.GateContext:
        """Gate ctx.

        Returns:
            The resulting ``m.Infra.GateContext``.

        """
        return m.Infra.GateContext(
            repository_root=self._repository_root,
            reports_dir=reports_dir or self._default_reports_dir,
        )

    def _run_gate(
        self,
        gate_id: str,
        project_dir: Path,
        reports_dir: Path | None = None,
        *,
        ctx: p.Infra.GateContext | None = None,
    ) -> p.Infra.GateExecution:
        """Run gate.

        Returns:
            The resulting ``m.Infra.GateExecution``.

        """
        gate = self._registry.create(gate_id, self._repository_root)
        if gate is None:
            gate_ctx = ctx or self._gate_ctx(reports_dir)
            message = f"{gate_id} gate not registered"
            receipt = gate_ctx.reports_dir / (
                f"{gate_id}{flext_infra.config.Infra.tooling.raw_check_receipt_suffix}"
            )
            u.Cli.atomic_write_text_file(
                receipt, message, durability=c.Cli.WriteDurability.SCRATCH
            ).unwrap()
            return m.Infra.GateExecution(
                result=m.Infra.GateResult(
                    gate=gate_id,
                    project=project_dir.name,
                    passed=False,
                    errors=[message],
                    duration=0.0,
                ),
                issues=(),
                raw_output=message,
                raw_receipt=receipt,
                outcome=c.Infra.ToolOutcome.ERROR,
            )
        return gate.check(project_dir, ctx or self._gate_ctx(reports_dir))

    def _check_project_with_ctx(
        self,
        project_dir: Path,
        gates: Sequence[str],
        ctx: p.Infra.GateContext,
        previous: p.Infra.ProjectResult | None = None,
    ) -> p.Infra.ProjectResult:
        """Run gates for one project and retain every executed gate in order.

        Read-only gates share no mutable state, so they run concurrently
        through the public CLI pipeline inside one process signal wave,
        bounded by the memory reserved per whole-program checker. Repairs
        share mutable files and keep their declared serial order and locks;
        an explicit fail-fast run stays serial so it can stop at the first
        failure. Every operation retains its verdict and receipt, reported in
        declared order.

        Returns:
            The resulting ``m.Infra.ProjectResult``.

        """
        result: p.Infra.ProjectResult = (
            m.Infra.ProjectResult(project=project_dir.name)
            if previous is None
            else previous
        )
        mutating = ctx.apply_fixes and not ctx.check_only
        executions: MutableMapping[str, p.Infra.GateExecution] = {}
        instances = self._gate_instances(gates, mutating=mutating)
        concurrent = (
            self._run_concurrent_stages(instances, project_dir, ctx, executions)
            if not mutating and not ctx.fail_fast and len(instances) > 1
            else {}
        )
        for gate_instance in instances:
            gate_id = gate_instance.gate_id
            pipeline_result = (
                concurrent[gate_id]
                if gate_id in concurrent
                else self._run_gate_stage(
                    gate_instance, project_dir, ctx, executions, ctx.signal_wave
                )
            )
            execution = executions[gate_id]
            if execution.result.passed:
                pipeline_result.unwrap()
            result = result.model_copy(
                update={"gates": {**result.gates, gate_id: execution}}
            )
            if ctx.check_progress is not None:
                ctx.check_progress(project_dir, result)
            self._report_gate_execution(gate_id, execution)
            # A concurrent wave already ran every gate: each one is reported.
            if not concurrent and (
                execution.interrupted or (not execution.result.passed and ctx.fail_fast)
            ):
                break
        return result

    def _gate_instances(
        self,
        gates: Sequence[str],
        *,
        mutating: bool,
    ) -> Sequence[FlextInfraGates]:
        """Create every requested gate before any of them runs.

        Returns:
            The gate instances, in requested order.

        Raises:
            ValueError: If a gate is unregistered or a selected repair is unsupported.

        """
        instances: MutableSequence[FlextInfraGates] = []
        for gate_id in gates:
            gate_instance = self._registry.create(gate_id, self._repository_root)
            if gate_instance is None:
                msg = f"{gate_id} gate not registered"
                raise ValueError(msg)
            if mutating and not gate_instance.can_fix:
                msg = f"Gate {gate_id} does not support repair"
                raise ValueError(msg)
            instances.append(gate_instance)
        return instances

    def _run_concurrent_stages(
        self,
        instances: Sequence[FlextInfraGates],
        project_dir: Path,
        ctx: p.Infra.GateContext,
        executions: MutableMapping[str, p.Infra.GateExecution],
    ) -> Mapping[str, p.Result[p.Cli.PipelineResult]]:
        """Run read-only gate stages concurrently in one signal wave.

        The main thread owns operator-signal forwarding; each stage receives
        the wave, so its child process groups subscribe to it. The first
        stage exception escapes in declared order.

        Returns:
            Every stage's pipeline result by gate id.

        """
        width = u.Infra.pool_width(self._gate_parallelism(len(instances)))
        shared = ctx.model_copy(update={"parallel_share": u.Infra.worker_share(width)})
        waved = u.Cli.run_in_signal_wave(
            tuple(
                partial(
                    self._run_gate_stage, gate_instance, project_dir, shared, executions
                )
                for gate_instance in instances
            ),
            max_workers=u.Infra.pool_width(width),
        )
        return {
            gate_instance.gate_id: stage_result
            for gate_instance, stage_result in zip(instances, waved, strict=True)
        }

    @staticmethod
    def _report_gate_execution(gate_id: str, execution: p.Infra.GateExecution) -> None:
        """Report one gate's verdict and, when it is not clean, its receipt."""
        u.Cli.gate_result(
            gate_id,
            execution.finding_count,
            passed=execution.result.passed,
            elapsed=execution.result.duration,
        )
        if (
            execution.issues or not execution.result.passed
        ) and execution.raw_receipt is not None:
            # ToolOutcome is a StrEnum (or a plain str at raw edges): the
            # f-string renders the value without a .value attribute access.
            u.Cli.info(
                f"{gate_id}: {execution.outcome}; "
                f"Native output receipt: {execution.raw_receipt}",
            )

    # ------------------------------------------------------------------
    # Pipeline stage helpers
    # ------------------------------------------------------------------

    def _run_gate_stage(
        self,
        gate_instance: FlextInfraGates,
        project_dir: Path,
        ctx: p.Infra.GateContext,
        executions: MutableMapping[str, p.Infra.GateExecution],
        signal_wave: p.Cli.SignalWave | None,
    ) -> p.Result[p.Cli.PipelineResult]:
        """Run one gate stage through the public CLI pipeline.

        A stage run inside a concurrent wave receives that wave, so its child
        process groups subscribe to the main thread's signal forwarding.

        Returns:
            The stage's pipeline result.

        """
        stage = m.Cli.PipelineStageSpec(
            stage_id=gate_instance.gate_id,
            handler=self._make_gate_handler(
                gate_instance,
                project_dir,
                ctx.model_copy(update={"signal_wave": signal_wave}),
                executions,
            ),
        )
        return cli.pipeline(
            (stage,),
            context=m.Cli.PipelineStageContext(repository_root=project_dir),
        )

    def _make_gate_handler(
        self,
        gate_instance: FlextInfraGates,
        project_dir: Path,
        ctx: p.Infra.GateContext,
        gates_sink: MutableMapping[str, p.Infra.GateExecution],
    ) -> p.Cli.PipelineStage:
        """Build a pipeline stage handler that executes a single gate.

        The handler only records the GateExecution into *gates_sink*; reporting
        happens after the individual stage, in declared gate order.

        Returns:
            The resulting ``p.Cli.PipelineStage``.

        """
        gate_id = gate_instance.gate_id
        project_name = project_dir.name

        def _handler(
            _pipeline_ctx: p.Cli.PipelineStageContext,
            /,
        ) -> p.Result[p.Cli.PipelineStageResult]:
            """Run the gate and record its execution in the sink.

            Returns:
                The resulting ``p.Result[p.Cli.PipelineStageResult]``.

            """
            del _pipeline_ctx
            gate_ctx = ctx.model_copy()
            execution = self._execute_gate(gate_instance, project_dir, gate_ctx)
            gates_sink[gate_id] = execution
            u.Cli.info(
                f"gate_executed project={project_name} gate={gate_id} "
                f"passed={execution.result.passed} "
                f"elapsed={execution.result.duration}"
            )
            if not execution.result.passed:
                return r[p.Cli.PipelineStageResult].fail(
                    f"{gate_id} failed for {project_name} "
                    f"with {len(execution.issues)} findings",
                )
            return r[p.Cli.PipelineStageResult].ok(
                m.Cli.PipelineStageResult(
                    stage_id=gate_id,
                    status=c.Cli.PipelineStageStatus.OK,
                    output={"findings": execution.finding_count},
                ),
            )

        return _handler

    @staticmethod
    def _execute_gate(
        gate_instance: FlextInfraGates,
        project_dir: Path,
        ctx: p.Infra.GateContext,
    ) -> p.Infra.GateExecution:
        """Dispatch exactly the requested repair or read-only operation.

        A gate without a repair contract cannot substitute a read-only check.

        Returns:
            The resulting ``m.Infra.GateExecution``.

        Raises:
            ValueError: If a repair selects a gate without a repair contract.

        """
        if ctx.apply_fixes and not ctx.check_only:
            if not gate_instance.can_fix:
                msg = f"Gate {gate_instance.gate_id} does not support repair"
                raise ValueError(msg)
            return gate_instance.fix(project_dir, ctx)
        if ctx.selected_files:
            return gate_instance.check_files(ctx.selected_files, project_dir, ctx)
        return gate_instance.check(project_dir, ctx)


__all__: list[str] = ["FlextInfraWorkspaceCheckGates"]
