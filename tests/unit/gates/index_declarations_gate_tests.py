"""Tests for FlextInfraGatesIndexDeclarations.

The gate proves every indexed gitlink is declared by the repository itself.
The fixture builds real repositories inside ``tmp_path``: the defect is a
property of a real index, so a stub would prove nothing.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_infra import FlextInfraTestRunner
from flext_infra.gates import FlextInfraGatesIndexDeclarations
from tests import c, m, p, tm, u

pytestmark = FlextInfraTestRunner.nodes.mark.slow

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path


class TestsFlextInfraIndexDeclarationsGate:
    """Every indexed gitlink must be declared in `.gitmodules`."""

    @FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def gate_result(
        tmp_path: Path,
    ) -> Callable[..., p.Infra.GateResult]:
        """Build a repository with the requested defects and run the gate over it.

        One owner for the whole arrange-act pair: the tests differ only in which
        defect they seed.

        Returns:
            The resulting ``Callable[..., m.Infra.GateResult]``.

        """

        def run(
            *,
            orphan_gitlink: bool = False,
            declare_gitlink: bool = False,
        ) -> p.Infra.GateResult:
            u.Tests.initialize_git_repo(tmp_path)
            (tmp_path / ".ignore").write_text("ignored/\n", encoding="utf-8")
            (tmp_path / "kept.txt").write_text("kept\n", encoding="utf-8")
            tm.ok(u.Tests.git_run(tmp_path, "add", ".ignore", "kept.txt"))
            if orphan_gitlink:
                nested = tmp_path / "nested"
                nested.mkdir()
                u.Tests.initialize_git_repo(nested)
                (nested / "file.txt").write_text("inner\n", encoding="utf-8")
                u.Tests.commit_git_changes(nested, "Seed the gitlink target")
                head = u.Tests.git_capture(nested, "rev-parse", c.Infra.GIT_HEAD)
                tm.ok(
                    u.Tests.git_run(
                        tmp_path,
                        "update-index",
                        "--add",
                        "--cacheinfo",
                        f"160000,{head},nested",
                    )
                )
                if declare_gitlink:
                    (tmp_path / ".gitmodules").write_text(
                        '[submodule "nested"]\n\tpath = nested\n'
                        "\turl = https://example.invalid/nested.git\n",
                        encoding="utf-8",
                    )
                    tm.ok(u.Tests.git_run(tmp_path, "add", ".gitmodules"))
            context = m.Infra.GateContext(
                repository_root=tmp_path,
                reports_dir=tmp_path / ".reports",
            )
            gate = FlextInfraGatesIndexDeclarations(repository_root=tmp_path)
            return gate.check(tmp_path, context).result

        return run

    @staticmethod
    def test_consistent_repository_passes(
        gate_result: Callable[..., p.Infra.GateResult],
    ) -> None:
        """Test consistent repository passes."""
        result = gate_result()
        tm.ok(result.passed)
        tm.that(len(result.errors), eq=0)

    @staticmethod
    def test_undeclared_gitlink_fails_naming_the_path(
        gate_result: Callable[..., p.Infra.GateResult],
    ) -> None:
        """Test undeclared gitlink fails naming the path."""
        result = gate_result(orphan_gitlink=True)
        tm.fail(result.passed)
        tm.that(len(result.errors), eq=1)
        tm.that(result.errors[0], has="nested")
        tm.that(result.errors[0], has=".gitmodules")

    @staticmethod
    def test_declared_gitlink_passes(
        gate_result: Callable[..., p.Infra.GateResult],
    ) -> None:
        # The same gitlink, now declared, is legitimate topology and must not
        # be reported: the gate judges the declaration, never the mode.
        """Test declared gitlink passes."""
        result = gate_result(orphan_gitlink=True, declare_gitlink=True)
        tm.ok(result.passed)
        tm.that(len(result.errors), eq=0)
