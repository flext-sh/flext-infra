"""Coverage verb contract of the public cached-pytest runner.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from tests import c, config, m, tm, u


class TestsFlextInfraPytestRunnerCoverage:
    """Exercise the real coverage pass and its published accounting."""

    @staticmethod
    def _install_branch_consumer(project: Path) -> None:
        """Install the two-branch consumer fixture as the project package."""
        source = (
            Path(__file__).resolve().parents[2]
            / "fixtures"
            / "pytest-branch-coverage"
            / "consumer.py"
        )
        package = project / c.Infra.DEFAULT_SRC_DIR / "runner_sample"
        (package / "__init__.py").write_bytes(source.read_bytes())

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_coverage_verb_publishes_artifact_without_testmon(
        cached_runner_project: Path,
    ) -> None:
        """The coverage pass runs its own process: real artifact, zero testmon."""
        codegen = config.Infra.codegen
        cache = codegen.make.testmon_cache
        reports_root = cached_runner_project / cache.reports_directory
        TestsFlextInfraPytestRunnerCoverage._install_branch_consumer(
            cached_runner_project,
        )
        runner = u.Tests.PytestRunner.runner_for(cached_runner_project)

        exit_code = tm.ok(runner.execute_coverage())

        tm.that(exit_code, eq=0)
        latest_name = tm.ok(u.Cli.files_read_text(reports_root / "latest.txt")).strip()
        coverage = reports_root / latest_name / "coverage.xml"
        tm.ok(coverage.is_file())
        tm.ok(coverage.stat().st_size > 0)
        measured = tm.not_none(u.Infra.junit_report_root(coverage))
        tm.that(measured.attrib["branches-valid"], eq="2")
        tm.that(measured.attrib["branches-covered"], eq="1")
        summary_text = u.Tests.PytestRunner.summary(reports_root)
        tm.that(summary_text, has=["executed=1", "failed=0", "exit=0"])
        command = tm.ok(
            u.Cli.files_read_text(reports_root / latest_name / "command.txt"),
        )
        tm.that(command, has="--cov")
        tm.fail("--testmon" in command)
        inventory_command = runner.build_selection_command(
            report_log=reports_root / latest_name / "testmon-inventory.events.jsonl",
            manifest_path=reports_root / latest_name / "testmon-inventory.json",
            complete=True,
            execution_mode=c.Infra.PytestExecutionMode.COVERAGE,
        )
        tm.that(
            [arg for arg in inventory_command if arg.startswith("--testmon")],
            eq=[],
        )
        tm.that(
            (reports_root / latest_name / "testmon-inventory.json").is_file(),
            eq=True,
        )
        tm.fail(tm.not_none(runner.testmon_db).exists())

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_branch_policy_stays_compatible_with_incremental_testmon(
        cached_runner_project: Path,
    ) -> None:
        """The branch-coverage consumer passes an incremental run that records testmon.

        The same generated branch policy remains compatible with incremental
        Testmon: its recorder disables configuration and pytest-cov is absent.
        """
        TestsFlextInfraPytestRunnerCoverage._install_branch_consumer(
            cached_runner_project,
        )
        incremental = u.Tests.PytestRunner.runner_for(cached_runner_project)
        tm.that(
            tm.ok(incremental.execute()),
            eq=flext_infra.FlextInfraTestRunner.nodes.ExitCode.OK.value,
        )
        tm.ok(tm.not_none(incremental.testmon_db).is_file())

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_failed_coverage_suite_preserves_original_failure_and_accounting(
        cached_runner_project: Path,
    ) -> None:
        """No-cov-on-fail omits coverage without hiding the failed test evidence."""
        runner = u.Tests.PytestRunner.runner_for(cached_runner_project)
        (cached_runner_project / runner.target / "test_coverage_failure.py").write_text(
            "def test_coverage_failure() -> None:\n"
            "    assert False, 'original coverage suite failure'\n",
            encoding="utf-8",
        )

        exit_code = tm.ok(runner.execute_coverage())

        tm.that(exit_code, ne=0)
        reports_root = cached_runner_project / runner.reports
        latest_name = tm.ok(u.Cli.files_read_text(reports_root / "latest.txt")).strip()
        report_dir = reports_root / latest_name
        outcome = m.Cli.ProcessOutcome.model_validate_json(
            tm.ok(u.Cli.files_read_text(report_dir / "suite-outcome.json")),
        )
        tm.that(outcome.raw_return_code, eq=exit_code)
        tm.fail(outcome.timed_out)
        tm.that(outcome.forwarded_signal, none=True)
        accounting = m.Infra.TestmonRunAccounting.model_validate_json(
            tm.ok(u.Cli.files_read_text(report_dir / "run-accounting.json")),
        )
        tm.that(accounting.executed_count, eq=accounting.reported_count)
        tm.ok(accounting.executed_count > 0)
        tm.that(accounting.inventory_count, none=True)
        tm.fail((report_dir / "coverage.xml").exists())
        # failed-tests.txt names each failed case; errors.txt keeps its trace.
        tm.that(
            tm.ok(u.Cli.files_read_text(report_dir / "failed-tests.txt")),
            has="test_coverage_failure",
        )
        tm.that(
            tm.ok(u.Cli.files_read_text(report_dir / "errors.txt")),
            has="original coverage suite failure",
        )
        tm.that(
            u.Tests.PytestRunner.summary(reports_root),
            has=["failed=1", "accounting_complete=True", f"exit={exit_code}"],
        )
        tm.fail(tm.not_none(runner.testmon_db).exists())
