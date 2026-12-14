"""Failed codemod passes retain accepted writes for fix-forward.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra import FlextInfraCli
from flext_infra.codemod import FlextInfraCodemodAstScan, FlextInfraCodemodSemanticApply
from flext_infra.transformers import FlextInfraTransformersSemantic
from tests import c, m, t, tm, u


class TestsFlextInfraFailedInvocationProgress:
    """Failures preserve accepted progress and newer independent source states."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("copies", [1, 2])
    def test_selected_apply_preserves_authenticated_module_absence(
        mod_workspace: Path, capsys: t.Tests.CaptureFixture[str], copies: int
    ) -> None:
        """Whole-module native absence survives selected token publication."""
        tm.ok(u.Tests.create_python_environment(mod_workspace))
        u.Tests.declare_rules(
            mod_workspace,
            {
                "repair-marker": (
                    "id: repair-marker\nlanguage: Python\nseverity: warning\n"
                    "rule:\n  pattern: marker = dict()\nfix: marker = {}\n"
                ),
            },
        )
        sample = mod_workspace / "accounting.py"
        tm.ok(u.Cli.atomic_write_text_file(sample, "marker = dict()\n" * copies))
        exit_code = FlextInfraCli.infra_main([
            "refactor",
            "ast",
            "--repository-root",
            str(mod_workspace),
            "--apply",
        ])
        capture = capsys.readouterr()
        console = capture.out + capture.err
        tm.that(exit_code, eq=0, msg=console)
        tm.that(
            sample.read_text(encoding=c.DEFAULT_ENCODING), eq="marker = {}\n" * copies
        )
        tm.that(console, has="mechanical fixed point verified")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.usefixtures(
        "codemod_rule_plan_runtime"
    )
    def test_rule_plan_elects_two_exact_ids_without_prefix_matches(
        mod_workspace: Path,
    ) -> None:
        """Plan election only: exact IDs elect exactly those rules.

        Scan-level exact election is covered at the CLI by the guards of the
        selected-apply test above.
        """
        selected = ("selection.first", "selection.second")
        neighbours = ("selection.first-extra", "selectionXfirst")
        u.Tests.declare_rules(
            mod_workspace,
            {
                name: (
                    f"id: {name}\nlanguage: Python\nseverity: warning\n"
                    "rule:\n  pattern: value = dict()\n"
                )
                for name in (*selected, *neighbours)
            },
        )
        with u.Infra.codemod_workspace_snapshot(mod_workspace) as snapshot:
            plan = tm.ok(u.Infra.codemod_rule_plan(snapshot, rule_ids=selected))
        tm.that(plan.selected_rule_ids, eq=selected)
        elected = {rule.id for rule in plan.rules}
        tm.that(set(selected) <= elected, eq=True)
        for neighbour in neighbours:
            tm.that(neighbour in elected, eq=False)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.usefixtures(
        "codemod_rule_plan_runtime"
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("selection", "diagnostic"),
        [
            ("missing-rule-id", "unknown codemod rule IDs"),
            ("known,known", "duplicate codemod rule IDs"),
        ],
    )
    def test_mod_invalid_selection_fails_before_scan_or_effects(
        mod_workspace: Path,
        capsys: t.Tests.CaptureFixture[str],
        selection: str,
        diagnostic: str,
    ) -> None:
        """Invalid selections neither publish scan evidence nor rewrite source."""
        u.Tests.declare_rules(
            mod_workspace,
            {"known": "id: known\nlanguage: Python\nrule:\n  pattern: dict()\n"},
        )
        sample = mod_workspace / "sample.py"
        before = sample.read_bytes()
        exit_code = FlextInfraCli.infra_main([
            "refactor",
            "mod",
            "--repository-root",
            str(mod_workspace),
            *(
                arg
                for rule_id in selection.split(",")
                for arg in ("--rule-ids", rule_id)
            ),
        ])
        capture = capsys.readouterr()
        console = capture.out + capture.err
        tm.that(exit_code, ne=0, msg=console)
        tm.that(console, has=diagnostic)
        tm.that(console, lacks="mod: start")
        tm.that(console, lacks="validate ast-grep rule fixtures")
        tm.that(sample.read_bytes(), eq=before)
        tm.that(
            (mod_workspace / c.Infra.MOD_SCAN_REPORT_RELATIVE_PATH).exists(),
            eq=False,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("apply", [False, True])
    def test_default_ast_scan_and_apply_reject_warning_findings_without_fix(
        mod_workspace: Path,
        capsys: t.Tests.CaptureFixture[str],
        *,
        apply: bool,
    ) -> None:
        """Mechanical quiescence cannot accept a warning-level no-fix finding."""
        rule_id = "no-fix-warning"
        u.Tests.declare_rules(
            mod_workspace,
            {
                rule_id: (
                    f"id: {rule_id}\nlanguage: Python\nseverity: warning\n"
                    'rule:\n  pattern: value = "unresolved"\n'
                ),
            },
        )
        sample = mod_workspace / "sample.py"
        stem = u.derive_class_stem(mod_workspace.name.replace("_", "-"))
        source = (
            '"""Warning-only fixture."""\n\n'
            "from __future__ import annotations\n\n\n"
            f"class {stem}Sample:\n"
            '    """A deliberately unresolved native finding."""\n\n'
            '    value = "unresolved"\n'
        )
        tm.ok(u.Cli.atomic_write_text_file(sample, source))
        exit_code = FlextInfraCli.infra_main([
            "refactor",
            "ast",
            "--repository-root",
            str(mod_workspace),
            *(["--apply"] if apply else []),
        ])
        capture = capsys.readouterr()
        tm.that(exit_code, ne=0, msg=capture.out + capture.err)
        tm.that(capture.out + capture.err, lacks="mechanical fixed point verified")
        evidence = m.Infra.ModScanEvidence.model_validate_json(
            (mod_workspace / c.Infra.MOD_SCAN_REPORT_RELATIVE_PATH).read_bytes(),
        )
        entries = tuple(entry for entry in evidence.entries if entry.rule_id == rule_id)
        tm.that(len(entries), eq=1)
        tm.fail(entries[0].actionable)
        tm.that(
            entries[0].classification, eq=c.Infra.ModScanFindingClass.DETECTION_ONLY
        )
        tm.that(entries[0].severity, eq="warning")
        tm.that(sample.read_text(encoding=c.DEFAULT_ENCODING), eq=source)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_failed_mechanical_cycle_retains_accepted_rewrite(
        mod_workspace: Path,
    ) -> None:
        """A real syntax cycle fails without restoring its initial source."""
        u.Tests.declare_rules(
            mod_workspace,
            {
                name: (
                    f"id: {name}\nlanguage: Python\nseverity: warning\n"
                    "rule:\n"
                    f"  pattern: value = {before}()\n"
                    f"fix: value = {after}()\n"
                )
                for name, before, after in (
                    ("start", "dict", c.Action.LIST),
                    ("forward", c.Action.LIST, "tuple"),
                    ("cycle", "tuple", c.Action.LIST),
                )
            },
        )
        module = mod_workspace / "sample.py"
        tm.ok(u.Cli.atomic_write_text_file(module, "value = dict()\n"))

        outcome = FlextInfraCodemodAstScan(
            repository_root=mod_workspace,
            apply_changes=True,
        ).execute()

        tm.fail(outcome, has="made no progress")
        retained = module.read_text(encoding="utf-8")
        tm.that(retained, lacks="value = dict()")
        tm.that(retained, has="value = list()")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_failed_publication_preserves_progress_and_newer_source(
        mod_workspace: Path,
    ) -> None:
        """A stale next batch cannot undo an accepted batch or a newer edit."""
        accepted = mod_workspace / "accepted.py"
        unrelated = mod_workspace / "unrelated.py"
        for path in (accepted, unrelated):
            tm.ok(u.Cli.atomic_write_text_file(path, 'value = "original"\n'))
        before = tm.ok(u.Cli.atomic_read_binary_file_state(accepted, required=True))
        stale = tm.ok(u.Cli.atomic_read_binary_file_state(unrelated, required=True))
        tm.ok(
            FlextInfraTransformersSemantic.publish_semantic_file_plans(
                (
                    m.Infra.SemanticFilePlan.model_validate({
                        "project": (mod_workspace),
                        "path": (accepted),
                        "before": (before),
                        "desired_content": (b'value = "accepted"\n'),
                        "desired_mode": (before.mode),
                    }),
                ),
                repository_root=mod_workspace,
            ),
        )
        newer = 'value = "newer independent edit"\n'
        tm.ok(u.Cli.atomic_write_text_file(unrelated, newer))
        published = accepted.read_bytes()
        next_before = tm.ok(
            u.Cli.atomic_read_binary_file_state(accepted, required=True),
        )

        outcome = FlextInfraTransformersSemantic.publish_semantic_file_plans(
            (
                m.Infra.SemanticFilePlan.model_validate({
                    "project": (mod_workspace),
                    "path": (accepted),
                    "before": (next_before),
                    "desired_content": (b'value = "next pass"\n'),
                    "desired_mode": (next_before.mode),
                }),
                m.Infra.SemanticFilePlan.model_validate({
                    "project": (mod_workspace),
                    "path": (unrelated),
                    "before": (stale),
                    "desired_content": (b'value = "stale replacement"\n'),
                    "desired_mode": (stale.mode),
                }),
            ),
            repository_root=mod_workspace,
        )

        tm.fail(outcome)
        tm.that(accepted.read_bytes(), eq=published)
        tm.that(unrelated.read_text(encoding="utf-8"), eq=newer)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_formatter_exception_preserves_preexisting_accepted_progress(
        mod_workspace: Path,
    ) -> None:
        """A later formatter failure leaves accepted and unrelated files intact."""
        accepted = mod_workspace / "accepted.py"
        unrelated = mod_workspace / "unrelated.py"
        source = 'value = "accepted"\n'
        newer = 'value = "newer independent edit"\n'
        tm.ok(u.Cli.atomic_write_text_file(accepted, source))
        tm.ok(u.Cli.atomic_write_text_file(unrelated, newer))

        # A broken candidate is a caller defect the formatter preflight
        # raises as SyntaxError (FlextInfraUtilitiesProtectedEditLinting).
        with flext_infra.FlextInfraTestRunner.nodes.raises(SyntaxError):
            FlextInfraCodemodSemanticApply.publish_planned_edits(
                mod_workspace,
                (
                    m.Infra.SemanticMigrationEdit(
                        file_path=accepted,
                        original_source=source,
                        updated_source="value = (\n",
                        changes=("real formatter rejection",),
                    ),
                ),
            )

        tm.that(accepted.read_text(encoding="utf-8"), eq=source)
        tm.that(unrelated.read_text(encoding="utf-8"), eq=newer)
