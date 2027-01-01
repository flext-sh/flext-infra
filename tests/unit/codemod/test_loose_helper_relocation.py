"""Loose helpers move into the tier utilities family.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from tests import FlextInfraTestRunner, c, infra, tm, u

pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraLooseHelperRelocation:
    """Loose helper functions relocate to ``u`` without losing native behavior."""

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_loose_helper_relocates_into_utilities(tmp_path: Path) -> None:
        """A module-level helper leaves its module and lands in the utilities family."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        behavior = package / "behavior.py"
        source = (
            '"""Behavior with a loose helper."""\n'
            "from __future__ import annotations\n\n\n"
            "def _clean(value: str) -> str:\n"
            "    return value.strip()\n\n\n"
            "class Behavior:\n"
            "    @staticmethod\n"
            "    def run(value: str) -> str:\n"
            "        return _clean(value)\n"
        )
        tm.ok(u.Cli.atomic_write_text_file(behavior, source))
        with infra.rope_workspace(root) as rope:
            planned = tm.ok(
                u.Infra.plan_semantic_cutover(
                    c.Infra.SemanticCutoverPhase.DECLARATION_RELOCATION,
                    rope_workspace=rope,
                    sources={behavior: source},
                ),
            )
            tm.that(planned, empty=False)
            proposed = {behavior: source}
            proposed.update({edit.file_path: edit.updated_source for edit in planned})
            target = package / "_utilities" / "behavior.py"
            tm.that(target in proposed, eq=True)
            tm.that(proposed[target], has="    @staticmethod\n    def clean(")
            tm.that(proposed[target], lacks="def _clean(")
            tm.that(proposed[behavior], lacks="def _clean(")
            repeated = tm.ok(
                u.Infra.plan_semantic_cutover(
                    c.Infra.SemanticCutoverPhase.DECLARATION_RELOCATION,
                    rope_workspace=rope,
                    sources=proposed,
                ),
            )
            tm.that(repeated, empty=True)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_model_and_test_helpers_route_to_their_tier_utilities(
        tmp_path: Path,
    ) -> None:
        """Declaration-layer and test helpers land in their tier utilities."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        model = package / "_models" / "entry.py"
        model_source = (
            '"""Model with a loose helper."""\n'
            "from __future__ import annotations\n\n\n"
            "def describe(value: object) -> str:\n"
            "    return type(value).__name__\n\n\n"
            "class Entry:\n"
            "    @staticmethod\n"
            "    def label() -> str:\n"
            "        return describe(1)\n"
        )
        tests = root / c.Infra.DIR_TESTS
        test_file = tests / "unit" / "test_entry.py"
        test_source = (
            '"""Test module with one helper and one test."""\n'
            "from __future__ import annotations\n\n\n"
            "def widget_value() -> int:\n"
            "    return 7\n\n\n"
            "class TestsEntry:\n"
            "    @staticmethod\n"
            "    def test_value() -> None:\n"
            "        assert widget_value() == 7\n"
        )
        tm.ok(u.Cli.ensure_dir(model.parent))
        tm.ok(u.Cli.ensure_dir(test_file.parent))
        tm.ok(u.Cli.atomic_write_text_file(model, model_source))
        tm.ok(u.Cli.atomic_write_text_file(test_file, test_source))
        sources = {model: model_source, test_file: test_source}
        with infra.rope_workspace(root) as rope:
            planned = tm.ok(
                u.Infra.plan_semantic_cutover(
                    c.Infra.SemanticCutoverPhase.DECLARATION_RELOCATION,
                    rope_workspace=rope,
                    sources=sources,
                ),
            )
        proposed = dict(sources)
        proposed.update({edit.file_path: edit.updated_source for edit in planned})
        model_utils = package / "_utilities" / "entry.py"
        test_utils = tests / "_utilities" / "entry.py"
        tm.that(model_utils in proposed, eq=True)
        tm.that(proposed[model_utils], has="    @staticmethod\n    def describe(")
        tm.that(proposed[model], lacks="def describe(")
        tm.that(test_utils in proposed, eq=True)
        tm.that(proposed[test_utils], has="    @staticmethod\n    def widget_value(")
        tm.that(proposed[test_file], lacks="def widget_value(")
        tm.that(proposed[test_file], has="class TestsEntry:")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_helper_that_would_create_runtime_cycle_is_refused(
        tmp_path: Path,
    ) -> None:
        """A cyclic helper keeps its source instead of aborting the phase."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        behavior = package / "behavior.py"
        source = (
            '"""Behavior that depends on its own module class."""\n'
            "from __future__ import annotations\n\n\n"
            "class Payload:\n"
            "    @staticmethod\n"
            "    def label() -> str:\n"
            "        return describe(Payload())\n\n\n"
            "def describe(value: object) -> str:\n"
            '    return "Payload" if isinstance(value, Payload) '
            "else type(value).__name__\n"
        )
        tm.ok(u.Cli.atomic_write_text_file(behavior, source))
        with infra.rope_workspace(root) as rope:
            planned = tm.ok(
                u.Infra.plan_semantic_cutover(
                    c.Infra.SemanticCutoverPhase.DECLARATION_RELOCATION,
                    rope_workspace=rope,
                    sources={behavior: source},
                ),
            )
            tm.that(planned, eq=())
            tm.that(
                (package / "_utilities" / "behavior.py").exists(),
                eq=False,
            )
        tm.that(behavior.read_text(encoding="utf-8"), eq=source)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_entrypoints_hooks_and_dunders_are_kept(tmp_path: Path) -> None:
        """Executable entrypoints, pytest hooks and PEP 562 hooks stay outside ``u``."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        cli = package / "cli.py"
        cli_source = (
            '"""CLI facade."""\n'
            "from __future__ import annotations\n\n\n"
            "class Cli:\n"
            '    """CLI facade."""\n\n\n'
            "def main() -> None:\n"
            '    """Entry point."""\n'
        )
        config = package / "_config.py"
        config_source = (
            '"""Config facade."""\n'
            "from __future__ import annotations\n\n\n"
            "class Config:\n"
            '    """Config facade."""\n\n\n'
            "def __getattr__(name: str) -> Config:\n"
            '    """Resolve the singleton."""\n'
            "    raise AttributeError(name)\n"
        )
        tests = root / c.Infra.DIR_TESTS
        conftest = tests / "conftest.py"
        conftest_source = (
            '"""Pytest bootstrap."""\n'
            "from __future__ import annotations\n\n"
            "import pytest\n\n\n"
            "@pytest.fixture\n"
            "def ready() -> bool:\n"
            '    """Return readiness."""\n'
            "    return True\n\n\n"
            "def pytest_configure() -> None:\n"
            '    """Configure pytest."""\n'
        )
        tm.ok(u.Cli.atomic_write_text_file(cli, cli_source))
        tm.ok(u.Cli.atomic_write_text_file(config, config_source))
        tm.ok(u.Cli.ensure_dir(tests))
        tm.ok(u.Cli.atomic_write_text_file(conftest, conftest_source))
        sources = {cli: cli_source, config: config_source, conftest: conftest_source}
        with infra.rope_workspace(root) as rope:
            planned = tm.ok(
                u.Infra.plan_semantic_cutover(
                    c.Infra.SemanticCutoverPhase.DECLARATION_RELOCATION,
                    rope_workspace=rope,
                    sources=sources,
                ),
            )
        tm.that(planned, empty=True)
