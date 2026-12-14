"""Rule-test snapshots change only through their explicit refresh, never in mod.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from typing_extensions import TypeForm

import flext_infra
from flext_infra import FlextInfraCli
from flext_infra.codemod import (
    FlextInfraCodemodSnapshotReconciler,
    FlextInfraModGateEngine,
)
from tests import c, m, t, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraModRuleFixtureSnapshots:
    """Verification rejects snapshot drift; the refresh records it for review."""

    def _elected_rule(self, tmp_path: Path, name: str) -> tuple[str, frozenset[str]]:
        """Read the catalog rule a fixture file declares and its elected identities.

        A partitioned catalog rule records the concrete partitions the
        project's generated provider renders. Each partition is selected by
        its own concrete identity; the catalog id is not a selector alias.

        Args:
            tmp_path: Provisioned workspace root consuming the provider.
            name: Rule fixture file name inside the source catalog.

        Returns:
            The catalog rule id and the plan identities that report it.

        """
        owner = Path(__file__).resolve().parents[3]
        catalog = self._source_catalog(owner)
        source = catalog / "rules" / name
        declared = next(
            item
            for item in tm.ok(
                u.Infra.codemod_catalog_rules(
                    "fixture-owner", catalog / c.Infra.CODEMOD_CONFIG_FILENAME
                )
            )
            if item.resource.resolve() == source.resolve()
        )
        with u.Infra.codemod_workspace_snapshot(tmp_path) as snapshot:
            plan = tm.ok(u.Infra.codemod_rule_plan(snapshot))
        elected = frozenset(
            item.id
            for item in plan.rules
            if declared.id in {item.id, item.partition_of}
        )
        tm.that(elected, empty=False)
        return declared.id, elected

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_protocol_candidates_require_native_semantic_admission(
        self, tmp_path: Path
    ) -> None:
        """Raw superclass candidates retain only actual protocol declarations."""
        u.Tests.WorktreeFixture.write_python_project(tmp_path, "protocol-fixture")
        _ = self._owner(tmp_path)
        rule_id, elected = self._elected_rule(
            tmp_path,
            "ban-manual-protocol-outside-protocols.yml",
        )
        u.Tests.provision_checkout(tmp_path)
        namespace = u.Infra.project_package_name(tmp_path)
        package = tmp_path / c.Infra.DEFAULT_SRC_DIR / namespace
        for path, text in (
            (
                package / "protocols.py",
                (
                    "from typing import Protocol\nclass Protocols:\n"
                    "    class Input(Protocol):\n        @property\n"
                    "        def value(self) -> str: ...\n"
                    "p = Protocols\n__all__ = ['p']\n"
                ),
            ),
            (
                package / c.Infra.INIT_PY,
                "from .protocols import p\n__all__ = ['p']\n",
            ),
        ):
            tm.ok(u.Cli.atomic_write_text_file(path, text))
        sample = package / "consumer.py"
        imports = (
            f"from typing import Protocol as Contract\nfrom {namespace} import p\n"
        )
        negative = (
            "class Base:\n    pass\nclass Service(Base):\n    pass\n"
            "class Implementation(p.Input):\n    pass\n"
            "class Protocol(Base):\n    pass\nclass Pretender(Protocol):\n    pass\n"
            "class Metadata(Base):\n    class Field(Base):\n        label: str\n"
            "    @property\n    def protocol(self) -> str:\n        return 'Protocol'\n"
            "def build():\n    class Local(Contract):\n        pass\n"
        )
        for declarations, expected in (
            (negative, list[str]()),
            (
                negative
                + "class Reader(Contract):\n    def read(self) -> str: ...\n"
                + "class Root:\n    class Input(Contract):\n        @property\n"
                + "        def value(self) -> str: ...\n"
                + "class PublicInput(p.Input, Contract):\n    pass\n",
                ["Reader", "Input", "PublicInput"],
            ),
            (
                negative
                + "class First:\n    class Input(Contract):\n        value: str\n"
                + "class Second:\n    class Input(Base):\n        value: str\n",
                ["Input"],
            ),
        ):
            source = imports + declarations
            tm.ok(u.Cli.atomic_write_text_file(sample, source))
            tm.fail(
                FlextInfraModGateEngine.scan(tmp_path, fix=False, selection=(rule_id,)),
                has="unknown codemod rule IDs",
            )
            report = tm.ok(
                FlextInfraModGateEngine.scan(
                    tmp_path, fix=False, selection=tuple(elected)
                )
            )
            names: list[str] = []
            with u.Infra.mod_native_readers(report.native_artifacts) as readers:
                for finding in report.entries:
                    tm.that(elected, has=finding.rule_id)
                    tm.that(finding.file, eq=sample.relative_to(tmp_path))
                    mapping = u.type_adapter(TypeForm(t.JsonMapping))
                    native = u.Infra.mod_native_payload(finding, readers)
                    captures = mapping.validate_python(native["metaVariables"])
                    single = mapping.validate_python(captures["single"])
                    # The rule captures the declared class as $NAME.
                    names.append(
                        u.type_adapter(str).validate_python(
                            mapping.validate_python(single["NAME"])["text"]
                        )
                    )
            tm.that(sorted(names), eq=sorted(expected))
            tm.that(sample.read_text(encoding=c.DEFAULT_ENCODING), eq=source)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("scenario", "expected"),
        [("red", ["FixtureModels"]), ("green", [])],
    )
    def test_model_facade_root_requires_native_model_ancestry(
        self,
        tmp_path: Path,
        fixture_tree: Callable[[str], Path],
        scenario: str,
        expected: list[str],
    ) -> None:
        """A family root inheriting a model is red; a nested model member is green."""
        scenarios = fixture_tree("model-facade-root")
        root = tmp_path / "project"
        u.Tests.WorktreeFixture.write_python_project(root, "model-root-fixture")
        _ = self._owner(root)
        rule_id, elected = self._elected_rule(root, "ban-model-facade-family-root.yml")
        u.Tests.provision_checkout(root)
        sample = (
            root
            / c.Infra.DEFAULT_SRC_DIR
            / u.Infra.project_package_name(root)
            / "models.py"
        )
        source = (scenarios / scenario / sample.name).read_text(
            encoding=c.DEFAULT_ENCODING
        )
        tm.ok(u.Cli.atomic_write_text_file(sample, source))
        tm.fail(
            FlextInfraModGateEngine.scan(root, fix=False, selection=(rule_id,)),
            has="unknown codemod rule IDs",
        )
        report = tm.ok(
            FlextInfraModGateEngine.scan(root, fix=False, selection=tuple(elected))
        )
        names: list[str] = []
        with u.Infra.mod_native_readers(report.native_artifacts) as readers:
            for finding in report.entries:
                tm.that(elected, has=finding.rule_id)
                tm.that(finding.file, eq=sample.relative_to(root))
                mapping = u.type_adapter(TypeForm(t.JsonMapping))
                native = u.Infra.mod_native_payload(finding, readers)
                captures = mapping.validate_python(native["metaVariables"])
                single = mapping.validate_python(captures["single"])
                # The rule captures the facade family class as $NAME.
                capture = mapping.validate_python(single["NAME"])
                names.append(u.type_adapter(str).validate_python(capture["text"]))
        tm.that(names, eq=expected)
        tm.that(sample.read_text(encoding=c.DEFAULT_ENCODING), eq=source)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "relative_catalog", ["policy", "nested/native/policy"]
    )
    def test_native_snapshots_follow_declared_catalog_root(
        self,
        tmp_path: Path,
        relative_catalog: str,
    ) -> None:
        """Resolve and refresh a catalog without assuming its checkout location."""
        catalog = tmp_path / relative_catalog
        rule = self._owner(tmp_path, catalog_root=catalog)
        resolved = FlextInfraCodemodSnapshotReconciler.config_root(rule)
        tm.that(resolved, eq=catalog.resolve())
        directories = FlextInfraCodemodSnapshotReconciler.fixture_directories(resolved)
        tm.that(len(directories.test_dirs), eq=1)
        snapshot = (
            directories.test_dirs[0]
            / c.Infra.CODEMOD_SNAPSHOT_DIRNAME
            / f"demo{c.Infra.CODEMOD_SNAPSHOT_SUFFIX}"
        )
        changes = tm.ok(
            FlextInfraModGateEngine.refresh_rule_snapshots(
                tmp_path,
                (rule,),
                apply=True,
            ),
        )
        tm.that(changes, eq=(f"created {snapshot}",))
        tm.ok(FlextInfraModGateEngine.validate_rule_fixtures(tmp_path, (rule,)))
        snapshots = self._snapshots(snapshot)
        for source, projection in snapshots.items():
            fixed = tm.instance(projection["fixed"], str)
            _ = ast.parse(source)
            _ = ast.parse(fixed)
        tm.fail((tmp_path / c.Infra.CODEMOD_ROPE_CONTRACTS_RELPATH).exists())

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "rule_id",
        [
            "rewire-test-assert-truth",
            "rewire-test-assert-truth-branch",
            "rewire-test-assert-falsity",
            "rewire-test-assert-not-none-message",
            "rewire-test-assert-instance-message",
        ],
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("value", [1, None])
    def test_assert_snapshot_preserves_native_guard_execution(
        self, rule_id: str, value: int | None
    ) -> None:
        """Run native snapshots without rebinding globals or repeating truth."""
        owner = Path(__file__).resolve().parents[3]
        snapshot_path = (
            self._source_catalog(owner)
            / "tests"
            / c.Infra.CODEMOD_SNAPSHOT_DIRNAME
            / f"{rule_id}{c.Infra.CODEMOD_SNAPSHOT_SUFFIX}"
        )
        source, snapshot = next(
            (source, snapshot)
            for source, snapshot in self._snapshots(snapshot_path).items()
            if "def check():" in source
        )
        rewritten = u.type_adapter(str).validate_python(snapshot["fixed"], strict=True)
        source = source.replace("value = 1", f"value = {value!r}")
        rewritten = rewritten.replace("value = 1", f"value = {value!r}")
        prefix = (
            "events = []\n"
            "class Verdict:\n"
            "    def __bool__(self):\n"
            "        events.append('truth')\n        return True\n"
            "def verdict():\n    return Verdict()\n"
            "def unexpected():\n    events.append('unexpected')\n    return False\n"
            "def explain():\n    events.append('message')\n    return events\n"
        )
        suffix = (
            "\ntry:\n    check()\n"
            "except AssertionError as error:\n"
            "    print(('assertion', events, bool(error.args), "
            "bool(error.args) and error.args[0] is events))\n"
            "else:\n    print(('ok', events))\n"
        )
        original = tm.ok(
            u.Cli.run(
                (sys.executable, "-c", prefix + source + suffix),
                m.Cli.RunRequest(check=False),
            )
        )
        converted = tm.ok(
            u.Cli.run(
                (sys.executable, "-c", prefix + rewritten + suffix),
                m.Cli.RunRequest(check=False),
            )
        )
        tm.that(converted.stdout, eq=original.stdout)
        tm.that(converted.stderr, eq=original.stderr)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_contract_review_fixtures_preserve_assertions_and_syntax(
        self,
        tmp_path: Path,
    ) -> None:
        """Keep every reported contract defect intact through native apply."""
        u.Tests.WorktreeFixture.write_python_project(tmp_path, "rule-fixture")
        demo = self._owner(tmp_path)
        owner = Path(__file__).resolve().parents[3]
        rule_id = "remove-test-own-literal-tautology"
        catalog = self._catalog(tmp_path)
        for relative in (
            Path("rules") / f"{rule_id}.yml",
            Path("tests") / f"{rule_id}-test.yml",
        ):
            tm.ok(
                u.Cli.atomic_write_text_file(
                    catalog / relative,
                    (self._source_catalog(owner) / relative).read_text(
                        encoding=c.DEFAULT_ENCODING,
                    ),
                ),
            )
        rule = catalog / "rules" / f"{rule_id}.yml"
        tm.ok(
            FlextInfraModGateEngine.refresh_rule_snapshots(
                tmp_path,
                (demo, rule),
                apply=True,
            ),
        )
        tm.ok(FlextInfraModGateEngine.validate_rule_fixtures(tmp_path, (demo, rule)))
        u.Tests.provision_checkout(tmp_path)
        snapshots = self._snapshots(self._snapshot(tmp_path, rule_id))
        tests = tmp_path / "tests"
        tm.ok(u.Cli.ensure_dir(tests))
        sample = tests / "test_consumer.py"
        for source, snapshot in snapshots.items():
            tm.fail("fixed" in snapshot)
            _ = ast.parse(source)
            tm.ok(u.Cli.atomic_write_text_file(sample, source))
            report = tm.ok(
                FlextInfraModGateEngine.scan(
                    tmp_path,
                    fix=True,
                    selection=(rule_id,),
                ),
            )
            tm.that(report.actionable, eq=0)
            tm.that(report.detection_only, gt=0)
            for entry in report.entries:
                tm.that(entry.rule_id, eq=rule_id)
                tm.that(entry.replacement, eq=None)
            published = sample.read_text(encoding=c.DEFAULT_ENCODING)
            tm.that(published, eq=source)
            _ = ast.parse(published)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_tautology_detection_preserves_runtime_and_unrelated_fixes(
        self, installed_dependency_path: Path
    ) -> None:
        """Native apply leaves effectful assertions intact and fixes other owners."""
        tmp_path, demo = self._provider(installed_dependency_path)
        u.Tests.provision_checkout(tmp_path)
        rule_id = "remove-test-own-literal-tautology"
        rule = self._catalog(tmp_path) / "rules" / f"{rule_id}.yml"
        tm.ok(
            u.Cli.atomic_write_text_file(
                rule,
                (
                    self._source_catalog(Path(__file__).resolve().parents[3])
                    / "rules"
                    / rule.name
                ).read_text(encoding=c.DEFAULT_ENCODING),
            )
        )
        tests = tmp_path / "tests"
        tm.ok(u.Cli.ensure_dir(tests))
        sample = tests / "test_consumer.py"
        assertion = "assert (result.success or result.failure) and check(), explain()"
        source = (
            "events = []\n"
            "class Probe:\n"
            "    @property\n"
            "    def success(self):\n"
            "        events.append('success')\n        return False\n"
            "    @property\n"
            "    def failure(self):\n"
            "        events.append('failure')\n        return True\n"
            "def check():\n    events.append('check')\n    return False\n"
            "def explain():\n    events.append('message')\n    return 'contract'\n"
            "def foo(value):\n    return value\n"
            "def bar(value):\n    return value\n"
            "result = Probe()\nvalue = foo(1)\ntry:\n"
            f"    {assertion}\n"
            "except AssertionError as error:\n"
            "    assert error.args == ('contract',)\n"
            "else:\n    raise RuntimeError('meaningful check was erased')\n"
            "assert events == ['success', 'failure', 'check', 'message']\n"
            "assert value == 1\n"
        )
        tm.ok(u.Cli.atomic_write_text_file(sample, source))
        selected = ("demo", rule_id)
        with u.Infra.codemod_workspace_snapshot(tmp_path) as snapshot:
            elected = tm.ok(u.Infra.codemod_rule_plan(snapshot, rule_ids=selected))
        tm.that(
            next(rule.resource for rule in elected.rules if rule.id == "demo"),
            eq=demo,
        )
        with u.Infra.codemod_workspace_snapshot(tmp_path) as snapshot:
            tm.fail(
                u.Infra.codemod_rule_plan(
                    snapshot, rule_ids=("undeclared-fixture-rule",)
                ),
                has="unknown codemod rule IDs",
            )
        before = tm.ok(
            FlextInfraModGateEngine.scan(tmp_path, fix=False, selection=selected)
        )
        tm.that(before.actionable, eq=1)
        tm.that(before.detection_only, eq=1)
        for _ in range(2):
            tm.ok(FlextInfraModGateEngine.scan(tmp_path, fix=True, selection=selected))
            published = sample.read_text(encoding=c.DEFAULT_ENCODING)
            tm.that(published, eq=source.replace("value = foo(1)", "value = bar(1)"))
            tm.that(published, has=assertion)
            _ = ast.parse(published)
            outcome = tm.ok(
                u.Cli.run((sys.executable, str(sample)), m.Cli.RunRequest(check=False))
            )
            tm.that(outcome.exit_code, eq=0, msg=outcome.stderr)
            after = tm.ok(
                FlextInfraModGateEngine.scan(tmp_path, fix=False, selection=selected)
            )
            tm.that(after.actionable, eq=0)
            tm.that(after.detection_only, eq=before.detection_only)
            tm.that(after.entries[0].replacement, eq=None)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("operator", ["==", "!="])
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize("verdict", [True, False])
    def test_native_assertions_preserve_comparison_evaluation(
        self,
        tmp_path: Path,
        operator: str,
        *,
        verdict: bool,
    ) -> None:
        """Native apply preserves the operator, one truth check, and lazy messages."""
        u.Tests.WorktreeFixture.write_python_project(tmp_path, "assertion-fixture")
        self._owner(tmp_path)
        u.Tests.provision_checkout(tmp_path)
        setup = (
            "from flext_tests import tm\n"
            f"verdict = {verdict!r}\nevents = []\npayload = ('failure',)\n"
            "class Truth:\n"
            "    def __bool__(self):\n"
            "        events.append('truth')\n        return verdict\n"
            "class Probe:\n"
            "    def __eq__(self, other):\n"
            "        events.append('==')\n        return Truth()\n"
            "    def __ne__(self, other):\n"
            "        events.append('!=')\n        return Truth()\n"
            "def left():\n    events.append('left')\n    return Probe()\n"
            "def right():\n    events.append('right')\n    return Probe()\n"
            "def explain():\n    events.append('message')\n    return payload\n"
        )
        original = setup + f"assert left() {operator} right(), explain()\n"
        sample = tmp_path / c.Infra.DIR_TESTS / "test_consumer.py"
        tm.ok(u.Cli.ensure_dir(sample.parent))
        tm.ok(u.Cli.atomic_write_text_file(sample, original))
        tm.ok(
            FlextInfraModGateEngine.scan(
                tmp_path,
                fix=True,
                source_files=(sample,),
            ),
        )
        fixed = sample.read_text(encoding=c.DEFAULT_ENCODING)
        tm.that(fixed, lacks="assert ")
        expected_events = ["left", "right", operator, "truth"] + (
            [] if verdict else ["message"]
        )
        for candidate in (original, fixed):
            source = (
                "try:\n"
                + "".join(f"    {line}\n" for line in candidate.splitlines())
                + "except AssertionError as error:\n"
                "    tm.that(verdict, truth=False)\n"
                "    tm.that(error.args, eq=(payload,))\n"
                "else:\n    tm.that(verdict, truth=True)\n"
                f"tm.that(events, eq={expected_events!r})\n"
            )
            outcome = tm.ok(
                u.Cli.run((sys.executable, "-c", source), m.Cli.RunRequest(check=False))
            )
            tm.that(outcome.exit_code, eq=0, msg=outcome.stderr)
            tm.that(outcome.stderr, eq="")

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "collection", ["dict", c.Action.LIST]
    )
    def test_typing_collection_fixes_preserve_runtime_values(
        self,
        tmp_path: Path,
        collection: str,
    ) -> None:
        """Validate real fixes and execute concrete collection/Pydantic contracts."""
        owner = Path(__file__).resolve().parents[3]
        demo = self._owner(tmp_path)
        catalog = self._catalog(tmp_path)
        source_catalog = self._source_catalog(owner)
        tm.ok(u.Cli.ensure_dir(catalog / "utils"))
        tm.ok(
            u.Cli.atomic_write_text_file(
                tmp_path / c.Infra.CODEMOD_CONFIG_RELPATH,
                "ruleDirs: [rules]\nutilDirs: [utils]\n"
                "testConfigs:\n  - testDir: tests\n",
            ),
        )
        for name in (
            "semantic-type-context",
            "typing-annotated-form",
            "typing-literal-form",
            "typing-module-binding",
            "t-locally-bound",
            f"typing-{collection}-generic",
            f"{collection}-imported-from-typing",
        ):
            relative = Path("utils") / f"{name}.yml"
            tm.ok(
                u.Cli.atomic_write_text_file(
                    catalog / relative,
                    (source_catalog / relative).read_text(encoding="utf-8"),
                ),
            )
        rule_id = (
            "typing-dict-to-mapping-kv"
            if collection == "dict"
            else "typing-list-to-sequence-of"
        )
        rule = catalog / "rules" / f"{rule_id}.yml"
        tm.ok(
            u.Cli.atomic_write_text_file(
                rule,
                (source_catalog / "rules" / rule.name).read_text(encoding="utf-8"),
            ),
        )
        for selected_id in (rule_id, f"typing-{collection}-missing-t-import"):
            relative = Path("tests") / f"{selected_id}-test.yml"
            tm.ok(
                u.Cli.atomic_write_text_file(
                    catalog / relative,
                    (source_catalog / relative).read_text(encoding="utf-8"),
                ),
            )
        rules = (demo, rule)
        tm.ok(
            FlextInfraModGateEngine.refresh_rule_snapshots(
                tmp_path,
                rules,
                apply=True,
            ),
        )
        tm.ok(FlextInfraModGateEngine.validate_rule_fixtures(tmp_path, rules))
        snapshots = self._snapshots(self._snapshot(tmp_path, rule_id))
        runtime_consumers = 0
        for snapshot in snapshots.values():
            fixed = tm.instance(snapshot["fixed"], str)
            _ = ast.parse(fixed)
            if "class Payload(m.ArbitraryTypesModel):" in fixed:
                outcome = tm.ok(
                    u.Cli.run(
                        (sys.executable, "-c", fixed), m.Cli.RunRequest(check=False)
                    )
                )
                tm.that(outcome.exit_code, eq=0, msg=outcome.stderr)
                tm.that(outcome.stderr, eq="")
                runtime_consumers += 1
        tm.that(runtime_consumers, eq=1)

    @staticmethod
    def _snapshots(path: Path) -> Mapping[str, t.JsonMapping]:
        """Validate one native snapshot document at its input boundary.

        Returns:
            Native source cases with their complete snapshot metadata.

        """
        return m.Tests.AstGrepFixtureSnapshots.model_validate(
            tm.ok(u.Cli.yaml_safe_load(path)),
        ).snapshots

    @staticmethod
    def _source_catalog(root: Path) -> Path:
        """Resolve the live provider from the canonical composed rule plan.

        Args:
            root: The root directory of the repository.

        Returns:
            The path to the live provider catalog.

        """
        with u.Infra.codemod_workspace_snapshot(root) as snapshot:
            plan = tm.ok(u.Infra.codemod_rule_plan(snapshot))
        catalogs = tuple(
            ruleset.config.parent
            for ruleset in plan.rulesets
            if ruleset.provider != c.Infra.CODEMOD_GENERATED_PROVIDER
            and ruleset.config.is_relative_to(root)
        )
        tm.that(len(catalogs), eq=1)
        return catalogs[0]

    @staticmethod
    def _catalog(root: Path) -> Path:
        """Return the declared default for a new scratch catalog, not a provider.

        Returns:
            The directory holding the local Rope contract catalog.

        """
        return root / c.Infra.CODEMOD_ROPE_CONTRACTS_RELPATH.parent

    @classmethod
    def _owner(
        cls,
        root: Path,
        *,
        fix: str = "bar(${argument})",
        invalid: Sequence[str] = ("foo(1)",),
        catalog_root: Path | None = None,
        rule_ids: tuple[str, ...] = ("demo",),
    ) -> Path:
        """Declare governed Rope rules and their cases in one local catalog.

        The fixture configuration declares its rules and test directory at the
        supplied catalog root. Git decides which provider a repository governs.

        Returns:
            The resulting ``Path``.

        """
        catalog = cls._catalog(root) if catalog_root is None else catalog_root
        config_path = catalog / c.Infra.CODEMOD_ROPE_CONTRACTS_RELPATH.name
        for directory in (root / "src", catalog / "tests"):
            tm.ok(u.Cli.ensure_dir(directory))
        if not (root / c.PYPROJECT_FILENAME).exists():
            u.Tests.WorktreeFixture.write_python_project(root, "snapshot-fixture")
        u.Tests.copy_tracked_mise_seeds(root)
        declarations = "".join(
            f"  - id: {rule_id}\n"
            "    pattern: foo(${argument})\n"
            f"    goal: {fix}\n"
            "    arguments: {}\n"
            for rule_id in rule_ids
        )
        tm.ok(
            u.Cli.atomic_write_text_file(
                config_path,
                f"rules:\n{declarations}testConfigs:\n  - testDir: tests\n",
            ),
        )
        cases = "".join(f"  - {case}\n" for case in invalid)
        for rule_id in rule_ids:
            tm.ok(
                u.Cli.atomic_write_text_file(
                    catalog / "tests" / f"{rule_id}-test.yml",
                    f"id: {rule_id}\nvalid:\n  - baz(1)\ninvalid:\n{cases}",
                ),
            )
        # A bare root becomes a checkout through its initial commit; an
        # existing checkout commits the catalog it now declares.
        if (root / c.Infra.GIT_DIR).exists():
            u.Tests.commit_git_changes(root, "Declare the demo rule catalog")
        else:
            u.Tests.initialize_git_repo(root)
        u.Tests.git_bootstrap(root, ("add", str(config_path.relative_to(root))))
        u.Tests.git_bootstrap(root, ("add", str(catalog.relative_to(root))))
        return config_path

    @classmethod
    def _snapshot(cls, root: Path, rule_id: str = "demo") -> Path:
        """Return the committed snapshot path of one rule under ``root``.

        Returns:
            The committed snapshot path of one rule under ``root``.

        """
        return (
            cls._catalog(root)
            / "tests"
            / c.Infra.CODEMOD_SNAPSHOT_DIRNAME
            / f"{rule_id}{c.Infra.CODEMOD_SNAPSHOT_SUFFIX}"
        )

    @classmethod
    def _provider(cls, site: Path) -> tuple[Path, Path]:
        """Declare a real installed distribution and its governed fixture catalog.

        Returns:
            The resulting ``tuple[Path, Path]``.

        """
        name = "snapshot-fixture-provider"
        package = site / name.replace("-", "_")
        pyproject = u.Tests.WorktreeFixture.write_python_project(package, name)
        project = u.Tests.toml_table_at(
            pyproject.read_text(encoding=c.DEFAULT_ENCODING), "project"
        )
        version = tm.instance(project["version"], str)
        dependencies = u.type_adapter(TypeForm(Sequence[str])).validate_python(
            project["dependencies"],
        )
        tm.ok(u.Cli.atomic_write_text_file(package / "__init__.py", ""))
        metadata = site / f"{name.replace('-', '_')}-{version}.dist-info"
        tm.ok(u.Cli.ensure_dir(metadata))
        tm.ok(
            u.Cli.atomic_write_text_file(
                metadata / "METADATA",
                f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n"
                + "".join(f"Requires-Dist: {value}\n" for value in dependencies),
            ),
        )
        rule = cls._owner(package)
        record = metadata / "RECORD"
        members = (
            *sorted(
                path
                for path in package.rglob("*")
                if path.is_file()
                and c.Infra.GIT_DIR not in path.relative_to(package).parts
            ),
            metadata / "METADATA",
            record,
        )
        tm.ok(
            u.Cli.atomic_write_text_file(
                record,
                u.Cli.csv_dumps([
                    [path.relative_to(site).as_posix(), "", ""] for path in members
                ]),
            ),
        )
        return package, rule

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_selected_rule_preserves_unselected_owner_snapshots(
        self, tmp_path: Path
    ) -> None:
        """A selected run never rewrites a sibling owner's committed snapshots."""
        rule = self._owner(tmp_path, rule_ids=("demo", "other"))
        tm.ok(
            FlextInfraModGateEngine.refresh_rule_snapshots(
                tmp_path,
                (rule,),
                apply=True,
            ),
        )
        snapshot = self._snapshot(tmp_path, "other")
        before = snapshot.read_bytes()
        tm.fail(
            FlextInfraModGateEngine.validate_rule_fixtures(
                tmp_path, (rule,), rule_ids=("undeclared-fixture-rule",)
            ),
            has="unknown",
        )
        tm.fail(
            FlextInfraModGateEngine.refresh_rule_snapshots(
                tmp_path,
                (rule,),
                apply=True,
                rule_ids=("undeclared-fixture-rule",),
            ),
            has="unknown",
        )
        tm.ok(
            FlextInfraModGateEngine.validate_rule_fixtures(
                tmp_path, (rule,), rule_ids=("demo",)
            )
        )
        tm.that(
            tm.ok(
                FlextInfraModGateEngine.refresh_rule_snapshots(
                    tmp_path,
                    (rule,),
                    apply=True,
                    rule_ids=("demo",),
                ),
            ),
            empty=True,
        )
        tm.that(snapshot.read_bytes(), eq=before)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_sibling_fixture_drift_never_blocks_a_selected_run(
        self, tmp_path: Path
    ) -> None:
        """Only the selected rules are proven; a drifted sibling fails its own run."""
        rule = self._owner(tmp_path, rule_ids=("demo", "other"))
        tm.ok(
            FlextInfraModGateEngine.refresh_rule_snapshots(
                tmp_path,
                (rule,),
                apply=True,
            ),
        )
        self._snapshot(tmp_path, "other").unlink()

        tm.ok(
            FlextInfraModGateEngine.validate_rule_fixtures(
                tmp_path, (rule,), rule_ids=("demo",)
            )
        )
        tm.fail(
            FlextInfraModGateEngine.validate_rule_fixtures(tmp_path, (rule,)),
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_catalogs_sharing_a_fixture_directory_keep_both_owners(
        self, tmp_path: Path
    ) -> None:
        """A selected catalog never retires its sibling's declared snapshot."""
        first = self._owner(tmp_path)
        nested = first.parent / "nested"
        second = self._owner(
            tmp_path,
            catalog_root=nested,
            rule_ids=("other",),
            fix="qux(${argument})",
        )
        tm.ok(
            u.Cli.atomic_write_text_file(
                first,
                first.read_text(encoding=c.DEFAULT_ENCODING).replace(
                    "testDir: tests", "testDir: nested/tests"
                ),
            )
        )
        tm.ok(
            u.Cli.atomic_write_text_file(
                nested / "tests" / "demo-test.yml",
                (first.parent / "tests" / "demo-test.yml").read_text(
                    encoding=c.DEFAULT_ENCODING
                ),
            )
        )
        catalogs = (first, second)
        tm.ok(
            FlextInfraModGateEngine.refresh_rule_snapshots(
                tmp_path, catalogs, apply=True
            )
        )
        snapshots = nested / "tests" / c.Infra.CODEMOD_SNAPSHOT_DIRNAME
        demo = snapshots / f"demo{c.Infra.CODEMOD_SNAPSHOT_SUFFIX}"
        other = snapshots / f"other{c.Infra.CODEMOD_SNAPSHOT_SUFFIX}"
        tm.that(self._snapshots(demo)["foo(1)"]["fixed"], eq="bar(1)")
        tm.that(self._snapshots(other)["foo(1)"]["fixed"], eq="qux(1)")
        tm.ok(FlextInfraModGateEngine.validate_rule_fixtures(tmp_path, catalogs))
        before = other.read_bytes()
        tm.ok(
            u.Cli.atomic_write_text_file(
                nested / "tests" / "other-test.yml",
                "id: other\nvalid:\n  - foo(1)\ninvalid:\n  - baz(1)\n",
            )
        )
        tm.ok(
            FlextInfraModGateEngine.validate_rule_fixtures(
                tmp_path, catalogs, rule_ids=("demo",)
            )
        )
        tm.that(
            tm.ok(
                FlextInfraModGateEngine.refresh_rule_snapshots(
                    tmp_path, catalogs, apply=True, rule_ids=("demo",)
                )
            ),
            empty=True,
        )
        tm.that(other.read_bytes(), eq=before)
        tm.fail(FlextInfraModGateEngine.validate_rule_fixtures(tmp_path, catalogs))

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_empty_catalog_still_audits_its_snapshot_residue(
        self, tmp_path: Path
    ) -> None:
        """Removing the final rule leaves an owned snapshot until explicit refresh."""
        rule = self._owner(tmp_path)
        tm.ok(
            FlextInfraModGateEngine.refresh_rule_snapshots(
                tmp_path, (rule,), apply=True
            )
        )
        snapshot = self._snapshot(tmp_path)
        before = snapshot.read_bytes()
        tm.ok(
            u.Cli.atomic_write_text_file(
                rule, "rules: []\ntestConfigs:\n  - testDir: tests\n"
            )
        )
        tm.fail(
            FlextInfraModGateEngine.validate_rule_fixtures(tmp_path, (rule,)),
            has=c.Infra.CODEMOD_SNAPSHOT_REFRESH_HINT,
        )
        preview = tm.ok(
            FlextInfraModGateEngine.refresh_rule_snapshots(
                tmp_path, (rule,), apply=False
            )
        )
        tm.that(preview, eq=(f"removed {snapshot}",))
        tm.that(snapshot.read_bytes(), eq=before)
        tm.that(
            tm.ok(
                FlextInfraModGateEngine.refresh_rule_snapshots(
                    tmp_path, (rule,), apply=True
                )
            ),
            eq=preview,
        )
        tm.fail(snapshot.exists())
        tm.ok(FlextInfraModGateEngine.validate_rule_fixtures(tmp_path, (rule,)))

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_member_fixture_executes_in_its_declared_project_scope(
        self, tmp_path: Path
    ) -> None:
        """A root-invoked fixture retains its member distribution and source root."""
        member = u.Tests.WorktreeFixture.governed_workspace_with_member(
            tmp_path,
            workspace="snapshot-workspace",
            member="snapshot-member",
        )
        rule = self._owner(member)
        tm.ok(
            u.Cli.atomic_write_text_file(
                rule,
                rule.read_text(encoding=c.DEFAULT_ENCODING).replace(
                    "    arguments: {}\n",
                    "    arguments: {}\n"
                    "    scope:\n"
                    "      targets:\n"
                    "        - distribution: snapshot-member\n"
                    "          module: fixture\n"
                    "      files: ['**/src/fixture.py']\n"
                    "      ignores: ['**/excluded.py']\n",
                ),
            )
        )
        sources = (tmp_path / "src" / "fixture.py", member / "src" / "fixture.py")
        for path in sources:
            tm.ok(u.Cli.atomic_write_text_file(path, "foo(9)\n"))
        before = tuple(path.read_bytes() for path in sources)
        tm.ok(
            FlextInfraModGateEngine.refresh_rule_snapshots(
                tmp_path, (rule,), apply=True
            )
        )
        tm.that(
            self._snapshots(self._snapshot(member))["foo(1)"]["fixed"],
            eq="bar(1)",
        )
        tm.ok(FlextInfraModGateEngine.validate_rule_fixtures(tmp_path, (rule,)))
        tm.that(tuple(path.read_bytes() for path in sources), eq=before)
        tm.fail(self._snapshot(tmp_path).exists())

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_refresh_records_what_verification_then_accepts(
        self,
        tmp_path: Path,
    ) -> None:
        """A dry refresh writes nothing; the applied refresh makes mod verify."""
        rule = self._owner(tmp_path)

        preview = tm.ok(
            FlextInfraModGateEngine.refresh_rule_snapshots(
                tmp_path,
                (rule,),
                apply=False,
            ),
        )
        tm.that(preview, eq=(f"created {self._snapshot(tmp_path)}",))
        tm.fail(self._snapshot(tmp_path).exists())
        tm.fail(FlextInfraModGateEngine.validate_rule_fixtures(tmp_path, (rule,)))

        applied = tm.ok(
            FlextInfraModGateEngine.refresh_rule_snapshots(
                tmp_path,
                (rule,),
                apply=True,
            ),
        )

        tm.that(applied, eq=preview)
        tm.ok(self._snapshot(tmp_path).exists())
        snapshots = self._snapshots(self._snapshot(tmp_path))
        tm.that(tuple(snapshots), eq=("foo(1)",))
        tm.that(snapshots["foo(1)"]["fixed"], eq="bar(1)")
        tm.ok(FlextInfraModGateEngine.validate_rule_fixtures(tmp_path, (rule,)))
        tm.that(
            tm.ok(
                FlextInfraModGateEngine.refresh_rule_snapshots(
                    tmp_path,
                    (rule,),
                    apply=True,
                ),
            ),
            empty=True,
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_changed_rule_output_fails_verification_without_rewriting(
        self,
        tmp_path: Path,
    ) -> None:
        """Mod never accepts a new fix output as its own expectation."""
        rule = self._owner(tmp_path)
        tm.ok(
            FlextInfraModGateEngine.refresh_rule_snapshots(
                tmp_path,
                (rule,),
                apply=True,
            ),
        )
        committed = self._snapshot(tmp_path).read_bytes()
        _ = self._owner(tmp_path, fix="qux(${argument})")

        failure = FlextInfraModGateEngine.validate_rule_fixtures(tmp_path, (rule,))

        tm.fail(failure, has=c.Infra.CODEMOD_SNAPSHOT_REFRESH_HINT)
        tm.that(self._snapshot(tmp_path).read_bytes(), eq=committed)
        changes = tm.ok(
            FlextInfraModGateEngine.refresh_rule_snapshots(
                tmp_path,
                (rule,),
                apply=True,
            ),
        )
        tm.that(changes, eq=(f"updated {self._snapshot(tmp_path)}",))
        tm.that(self._snapshot(tmp_path).read_text(encoding="utf-8"), has="qux(1)")
        tm.ok(FlextInfraModGateEngine.validate_rule_fixtures(tmp_path, (rule,)))

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "residue", ["removed-rule", "deleted-case"]
    )
    def test_snapshot_residue_fails_verification_until_refreshed(
        self,
        tmp_path: Path,
        residue: str,
    ) -> None:
        """A snapshot no rule test produces is reported, then removed by refresh."""
        rule = self._owner(tmp_path, invalid=("foo(1)", "foo(2)"))
        tm.ok(
            FlextInfraModGateEngine.refresh_rule_snapshots(
                tmp_path,
                (rule,),
                apply=True,
            ),
        )
        if residue == "removed-rule":
            stale = self._snapshot(tmp_path, "retired")
            tm.ok(
                u.Cli.atomic_write_text_file(
                    stale,
                    self
                    ._snapshot(tmp_path)
                    .read_text(encoding="utf-8")
                    .replace("id: demo", "id: retired"),
                ),
            )
            expected = f"removed {stale}"
        else:
            _ = self._owner(tmp_path, invalid=("foo(1)",))
            expected = f"updated {self._snapshot(tmp_path)}"

        failure = FlextInfraModGateEngine.validate_rule_fixtures(
            tmp_path, (rule,), rule_ids=("demo",)
        )

        tm.fail(failure, has=c.Infra.CODEMOD_SNAPSHOT_REFRESH_HINT)
        changes = tm.ok(
            FlextInfraModGateEngine.refresh_rule_snapshots(
                tmp_path,
                (rule,),
                apply=True,
                rule_ids=("demo",),
            ),
        )
        tm.that(changes, eq=(expected,))
        tm.ok(
            FlextInfraModGateEngine.validate_rule_fixtures(
                tmp_path, (rule,), rule_ids=("demo",)
            )
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_public_refresh_route_dry_run_fails_until_applied(
        self,
        installed_dependency_path: Path,
    ) -> None:
        """The public route previews pending snapshots as red and applies them."""
        mod_workspace, _ = self._provider(installed_dependency_path)
        snapshot = self._snapshot(mod_workspace)
        route = ["refactor", "mod-snapshots", "--repository-root", str(mod_workspace)]

        tm.that(FlextInfraCli.infra_main(route), ne=0)
        tm.fail(snapshot.exists())
        tm.that(FlextInfraCli.infra_main([*route, "--apply"]), eq=0)
        tm.ok(snapshot.exists())
        tm.that(FlextInfraCli.infra_main(route), eq=0)
