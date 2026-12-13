"""Test extra paths manager behavior.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_infra import FlextInfraConfig
from tests import tm, u
from tests.unit.deps.extra_paths_support import TestsFlextInfraExtraPathsSupport

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraExtraPathsManager:
    """Test flext infra extra paths manager behavior."""

    @staticmethod
    def test_pyrefly_includes_skip_empty_declared_directory(
        tmp_path: Path,
    ) -> None:
        """An existing empty env_dir is not reintroduced after conform removes it."""
        project = u.Tests.mk_project(tmp_path, "demo")
        (project / "src" / "demo").mkdir(parents=True)
        (project / "src" / "demo" / "__init__.py").write_text("", encoding="utf-8")
        (project / "tests").mkdir()
        (project / "tests" / "test_demo.py").write_text("", encoding="utf-8")
        (project / "examples").mkdir()

        includes = TestsFlextInfraExtraPathsSupport.manager(
            project,
        ).pyrefly_project_includes(
            project_dir=project,
            is_root=False,
        )

        tm.that(includes, eq=["src/**/*.py*", "tests/**/*.py*"])

    @staticmethod
    def test_repository_tooling_layer_declares_an_env_dir(
        tmp_path: Path,
    ) -> None:
        """A repository's own tooling layer adds a Pyrefly env dir.

        The packaged catalog is only the base layer: an env dir the repository
        declares (for example ``tools``) is analyzed like a packaged one.
        """
        project = u.Tests.mk_project(tmp_path, "demo")
        (project / "src" / "demo").mkdir(parents=True)
        (project / "src" / "demo" / "__init__.py").write_text("", encoding="utf-8")
        (project / "tools").mkdir()
        (project / "tools" / "probe.py").write_text("", encoding="utf-8")
        _, repository_layer, _ = FlextInfraConfig.config_layer_paths_for_repository(
            project,
            filename="tooling.yaml",
        )
        repository_layer.parent.mkdir(exist_ok=True)
        repository_layer.write_text(
            "Infra:\n  tooling:\n    tools:\n      pyrefly:\n        path-rules:\n"
            "          env-dirs: [ src, tools ]\n",
            encoding="utf-8",
        )

        includes = TestsFlextInfraExtraPathsSupport.manager(
            project,
        ).pyrefly_project_includes(
            project_dir=project,
            is_root=False,
        )

        tm.that(includes, eq=["src/**/*.py*", "tools/**/*.py*"])

    @staticmethod
    def test_base_constants() -> None:
        """Verify base constants."""
        manager = TestsFlextInfraExtraPathsSupport.manager()
        tm.ok(manager.root.is_absolute())
