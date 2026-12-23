"""Public workspace Make contracts and canonical regeneration ownership.

Conform generates every profile's Makefile. The declared approval lifecycle,
test runner and public contract descriptions retain their canonical owners.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import flext_infra
from flext_infra import config, infra
from tests import c, m, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraCodegenRepositoryRootScope:
    """Tests for ``FlextInfraCodegenRepositoryRootScope``."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("project_name", "authored_root"),
        [("flext-alpha", "automation"), ("flext-beta", "quality_tools")],
    )
    def test_pyproject_generation_retains_owned_python_scope(
        tmp_path: Path,
        project_name: str,
        authored_root: str,
    ) -> None:
        """Regeneration includes the declared Pyrefly roots at a fixed point."""
        root = tmp_path / project_name
        workspace = u.Tests.standalone_workspace(root, project_name)
        u.Tests.copy_tracked_mise_seeds(root)
        project = tm.not_none(workspace.project)
        tooling = tm.ok(u.Infra.load_tooling_inputs(root)).document
        path_rules = tooling.tools.pyrefly.path_rules
        roots = (*path_rules.env_dirs, authored_root)
        for relative in roots:
            directory = root / relative / tm.not_none(project.package_name)
            directory.mkdir(parents=True, exist_ok=True)
            (directory / "__init__.py").write_text("", encoding="utf-8")
        request = m.Infra.CodegenGenerateRequest(
            root=root,
            what=c.Infra.CodegenConformSurface.PYPROJECT,
            scope=c.Infra.CodegenConformScope.SELF,
        )
        published = root / c.PYPROJECT_FILENAME
        first = tm.ok(infra.codegen_generate(request))
        tm.that(first.written_files, has=published)
        rendered = published.read_text(encoding="utf-8")
        pyrefly = u.Tests.toml_table_at(rendered, "tool", "pyrefly")
        tm.that(
            frozenset(u.Tests.toml_strings(pyrefly[c.Infra.PROJECT_INCLUDES])),
            eq=frozenset(f"{relative}/**/*.py*" for relative in path_rules.env_dirs),
        )
        second = tm.ok(infra.codegen_generate(request))
        tm.that(second.written_files, empty=True)
        tm.that(published.read_text(encoding="utf-8"), eq=rendered)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_selected_member_mod_text_owns_its_real_workspace_scope(
        tmp_path: Path,
    ) -> None:
        """A generated member Makefile rewrites its member from workspace CWD."""
        root = tmp_path / "scope-workspace"
        member = u.Tests.WorktreeFixture.governed_workspace_with_member(root)
        tm.ok(
            infra.codegen_generate(
                m.Infra.CodegenGenerateRequest(
                    root=root,
                    what=c.Infra.CodegenConformSurface.MAKEFILE,
                    scope=c.Infra.CodegenConformScope.ALL,
                ),
            ),
        )
        tm.ok(u.Tests.create_python_environment(root))
        tm.ok(
            infra.codegen_generate(
                m.Infra.CodegenGenerateRequest(
                    root=member,
                    what=c.Infra.CodegenConformSurface.ENVRC,
                    scope=c.Infra.CodegenConformScope.SELF,
                ),
            ),
        )
        shutil.copy2(
            Path(sys.executable).with_name(c.Infra.RUFF),
            u.Infra.runtime_python(root).with_name(c.Infra.RUFF),
        )
        sentinel = root / "scope_sentinel.py"
        selected = member / "scope_selected.py"
        original = 'value = "scope_before"\n'
        tm.ok(u.Cli.atomic_write_text_file(sentinel, original))
        tm.ok(u.Cli.atomic_write_text_file(selected, original))
        for project in (root, member):
            relative = sentinel.name if project == root else selected.name
            tm.ok(
                u.Cli.atomic_write_text_file(
                    project / c.Infra.CODEMOD_TEXT_RULES_RELPATH,
                    "rules:\n"
                    "  - id: private-scope-contract\n"
                    f"    include: ['{relative}']\n"
                    "    find: 'scope_before'\n"
                    "    replace: 'scope_after'\n",
                )
            )
        result = tm.ok(
            u.Tests.run_isolated_make(
                [
                    "-f",
                    str((member / c.Infra.MAKEFILE_FILENAME).relative_to(root)),
                    "mod",
                    "RULES=private-scope-contract",
                ],
                cwd=root,
            )
        )
        tm.that(
            u.Cli.process_succeeded(result.outcome),
            eq=True,
            msg=result.stdout + result.stderr,
        )
        tm.that(selected.read_text(encoding="utf-8"), eq='value = "scope_after"\n')
        tm.that(sentinel.read_text(encoding="utf-8"), eq=original)
        receiver = tmp_path / "receiver"
        receiver.mkdir()
        rejected = tm.ok(
            u.Tests.run_isolated_make(
                [
                    "-f",
                    str((member / c.Infra.MAKEFILE_FILENAME).relative_to(root)),
                    "mod",
                    "RULES=callback:production-usage",
                    f"CONSUMER_ROOTS={receiver} {tmp_path / 'absent-receiver'}",
                ],
                cwd=root,
            )
        )
        tm.that(u.Cli.process_succeeded(rejected.outcome), eq=False)
        tm.that(
            rejected.stdout + rejected.stderr,
            has="consumer roots must be existing absolute checkout roots",
        )
        tm.that(sentinel.read_text(encoding="utf-8"), eq=original)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_conform_owns_repository_root_makefile() -> None:
        """The single Makefile render entry includes the workspace profile."""
        makefile_entries = tuple(
            entry
            for entry in config.Infra.codegen.templates.entries
            if entry.destination == c.Infra.MAKEFILE_FILENAME
        )
        tm.that(makefile_entries, len=1)
        tm.that(makefile_entries[0].profiles, has=c.Infra.MakeProfile.WORKSPACE)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_repository_root_projection_uses_workspace_profile(tmp_path: Path) -> None:
        """The workspace profile binds one local CLI process per gate verb."""
        repository = u.Tests.repository_ref("workspace-fixture")
        workspace = u.Tests.workspace_spec(
            repository,
            project=u.Tests.project_spec(repository.name),
        )
        root = u.Tests.git_repository(tmp_path, "workspace")
        rendered = u.Tests.conform_makefile_text(root, workspace)
        tm.that(rendered, has="MAKE_PROFILE := workspace")
        tm.that(rendered, lacks="_builtin-self-")
        tm.ok(rendered.endswith("\n"))
        tm.fail(rendered.endswith("\n\n"))

        make = config.Infra.codegen.make
        for verb, profile_path in (
            (c.Infra.VERB_CHECK, make.check_profile_path),
            (c.Infra.VERB_TEST, make.tests_profile_path),
        ):
            command = (
                f"{c.Infra.CLI_GROUP_WORKSPACE} {verb} "
                '--repository-root "$(PROJECT_ROOT)"'
            )
            invoked = tuple(line for line in rendered.splitlines() if command in line)
            tm.that(invoked, length=1)
            tm.that(
                invoked[0],
                has=f'FLEXT_INFRA_PROFILE_OUTPUT="$(PROJECT_ROOT)/{profile_path}"',
            )
            tm.that(
                invoked[0],
                lacks=[(f"{c.Infra.TIMEOUT_COMMAND} --signal=TERM"), "--apply"],
            )
