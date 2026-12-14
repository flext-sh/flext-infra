"""Tests for layout gitignore, tracked-file moves, and the canonical render.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra import infra
from flext_infra.codegen import FlextInfraCodegenLayout
from tests import c, config, m, tm, u
from tests.unit.codegen import TestsFlextInfraCodegenLayoutSupport

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraCodegenLayoutGitignore:
    """Test suite for layout gitignore, tracked-file moves, and canonical render."""

    @staticmethod
    def _declare_layout_override(root: Path, project_name: str) -> None:
        """Declare the fixture's own policy through the production YAML boundary."""
        artifact = f"{project_name}.local.json"
        override = m.Infra.LayoutProjectOverrideSpec(
            retire_names=(artifact,),
            gitignore_additions=(artifact,),
        )
        TestsFlextInfraCodegenLayoutSupport.declare_layout_override(root, override)

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_apply_adds_ignore_entries_exactly_once(
        cls,
        tmp_path: Path,
    ) -> None:
        """Gitignore additions from the SSOT are appended once across applies."""
        project = TestsFlextInfraCodegenLayoutSupport.build_loose_project(tmp_path)
        cls._declare_layout_override(project, project.name)
        codegen = tm.ok(u.Infra.load_codegen_inputs(project)).spec
        override = codegen.layout.project_overrides[project.name]
        artifact = project / override.retire_names[0]
        original = b'{"preserved": true}\n'
        artifact.write_bytes(original)
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "add", "--", artifact.name], m.Cli.RunRequest(cwd=project)
            ).map(lambda output: output.stdout.strip()),
        )
        engine = TestsFlextInfraCodegenLayoutSupport.layout_engine(
            tmp_path, apply_changes=True
        )

        first = engine.execute()
        tm.ok(first)
        second = engine.execute()
        tm.ok(second)

        ignore = (project / c.Infra.GITIGNORE).read_text(encoding="utf-8")
        entries = ignore.splitlines()
        for pattern in override.gitignore_additions:
            tm.that(entries.count(pattern), eq=1)
        tm.fail(artifact.exists())
        tm.that(
            u.Tests.git_capture(project, "show", f"HEAD:{artifact.name}"),
            eq=original.decode(c.DEFAULT_ENCODING).strip(),
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_apply_uses_git_mv_for_tracked_files(tmp_path: Path) -> None:
        """Tracked sources move through git so history follows the rename."""
        project = TestsFlextInfraCodegenLayoutSupport.build_loose_project(tmp_path)
        engine = TestsFlextInfraCodegenLayoutSupport.layout_engine(
            tmp_path, apply_changes=True
        )

        result = engine.execute()

        tm.ok(result)
        tracked = u.Cli.run(
            [c.Infra.GIT, "ls-files"], m.Cli.RunRequest(cwd=project)
        ).map(lambda output: output.stdout.strip())
        tm.ok(tracked)
        tracked_names = set(tracked.value.split())
        tm.ok("docs/guides/intro.md" in tracked_names)
        tm.fail("guides/intro.md" in tracked_names)
        tm.fail("output.log" in tracked_names)

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_managed_ignore_render_includes_layout_additions(
        cls,
        tmp_path: Path,
    ) -> None:
        """The canonical ignore render owns the layout SSOT additions."""
        project = TestsFlextInfraCodegenLayoutSupport.build_loose_project(tmp_path)
        cls._declare_layout_override(project, project.name)
        codegen = tm.ok(u.Infra.load_codegen_inputs(project)).spec
        override = codegen.layout.project_overrides[project.name]
        rendered = u.Infra.render_project_gitignore(
            codegen,
            profile=c.Infra.MakeProfile.STANDALONE,
            project_name=project.name,
            project_dir=project,
        )

        entries = tm.ok(rendered).splitlines()
        for pattern in override.gitignore_additions:
            tm.that(entries.count(pattern), eq=1)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_rendered_ignore_keeps_backup_named_python_sources(
        tmp_path: Path,
    ) -> None:
        """A backup module is source code even when its name contains backup."""
        rendered = u.Infra.render_project_gitignore(
            config.Infra.codegen,
            profile=c.Infra.MakeProfile.STANDALONE,
            project_name="flext-cli",
        )
        tm.ok(rendered)
        (tmp_path / c.Infra.GITIGNORE).write_text(rendered.value, encoding="utf-8")
        tm.ok(
            u.Cli.run([c.Infra.GIT, "init"], m.Cli.RunRequest(cwd=tmp_path)).map(
                lambda output: output.stdout.strip()
            )
        )
        source = tmp_path / "src" / "demo_app" / "workspace_backup_request.py"
        source.parent.mkdir(parents=True)
        source.write_text("pass\n", encoding="utf-8")
        tracked = u.Cli.run(
            [c.Infra.GIT, "check-ignore", str(source.relative_to(tmp_path))],
            m.Cli.RunRequest(cwd=tmp_path),
        ).map(lambda output: output.stdout.strip())
        tm.ok(tracked.failure)

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "directory_suffix", ["", "-lane"]
    )
    def test_rendered_ignore_satisfies_layout_additions(
        cls,
        tmp_path: Path,
        directory_suffix: str,
    ) -> None:
        """The public ignore renderer satisfies the layout consumer.

        The planner used to render ``base/ignore.j2`` from its own section list
        without the layout override, so generation never satisfied the layout gate
        and a governed member ended up hand-editing the projection. One owner now
        derives the sections for every renderer: after conform, the layout engine
        finds no missing ignore pattern for a project declared in the SSOT.

        The override is keyed by the declared ``[project].name``, never by the
        checkout directory: a linked worktree named after its lane renders the same
        additions (conform used ``repository_root.name`` and dropped them there).
        """
        repository = u.Tests.repository_ref(config.Infra.name)
        owner = f"{repository.name}-layout-consumer"
        root = tmp_path / f"{owner}{directory_suffix}"
        root.mkdir(parents=True)
        repository = u.Tests.repository_ref(owner, role=c.Infra.MakeProfile.STANDALONE)
        integration = u.Tests.integration()
        u.Tests.initialize_unborn_git_repo(
            root,
            origin_url=repository.url,
            branch=integration.branch,
        )
        u.Tests.copy_tracked_mise_seeds(root)
        u.Tests.write_project_beads_config(root, owner)
        tm.ok(
            u.Cli.atomic_write_text_file(
                root / c.PYPROJECT_FILENAME,
                f"[project]\nname = {owner!r}\nversion = '0.1.0'\n"
                f"dependencies = [{u.Tests.flext_source()!r}]\n",
            )
        )
        declaration = m.Infra.RepositoryDeltaSpec.model_validate({
            "project": u.Tests.project_spec(owner).model_copy(
                update={"upstream": "flext_cli"}
            ),
            "integration": integration,
        })
        tm.ok(
            u.Cli.yaml_dump(
                root / c.CONFIG_DIR_NAME / c.Infra.CODEGEN_CONFIG_FILENAME,
                {
                    "Infra": {
                        "codegen": {
                            "repository": declaration.model_dump(
                                mode="json", exclude_unset=True
                            ),
                        },
                    },
                },
            )
        )
        cls._declare_layout_override(root, owner)
        codegen = tm.ok(u.Infra.load_codegen_inputs(root)).spec
        override = codegen.layout.project_overrides[owner]
        tm.ok(
            infra.codegen_conform(
                u.Tests.conform_request(
                    root,
                    what=c.Infra.CodegenConformSurface.GITIGNORE,
                    mode=c.Infra.CodegenConformMode.APPLY,
                )
            ),
        )
        entries = (root / c.Infra.GITIGNORE).read_text(encoding="utf-8").splitlines()
        missing = tuple(
            pattern
            for pattern in override.gitignore_additions
            if entries.count(pattern) != 1
        )
        tm.that(missing, eq=())
        report = FlextInfraCodegenLayout(repository_root=root).check_project(root)
        tm.that(report.project, eq=owner)
        tm.that(
            tuple(
                finding for finding in report.findings if finding.rule == "gitignore"
            ),
            eq=(),
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_layout_preserves_tracked_ignored_files_and_ignores_local_artifacts(
        tmp_path: Path,
    ) -> None:
        """Local ignored files are not layout inputs; tracked files stay."""
        project = TestsFlextInfraCodegenLayoutSupport.build_loose_project(tmp_path)
        local = project / "local-artifact"
        tracked = project / "tracked-artifact"
        local.write_text("local\n", encoding="utf-8")
        tracked.write_text("tracked\n", encoding="utf-8")
        ignore = project / c.Infra.GITIGNORE
        content = ignore.read_text(encoding="utf-8") if ignore.exists() else ""
        ignore.write_text(
            f"{content}\n{local.name}\n{tracked.name}\n",
            encoding="utf-8",
        )
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "add", "--force", "--", tracked.name],
                m.Cli.RunRequest(cwd=project),
            ).map(lambda output: output.stdout.strip()),
        )

        report = TestsFlextInfraCodegenLayoutSupport.layout_engine(
            tmp_path, apply_changes=False
        ).plan_project(project)

        paths = {finding.path for finding in report.findings}
        tm.fail(local.name in paths)
        tm.ok(tracked.name in paths)
