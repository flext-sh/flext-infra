"""Native collection publishes manifests without composing the utilities facade.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from pathlib import Path

from flext_infra._utilities import FlextInfraUtilitiesPytestPlugin  # ruff: ignore[import-private-name]
from tests import FlextInfraPytestRunner, FlextInfraTestRunner, c, config, m, tm, u

pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraPytestCollectionManifest:
    """Exercise the installed collection plugin through a real nested pytest."""

    @staticmethod
    def _collect(
        project: Path,
        *options: str,
        markdown: str | None = None,
        reportlog: bool = True,
    ) -> str:
        """Collect with the real collection plugin as the only external plugin.

        Returns:
            The resulting ``str``.

        """
        tests = project / "tests"
        tests.mkdir(exist_ok=True)
        (project / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
        (tests / "test_sample.py").write_text(
            "def test_sample() -> None:\n    assert 17 == 17\n",
            encoding="utf-8",
        )
        if markdown is not None:
            (tests / "sample.md").write_text(markdown, encoding="utf-8")
        (project / "conftest.py").write_text(
            "import sys\nfrom pathlib import Path\n\n"
            "def pytest_sessionfinish(session):\n"
            "    Path(session.config.rootpath, 'utilities-loaded.txt').write_text(\n"
            "        str('flext_infra.utilities' in sys.modules))\n",
            encoding="utf-8",
        )
        tm.ok(
            u.Cli.run(
                [
                    sys.executable,
                    "-m",
                    "pytest",
                    "tests",
                    "--collect-only",
                    "-q",
                    *(("-p", "pytest_reportlog.plugin") if reportlog else ()),
                    "-p",
                    config.Infra.tooling.tools.pytest.enforcement_plugin,
                    "-p",
<<<<<<< HEAD
                    FlextInfraTestRunner.pytest_plugin_name(
                        FlextInfraUtilitiesPytestPlugin.pytest_addoption.__module__
                    ),
=======
                    c.Infra.PYTEST_COLLECTION_PLUGIN,
>>>>>>> origin/0.12.0-dev
                    *(
                        ("-p", "pytest_markdown_docs.plugin", "--markdown-docs")
                        if markdown is not None
                        else ()
                    ),
                    *options,
                ],
                m.Cli.RunRequest(
                    cwd=project,
                    env={"PYTEST_DISABLE_PLUGIN_AUTOLOAD": c.ParserBooleanToken.ONE},
                    remove_env_keys=("PYTEST_ADDOPTS",),
                ),
            ),
        )
        return (project / "utilities-loaded.txt").read_text(encoding="utf-8")

    @FlextInfraTestRunner.nodes.mark.parametrize("reportlog", [False, True])
    def test_unrequested_manifest_keeps_utilities_facade_unloaded(
        self,
        tmp_path: Path,
        *,
        reportlog: bool,
    ) -> None:
        """Unrequested manifests keep utilities and output files untouched."""
        tm.that(self._collect(tmp_path, reportlog=reportlog), eq="False")
        tm.that(list(tmp_path.glob("*.json")), eq=[])

    @FlextInfraTestRunner.nodes.mark.parametrize("reportlog", [False, True])
    def test_runner_requested_manifest_publishes_the_collected_items(
        self,
        tmp_path: Path,
        *,
        reportlog: bool,
    ) -> None:
        """Test runner requested manifest publishes the collected items."""
        target = tmp_path / "collection.json"

        loaded = self._collect(
            tmp_path,
            f"{c.Infra.PYTEST_COLLECTION_MANIFEST_OPTION}={target}",
            reportlog=reportlog,
        )

        tm.that(loaded, eq="False")
        manifest = m.Infra.PytestCollectionManifest.model_validate_json(
            target.read_text(encoding="utf-8"),
        )
        tm.that(manifest.node_ids, eq=("tests/test_sample.py::test_sample",))

    @staticmethod
    def test_markdown_manifest_preserves_independent_plugin_origins(
        tmp_path: Path,
    ) -> None:
        """Non-Python and notest fences never consume an eligible identity."""
        target = tmp_path / "collection.json"
        TestsFlextInfraPytestCollectionManifest._collect(
            tmp_path,
            f"{c.Infra.PYTEST_COLLECTION_MANIFEST_OPTION}={target}",
            markdown=(
                "```text\nnot Python\n```\n"
                "```python notest\nraise RuntimeError('not executed')\n```\n"
                "```python\nvalue = 1\n```\n"
                "```python continuation\nassert value == 1\n```\n"
            ),
        )
        manifest = m.Infra.PytestCollectionManifest.model_validate_json(
            target.read_text(encoding="utf-8"),
        )
        tm.that(len(manifest.markdown_eligible), eq=2)
        tm.that(
            tuple(item.origin for item in manifest.markdown_collected),
            eq=manifest.markdown_eligible,
        )
        tm.that(manifest.markdown_deselected, eq=())
        tm.that(
            all(
                item.node_id in manifest.node_ids
                for item in manifest.markdown_collected
            ),
            eq=True,
        )

    @staticmethod
    def _failing_markdown_runner(project: Path) -> FlextInfraPytestRunner:
        """Declare a markdown source whose first attempt raises TypeError.

        Returns:
            The runner selecting only that markdown source.

        """
        declaration = project / c.PYPROJECT_FILENAME
        declaration.write_text(
            declaration.read_text(encoding="utf-8") + 'addopts = ["--markdown-docs"]\n',
            encoding="utf-8",
        )
        source = project / u.Tests.PytestRunner.runner_for(project).target / "sample.md"
        source.write_text(
            "```python\nfrom pathlib import Path\n"
            "marker = Path('first-attempt.txt')\n"
            "if not marker.exists():\n"
            "    marker.write_text('executed', encoding='utf-8')\n"
            "    raise TypeError('original first-attempt failure')\n```\n",
            encoding="utf-8",
        )
        return u.Tests.PytestRunner.runner_for(
            project,
            target_selection=(str(source.relative_to(project)),),
        )

    @staticmethod
    def _markdown_receipt(
        project: Path,
        runner: FlextInfraPytestRunner,
    ) -> m.Infra.PytestMarkdownReconciliation:
        """Read the markdown reconciliation receipt of the runner's latest run.

        Returns:
            The published reconciliation receipt.

        """
        latest = (project / runner.reports / "latest.txt").read_text().strip()
        return m.Infra.PytestMarkdownReconciliation.model_validate_json(
            (
                project / runner.reports / latest / "markdown-reconciliation.json"
            ).read_text(),
        )

    @FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def failed_markdown_project(cached_runner_project: Path) -> Path:
        """Perform the failing first markdown run and return its project.

        Returns:
            The project whose markdown source already failed its first run.

        """
        TestsFlextInfraPytestCollectionManifest._failing_markdown_runner(
            cached_runner_project,
        ).execute().unwrap()
        return cached_runner_project

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_real_markdown_first_cause_survives_sdk_fallback(
        cached_runner_project: Path,
    ) -> None:
        """SDK fallback retries the markdown item but keeps the first TypeError."""
        runner = TestsFlextInfraPytestCollectionManifest._failing_markdown_runner(
            cached_runner_project,
        )
        tm.ok(runner.execute().unwrap() != 0)
        receipt = TestsFlextInfraPytestCollectionManifest._markdown_receipt(
            cached_runner_project,
            runner,
        )
        (attempt,) = receipt.diagnostics.markdown_attempts
        tm.that(attempt.attempts, eq=2)
        tm.that(attempt.first_exception_type, eq="TypeError")
        tm.that(
            attempt.first_exception_traceback,
            contains="original first-attempt failure",
        )
        tm.ok(bool(receipt.violations))

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_real_markdown_warm_run_has_no_leaked_monitoring(
        failed_markdown_project: Path,
    ) -> None:
        """A warm run after a failed first attempt passes in one clean attempt."""
        source = (
            failed_markdown_project
            / u.Tests.PytestRunner.runner_for(failed_markdown_project).target
            / "sample.md"
        )
        source.write_text("```python\nassert 1 == 1\n```\n", encoding="utf-8")
        warm = u.Tests.PytestRunner.runner_for(
            failed_markdown_project,
            target_selection=(str(source.relative_to(failed_markdown_project)),),
        )
        tm.that(warm.execute().unwrap(), eq=0)
        receipt = TestsFlextInfraPytestCollectionManifest._markdown_receipt(
            failed_markdown_project,
            warm,
        )
        tm.that(receipt.violations, eq=())
        tm.fail(receipt.cache_hit)
        (attempt,) = receipt.diagnostics.markdown_attempts
        tm.that(attempt.attempts, eq=1)
        tm.that(attempt.first_exception_type, eq=None)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_missing_collection_manifest_preserves_file_failure(
        cached_runner_project: Path,
    ) -> None:
        """Test missing collection manifest preserves file failure."""
        (cached_runner_project / "conftest.py").write_text(
            "from pathlib import Path\n\n"
            "def pytest_sessionfinish(session):\n"
            "    target = session.config.getoption(\n"
            f"        {c.Infra.PYTEST_COLLECTION_MANIFEST_OPTION!r})\n"
            "    if target:\n        Path(target).unlink()\n",
            encoding="utf-8",
        )
        runner = u.Tests.PytestRunner.runner_for(cached_runner_project)

        with FlextInfraTestRunner.nodes.raises(
            FileNotFoundError, match=r"testmon-selection\.json"
        ):
            runner.execute()
