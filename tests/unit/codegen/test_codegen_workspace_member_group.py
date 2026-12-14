"""The root dev group provisions declared members without sharing their locks.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra import config, infra
from flext_infra.workspace import FlextInfraWorkspaceDetector
from tests import c, m, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraCodegenWorkspaceMemberGroup:
    """Tests for ``FlextInfraCodegenWorkspaceMemberGroup``."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_physical_runtime_verbs_do_not_reinstall_the_declared_graph(
        tmp_path: Path,
    ) -> None:
        """Physical-runtime verbs require an interpreter without reinstalling it."""
        root, _ = u.Tests.render_make_environment(
            tmp_path, c.Infra.MakeProfile.WORKSPACE
        )
        rendered = (root / "Makefile").read_text(encoding="utf-8")
        for verb in config.Infra.codegen.make.verbs:
            if not verb.requires_activation:
                prerequisite = next(
                    line
                    for line in rendered.splitlines()
                    if line.startswith(f"{verb.name}:")
                )
                tm.ok("_builtin_require_interpreter" in prerequisite)
                tm.fail("_builtin_require_environment" in prerequisite)
        tm.fail("LOCAL_EDITABLE_FLAGS" in rendered)
        environment = rendered.split("_builtin_require_environment:", 1)[1].split(
            "\nendif", 1
        )[0]
        tm.fail("pip install" in environment)
        tm.fail("sync --project" in environment)
        tm.fail("PROJECT_INFRA_PYTHONPATH" in rendered)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_workspace_root_group_survives_conform_at_a_fixed_point(
        tmp_path: Path,
    ) -> None:
        """Real root conform declares every attached member and converges."""
        root = tmp_path / "workspace"
        _ = u.Tests.WorktreeFixture.governed_workspace_with_member(root)
        root_pyproject = root / c.PYPROJECT_FILENAME
        members = tm.ok(
            FlextInfraWorkspaceDetector.load_workspace_spec(root),
        ).subprojects
        tm.that(members, length=1)
        member = members[0]
        tm.ok(
            tm.ok(
                FlextInfraWorkspaceDetector.conform_repository(
                    root / member.path,
                    member,
                ),
            ).package,
        )
        requirement = u.Tests.flext_source(member.distribution)
        live = root_pyproject.read_text(encoding="utf-8")
        dev = u.Tests.toml_strings_at(live, "dependency-groups", "dev")
        document = tm.not_none(u.Cli.toml_parse_text(live))
        u.Cli.toml_sync_value(
            u.Cli.toml_ensure_table(document, c.Infra.DEPENDENCY_GROUPS),
            "dev",
            [*dev, requirement],
        )
        dependencies = u.Tests.toml_strings_at(live, "project", "dependencies")
        u.Cli.toml_sync_value(
            u.Cli.toml_ensure_table(document, "project"),
            "dependencies",
            [*dependencies, u.Tests.flext_source()],
        )
        root_pyproject.write_text(u.Cli.toml_dumps(document), encoding="utf-8")

        request = m.Infra.CodegenGenerateRequest(
            root=root,
            what=c.Infra.CodegenConformSurface.PYPROJECT,
            scope=c.Infra.CodegenConformScope.SELF,
        )
        first = tm.ok(infra.codegen_generate(request))
        tm.that(first.written_files, eq=(root_pyproject,))
        rendered = root_pyproject.read_text(encoding="utf-8")
        sources = u.Tests.toml_table_at(rendered, "tool", "uv", "sources")
        tm.that(
            sources[member.distribution],
            eq={"path": member.path.as_posix(), "editable": True},
        )
        tm.that(
            u.Tests.toml_strings_at(rendered, "tool", "uv", "workspace", "exclude"),
            eq=(member.path.as_posix(),),
        )
        tm.that(
            u.Tests.toml_strings_at(rendered, "tool", "uv", "override-dependencies"),
            has=member.distribution,
        )
        tm.that(
            u.Tests.toml_strings_at(rendered, "dependency-groups", "dev"),
            has=requirement,
        )
        tm.that(
            u.Tests.toml_table_at(rendered, c.Infra.DEPENDENCY_GROUPS),
            lacks="workspace",
        )
        second = tm.ok(infra.codegen_generate(request))
        tm.that(second.written_files, empty=True)
        tm.that(root_pyproject.read_text(encoding="utf-8"), eq=rendered)
