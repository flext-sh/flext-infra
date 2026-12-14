"""Performance benchmarks for the codegen gen pipeline.

flext-perf.4 (agent: codex): guards lazy-init generation performance
with wall-clock and peak-memory thresholds. Exercises _declared_exports
caching (Step 1), _module_exports cache alignment (Step 2), and ruff
Popen pipelining (Step 3).

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import time
import tracemalloc
from pathlib import Path

import flext_infra
from flext_infra.codegen import FlextInfraCodegenLazyInit
from tests import c, tm, u

_PROJECT_COUNT = c.Tests.GEN_PIPELINE_PROJECT_COUNT
_MODULES_PER_PROJECT = c.Tests.GEN_PIPELINE_MODULES_PER_PROJECT


@flext_infra.FlextInfraTestRunner.nodes.mark.performance
@flext_infra.FlextInfraTestRunner.nodes.mark.slow
class TestsFlextInfraCodegenPipelinePerformance:
    """Benchmark gen pipeline wall-clock and memory on a synthetic workspace."""

    @staticmethod
    def _build_synthetic_workspace(tmp_path: Path) -> FlextInfraCodegenLazyInit:
        """Create a workspace with N projects, each with M namespace modules.

        Returns:
            The planner bound to the Git workspace and its declared projects.

        """
        repository_root = tmp_path / "gen-perf-workspace"
        repository_root.mkdir()
        projects: list[Path] = []
        for i in range(_PROJECT_COUNT):
            pkg_name = f"flext_perf_pkg_{i}"
            project_root, pkg_dir = u.Tests.create_lazy_init_workspace(
                repository_root,
                project_name=f"perf-project-{i}",
                package_name=pkg_name,
            )
            projects.append(project_root)
            for j in range(_MODULES_PER_PROJECT):
                u.Tests.write_lazy_init_namespace_module(
                    pkg_dir / f"module_{j}.py",
                    class_name=f"FlextPerfClass_{i}_{j}",
                    alias=f"alias_{i}_{j}",
                )
        u.Tests.WorktreeFixture.register_checker_workspace(repository_root, *projects)
        return FlextInfraCodegenLazyInit(
            repository_root=repository_root, project_scope_roots=tuple(projects)
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_wall_clock_under_threshold(self, tmp_path: Path) -> None:
        """Benchmark: lazy-init generation on synthetic workspace < 30s."""
        generator = self._build_synthetic_workspace(tmp_path)
        start = time.perf_counter()
        result = generator.plan_files()
        elapsed = time.perf_counter() - start
        tm.that(result.success, eq=True, msg=f"Lazy-init had errors: {result}")
        tm.that(
            elapsed,
            lt=c.Tests.GEN_PIPELINE_MAX_SECONDS,
            msg=(
                f"Gen pipeline took {elapsed:.2f}s, "
                f"expected < {c.Tests.GEN_PIPELINE_MAX_SECONDS:g}s"
            ),
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_peak_memory_under_500mb(self, tmp_path: Path) -> None:
        """Benchmark: Peak memory < 500MB for gen pipeline."""
        generator = self._build_synthetic_workspace(tmp_path)
        tracemalloc.start()
        try:
            result = generator.plan_files()
            _, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        peak_mb = peak / 1024 / 1024
        tm.that(result.success, eq=True, msg=f"Lazy-init had errors: {result}")
        tm.that(
            peak_mb,
            lt=c.Tests.GEN_PIPELINE_MEMORY_MAX_MB,
            msg=(
                f"Peak memory was {peak_mb:.1f}MB, "
                f"expected < {c.Tests.GEN_PIPELINE_MEMORY_MAX_MB:g}MB"
            ),
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_generated_initializers_are_directly_compilable(
        self,
        tmp_path: Path,
    ) -> None:
        """Every planned initializer is valid without a formatter subprocess."""
        generator = self._build_synthetic_workspace(tmp_path)
        result = generator.plan_files()
        tm.that(result.success, eq=True, msg=f"Lazy-init had errors: {result}")
        tm.that(result.value, length=_PROJECT_COUNT)
        for plan in result.value:
            if plan.desired_content is not None:
                compile(plan.desired_content, str(plan.path), "exec")

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_repeat_run_is_byte_idempotent(self, tmp_path: Path) -> None:
        """Benchmark: second gen run produces identical output (cache warm)."""
        generator = self._build_synthetic_workspace(tmp_path)
        # First run populates _declared_exports cache
        result_1 = generator.plan_files()
        tm.that(result_1.success, eq=True, msg=f"First run had errors: {result_1}")
        # Second run should also succeed (cache should not corrupt output)
        result_2 = generator.plan_files()
        tm.that(result_2.success, eq=True, msg=f"Second run had errors: {result_2}")
        tm.that(result_2.value, eq=result_1.value)
