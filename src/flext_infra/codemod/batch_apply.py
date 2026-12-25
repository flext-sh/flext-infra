"""Fix-forward joint phase application for ``make mod``.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Mapping, MutableMapping, Sequence
from contextlib import closing
from pathlib import Path
from typing import override

from flext_infra import c, m, p, r, s, t, u
from flext_infra.codegen import FlextInfraStagedPackage
from flext_infra.codemod import (
    FlextInfraCodemodAmbiguousLiterals,
    FlextInfraCodemodSemanticApply,
    FlextInfraModTextGateEngine,
)
from flext_infra.codemod.loop import FlextInfraCodemodLoopPhaseImportNormalization
from flext_infra.refactor import FlextInfraRefactorCensus


class FlextInfraCodemodBatchApply(s[t.Cli.ResultValue]):
    """Apply guarded rewrites and retain accepted progress for fix-forward."""

    workspace_factory: Callable[[Path, Path | None], p.Infra.RopeWorkspaceDsl] = (
        m.Field(exclude=True, description="Injected candidate Rope workspace factory")
    )

    source_preview: t.Port[p.Infra.SourcePreview] = m.Field(
        exclude=True,
        description="Injected authenticated source preview capability",
    )
    rename_runner: t.Port[p.Infra.RenameCampaignRunner] = m.Field(
        exclude=True,
        description="Injected CSV campaign execution port",
    )
    progress: t.Port[p.Infra.ModProgress] = m.Field(
        exclude=True,
        description="Injected mod progress transport port",
    )
    rope: t.Port[p.Infra.RopeWorkspaceDsl] = m.Field(
        exclude=True,
        description="Injected Rope workspace port",
    )
    rename_inputs: tuple[t.Port[p.Infra.ApplyRenamesInput], ...] = m.Field(
        exclude=True,
        default=(),
        description="Typed declared CSV campaigns",
    )
    phase_callbacks: tuple[t.Port[p.Infra.ModLoopPlanner], ...] = m.Field(
        exclude=True,
        default=(),
        description=(
            "Injected repair phases the loop invokes as callbacks between the"
            " semantic and text phases (namespace relocations, accessor"
            " renames)"
        ),
    )
    artifact_planner: (
        Callable[
            [Path, p.Infra.SemanticSourcePlan],
            p.Result[tuple[p.Infra.CodegenFilePlan, ...]],
        ]
        | None
    ) = m.Field(
        default=None,
        exclude=True,
        description="Injected source-artifact planning after final phase composition",
    )
    consumer_roots: tuple[Path, ...] = m.Field(
        default=(),
        description=(
            "Explicit read scopes; not additional syntax targets."
            " Their readers receive the rewrite of each moved reference"
        ),
    )
    rename_plan: Path | None = m.Field(
        default=None,
        description="Optional native candidate composed before publication",
    )
    _quarantine: dict[Path, p.Infra.ModModuleQuarantine] = m.PrivateAttr(
        default_factory=dict
    )
    _excluded: dict[str, p.Infra.ModQuarantineExclusion] = m.PrivateAttr(
        default_factory=dict
    )

    @override
    def execute(self) -> p.Result[t.Cli.ResultValue]:
        """Inspect or apply the joint phase cascade with visible phases.

        Returns:
            The resulting ``p.Result[t.Cli.ResultValue]``.

        """
        validated = u.Infra.validate_consumer_roots(self.consumer_roots)
        if validated.failure:
            return r[t.Cli.ResultValue].from_failure(validated)
        return FlextInfraCodemodAmbiguousLiterals(
            self.repository_root, self.progress
        ).run(
            self.rope,
            self._execute_dry_run if self.effective_dry_run else self._execute_apply,
        )

    def _execute_dry_run(self) -> p.Result[t.Cli.ResultValue]:
        """Report every pending effect without applying any phase.

        Returns:
            The inspection verdict over the joint phase cascade.

        """
        seed_renames = r[int].ok(value=0)
        preview = self._advance_phases(
            self.repository_root,
            self.rope,
            start_state=FlextInfraCodemodSemanticApply.source_fingerprint(
                self.repository_root
            ),
            text_precondition_pending=True,
            publish=False,
        ).flat_map(self._completed_preview)
        if preview.failure:
            return r[t.Cli.ResultValue].from_failure(preview)
        candidate = preview.value.pending
        for path in candidate:
            self.progress.emit_pending(path)
        if self.rename_plan is None:
            seed_renames = self._preview_module_names()
            if seed_renames.failure:
                return r[t.Cli.ResultValue].from_failure(seed_renames)
        text_pending, findings = self._catalog_verdicts(validate_receipts=True)
        pending_count = (
            text_pending.findings + seed_renames.value + len(findings) + len(candidate)
        )
        renames_pending = self._pending_renames()
        if renames_pending.failure:
            return r[t.Cli.ResultValue].from_failure(renames_pending)
        if pending_count or renames_pending.value:
            return r[t.Cli.ResultValue].fail(
                f"{text_pending.findings} pending sed-by-list finding(s) "
                f"({text_pending.actionable} actionable), "
                f"{len(candidate)} pending semantic publication(s), "
                f"{seed_renames.value} pending module rename(s), "
                f"{len(findings)} import-law finding(s) and "
                f"{renames_pending.value} pending CSV-rename occurrence(s)",
                error_data={"text": text_pending.model_dump(mode="json")},
            )
        self.progress.emit("mod: no pending semantic, sed-by-list or rename fixes")
        return r[t.Cli.ResultValue].ok(value=True)

    @staticmethod
    def _completed_preview(
        advance: p.Infra.ModPhaseAdvance,
    ) -> p.Result[p.Infra.ModPhaseAdvance]:
        """Refuse a voided iteration: its empty candidate proves nothing.

        Apply plans a voided iteration again; an inspection reports its cause.

        Returns:
            The completed iteration, or the modules or the sources that voided it.

        """
        outcome = r[p.Infra.ModPhaseAdvance]
        if advance.quarantined:
            causes = "; ".join(
                f"{module.path} failed its own planning: {module.cause}"
                for module in advance.quarantined
            )
            return outcome.fail(
                f"mod: later phases were not inspected: {causes}",
                error_code=advance.quarantined[0].error_code,
            )
        if advance.drifted:
            return outcome.fail(
                f"mod: {', '.join(map(str, advance.drifted))} changed while the "
                "inspection planned; run it again"
            )
        return outcome.ok(advance)

    def _execute_apply(self) -> p.Result[t.Cli.ResultValue]:
        """Converge semantic, callback and text phases over one source state.

        Returns:
            The resulting ``p.Result[t.Cli.ResultValue]``.

        """
        self._quarantine.clear()
        self._excluded.clear()
        result = self._converge(self.repository_root, text_precondition_pending=True)
        if result.failure:
            return result
        self.progress.emit("mod: verify the workspace constants census")
        census_runner = FlextInfraRefactorCensus(
            workspace_factory=self.workspace_factory,
            source_preview=self.source_preview,
            repository_root=self.repository_root,
            apply_changes=False,
            options=m.Infra.CensusOptions(
                families=("c",),
                rules=(
                    c.Infra.CensusRule.CONSTANT_CONSUMERS,
                    c.Infra.CensusRule.DUPLICATE,
                    c.Infra.CensusRule.WRONG_TIER,
                ),
            ),
        )
        census = census_runner.build_report()
        self.progress.emit(
            "mod: constants census "
            f"projects={len(census.projects)} "
            f"objects={census.total_objects} "
            f"violations={census.total_violations} "
            f"rewritten_files={census.constant_consumer_files} "
            f"rewritten_bindings={census.constant_consumer_bindings}",
        )
        if census.total_violations:
            return r[t.Cli.ResultValue].fail(
                "\n".join((
                    (
                        f"mod: constants census retains {census.total_violations}"
                        " violation(s)"
                    ),
                    *(
                        (
                            f"{found.file_path}:{found.line}: {found.kind}: "
                            f"{found.description}"
                        )
                        for project in census.projects
                        for found in project.violations
                    ),
                ))
            )
        return result

    @staticmethod
    def _capture_inputs(
        root: Path, inputs: MutableMapping[Path, p.Cli.AtomicFileState]
    ) -> tuple[Path, ...]:
        """Authenticate every governed target before planning the iteration.

        A source another actor changed or removed after the seed capture is
        external drift of this iteration, never a defect of the run.

        Returns:
            Every seeded input whose current disk state differs from its capture.

        """
        drifted: list[Path] = []
        for target in u.Infra.governed_scan_targets(root):
            path = root / target
            paths = (
                u.Infra.iter_directory_python_files(path, repository_root=root)
                if path.is_dir()
                else (path,)
            )
            for source in paths:
                resolved = source.resolve()
                captured = u.Cli.atomic_read_binary_file_state(source).unwrap()
                if captured.content is None and resolved not in inputs:
                    continue
                if inputs.setdefault(resolved, captured) != captured:
                    drifted.append(resolved)
        return tuple(drifted)

    @staticmethod
    def _drifted(states: Sequence[p.Cli.AtomicFileState]) -> tuple[Path, ...]:
        """Observe which captured states another actor changed on disk.

        Returns:
            Every captured path whose current physical state differs.

        """
        return tuple(
            dict.fromkeys(
                Path(state.path)
                for state in states
                if u.Cli.atomic_read_binary_file_state(state.path).unwrap() != state
            )
        )

    @staticmethod
    def _atomic_drift_path(failure: p.FailureLike) -> Path | None:
        """Name the destination a rejected atomic publication observed changed.

        The atomic writer rejects the whole batch when a destination no longer
        matches the state its plan captured; since that plan wrote nothing, the
        rejection itself is the observation of another actor's write.

        Returns:
            The named destination, or ``None`` when the failure is not one.

        """
        prefix = c.Infra.ATOMIC_SOURCE_DRIFT_PREFIX
        message = failure.error or ""
        if not message.startswith(prefix):
            return None
        named = message.removeprefix(prefix).split(";", 1)[0].strip()
        return Path(named) if named else None

    def _emit_drift(self, scope: str, drifted: Sequence[Path]) -> None:
        """Name every externally changed path whose candidate was discarded."""
        for path in drifted:
            self.progress.emit(
                f"mod: {scope} observed external change: {path}; "
                "the apply loop re-authenticates it before any effect"
            )

    def _plan_text_phase(
        self,
        root: Path,
        candidate: p.Infra.SemanticSourcePlan,
        *,
        text_precondition_pending: bool,
    ) -> p.Result[p.Infra.SemanticSourcePlan]:
        """Compose declared text effects over the current staged view.

        Returns:
            The staged view carrying the text effects.

        """
        sources = dict(
            u.Infra.candidate_python_sources(
                candidate.candidate, candidate.candidate.inputs
            )
        )
        for path, source in candidate.candidate.updates.items():
            if source is None:
                sources.pop(path, None)
            else:
                sources[path] = source
        for path in self._quarantine:
            sources.pop(path, None)
        planned = FlextInfraModTextGateEngine.plan(
            root,
            sources=sources,
            validate_receipts=text_precondition_pending,
        )
        if planned.failure:
            return r[p.Infra.SemanticSourcePlan].from_failure(planned)
        return FlextInfraCodemodSemanticApply.compose_candidate(
            candidate, planned.value[1]
        )

    def _apply_renames(
        self,
    ) -> p.Result[tuple[p.Cli.AtomicFileState, ...]]:
        """Apply every declared CSV rename campaign in declared order.

        Returns:
            The latest authenticated state of every published campaign path.

        """
        published: dict[Path, p.Cli.AtomicFileState] = {}
        for rename_params in self.rename_inputs:
            renamed = self.rename_runner.run(rename_params)
            if renamed.failure:
                return r[tuple[p.Cli.AtomicFileState, ...]].from_failure(renamed)
            published.update({
                state.path: state for state in renamed.value.published_states
            })
            self.progress.emit_rename(renamed.value)
        return r[tuple[p.Cli.AtomicFileState, ...]].ok(tuple(published.values()))

    @override
    def _advance_phases(
        self,
        root: Path,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        *,
        start_state: tuple[tuple[str, str], ...],
        text_precondition_pending: bool,
        publish: bool = True,
    ) -> p.Result[p.Infra.ModPhaseAdvance]:
        """Run the semantic, callback, text, and rename phases once.

        The iteration captures its inputs from the current disk state and
        rebuilds its planning graph from them. A captured input another actor
        changes before publication voids only this iteration's candidate;
        nothing of it is published. A planning failure attributed to source
        modules voids the candidate and names them all for quarantine.

        Returns:
            The fingerprint states the fixed-point check must observe, or the
            discarded iteration's drift or quarantine, or the first
            unattributed failure.

        """
        # ``start_state`` is the caller's fingerprint of the current sources:
        # hashing the whole governed inventory again here would observe the
        # same unchanged sources a second time.
        voided = m.Infra.ModPhaseAdvance(phase_states=(start_state,))
        seeded = self._phase_seed(root, rope_workspace)
        if seeded.failure:
            return self._attributed(seeded, voided)
        self.progress.emit("mod: captured the source campaign seed")
        inputs: MutableMapping[Path, p.Cli.AtomicFileState] = {
            state.path: state for state in seeded.value.candidate.inputs
        }
        # The candidate is linearized at the seed capture; a source another
        # session changed since is guarded by the destination compare-and-swap
        # at publication, never by voiding the whole iteration here.
        self._capture_inputs(root, inputs)
        planned = self._plan_iteration(
            root,
            (seeded.value, inputs),
            text_precondition_pending=text_precondition_pending,
        )
        if planned.failure:
            return self._attributed(planned, voided, tuple(inputs.values()))
        self.progress.emit("mod: planned the joint iteration candidate")
        return self._publish_iteration(
            root,
            rope_workspace,
            (planned.value, (*inputs.values(), *planned.value.candidate.inputs)),
            voided,
            publish=publish,
        )

    def _plan_iteration(
        self,
        root: Path,
        captured: tuple[
            p.Infra.SemanticSourcePlan,
            MutableMapping[Path, p.Cli.AtomicFileState],
        ],
        *,
        text_precondition_pending: bool,
    ) -> p.Result[p.Infra.SemanticSourcePlan]:
        """Compose every phase's effects inside one fresh planning graph.

        Returns:
            The publication candidate without quarantined effects, or the
            first planning failure.

        """
        seed, _inputs = captured
        filtered_seed = self._without_quarantined(seed)
        if filtered_seed.failure:
            return filtered_seed
        seed = filtered_seed.value
        with FlextInfraCodemodSemanticApply.planning_workspace(
            root, seed, self._candidate_sources(seed.candidate)
        ) as graph:
            # Contract normalization admits model envelopes through the
            # composition-owned checker, which the planning graph must carry.
            graph.model_envelope_checker = self.rope.model_envelope_checker
            graph.ambiguous_literal_recorder = self.rope.ambiguous_literal_recorder
            prepared = self._prepare_phase_seed(
                root,
                seed,
                graph,
                text_precondition_pending=text_precondition_pending,
            )
            if prepared.failure:
                return prepared
            semantic = self._plan_semantic_phase(root, prepared.value, graph)
            if semantic.failure:
                return semantic
            publication = self._plan_publication_candidate(root, semantic.value, graph)
        return publication.flat_map(self._without_quarantined)

    def _publish_iteration(
        self,
        root: Path,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        planned: tuple[p.Infra.SemanticSourcePlan, Sequence[p.Cli.AtomicFileState]],
        voided: p.Infra.ModPhaseAdvance,
        *,
        publish: bool,
    ) -> p.Result[p.Infra.ModPhaseAdvance]:
        """Publish one candidate, voiding it only when a destination drifted.

        Concurrent sessions write the shared checkout. The candidate is linearized
        at its capture: a change another actor makes to an input the candidate
        does not write never voids it, because the publisher's compare-and-swap
        guards exactly the destinations. Only a drifted destination is new
        input for this iteration.

        Returns:
            The finished iteration, the voided iteration naming its drift or
            quarantine, or the first unattributed publication failure.

        """
        candidate, observed = planned
        publication_plans = tuple(
            FlextInfraCodemodSemanticApply.planning_file_plans(
                root, candidate.candidate, {}
            )
        )
        destinations = frozenset(plan.path.resolve() for plan in publication_plans)
        captured = tuple(
            state for state in observed if Path(state.path).resolve() in destinations
        )
        drifted = self._drifted(captured)
        if drifted:
            return r[p.Infra.ModPhaseAdvance].ok(
                voided.model_copy(update={"drifted": drifted})
            )
        accepted = (
            FlextInfraCodemodSemanticApply.publish_candidate(
                root, candidate, publish=publish
            )
            if destinations
            else r[tuple[Path, ...]].ok(())
        )
        if accepted.failure:
            # The publisher's compare-and-swap rejects the whole batch; only an
            # observed external change makes that rejection new input. A
            # failure after its own writes is never drift.
            if (accepted.error_data or {}).get(c.Infra.MOD_WRITTEN_FILES_KEY):
                return r[p.Infra.ModPhaseAdvance].from_failure(accepted)
            rejected = self._drifted(tuple(plan.before for plan in publication_plans))
            if not rejected:
                atomic = self._atomic_drift_path(accepted)
                rejected = () if atomic is None else (atomic,)
            if rejected:
                return r[p.Infra.ModPhaseAdvance].ok(
                    voided.model_copy(update={"drifted": rejected})
                )
            return self._attributed(accepted, voided, captured)
        return self._finish_phases(
            root,
            rope_workspace,
            (publish, accepted.value, list(voided.phase_states)),
        )

    def _attributed(
        self,
        failure: p.FailureLike,
        voided: p.Infra.ModPhaseAdvance,
        captured: Sequence[p.Cli.AtomicFileState] = (),
    ) -> p.Result[p.Infra.ModPhaseAdvance]:
        """Judge a planning failure: external drift, its modules, or the engine.

        A failure observed while a captured input changed on disk is new
        input, never a verdict: the iteration is voided and re-captured.

        Returns:
            The voided iteration naming the drift or the modules, or the
            original failure when neither drift nor a module owns it, or when
            the exclusion of one of those modules did not hold.

        """
        outcome = r[p.Infra.ModPhaseAdvance]
        drifted = self._drifted(captured)
        if drifted:
            return outcome.ok(voided.model_copy(update={"drifted": drifted}))
        attributed = failure.error_data or {}
        causes = attributed.get(c.Infra.MOD_FAILURE_CAUSES_KEY)
        if not isinstance(causes, Mapping):
            module = attributed.get(c.Infra.MOD_FAILURE_MODULE_KEY)
            causes = {module: failure.error} if isinstance(module, str) else {}
        quarantined = tuple(
            m.Infra.ModModuleQuarantine(
                path=Path(module).resolve(),
                cause=str(cause or ""),
                error_code=failure.error_code,
            )
            for module, cause in causes.items()
            if Path(module).is_absolute()
        )
        if (
            not quarantined
            or len(quarantined) != len(causes)
            or any(module.path in self._quarantine for module in quarantined)
        ):
            return outcome.from_failure(failure)
        return outcome.ok(voided.model_copy(update={"quarantined": quarantined}))

    def _without_quarantined(
        self, plan: p.Infra.SemanticSourcePlan
    ) -> p.Result[p.Infra.SemanticSourcePlan]:
        """Exclude every effect on a quarantined module from the candidate.

        Returns:
            The candidate without quarantined targets, or its staging failure.

        """
        excluded = set(self._quarantine)
        candidate = plan.candidate
        if excluded.isdisjoint(candidate.updates):
            return r[p.Infra.SemanticSourcePlan].ok(plan)
        return FlextInfraStagedPackage.plan_sources(
            candidate.workspace,
            {
                path: source
                for path, source in candidate.updates.items()
                if path not in excluded
            },
            options=m.Infra.StageSourceOptions.model_validate({
                "workspaces": (candidate.workspaces),
                "modes": (candidate.modes),
                "inputs": (candidate.inputs),
            }),
        ).map(
            lambda staged: m.Infra.SemanticSourcePlan(
                candidate=staged, consumer_roots=plan.consumer_roots
            )
        )

    def _plan_publication_candidate(
        self,
        root: Path,
        seed: p.Infra.SemanticSourcePlan,
        graph: p.Infra.RopeWorkspaceDsl,
    ) -> p.Result[p.Infra.SemanticSourcePlan]:
        """Compose final effects before releasing the candidate's native session.

        Returns:
            The publication candidate or its first planning failure.

        """
        callbacks = self._plan_phase_callbacks(root, seed, graph)
        if callbacks.failure:
            return callbacks
        text = self._plan_text_phase(
            root, callbacks.value, text_precondition_pending=False
        )
        if text.failure or self.artifact_planner is None:
            return text
        artifacts = self.artifact_planner(root, text.value)
        if artifacts.failure:
            return r[p.Infra.SemanticSourcePlan].from_failure(artifacts)
        return FlextInfraCodemodSemanticApply.compose_candidate(
            text.value, artifacts.value
        )

    @staticmethod
    def _candidate_sources(
        candidate: p.Infra.StageSourcePlan,
    ) -> MutableMapping[Path, str]:
        """Compose observed Python sources and the candidate's declared effects.

        Returns:
            The complete Python source view, including additions and retirements.

        """
        sources = u.Infra.candidate_python_sources(candidate, candidate.inputs)
        for path, source in candidate.updates.items():
            if path.suffix not in {c.Infra.EXT_PYTHON, c.Infra.EXT_PYTHON_STUB}:
                continue
            if source is None:
                sources.pop(path, None)
            else:
                sources[path] = source
        return sources

    def _coherent(self, phase: str, paths: Collection[Path]) -> bool:
        """Admit one phase's coherent change unless it touches quarantine.

        A change spanning a quarantined module is dropped whole, never split:
        publishing only its other half would break the atomic-effects law.

        Returns:
            Whether the phase's complete contribution may be composed.

        """
        targets = tuple(sorted(set(paths)))
        touched = tuple(path for path in targets if path in self._quarantine)
        if not touched:
            return True
        exclusion = m.Infra.ModQuarantineExclusion(
            phase=phase, modules=touched, paths=targets
        )
        if self._excluded.get(phase) != exclusion:
            self.progress.emit(
                f"mod: phase {phase} change over "
                f"{', '.join(map(str, targets))} dropped whole: it touches "
                f"quarantined {', '.join(map(str, touched))}"
            )
        self._excluded[phase] = exclusion
        return False

    def _planning_sources(
        self, candidate: p.Infra.StageSourcePlan
    ) -> MutableMapping[Path, str]:
        """Compose the sources to plan, without quarantined modules.

        A quarantined module stays readable through the bound candidate.

        Returns:
            The candidate sources every planner may rewrite in this run.

        """
        sources = self._candidate_sources(candidate)
        for path in self._quarantine:
            sources.pop(path, None)
        return sources

    @staticmethod
    def _governed_sources(
        root: Path,
        sources: Mapping[Path, str],
        *,
        rope_project: p.Infra.RopeProject,
        consumer_roots: tuple[Path, ...] = (),
    ) -> MutableMapping[Path, str]:
        """Keep only the governed source inventory the scan targets elect.

        Each declared consumer root contributes its own governed inventory, so
        the semantic cutover rewrites the consumers the invocation declared.

        The candidate carries every staged Python file, but the semantic
        cutover and its phase callbacks edit only the governed inventory:
        scenario data and ignored artifacts are not edit targets, and their
        presence makes a closed Rope observation reject the plan. Governance
        is read in the candidate view, so a module an earlier phase created
        stays governed.

        Returns:
            The sources whose resolved path is a governed scan target.

        """
        with closing(u.Infra.snapshot_project(rope_project, sources)) as candidate:
            governed = {
                (scope / target).resolve()
                for scope in (root, *consumer_roots)
                for target in u.Infra.governed_scan_targets(
                    scope, source_project=candidate
                )
            }
        return {
            path: source
            for path, source in sources.items()
            if path.resolve() in governed
        }

    def _phase_seed(
        self, root: Path, rope_workspace: p.Infra.RopeWorkspaceDsl
    ) -> p.Result[p.Infra.SemanticSourcePlan]:
        """Load an explicit rename artifact or capture a source campaign.

        Returns:
            The native seed, or the first loading or planning failure.

        """
        if self.rename_plan is None:
            return self._campaign_seed(root)
        loaded = FlextInfraCodemodSemanticApply.load_rename_artifact(
            root,
            m.Infra.ModCommand(repository_root=root, rename_plan=self.rename_plan),
        )
        if loaded.failure:
            return r[p.Infra.SemanticSourcePlan].from_failure(loaded)
        seed, driver = loaded.value
        current = FlextInfraCodemodSemanticApply.plan_rename_artifact(
            root, seed, driver, rope_workspace
        )
        return current.flat_map(self._admitted_rename_seed)

    def _campaign_seed(self, root: Path) -> p.Result[p.Infra.SemanticSourcePlan]:
        """Capture the source campaign and its module-naming rename candidate.

        A rename spanning a quarantined module is dropped whole, leaving the
        captured campaign without it.

        Returns:
            The named or plain campaign, or the first capture failure.

        """
        built = FlextInfraCodemodSemanticApply.build_source_plan(
            root, self.consumer_roots
        )
        if built.failure:
            return built
        named = FlextInfraCodemodSemanticApply.plan_module_names(root, built.value)
        if named.success and not self._coherent(
            "module-naming", named.value.candidate.updates
        ):
            return built
        return named

    def _preview_module_names(self) -> p.Result[int]:
        """Plan the module-naming campaign without publishing or staging it.

        Apply plans the same seed, so a naming failure surfaces here exactly as
        it would there; every planned rename is reported before it is counted.

        Returns:
            The number of pending module renames, or the first planning failure.

        """
        seeded = self._campaign_seed(self.repository_root)
        if seeded.failure:
            return r[int].from_failure(seeded)
        moves = (
            seeded.value.moves
            if isinstance(seeded.value, p.Infra.SemanticRenamePlan)
            else ()
        )
        for source, destination in moves:
            self.progress.emit(f"mod: rename module {source} -> {destination}")
        return r[int].ok(len(moves))

    def _admitted_rename_seed(
        self, seed: p.Infra.SemanticSourcePlan
    ) -> p.Result[p.Infra.SemanticSourcePlan]:
        """Admit an authenticated rename artifact for this run's scope.

        Returns:
            The artifact seed, or the scope or quarantine refusal.

        """
        if self.consumer_roots and set(self.consumer_roots) != set(seed.consumer_roots):
            return r[p.Infra.SemanticSourcePlan].fail(
                "run consumer roots differ from the native rename artifact"
            )
        if not self._coherent("rename-artifact", seed.candidate.updates):
            return r[p.Infra.SemanticSourcePlan].fail(
                "native rename artifact spans a quarantined module: "
                + ", ".join(map(str, self._excluded["rename-artifact"].modules))
            )
        return r[p.Infra.SemanticSourcePlan].ok(seed)

    def _prepare_phase_seed(
        self,
        root: Path,
        seed: p.Infra.SemanticSourcePlan,
        graph: p.Infra.RopeWorkspaceDsl,
        *,
        text_precondition_pending: bool,
    ) -> p.Result[p.Infra.SemanticSourcePlan]:
        """Compose the initial text effects and import normalization.

        Returns:
            The prepared seed, or the first planning failure.

        """
        text_preparation = self._plan_text_phase(
            root,
            seed,
            text_precondition_pending=text_precondition_pending,
        )
        if text_preparation.failure:
            return text_preparation
        return self._plan_phase_callbacks(
            root,
            text_preparation.value,
            graph,
            callbacks=(FlextInfraCodemodLoopPhaseImportNormalization(),),
        )

    def _plan_semantic_phase(
        self,
        root: Path,
        seed: p.Infra.SemanticSourcePlan,
        graph: p.Infra.RopeWorkspaceDsl,
    ) -> p.Result[p.Infra.SemanticSourcePlan]:
        """Compose all native semantic effects on the prepared candidate.

        Returns:
            The staged semantic candidate.

        """
        outcome = r[p.Infra.SemanticSourcePlan]
        syntax = seed.candidate
        original = u.Infra.candidate_python_sources(syntax, seed.candidate.inputs)
        working = self._governed_sources(
            root,
            self._planning_sources(syntax),
            rope_project=graph.rope_project,
            consumer_roots=seed.consumer_roots,
        )
        graph.bind_candidate(
            declared_files=FlextInfraCodemodSemanticApply.planning_file_plans(
                root, syntax, working
            )
        )
        changed: set[Path] = set()
        constants = FlextInfraCodemodSemanticApply.plan_census_constants(
            root,
            graph,
            sources=working,
        )
        if constants.failure:
            return outcome.from_failure(constants)
        if self._coherent(
            "census-constants", [edit.file_path for edit in constants.value]
        ):
            FlextInfraCodemodSemanticApply.apply_plan(working, constants.value, changed)
        graph.bind_candidate(
            declared_files=FlextInfraCodemodSemanticApply.planning_file_plans(
                root, syntax, working
            )
        )
        semantic = FlextInfraCodemodSemanticApply.plan_semantic_edits(
            root, graph, working
        )
        if semantic.failure:
            return outcome.from_failure(semantic)
        if self._coherent("semantic", [edit.file_path for edit in semantic.value]):
            FlextInfraCodemodSemanticApply.apply_plan(working, semantic.value, changed)
        updates = dict(syntax.updates)
        updates.update({
            path: source
            for path, source in working.items()
            if original.get(path) != source
        })
        return FlextInfraStagedPackage.plan_sources(
            seed.candidate.workspace,
            updates,
            options=m.Infra.StageSourceOptions.model_validate({
                "workspaces": (seed.candidate.workspaces),
                "modes": (seed.candidate.modes),
                "inputs": (seed.candidate.inputs),
            }),
        ).map(
            lambda staged: m.Infra.SemanticSourcePlan(
                candidate=staged, consumer_roots=seed.consumer_roots
            )
        )

    def _finish_phases(
        self,
        root: Path,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
        publication: tuple[bool, tuple[Path, ...], list[tuple[tuple[str, str], ...]]],
    ) -> p.Result[p.Infra.ModPhaseAdvance]:
        """Refresh a published candidate before applying CSV campaigns.

        Returns:
            The observed fingerprint sequence of the iteration.

        """
        outcome = r[p.Infra.ModPhaseAdvance]
        publish, published_paths, phase_states = publication
        if not publish:
            return outcome.ok(
                m.Infra.ModPhaseAdvance(
                    phase_states=tuple(phase_states),
                    pending=published_paths,
                )
            )
        self.rename_plan = None
        self.progress.emit(f"mod: published {len(published_paths)} source file(s)")
        # An empty publication leaves every source as the iteration captured
        # it: refingerprinting it observes nothing new.
        if published_paths:
            rope_workspace.refresh()
            phase_states.append(FlextInfraCodemodSemanticApply.source_fingerprint(root))
            self.progress.emit("mod: refreshed the published sources")
        # Exact optional migration receipts apply once per invocation,
        # not to every internal convergence pass after consuming matches.
        renames = self._apply_renames()
        if renames.failure:
            return outcome.from_failure(renames)
        u.Cli.atomic_verify_binary_file_states(renames.value).unwrap()
        if renames.value:
            rope_workspace.refresh()
        return outcome.ok(m.Infra.ModPhaseAdvance(phase_states=tuple(phase_states)))

    def _emit_residuals(self, current_text: p.Infra.ModTextReport) -> None:
        """Report residual text owners without waiving their final gate failure."""
        if current_text.findings:
            text_rules = sorted({entry.rule_id for entry in current_text.entries})
            self.progress.emit(
                f"mod: {current_text.findings} detection-only sed-by-list "
                f"finding(s) remain for owner repair: {', '.join(text_rules)}",
            )

    def _catalog_verdicts(
        self, *, validate_receipts: bool
    ) -> tuple[p.Infra.ModTextReport, tuple[p.Infra.Issue, ...]]:
        """Observe the whole-catalog text and import-law verdicts.

        A runtime import cycle (ENFORCE-006/ENFORCE-051) blocks the fixed
        point exactly as it blocks check's verdict. An import outside the
        canonical form is printed as a warning and blocks nothing.

        Returns:
            The text report and the blocking import-law findings.

        """
        for warning in u.Infra.codemod_import_form_issues(self.repository_root):
            self.progress.emit(
                f"mod: {warning.severity}: {warning.file}:{warning.line}: "
                f"{warning.message}"
            )
        findings = u.Infra.codemod_import_law_issues(self.repository_root)
        return (
            FlextInfraModTextGateEngine.scan(
                self.repository_root, fix=False, validate_receipts=validate_receipts
            ).unwrap(),
            findings,
        )

    def _verdict_message(
        self,
        states: tuple[
            tuple[tuple[str, str], ...],
            Sequence[tuple[tuple[str, str], ...]],
        ],
    ) -> str | None:
        """Judge the converged fixed point and report residual owner repairs.

        Returns:
            The fixed-point failure message, or ``None`` when the joint
            semantic, callback and text fixed point is verified with zero
            remaining text findings and no import-law finding.

        """
        before, phase_states = states
        if any(state != before for state in phase_states):
            return "mod cross-phase cycle returned to its starting source state"
        current_text, findings = self._catalog_verdicts(validate_receipts=False)
        self.progress.emit("mod: observed the catalog and import-law verdicts")
        if current_text.actionable:
            return (
                "mod made no progress with "
                f"{current_text.actionable} actionable text findings"
            )
        self._emit_residuals(current_text)
        # ENFORCE-006: the runtime import graph, not a syntax rule, decides a
        # cycle; any cycle at the fixed point blocks, like check's verdict.
        for issue in findings:
            self.progress.emit(f"mod: {issue.file}: {issue.message}")
        if findings:
            return f"mod: {len(findings)} import-law finding(s) remain"
        if current_text.findings:
            return (
                f"mod: fixed point retains {current_text.findings} text "
                "finding(s); owner repair required"
            )
        return None

    def _converge(
        self,
        root: Path,
        *,
        text_precondition_pending: bool,
    ) -> p.Result[t.Cli.ResultValue]:
        """Converge every mod phase through one shared Rope workspace.

        Returns:
            The resulting ``p.Result[t.Cli.ResultValue]``.

        """
        rope_workspace = self.rope
        fingerprint = FlextInfraCodemodSemanticApply.source_fingerprint
        seen: MutableMapping[tuple[tuple[str, str], ...], int] = {}
        iteration = 0
        while True:
            iteration += 1
            before = fingerprint(root)
            if before in seen:
                return r[t.Cli.ResultValue].fail(
                    f"mod cross-phase cycle at iteration {iteration}; "
                    f"source state repeats iteration {seen[before]}",
                )
            seen[before] = iteration
            self.progress.emit(f"mod: joint iteration {iteration}")
            advanced = self._advance_phases(
                root,
                rope_workspace,
                start_state=before,
                text_precondition_pending=text_precondition_pending,
            )
            if advanced.failure:
                return r[t.Cli.ResultValue].from_failure(advanced)
            advance = advanced.value
            if advance.drifted or advance.quarantined:
                # A voided iteration had no effect: its start state is not a
                # visited state of the fixed-point search.
                del seen[before]
                for module in advance.quarantined:
                    self._quarantine[module.path] = module
                    self.progress.emit(
                        f"mod: quarantine {module.path} for the rest "
                        f"of this run: {module.cause}"
                    )
                if advance.drifted:
                    self._emit_drift(f"joint iteration {iteration}", advance.drifted)
                    rope_workspace.refresh()
                continue
            text_precondition_pending = False
            if fingerprint(root) != before:
                continue
            message = self._verdict_message((
                before,
                advance.phase_states,
            )) or self._relocation_verdict(root, rope_workspace)
            quarantined = self._quarantine_verdict()
            if quarantined is not None:
                message = (
                    quarantined if message is None else f"{quarantined}; {message}"
                )
            if message is not None:
                return r[t.Cli.ResultValue].fail(message)
            self.progress.emit(
                "mod: joint semantic, callback and text fixed point verified "
                "with zero text findings",
            )
            return r[t.Cli.ResultValue].ok(value=True)

    def _quarantine_verdict(self) -> str | None:
        """Name every module whose own failure excluded it from this run.

        Returns:
            The failure message naming each quarantined module and its cause,
            or ``None`` when every module was planned.

        """
        if not self._quarantine:
            return None
        causes = "; ".join(
            f"{quarantine.path}: {quarantine.cause}"
            for quarantine in self._quarantine.values()
        )
        dropped = "".join(
            f"; phase {exclusion.phase} change over "
            f"{', '.join(map(str, exclusion.paths))} dropped whole because of "
            f"{', '.join(map(str, exclusion.modules))}"
            for exclusion in self._excluded.values()
        )
        return (
            f"mod: {len(self._quarantine)} quarantined module(s) failed their "
            f"own planning and were excluded: {causes}{dropped}"
        )

    def _relocation_verdict(
        self,
        root: Path,
        rope_workspace: p.Infra.RopeWorkspaceDsl,
    ) -> str | None:
        """Report each unresolved declaration relocation as its own finding.

        An unresolved owner is a finding of that declaration, never a plan
        crash; accepted writes remain available for the next fix-forward pass.

        Returns:
            The failure message naming every unresolved declaration, or
            ``None`` when every payload declaration has a resolved owner.

        """
        findings = FlextInfraCodemodSemanticApply.relocation_findings(
            root, rope_workspace
        )
        for finding in findings:
            self.progress.emit(
                "mod: declaration-relocation finding "
                f"{finding.file_path}:{finding.declaration} "
                f"expected owner {finding.expected_owner}: {finding.reason}",
            )
        if not findings:
            return None
        return (
            f"mod: {len(findings)} declaration-relocation finding(s) remain for "
            "owner repair"
        )

    def _plan_phase_callbacks(
        self,
        root: Path,
        candidate: p.Infra.SemanticSourcePlan,
        graph: p.Infra.RopeWorkspaceDsl,
        *,
        callbacks: Sequence[p.Infra.ModLoopPlanner] | None = None,
    ) -> p.Result[p.Infra.SemanticSourcePlan]:
        """Compose callback effects in order over the staged view.

        Returns:
            The latest staged view, or the first planning failure.

        """
        for callback in self.phase_callbacks if callbacks is None else callbacks:
            self.progress.emit(f"mod: plan phase {callback.name}")
            # One population owns the exclusion: a callback sees exactly the
            # governed inventory the cutover itself plans over.
            sources = self._governed_sources(
                root,
                self._planning_sources(candidate.candidate),
                rope_project=graph.rope_project,
            )
            graph.bind_candidate(
                declared_files=FlextInfraCodemodSemanticApply.planning_file_plans(
                    root, candidate.candidate, sources
                )
            )
            planned = callback.plan(root, graph, sources=sources)
            if planned.failure:
                return r[p.Infra.SemanticSourcePlan].from_failure(planned)
            if not self._coherent(callback.name, [plan.path for plan in planned.value]):
                continue
            composed = FlextInfraCodemodSemanticApply.compose_candidate(
                candidate, planned.value
            )
            if composed.failure:
                return composed
            candidate = composed.value
        return r[p.Infra.SemanticSourcePlan].ok(candidate)

    def _pending_renames(self) -> p.Result[int]:
        """Count pending rename occurrences across the configured campaigns.

        Returns:
            The resulting ``p.Result[int]``.

        """
        pending = 0
        for params in self.rename_inputs:
            report = self.rename_runner.run(params)
            if report.failure:
                return r[int].from_failure(report)
            pending += report.value.occurrences
        return r[int].ok(pending)


__all__: list[str] = ["FlextInfraCodemodBatchApply"]
