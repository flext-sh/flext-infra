"""Declared test selection of the public pytest runner.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import flext_infra
from flext_infra import config
from tests import c, m, tm, u


class TestsFlextInfraPytestRunnerSelection:
    """A declared selection runs exactly its entries, slow items included."""

    @staticmethod
    def _declare(root: Path, *names: str) -> tuple[str, ...]:
        directory = root / config.Infra.codegen.make.testmon_cache.target_directory
        directory.mkdir(parents=True, exist_ok=True)
        for name in names:
            (directory / name).write_text(
                "def test_case() -> None:\n    assert True\n",
                encoding=c.Infra.ENCODING_DEFAULT,
            )
        return tuple(str((directory / name).relative_to(root)) for name in names)

    @staticmethod
    def _expressions(command: Sequence[str]) -> tuple[str, ...]:
        return tuple(
            command[index + 1] for index, flag in enumerate(command) if flag == "-m"
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.unit
    def test_selection_replaces_the_suite_root_and_includes_slow_items(
        cached_runner_project: Path,
    ) -> None:
        """Every entry is the only node target and no marker deselects slow."""
        policy = config.Infra.tooling.tools.pytest
        first, second = TestsFlextInfraPytestRunnerSelection._declare(
            cached_runner_project, "selected_first_probe.py", "selected_second_probe.py"
        )
        entries = (first, f"{second}::test_case")
        runner = u.Tests.PytestRunner.runner_for(
            cached_runner_project, target_selection=entries
        )
        report = cached_runner_project / runner.reports
        command = runner.build_selection_command(
            report_log=report / "selection.jsonl",
            manifest_path=report / "selection.json",
            complete=True,
            execution_mode=c.Infra.PytestExecutionMode.FULL,
        )
        tm.that(command, has=list(entries))
        tm.that(command, lacks=str(runner.target))
        tm.that(
            "".join(TestsFlextInfraPytestRunnerSelection._expressions(command)),
            lacks=policy.slow_marker,
        )
        tm.that(runner.carries_slow_items(c.Infra.PytestExecutionMode.FULL), truth=True)
        tm.that(
            runner.carries_slow_items(c.Infra.PytestExecutionMode.GLOBAL_INCREMENTAL),
            truth=True,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.unit
    def test_without_a_selection_the_run_is_unchanged(
        cached_runner_project: Path,
    ) -> None:
        """The suite root stays the node target and the slow tier stays deselected."""
        policy = config.Infra.tooling.tools.pytest
        runner = u.Tests.PytestRunner.runner_for(cached_runner_project)
        report = cached_runner_project / runner.reports
        mode = c.Infra.PytestExecutionMode.GLOBAL_INCREMENTAL
        command = runner.build_selection_command(
            report_log=report / "selection.jsonl",
            manifest_path=report / "selection.json",
            execution_mode=mode,
        )
        tm.that(command, has=str(runner.target))
        tm.that(runner.target_selection, empty=True)
        tm.that(runner.carries_slow_items(mode), truth=False)
        tm.that(
            "".join(TestsFlextInfraPytestRunnerSelection._expressions(command)),
            has=policy.slow_marker,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.unit
    def test_entries_outside_the_test_root_fail_loudly(
        cached_runner_project: Path,
    ) -> None:
        """Absolute, escaping, foreign, missing and malformed entries are refused."""
        target = config.Infra.codegen.make.testmon_cache.target_directory
        (inside,) = TestsFlextInfraPytestRunnerSelection._declare(
            cached_runner_project, "refused_probe.py"
        )
        (cached_runner_project / "outside_probe.py").write_text(
            "def test_case() -> None:\n    assert True\n",
            encoding=c.Infra.ENCODING_DEFAULT,
        )
        refused = (
            "outside_probe.py",
            str(cached_runner_project / inside),
            f"{target}/../outside_probe.py",
            f"{target}/missing_probe.py",
            f"{inside}::",
            f"{target}::test_case",
        )
        for entry in refused:
            with flext_infra.FlextInfraTestRunner.nodes.raises(
                ValueError, match=r"target_selection|test (target|node)"
            ):
                u.Tests.PytestRunner.runner_for(
                    cached_runner_project, target_selection=(entry,)
                )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.unit
    def test_symlinked_entries_and_directories_are_refused(
        cached_runner_project: Path, tmp_path: Path
    ) -> None:
        """A symlinked entry or a symlinked directory escaping the root fails."""
        target = config.Infra.codegen.make.testmon_cache.target_directory
        (inside,) = TestsFlextInfraPytestRunnerSelection._declare(
            cached_runner_project, "linked_target_probe.py"
        )
        directory = cached_runner_project / target
        (directory / "link_probe.py").symlink_to(cached_runner_project / inside)
        foreign = tmp_path / "foreign_tests"
        foreign.mkdir()
        (foreign / "foreign_probe.py").write_text(
            "def test_case() -> None:\n    assert True\n",
            encoding=c.Infra.ENCODING_DEFAULT,
        )
        (directory / "escape_probe").symlink_to(foreign, target_is_directory=True)
        for entry in (
            f"{target}/link_probe.py",
            f"{target}/escape_probe/foreign_probe.py",
        ):
            with flext_infra.FlextInfraTestRunner.nodes.raises(
                ValueError, match=r"test target"
            ):
                u.Tests.PytestRunner.runner_for(
                    cached_runner_project, target_selection=(entry,)
                )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.unit
    def test_entries_of_two_projects_are_refused(cached_runner_project: Path) -> None:
        """One run has one declared owner: a nested project cannot be mixed in."""
        target = config.Infra.codegen.make.testmon_cache.target_directory
        (own,) = TestsFlextInfraPytestRunnerSelection._declare(
            cached_runner_project, "owner_probe.py"
        )
        nested = cached_runner_project / target / "nested_owner_probe"
        nested.mkdir()
        (nested / c.PYPROJECT_FILENAME).write_text(
            "[project]\nname = 'nested-owner-probe'\nversion = '0'\n",
            encoding=c.Infra.ENCODING_DEFAULT,
        )
        (nested / "nested_probe.py").write_text(
            "def test_case() -> None:\n    assert True\n",
            encoding=c.Infra.ENCODING_DEFAULT,
        )
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match=r"single declared project owner"
        ):
            u.Tests.PytestRunner.runner_for(
                cached_runner_project,
                target_selection=(own, f"{target}/nested_owner_probe/nested_probe.py"),
            )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_the_rendered_recipe_passes_entries_as_literal_data(
        tmp_path: Path,
    ) -> None:
        """Quotes, separators and globs in TESTS never reach the shell as syntax."""
        root, _ = u.Tests.render_make_environment(
            tmp_path / "render", c.Infra.MakeProfile.STANDALONE
        )
        rendered = (root / c.Infra.MAKEFILE_FILENAME).read_text(
            encoding=c.Infra.ENCODING_DEFAULT
        )
        recipe = (
            rendered
            .split("_builtin_tests_all:", 1)[1]
            .split("\n\n", 1)[0]
            .split("\n", 1)[1]
        )
        script = " ".join(
            line.strip().removesuffix("\\") for line in recipe.splitlines()
        )
        script = script.removeprefix("@").replace("$$", "$")
        head, tail = script.split('--scope "self"', 1)
        prefix = head[: head.index("FLEXT_INFRA_PROFILE_OUTPUT=")]
        stub = f"{prefix}printf '%s\\n'{tail}"
        work = tmp_path / "work"
        work.mkdir()
        declared = "plain.py quote'd;touch pwned glob*"
        output = tm.ok(
            u.Cli.run(
                ("sh", "-c", stub),
                m.Cli.RunRequest(check=False, cwd=work, env={"TESTS": declared}),
            )
        ).stdout.splitlines()
        expected = [token for entry in declared.split() for token in ("--tests", entry)]
        tm.that(output, eq=expected)
        tm.that((work / "pwned").exists(), truth=False)
        unselected = tm.ok(
            u.Cli.run(
                ("sh", "-c", stub),
                m.Cli.RunRequest(check=False, cwd=work, env={"TESTS": ""}),
            )
        ).stdout
        tm.that(unselected.strip(), eq="")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.unit
    def test_the_request_boundary_carries_the_selection(
        cached_runner_project: Path,
    ) -> None:
        """The typed request keeps every declared entry in order."""
        entries = ("a.py", "b.py::test_case")
        request = m.Infra.WorkspaceTestsRequest(
            repository_root=cached_runner_project, tests=entries
        )
        tm.that(request.tests, eq=entries)
        tm.that(
            m.Infra.WorkspaceTestsRequest(repository_root=cached_runner_project).tests,
            empty=True,
        )
