"""Test class prefix renames resolve only over their own test tier.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from tests import FlextInfraTestRunner, c, config, infra, t, tm, u

pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraClassNestingTierSources:
    """The mod inventory carries candidate package modules beside test modules."""

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("spelling", [list, " ".join])
    def test_prefix_rename_ignores_candidate_modules_outside_the_test_tier(
        tmp_path: Path,
        spelling: Callable[[t.StrSequence], t.StrSequence | str],
    ) -> None:
        """A candidate-only package module never reaches the tier rename project.

        An earlier phase planned the module (as lazy-init or facade publication
        does) and the workspace view carries it, but it is not on disk; the
        test-tier prefix rename still renames the test class. The test module
        is one only the project's own patterns select, in either spelling.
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
            + f"python_files = {spelling(python_files)!r}\n"
            + f"python_classes = {spelling(python_classes)!r}\n",
            encoding=c.Infra.ENCODING_DEFAULT,
        )
        tests_dir = root / c.Infra.DIR_TESTS
        tests_dir.mkdir(exist_ok=True)
        defaults = c.Infra.PYTEST_COLLECTION_DEFAULTS[c.Infra.PYTHON_FILES]
        declared_only = next(item for item in python_files if item not in defaults)
        test_path = tests_dir / declared_only.replace("*", "candidate_probe")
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
