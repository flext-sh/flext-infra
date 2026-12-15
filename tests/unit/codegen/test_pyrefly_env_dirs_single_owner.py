"""Conform and the Pyrefly projection read one repository-resolved env-dir set.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra import FlextInfraConfig
from tests import c, tm, u


class TestsFlextInfraPyreflyEnvDirsSingleOwner:
    """A repository env dir reaches the Makefile analyzers and [tool.pyrefly]."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_repository_env_dir_reaches_conform_and_pyrefly(tmp_path: Path) -> None:
        """Both generated surfaces carry the env dir the repository declares."""
        root = tmp_path / "project"
        u.Tests.WorktreeFixture.initialize_governed_project(
            root,
            "fixture-project",
            beads=u.Tests.BeadsIdentity(
                workspace="fixture-workspace",
                database="project_database",
                issue_prefix="project-prefix",
            ),
        )
        tm.ok(
            u.Cli.yaml_dump(
                root / "config" / c.Infra.CODEGEN_CONFIG_FILENAME,
                {"Infra": {"codegen": {"repository": {"gascity_enabled": False}}}},
            ),
        )
        (root / "tools").mkdir()
        (root / "tools" / "probe.py").write_text("", encoding="utf-8")
        _, repository_layer, _ = FlextInfraConfig.config_layer_paths_for_repository(
            root,
            filename="tooling.yaml",
        )
        tm.ok(
            u.Cli.yaml_dump(
                repository_layer,
                {
                    "Infra": {
                        "tooling": {
                            "tools": {
                                "pyrefly": {
                                    "path-rules": {
                                        "env-dirs": ["src", "tests", "tools"],
                                    },
                                },
                            },
                        },
                    },
                },
            ),
        )

        plan = u.Tests.governed_project_plan(root)
        makefile = tm.not_none(u.Tests.planned_text(plan, "Makefile"))
        pyproject = tm.not_none(u.Tests.planned_text(plan, c.PYPROJECT_FILENAME))

        ruff_paths = next(
            line for line in makefile.splitlines() if line.startswith("RUFF_PATHS")
        )
        tm.that(ruff_paths, has="tools")
        pyrefly = u.Tests.toml_table_at(pyproject, c.Infra.TOOL, "pyrefly")
        tm.that(
            u.Tests.toml_list(pyrefly["project-includes"]),
            has="tools/**/*.py*",
        )
