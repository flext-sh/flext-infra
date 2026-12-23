"""The TYPE_CHECKING scaffold cleaner restructures only empty-guard modules.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_infra import FlextInfraTestRunner
from tests import t, tm, u

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraTypingScaffoldAdmission:
    """Semantic guard matching runs only where an empty guard can exist."""

    pytestmark = FlextInfraTestRunner.nodes.mark.slow

    @staticmethod
    def _strip(tmp_path: Path, source: str) -> str:
        """Strip one real module's scaffold through its native source module.

        Returns:
            The candidate text the scaffold cleaner proposes.

        """
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        path = package / "scaffold.py"
        path.write_text(source, encoding="utf-8")
        with u.Infra.facade_source_project(root) as (project, _sources):
            module = u.Infra.require_source_module(
                project.get_pymodule(
                    project.get_resource(path.relative_to(root).as_posix())
                )
            )
            return tm.ok(u.Infra.strip_type_checking_scaffold(module))

    @staticmethod
    def test_populated_branches_skip_semantic_guard_matching(
        tmp_path: Path, capsys: t.Tests.CaptureFixture[str]
    ) -> None:
        """A module whose branches all carry a body is never restructured."""
        source = (
            "import os\n"
            "\n"
            "def read(flag: bool) -> str:\n"
            "    if flag:\n"
            "        return os.sep\n"
            "    if os.environ.get('HOME'):\n"
            "        return os.curdir\n"
            "    return os.pardir\n"
        )
        capsys.readouterr()
        tm.that(
            TestsFlextInfraTypingScaffoldAdmission._strip(tmp_path, source),
            eq=source,
        )
        capture = capsys.readouterr()
        tm.that("Rope restructuring" in capture.out + capture.err, eq=False)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize("body", ["pass", "..."])
    def test_empty_runtime_branch_is_matched_and_retained(
        tmp_path: Path, capsys: t.Tests.CaptureFixture[str], body: str
    ) -> None:
        """An empty branch on a runtime condition is examined and kept."""
        source = f"def read(flag: bool) -> None:\n    if flag:\n        {body}\n"
        capsys.readouterr()
        tm.that(
            TestsFlextInfraTypingScaffoldAdmission._strip(tmp_path, source),
            eq=source,
        )
        capture = capsys.readouterr()
        expected = (
            f"Rope restructuring matched=0 admitted=0 pattern=if ${{guard}}:\n"
            f"    {body}"
        )
        tm.that(expected in capture.out + capture.err, eq=True)
