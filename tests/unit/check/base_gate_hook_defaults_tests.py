"""Public proof that gate hook defaults survive as class data.

A gate that leaves the five check hooks alone still drops the color signal,
inherits the rest of the environment, leaves undeclared reports in place, and
accepts output with no declared evidence. A gate that replaces the class data
or overrides a reader keeps that replacement.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, ClassVar, override

from flext_infra import config, gates
from tests import c, m, p, tm, u

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraGateHookDefaults:
    """Check-hook defaults and their overrides, observed through ``check``."""

    _KEPT = "FLEXT_GATE_PROBE_KEPT"
    _KEPT_VALUE = "kept"
    _MARKER = "FLEXT_GATE_PROBE_MARKER"
    _MARKER_VALUE = "from-override"
    _REPORT_NAME = "probe.json"

    class _Probe(gates.FlextInfraGates):
        """Run one environment probe without replacing the five hook defaults."""

        gate_id: ClassVar[str] = "probe"
        gate_name: ClassVar[str] = "Probe"

        @override
        def _build_check_command(
            self,
            project_dir: Path,
            ctx: p.Infra.GateContext,
            check_dirs: Sequence[str],
        ) -> Sequence[str]:
            """Print the environment keys the hook defaults control.

            Returns:
                The resulting ``Sequence[str]``.

            """
            _ = project_dir, ctx, check_dirs
            return TestsFlextInfraGateHookDefaults._probe_command()

        @override
        def _parse_check_output(
            self,
            result: p.Cli.CommandOutput,
            project_dir: Path,
            ctx: p.Infra.GateContext,
        ) -> tuple[bool, Sequence[p.Infra.Issue]]:
            """Accept the probe output. The environment is the assertion.

            Returns:
                The resulting ``tuple[bool, Sequence[p.Infra.Issue]]``.

            """
            _ = result, project_dir, ctx
            return True, ()

    class _ThreadProbe(_Probe):
        """Print the native thread knobs the spawned tool receives."""

        @override
        def _build_check_command(
            self,
            project_dir: Path,
            ctx: p.Infra.GateContext,
            check_dirs: Sequence[str],
        ) -> Sequence[str]:
            """Print each declared native thread variable as ``NAME=value``.

            Returns:
                The resulting ``Sequence[str]``.

            """
            _ = project_dir, ctx, check_dirs
            names = repr(c.Infra.NATIVE_TOOL_THREAD_ENVIRONMENT_VARIABLES)
            script = (
                "import os\n"
                f"for name in {names}:\n"
                "    print('THREADS ' + name + '=' + os.environ.get(name, ''))\n"
            )
            return (sys.executable, "-c", script)

    class _ClassDataOverride(_Probe):
        """Replace report, removal, and timeout data without new readers."""

        check_report_filename: ClassVar[str] = "probe.json"
        check_timeout: ClassVar[int] = 1
        check_remove_env_keys: ClassVar[Sequence[str]] = (
            *gates.FlextInfraGates.check_remove_env_keys,
            "FLEXT_GATE_PROBE_KEPT",
        )

    class _FixProbe(_Probe):
        """Emit a distinct native repair with no implicit verification run."""

        can_fix: ClassVar[bool] = True

        @override
        def _build_fix_command(
            self,
            project_dir: Path,
            ctx: p.Infra.GateContext,
            targets: Sequence[str],
        ) -> Sequence[str]:
            """Return a native repair probe.

            Returns:
                The interpreter command carrying this gate's marker.

            """
            _ = project_dir, ctx, targets
            return (sys.executable, "-c", f"print({self.gate_id!r} + '-FIXED')")

    class _FailedFixProbe(_FixProbe):
        """Fail natively so error assembly must retain the real repair receipt."""

        @override
        def _build_fix_command(
            self,
            project_dir: Path,
            ctx: p.Infra.GateContext,
            targets: Sequence[str],
        ) -> Sequence[str]:
            """Return a failing native repair.

            Returns:
                The interpreter command with a distinct failed repair marker.

            """
            _ = project_dir, ctx, targets
            return (
                sys.executable,
                "-c",
                f"print({self.gate_id!r} + '-FAILED'); raise SystemExit(2)",
            )

    class _MissingParser(gates.FlextInfraGates):
        """Exercise the instance parsing hook without implementing it."""

        gate_id: ClassVar[str] = "missing-parser"

        @override
        def _build_check_command(
            self,
            project_dir: Path,
            ctx: p.Infra.GateContext,
            check_dirs: Sequence[str],
        ) -> Sequence[str]:
            """Run a successful tool before encountering the unimplemented hook.

            Returns:
                A native command identifying the gate that lacks a parser.

            """
            _ = project_dir, ctx, check_dirs
            return (sys.executable, "-c", f"print({self.gate_id!r})")

    class _EnvOverride(_Probe):
        """Overlay one marker while the other hook defaults stay inherited."""

        @override
        def _check_env(
            self,
            project_dir: Path,
            ctx: p.Infra.GateContext,
        ) -> Mapping[str, str] | None:
            """Overlay one marker on the inherited environment.

            Returns:
                The resulting ``Mapping[str, str] | None``.

            """
            _ = project_dir, ctx
            return {
                TestsFlextInfraGateHookDefaults._MARKER: (
                    TestsFlextInfraGateHookDefaults._MARKER_VALUE
                ),
            }

    class _ValidateOverride(_Probe):
        """Reject the probe output that the inherited validator accepts."""

        @override
        def _validate_check_report(
            self,
            result: p.Cli.CommandOutput,
            project_dir: Path,
            ctx: p.Infra.GateContext,
            targets: Sequence[str],
        ) -> None:
            """Reject the probe's native stderr marker.

            Raises:
                ValueError: If the probe wrote its native marker.

            """
            _ = project_dir, ctx, targets
            if "NATIVE" in result.stderr:
                msg = "native report rejected"
                raise ValueError(msg)

    class _SlowInherited(_Probe):
        """Spend two seconds so a tiny inherited timeout would kill the probe."""

        @override
        def _build_check_command(
            self,
            project_dir: Path,
            ctx: p.Infra.GateContext,
            check_dirs: Sequence[str],
        ) -> Sequence[str]:
            """Sleep inside the inherited deadline, then finish.

            Returns:
                The resulting ``Sequence[str]``.

            """
            _ = project_dir, ctx, check_dirs
            return (
                sys.executable,
                "-c",
                "import time; time.sleep(2); print('FINISHED')",
            )

    class _ShortTimeout(_Probe):
        """Cut a long sleep off with the replaced timeout.

        A plain timeout keeps a tenth of itself as the TERM, KILL and drain
        reserve inside the deadline; five seconds leaves half a second for
        that, which a contended host still meets, where one second left a
        tenth of a second and the reaping itself overran the deadline.
        """

        check_timeout: ClassVar[int] = 5

        @override
        def _build_check_command(
            self,
            project_dir: Path,
            ctx: p.Infra.GateContext,
            check_dirs: Sequence[str],
        ) -> Sequence[str]:
            """Sleep far past the replaced five-second deadline.

            Returns:
                The resulting ``Sequence[str]``.

            """
            _ = project_dir, ctx, check_dirs
            return (
                sys.executable,
                "-c",
                # The marker is assembled at runtime: an interrupted command's
                # traceback echoes its own source line, so a literal marker in
                # the code would appear in the output without ever printing.
                "import time; time.sleep(120); print('FIN' + 'ISHED')",
            )

    @staticmethod
    def _probe_command() -> Sequence[str]:
        """Return the interpreter command that prints the probed environment.

        Returns:
            The resulting ``Sequence[str]``.

        """
        force = repr(c.Infra.ENV_VAR_FORCE_COLOR)
        kept = repr(TestsFlextInfraGateHookDefaults._KEPT)
        marker = repr(TestsFlextInfraGateHookDefaults._MARKER)
        script = (
            "import os, sys\n"
            "sys.stderr.write('NATIVE\\n')\n"
            "print('PROBE\\t{0}\\t{1}\\t{2}'.format(\n"
            f"    os.environ.get({force}, ''),\n"
            f"    os.environ.get({kept}, ''),\n"
            f"    os.environ.get({marker}, ''),\n"
            "))\n"
        )
        return (sys.executable, "-c", script)

    @staticmethod
    def _project(tmp_path: Path) -> tuple[Path, Path]:
        """Create one project with a Python target and a reports directory.

        Returns:
            The project directory and its reports directory.

        """
        project = tmp_path / "demo"
        source = project / "src"
        source.mkdir(parents=True)
        (source / "sample.py").write_text("value = 1\n", encoding="utf-8")
        reports = project / "reports"
        reports.mkdir()
        u.Tests.initialize_git_repo(project)
        return project, reports

    @staticmethod
    def _context(project: Path, reports: Path) -> p.Infra.GateContext:
        """Build the check context whose reports directory the gate may replace.

        Returns:
            The resulting ``m.Infra.GateContext``.

        """
        return m.Infra.GateContext(repository_root=project, reports_dir=reports)

    def _check_with_replaced_reports(
        self,
        gate_class: type[gates.FlextInfraGates],
        tmp_path: Path,
    ) -> tuple[p.Infra.GateExecution, Path, Path]:
        """Run one gate over a project holding a stale and a kept report.

        Returns:
            The gate execution and the stale- and kept-report paths.

        """
        project, reports = self._project(tmp_path)
        replaced = reports / f"{project.name}-{self._REPORT_NAME}"
        kept_file = reports / f"{project.name}-kept.json"
        replaced.write_text("stale\n", encoding="utf-8")
        kept_file.write_text("stay\n", encoding="utf-8")
        with tm.scope(
            env={
                c.Infra.ENV_VAR_FORCE_COLOR: "forced",
                self._KEPT: self._KEPT_VALUE,
            },
        ):
            execution = gate_class(project).check(
                project,
                self._context(project, reports),
            )
        return execution, replaced, kept_file

    def test_inherited_defaults_still_apply(self, tmp_path: Path) -> None:
        """A gate that does not override the five hooks keeps the old defaults."""
        execution, replaced, kept_file = self._check_with_replaced_reports(
            self._Probe,
            tmp_path,
        )
        tm.ok(execution.result.passed)
        tm.that(execution.raw_output, has="NATIVE")
        tm.that(execution.raw_output, has=f"PROBE\t\t{self._KEPT_VALUE}\t")
        tm.that(execution.raw_output, lacks="forced")
        tm.that(replaced.read_text(encoding="utf-8"), eq="stale\n")
        tm.that(kept_file.read_text(encoding="utf-8"), eq="stay\n")

    def test_native_tools_receive_the_declared_thread_ceiling(
        self, tmp_path: Path
    ) -> None:
        """Every native thread knob carries the configured per-verb ceiling."""
        project, reports = self._project(tmp_path)
        execution = self._ThreadProbe(project).check(
            project,
            self._context(project, reports),
        )
        ceiling = config.Infra.tooling.native_tool_threads
        for name in c.Infra.NATIVE_TOOL_THREAD_ENVIRONMENT_VARIABLES:
            tm.that(execution.raw_output, has=f"THREADS {name}={ceiling}")

    def test_class_data_override_replaces_report_and_env(
        self,
        tmp_path: Path,
    ) -> None:
        """Replaced class data unlinks the named report and drops the extra key."""
        execution, replaced, kept_file = self._check_with_replaced_reports(
            self._ClassDataOverride,
            tmp_path,
        )
        tm.ok(execution.result.passed)
        tm.that(execution.raw_output, has="PROBE\t\t\t")
        tm.that(execution.raw_output, lacks=self._KEPT_VALUE)
        tm.that(execution.raw_output, lacks="forced")
        tm.fail(replaced.exists())
        tm.that(kept_file.read_text(encoding="utf-8"), eq="stay\n")

    def test_method_override_keeps_env_and_validation(self, tmp_path: Path) -> None:
        """A reader override still overlays the environment and rejects the report."""
        project, reports = self._project(tmp_path)
        context = self._context(project, reports)
        with tm.scope(
            env={
                c.Infra.ENV_VAR_FORCE_COLOR: "forced",
                self._KEPT: self._KEPT_VALUE,
            },
        ):
            execution = self._EnvOverride(project).check(project, context)
            tm.ok(execution.result.passed)
            tm.that(
                execution.raw_output,
                has=f"PROBE\t\t{self._KEPT_VALUE}\t{self._MARKER_VALUE}",
            )
            tm.that(execution.raw_output, lacks="forced")
            with u.Tests.raises(ValueError, match="native report rejected"):
                self._ValidateOverride(project).check(project, context)

    @c.Tests.MARK.slow
    def test_inherited_timeout_allows_a_short_command(self, tmp_path: Path) -> None:
        """A two-second probe finishes under the inherited deadline."""
        project, reports = self._project(tmp_path)
        execution = self._SlowInherited(project).check(
            project,
            self._context(project, reports),
        )
        tm.that(execution.raw_output, has="FINISHED")

    @c.Tests.MARK.slow
    def test_replaced_timeout_stops_a_long_command(self, tmp_path: Path) -> None:
        """A gate that replaces ``check_timeout`` is cut off at that deadline."""
        project, reports = self._project(tmp_path)
        execution = self._ShortTimeout(project).check(
            project,
            self._context(project, reports),
        )
        tm.that(execution.raw_output, lacks="FINISHED")
        tm.that(execution.result.duration, lt=30)

    @c.Tests.MARK.parametrize(
        c.ContextScope.OPERATION, ["check", "skip", "fix", "failed-fix"]
    )
    def test_returned_execution_already_has_its_native_receipt(
        self, tmp_path: Path, operation: str
    ) -> None:
        """Direct callers receive durable evidence of only their requested action."""
        project, reports = self._project(tmp_path)
        ctx = self._context(project, reports)
        gate = (
            self._FailedFixProbe(project)
            if operation == "failed-fix"
            else self._FixProbe(project)
        )
        if operation == "check":
            execution = gate.check(project, ctx)
        elif operation == "skip":
            execution = gate.check_files((project / "absent.py",), project, ctx)
        elif operation == "fix":
            execution = gate.fix(project, ctx.model_copy(update={"apply_fixes": True}))
            tm.that(execution.raw_output, has="probe-FIXED", lacks="NATIVE")
        else:
            execution = gate.fix(project, ctx.model_copy(update={"apply_fixes": True}))
            tm.that(execution.raw_output, has="probe-FAILED", lacks="NATIVE")
            tm.that(execution.result.passed, eq=False)
        receipt = reports / f"probe{config.Infra.tooling.raw_check_receipt_suffix}"
        tm.that(execution.raw_receipt, eq=receipt)
        state = u.Cli.atomic_read_binary_file_state(receipt, required=True).unwrap()
        tm.that(state.content, eq=execution.raw_output.encode("utf-8"))
        tm.that(execution.model_dump(mode="json"), lacks="raw_output")

    @c.Tests.MARK.parametrize(
        ("apply_fixes", "check_only"), [(False, False), (True, True)]
    )
    def test_repair_refuses_a_different_operation_before_effects(
        self, tmp_path: Path, *, apply_fixes: bool, check_only: bool
    ) -> None:
        """A repair never becomes a successful preview or a read-only check."""
        project, reports = self._project(tmp_path)
        context = self._context(project, reports).model_copy(
            update={"apply_fixes": apply_fixes, "check_only": check_only}
        )
        with u.Tests.raises(ValueError, match="repair requires"):
            self._FixProbe(project).fix(project, context)
        tm.fail(
            (reports / f"probe{config.Infra.tooling.raw_check_receipt_suffix}").exists()
        )

    def test_failed_receipt_publication_does_not_return_an_execution(
        self, tmp_path: Path
    ) -> None:
        """An unwritable runtime destination fails rather than inventing a path."""
        project, _ = self._project(tmp_path)
        blocker = project / "not-a-directory"
        blocker.write_text("occupied", encoding="utf-8")
        ctx = self._context(project, blocker / "reports")
        with u.Tests.raises(OSError, match="not-a-directory"):
            self._Probe(project).check(project, ctx)

    def test_unimplemented_parser_identifies_the_concrete_gate(
        self, tmp_path: Path
    ) -> None:
        """The instance hook remains polymorphic and names the missing override."""
        project, reports = self._project(tmp_path)
        with u.Tests.raises(
            NotImplementedError, match=r"_MissingParser\._parse_check_output"
        ):
            self._MissingParser(project).check(project, self._context(project, reports))

    @staticmethod
    def test_production_gates_keep_their_declared_defaults() -> None:
        """Pyrefly keeps the environment removals it declared."""
        tm.that(
            tuple(gates.FlextInfraGatesPyrefly.check_remove_env_keys),
            eq=(
                *tuple(gates.FlextInfraGates.check_remove_env_keys),
                c.Infra.ORCHESTRATOR_ENV_PYTHONPATH,
            ),
        )
        tm.that(
            gates.FlextInfraGatesPyrefly.check_report_filename,
            eq="pyrefly.json",
        )
