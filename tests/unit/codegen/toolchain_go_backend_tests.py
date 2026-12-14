"""Contract tests for project-owned Go runtime declarations.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra import config
from tests import c, tm, u


@flext_infra.FlextInfraTestRunner.nodes.mark.usefixtures("codegen_render_runtime")
class TestsFlextInfraToolchainGoBackend:
    """A consumer selects Go independently of the fleet and Beads policy."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "version", [c.Infra.MISE_MOVING_SELECTOR, "1.24"]
    )
    def test_go_version_tracks_latest_without_coupling_to_beads(
        tmp_path: Path,
        version: str,
    ) -> None:
        """Keep the project's Go selector separate from the packaged toolchain."""
        directory = tmp_path / "config"
        directory.mkdir()
        (directory / "codegen.yaml").write_text(
            "Infra:\n  codegen:\n    toolchain:\n      tools:\n"
            f'      - name: go\n        version: "{version}"\n'
            "        version_probe:\n          binary: go\n"
            "          arguments: [version]\n"
            f'          pattern: "^go version go{{version}} "\n',
            encoding="utf-8",
        )
        u.Tests.initialize_git_repo(tmp_path)

        inputs = tm.ok(u.Infra.load_codegen_inputs(tmp_path))
        toolchain = inputs.spec.toolchain

        tm.that(toolchain.tool_versions["go"], eq=version)
        tm.that(config.Infra.codegen.toolchain.tool_versions, lacks="go")
        tm.that(toolchain.beads, eq=config.Infra.codegen.toolchain.beads)
        tm.that(toolchain.tools[:-1], eq=config.Infra.codegen.toolchain.tools)
        rendered = tm.ok(
            u.Cli.template_render(
                u.Infra.codegen_templates_root(inputs.spec)
                / "base"
                / f"{c.Infra.MISE_TOML_FILENAME}.j2",
                toolchain,
            ),
        )
        tools = u.Tests.toml_table_at(rendered, "tools")
        tm.that(tools["go"], eq=version)
        tm.that(tools["python"], eq=toolchain.python_version)
