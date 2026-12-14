"""Observable public pytest report destination contract.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra import config, infra
from tests import c, m, t, tm, u


class TestsFlextInfraPytestRunnerReportDestination:
    """Exercise report destinations through the public workspace test route."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "reports_directory", [None, ".reports/gates/tests"]
    )
    def test_workspace_tests_bind_reports_to_the_requested_destination(
        cached_runner_project: Path,
        monkeypatch: t.Tests.MonkeyPatch,
        *,
        reports_directory: str | None,
    ) -> None:
        """A real suite keeps its receipt, context, and digests at its destination."""
        root = cached_runner_project
        u.Tests.write_project_beads_config(root, "runner-sample")
        u.Tests.git_bootstrap(
            root,
            (
                "remote",
                "set-url",
                c.Infra.GIT_ORIGIN,
                u.Tests.WorktreeFixture.governed_repository_url("runner-sample"),
            ),
        )
        if reports_directory is None:
            monkeypatch.delenv(c.Infra.PYTEST_ENV_REPORTS, raising=False)
        else:
            monkeypatch.setenv(c.Infra.PYTEST_ENV_REPORTS, reports_directory)
        cache = config.Infra.codegen.make.testmon_cache
        reports = (
            cache.reports_directory
            if reports_directory is None
            else Path(reports_directory)
        )

        tm.that(
            tm.ok(
                infra.workspace_tests(
                    m.Infra.WorkspaceTestsRequest(
                        repository_root=root,
                        scope=c.Infra.CodegenConformScope.SELF,
                    ),
                ),
            ),
            eq=0,
        )

        receipts = tuple(
            (root / reports).rglob(c.Infra.GATE_ORIGINAL_RECEIPT_FILENAME),
        )
        tm.that(receipts, length=1)
        evidence = m.Infra.GateCommandEvidence.model_validate_json(
            receipts[0].read_bytes(),
        )
        context = m.Infra.PytestRunContext.model_validate_json(
            (receipts[0].parent / "run-context.json").read_bytes(),
        )
        tm.that(context.report_directory, eq=receipts[0].parent)
        tm.that(context.testmon_db, eq=root / cache.database_filename)
        tm.that(tm.not_none(context.testmon_db).is_file(), truth=True)
        if reports_directory is not None:
            tm.that((root / cache.reports_directory).exists(), eq=False)
        tm.that(evidence.scope, eq="workspace")
        tm.that(evidence.gate, eq=c.Infra.VERB_TEST)
        tm.that(evidence.intent.requested_gates, eq=())
        selection = tm.not_none(evidence.intent.test_selection)
        tm.that(selection.target, eq=cache.target_directory)
        outcome = m.Cli.ProcessOutcome.model_validate_json(
            (receipts[0].parent / "suite-outcome.json").read_bytes(),
        )
        tm.that(evidence.process, eq=outcome)
        tm.that(receipts[0].read_text(encoding=c.DEFAULT_ENCODING), lacks=str(root))
        for report in evidence.reports:
            tm.that(
                report.digest,
                eq=f"sha256:{u.Cli.sha256_bytes((root / report.path).read_bytes())}",
            )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "reports_directory",
        ["", "../outside-reports", "/outside-reports", "linked-reports"],
    )
    def test_workspace_tests_rejects_invalid_report_destinations(
        cached_runner_project: Path,
        monkeypatch: t.Tests.MonkeyPatch,
        *,
        reports_directory: str,
    ) -> None:
        """The public route rejects invalid report paths before running a suite."""
        root = cached_runner_project
        u.Tests.write_project_beads_config(root, "runner-sample")
        u.Tests.git_bootstrap(
            root,
            (
                "remote",
                "set-url",
                c.Infra.GIT_ORIGIN,
                u.Tests.WorktreeFixture.governed_repository_url("runner-sample"),
            ),
        )
        if reports_directory == "linked-reports":
            outside = root.parent / "outside-reports"
            outside.mkdir()
            (root / reports_directory).symlink_to(outside, target_is_directory=True)
        monkeypatch.setenv(c.Infra.PYTEST_ENV_REPORTS, reports_directory)

        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match="reports (must|escapes)"
        ):
            tm.ok(
                infra.workspace_tests(
                    m.Infra.WorkspaceTestsRequest(
                        repository_root=root,
                        scope=c.Infra.CodegenConformScope.SELF,
                    ),
                ),
            )

        cache = config.Infra.codegen.make.testmon_cache
        tm.that((root / cache.database_filename).exists(), eq=False)
        tm.that(tuple(root.rglob("run-context.json")), length=0)
        if reports_directory == "linked-reports":
            tm.that(tuple((root.parent / "outside-reports").iterdir()), length=0)


__all__ = ("TestsFlextInfraPytestRunnerReportDestination",)
