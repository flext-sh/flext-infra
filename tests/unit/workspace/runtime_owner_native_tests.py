"""Resolve nested runtime ownership with native Git and UV declarations.

Copyright (c) 2026 Datacosmos. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from flext_infra import FlextInfraTestRunner
from flext_infra.workspace import FlextInfraWorkspaceDetector
from tests import c, m, tm, u


class TestsFlextInfraRuntimeOwnerNative:
    """Authenticate the reader before native membership elects its owner."""

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "association",
        ["independent", "member", "excluded", "own-workspace", "monorepo", "submodule"],
    )
    @FlextInfraTestRunner.nodes.mark.slow
    def test_native_membership_uses_the_requested_projects_toolchain(
        tmp_path: Path,
        association: str,
    ) -> None:
        """Keep independent tools local and preserve declared shared runtimes."""
        root = tmp_path / "enclosing"
        root.mkdir()
        u.Tests.initialize_git_repo(root)
        child = root / "member"
        if association == "submodule":
            origin = tmp_path / "origin"
            origin.mkdir()
            u.Tests.initialize_git_repo(origin)
            tm.ok(
                u.Cli.run(
                    (
                        "git",
                        "-c",
                        "protocol.file.allow=always",
                        "submodule",
                        "add",
                        str(origin),
                        child.name,
                    ),
                    m.Cli.RunRequest(cwd=root),
                ).map(lambda _: True),
            )
        else:
            child.mkdir()
            if association != "monorepo":
                u.Tests.initialize_git_repo(child)
        workspace = association in {"member", "excluded", "own-workspace", "monorepo"}
        (root / c.PYPROJECT_FILENAME).write_text(
            "[project]\nname = 'fixture-parent'\nversion = '1.0'\n"
            + ("[tool.uv.workspace]\nmembers = ['member']\n" if workspace else "")
            + ("exclude = ['member']\n" if association == "excluded" else ""),
            encoding=c.DEFAULT_ENCODING,
        )
        (child / c.PYPROJECT_FILENAME).write_text(
            "[project]\nname = 'fixture-child'\nversion = '1.0'\n"
            + ("[tool.uv.workspace]\n" if association == "own-workspace" else ""),
            encoding=c.DEFAULT_ENCODING,
        )
        independent = association == "independent"
        u.Tests.copy_tracked_mise_seeds(child if independent else root)
        tm.that((root / c.Infra.MISE_TOML_FILENAME).is_file(), eq=not independent)
        tm.that((child / c.Infra.MISE_TOML_FILENAME).is_file(), eq=independent)

        observed = tm.ok(FlextInfraWorkspaceDetector.resolution_context(child))

        owner = (
            root if association in {"member", "monorepo", "submodule"} else child
        ).resolve()
        tm.that(observed.project_root, eq=child.resolve())
        tm.that(observed.runtime_root, eq=owner)
        tm.that(observed.resolution_root, eq=owner)
        tm.that(observed.pyproject_path, eq=owner / c.PYPROJECT_FILENAME)
        tm.that(observed.lock_path, eq=owner / c.Infra.UV_LOCK_FILENAME)
        tm.that(observed.environment_path, eq=owner / c.Infra.ENVIRONMENT_DIRECTORY)
