"""Real Git and interpreter contracts for generated analyzer environments.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import flext_infra
from flext_infra import config
from flext_infra.codegen import FlextInfraCodegenConform
from tests import c, m, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraRuntimeEnvironmentProjection:
    """Exercise projected paths with physical environments and real Git topology."""

    @staticmethod
    def _project(parent: Path, name: str) -> Path:
        """Construct one committed project through the shared fixture owners.

        Returns:
            The real repository containing its declared Python module.

        """
        root = parent / name
        root.mkdir()
        (root / c.PYPROJECT_FILENAME).write_text(
            f"[project]\nname='{name}'\nversion='0.1.0'\n",
            encoding=c.DEFAULT_ENCODING,
        )
        (root / "probe.py").write_text("VALUE: int = 1\n", encoding=c.DEFAULT_ENCODING)
        u.Tests.write_project_beads_config(root, name)
        u.Tests.initialize_git_repo(root)
        return root

    @classmethod
    def _topology(
        cls,
        parent: Path,
        mode: Literal["standalone", "workspace", "member", "nested-member", "worktree"],
    ) -> tuple[Path, Path]:
        """Create the actual attachment or independent checkout under test.

        Returns:
            The selected project and its explicitly constructed environment owner.

        """
        workspace = cls._project(parent, "flext-projection-owner")
        if mode == "standalone":
            return workspace, workspace
        if mode == "worktree":
            lane = u.Tests.git_linked_lane(parent, workspace, "projection-lane")
            return lane, lane
        origin = cls._project(parent, "flext-projection-origin")
        relative = "packages/member" if mode == "nested-member" else "member"
        u.Tests.git_bootstrap(
            workspace,
            (
                "-c",
                "protocol.file.allow=always",
                "submodule",
                "add",
                str(origin),
                relative,
            ),
        )
        u.Tests.git_bootstrap(
            workspace,
            (
                "config",
                "--file",
                c.Infra.GITMODULES,
                f"submodule.{relative}.branch",
                u.Tests.provider_branch(),
            ),
        )
        selected = workspace if mode == "workspace" else workspace / relative
        return selected, workspace

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "mode", ["standalone", "workspace", "member", "nested-member", "worktree"]
    )
    def test_editor_names_the_repository_own_environment(
        cls,
        tmp_path: Path,
        mode: Literal["standalone", "workspace", "member", "nested-member", "worktree"],
    ) -> None:
        """The committed projection names the repository's own interpreter.

        A shared workspace runtime is a local convenience: it never rewrites a
        member's committed editor settings (operator decision 2026-12-21), so
        every topology renders the repository's own ``.venv``.
        """
        project, owner = cls._topology(tmp_path, mode)
        interpreter = u.Tests.provision_runtime_environment(owner)
        rendered = tm.ok(
            FlextInfraCodegenConform.Generate.render_vscode_settings(
                project, codegen=config.Infra.codegen
            )
        )
        document = tm.ok(
            FlextInfraCodegenConform.Generate.parse_vscode_settings(rendered)
        )
        editor_interpreter = u.type_adapter(str).validate_python(
            document["python.defaultInterpreterPath"]
        )
        tm.that(
            editor_interpreter,
            eq=f"${{workspaceFolder}}/{c.Infra.ENVIRONMENT_DIRECTORY}/bin/python",
        )
        selected = Path(editor_interpreter.replace("${workspaceFolder}", str(project)))
        tm.that(
            selected.parent,
            eq=project / c.Infra.ENVIRONMENT_DIRECTORY / "bin",
        )
        if project == owner:
            tm.that(selected.name, eq=interpreter.name)
            executed = tm.ok(
                u.Cli.run(
                    (str(selected), "-c", "import sys; print(sys.prefix)"),
                    m.Cli.RunRequest(cwd=project),
                ).map(lambda output: output.stdout.strip())
            ).strip()
            tm.that(
                Path(executed).resolve(),
                eq=(owner / c.Infra.ENVIRONMENT_DIRECTORY).resolve(),
            )
        settings = project / c.Infra.VSCODE_DIRNAME / c.Infra.VSCODE_SETTINGS_FILENAME
        settings.parent.mkdir(exist_ok=True)
        settings.write_text(rendered, encoding=c.DEFAULT_ENCODING)
        tm.that(
            tm.ok(
                FlextInfraCodegenConform.Generate.render_vscode_settings(
                    project, codegen=config.Infra.codegen
                )
            ),
            eq=rendered,
        )
