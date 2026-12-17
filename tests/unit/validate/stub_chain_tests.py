"""Public behavior tests for FlextInfraStubSupplyChain.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import MutableSequence, Sequence
from typing import TYPE_CHECKING, override

from flext_infra.validate import FlextInfraStubSupplyChain
from tests import c, m, p, r, tm

if TYPE_CHECKING:
    from pathlib import Path


class _CapturingRunner:
    """Record the command and refuse to execute it."""

    def __init__(self) -> None:
        """Start with no captured command."""
        self.commands: MutableSequence[Sequence[str]] = []

    def run(
        self,
        command: Sequence[str],
        request: m.Cli.RunRequest | None = None,
    ) -> p.Result[p.Cli.CommandOutput]:
        """Capture ``command`` and fail so nothing is parsed.

        Returns:
            A failure result.

        """
        del request
        self.commands.append(tuple(command))
        return r[p.Cli.CommandOutput].fail("captured")


_RUNNER = _CapturingRunner()


class _ProbeChain(FlextInfraStubSupplyChain):
    """Stub chain whose runner is the capturing fake."""

    @property
    @override
    def runner(self) -> p.Cli.CommandRunner | None:
        """The capturing fake."""
        return _RUNNER  # type: ignore[return-value]

    def probe(self, project: Path) -> None:
        """Run the pyrefly missing-import scan for ``project``."""
        self._run_pyrefly_missing(project)


class TestsFlextInfraStubChain:
    """Declarative public-contract tests for stub-chain validation."""

    @staticmethod
    def test_project_names_and_dirs_are_normalized(tmp_path: Path) -> None:
        """Test project names and dirs are normalized."""
        chain = FlextInfraStubSupplyChain(
            repository_root=tmp_path,
            selected_projects=[" alpha, beta ", "gamma delta"],
        )
        tm.that(chain.project_names, eq=("alpha", "beta", "gamma", "delta"))
        tm.that(
            chain.project_dirs,
            eq=[
                tmp_path / "alpha",
                tmp_path / "beta",
                tmp_path / "gamma",
                tmp_path / "delta",
            ],
        )

    @staticmethod
    def test_project_dirs_are_disabled_for_all_projects(tmp_path: Path) -> None:
        """Test project dirs are disabled for all projects."""
        chain = FlextInfraStubSupplyChain(
            repository_root=tmp_path,
            selected_projects=["alpha"],
            all_projects=True,
        )
        tm.ok(chain.project_dirs is None)

    @staticmethod
    def test_build_report_fails_for_missing_workspace(tmp_path: Path) -> None:
        """Test build report fails for missing workspace."""
        result = FlextInfraStubSupplyChain(repository_root=tmp_path).build_report(
            tmp_path / "missing",
        )
        tm.fail(result, has="typed dependency workspace does not exist")

    @staticmethod
    def test_pyrefly_missing_bounds_threads(tmp_path: Path) -> None:
        """The pyrefly invocation carries the thread flag and a positive width."""
        chain = _ProbeChain(repository_root=tmp_path)
        _RUNNER.commands.clear()
        chain.probe(tmp_path)
        command = _RUNNER.commands[0]
        flag = command.index(c.Infra.PYREFLY_THREADS_FLAG)
        tm.that(int(command[flag + 1]) > 0, eq=True)

    @staticmethod
    def test_lint_tools_pyrefly_entry_bounds_threads() -> None:
        """The pyrefly lint template carries the flag then a positive integer."""
        command = dict(c.Infra.LINT_TOOLS)["pyrefly"]
        flag = command.index(c.Infra.PYREFLY_THREADS_FLAG)
        tm.that(int(command[flag + 1]) > 0, eq=True)
        tm.that("{file}" in command, eq=True)
