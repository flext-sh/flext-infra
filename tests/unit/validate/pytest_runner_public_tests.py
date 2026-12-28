"""Observable public cached-pytest runtime contract.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import pstats
import sqlite3
from collections.abc import MutableSequence, Sequence
from pathlib import Path

from tests import FlextInfraTestRunner, c, config, e, m, t, tm, u


class TestsFlextInfraPytestRunner:
    """Exercise the real pytest, testmon, coverage, and report lifecycle."""

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("has_origin", [False, True])
    def test_original_suite_receipt_binds_public_process_and_accounting(
        cached_runner_project: Path,
        *,
        has_origin: bool,
    ) -> None:
        """A real suite produces its own public proof input without another run."""
        root = cached_runner_project
        for key, value in (
            ("user.name", "Original Suite Test"),
            ("user.email", "suite@example.test"),
            ("commit.gpgsign", c.ParserBooleanToken.FALSE),
        ):
            u.Tests.git_bootstrap(root, ("config", key, value))
        if has_origin:
            u.Tests.git_bootstrap(
                root,
                (
                    "remote",
                    "set-url",
                    c.Infra.GIT_ORIGIN,
                    "https://github.example/flext/suite.git",
                ),
            )
        else:
            u.Tests.git_bootstrap(root, ("remote", "remove", c.Infra.GIT_ORIGIN))
        tracked = root / "shared-tracked.txt"
        tracked.write_text("initial\n", encoding=c.DEFAULT_ENCODING)
        cache = config.Infra.codegen.make.testmon_cache
        tm.ok(
            u.Infra.git_add_paths(
                m.Infra.GitPathsRequest(
                    repo_root=root,
                    paths=(
                        c.PYPROJECT_FILENAME,
                        cache.target_directory.as_posix(),
                        tracked.name,
                    ),
                )
            )
        )
        tm.ok(
            u.Infra.git_commit(
                m.Infra.GitCommitRequest(
                    repo_root=root,
                    message="test: declare original suite candidate",
                )
            )
        )
        original_head = tm.ok(
            u.Infra.git_repository_head(m.Infra.GitRepoRequest(repo_root=root))
        ).oid
        unrelated = root / "unrelated.txt"
        unrelated.write_text("another lane\n", encoding=c.DEFAULT_ENCODING)
        tm.ok(
            u.Infra.git_add_paths(
                m.Infra.GitPathsRequest(repo_root=root, paths=(unrelated.name,))
            )
        )
        tm.ok(
            u.Infra.git_commit(
                m.Infra.GitCommitRequest(
                    repo_root=root, message="test: independent fixture revision"
                )
            )
        )
        advanced_head = tm.ok(
            u.Infra.git_repository_head(m.Infra.GitRepoRequest(repo_root=root))
        ).oid
        u.Tests.git_bootstrap(root, ("update-ref", "HEAD", original_head))
        tracked.write_text("pending\n", encoding=c.DEFAULT_ENCODING)
        (root / "shared-untracked.txt").write_text(
            "pending\n", encoding=c.DEFAULT_ENCODING
        )
        runner = u.Tests.PytestRunner.runner_for(root)
        (root / runner.target / "test_runtime.py").write_text(
            "import subprocess\nfrom pathlib import Path\n\n"
            "def test_shared_worktree() -> None:\n"
            f"    root = Path({str(root)!r})\n"
            f"    (root / {tracked.name!r}).write_text('during\\n', encoding='utf-8')\n"
            "    (root / 'shared-untracked.txt').write_text('during\\n', "
            "encoding='utf-8')\n"
            f"    subprocess.run(['git', '-C', str(root), 'update-ref', 'HEAD', "
            f"{advanced_head!r}], check=True)\n",
            encoding=c.DEFAULT_ENCODING,
        )
        tm.that(tm.ok(runner.execute()), eq=0)
        receipts = tuple(
            (root / runner.reports).rglob(c.Infra.GATE_ORIGINAL_RECEIPT_FILENAME),
        )
        tm.that(receipts, length=1)
        evidence = m.Infra.GateCommandEvidence.model_validate_json(
            receipts[0].read_bytes(),
        )
        identity = tm.ok(u.Infra.git_identity(m.Infra.GitRepoRequest(repo_root=root)))
        tm.that(evidence.scope, eq="workspace")
        tm.that(evidence.commit_sha, eq=original_head)
        tm.that(evidence.after_commit_sha, eq=advanced_head)
        tm.that(identity.head_oid, eq=advanced_head)
        tm.that(evidence.dirty, eq=False)
        tm.that(evidence.after_dirty, eq=False)
        tm.that(evidence.tree_sha != evidence.after_tree_sha, truth=True)
        tm.that(evidence.repository is not None, eq=has_origin)
        tm.that(tracked.read_text(encoding=c.DEFAULT_ENCODING), eq="during\n")
        tm.that(evidence.gate, eq=c.Infra.VERB_TEST)
        tm.that(evidence.intent.requested_gates, eq=())
        selection = tm.not_none(evidence.intent.test_selection)
        tm.that(selection.target, eq=runner.target)
        outcome = m.Cli.ProcessOutcome.model_validate_json(
            (receipts[0].parent / "suite-outcome.json").read_bytes(),
        )
        tm.that(evidence.process, eq=outcome)
        tm.that(receipts[0].read_text(encoding=c.DEFAULT_ENCODING), lacks=str(root))
        for report in evidence.reports:
            tm.that(
                report.digest,
                eq=f"sha256:{u.Cli.sha256_bytes((root / report.path).read_bytes())}",
            )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize("ci_context", [True, False])
    def test_marker_selection_is_shared_by_collection_execution_and_coverage(
        cached_runner_project: Path,
        *,
        ci_context: bool,
    ) -> None:
        """CI/pre-commit omit slow cases; local/pre-push keep them selectable."""
        runner = u.Tests.PytestRunner.runner_for(
            cached_runner_project, ci_context=ci_context
        )
        report = (
            cached_runner_project
            / config.Infra.codegen.make.testmon_cache.reports_directory
        )
        pytest_policy = config.Infra.tooling.tools.pytest

        def marker_expression(command: Sequence[str]) -> str:
            return command[command.index("-m", 3) + 1]

        def deselected(expression: str) -> frozenset[str]:
            tm.that(
                expression.startswith("not (") and expression.endswith(")"),
                eq=True,
            )
            return frozenset(expression.removeprefix("not (")[:-1].split(" or "))

        budgeted = {
            marker_expression(command)
            for command in (
                runner.build_selection_command(
                    report_log=report / "selection.jsonl",
                    manifest_path=report / "selection.json",
                ),
                runner.build_selection_command(
                    report_log=report / "inventory.jsonl",
                    manifest_path=report / "inventory.json",
                    complete=True,
                ),
                runner.build_command(report),
            )
        }
        tm.that(budgeted, length=1)
        budgeted_expression = next(iter(budgeted))
        coverage_expression = marker_expression(runner.build_coverage_command(report))
        # Coverage carries slow items and deselects external gates plus, in CI,
        # the CI-excluded markers; the budgeted phase also negates slow.
        coverage_expected = frozenset((
            *pytest_policy.external_gate_markers,
            *(pytest_policy.ci_excluded_markers if ci_context else ()),
        ))
        tm.that(deselected(coverage_expression), eq=coverage_expected)
        tm.that(
            deselected(budgeted_expression),
            eq=coverage_expected | {pytest_policy.slow_marker},
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("ci_context", [False, True])
    def test_child_imports_respect_the_installed_ci_boundary(
        cached_runner_project: Path,
        monkeypatch: t.Tests.MonkeyPatch,
        *,
        ci_context: bool,
    ) -> None:
        """CI children cannot import code from a caller's source path.

        A caller's bytecode disable never reaches the suite either: pytest
        caches rewritten modules only as bytecode, so an inherited disable
        would re-rewrite every imported module on every run.
        """
        inherited = cached_runner_project.parent / "inherited-source"
        inherited.mkdir()
        (inherited / "inherited_marker.py").write_text("VALUE = 42\n", encoding="utf-8")
        monkeypatch.setenv(c.Infra.ORCHESTRATOR_ENV_PYTHONPATH, str(inherited))
        monkeypatch.setenv("PYTHONDONTWRITEBYTECODE", "1")
        source = cached_runner_project / c.Infra.DEFAULT_SRC_DIR
        runner = u.Tests.PytestRunner.runner_for(
            cached_runner_project, ci_context=ci_context
        )
        (cached_runner_project / runner.target / "test_runtime.py").write_text(
            "import importlib.util\n"
            "import os\n"
            "import sys\n\n"
            "def test_import_boundary() -> None:\n"
            "    assert sys.dont_write_bytecode is False\n"
            "    paths = os.environ.get('PYTHONPATH', '').split(os.pathsep)\n"
            f"    assert ({str(source)!r} in paths) is {not ci_context!r}\n"
            "    available = importlib.util.find_spec('inherited_marker') is not None\n"
            f"    assert available is {not ci_context!r}\n",
            encoding="utf-8",
        )
        tm.that(tm.ok(runner.execute()), eq=0)

    @staticmethod
    def test_testmon_commands_name_the_toolchain_environment(
        cached_runner_project: Path,
    ) -> None:
        """Every testmon argv names one stable toolchain-fingerprinted env."""
        runner = u.Tests.PytestRunner.runner_for(cached_runner_project)
        report = (
            cached_runner_project
            / config.Infra.codegen.make.testmon_cache.reports_directory
        )
        suite_command = runner.build_command(report)
        names: MutableSequence[str] = []
        for command in (
            runner.build_selection_command(
                report_log=report / "selection.jsonl",
                manifest_path=report / "selection.json",
            ),
            runner.build_selection_command(
                report_log=report / "inventory.jsonl",
                manifest_path=report / "inventory.json",
                complete=True,
            ),
            suite_command,
        ):
            env_index = command.index("--testmon-env")
            names.append(command[env_index + 1])
        tm.that(len(set(names)) == 1, truth=True)
        (name,) = set(names)
        tm.fail(name.startswith("'") or name.endswith("'"))
        tm.that(
            name,
            eq=runner.testmon_environment(c.Infra.PytestExecutionMode.INCREMENTAL),
        )
        # Each marker scope owns its environment: the slow phase never shares
        # the budgeted phase's records.
        tm.that(
            u.Tests.PytestRunner.runner_for(
                cached_runner_project, slow_phase=True
            ).testmon_environment(
                c.Infra.PytestExecutionMode.INCREMENTAL,
            ),
            ne=name,
        )
        # The coverage verb owns no testmon plugin, so it never names one.
        tm.that(
            "--testmon-env" not in runner.build_coverage_command(report), truth=True
        )
        # Rebuilding any argv reuses the same cached fingerprint.
        tm.that(
            runner.build_command(report)[suite_command.index("--testmon-env") + 1],
            eq=names[-1],
        )
        # Config YAML never keys the environment: each test records its own
        # config dependencies in the same Testmon environment instead.
        package_root = cached_runner_project / c.Infra.DEFAULT_SRC_DIR / "runner_sample"
        (package_root / c.CONFIG_DIR_NAME).mkdir()
        packaged = package_root / c.CONFIG_DIR_NAME / "behavior.yaml"
        packaged.write_text("value: initial\n", encoding=c.DEFAULT_ENCODING)
        tm.that(
            u.Tests.PytestRunner.runner_for(cached_runner_project).testmon_environment(
                c.Infra.PytestExecutionMode.INCREMENTAL
            ),
            eq=name,
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("edited", "content", "consumers"),
        [
            (
                "src/runner_sample/config/sample.yaml",
                "Sample:\n  alpha:\n    value: 1\n  beta:\n    value: 3\n",
                ("test_beta", "test_child"),
            ),
            (
                "src/runner_sample/config/sample.yaml",
                "Sample:\n  alpha:\n    value: 5\n  beta:\n    value: 2\n",
                ("test_alpha", "test_child", "test_module_level"),
            ),
            (
                "src/runner_sample/config/sample.yaml",
                (
                    "# comment only\nSample:\n  alpha:\n    value: 1\n"
                    "  beta:\n    value: 2\n"
                ),
                ("test_child",),
            ),
            ("config/raw.yaml", "value: changed\n", ("test_child", "test_raw")),
        ],
        ids=["typed-leaf", "module-level-read", "comment-only", "opened-file"],
    )
    @FlextInfraTestRunner.nodes.mark.parametrize("form", ["instance", "class", "view"])
    def test_config_edit_selects_only_its_consumers(
        cached_runner_project: Path,
        edited: str,
        content: str,
        consumers: tuple[str, ...],
        *,
        form: str,
    ) -> None:
        """Every form of a config export retains exact per-leaf selection.

        The view validates a section when it is read, in a project that reloads
        its config after each test.
        """
        root = cached_runner_project
        package = root / c.Infra.DEFAULT_SRC_DIR / "runner_sample"
        (package / c.CONFIG_DIR_NAME).mkdir()
        (package / c.CONFIG_DIR_NAME / "sample.yaml").write_text(
            "Sample:\n  alpha:\n    value: 1\n  beta:\n    value: 2\n",
            encoding=c.DEFAULT_ENCODING,
        )
        (root / c.CONFIG_DIR_NAME).mkdir()
        (root / c.CONFIG_DIR_NAME / "raw.yaml").write_text(
            "value: initial\n", encoding=c.DEFAULT_ENCODING
        )
        # The native config owner loads packaged YAML for both public export forms;
        # each leaf is one ``Sample.<section>.value``.
        section = (
            "class Section(Mapping):\n"
            "    def __init__(self, data):\n        self.data = dict(data)\n\n"
            "    def __getattr__(self, name):\n"
            "        if name not in ('alpha', 'beta'):\n"
            "            raise AttributeError(name)\n"
            "        value = Leaf.model_validate(self.data[name])\n"
            "        object.__setattr__(self, name, value)\n"
            "        return value\n\n"
            "    def __getitem__(self, key):\n        return self.data[key]\n\n"
            "    def __iter__(self):\n        return iter(self.data)\n\n"
            "    def __len__(self):\n        return len(self.data)\n\n"
            "class Root(FlextConfig):\n"
            "    model_config = ConfigDict(arbitrary_types_allowed=True)\n"
            "    Sample: Annotated[Section, m.BeforeValidator(Section)]\n\n"
            if form == "view"
            else "class Section(m.BaseModel):\n    alpha: Leaf\n    beta: Leaf\n\n"
            "class Root(FlextConfig):\n    Sample: Section\n\n"
        )
        (package / "__init__.py").write_text(
            "from collections.abc import Mapping\nfrom typing import Annotated\n\n"
            "from flext_core import FlextConfig, m\nfrom pydantic import ConfigDict\n\n"
            "class Leaf(m.BaseModel):\n    value: int\n\n"
            f"{section}"
            f"config = {'Root' if form == 'class' else 'Root.fetch_global()'}\n\n"
            "def answer() -> int:\n    return 42\n",
            encoding=c.DEFAULT_ENCODING,
        )
        tests_root = root / config.Infra.codegen.make.testmon_cache.target_directory
        if form == "view":
            (tests_root / "conftest.py").write_text(
                "import pytest\nfrom runner_sample import config\n\n"
                "@pytest.fixture(autouse=True)\n"
                "def reload():\n    yield\n    type(config).reset_for_testing()\n",
                encoding=c.DEFAULT_ENCODING,
            )
        (tests_root / "test_runtime.py").write_text(
            "import subprocess\nimport sys\nfrom pathlib import Path\n"
            "from runner_sample import answer, config as config_root\n\n"
            "config = config_root.fetch_global()\n\n"
            "def test_alpha() -> None:\n"
            "    assert config.Sample.alpha.value > 0\n\n"
            "def test_beta() -> None:\n"
            "    assert config.Sample.beta.value > 0\n\n"
            "def test_raw() -> None:\n"
            "    raw = Path(__file__).parents[1] / 'config' / 'raw.yaml'\n"
            "    assert raw.read_text()\n\n"
            "def test_child() -> None:\n"
            "    subprocess.run([sys.executable, '-c', 'pass'], check=True)\n\n"
            "def test_free() -> None:\n"
            "    assert answer() == 42\n",
            encoding=c.DEFAULT_ENCODING,
        )
        (tests_root / "test_module_level.py").write_text(
            "from runner_sample import config as config_root\n\n"
            "config = config_root.fetch_global()\n"
            "LIMIT = config.Sample.alpha.value\n\n"
            "def test_module_level() -> None:\n"
            "    assert LIMIT > 0\n",
            encoding=c.DEFAULT_ENCODING,
        )
        runner = u.Tests.PytestRunner.runner_for(root)
        reports = root / runner.reports
        # A full run records the environment that the incremental run selects from.
        tm.that(tm.ok(runner.execute_full()), eq=0)
        tm.that(u.Tests.PytestRunner.summary(reports), has=["executed=6"])
        (root / edited).write_text(content, encoding=c.DEFAULT_ENCODING)
        changed = u.Tests.PytestRunner.runner_for(root)
        tm.that(changed.testmon_db, eq=runner.testmon_db)
        tm.that(tm.ok(changed.execute()), eq=0)
        latest = reports / (reports / "latest.txt").read_text().strip()
        selection = m.Infra.PytestCollectionManifest.model_validate_json(
            (latest / "testmon-selection.json").read_text(),
        )
        tm.that(
            tuple(sorted(node.rsplit("::", 1)[1] for node in selection.node_ids)),
            eq=consumers,
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("profile_collection", [False, True])
    def test_warm_cache_deselects_the_unchanged_suite(
        cached_runner_project: Path,
        *,
        profile_collection: bool,
    ) -> None:
        """A second run restores the project's cache and executes nothing."""
        runner = u.Tests.PytestRunner.runner_for(cached_runner_project)
        # A full run records the environment that the incremental run selects from.
        tm.that(tm.ok(runner.execute_full()), eq=0)
        reports_root = cached_runner_project / runner.reports
        second = u.Tests.PytestRunner.runner_for(
            cached_runner_project,
            profile_collection=profile_collection,
        )

        second_exit = tm.ok(second.execute())
        tm.that(second_exit, eq=0)
        second_summary = u.Tests.PytestRunner.summary(reports_root)
        tm.that(
            second_summary,
            has=["executed=0", "deselected=1", "cache_restored=True", "exit=0"],
        )
        warm_name = tm.ok(u.Cli.files_read_text(reports_root / "latest.txt")).strip()
        profile = reports_root / warm_name / "testmon-selection.pstats"
        tm.that(profile.is_file() == profile_collection, truth=True)
        if profile_collection:
            tm.that(
                pstats.Stats(str(profile)).get_stats_profile().func_profiles,
                truth=True,
            )
        tm.fail((reports_root / warm_name / "testmon-inventory.pstats").exists())
        for receipt in ("cache-before.json", "cache-after.json"):
            warm_state = m.Infra.TestmonCacheState.model_validate_json(
                tm.ok(u.Cli.files_read_text(reports_root / warm_name / receipt)),
            )
            tm.ok(warm_state.restored_accepted)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_seeded_cache_executes_only_an_added_test(
        cached_runner_project: Path,
    ) -> None:
        """A test added after the seed is the only one the next run executes."""
        runner = u.Tests.PytestRunner.runner_for(cached_runner_project)
        tm.that(tm.ok(runner.execute()), eq=0)
        reports_root = cached_runner_project / runner.reports
        (cached_runner_project / "tests" / "test_added.py").write_text(
            "def test_added_after_cache_seed():\n    assert True\n",
            encoding="utf-8",
        )
        added_exit = tm.ok(
            u.Tests.PytestRunner.runner_for(cached_runner_project).execute()
        )
        tm.that(added_exit, eq=0)
        tm.that(
            u.Tests.PytestRunner.summary(reports_root),
            has=["executed=1", "failed=0", "errors=0", "exit=0"],
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_failed_slow_item_stays_red_across_budgeted_runs(
        cached_runner_project: Path,
    ) -> None:
        """The fast tier never erases the slow tier's failure.

        ``make tests`` is the fast tier (operator order 2026-12-02): it excludes
        slow items and stays green, while the full tier runs them and is red.
        Both share one database; a changed dependency once let the fast run's
        sync delete the slow failure, after which the full run deselected its
        file as stable and passed without running it.
        """
        policy = config.Infra.tooling.tools.pytest
        cache = config.Infra.codegen.make.testmon_cache
        (cached_runner_project / cache.target_directory / "test_runtime.py").write_text(
            "import pytest\nfrom runner_sample import answer\n\n"
            "def test_budgeted() -> None:\n    assert answer()\n\n"
            f"@pytest.mark.{policy.slow_marker}\n"
            "def test_slow_red() -> None:\n    assert answer() < 0\n",
            encoding="utf-8",
        )
        source = cached_runner_project / "src" / "runner_sample" / "__init__.py"

        def fast() -> int:
            return tm.ok(
                u.Tests.PytestRunner.runner_for(cached_runner_project).execute()
            )

        def full() -> int:
            return tm.ok(
                u.Tests.PytestRunner.runner_for(cached_runner_project).execute_full()
            )

        # The full run carries the slow item and records its failure.
        tm.that(full(), ne=0)
        # A changed dependency re-selects through the fast tier: it excludes the
        # slow item (green) and must not delete the recorded slow failure.
        source.write_text("def answer() -> int:\n    return 41 + 1\n", encoding="utf-8")
        tm.that(fast(), eq=0)
        tm.that(full(), ne=0)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "omit_case", [False, True], ids=["order", "membership"]
    )
    def test_warm_workers_follow_the_central_selection_order(
        cached_runner_project: Path,
        *,
        omit_case: bool,
    ) -> None:
        """Real dispatch detects membership drift and restores ordering."""
        cache = config.Infra.codegen.make.testmon_cache
        sample = cached_runner_project / cache.target_directory / "test_runtime.py"
        sample.write_text(
            "from runner_sample import answer\n\n"
            "def test_first():\n    assert answer() == 42\n\n"
            "def test_second():\n    assert answer() > 0\n\n"
            "def test_third():\n    assert isinstance(answer(), int)\n",
            encoding="utf-8",
        )
        tm.that(
            tm.ok(u.Tests.PytestRunner.runner_for(cached_runner_project).execute()),
            eq=0,
        )
        worker_action = (
            "    items.pop()\n"
            if omit_case
            else "    items.sort(key=lambda item: item.nodeid,\n"
            "               reverse=get_xdist_worker_id(session) == 'gw0')\n"
        )
        (cached_runner_project / "conftest.py").write_text(
            "import pytest\nfrom xdist import get_xdist_worker_id\n\n"
            "@pytest.hookimpl(trylast=True)\n"
            "def pytest_collection_modifyitems(session, items):\n"
            f"{worker_action}",
            encoding="utf-8",
        )
        (cached_runner_project / "src" / "runner_sample" / "__init__.py").write_text(
            "def answer() -> int:\n    return sum((40, 2))\n",
            encoding="utf-8",
        )

        exit_code = tm.ok(
            u.Tests.PytestRunner.runner_for(cached_runner_project).execute()
        )
        reports_root = cached_runner_project / cache.reports_directory
        if omit_case:
            tm.that(exit_code != 0, truth=True)
            logs = [path.read_text() for path in reports_root.glob("*/pytest.log")]
            tm.that(
                any("Runner collection differs from selection" in log for log in logs),
                truth=True,
            )
            return
        tm.that(exit_code == 0, truth=True)
        tm.that(
            u.Tests.PytestRunner.summary(reports_root),
            has=["executed=3", "cache_restored=True", "errors=0", "exit=0"],
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_first_failure_stops_remaining_cases(
        cached_runner_project: Path,
    ) -> None:
        """The first failure stops dispatch; only in-flight cases still finish.

        With parallel workers the stop ends scheduling while each worker's
        in-flight item completes, so a run surfaces at most one failure per
        worker and never executes the rest of the selection.
        """
        u.Tests.PytestRunner.declare_worker_ceiling(cached_runner_project, 2)
        cache = config.Infra.codegen.make.testmon_cache
        (
            cached_runner_project / cache.target_directory / "test_failures.py"
        ).write_text(
            "def test_first_failure() -> None:\n"
            "    assert False, 'first failure evidence'\n\n"
            "def test_second_failure() -> None:\n"
            "    assert False, 'second failure evidence'\n",
            encoding="utf-8",
        )
        runner = u.Tests.PytestRunner.runner_for(cached_runner_project)
        workers = runner.parallel_worker_budget(config.Infra.tooling.tools.pytest)

        exit_code = tm.ok(runner.execute())

        tm.that(exit_code, ne=0)
        reports_root = cached_runner_project / cache.reports_directory
        (report_path,) = reports_root.glob("*/junit.xml")
        report = tm.ok(u.Cli.files_read_text(report_path))
        tm.that(
            report,
            has=[
                'errors="0"',
                'skipped="0"',
            ],
        )
        executed = int(report.split(' tests="', 1)[1].split('"', 1)[0])
        failed = int(report.split(' failures="', 1)[1].split('"', 1)[0])
        tm.that(failed, gte=1)
        tm.that(executed, lte=workers)
        outcome = m.Cli.ProcessOutcome.model_validate_json(
            tm.ok(u.Cli.files_read_text(report_path.parent / "suite-outcome.json")),
        )
        tm.that(
            (
                FlextInfraTestRunner.nodes.ExitCode.TESTS_FAILED.value,
                FlextInfraTestRunner.nodes.ExitCode.INTERRUPTED.value,
            ),
            has=outcome.raw_return_code,
        )
        tm.that(outcome.raw_return_code, eq=exit_code)
        tm.fail(outcome.timed_out)
        tm.that(outcome.forwarded_signal, none=True)
        tm.that(u.Tests.PytestRunner.summary(reports_root), has=f"failed={failed}")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "finding",
        ["skip", "warning", "mro-warning", "homonymous-warning"],
    )
    def test_runtime_findings_keep_complete_accounting(
        cached_runner_project: Path,
        finding: str,
    ) -> None:
        """Real zero-exit pytest runs still reject every skip and every warning."""
        cache = config.Infra.codegen.make.testmon_cache
        if finding == "skip":
            source = (
                "import pytest\n\n"
                "def test_finding():\n    pytest.skip('required runtime evidence')\n"
            )
        else:
            if finding == "mro-warning":
                category = "ConsumerNotice"
                declaration = (
                    "from flext_core import e\n\n"
                    f"class {category}(e.SmellViolationError):\n    pass\n"
                )
            else:
                category = (
                    e.SmellViolationError.__name__
                    if finding == "homonymous-warning"
                    else "DomainNotice"
                )
                declaration = f"class {category}(UserWarning):\n    pass\n"
            (
                cached_runner_project
                / c.Infra.DEFAULT_SRC_DIR
                / "runner_sample"
                / "notices.py"
            ).write_text(declaration, encoding="utf-8")
            source = f"from runner_sample.notices import {category}\n"
            source += (
                "import warnings\n\n"
                "def test_finding():\n"
                "    warnings.simplefilter('always')\n"
                "    for _ in range(2):\n"
                f"        warnings.warn('repeated runtime evidence', {category})\n"
            )
        (
            cached_runner_project / cache.target_directory / "test_findings.py"
        ).write_text(source, encoding="utf-8")

        exit_code = tm.ok(
            u.Tests.PytestRunner.runner_for(cached_runner_project).execute()
        )

        warnings_count = 0 if finding == "skip" else 2
        tm.that(exit_code, eq=1)
        reports_root = cached_runner_project / cache.reports_directory
        tm.that(
            u.Tests.PytestRunner.summary(reports_root),
            has=[
                "executed=2",
                f"warnings={warnings_count}",
                f"skipped={int(finding == 'skip')}",
                "exit=1",
            ],
        )
        (outcome_path,) = reports_root.glob("*/suite-outcome.json")
        outcome = m.Cli.ProcessOutcome.model_validate_json(outcome_path.read_text())
        tm.that(outcome.raw_return_code, eq=0)
        warning_evidence = (outcome_path.parent / "warnings.txt").read_text()
        tm.that(warning_evidence.count("repeated runtime evidence"), eq=warnings_count)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_setup_failure_is_accounted_without_a_call_phase(
        cached_runner_project: Path,
    ) -> None:
        """A failed fixture is one complete lifecycle: setup and teardown, no call."""
        runner = u.Tests.PytestRunner.runner_for(cached_runner_project)
        (cached_runner_project / runner.target / "test_setup.py").write_text(
            "import pytest\n\n@pytest.fixture\ndef broken():\n"
            "    raise RuntimeError('setup failure evidence')\n\n"
            "def test_setup(broken):\n    assert broken\n",
            encoding="utf-8",
        )

        tm.that(tm.ok(runner.execute()), ne=0)

        reports_root = cached_runner_project / runner.reports
        latest_name = tm.ok(u.Cli.files_read_text(reports_root / "latest.txt")).strip()
        tm.that(
            tm.ok(u.Cli.files_read_text(reports_root / latest_name / "errors.txt")),
            has="setup failure evidence",
        )
        tm.that(
            u.Tests.PytestRunner.summary(reports_root),
            has=["executed=2", "errors=1", "accounting_complete=True"],
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("ci_context", [False, True])
    def test_external_gate_markers_are_not_executed_offline(
        cached_runner_project: Path,
        *,
        ci_context: bool,
    ) -> None:
        """A harness gate is deselected, never a KeyError, and reported.

        gate-budget/engineering-core: ``make tests`` records external gates as
        not executed; the full verb owns their execution. Under the Make CI
        token every external gate is deselected; locally the harness gates are,
        so a suite whose inputs only its harness provides never runs under the
        plain verb. The marker sets are the SSOT ``external-gate-markers`` and
        ``harness-gate-markers``; every expectation derives from them.
        """
        pytest_policy = config.Infra.tooling.tools.pytest
        markers = (
            pytest_policy.external_gate_markers
            if ci_context
            else pytest_policy.harness_gate_markers
        )
        cache = config.Infra.codegen.make.testmon_cache
        (
            cached_runner_project / cache.target_directory / "test_external.py"
        ).write_text(
            "import os\n\nimport pytest\n\n\n"
            f"@pytest.mark.{pytest_policy.harness_gate_markers[0]}\n"
            "def test_needs_external_environment() -> None:\n"
            '    os.environ["RUNNER_SAMPLE_EXTERNAL_TOKEN"]\n',
            encoding="utf-8",
        )

        exit_code = tm.ok(
            u.Tests.PytestRunner.runner_for(
                cached_runner_project, ci_context=ci_context
            ).execute()
        )

        tm.that(exit_code, eq=0)
        reports_root = cached_runner_project / cache.reports_directory
        latest_name = tm.ok(u.Cli.files_read_text(reports_root / "latest.txt")).strip()
        tm.that(
            u.Tests.PytestRunner.summary(reports_root),
            has=[
                "executed=1",
                f"not_executed_external_gates={','.join(markers)}",
                "failed=0",
                "errors=0",
                "exit=0",
            ],
        )
        command = tm.ok(
            u.Cli.files_read_text(reports_root / latest_name / "command.txt"),
        )
        # The recorded deselection names every external marker; the phase may
        # deselect further markers of its own scope (the budgeted phase also
        # deselects slow items, which run in their own phase).
        deselection = command.split("-m ", maxsplit=2)[-1]
        tm.that(deselection, has=["not (", *markers])

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("ci_context", [False, True])
    def test_full_executes_the_applicable_population_once_and_records_testmon(
        cached_runner_project: Path,
        *,
        ci_context: bool,
    ) -> None:
        """A full execution records its scope and skips harness gates."""
        policy = config.Infra.tooling.tools.pytest
        markers = tuple(
            sorted({
                policy.slow_marker,
                *policy.external_gate_markers,
                *policy.ci_excluded_markers,
            }),
        )
        # Harness gates are not applicable outside their harness: FULL reports
        # them NOT EXECUTED and never runs them, exactly as the local
        # incremental scope does.
        not_executed = tuple(sorted(set(policy.harness_gate_markers)))
        executable = tuple(marker for marker in markers if marker not in not_executed)
        runner = u.Tests.PytestRunner.runner_for(
            cached_runner_project, ci_context=ci_context
        )
        database = tm.not_none(runner.testmon_db)
        source = "import pytest\nfrom runner_sample import answer\n\n"
        for index, marker in enumerate(markers):
            source += (
                f"@pytest.mark.{marker}\n"
                f"def test_marked_{index}():\n    assert answer() == 42\n\n"
            )
        (cached_runner_project / runner.target / "test_marked.py").write_text(
            source,
            encoding="utf-8",
        )
        tm.that(tm.ok(runner.execute_full()), eq=0)

        reports_root = cached_runner_project / runner.reports
        contexts = sorted(reports_root.glob("*/run-context.json"))
        parsed = [
            m.Infra.PytestRunContext.model_validate_json(path.read_text())
            for path in contexts
        ]
        tm.that(
            [context.execution_mode for context in parsed],
            eq=[c.Infra.PytestExecutionMode.FULL],
        )
        tm.that({context.testmon_db for context in parsed}, eq={database})
        tm.ok(database.is_file())
        tm.that(parsed[-1].execution_mode, eq=c.Infra.PytestExecutionMode.FULL)
        tm.that(parsed[-1].deadline_monotonic, none=True)
        report_dir = contexts[-1].parent
        accounting = m.Infra.TestmonRunAccounting.model_validate_json(
            (report_dir / "run-accounting.json").read_text(),
        )
        tm.that(accounting.executed_count, eq=1 + len(executable))
        tm.that(accounting.reported_count, eq=1 + len(executable))
        tm.that(accounting.inventory_count, eq=1 + len(executable))
        tm.that(accounting.deselected_count, eq=0)
        tm.that(
            accounting.executed_count + accounting.deselected_count,
            eq=accounting.inventory_count,
        )
        tm.that(
            (report_dir / "summary.txt").read_text().splitlines(),
            has=[
                "outcome=executed",
                "exit=0",
                f"not_executed_external_gates={','.join(not_executed)}",
                "not_executed_ci_markers=",
            ],
        )
        recorded = (report_dir / "command.txt").read_text()
        tm.that(
            recorded.split(),
            has=[
                "--testmon",
                "--testmon-noselect",
                runner.testmon_environment(c.Infra.PytestExecutionMode.FULL),
            ],
            lacks="--testmon-forceselect",
        )
        tm.that(recorded, lacks=c.Infra.PYTEST_SUITE_STOP_OPTION)
        tm.that(recorded, has=f"--timeout={policy.ordinary_timeout_seconds}")
        tm.that(recorded, has=[*not_executed])
        tm.that(
            recorded.split(),
            has=f"{c.Infra.FLEXT_SLOW_TIMEOUT_SECONDS}={policy.slow_timeout_seconds}",
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_file_runs_after_warm_cache_and_ignores_node_like_diagnostics(
        cached_runner_project: Path,
    ) -> None:
        """Complete file collection records into a cache warmed by selection."""
        (cached_runner_project / "conftest.py").write_text(
            "import sys\n\n"
            "def pytest_collection_finish(session):\n"
            "    print('diagnostic::not-a-node')\n"
            "    sys.stderr.write('stderr::not-a-node\\n')\n",
            encoding="utf-8",
        )
        declared = (
            Path(config.Infra.codegen.make.testmon_cache.target_directory)
            / "test_runtime.py"
        )
        baseline = u.Tests.PytestRunner.runner_for(
            cached_runner_project, target_selection=(str(declared),)
        )
        tm.that(tm.ok(baseline.execute()), eq=0)
        database = tm.not_none(baseline.testmon_db)
        tm.ok(database.is_file())
        reports_root = cached_runner_project / baseline.reports
        existing = set(reports_root.glob("*/run-context.json"))
        runner = u.Tests.PytestRunner.runner_for(
            cached_runner_project, target_selection=(str(declared),)
        )

        tm.that(tm.ok(runner.execute_file()), eq=0)

        contexts = sorted(set(reports_root.glob("*/run-context.json")) - existing)
        tm.that(len(contexts), eq=1)
        parsed = [
            m.Infra.PytestRunContext.model_validate_json(path.read_text())
            for path in contexts
        ]
        tm.that(
            [context.execution_mode for context in parsed],
            eq=[c.Infra.PytestExecutionMode.FULL],
        )
        tm.that({context.testmon_db for context in parsed}, eq={database})
        tm.ok(database.is_absolute())
        tm.that(
            database,
            eq=cached_runner_project
            / config.Infra.codegen.make.testmon_cache.database_filename,
        )
        tm.ok(database.is_file())
        for context in parsed:
            tm.that(context.target_selection, eq=(str(declared),))
            tm.that(context.deadline_monotonic, none=False)
        (file_report,) = (path.parent for path in contexts)
        tm.that(
            (file_report / "summary.txt").read_text(),
            has=["outcome=executed", "executed=1", "exit=0"],
        )
        accounting = m.Infra.TestmonRunAccounting.model_validate_json(
            (file_report / "run-accounting.json").read_text(),
        )
        tm.fail(accounting.cache_restored)
        for receipt in ("cache-before.json", "cache-after.json"):
            tm.fail((file_report / receipt).exists())
        manifest = m.Infra.PytestCollectionManifest.model_validate_json(
            (file_report / "testmon-inventory.json").read_text(),
        )
        tm.that(
            any("not-a-node" in node_id for node_id in manifest.node_ids),
            eq=False,
        )
        # The suite collects in xdist workers, whose stdout is the controller's
        # message channel: only what a worker writes to stderr reaches the log.
        tm.that(
            (file_report / "pytest.log").read_text(),
            has="stderr::not-a-node",
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_full_suite_keeps_item_limits_without_an_aggregate_deadline(
        cached_runner_project: Path,
    ) -> None:
        """Real pytest enforces item policy in an unbounded full invocation."""
        runner = u.Tests.PytestRunner.runner_for(cached_runner_project)
        policy = config.Infra.tooling.tools.pytest
        ordinary_limit = policy.ordinary_timeout_seconds
        slow_limit = policy.slow_timeout_seconds
        reports_root = cached_runner_project / runner.reports
        existing = set(reports_root.glob("*/run-context.json"))
        (cached_runner_project / runner.target / "test_bounded_policy.py").write_text(
            "import pytest\nfrom flext_infra import c\n\n"
            "def test_ordinary_budget(pytestconfig, request):\n"
            f"    assert pytestconfig.getoption('timeout') == {ordinary_limit}\n"
            "    assert request.node.get_closest_marker('timeout') is None\n\n"
            f"@pytest.mark.{policy.slow_marker}\n"
            "def test_bounded_policy(pytestconfig, request):\n"
            f"    assert pytestconfig.getoption('timeout') == {ordinary_limit}\n"
            "    budget = pytestconfig.getini(c.Infra.FLEXT_SLOW_TIMEOUT_SECONDS)\n"
            f"    assert budget == {str(slow_limit)!r}\n"
            "    marker = request.node.get_closest_marker('timeout')\n"
            f"    assert marker is not None and marker.args == ({slow_limit},)\n"
            "    stop_at = pytestconfig.getoption(c.Infra.PYTEST_SUITE_STOP_OPTION)\n"
            "    assert stop_at is None\n",
            encoding="utf-8",
        )

        tm.that(tm.ok(runner.execute_full()), eq=0)

        contexts = sorted(set(reports_root.glob("*/run-context.json")) - existing)
        parsed = [
            m.Infra.PytestRunContext.model_validate_json(p.read_text())
            for p in contexts
        ]
        tm.that(
            [context.execution_mode for context in parsed],
            eq=[c.Infra.PytestExecutionMode.FULL],
        )
        tm.that({context.deadline_monotonic for context in parsed}, eq={None})
        tm.that({context.testmon_db for context in parsed}, eq={runner.testmon_db})

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_warm_partial_selection_accounts_for_every_stable_test(
        cached_runner_project: Path,
    ) -> None:
        """A changed dependency executes its consumer and accounts for stable IDs."""
        runner = u.Tests.PytestRunner.runner_for(cached_runner_project)
        (cached_runner_project / runner.target / "test_stable.py").write_text(
            "def test_stable():\n    assert 17 == 17\n",
            encoding="utf-8",
        )
        tm.that(tm.ok(runner.execute()), eq=0)
        (
            cached_runner_project
            / c.Infra.DEFAULT_SRC_DIR
            / "runner_sample"
            / "__init__.py"
        ).write_text(
            "def answer() -> int:\n    return sum((40, 2))\n",
            encoding="utf-8",
        )

        tm.that(
            tm.ok(u.Tests.PytestRunner.runner_for(cached_runner_project).execute()),
            eq=0,
        )

        reports_root = cached_runner_project / runner.reports
        report_dir = reports_root / (reports_root / "latest.txt").read_text().strip()
        selection = m.Infra.PytestCollectionManifest.model_validate_json(
            (report_dir / "testmon-selection.json").read_text(),
        )
        tm.fail((report_dir / "testmon-inventory.json").exists())
        inventory = selection.inventory_node_ids
        tm.that(len(selection.node_ids), eq=1)
        tm.that(len(inventory), eq=2)
        tm.ok(set(selection.node_ids) < set(inventory))
        accounting = m.Infra.TestmonRunAccounting.model_validate_json(
            (report_dir / "run-accounting.json").read_text(),
        )
        tm.that(accounting.inventory_count, eq=len(inventory))
        tm.that(accounting.executed_count, eq=len(selection.node_ids))
        tm.that(accounting.reported_count, eq=len(selection.node_ids))
        tm.that(
            accounting.deselected_count,
            eq=len(inventory) - len(selection.node_ids),
        )
        tm.that(
            u.Tests.PytestRunner.summary(reports_root),
            has=["outcome=executed", "executed=1", "deselected=1", "inventory=2"],
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_file_propagates_the_failed_process_status(
        cached_runner_project: Path,
    ) -> None:
        """The single file invocation preserves its failed process status."""
        declared = (
            Path(config.Infra.codegen.make.testmon_cache.target_directory)
            / "test_failure.py"
        )
        (cached_runner_project / declared).write_text(
            "def test_failure():\n    assert False, 'file failure must escape'\n",
            encoding="utf-8",
        )
        runner = u.Tests.PytestRunner.runner_for(
            cached_runner_project, target_selection=(str(declared),)
        )

        exit_code = tm.ok(runner.execute())

        # Items run in randomized order: a failure that leaves items behind
        # stops xdist through max-failures (INTERRUPTED); a last-item failure
        # completes the suite (TESTS_FAILED). Both are the incremental red.
        tm.that(
            (
                FlextInfraTestRunner.nodes.ExitCode.TESTS_FAILED.value,
                FlextInfraTestRunner.nodes.ExitCode.INTERRUPTED.value,
            ),
            has=exit_code,
        )
        (context_path,) = (cached_runner_project / runner.reports).glob(
            "*/run-context.json",
        )
        context = m.Infra.PytestRunContext.model_validate_json(context_path.read_text())
        tm.that(
            context.execution_mode,
            eq=c.Infra.PytestExecutionMode.GLOBAL_INCREMENTAL,
        )
        outcome = m.Cli.ProcessOutcome.model_validate_json(
            (context_path.parent / "suite-outcome.json").read_text(),
        )
        tm.that(outcome.raw_return_code, eq=exit_code)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_file_preserves_corrupt_database_failure_before_execution(
        cached_runner_project: Path,
    ) -> None:
        """A corrupt testmon database stops the file operation before pytest."""
        declared = (
            Path(config.Infra.codegen.make.testmon_cache.target_directory)
            / "test_runtime.py"
        )
        runner = u.Tests.PytestRunner.runner_for(
            cached_runner_project, target_selection=(str(declared),)
        )
        tm.not_none(runner.testmon_db).write_bytes(b"not a SQLite database")

        with FlextInfraTestRunner.nodes.raises(sqlite3.DatabaseError):
            runner.execute()

        tm.that(
            list((cached_runner_project / runner.reports).glob("*/command.txt")),
            eq=[],
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_warm_incremental_rejects_an_empty_complete_inventory(
        cached_runner_project: Path,
    ) -> None:
        """A whole-suite collection that keeps no test at all stays red."""
        baseline = u.Tests.PytestRunner.runner_for(cached_runner_project)
        tm.that(tm.ok(baseline.execute()), eq=0)
        (cached_runner_project / "conftest.py").write_text(
            "from pathlib import Path\n\n"
            "def pytest_collection_modifyitems(config, items):\n"
            "    if config.getoption('collectonly'):\n"
            "        target = Path(config.getoption(\n"
            f"            {c.Infra.PYTEST_COLLECTION_MANIFEST_OPTION!r}))\n"
            "        if target.name == 'testmon-selection.json':\n"
            "            items.clear()\n",
            encoding="utf-8",
        )
        runner = u.Tests.PytestRunner.runner_for(cached_runner_project)

        with FlextInfraTestRunner.nodes.raises(
            RuntimeError, match="complete pytest inventory must contain at least one"
        ):
            runner.execute()

        contexts = sorted(
            (cached_runner_project / runner.reports).glob("*/run-context.json"),
        )
        tm.that(len(contexts), eq=2)
        tm.fail((contexts[-1].parent / "suite-outcome.json").exists())
        tm.fail((contexts[-1].parent / "testmon-inventory.json").exists())
