"""Tests for FlextInfraConfigFixer — process_file, run, find, fix methods.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING

from typing_extensions import TypeForm

import flext_infra
from flext_infra.deps import FlextInfraConfigFixer, FlextInfraExtraPathsManager
from tests import c, t, tm, u

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraExtendedConfigFixer:
    """Tests for ``FlextInfraExtendedConfigFixer``."""

    @staticmethod
    def _extra_paths_manager(repository_root: Path) -> FlextInfraExtraPathsManager:
        return FlextInfraExtraPathsManager(repository_root=repository_root)

    class TestConfigFixerProcessFile:
        """Test FlextInfraConfigFixer.process_file."""

        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_process_file_missing_file(tmp_path: Path) -> None:
            """Return a typed failure when the pyproject is missing."""
            fixer = FlextInfraConfigFixer(repository_root=tmp_path)
            tm.fail(fixer.process_file(tmp_path / "missing.toml"), has="not found")

        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_process_file_invalid_toml(tmp_path: Path) -> None:
            """Return a typed failure for invalid TOML input."""
            fixer = FlextInfraConfigFixer(repository_root=tmp_path)
            pyproject = tmp_path / c.PYPROJECT_FILENAME
            pyproject.write_text("invalid [[[")
            tm.fail(fixer.process_file(pyproject), has="TOML parse failed")

        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_process_file_no_pyrefly_section(tmp_path: Path) -> None:
            """Leave documents without a Pyrefly table unchanged."""
            fixer = FlextInfraConfigFixer(repository_root=tmp_path)
            pyproject = tmp_path / c.PYPROJECT_FILENAME
            pyproject.write_text("[tool]\nother = true\n")
            result = fixer.process_file(pyproject)
            tm.ok(result)
            tm.that(result.value, empty=True)

        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_process_file_dry_run_no_write(tmp_path: Path) -> None:
            """Keep the source file unchanged during dry-run."""
            fixer = FlextInfraConfigFixer(repository_root=tmp_path)
            pyproject = tmp_path / c.PYPROJECT_FILENAME
            original = "[tool.pyrefly]\nsearch-path = []\n"
            pyproject.write_text(original)
            u.Tests.initialize_git_repo(tmp_path)
            result = fixer.process_file(pyproject, dry_run=True)
            tm.ok(result)
            tm.that(pyproject.read_text(), eq=original)

        @staticmethod
        # Why (suite budget): the call runs the config fixer over a real Git
        # fixture; a loaded host measured 1.38 s against the 2 s ordinary
        # budget.
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_process_file_syncs_search_path_from_public_manager(
            tmp_path: Path,
        ) -> None:
            """Synchronize search paths through the public manager."""
            (tmp_path / "typings" / "generated").mkdir(parents=True)
            pyproject = tmp_path / c.PYPROJECT_FILENAME
            pyproject.write_text("[tool.pyrefly]\nsearch-path = []\n", encoding="utf-8")
            u.Tests.initialize_git_repo(tmp_path)

            result = FlextInfraConfigFixer(repository_root=tmp_path).process_file(
                pyproject,
            )

            tm.ok(result)
            tm.that(result.value, has="synchronized search-path from YAML rules")
            pyrefly = u.Tests.toml_table_at(
                pyproject.read_text(encoding="utf-8"),
                "tool",
                "pyrefly",
            )
            tm.that(
                tuple(u.Tests.strings(pyrefly["search-path"])),
                eq=TestsFlextInfraExtendedConfigFixer._extra_paths_manager(
                    tmp_path,
                ).pyrefly_search_paths(project_dir=tmp_path),
            )

        @staticmethod
        # Why (suite budget): the call runs the config fixer over a real Git
        # fixture; a loaded host measured 1.28 s against the 2 s ordinary
        # budget.
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_process_file_keeps_all_existing_tracked_project_includes(
            tmp_path: Path,
        ) -> None:
            """Keep every existing tracked Python root in project includes."""
            u.Tests.write_project_beads_config(tmp_path, "tmp")
            (tmp_path / "src").mkdir()
            (tmp_path / "src" / "package.py").write_text(
                "VALUE = 1\n",
                encoding="utf-8",
            )
            (tmp_path / "tests").mkdir()
            (tmp_path / "tests" / "test_package.py").write_text(
                "def test_package() -> None:\n    pass\n",
                encoding="utf-8",
            )
            pyproject = tmp_path / c.PYPROJECT_FILENAME
            pyproject.write_text(
                (
                    "[tool.pyrefly]\n"
                    "search-path = ['src']\n"
                    "project-includes = ['src/**/*.py*', 'tests/**/*.py*']\n"
                ),
                encoding="utf-8",
            )
            u.Tests.initialize_git_repo(tmp_path)

            result = FlextInfraConfigFixer(repository_root=tmp_path).process_file(
                pyproject,
            )

            tm.ok(result)
            tm.that(result.value, lacks="synchronized project-includes from YAML rules")
            pyrefly = u.Tests.toml_table_at(
                pyproject.read_text(encoding="utf-8"),
                "tool",
                "pyrefly",
            )
            tm.that(pyrefly["project-includes"], eq=["src/**/*.py*", "tests/**/*.py*"])

        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_process_file_preserves_unrelated_toml_comments_and_formatting(
            tmp_path: Path,
        ) -> None:
            """Preserve unrelated TOML trivia while changing Pyrefly keys."""
            pyproject = tmp_path / c.PYPROJECT_FILENAME
            pyproject.write_text(
                (
                    "[project]\n"
                    "name = 'sample'\n"
                    "# keep dependency context\n"
                    "dependencies = [\n"
                    "    # keep dependency item comment\n"
                    "    'flext-core',\n"
                    "]\n\n"
                    "[tool.ruff]\n"
                    "line-length = 120\n\n"
                    "[tool.pyrefly]\n"
                    "search-path = []\n"
                    "project-excludes = []\n\n"
                    "[tool.pyrefly.errors]\n"
                    'bad-return = "error"\n\n'
                    "# [MANAGED] vulture\n"
                    "[tool.vulture]\n"
                    "paths = ['src']\n"
                ),
                encoding="utf-8",
            )
            u.Tests.initialize_git_repo(tmp_path)

            result = FlextInfraConfigFixer(repository_root=tmp_path).process_file(
                pyproject,
            )

            tm.ok(result)
            updated = pyproject.read_text(encoding="utf-8")
            tm.that(updated, contains="# keep dependency context")
            tm.that(updated, contains="# keep dependency item comment")
            tm.that(updated, contains="line-length = 120")
            tm.that(updated, contains="# [MANAGED] vulture")
            tm.that(result.value, has="synchronized search-path from YAML rules")

        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_process_file_removes_ignored_sub_configs_via_public_api(
            tmp_path: Path,
        ) -> None:
            """Remove ignored Pyrefly sub-configurations through the public API."""
            pyproject = tmp_path / c.PYPROJECT_FILENAME
            pyproject.write_text(
                (
                    "[tool.pyrefly]\n"
                    'search-path = ["src"]\n'
                    "sub-config = [\n"
                    '  { matches = "*.py", ignore = true },\n'
                    '  { matches = "*.pyi", ignore = false },\n'
                    "]\n"
                ),
                encoding="utf-8",
            )
            u.Tests.initialize_git_repo(tmp_path)

            result = FlextInfraConfigFixer(repository_root=tmp_path).process_file(
                pyproject,
            )

            tm.ok(result)
            tm.that(result.value, has="removed ignore=true sub-config for '*.py'")
            pyrefly = u.Tests.toml_table_at(
                pyproject.read_text(encoding="utf-8"),
                "tool",
                "pyrefly",
            )
            expected_sub_configs: t.JsonList = [{"matches": "*.pyi", "ignore": False}]
            tm.that(pyrefly["sub-config"], eq=expected_sub_configs)

        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_process_file_syncs_root_project_excludes_via_public_api(
            tmp_path: Path,
        ) -> None:
            """Synchronize root exclusions from the validated config singleton."""
            pyproject = tmp_path / c.PYPROJECT_FILENAME
            pyproject.write_text(
                ('[tool.pyrefly]\nsearch-path = ["src"]\nproject-excludes = []\n'),
                encoding="utf-8",
            )
            u.Tests.initialize_git_repo(tmp_path)

            fixer = FlextInfraConfigFixer(repository_root=tmp_path)
            result = fixer.process_file(pyproject)

            tm.ok(result)
            tm.that(result.value, has="synchronized project-excludes from YAML rules")
            pyrefly = u.Tests.toml_table_at(
                pyproject.read_text(encoding="utf-8"),
                "tool",
                "pyrefly",
            )
            # Declared tool globs plus the generated-source trees of the
            # codegen artifact key: the one exclusion every analyzer shares.
            tm.that(
                pyrefly["project-excludes"],
                eq=list(
                    u.Infra.pyrefly_project_excludes(
                        u.Infra.native_tool_setting(
                            tm.ok(u.Infra.load_tooling_inputs(tmp_path)).document,
                            c.Infra.PYREFLY,
                            c.Infra.PROJECT_EXCLUDES,
                            TypeForm(Sequence[str]),
                        ),
                        codegen=u.Infra.load_codegen_inputs(tmp_path).unwrap().spec,
                    )
                ),
            )

    class TestConfigFixerRun:
        """Test FlextInfraConfigFixer.run."""

        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_run_with_empty_projects(tmp_path: Path) -> None:
            """Accept an empty project selection."""
            fixer = FlextInfraConfigFixer(repository_root=tmp_path)
            result = fixer.run([])
            tm.ok(result)
            tm.that(len(result.value), gte=0)

        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_run_with_nonexistent_projects(tmp_path: Path) -> None:
            """Fail closed when an explicit project selection is inaccessible."""
            u.Tests.reject_inaccessible_config_project(tmp_path)

        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_run_with_dry_run_flag(tmp_path: Path) -> None:
            """Execute the workspace runner in dry-run mode."""
            fixer = FlextInfraConfigFixer(repository_root=tmp_path)
            tm.ok(fixer.run([], dry_run=True))

        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_run_with_verbose_flag(tmp_path: Path) -> None:
            """Execute the workspace runner with verbose reporting."""
            fixer = FlextInfraConfigFixer(repository_root=tmp_path)
            tm.ok(fixer.run([], verbose=True))

    class TestConfigFixerExecute:
        """Test FlextInfraConfigFixer.execute method."""

        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_execute_returns_failure(tmp_path: Path) -> None:
            """Require the typed command entry point for execution."""
            fixer = FlextInfraConfigFixer(repository_root=tmp_path)
            tm.fail(fixer.execute(), has="Use execute_command() directly")

    class TestConfigFixerToArray:
        """Test u.Cli.toml_array."""

        @staticmethod
        @flext_infra.FlextInfraTestRunner.nodes.mark.slow
        def test_to_array_creates_array() -> None:
            """Create a TOML array from typed string items."""
            items = ("a", "b", "c")
            arr = u.Cli.toml_array(items)
            tm.that(len(arr), eq=len(items))
            tm.that(u.Cli.toml_as_string_list(arr), eq=items)
