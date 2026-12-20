"""Failed codemod passes retain accepted writes for fix-forward.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra import FlextInfraCli
from flext_infra.codemod import FlextInfraCodemodSemanticApply
from flext_infra.transformers import FlextInfraTransformersSemantic
from tests import c, m, t, tm, u


class TestsFlextInfraFailedInvocationProgress:
    """Failures preserve accepted progress and newer independent source states."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_mod_unknown_selection_fails_before_effects(
        mod_workspace: Path,
        capsys: t.Tests.CaptureFixture[str],
    ) -> None:
        """An unknown selection neither publishes evidence nor rewrites source."""
        catalog = mod_workspace / c.Infra.CODEMOD_TEXT_RULES_RELPATH
        catalog.parent.mkdir(parents=True, exist_ok=True)
        catalog.write_text(
            "rules:\n  - id: known\n    include: ['guide.md']\n"
            "    find: 'old-marker'\n    replace: 'new-marker'\n",
            encoding=c.DEFAULT_ENCODING,
        )
        sample = mod_workspace / "sample.py"
        before = sample.read_bytes()
        exit_code = FlextInfraCli.infra_main([
            "refactor",
            "mod",
            "--repository-root",
            str(mod_workspace),
            "--rule-ids",
            "missing-rule-id",
        ])
        capture = capsys.readouterr()
        console = capture.out + capture.err
        tm.that(exit_code, ne=0, msg=console)
        tm.that(console, has="unknown text rule IDs")
        tm.that(console, lacks="mod: start")
        tm.that(sample.read_bytes(), eq=before)
        tm.that(
            (mod_workspace / c.Infra.MOD_SCAN_REPORT_RELATIVE_PATH).exists(),
            eq=False,
        )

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
