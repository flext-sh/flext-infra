"""Contract tests for project-owned Go runtime declarations.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from flext_infra import config
from tests import tm, u


class TestsFlextInfraToolchainGoBackend:
    """A consumer selects Go independently of the fleet and Beads policy."""

    @staticmethod
    def test_go_version_tracks_latest_without_coupling_to_beads(
        tmp_path: Path,
    ) -> None:
        """Keep the project's Go selector separate from the packaged toolchain."""
        directory = tmp_path / "config"
        directory.mkdir()
        (directory / "codegen.yaml").write_text(
            "Infra:\n  codegen:\n    toolchain:\n      tools:\n"
            "      - name: go\n        version: latest\n"
            "        version_probe:\n          binary: go\n"
            "          arguments: [version]\n"
            '          pattern: "^go version go{version} "\n',
            encoding="utf-8",
        )
        u.Tests.initialize_git_repo(tmp_path)

        toolchain = tm.ok(u.Infra.load_codegen_inputs(tmp_path)).spec.toolchain

        tm.that(toolchain.tool_versions["go"], eq="latest")
        tm.that(config.Infra.codegen.toolchain.tool_versions, lacks="go")
        tm.that(toolchain.beads, eq=config.Infra.codegen.toolchain.beads)
