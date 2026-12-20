"""Test class prefix renames resolve only over their own test tier.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra import config
from tests import c, infra, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraClassNestingTierSources:
    """The mod inventory carries candidate package modules beside test modules."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_prefix_rename_ignores_candidate_modules_outside_the_test_tier(
        tmp_path: Path,
    ) -> None:
        """A candidate-only package module never reaches the tier rename project.

        An earlier phase planned the module (as lazy-init or facade publication
        does) and the workspace view carries it, but it is not on disk; the
        test-tier prefix rename still renames the test class.
        """
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        native = u.Infra.native_tool_settings(
            config.Infra.tooling, "pytest.ini_options"
        )
        python_files = u.Tests.strings(native["python_files"])
        python_classes = u.Tests.strings(native["python_classes"])
        project = root / c.PYPROJECT_FILENAME
        project.write_text(
            project.read_text(encoding=c.Infra.ENCODING_DEFAULT)
            + "\n[tool.pytest.ini_options]\n"
            + f"python_files = {list(python_files)!r}\n"
            + f"python_classes = {list(python_classes)!r}\n",
            encoding=c.Infra.ENCODING_DEFAULT,
        )
        tests_dir = root / c.Infra.DIR_TESTS
        tests_dir.mkdir(exist_ok=True)
        test_path = tests_dir / python_files[0].replace("*", "candidate_probe")
        test_source = (
            "class TestProbe:\n    def test_value(self):\n        assert True\n"
        )
        test_path.write_text(test_source, encoding=c.Infra.ENCODING_DEFAULT)
        candidate = (package / "candidate_only.py").resolve()
        sources = {
            test_path.resolve(): test_source,
            candidate: '"""Candidate-only package module."""\n',
        }
        with (
            infra.rope_workspace(root) as rope,
            u.Infra.workspace_planned_source_view(rope.rope_project, sources),
        ):
            edits = tm.ok(
                u.Infra.plan_semantic_cutover(
                    c.Infra.SemanticCutoverPhase.CLASS_NESTING,
                    rope_workspace=rope,
                    sources=sources,
                ),
            )
        published = next(
            edit.updated_source
            for edit in edits
            if edit.file_path == test_path.resolve()
        )
        tm.that("class TestProbe:" in published, eq=False)
        tm.that(published, has="Probe:")
        tm.that(candidate.exists(), eq=False)
