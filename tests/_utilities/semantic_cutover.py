"""Test-only helpers for the semantic cutover planners.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from collections.abc import Mapping
from pathlib import Path

from flext_infra import u
from tests import c, infra, m, p, tm
from tests._utilities import TestsFlextInfraUtilitiesGit


class TestsFlextInfraUtilitiesSemanticCutover:
    """Render J2 scenarios and plan semantic cutovers from test code."""

    @staticmethod
    def check_constant_runtime(
        runner: p.Cli.CommandRunner, root: Path, package: Path, script: str
    ) -> None:
        """Exercise a published constants candidate with warnings as errors."""
        tm.ok(
            runner.run(
                (sys.executable, "-W", "error", "-c", script),
                m.Cli.RunRequest(cwd=root, env={"PYTHONPATH": str(package.parent)}),
            ).map(lambda output: output.stdout.strip())
        )

    @staticmethod
    def plan_constant_sources(
        root: Path, sources: Mapping[Path, str], kept: list[p.Infra.AmbiguousLiteral]
    ) -> p.ResultView[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Plan real files and check that planning never publishes them.

        Returns:
            The original result with all refusal details.

        """
        for path, content in sources.items():
            tm.ok(u.Cli.atomic_write_text_file(path, content))
        before = {path: path.read_bytes() for path in sources}
        with infra.rope_workspace(root) as workspace:
            workspace.ambiguous_literal_recorder = kept.extend
            planned = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.CONSTANT_CONSUMERS,
                rope_workspace=workspace,
                sources=sources,
            )
        tm.that({path: path.read_bytes() for path in sources}, eq=before)
        return planned

    @classmethod
    def semantic_cutover_import(cls, name: str) -> str:
        """Render one reusable import-law J2 scenario.

        Returns:
            The rendered and syntax-checked test module source.

        """
        scenario = m.Tests.SemanticCutoverScenario.model_validate(
            c.Tests.SEMANTIC_IMPORT_SCENARIOS[name]
        )
        return cls.semantic_cutover_render(scenario)

    @classmethod
    def semantic_cutover_assertion(cls, name: str) -> str:
        """Render one reusable assertion-law J2 scenario.

        Returns:
            The rendered and syntax-checked test module source.

        """
        scenario = m.Tests.SemanticCutoverScenario.model_validate(
            c.Tests.SEMANTIC_ASSERT_SCENARIOS[name]
        )
        return cls.semantic_cutover_render(scenario)

    @staticmethod
    def semantic_cutover_render(scenario: m.Tests.SemanticCutoverScenario) -> str:
        """Render one scenario through the flext-cli J2 engine.

        Returns:
            The rendered and syntax-checked source.

        """
        template = c.Tests.SEMANTIC_CUTOVER_TEMPLATES[scenario.template]
        path = (
            Path(__file__).resolve().parents[1]
            / "fixtures"
            / c.Tests.SEMANTIC_CUTOVER_TEMPLATE_DIRECTORY
            / template
        )
        source = u.Cli.template_render(path, scenario).unwrap()
        compile(source, str(path), "exec")
        return source

    @classmethod
    def semantic_cutover_plan(
        cls,
        phase: c.Infra.SemanticCutoverPhase,
        repository_root: Path,
        relative: str,
        source: str,
    ) -> p.ResultView[tuple[p.Infra.SemanticMigrationEdit, ...]]:
        """Plan one semantic cutover for a synthetic test module.

        Returns:
            The planner's semantic edits.

        """
        repository_root.joinpath("pyproject.toml").write_text(
            c.Tests.SEMANTIC_CUTOVER_PYPROJECT,
            encoding=c.DEFAULT_ENCODING,
        )
        module_path = repository_root / relative
        module_path.parent.mkdir(parents=True, exist_ok=True)
        TestsFlextInfraUtilitiesGit.initialize_git_repo(repository_root)
        return u.Infra.plan_semantic_cutover(
            phase,
            rope_workspace=infra.rope_workspace(repository_root),
            sources={module_path: source},
        )

    @classmethod
    def semantic_cutover_source(
        cls,
        phase: c.Infra.SemanticCutoverPhase,
        repository_root: Path,
        relative: str,
        source: str,
    ) -> str:
        """Return the rewritten source for one semantic cutover.

        Returns:
            The resulting test module source.

        """
        planned = cls.semantic_cutover_plan(phase, repository_root, relative, source)
        return planned.value[0].updated_source


__all__: list[str] = ["TestsFlextInfraUtilitiesSemanticCutover"]
