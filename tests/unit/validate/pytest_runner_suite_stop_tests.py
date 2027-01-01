"""Graceful suite stop keeps pytest-testmon progress across bounded runs.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
import sqlite3
import time
from collections.abc import Sequence
from contextlib import closing
from importlib import metadata
from pathlib import Path

from tests import (
    FlextInfraPytestDiagExtractor,
    FlextInfraPytestRunner,
    FlextInfraTestRunner,
    c,
    config,
    m,
    p,
    t,
    tm,
    u,
)


class TestsFlextInfraPytestRunnerSuiteStop:
    """Exercise the real runner around its graceful-stop boundary."""

    @staticmethod
    def _read(path: Path) -> str:
        """Read one published receipt through the files facade.

        Returns:
            The resulting ``str``.

        """
        return tm.ok(u.Cli.files_read_text(path))

    @staticmethod
    def _git_checkout(project: Path) -> None:
        """Initialize the checkout the runner's source discovery requires."""
        u.Tests.git_bootstrap(project, ("init", "-b", c.Infra.GIT_MAIN))

    @staticmethod
    def _persisted(runner: FlextInfraPytestRunner) -> set[str]:
        """Read the passed tests testmon holds with a measured duration.

        testmon names a test by its file path followed by its own ``::`` name.

        Returns:
            The node ids the next selection excludes.

        """
        with closing(
            sqlite3.connect(f"file:{runner.testmon_db}?mode=ro", uri=True),
        ) as connection:
            return {
                name
                for (name,) in connection.execute(
                    "SELECT file.path || test.name FROM test"
                    " JOIN file ON file.id = test.file_id"
                    " WHERE test.failed = 0 AND test.duration IS NOT NULL",
                )
            }

    @staticmethod
    def _spent_runner(project: Path, *, serial: bool) -> FlextInfraPytestRunner:
        """Build the real slow-phase runner whose stop instant has already passed.

        An ordinary phase stops at the instant no child may start (its stop
        reserve is the termination grace itself), so only a phase carrying
        slow items keeps a drain reserve beyond the grace. The entrypoint
        clock spends exactly that reserve: selection still starts, and pytest
        stops dispatch at a durable testmon batch checkpoint, never through the
        deadline SIGTERM.

        Returns:
            The resulting ``FlextInfraPytestRunner``.

        """
        policy = config.Infra.tooling.tools.pytest
        reserve = (
            policy.slow_serial_suite_stop_reserve_seconds
            if serial
            else policy.slow_suite_stop_reserve_seconds
        )
        TestsFlextInfraPytestRunnerSuiteStop._git_checkout(project)
        runner = u.Tests.PytestRunner.runner_for(project, slow_phase=True)
        return runner.model_copy(
            update={
                "started_at_monotonic": time.monotonic()
                - policy.run_timeout_seconds
                + reserve,
            },
        )

    @staticmethod
    def _slow_module(test_names: Sequence[str]) -> str:
        """Render one slow-marked module exercising the fixture package.

        Returns:
            The module source the slow phase selects.

        """
        marker = config.Infra.tooling.tools.pytest.slow_marker
        return (
            "import pytest\n"
            "from runner_sample import answer\n\n"
            f"pytestmark = pytest.mark.{marker}\n\n"
            + "".join(
                f"def {name}() -> None:\n    assert answer() == 42\n\n"
                for name in test_names
            )
        )

    def _published_run(
        self,
        project: Path,
        *,
        expected_raw_exit: FlextInfraTestRunner.nodes.ExitCode,
    ) -> tuple[Path, t.StrTuple, int]:
        """Return the published run, its selection and its executed count.

        Returns:
            The published run, its selection and its executed count.

        """
        reports = config.Infra.codegen.make.testmon_cache.reports_directory
        (bounded,) = (path.parent for path in (project / reports).glob("*/summary.txt"))
        outcome = m.Cli.ProcessOutcome.model_validate_json(
            self._read(bounded / "suite-outcome.json"),
        )
        tm.that(outcome.raw_return_code, eq=expected_raw_exit.value)
        tm.fail(outcome.timed_out)
        tm.that(outcome.forwarded_signal, none=True)
        selected = m.Infra.PytestCollectionManifest.model_validate_json(
            self._read(bounded / "testmon-selection.json"),
        ).node_ids
        executed = m.Infra.TestmonRunAccounting.model_validate_json(
            self._read(bounded / "run-accounting.json"),
        ).executed_count
        return bounded, selected, executed

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_interrupted_startup_preserves_exit_without_completed_reports(
        cached_runner_project: Path,
    ) -> None:
        """An actual startup interruption is not a completed failing suite."""
        abort_message = "suite interrupted before session startup completed"
        (cached_runner_project / "conftest.py").write_text(
            "import pytest\n"
            "def pytest_sessionstart(session: pytest.Session) -> None:\n"
            "    if not session.config.option.collectonly:\n"
            f"        pytest.exit({abort_message!r}, "
            "returncode=pytest.ExitCode.INTERRUPTED)\n",
            encoding=c.DEFAULT_ENCODING,
        )
        TestsFlextInfraPytestRunnerSuiteStop._git_checkout(cached_runner_project)
        runner = u.Tests.PytestRunner.runner_for(cached_runner_project)

        result = runner.execute()

        tm.that(
            tm.ok(result),
            eq=FlextInfraTestRunner.nodes.ExitCode.INTERRUPTED.value,
        )
        reports = config.Infra.codegen.make.testmon_cache.reports_directory
        (outcome_path,) = (cached_runner_project / reports).glob(
            "*/suite-outcome.json",
        )
        outcome = m.Cli.ProcessOutcome.model_validate_json(
            tm.ok(u.Cli.files_read_text(outcome_path)),
        )
        tm.that(
            outcome.raw_return_code,
            eq=FlextInfraTestRunner.nodes.ExitCode.INTERRUPTED.value,
        )
        tm.fail(outcome.timed_out)
        tm.that(outcome.forwarded_signal, none=True)
        tm.that(
            tm.ok(u.Cli.files_read_text(outcome_path.parent / "pytest.log")),
            has=abort_message,
        )
        tm.fail((outcome_path.parent / "junit.xml").exists())
        tm.fail((outcome_path.parent / "summary.txt").exists())
        tm.fail((outcome_path.parent / "run-accounting.json").exists())

    def _testmon_batch_size(self) -> int:
        """Read the installed testmon batch size from its source declaration.

        Returns:
            The positive literal batch size declared by the installed distribution.

        Raises:
            TypeError: If the declaration is not a literal positive integer.

        """
        distribution = metadata.distribution("pytest-testmon")
        installed_files = tm.not_none(distribution.files)
        (batch_owner,) = (
            entry
            for entry in installed_files
            if entry.as_posix() == "testmon/testmon_core.py"
        )
        batch_source = Path(str(distribution.locate_file(batch_owner)))
        tree = ast.parse(self._read(batch_source), filename=str(batch_source))
        (declaration,) = (
            statement
            for statement in tree.body
            if isinstance(statement, ast.Assign)
            and any(
                isinstance(name, ast.Name) and name.id == "TEST_BATCH_SIZE"
                for name in statement.targets
            )
        )
        literal = declaration.value
        if not isinstance(literal, ast.Constant):
            msg = "TEST_BATCH_SIZE must be a literal constant"
            raise TypeError(msg)
        batch_size = literal.value
        if not isinstance(batch_size, int) or isinstance(batch_size, bool):
            msg = "TEST_BATCH_SIZE must be an integer"
            raise TypeError(msg)
        tm.that(batch_size > 0, truth=True)
        return batch_size

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_native_xdist_controller_stops_with_one_worker(
        pytester: t.Tests.Pytester,
    ) -> None:
        """A single admitted worker still exercises pytest's xdist controller."""
        test_names = tuple(f"test_item_{index}" for index in range(6))
        pytester.makepyfile(
            "\n\n".join(f"def {name}():\n    pass" for name in test_names),
        )
        result = pytester.runpytest_subprocess(
            "-v",
            "-n",
            "1",
            "-p",
            c.Infra.PYTEST_COLLECTION_PLUGIN,
            f"{c.Infra.PYTEST_SUITE_STOP_OPTION}=0",
        )
        tm.that(result.ret, eq=FlextInfraTestRunner.nodes.ExitCode.INTERRUPTED)
        tm.that(result.stdout.str(), has=["[gw0]", "suite stop instant"])
        executed = result.parseoutcomes().get("passed", 0)
        tm.that(executed, gt=0, lt=len(test_names))

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "request_parallel", [True, False], ids=["parallel-request", "serial-request"]
    )
    def test_suite_stop_instant_persists_the_executed_prefix(
        self,
        cached_runner_project: Path,
        *,
        request_parallel: bool,
    ) -> None:
        """A run reaching its stop instant ends itself and testmon keeps progress.

        pytest must report a red incomplete run, and the testmon database must
        hold every executed test, so the next selection excludes them.
        """
        TestsFlextInfraPytestRunnerSuiteStop._git_checkout(cached_runner_project)
        u.Tests.PytestRunner.declare_worker_ceiling(
            cached_runner_project, 2 if request_parallel else 1
        )
        runner = u.Tests.PytestRunner.runner_for(cached_runner_project)
        workers = runner.parallel_worker_budget(config.Infra.tooling.tools.pytest)
        distributed = workers > 1
        # Both dispatches stay far below one testmon batch: the stop must
        # never wait for a batch-size flush. xdist flushes every worker
        # through its shutdown marker; a single process makes its next item
        # the last one, which testmon flushes on teardown.
        count = workers * 4 + 1
        tm.that(count, lt=self._testmon_batch_size())
        target = config.Infra.codegen.make.testmon_cache.target_directory
        (cached_runner_project / target / "test_budget.py").write_text(
            self._slow_module(
                tuple(f"test_budget_{index}" for index in range(count)),
            ),
            encoding="utf-8",
        )
        runner = self._spent_runner(cached_runner_project, serial=not distributed)
        tm.that(
            tm.ok(runner.execute()),
            eq=FlextInfraTestRunner.nodes.ExitCode.INTERRUPTED.value,
        )

        bounded, selected, executed = self._published_run(
            cached_runner_project,
            expected_raw_exit=FlextInfraTestRunner.nodes.ExitCode.INTERRUPTED,
        )
        tm.that(executed, gt=0)
        tm.that(executed, lt=len(selected))
        command = self._read(bounded / "command.txt")
        if distributed:
            tm.that(command, has=f"-n {workers}")
            tm.that(
                self._read(bounded / "pytest.log"),
                has=["[gw0]", "[gw1]", "suite stop instant"],
            )
        else:
            tm.that(command, has="-n 0")
        tm.that(
            self._read(bounded / "summary.txt"),
            has=[
                "outcome=incomplete",
                f"selected={len(selected)}",
                f"executed={executed}",
                "accounting_complete=False",
                "failed=0",
            ],
        )

        # pytest-testmon's durable record is what the next selection excludes:
        # collected-but-unexecuted tests keep a row without a measured duration.
        persisted = self._persisted(runner)
        tm.that(len(persisted), eq=executed)
        tm.ok(persisted <= set(selected))

    @FlextInfraTestRunner.nodes.mark.slow
    def test_stop_instant_after_the_last_selected_test_completes_the_run(
        self,
        cached_runner_project: Path,
    ) -> None:
        """A stop requested on the last selected test's teardown ends nothing.

        The slow phase selects one slow test, so the serial dispatch applies
        and the stop request lands after the whole selection executed and
        passed: the accounting is complete and the run is green although
        pytest still reports its interrupt.
        """
        target = config.Infra.codegen.make.testmon_cache.target_directory
        (cached_runner_project / target / "test_last_selected.py").write_text(
            self._slow_module(("test_last_selected",)),
            encoding="utf-8",
        )
        runner = self._spent_runner(cached_runner_project, serial=True)

        tm.that(
            tm.ok(runner.execute()),
            eq=FlextInfraTestRunner.nodes.ExitCode.OK.value,
        )

        bounded, selected, executed = self._published_run(
            cached_runner_project,
            expected_raw_exit=FlextInfraTestRunner.nodes.ExitCode.OK,
        )
        tm.that(executed, eq=len(selected))
        tm.that(
            self._read(bounded / "summary.txt"),
            has=[
                "outcome=executed",
                f"selected={len(selected)}",
                f"executed={executed}",
                "accounting_complete=True",
                "failed=0",
                "exit=0",
            ],
        )

    @staticmethod
    def _hanging_runner(project: Path) -> FlextInfraPytestRunner:
        """Leave selection and suite startup time before the shutdown reserve.

        Returns:
            The resulting ``FlextInfraPytestRunner``.

        """
        TestsFlextInfraPytestRunnerSuiteStop._git_checkout(project)
        runner = u.Tests.PytestRunner.runner_for(project)
        policy = runner.pytest_policy()
        return runner.model_copy(
            update={
                "started_at_monotonic": time.monotonic()
                - policy.run_timeout_seconds
                + policy.termination_grace_seconds
                + 6 * policy.ordinary_timeout_seconds,
            },
        )

    @FlextInfraTestRunner.nodes.mark.slow
    def test_deadline_before_any_item_completes_reports_the_timeout(
        self,
        cached_runner_project: Path,
        fixture_tree: p.Tests.FixtureTree,
    ) -> None:
        """A timeout whose JUnit holds no testcase is unfinished, not accounted."""
        target = config.Infra.codegen.make.testmon_cache.target_directory
        fixture_tree(
            "pytest-runner-hanging-first",
            destination=cached_runner_project / target,
        )
        # A second worker would complete the project's own item meanwhile.
        (cached_runner_project / target / "test_runtime.py").unlink()
        runner = self._hanging_runner(cached_runner_project)

        result = tm.ok(runner.execute())
        tm.that(result, ne=0)

        reports = config.Infra.codegen.make.testmon_cache.reports_directory
        (bounded,) = (
            path.parent
            for path in (cached_runner_project / reports).glob("*/summary.txt")
        )
        outcome = m.Cli.ProcessOutcome.model_validate_json(
            self._read(bounded / "suite-outcome.json"),
        )
        tm.that(outcome.raw_return_code, eq=result)
        tm.that(outcome.timed_out, truth=True)
        tm.that(self._read(bounded / "summary.txt"), has="outcome=interrupted")
        tm.fail((bounded / "run-accounting.json").exists())

    @FlextInfraTestRunner.nodes.mark.slow
    def test_deadline_inside_a_fixture_publishes_the_executed_prefix(
        self,
        cached_runner_project: Path,
        fixture_tree: p.Tests.FixtureTree,
    ) -> None:
        """A fixture still running at the deadline ends through pytest's interrupt.

        A setup fixture is not bounded by the per-item call timeout, so the
        process deadline's interruption lands inside it. The suite must still
        write its JUnit report and durable Testmon prefix while remaining
        red, never ``executed=unknown``.
        """
        target = config.Infra.codegen.make.testmon_cache.target_directory
        fixture_tree(
            "pytest-runner-hanging-fixture",
            destination=cached_runner_project / target,
        )
        runner = self._hanging_runner(cached_runner_project)

        result = tm.ok(runner.execute())
        tm.that(result, ne=0)

        reports = config.Infra.codegen.make.testmon_cache.reports_directory
        (bounded,) = (
            path.parent
            for path in (cached_runner_project / reports).glob("*/summary.txt")
        )
        outcome = m.Cli.ProcessOutcome.model_validate_json(
            self._read(bounded / "suite-outcome.json"),
        )
        tm.that(outcome.raw_return_code, eq=result)
        tm.that(outcome.timed_out, truth=True)
        tm.that((bounded / "junit.xml").is_file(), truth=True)
        summary = self._read(bounded / "summary.txt")
        tm.that(summary, has="outcome=incomplete")
        tm.that(summary, lacks="executed=unknown")
        persisted = self._persisted(runner)
        tm.that(
            "tests/test_hanging_fixture.py::test_a_completes" in persisted,
            truth=True,
        )

    @staticmethod
    def test_interrupted_report_log_keeps_the_in_flight_item_reported(
        tmp_path: Path,
    ) -> None:
        """An interrupted suite retains its setup-only tail instead of failing."""
        report_log = tmp_path / "events.jsonl"
        rows = (
            ("tests/test_a.py::test_done", ("setup", "call", "teardown")),
            ("tests/test_b.py::test_in_flight", ("setup",)),
        )
        event_rows = "".join(
            m.Infra.PytestReportEvent.model_validate(
                {
                    "$report_type": "TestReport",
                    "nodeid": nodeid,
                    "when": phase,
                    "outcome": "passed",
                },
            ).model_dump_json(by_alias=True)
            + "\n"
            for nodeid, phases in rows
            for phase in phases
        )
        finish = m.Infra.PytestReportEvent.model_validate({
            "$report_type": "SessionFinish",
            "exitstatus": c.Infra.PytestExitCode.OK,
        }).model_dump_json(by_alias=True)
        report_log.write_text(f"{event_rows}{finish}\n", encoding=c.DEFAULT_ENCODING)
        report_log.with_suffix(c.Infra.PYTEST_WARNING_EVENTS_SUFFIX).write_text(
            "",
            encoding=c.DEFAULT_ENCODING,
        )
        with FlextInfraTestRunner.nodes.raises(
            ValueError, match="incomplete pytest lifecycle"
        ):
            FlextInfraPytestDiagExtractor.extract_report_log(
                report_log,
                interrupted=False,
            )
        report_log.write_text(event_rows, encoding=c.DEFAULT_ENCODING)
        diagnostics = tm.ok(
            FlextInfraPytestDiagExtractor.extract_report_log(
                report_log,
                interrupted=True,
            ),
        )
        tm.that(
            diagnostics.reported_node_ids,
            has="tests/test_b.py::test_in_flight",
        )
