"""Gate measurement and path validation for the mod safety circuit.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

import flext_infra
from flext_infra import c, m, p, r, t, u
from flext_infra.codemod import FlextInfraModReplacements
from flext_infra.codemod._gates import FlextInfraModGateScanner


class FlextInfraModGateEngine(FlextInfraModGateScanner):
    """Validate project-owned path rules and authenticated callback findings."""

    @classmethod
    def apply_report(
        cls,
        root: Path,
        report: p.Infra.ModOccurrenceReport[p.Infra.ModScanFinding],
    ) -> p.Result[bool]:
        """Publish the admitted native report only under its original input CAS.

        Returns:
            Real publication acceptance or the first stale-input failure.

        """
        if not isinstance(report, m.Infra.ModScanReport):
            return r[bool].fail(
                "publication requires an authenticated native scan report"
            )
        captured = tuple(
            entry.source_state
            for entry in report.entries
            if entry.actionable and entry.source_state is not None
        )
        if report.rule_plan is not None:
            captured += report.rule_plan.catalogue_inputs
        verified = u.Cli.atomic_verify_binary_file_states(
            captured,
            nonsecret_source_paths=tuple(
                dict.fromkeys(Path(state.path) for state in captured)
            ),
        )
        if verified.failure:
            return r[bool].from_failure(verified)
        return FlextInfraModReplacements.publish(root, cls.authored(report))

    @classmethod
    def _native_scan_report(
        cls,
        root: Path,
        plan: p.Infra.CodemodRulePlan,
        targets: Sequence[str],
        context: p.Infra.ModScanSourceContext,
        *,
        artifact_root: Path | None = None,
    ) -> p.Result[p.Infra.ModScanReport]:
        """Execute native contracts and path admission on the captured inventory."""
        del targets
        unsupported = u.Infra.unmigrated_syntax_rules(plan)
        if unsupported:
            return r[p.Infra.ModScanReport].fail(
                f"{len(unsupported)} syntax rules require Rope owners: "
                + ", ".join(unsupported)
            )
        root = root.resolve()
        artifact_root = root if artifact_root is None else artifact_root.resolve()
        contracts = cls._native_contract_findings(root, plan, context)
        if contracts.failure:
            return r[p.Infra.ModScanReport].from_failure(contracts)
        with tempfile.TemporaryDirectory(
            prefix="mod-native-",
            dir=u.Cli.ensure_dir(
                artifact_root / c.Infra.MOD_NATIVE_ARTIFACT_RELATIVE_PATH
            ).unwrap(),
        ) as directory:
            path_findings = u.Infra.codemod_path_findings(
                root, tuple(context.inventory), plan.rules
            )
            if not path_findings and not contracts.value:
                return r[p.Infra.ModScanReport].ok(cls.recounted(()))
            path_report = Path(directory) / "native.jsonl"
            u.Cli.atomic_write_text_file(
                path_report,
                "".join(finding.model_dump_json() + "\n" for finding in path_findings)
                + "".join(
                    u.Cli.json_dumps(finding).unwrap() + "\n"
                    for finding in contracts.value
                ),
            ).unwrap()
            artifact = u.Infra.publish_mod_native_artifact(artifact_root, path_report)
            admitted_paths = cls._parse_findings(
                artifact.path,
                root,
                (
                    {rule.id: rule.resource for rule in plan.rules},
                    frozenset(rule.id for rule in plan.rules if rule.fixable),
                ),
                context,
                artifact,
            )
            if admitted_paths.failure:
                return admitted_paths
            return r[p.Infra.ModScanReport].ok(
                cls.recounted(
                    admitted_paths.value.entries,
                    native_artifacts=(artifact,),
                )
            )

    @classmethod
    def _native_contract_findings(
        cls,
        root: Path,
        plan: p.Infra.CodemodRulePlan,
        context: p.Infra.ModScanSourceContext,
    ) -> p.Result[tuple[t.JsonMapping, ...]]:
        """Report each contract's own edits against the same original source view.

        Returns:
            Exact native edit spans, or the original admission failure.

        """
        outcome = r[tuple[t.JsonMapping, ...]]
        states = tuple(state for state in context.inventory.values() if state is not None)
        verified = u.Cli.atomic_verify_binary_file_states((*states, *plan.catalogue_inputs))
        if verified.failure:
            return outcome.from_failure(verified)
        selected = tuple(rule for rule in plan.rules if rule.native_contract is not None)
        if not selected:
            return outcome.ok(())
        sources: dict[Path, str] = {}
        for state in states:
            if state.content is None:
                return outcome.fail(f"native scan source is absent: {state.path}")
            sources[state.path] = state.content.decode(c.DEFAULT_ENCODING)
        findings: list[t.JsonMapping] = []
        with flext_infra.FlextInfra().rope_workspace(root) as workspace:
            for rule in selected:
                contract = rule.native_contract
                if contract is None:
                    continue
                if context.project_source_roots is not None and contract.owner_root is not None:
                    owner = context.project_source_roots.get(contract.owner_root)
                    if owner is None:
                        return outcome.fail(f"native candidate has no contract owner: {contract.owner_root}")
                    contract = contract.model_copy(update={"owner_root": owner})
                planned = u.Infra.plan_contract_rules(workspace, sources, (contract,))
                if planned.failure:
                    return outcome.from_failure(planned)
                for edit in planned.value:
                    state = context.inventory.get(edit.file_path)
                    if (
                        state is None
                        or state.content is None
                        or edit.original_source != sources.get(edit.file_path)
                    ):
                        return outcome.fail(f"{rule.id}: native effect is outside its captured source: {edit.file_path}")
                    if edit.retire_file:
                        return outcome.fail(f"{rule.id}: file retirement requires the semantic publication owner")
                    relative = edit.file_path.relative_to(root)
                    context.authenticated[relative.as_posix()] = r[
                        tuple[Path, p.Cli.AtomicFileState]
                    ].ok((relative, state))
                    findings.extend(
                        cls._native_rewrite_finding(rule, relative, edit.original_source, rewrite)
                        for rewrite in u.Infra.source_content_rewrites(
                            edit.original_source, edit.updated_source
                        )
                    )
        verified = u.Cli.atomic_verify_binary_file_states((*states, *plan.catalogue_inputs))
        if verified.failure:
            return outcome.from_failure(verified)
        return outcome.ok(tuple(findings))

    @staticmethod
    def _native_rewrite_finding(
        rule: p.Infra.CodemodRule,
        path: Path,
        source: str,
        rewrite: p.Infra.SourceRewrite,
    ) -> t.JsonMapping:
        """Translate native character spans into the existing UTF-8 wire contract.

        Returns:
            One complete finding whose text and replacement use original bytes.

        """
        before = source[:rewrite.start].encode(c.DEFAULT_ENCODING)
        through = source[:rewrite.end].encode(c.DEFAULT_ENCODING)
        offsets: t.JsonDict = {"start": len(before), "end": len(through)}
        return {
            "file": path.as_posix(),
            "ruleId": rule.id,
            "severity": "error",
            "origin": c.Infra.ModFindingOrigin.ROPE,
            "message": rule.message or f"Native contract {rule.id}",
            "text": source[rewrite.start:rewrite.end],
            "replacement": rewrite.text,
            "replacementOffsets": offsets,
            "range": {
                "start": {"line": before.count(b"\n"), "column": len(before.rsplit(b"\n", 1)[-1])},
                "end": {"line": through.count(b"\n"), "column": len(through.rsplit(b"\n", 1)[-1])},
                "byteOffset": offsets,
            },
        }

    @classmethod
    def _publish_scan(
        cls,
        root: Path,
        report: p.Infra.ModScanReport,
        publication: p.Infra.ModScanPublication,
    ) -> p.Result[p.Infra.ModScanReport]:
        """Publish full evidence before any authorized source replacement.

        Returns:
            The resulting ``p.Result[p.Infra.ModScanReport]``.

        """
        sys.stderr.write(f"mod: publish evidence findings={report.findings}\n")
        sys.stderr.flush()
        receipt = u.Infra.publish_mod_scan_evidence(
            root, report, publication=publication
        )
        if receipt.failure:
            return r[p.Infra.ModScanReport].from_failure(receipt)
        cls._report_evidence(receipt.value)
        if publication.command == c.Infra.ModScanCommand.APPLY and report.actionable:
            published = cls.apply_report(root, report)
            if published.failure:
                return r[p.Infra.ModScanReport].from_failure(published)
        return r[p.Infra.ModScanReport].ok(report)

    @classmethod
    def _scan_focused(
        cls,
        root: Path,
        plan: p.Infra.CodemodRulePlan,
        *,
        fix: bool,
    ) -> p.Result[p.Infra.ModScanReport]:
        """Scan a focused plan only on the files its selection matches.

        Returns:
            The located report when nothing matches, else the focused scan of
            the matched files.

        """
        selected = frozenset(plan.selected_rule_ids or ())
        located = cls.scan(
            root,
            fix=False,
            selection=u.Infra.codemod_plan_restricted(plan, selected).model_copy(
                update={"selected_rule_ids": None}
            ),
        )
        if located.failure or not located.value.files:
            return located
        return cls.scan(
            root,
            fix=fix,
            selection=plan,
            source_files=tuple(
                sorted(root.resolve() / path for path in located.value.files)
            ),
        )

    @classmethod
    def scan(
        cls,
        root: Path,
        *,
        fix: bool,
        selection: Sequence[str] | p.Infra.CodemodRulePlan | None = None,
        source_files: Sequence[Path] | None = None,
    ) -> p.Result[p.Infra.ModScanReport]:
        """Scan or apply every ruleset elected by the composed rule-plan SSOT.

        Returns:
            The resulting ``p.Result[p.Infra.ModScanReport]``.

        """
        if selection is None or isinstance(selection, Sequence):
            with u.Infra.codemod_workspace_snapshot(root) as snapshot:
                planned = u.Infra.codemod_rule_plan(snapshot, rule_ids=selection)
            if planned.failure:
                return r[p.Infra.ModScanReport].from_failure(planned)
            plan = planned.value
        else:
            plan = selection
            if root.resolve() not in plan.project_rule_ids:
                return r[p.Infra.ModScanReport].fail(
                    "precomposed scan plan requires its governed root and owns rule "
                    "selection"
                )
        if plan.selected_rule_ids is not None and source_files is None:
            return cls._scan_focused(root, plan, fix=fix)
        rules_by_id = {rule.id: rule for rule in plan.rules}
        targets = u.Infra.ast_grep_scan_targets(root, source_files=source_files)
        sys.stderr.write(
            f"mod: native {'apply' if fix else 'scan'} "
            f"providers={len(plan.rulesets)} rules={len(plan.rules)}\n",
        )
        sys.stderr.flush()
        cls._require_regular_stub_leaves(root, targets)
        scanned = cls.native_findings(root, plan, targets).flat_map(cls._completed_scan)
        if scanned.failure:
            return r[p.Infra.ModScanReport].from_failure(scanned)
        complete_report = scanned.value.model_copy(
            update={
                "repository_root": root.resolve(),
                "source_files": (
                    tuple(path.resolve() for path in source_files)
                    if source_files is not None
                    else None
                ),
                "rule_plan": plan,
            }
        )
        declared = cls._validate_expected_receipts(plan.rules, complete_report)
        if declared.failure:
            return r[p.Infra.ModScanReport].from_failure(declared)
        return cls._publish_scan(
            root,
            complete_report,
            m.Infra.ModScanPublication(
                command=(
                    c.Infra.ModScanCommand.APPLY if fix else c.Infra.ModScanCommand.SCAN
                ),
                scope=targets,
                repositories=tuple(project.name for project in plan.project_rule_ids),
                rule_ids=tuple(rules_by_id),
            ),
        )

    @classmethod
    def _require_regular_stub_leaves(cls, root: Path, targets: Sequence[str]) -> None:
        """Refuse a selected stub leaf that is not a regular file."""
        for stub in sorted(cls._scan_source_paths(root, targets)):
            if stub.suffix == ".pyi":
                u.Cli.atomic_read_binary_file_state(stub, required=True).unwrap()

    @staticmethod
    def _completed_scan(
        report: p.Infra.ModScanReport,
    ) -> p.Result[p.Infra.ModScanReport]:
        """Admit only a report whose scanners all completed; mod never applies a part.

        Returns:
            The report, or the stopped scanners' blocking failures.

        """
        if report.native_failures:
            return r[p.Infra.ModScanReport].fail("\n".join(report.native_failures))
        return r[p.Infra.ModScanReport].ok(report)

    @classmethod
    def native_findings(
        cls,
        root: Path,
        plan: p.Infra.CodemodRulePlan,
        targets: Sequence[str],
        *,
        runner: p.Cli.CommandRunner = u.Cli,
        limits: tuple[int | None, int | None] = (None, None),
    ) -> p.Result[p.Infra.ModScanReport]:
        """Scan targets with every elected ruleset; check and mod share this route.

        ``limits`` is ``(scan_batch_files, parallel_share)``: the targets per
        native batch and the width the calling wave left to this scan; ``None``
        selects the configured batch size and the whole execution budget.

        Returns:
            Every elected native and owned-path finding, or the first failure.

        """
        context = m.Infra.ModScanSourceContext(
            inventory={
                path: None
                if path.suffix == ".pyi"
                else u.Cli.atomic_read_binary_file_state(path, required=True).unwrap()
                for path in sorted(cls._scan_source_paths(root, targets))
            },
            repository_roots=tuple(
                sorted(plan.project_rule_ids, key=cls._path_depth, reverse=True)
            ),
            runner=runner,
            scan_batch_files=limits[0],
            parallel_share=limits[1],
        )
        scanned = cls._native_scan_report(root, plan, targets, context)
        if scanned.failure:
            return r[p.Infra.ModScanReport].from_failure(scanned)
        return r[p.Infra.ModScanReport].ok(
            cls._elected(
                root,
                scanned.value,
                {rule.id: rule for rule in plan.rules},
                plan.project_rule_ids,
            ).model_copy(update={"native_failures": scanned.value.native_failures})
        )

    @staticmethod
    def _candidate_scan_states(
        candidate: p.Infra.StageSourcePlan,
        view_root: Path,
    ) -> p.Result[tuple[p.Cli.AtomicFileState, ...]]:
        """Authenticate each staged effect against its declared original witness.

        Returns:
            Actual staged receipts rebound to logical paths for binding analysis.

        """
        result_type = r[tuple[p.Cli.AtomicFileState, ...]]
        declared = {file.path: file for file in candidate.declared_files}
        originals = {state.path: state for state in candidate.inputs}
        if len(declared) != len(candidate.declared_files) or set(declared) != set(
            candidate.updates
        ):
            return result_type.fail("semantic scan candidate effects are not declared")
        for path, source in candidate.updates.items():
            effect = declared[path]
            original = originals.get(path)
            content = None if source is None else source.encode(c.DEFAULT_ENCODING)
            if (
                effect.desired_content != content
                or original is None
                or effect.before != original
            ):
                return result_type.fail(
                    "semantic scan candidate effect differs from its declaration: "
                    f"{path}"
                )
        states: list[p.Cli.AtomicFileState] = []
        for original in candidate.inputs:
            if not original.path.is_relative_to(candidate.workspace):
                states.append(original)
                continue
            effect = declared.get(original.path)
            staged = u.Cli.atomic_read_binary_file_state(
                view_root / original.path.relative_to(candidate.workspace)
            )
            if (
                staged.failure
                or staged.value.content
                != (original.content if effect is None else effect.desired_content)
                or staged.value.mode
                != (original.mode if effect is None else effect.desired_mode)
            ):
                return (
                    result_type.from_failure(staged)
                    if staged.failure
                    else result_type.fail(
                        "semantic scan staged effect differs from its declaration: "
                        f"{original.path}"
                    )
                )
            states.append(staged.value.model_copy(update={"path": original.path}))
        return result_type.ok(tuple(states))

    @classmethod
    def scan_candidate(
        cls,
        root: Path,
        view_root: Path,
        candidate: p.Infra.StageSourcePlan,
        *,
        selection: Sequence[str] | p.Infra.CodemodRulePlan | None = None,
    ) -> p.Result[p.Infra.ModScanReport]:
        """Scan an immutable overlay with the original catalog and logical policy.

        Returns:
            Selected findings authenticated to candidate bytes and bindings.

        """
        root = root.resolve()
        captured = cls._candidate_scan_states(candidate, view_root)
        if captured.failure:
            return r[p.Infra.ModScanReport].from_failure(captured)
        view_root /= root.relative_to(candidate.workspace)
        if selection is None or isinstance(selection, Sequence):
            with u.Infra.codemod_workspace_snapshot(root) as snapshot:
                plan = u.Infra.codemod_rule_plan(snapshot, rule_ids=selection).unwrap()
        else:
            plan = selection
        staged_plan = plan.model_copy(
            update={
                "project_rule_ids": {
                    view_root / project.relative_to(root): rule_ids
                    for project, rule_ids in plan.project_rule_ids.items()
                }
            }
        )
        states = captured.value
        owned_sources = u.Infra.facade_original_sources(root, states)
        context = m.Infra.ModScanSourceContext(
            inventory={
                view_root / state.path.relative_to(root): state.model_copy(
                    update={"path": view_root / state.path.relative_to(root)}
                )
                for state in states
                if state.path in owned_sources
            },
            project_source_roots={
                project: view_root / project.relative_to(root)
                for project in plan.project_rule_ids
            },
            repository_roots=tuple(
                sorted(
                    staged_plan.project_rule_ids,
                    key=cls._path_depth,
                    reverse=True,
                )
            ),
        )
        logical = {state.path: state for state in states}
        entries: list[p.Infra.ModScanFinding] = []
        scanned = cls._native_scan_report(
            view_root,
            plan,
            u.Infra.ast_grep_scan_targets(view_root),
            context,
            artifact_root=root,
        ).flat_map(cls._completed_scan)
        if scanned.failure:
            return r[p.Infra.ModScanReport].from_failure(scanned)
        report = cls._elected(
            view_root,
            scanned.value,
            {rule.id: rule for rule in plan.rules},
            staged_plan.project_rule_ids,
        )
        for entry in report.entries:
            relative = (
                entry.file.relative_to(view_root)
                if entry.file.is_absolute()
                else entry.file
            )
            entries.append(
                entry.model_copy(
                    update={
                        "file": relative,
                        "repository": cls._finding_repository(
                            relative,
                            sorted(
                                plan.project_rule_ids,
                                key=cls._path_depth,
                                reverse=True,
                            ),
                            root,
                        ),
                        "source_state": logical[(root / relative).resolve()],
                    }
                )
            )
        report = cls.recounted(
            tuple(entries),
            native_artifacts=report.native_artifacts,
        )
        sys.stderr.write(
            "mod: candidate logical repositories="
            f"{','.join(sorted({entry.repository for entry in entries}))}\n"
        )
        current = cls._validate_expected_receipts(plan.rules, report)
        if current.failure:
            return r[p.Infra.ModScanReport].from_failure(current)
        return u.Cli.atomic_verify_binary_file_states(candidate.inputs).map(
            lambda _: report
        )


__all__: list[str] = ["FlextInfraModGateEngine"]
