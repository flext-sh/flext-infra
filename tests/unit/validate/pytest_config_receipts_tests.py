"""Observable config-receipt contract of the per-test Testmon recorder.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from tests import FlextInfraTestRunner, c, config, t, tm, u


class TestsFlextInfraPytestConfigReceipts:
    """The runner's collection plugin records without disturbing the project."""

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_recording_starts_after_project_conftest_configuration(
        cached_runner_project: Path,
    ) -> None:
        """A conftest that configures before the package import keeps that order.

        Recording binds at session start, after every ``pytest_configure``, so a
        consumer conftest may refuse a package imported before its own setup.
        """
        cache = config.Infra.codegen.make.testmon_cache
        tests_root = cached_runner_project / cache.target_directory
        (tests_root / "conftest.py").write_text(
            "import sys\n"
            "def pytest_configure(config):\n"
            "    assert 'runner_sample' not in sys.modules\n",
            encoding=c.DEFAULT_ENCODING,
        )
        runner = u.Tests.PytestRunner.runner_for(cached_runner_project)

        tm.that(
            tm.ok(runner.execute()),
            eq=FlextInfraTestRunner.nodes.ExitCode.OK,
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_lazily_published_config_root_writes_leaf_receipts(
        tmp_path: Path,
        pytester: t.Tests.Pytester,
    ) -> None:
        """The checkout of this package yields one receipt per typed config leaf.

        It publishes ``config`` as a lazy stand-in. Without receipts every test
        depends on every config file, so Testmon reselects the whole suite.
        """
        root = u.Tests.infra_source_checkout(tmp_path)
        receipts = root / "receipts"
        sample = root / "tests/test_receipt_sample.py"
        sample.parent.mkdir(exist_ok=True)
        sample.write_text(
            "def test_sample() -> None:\n    assert True\n",
            encoding=c.DEFAULT_ENCODING,
        )

        result = u.Tests.pytest_subprocess(
            pytester,
            "--noconftest",
            f"--rootdir={root}",
            "-c",
            str(root / c.PYPROJECT_FILENAME),
            f"{c.Infra.PYTEST_CONFIG_RECEIPTS_OPTION}={receipts}",
            str(sample),
        )

        tm.that(result.ret, eq=FlextInfraTestRunner.nodes.ExitCode.OK)
        written = tuple(receipts.glob(f"*{c.Infra.PYTEST_CONFIG_RECEIPT_SUFFIX}"))
        tm.that(bool(written), truth=True)
