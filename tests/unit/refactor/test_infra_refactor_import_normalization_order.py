"""Import-law ordering converges with the formatter's import sorting.

Every normalized source is scenario data under ``tests/fixtures/import-order``.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from tests import FlextInfraTestRunner, c, p, tm, u
from tests.unit.refactor import TestsFlextInfraRefactorImportNormalizationSupport

# Real import-normalization work dominates this module; measured up to 2.02 s
# at load5 55 against the 2 s ordinary budget (flext-0eqr6).
pytestmark = FlextInfraTestRunner.nodes.mark.slow

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraRefactorImportNormalizationOrder(
    TestsFlextInfraRefactorImportNormalizationSupport,
):
    """Observe module-level import ordering through ``normalize_import_source``.

    Premise (measured on a consumer generation run): the import law sorted
    ``from x import y`` among ``import x`` statements and merged ``__future__``
    into the standard library, so every formatter-sorted authored module
    received a rewrite that the formatter's ``I001`` repair then undid. The
    law now orders exactly as the formatter does.
    """

    SCENARIO = "import-order"

    @classmethod
    def _scenario_sources(
        cls, fixture_tree: p.Tests.FixtureTree, tmp_path: Path
    ) -> dict[str, str]:
        """Return every scenario source, materialized beside the project.

        Returns:
            The source text of each import-order case keyed by its stem.

        """
        scenarios = fixture_tree(cls.SCENARIO, destination=tmp_path / "scenarios")
        return {
            path.stem: path.read_text(encoding=c.DEFAULT_ENCODING)
            for path in scenarios.glob("*.py")
        }

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_formatter_sorted_module_is_never_rewritten(
        cls, fixture_tree: p.Tests.FixtureTree, tmp_path: Path
    ) -> None:
        """Straight imports before from-imports, ``__future__`` first: no edit."""
        project, package = cls._project(tmp_path)
        source = cls._scenario_sources(fixture_tree, tmp_path)["formatter-sorted"]

        normalized = u.Infra.normalize_import_source(
            project_root=project,
            file_path=package / "services" / "worker.py",
            source=source,
        )

        tm.ok(normalized, eq=source)

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_unsorted_module_takes_the_formatter_order(
        cls, fixture_tree: p.Tests.FixtureTree, tmp_path: Path
    ) -> None:
        """A from-import ahead of a straight import moves behind it."""
        project, package = cls._project(tmp_path)
        sources = cls._scenario_sources(fixture_tree, tmp_path)

        normalized = u.Infra.normalize_import_source(
            project_root=project,
            file_path=package / "services" / "worker.py",
            source=sources["from-before-straight"],
        )

        tm.ok(normalized, eq=sources["formatter-sorted"])

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("scenario", "expected"),
        [
            ("repeated-package", "formatter-sorted"),
            ("repeated-package-unsorted", "formatter-sorted"),
            ("repeated-package-commented", "repeated-package-commented"),
            ("repeated-package-noted", "repeated-package-noted"),
            ("repeated-package-shared-line", "repeated-package-shared-line"),
            ("repeated-package-star", "repeated-package-star"),
        ],
    )
    def test_one_package_keeps_one_import_statement(
        cls,
        fixture_tree: p.Tests.FixtureTree,
        tmp_path: Path,
        scenario: str,
        expected: str,
    ) -> None:
        """Imports of one package merge, and no comment or statement is lost."""
        project, package = cls._project(tmp_path)
        sources = cls._scenario_sources(fixture_tree, tmp_path)

        normalized = u.Infra.normalize_import_source(
            project_root=project,
            file_path=package / "services" / "worker.py",
            source=sources[scenario],
        )

        tm.ok(normalized, eq=sources[expected])

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_sibling_source_package_ranks_as_first_party(
        cls, fixture_tree: p.Tests.FixtureTree, tmp_path: Path
    ) -> None:
        """A second package under ``src`` sorts behind the third parties."""
        project, package = cls._project(tmp_path)
        source = cls._scenario_sources(fixture_tree, tmp_path)["sibling-package"]

        def normalized() -> p.Result[str]:
            return u.Infra.normalize_import_source(
                project_root=project,
                file_path=package / "services" / "worker.py",
                source=source,
            )

        tm.that(tm.ok(normalized()), ne=source)
        cls._lazy_init(package.parent / "alpha_pkg", {})
        tm.ok(normalized(), eq=source)

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_tests_module_takes_the_order_ruff_itself_gives(
        cls, fixture_tree: p.Tests.FixtureTree, tmp_path: Path
    ) -> None:
        """The codemod and Ruff's own sorter agree on one ``tests`` module.

        Ruff reads the first-party set the repository's ``pyproject.toml``
        declares, ``examples`` and ``tests`` included, and orders numbered
        modules by value. The codemod reads the same owner, so either sorter
        leaves the other's output as it is.
        """
        project, _ = cls._project(tmp_path)
        cls._lazy_init(project / "examples", {"ExamplesDemo": ".demo"})
        cls._lazy_init(project / c.Infra.DIR_TESTS, {"TestsDemo": ".demo"})
        first_party = u.Infra.first_party_namespaces(path=project)
        tm.that(set(first_party), eq={"demo_pkg", "examples", c.Infra.DIR_TESTS})
        manifest = project / c.PYPROJECT_FILENAME
        manifest.write_text(
            manifest.read_text(encoding=c.DEFAULT_ENCODING)
            + u.Tests.ruff_policy_toml(*first_party),
            encoding=c.DEFAULT_ENCODING,
        )
        target = project / c.Infra.DIR_TESTS / "test_demo.py"
        sources = cls._scenario_sources(fixture_tree, tmp_path)
        ordered = sources["tests-tier"]

        for source in (sources["tests-tier-shuffled"], ordered):
            tm.ok(u.Infra.normalize_source(project, target, source), eq=ordered)
            tm.ok(
                u.Infra.normalize_import_source(
                    project_root=project, file_path=target, source=source
                ),
                eq=ordered,
            )


__all__: list[str] = ["TestsFlextInfraRefactorImportNormalizationOrder"]
