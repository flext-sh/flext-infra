"""Project-owned ignore patterns: declaration, composition, and rendering.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

import flext_infra
from flext_infra import config
from flext_infra.codegen import FlextInfraCodegenConform
from tests import c, m, t, tm, u


class TestsFlextInfraProjectGitignorePatterns:
    """A project declares the ignores the fleet scaffold cannot know."""

    @staticmethod
    def _project(root: Path, documents: Mapping[str, str]) -> Path:
        root.mkdir(parents=True)
        (root / "config").mkdir()
        for name, body in documents.items():
            (root / "config" / name).write_text(body, encoding="utf-8")
        return root

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_declared_patterns_render_as_one_project_section(
        self,
        tmp_path: Path,
    ) -> None:
        """Test declared patterns render as one project section."""
        root = self._project(
            tmp_path / "project",
            {
                "tooling.yaml": (
                    "ManagedArtifacts:\n  Gitignore:\n    patterns:\n"
                    "      - .dcache/\n      - mcp/generated/*\n"
                    "      - '!mcp/generated/.gitkeep'\n"
                ),
            },
        )

        rendered = u.Infra.render_project_gitignore(
            config.Infra.codegen,
            profile=c.Infra.MakeProfile.STANDALONE,
            project_name=root.name,
            project_dir=root,
        )

        text = tm.ok(rendered)
        section = text.index(c.Infra.GITIGNORE_PROJECT_SECTION_NAME)
        tm.that(
            text.index(".dcache/", section) < text.index("mcp/generated/*", section),
            truth=True,
        )
        tm.that("!mcp/generated/.gitkeep" in text[section:], truth=True)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_patterns_compose_across_documents_without_duplicates(
        self,
        tmp_path: Path,
    ) -> None:
        """Test patterns compose across documents without duplicates."""
        root = self._project(
            tmp_path / "project",
            {
                "one.yaml": (
                    "ManagedArtifacts:\n  Gitignore:\n    patterns: [.dcache/, logs/]\n"
                ),
                "two.yaml": (
                    "ManagedArtifacts:\n  Gitignore:\n    patterns: [logs/, .serena/]\n"
                ),
            },
        )

        resolved = u.Infra.load_project_managed_artifacts(root)

        patterns = tm.ok(resolved).artifacts.Gitignore.patterns
        tm.that(sorted(patterns) == [".dcache/", ".serena/", "logs/"], truth=True)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_only_document_input_decodes_pattern_and_block_lists(
        self, tmp_path: Path
    ) -> None:
        """Document decoding admits lists; strict Python validation rejects them."""
        root = self._project(tmp_path / "project", {})
        payload: t.JsonDict = {
            "patterns": [".dcache/"],
            "preserved_blocks": [
                {
                    "begin": "# BEGIN external projection",
                    "end": "# END external projection",
                }
            ],
        }
        tm.ok(
            u.Cli.yaml_dump(
                root / "config" / "tooling.yaml",
                {"ManagedArtifacts": {"Gitignore": payload}},
            )
        )
        gitignore = tm.ok(
            u.Infra.load_project_managed_artifacts(root)
        ).artifacts.Gitignore
        tm.that(gitignore.patterns, eq=(".dcache/",))
        tm.that(
            gitignore.preserved_blocks,
            eq=(
                m.Infra.ProjectGitignorePreservedBlock(
                    begin="# BEGIN external projection",
                    end="# END external projection",
                ),
            ),
        )
        with flext_infra.FlextInfraTestRunner.nodes.raises(ValueError) as rejected:
            _ = m.Infra.ProjectGitignoreConfig.model_validate(payload, strict=True)
        for field in ("patterns", "preserved_blocks"):
            tm.that(str(rejected.value), has=field)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_absent_declaration_adds_no_section(self, tmp_path: Path) -> None:
        """Test absent declaration adds no section."""
        root = self._project(
            tmp_path / "project",
            {"tooling.yaml": "ManagedArtifacts: {}\n"},
        )

        rendered = u.Infra.render_project_gitignore(
            config.Infra.codegen,
            profile=c.Infra.MakeProfile.STANDALONE,
            project_name=root.name,
            project_dir=root,
        )

        tm.that(
            c.Infra.GITIGNORE_PROJECT_SECTION_NAME not in tm.ok(rendered), truth=True
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_empty_pattern_is_rejected(self, tmp_path: Path) -> None:
        """Test empty pattern is rejected."""
        root = self._project(
            tmp_path / "project",
            {"tooling.yaml": "ManagedArtifacts:\n  Gitignore:\n    patterns: ['']\n"},
        )

        loaded = u.Infra.load_project_managed_artifacts(root)

        tm.fail(loaded)
        tm.that(loaded.error or "", has="at least 1 character")

    @staticmethod
    def _external_project(root: Path) -> Path:
        """Declare marker ownership without copying external destinations.

        Returns:
            The resulting ``Path``.

        """
        return TestsFlextInfraProjectGitignorePatterns._project(
            root,
            {
                "tooling.yaml": (
                    "ManagedArtifacts:\n  Gitignore:\n    preserved_blocks:\n"
                    "      - begin: '# BEGIN external projection'\n"
                    "        end: '# END external projection'\n"
                ),
            },
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_external_block_survives_render_with_original_bytes(
        self,
        tmp_path: Path,
    ) -> None:
        """The external generator retains exclusive ownership of its block."""
        root = self._external_project(tmp_path / "project")
        external = (
            "# BEGIN external projection\r\n"
            "/projection/a\r\n"
            "/projection/b\r\n"
            "# END external projection\r\n"
        )
        (root / c.Infra.GITIGNORE).write_bytes(("old policy\n\n" + external).encode())

        first = tm.ok(
            u.Infra.render_project_gitignore(
                config.Infra.codegen,
                profile=c.Infra.MakeProfile.STANDALONE,
                project_name=root.name,
                project_dir=root,
            ),
        )
        template = tm.ok(
            u.Infra.render_project_gitignore(
                config.Infra.codegen,
                profile=c.Infra.MakeProfile.STANDALONE,
                project_name=root.name,
            ),
        )
        planned = tm.ok(
            FlextInfraCodegenConform.Generate.compose_project_artifact(
                root,
                c.Infra.GITIGNORE,
                template,
            ),
        )
        tm.that(planned == first, truth=True)
        tm.that(external in first, truth=True)
        tm.that("old policy" not in first, truth=True)
        (root / c.Infra.GITIGNORE).write_bytes(first.encode())
        second = tm.ok(
            u.Infra.render_project_gitignore(
                config.Infra.codegen,
                profile=c.Infra.MakeProfile.STANDALONE,
                project_name=root.name,
                project_dir=root,
            ),
        )
        tm.that(second.encode() == first.encode(), truth=True)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_runtime_policy_survives_preserved_negation(self, tmp_path: Path) -> None:
        """Git enforces local-artifact policy after retaining an external whitelist."""
        root = self._external_project(tmp_path / "project")
        tm.ok(u.Infra.git_init(m.Infra.GitRepoRequest(repo_root=root)))
        relative = Path("runtime-binding.json")
        artifact = m.Infra.TemplateDeclarationSpec(
            profiles=(c.Infra.MakeProfile.STANDALONE,),
            ownership=m.Infra.ManagedFileOwnership(
                owner=c.Infra.CODEGEN_OWNER_VSCODE,
                policy="merge",
                tracking="runtime-local",
            ),
        )
        templates = m.Infra.TemplatesSpec.model_validate(
            {
                "root": config.Infra.codegen.templates.root,
                "entries": {
                    **config.Infra.codegen.templates.catalog,
                    relative.as_posix(): artifact,
                },
            },
        )
        codegen = m.Infra.CodegenConfigSpec.model_validate({
            **config.Infra.codegen.model_dump(exclude_computed_fields=True),
            "templates": templates,
        })
        external = (
            "# BEGIN external projection\n"
            f"!/{relative.as_posix()}\n"
            "# END external projection\n"
        )
        ignore = root / c.Infra.GITIGNORE
        ignore.write_text(external, encoding=c.DEFAULT_ENCODING)
        rendered = tm.ok(
            u.Infra.render_project_gitignore(
                codegen,
                profile=c.Infra.MakeProfile.STANDALONE,
                project_name=root.name,
                project_dir=root,
            ),
        )
        tm.that(external in rendered, truth=True)
        ignore.write_text(rendered, encoding=c.DEFAULT_ENCODING)
        observed = tm.ok(
            u.Cli.run(
                (c.Infra.GIT, "check-ignore", "--no-index", relative.as_posix()),
                m.Cli.RunRequest(cwd=root),
            ),
        )
        tm.that(observed.stdout.strip(), eq=relative.as_posix())
        repeated = tm.ok(
            u.Infra.render_project_gitignore(
                codegen,
                profile=c.Infra.MakeProfile.STANDALONE,
                project_name=root.name,
                project_dir=root,
            ),
        )
        tm.that(repeated, eq=rendered)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "current",
        [
            "# BEGIN external projection\n/only-start\n",
            "# END external projection\n",
            "# END external projection\n# BEGIN external projection\n",
            (
                "# BEGIN external projection\n# BEGIN external projection\n"
                "# END external projection\n"
            ),
            "# BEGIN external projection extra\n# END external projection\n",
        ],
    )
    def test_malformed_external_block_fails_without_rewriting(
        self,
        tmp_path: Path,
        current: str,
    ) -> None:
        """Incomplete, duplicate and modified delimiters never get normalized."""
        root = self._external_project(tmp_path / "project")
        (root / c.Infra.GITIGNORE).write_text(current, encoding="utf-8")

        result = u.Infra.render_project_gitignore(
            config.Infra.codegen,
            profile=c.Infra.MakeProfile.STANDALONE,
            project_name=root.name,
            project_dir=root,
        )

        tm.that(result.failure, truth=True)
        tm.that(
            (root / c.Infra.GITIGNORE).read_text(encoding="utf-8") == current,
            truth=True,
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_undeclared_external_block_is_not_retained(self, tmp_path: Path) -> None:
        """Only the project's typed configuration delegates block ownership."""
        root = self._project(
            tmp_path / "project",
            {"tooling.yaml": "ManagedArtifacts: {}\n"},
        )
        (root / c.Infra.GITIGNORE).write_text(
            "# BEGIN external projection\n/projection/a\n# END external projection\n",
            encoding="utf-8",
        )

        rendered = tm.ok(
            u.Infra.render_project_gitignore(
                config.Infra.codegen,
                profile=c.Infra.MakeProfile.STANDALONE,
                project_name=root.name,
                project_dir=root,
            ),
        )

        tm.that("# BEGIN external projection" not in rendered, truth=True)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_overlapping_declared_blocks_fail(self, tmp_path: Path) -> None:
        """Nested ownership regions are ambiguous and cannot be composed."""
        root = self._project(
            tmp_path / "project",
            {
                "tooling.yaml": (
                    "ManagedArtifacts:\n  Gitignore:\n    preserved_blocks:\n"
                    "      - begin: '# BEGIN outer'\n        end: '# END outer'\n"
                    "      - begin: '# BEGIN inner'\n        end: '# END inner'\n"
                ),
            },
        )
        (root / c.Infra.GITIGNORE).write_text(
            "# BEGIN outer\n# BEGIN inner\n/owned\n# END inner\n# END outer\n",
            encoding="utf-8",
        )

        result = u.Infra.render_project_gitignore(
            config.Infra.codegen,
            profile=c.Infra.MakeProfile.STANDALONE,
            project_name=root.name,
            project_dir=root,
        )

        tm.that(result.failure, truth=True)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_distinct_prefix_markers_preserve_both_blocks(
        self,
        tmp_path: Path,
    ) -> None:
        """A longer exact delimiter is not a malformed shorter delimiter."""
        root = self._project(
            tmp_path / "project",
            {
                "tooling.yaml": (
                    "ManagedArtifacts:\n  Gitignore:\n    preserved_blocks:\n"
                    "      - begin: '# BEGIN external projection'\n"
                    "        end: '# END external projection'\n"
                    "      - begin: '# BEGIN external projection extended'\n"
                    "        end: '# END external projection extended'\n"
                ),
            },
        )
        (root / c.Infra.GITIGNORE).write_text(
            "# BEGIN external projection\n/first\n# END external projection\n\n"
            "# BEGIN external projection extended\n/second\n"
            "# END external projection extended\n",
            encoding="utf-8",
        )

        first = tm.ok(
            u.Infra.render_project_gitignore(
                config.Infra.codegen,
                profile=c.Infra.MakeProfile.STANDALONE,
                project_name=root.name,
                project_dir=root,
            ),
        )
        tm.that(first.count("# BEGIN external projection\n") == 1, truth=True)
        tm.that(first.count("# BEGIN external projection extended\n") == 1, truth=True)
        (root / c.Infra.GITIGNORE).write_text(first, encoding="utf-8")
        second = tm.ok(
            u.Infra.render_project_gitignore(
                config.Infra.codegen,
                profile=c.Infra.MakeProfile.STANDALONE,
                project_name=root.name,
                project_dir=root,
            ),
        )
        tm.that(second == first, truth=True)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_comment_mentioning_marker_is_not_a_delimiter(
        self,
        tmp_path: Path,
    ) -> None:
        """A normal comment may quote a marker without claiming the block."""
        root = self._external_project(tmp_path / "project")
        (root / c.Infra.GITIGNORE).write_text(
            "# This comment quotes # BEGIN external projection for readers.\n"
            "# BEGIN external projection\n/owned\n# END external projection\n",
            encoding="utf-8",
        )

        rendered = tm.ok(
            u.Infra.render_project_gitignore(
                config.Infra.codegen,
                profile=c.Infra.MakeProfile.STANDALONE,
                project_name=root.name,
                project_dir=root,
            ),
        )

        tm.that("# This comment quotes" not in rendered, truth=True)
        # The declared runtime policy stays last, after every external block.
        tm.that(
            rendered.endswith(
                "# BEGIN external projection\n/owned\n# END external projection\n\n"
                + tm.ok(u.Infra.gitignore_runtime_suffix(config.Infra.codegen))
            ),
            truth=True,
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_duplicate_block_declaration_fails(self, tmp_path: Path) -> None:
        """Two project config documents cannot claim the same external marker."""
        root = self._project(
            tmp_path / "project",
            {
                "one.yaml": (
                    "ManagedArtifacts:\n  Gitignore:\n    preserved_blocks:\n"
                    "      - begin: '# BEGIN external projection'\n"
                    "        end: '# END external projection'\n"
                ),
                "two.yaml": (
                    "ManagedArtifacts:\n  Gitignore:\n    preserved_blocks:\n"
                    "      - begin: '# BEGIN external projection'\n"
                    "        end: '# END external projection'\n"
                ),
            },
        )

        tm.that(u.Infra.load_project_managed_artifacts(root).failure, truth=True)
