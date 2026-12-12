"""Edge-case tests for public discovery behavior.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
import os
from pathlib import Path

from tests import c, t, tm, u


class TestsFlextInfraDiscoveryInfraDiscoveryEdgeCases:
    """Edge-case tests for project discovery."""

    @u.Tests.fixture(autouse=True)
    @staticmethod
    def _git_checkout(tmp_path: Path) -> None:
        """Every discovery scenario is a real checkout, like every project."""
        u.Tests.git_bootstrap(tmp_path, ("init", "--quiet"))

    @staticmethod
    @c.Tests.MARK.parametrize(
        ("source", "expected"),
        [
            ("class Alpha: ...\n__all__ = ['Alpha']\n", ("Alpha",)),
            ("class Alpha: ...\nclass Beta: ...\n", ("Alpha", "Beta")),
            ("from x import Gamma\nclass Alpha: ...\n", ("Alpha",)),
            ("__all__ = ['Beta', 'Alpha']\nclass Alpha: ...\n", ("Beta", "Alpha")),
        ],
    )
    def test_module_exports_follow_declared_source(
        tmp_path: Path, source: str, expected: tuple[str, ...]
    ) -> None:
        """Explicit ``__all__`` wins; otherwise only local classes are exported."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        path = package / "provider.py"
        path.write_text(source, encoding="utf-8")
        with u.Infra.facade_source_project(root) as (project, _sources):
            module = u.Infra.require_source_module(
                project.get_pymodule(
                    project.get_resource(path.relative_to(root).as_posix())
                )
            )
            tm.that(u.Infra.module_export_names_source(module), eq=expected)

    @staticmethod
    def test_publication_policy_reuses_unchanged_syntax(
        tmp_path: Path,
        monkeypatch: t.Tests.MonkeyPatch,
    ) -> None:
        """An unchanged declaration parses once across repeated policy reads."""
        u.Tests.git_bootstrap(tmp_path, ("init", "--quiet"))
        package = tmp_path / c.Infra.DEFAULT_SRC_DIR / "package"
        nested = package / "nested"
        nested.mkdir(parents=True)
        (tmp_path / c.PYPROJECT_FILENAME).write_text(
            "[project]\nname = 'package'\nversion = '1.0.0'\n",
            encoding=c.DEFAULT_ENCODING,
        )
        for directory in (package, nested):
            (directory / c.Infra.INIT_PY).write_text("", encoding=c.DEFAULT_ENCODING)
        source = nested / "component.py"
        source.write_text(
            "class Component:\n    pass\n\n__all__ = ['Component']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        u.Tests.git_bootstrap(tmp_path, ("add", "-A"))
        parsed: list[str] = []
        native_parse = ast.parse

        def record(source: str, filename: str = "<unknown>") -> ast.Module:
            parsed.append(source)
            return native_parse(source, filename)

        with u.Infra.facade_source_project(tmp_path) as (project, _):
            original = u.Infra.publication_policy(source, rope_project=project)
            monkeypatch.setattr(ast, "parse", record)
            repeated = original
            for _ in range(3):
                repeated = u.Infra.publication_policy(source, rope_project=project)
            tm.ok(repeated == original)
        component_parses = [text for text in parsed if "class Component" in text]
        tm.that(component_parses, eq=[])

    @staticmethod
    def test_publication_exports_follow_content_with_an_unchanged_timestamp(
        tmp_path: Path,
    ) -> None:
        """A fresh authenticated epoch never reuses another source's exports."""
        package = tmp_path / c.Infra.DEFAULT_SRC_DIR / "package"
        package.mkdir(parents=True)
        (tmp_path / c.PYPROJECT_FILENAME).write_text(
            "[project]\nname = 'package'\nversion = '1.0.0'\n",
            encoding=c.DEFAULT_ENCODING,
        )
        (package / c.Infra.INIT_PY).write_text("", encoding=c.DEFAULT_ENCODING)
        source = package / "component.py"
        source.write_text("__all__ = []\n", encoding=c.DEFAULT_ENCODING)
        original_time = source.stat()
        with u.Infra.facade_source_project(tmp_path) as (project, _):
            tm.that(
                u.Infra.publication_policy(
                    source, rope_project=project
                ).allow_main_export,
                eq=False,
            )
        source.write_text(
            "def main():\n    pass\n\n__all__ = ['main']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        os.utime(source, ns=(original_time.st_atime_ns, original_time.st_mtime_ns))
        with u.Infra.facade_source_project(tmp_path) as (project, _):
            tm.that(
                u.Infra.publication_policy(
                    source, rope_project=project
                ).allow_main_export,
                eq=True,
            )

    @staticmethod
    @c.Tests.MARK.parametrize("suffix", [c.Infra.EXT_PYTHON, c.Infra.EXT_PYTHON_STUB])
    def test_source_files_discover_their_authenticated_project_root(
        tmp_path: Path, suffix: str
    ) -> None:
        """A source or stub file is never queried as an enclosing directory."""
        package = tmp_path / c.Infra.DEFAULT_SRC_DIR / "package"
        package.mkdir(parents=True)
        source = package / f"module{suffix}"
        source.write_text("", encoding=c.DEFAULT_ENCODING)
        with u.Infra.facade_source_project(tmp_path) as (project, _):
            tm.that(u.Infra.project_root(source, source_project=project), eq=tmp_path)

    @staticmethod
    @c.Tests.MARK.parametrize("nested_manifest", [False, True])
    @c.Tests.MARK.parametrize("suffix", [c.Infra.EXT_PYTHON, c.Infra.EXT_PYTHON_STUB])
    def test_nearest_manifest_owns_nestedsource_layout(
        tmp_path: Path, suffix: str, *, nested_manifest: bool
    ) -> None:
        """A nested src tree belongs to the closest declared project."""
        (tmp_path / c.PYPROJECT_FILENAME).write_text(
            "[project]\nname = 'outer'\nversion = '1.0.0'\n",
            encoding=c.DEFAULT_ENCODING,
        )
        nested = tmp_path / "examples" / "demo"
        package = nested / c.Infra.DEFAULT_SRC_DIR / "package"
        package.mkdir(parents=True)
        source = package / f"module{suffix}"
        source.write_text("", encoding=c.DEFAULT_ENCODING)
        if nested_manifest:
            (nested / c.PYPROJECT_FILENAME).write_text(
                "[project]\nname = 'inner'\nversion = '1.0.0'\n",
                encoding=c.DEFAULT_ENCODING,
            )
        expected = nested if nested_manifest else tmp_path
        tm.that(u.Infra.project_root(source), eq=expected)
        with u.Infra.facade_source_project(tmp_path) as (project, _):
            tm.that(u.Infra.project_root(source, source_project=project), eq=expected)

    @staticmethod
    @c.Tests.MARK.parametrize("suffix", [c.Infra.EXT_PYTHON, c.Infra.EXT_PYTHON_STUB])
    def test_publication_policy_preserves_explicit_project_layout(
        tmp_path: Path, suffix: str
    ) -> None:
        """Implicit and supplied layouts publish the same authenticated policy."""
        package = tmp_path / c.Infra.DEFAULT_SRC_DIR / "package"
        package.mkdir(parents=True)
        (tmp_path / c.PYPROJECT_FILENAME).write_text(
            "[project]\nname = 'package'\nversion = '1.0.0'\n",
            encoding=c.DEFAULT_ENCODING,
        )
        (package / c.Infra.INIT_PY).write_text("", encoding=c.DEFAULT_ENCODING)
        source = package / f"component{suffix}"
        source.write_text(
            "class Component:\n    pass\n\n__all__ = ['Component']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        with u.Infra.facade_source_project(tmp_path) as (project, _):
            layout = u.Infra.layout(tmp_path, rope_project=project)
            tm.that(layout, none=False)
            implicit = u.Infra.publication_policy(source, rope_project=project)
            explicit = u.Infra.publication_policy(
                source, rope_project=project, project_layout=layout
            )
            tm.that(implicit.model_dump(), eq=explicit.model_dump())

    @staticmethod
    def test_standalone_never_discovers_undeclared_child_projects(
        tmp_path: Path,
    ) -> None:
        """Test standalone never discovers undeclared child projects."""
        service = u.Infra()
        repository_root = tmp_path
        non_git_dir = repository_root / "non_git_project"
        non_git_dir.mkdir()
        (non_git_dir / c.PYPROJECT_FILENAME).write_text(
            "[project]\nname='non_git_project'\ndependencies=['flext-core>=0.1.0']\n",
            encoding="utf-8",
        )
        result = service.discover_projects(repository_root)
        tm.ok(result)
        tm.that(result.value, empty=True)

    @staticmethod
    def test_missing_source_root_yields_no_files(tmp_path: Path) -> None:
        """An absent declared root owns no sources and is no Git failure."""
        tm.that(
            u.Infra.discover_python_files(
                tmp_path / "tests",
                workspace_excluded_top_dirs=frozenset(),
            ),
            eq=(),
        )

    @staticmethod
    def test_find_all_pyproject_files_with_nonexistent_path() -> None:
        """Test find all pyproject files with nonexistent path."""
        service = u.Infra()
        nonexistent = Path("/nonexistent/path/to/workspace")
        result = service.find_all_pyproject_files(nonexistent)
        tm.ok(result, eq=[])

    @staticmethod
    def test_standalone_pyproject_scan_never_reads_parent_or_sibling(
        tmp_path: Path,
    ) -> None:
        """Test standalone pyproject scan never reads parent or sibling."""
        service = u.Infra()
        child = tmp_path / "child"
        sibling = tmp_path / "sibling"
        child.mkdir()
        sibling.mkdir()
        own_pyproject = child / c.PYPROJECT_FILENAME
        own_pyproject.touch()
        (tmp_path / c.PYPROJECT_FILENAME).touch()
        (sibling / c.PYPROJECT_FILENAME).touch()

        result = service.find_all_pyproject_files(child)

        tm.ok(result)
        tm.that(tuple(result.value), eq=(own_pyproject,))

    @staticmethod
    def test_find_all_pyproject_files_with_permission_error(
        tmp_path: Path,
    ) -> None:
        """Test find all pyproject files with permission error."""
        service = u.Infra()
        (tmp_path / c.PYPROJECT_FILENAME).touch()
        result = service.find_all_pyproject_files(tmp_path)
        tm.ok(result)
        tm.ok(len(result.value) >= 1)

    @staticmethod
    def test_discover_projects_skips_no_pyproject_no_gomod(
        tmp_path: Path,
    ) -> None:
        """Test discover projects skips no pyproject no gomod."""
        service = u.Infra()
        repository_root = tmp_path
        proj = repository_root / "incomplete_project"
        proj.mkdir()
        (proj / c.PYPROJECT_FILENAME).write_text(
            "[project]\nname='incomplete_project'\n",
            encoding="utf-8",
        )
        result = service.discover_projects(repository_root)
        tm.ok(result)
        tm.ok(not result.value)

    @staticmethod
    def test_find_all_pyproject_files_skips_unreadable_subdir(
        tmp_path: Path,
    ) -> None:
        """A subdirectory discovery cannot list is skipped, not fatal.

        The subdirectory lies beyond ``PATH_MAX``, so listing it fails with
        ``ENAMETOOLONG`` for every user, root included; permission bits would
        not stop root. The tree is built with ``dir_fd``-relative calls.
        """
        service = u.Infra()
        segment = "d" * 200
        depth = os.pathconf(tmp_path, "PC_PATH_MAX") // (len(segment) + 1) + 1
        descriptor = os.open(tmp_path, os.O_RDONLY | os.O_DIRECTORY)
        try:
            for _ in range(depth):
                os.mkdir(segment, dir_fd=descriptor)
                child = os.open(
                    segment, os.O_RDONLY | os.O_DIRECTORY, dir_fd=descriptor
                )
                os.close(descriptor)
                descriptor = child
            pyproject = os.open(
                c.PYPROJECT_FILENAME,
                os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                0o644,
                dir_fd=descriptor,
            )
            os.write(pyproject, b"[project]\nname='blocked'\n")
            os.close(pyproject)
        finally:
            os.close(descriptor)

        result = service.find_all_pyproject_files(tmp_path)

        tm.ok(result, eq=[])

    @staticmethod
    @c.Tests.MARK.parametrize(
        ("file_name", "expected"),
        [
            ("test_feature.py", True),
            ("feature_test.py", True),
            ("feature_tests.py", True),
            ("conftest.py", True),
            ("helper.py", False),
            ("plain.py", False),
        ],
    )
    def test_pytest_module_admission_names_the_pytest_conventions(
        file_name: str, *, expected: bool
    ) -> None:
        """Test modules, their suffix forms and conftest.py are pytest modules."""
        tm.that(
            u.Infra.pytest_test_module(Path("/repo/tests") / file_name),
            eq=expected,
        )
