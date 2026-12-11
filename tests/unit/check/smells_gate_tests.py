"""Fail-closed public behavior for the qlty smells gate.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import signal
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import override

from flext_infra.check import FlextInfraGateRegistry, FlextInfraWorkspaceChecker
from flext_infra.gates import FlextInfraGatesSmells
from tests import c, m, p, t, tm, u

pytestmark = c.Tests.MARK.slow


class TestsFlextInfraSmellsGate:
    """Exercise observable gate behavior with the real setup-provisioned tool."""

    class _TerminatedAfterScan(u.Cli):
        """Run the real scanner, then terminate its supervisor with SIGTERM."""

        @classmethod
        @override
        def run_raw(
            cls,
            cmd: Sequence[str],
            cwd: t.Cli.TextPath | None = None,
            timeout: int | None = None,
            *,
            options: p.Cli.ProcessOptions | None = None,
            capture: bool = True,
            env: Mapping[str, str] | None = None,
            remove_env_keys: Sequence[str] | None = None,
        ) -> p.Result[p.Cli.CommandOutput]:
            """Retain the scanner streams and the supervisor's real signal status.

            Returns:
                The unmodified native process result.

            """
            return super().run(
                (
                    "sh",
                    "-c",
                    (
                        '"$@"\n'
                        "status=$?\n"
                        'if [ "$status" -ne 0 ]; then exit "$status"; fi\n'
                        'kill -TERM "$$"\n'
                    ),
                    c.Infra.QLTY_BINARY,
                    *cmd,
                ),
                m.Cli.RunRequest.model_validate({
                    **(
                        m.Cli.ProcessOptions.model_validate(
                            options, from_attributes=True
                        ).model_dump()
                        if options is not None
                        else {}
                    ),
                    "cwd": cwd,
                    "timeout": timeout,
                    "check": False,
                    "output": c.Cli.ProcessOutputMode.TEXT
                    if capture
                    else c.Cli.ProcessOutputMode.INHERIT,
                    "env": env,
                    "remove_env_keys": remove_env_keys or (),
                }),
            )

    @u.Tests.fixture
    @staticmethod
    def smells_project(
        tmp_path: Path,
    ) -> Path:
        """One declared project inside ``tmp_path`` for qlty to scan.

        Returns:
            The resulting ``Path``.

        """
        name = f"smells-{tmp_path.name}"
        return u.Tests.mk_project(
            tmp_path,
            name,
            pyproject=f'[project]\nname = "{name}"\nversion = "0.1.0"\n',
            with_src=True,
        )

    @staticmethod
    def _detector_config(root: Path) -> p.ConfigDocument:
        """Read the same merged native configuration that the scanner loads.

        Returns:
            The resulting ``m.ConfigDocument``.

        """
        output = tm.ok(
            u.Cli.run(
                [c.Infra.QLTY_BINARY, "config", "show"],
                m.Cli.RunRequest(cwd=root, check=True),
            )
        )
        path = root / "effective-qlty.yaml"
        path.write_text(output.stdout, encoding=c.DEFAULT_ENCODING)
        return tm.ok(u.Cli.config_load(path, expand_env=False))

    @staticmethod
    def _comparison_rule(config: p.ConfigDocument, rule: str) -> t.JsonMapping:
        """Follow Qlty's language override, enablement, then global precedence.

        Returns:
            The resulting ``t.JsonMapping``.

        """
        override = u.Cli.json_deep_mapping(
            config.data,
            "language",
            "python",
            "smells",
            rule,
        )
        if override and (
            override["enabled"] is False or override["threshold"] is not None
        ):
            return override
        return u.Cli.json_deep_mapping(config.data, "smells", rule)

    @classmethod
    def _comparison_config(cls, root: Path, variation: str) -> p.ConfigDocument:
        """Vary only temporary input, deriving every threshold from native config.

        Returns:
            The resulting ``m.ConfigDocument``.

        """
        config = cls._detector_config(root)
        if variation == "current":
            return config
        overrides: t.JsonDict = {}
        for rule in ("identical_code", "similar_code"):
            selected = cls._comparison_rule(config, rule)
            changed: t.JsonDict = {
                "enabled": selected["enabled"]
                if variation == "raised"
                or (variation == "similar-only" and rule == "similar_code")
                else False,
            }
            if variation == "raised" and selected["enabled"] is True:
                tm.ok(type(selected["threshold"]) is int)
                changed["threshold"] = tm.ok(u.parse(selected["threshold"], int)) * 2
            overrides[rule] = changed
        if variation == "raised":
            nodes = u.Cli.json_walk_path(
                config.data,
                ("language", "python", "smells", "duplication", "nodes_threshold"),
            )
            if nodes is None:
                nodes = u.Cli.json_walk_path(
                    config.data,
                    ("smells", "duplication", "nodes_threshold"),
                )
            tm.ok(type(nodes) is int)
            overrides["duplication"] = {
                "nodes_threshold": tm.ok(u.parse(nodes, int)) * 2,
            }
        path = root / c.Infra.QLTY_CONFIG_DIRNAME / c.Infra.QLTY_CONFIG_FILENAME
        tm.ok(
            u.Cli.toml_write_mapping(
                path,
                u.config_merge(
                    tm.ok(u.Cli.toml_read_json(path)),
                    {
                        "smells": overrides,
                        "language": {"python": {"smells": overrides}},
                    },
                ),
            ),
        )
        return cls._detector_config(root)

    @classmethod
    def _write_comparisons(cls, config: p.ConfigDocument, package: Path) -> bool:
        """Two real functions exceed configured line and AST-node limits.

        Returns:
            The resulting ``bool``.

        """
        language = u.Cli.json_deep_mapping(config.data, "language", "python")
        mode = u.Cli.json_walk_path(language, ("smells", "mode"))
        if mode is None:
            mode = u.Cli.json_walk_path(config.data, ("smells", "mode"))
        identical = cls._comparison_rule(config, "identical_code")
        similar = cls._comparison_rule(config, "similar_code")
        limits = [
            rule["threshold"]
            for rule in (identical, similar)
            if rule["enabled"] is True
        ]
        nodes = u.Cli.json_walk_path(
            language,
            ("smells", "duplication", "nodes_threshold"),
        )
        limits.append(
            nodes
            if nodes is not None
            else u.Cli.json_walk_path(
                config.data,
                ("smells", "duplication", "nodes_threshold"),
            ),
        )
        tm.ok(all(type(limit) is int for limit in limits))
        statements = max(tm.ok(u.parse(limit, int)) for limit in limits) + 1
        body = "\n".join(f"    value += {index}" for index in range(statements))
        for index, name in enumerate(("first.py", "second.py")):
            function = (
                "repeated" if identical["enabled"] is True else f"repeated_{index}"
            )
            (package / name).write_text(
                f"def {function}(value):\n{body}\n    return value\n",
                encoding=c.DEFAULT_ENCODING,
            )
        return (
            language["enabled"] is True
            and mode != "disabled"
            and (identical["enabled"] is True or similar["enabled"] is True)
        )

    @staticmethod
    def _assert_native_span(original: t.JsonMapping, retained: t.JsonMapping) -> None:
        """Compare raw protocol coordinates without the production span parser."""
        original_physical = u.Cli.json_deep_mapping(original, "physicalLocation")
        retained_physical = u.Cli.json_deep_mapping(retained, "physicalLocation")
        tm.that(
            u.Cli.json_pick_str(
                u.Cli.json_deep_mapping(retained_physical, "artifactLocation"),
                "uri",
            ),
            eq=u.Cli.json_pick_str(
                u.Cli.json_deep_mapping(original_physical, "artifactLocation"),
                "uri",
            ),
        )
        original_region = u.Cli.json_deep_mapping(original_physical, "region")
        retained_region = u.Cli.json_deep_mapping(retained_physical, "region")
        for coordinate in ("startLine", "startColumn", "endLine", "endColumn"):
            tm.that(coordinate in retained_region, eq=coordinate in original_region)
            tm.that(retained_region.get(coordinate), eq=original_region.get(coordinate))

    @classmethod
    def _assert_native_result(
        cls,
        original: t.JsonMapping,
        retained: t.JsonMapping,
    ) -> None:
        """Retain every primary and comparison location in native order."""
        for key in ("locations", "relatedLocations"):
            native_locations = u.Cli.json_deep_mapping_list(original, key)
            emitted_locations = u.Cli.json_deep_mapping_list(retained, key)
            tm.that(len(emitted_locations), eq=len(native_locations))
            for observed, emitted in zip(
                native_locations,
                emitted_locations,
                strict=True,
            ):
                cls._assert_native_span(observed, emitted)

    @staticmethod
    def _ctx(root: Path) -> p.Infra.GateContext:
        return m.Infra.GateContext(repository_root=root, reports_dir=root / "reports")

    @staticmethod
    def _package(project: Path) -> Path:
        return project / "src" / project.name.replace("-", "_")

    @staticmethod
    def test_registry_exposes_the_canonical_gate() -> None:
        """Test registry exposes the canonical gate."""
        gate = FlextInfraGateRegistry.default().get("smells")
        tm.ok(gate is FlextInfraGatesSmells)

    def test_missing_project_configuration_is_a_blocking_failure(
        self,
        tmp_path: Path,
        smells_project: Path,
    ) -> None:
        """Test missing project configuration is a blocking failure."""
        execution = FlextInfraGatesSmells(tmp_path).check(
            smells_project,
            self._ctx(tmp_path),
        )

        tm.fail(execution.result.passed)
        tm.that(execution.outcome, eq=c.Infra.ToolOutcome.ERROR)
        tm.that(len(execution.issues), eq=1)
        tm.that(execution.issues[0].severity, eq=str(c.Infra.GateSeverity.ERROR.value))
        tm.that(
            "generated qlty configuration is absent" in execution.issues[0].message,
            eq=True,
        )

    def test_invalid_project_configuration_is_an_operational_error(
        self,
        tmp_path: Path,
        smells_project: Path,
    ) -> None:
        """Preserve the real scanner's failed configuration parse and receipt."""
        self._configure(tmp_path)
        config_path = (
            tmp_path / c.Infra.QLTY_CONFIG_DIRNAME / c.Infra.QLTY_CONFIG_FILENAME
        )
        config_path.write_text("[", encoding=c.DEFAULT_ENCODING)

        execution = FlextInfraGatesSmells(tmp_path).check(
            smells_project,
            self._ctx(tmp_path),
        )

        tm.fail(execution.result.passed)
        tm.that(execution.outcome, eq=c.Infra.ToolOutcome.ERROR)
        process = tm.not_none(execution.process)
        tm.fail(process.raw_return_code == c.Cli.EXIT_CODE_SUCCESS)
        tm.ok(bool(execution.raw_output.strip()))
        receipt = tm.not_none(execution.raw_receipt)
        tm.that(
            receipt.read_text(encoding=c.DEFAULT_ENCODING),
            eq=execution.raw_output,
        )

    @staticmethod
    def _configure(root: Path) -> None:
        tm.ok(
            u.Cli.run(["git", "init", "-q", str(root)], m.Cli.RunRequest()).map(
                lambda _out: True
            )
        )
        config_dir = root / c.Infra.QLTY_CONFIG_DIRNAME
        config_dir.mkdir()
        generated_config = (
            Path(__file__).resolve().parents[3]
            / c.Infra.QLTY_CONFIG_DIRNAME
            / c.Infra.QLTY_CONFIG_FILENAME
        )
        (config_dir / c.Infra.QLTY_CONFIG_FILENAME).write_text(
            generated_config.read_text(encoding=c.DEFAULT_ENCODING),
            encoding=c.DEFAULT_ENCODING,
        )

    def test_zero_findings_scan_is_a_pass(
        self,
        tmp_path: Path,
        smells_project: Path,
    ) -> None:
        """Test zero findings scan is a pass."""
        self._configure(tmp_path)

        execution = FlextInfraGatesSmells(tmp_path).check(
            smells_project,
            self._ctx(tmp_path),
        )

        tm.ok(execution.result.passed)
        tm.that(execution.outcome, eq=c.Infra.ToolOutcome.CLEAN)
        tm.that(
            tm.not_none(execution.process).raw_return_code,
            eq=c.Cli.EXIT_CODE_SUCCESS,
        )
        tm.that(len(execution.issues), eq=0)

    def test_finding_states_the_concrete_problem_and_the_fix(
        self,
        tmp_path: Path,
        smells_project: Path,
    ) -> None:
        """Test finding states the concrete problem and the fix."""
        self._configure(tmp_path)
        # qlty's built-in method-shape smell caps parameters at five; a
        # 16-parameter declaration sits far outside that external contract.
        params = ", ".join(f"p{index}" for index in range(16))
        (self._package(smells_project) / "wide.py").write_text(
            f"def wide({params}):\n    return p0\n",
            encoding=c.DEFAULT_ENCODING,
        )

        execution = FlextInfraGatesSmells(tmp_path).check(
            smells_project,
            self._ctx(tmp_path),
        )

        tm.fail(execution.result.passed)
        tm.that(execution.outcome, eq=c.Infra.ToolOutcome.FINDINGS)
        tm.that(
            tm.not_none(execution.process).raw_return_code,
            eq=c.Cli.EXIT_CODE_SUCCESS,
        )
        messages = [issue.message for issue in execution.issues]
        tm.ok(any("wide" in message for message in messages))
        tm.fail(any("{" in message for message in messages))
        tm.ok(all(" Fix: " in message for message in messages))

    def test_signal_retains_every_published_finding_and_native_receipt(
        self,
        tmp_path: Path,
        smells_project: Path,
    ) -> None:
        """A real SIGTERM retains the completed scanner's findings and fails."""
        self._configure(tmp_path)
        config_path = (
            tmp_path / c.Infra.QLTY_CONFIG_DIRNAME / c.Infra.QLTY_CONFIG_FILENAME
        )
        comparison_policy: t.JsonDict = {
            "mode": "block",
            "identical_code": {"enabled": True},
        }
        tm.ok(
            u.Cli.toml_write_mapping(
                config_path,
                u.config_merge(
                    tm.ok(u.Cli.toml_read_json(config_path)),
                    {
                        "smells": comparison_policy,
                        "language": {
                            "python": {"enabled": True, "smells": comparison_policy},
                        },
                    },
                ),
            ),
        )
        tm.ok(
            self._write_comparisons(
                self._detector_config(tmp_path),
                self._package(smells_project),
            ),
        )
        completed = FlextInfraGatesSmells(tmp_path).check(
            smells_project,
            u.Tests.gate_context(tmp_path, tmp_path / "completed"),
        )
        tm.that(completed.outcome, eq=c.Infra.ToolOutcome.FINDINGS)
        tm.ok(bool(completed.issues))

        interrupted = FlextInfraGatesSmells(
            tmp_path,
            runner=self._TerminatedAfterScan,
        ).check(
            smells_project,
            u.Tests.gate_context(tmp_path, tmp_path / "interrupted"),
        )

        tm.fail(interrupted.result.passed)
        tm.that(interrupted.outcome, eq=c.Infra.ToolOutcome.ERROR)
        process = tm.not_none(interrupted.process)
        tm.that(process.raw_return_code, eq=-signal.SIGTERM)
        tm.fail(process.timed_out)
        tm.that(process.forwarded_signal, none=True)
        tm.that(interrupted.issues[0].code, eq=c.Infra.ToolOutcome.ERROR.value)
        tm.that(
            interrupted.issues[0].message,
            eq=(
                f"{c.Infra.SMELLS} exited with code {-signal.SIGTERM}: "
                "timed_out=False; forwarded_signal=None"
            ),
        )
        tm.that(tuple(interrupted.issues[1:]), eq=tuple(completed.issues))
        receipt = tm.not_none(interrupted.raw_receipt)
        tm.that(
            receipt.read_text(encoding=c.DEFAULT_ENCODING),
            eq=interrupted.raw_output,
        )

    def test_ignored_check_file_is_never_scanned(
        self,
        tmp_path: Path,
        smells_project: Path,
    ) -> None:
        """A check-target file the repository ignores carries no finding."""
        self._configure(tmp_path)
        params = ", ".join(f"p{index}" for index in range(16))
        (self._package(smells_project) / "local_wide.py").write_text(
            f"def wide({params}):\n    return p0\n",
            encoding=c.DEFAULT_ENCODING,
        )
        # The project's own checkout owns its ignore policy.
        (smells_project / c.Infra.GITIGNORE).write_text(
            "local_*.py\n",
            encoding=c.DEFAULT_ENCODING,
        )

        execution = FlextInfraGatesSmells(tmp_path).check(
            smells_project,
            self._ctx(tmp_path),
        )

        tm.ok(execution.result.passed)
        tm.that(execution.issues, length=0)

    def test_qlty_scan_runs_without_project_metadata(
        self,
        tmp_path: Path,
        smells_project: Path,
    ) -> None:
        """Qlty owns this gate even when the project manifest is unavailable."""
        self._configure(tmp_path)
        (smells_project / c.PYPROJECT_FILENAME).unlink()

        execution = FlextInfraGatesSmells(tmp_path).check(
            smells_project,
            self._ctx(tmp_path),
        )

        tm.ok(execution.result.passed)
        tm.that(execution.issues, length=0)

    @c.Tests.MARK.slow
    @c.Tests.MARK.parametrize(
        "variation",
        ["current", "raised", "similar-only", "disabled"],
    )
    def test_workspace_report_round_trips_native_comparison_spans(
        self,
        tmp_path: Path,
        smells_project: Path,
        variation: str,
    ) -> None:
        """The public checker retains exactly the spans emitted by real qlty."""
        self._configure(tmp_path)
        comparison_enabled = self._write_comparisons(
            self._comparison_config(tmp_path, variation),
            self._package(smells_project),
        )
        # A workspace checks its members as registered submodules.
        u.Tests.initialize_git_repo(tmp_path)
        u.Tests.WorktreeFixture.attach_submodule(
            tmp_path,
            smells_project,
            distribution=smells_project.name,
            relative_path=smells_project.name,
        )
        reports_dir = tmp_path / "reports"
        projects = tm.ok(
            FlextInfraWorkspaceChecker.model_validate({
                "repository_root": tmp_path,
            }).run_projects(
                [smells_project.name],
                [c.Infra.SMELLS],
                u.Tests.gate_context(tmp_path, reports_dir),
            ),
        )
        execution = projects[0].gates[c.Infra.SMELLS]
        native = u.Cli.json_as_mapping(tm.ok(u.Cli.json_loads(execution.raw_output)))
        tm.not_none(execution.raw_receipt)
        (report_path,) = reports_dir.glob(f"*/{c.Infra.CHECK_REPORT_SARIF_FILENAME}")
        report_text = report_path.read_text(
            encoding=c.DEFAULT_ENCODING,
        )
        published = u.Cli.json_as_mapping(tm.ok(u.Cli.json_loads(report_text)))
        native_results = tuple(
            result
            for run in u.Cli.json_deep_mapping_list(native, "runs")
            for result in u.Cli.json_deep_mapping_list(run, "results")
        )
        report_results = tuple(
            result
            for run in u.Cli.json_deep_mapping_list(published, "runs")
            for result in u.Cli.json_deep_mapping_list(run, "results")
        )
        if comparison_enabled:
            tm.ok(bool(native_results))
            tm.that(
                any(
                    u.Cli.json_deep_mapping_list(result, "relatedLocations")
                    for result in native_results
                ),
                eq=True,
            )
        else:
            tm.that(
                any(
                    u.Cli.json_deep_mapping_list(result, "relatedLocations")
                    for result in native_results
                ),
                eq=False,
            )
        tm.that(len(report_results), eq=len(native_results))
        tm.that(execution.finding_count, eq=len(native_results))
        for observed, emitted in zip(native_results, report_results, strict=True):
            self._assert_native_result(observed, emitted)
        report = m.Infra.SarifReport.model_validate_json(report_text)
        round_trip = m.Infra.SarifReport.model_validate_json(
            report.model_dump_json(round_trip=True),
        )
        tm.that(round_trip, eq=report)
