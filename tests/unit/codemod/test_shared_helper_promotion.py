"""Public runtime contracts for promotion of shared test behavior.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
import os
import sys
from pathlib import Path
from typing import cast

from tests import (
    FlextInfraTestRunner,
    FlextInfraTransformersSemantic,
    c,
    infra,
    m,
    tm,
    u,
)

pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraSharedHelperPromotion:
    """Keep real consumers working while the original declaration changes owner."""

    @staticmethod
    def _workspace(tmp_path: Path, *, reexport: bool) -> tuple[Path, Path, str]:
        root, _ = u.Tests.create_lazy_init_workspace(tmp_path)
        # Promotion publishes through the codegen transaction, which coordinates
        # only inside an exact Git worktree root, exactly as in production.
        u.Tests.initialize_git_repo(root)
        tier = root / c.Infra.DIR_TESTS
        suite = tier / "unit"
        fixtures = suite / "_fixtures"
        fixtures.mkdir(parents=True)
        for directory in (tier, suite, fixtures):
            (directory / c.Infra.INIT_PY).write_text("", encoding="utf-8")
        stem = f"{tier.name.title()}{u.derive_class_stem(root.name)}"
        owner = f"{stem}Utilities"
        (tier / c.Infra.UTILITIES_PY).write_text(
            f"class {owner}:\n"
            "    class Tests:\n"
            "        @staticmethod\n"
            "        def label() -> str:\n"
            "            return 'shared behavior'\n\n"
            f"u = {owner}\n__all__ = ['{owner}', 'u']\n",
            encoding="utf-8",
        )
        helper = f"{stem}Helper"
        source = fixtures / "behavior.py"
        source.write_text(
            "from tests import c, r, u\n\n"
            f"class {helper}:\n"
            '    """Shared documentation.\n\n    Original indentation.\n    """\n'
            "    def value(self) -> str:\n"
            "        return u.Tests.label()\n\n"
            "    def payload(self) -> str:\n"
            "        return '''first\n    literal indentation\nlast'''\n\n"
            f"__all__ = ['{helper}']\n",
            encoding="utf-8",
        )
        module = "._fixtures" if reexport else "._fixtures.behavior"
        (suite / "consumer.py").write_text(
            f"from {module} import (\n    {helper} as Shared,\n)\n\n"
            "class Consumer(Shared):\n"
            "    def read(self) -> str:\n"
            "        return self.value()\n\n"
            "    def echo(self, value: 'Shared') -> 'Shared':\n"
            "        Shared = type(None)\n"
            "        assert not isinstance(value, Shared)\n"
            "        return value\n",
            encoding="utf-8",
        )
        (suite / "quoted.py").write_text(
            "from typing import Annotated, Literal\n"
            f"from {module} import {helper} as Shared\n\n"
            f"class {stem}Quoted:\n"
            "    ORDINARY = 'Shared'\n\n"
            f"    ORDINARY_IMPORT = '''\n"
            f"from tests.unit._fixtures.behavior import {helper} as Shared\n"
            f"'''\n\n"
            "    @staticmethod\n"
            "    def echo(value: 'Shared') -> 'Shared':\n"
            "        return value\n\n"
            "    @staticmethod\n"
            "    def annotated(value: \"Annotated[Shared, 'Shared']\")"
            " -> \"Literal['Shared']\":\n"
            "        return 'Shared'\n",
            encoding="utf-8",
        )
        (suite / "unrelated.py").write_text(
            f"class {helper}:\n"
            "    def value(self) -> str:\n"
            "        return 'homonym'\n\n"
            "    @staticmethod\n"
            f"    def echo(value: '{helper}') -> '{helper}':\n"
            "        return value\n",
            encoding="utf-8",
        )
        tm.ok(u.Tests.materialize_lazy_init(u.Tests.create_lazy_init_service(root)))
        # Semantic publication runs inside a codegen transaction, which only
        # coordinates through a real repository rooted at the project.
        u.Tests.initialize_git_repo(root)
        return root, source, helper

    @staticmethod
    def _run(root: Path, probe: str) -> str:
        env = os.environ.copy()
        env["PYTHONPATH"] = os.pathsep.join([str(root), *sys.path])
        outcome = tm.ok(
            u.Cli.run(
                [sys.executable, "-c", probe],
                m.Cli.RunRequest(cwd=root, env=env),
            ),
        )
        return outcome.stdout.strip()

    @staticmethod
    def _seed_quoted_collision(root: Path, helper: str) -> None:
        """Append a colliding quoted annotation binding to the quoted module."""
        quoted = root / c.Infra.DIR_TESTS / "unit" / "quoted.py"
        with infra.rope_workspace(root) as rope:
            resource = rope.resource(quoted)
            tm.that(resource, none=False)
            _, binding = u.Infra.import_binding(
                rope.rope_project,
                u.Infra.resolve_pymodule(
                    rope.rope_project, u.Infra.require_file_resource(resource, quoted)
                ),
                rope.convention(
                    root / c.Infra.DIR_TESTS / c.Infra.UTILITIES_PY,
                ).module_name,
                helper,
            )
        primary = ast.parse(binding, mode="eval").body
        while isinstance(primary, ast.Attribute):
            primary = primary.value
        tm.that(isinstance(primary, ast.Name), truth=True)
        name = cast("ast.Name", primary)
        quoted.write_text(
            quoted.read_text(encoding="utf-8") + "\n    class Local:\n"
            f"        {name.id} = str\n        value: 'Shared'\n",
            encoding="utf-8",
        )

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("reexport", [False, True])
    @FlextInfraTestRunner.nodes.mark.parametrize("quoted_only", [False, True])
    @FlextInfraTestRunner.nodes.mark.parametrize("lexical_collision", [False, True])
    def test_original_identity_moves_without_effects_until_publication(
        self,
        tmp_path: Path,
        *,
        reexport: bool,
        quoted_only: bool,
        lexical_collision: bool,
    ) -> None:
        """Test original identity moves without effects until publication."""
        root, source, helper = self._workspace(tmp_path, reexport=reexport)
        quoted = f"{helper.removesuffix('Helper')}Quoted"
        if quoted_only:
            (root / c.Infra.DIR_TESTS / "unit" / "consumer.py").unlink()
        if lexical_collision:
            self._seed_quoted_collision(root, helper)
        probe = (
            "from typing import get_args, get_type_hints\n"
            f"from tests.unit.quoted import {quoted} as Quoted\n"
            "from tests.unit import unrelated\n"
            "echo, annotated = Quoted.echo, Quoted.annotated\n"
            "Helper = get_type_hints(echo)['value']\n"
            "assert get_type_hints(echo)['return'] is Helper\n"
            "assert echo(Helper()).value() == 'shared behavior'\n"
            "hints = get_type_hints(annotated, include_extras=True)\n"
            "assert get_args(hints['value']) == (Helper, 'Shared')\n"
            "assert get_args(hints['return']) == ('Shared',)\n"
            "assert Quoted.ORDINARY == 'Shared'\n"
            f"assert Quoted.ORDINARY_IMPORT == '\\n"
            f"from tests.unit._fixtures.behavior import {helper} as Shared\\n'\n"
            f"Homonym = unrelated.{helper}\n"
            "assert get_type_hints(Homonym.echo)['value'] is Homonym\n"
            "print(Helper().value(), Homonym().value())\n"
            "print(repr(Helper().payload()), repr(Helper.__doc__))\n"
        )
        if not quoted_only:
            probe += (
                "from tests.unit.consumer import Consumer\n"
                "assert Consumer.__bases__[0] is Helper\n"
                "assert get_type_hints(Consumer.echo)['value'] is Helper\n"
                "assert get_type_hints(Consumer.echo)['return'] is Helper\n"
                "assert Consumer().echo(Helper()).value() == Consumer().read()\n"
            )
        if lexical_collision:
            probe += "assert get_type_hints(Quoted.Local)['value'] is Helper\n"
        before = self._run(root, probe)
        sources = {
            path: path.read_text(encoding="utf-8") for path in root.rglob("*.py")
        }
        with infra.rope_workspace(root) as rope:
            if lexical_collision:
                # A collision is a planning defect: it escapes loud, before any
                # effect, instead of being folded into a failed result.
                with FlextInfraTestRunner.nodes.raises(
                    ValueError,
                    match="shadowed quoted type destination",
                ):
                    u.Infra.plan_semantic_cutover(
                        c.Infra.SemanticCutoverPhase.CLASS_NESTING,
                        rope_workspace=rope,
                        sources=sources,
                    )
                for path, original in sources.items():
                    tm.that(path.read_text(encoding="utf-8"), eq=original)
                tm.that(self._run(root, probe), eq=before)
                return
            result = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.CLASS_NESTING,
                rope_workspace=rope,
                sources=sources,
            )
            edits = tm.ok(result)
            tm.that(edits, empty=False)
            proposed = dict(sources)
            proposed.update({edit.file_path: edit.updated_source for edit in edits})
            tm.that(
                tm.ok(
                    u.Infra.plan_semantic_cutover(
                        c.Infra.SemanticCutoverPhase.CLASS_NESTING,
                        rope_workspace=rope,
                        sources=proposed,
                    ),
                ),
                empty=True,
            )
        for path, original in sources.items():
            tm.that(path.read_text(encoding="utf-8"), eq=original)
        plans = tuple(
            m.Infra.SemanticFilePlan.model_validate({
                "project": (root),
                "path": (edit.file_path),
                "before": (
                    state := tm.ok(
                        u.Cli.atomic_read_binary_file_state(
                            edit.file_path,
                            required=True,
                        ),
                    )
                ),
                "desired_content": (edit.updated_source.encode()),
                "desired_mode": (state.mode),
                "changes": (edit.changes),
            })
            for edit in edits
        )
        tm.ok(
            FlextInfraTransformersSemantic.publish_semantic_file_plans(
                plans,
                repository_root=root,
            ),
        )
        tm.ok(u.Tests.materialize_lazy_init(u.Tests.create_lazy_init_service(root)))
        tm.that(self._run(root, probe), eq=before)
        identity = (
            "from typing import get_type_hints\n"
            "from tests import c, r, u\n"
            f"from tests.unit.quoted import {quoted} as Quoted\n"
            "from tests.unit._fixtures import behavior\n"
            f"assert get_type_hints(Quoted.echo)['value'] is u.{helper}\n"
            f"assert not hasattr(behavior, '{helper}')\n"
            f"print(u.{helper}().value())\n"
        )
        tm.that(self._run(root, identity), eq="shared behavior")
        tm.ok(source.exists())

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("test_case", [False, True])
    def test_unused_helpers_and_real_test_cases_keep_their_declared_owner(
        self,
        tmp_path: Path,
        *,
        test_case: bool,
    ) -> None:
        """Test unused helpers and real test cases keep their declared owner."""
        root, source, helper = self._workspace(tmp_path, reexport=True)
        if test_case:
            source.write_text(
                f"class {helper}:\n"
                "    def test_behavior(self) -> None:\n"
                "        assert self.value() == 'shared behavior'\n\n"
                "    def value(self) -> str:\n"
                "        return 'shared behavior'\n",
                encoding="utf-8",
            )
        else:
            (root / c.Infra.DIR_TESTS / "unit" / "consumer.py").unlink()
            (root / c.Infra.DIR_TESTS / "unit" / "quoted.py").unlink()
        sources = {
            path: path.read_text(encoding="utf-8") for path in root.rglob("*.py")
        }
        with infra.rope_workspace(root) as rope:
            tm.that(
                tm.ok(
                    u.Infra.plan_semantic_cutover(
                        c.Infra.SemanticCutoverPhase.CLASS_NESTING,
                        rope_workspace=rope,
                        sources=sources,
                    ),
                ),
                empty=True,
            )
        for path, original in sources.items():
            tm.that(path.read_text(encoding="utf-8"), eq=original)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_private_support_with_nested_behavior_moves_to_utilities(
        self,
        tmp_path: Path,
    ) -> None:
        """Test private support with nested behavior moves to utilities."""
        root, source, helper = self._workspace(tmp_path, reexport=False)
        destination = source.parent.parent / "_support.py"
        owner = f"{helper.removesuffix('Helper')}Consumer"
        source.unlink()
        destination.write_text(
            f"class {helper}:\n"
            "    class Nested:\n"
            "        @staticmethod\n"
            "        def value() -> str:\n"
            "            return 'shared behavior'\n",
            encoding="utf-8",
        )
        consumer = root / c.Infra.DIR_TESTS / "unit" / "consumer.py"
        consumer.write_text(
            f"from tests.unit._support import {helper}\n\n"
            f"class {owner}:\n"
            f"    VALUE = {helper}.Nested.value()\n",
            encoding="utf-8",
        )
        (root / c.Infra.DIR_TESTS / "unit" / "quoted.py").unlink()
        sources = {
            path: path.read_text(encoding="utf-8") for path in root.rglob("*.py")
        }
        with infra.rope_workspace(root) as rope:
            edits = tm.ok(
                u.Infra.plan_semantic_cutover(
                    c.Infra.SemanticCutoverPhase.CLASS_NESTING,
                    rope_workspace=rope,
                    sources=sources,
                ),
            )
        plans = tuple(
            m.Infra.SemanticFilePlan.model_validate({
                "project": (root),
                "path": (edit.file_path),
                "before": (
                    state := tm.ok(
                        u.Cli.atomic_read_binary_file_state(
                            edit.file_path,
                            required=True,
                        ),
                    )
                ),
                "desired_content": (edit.updated_source.encode()),
                "desired_mode": (state.mode),
                "changes": (edit.changes),
            })
            for edit in edits
        )
        tm.ok(
            FlextInfraTransformersSemantic.publish_semantic_file_plans(
                plans,
                repository_root=root,
            ),
        )
        tm.ok(u.Tests.materialize_lazy_init(u.Tests.create_lazy_init_service(root)))
        tm.that(
            self._run(
                root,
                "from tests import c, r, u\n"
                f"from tests.unit.consumer import {owner}\n"
                f"assert {owner}.VALUE == u.{helper}.Nested.value()\n"
                f"print({owner}.VALUE)\n",
            ),
            eq="shared behavior",
        )

    @FlextInfraTestRunner.nodes.mark.slow
    def test_two_declared_utilities_owners_fail_without_changing_consumers(
        self,
        tmp_path: Path,
    ) -> None:
        """Test two declared utilities owners fail without changing consumers."""
        root, _, _ = self._workspace(tmp_path, reexport=True)
        tier = root / c.Infra.DIR_TESTS
        u.Tests.write_lazy_init_namespace_module(
            tier / "other.py",
            class_name="OtherUtilities",
            alias="u",
        )
        sources = {
            path: path.read_text(encoding="utf-8") for path in root.rglob("*.py")
        }
        with (
            infra.rope_workspace(root) as rope,
            FlextInfraTestRunner.nodes.raises(
                ValueError, match="requires one u facade"
            ),
        ):
            u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.CLASS_NESTING,
                rope_workspace=rope,
                sources=sources,
            )
        for path, original in sources.items():
            tm.that(path.read_text(encoding="utf-8"), eq=original)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_destination_import_of_the_moving_helper_is_replaced(
        self,
        tmp_path: Path,
    ) -> None:
        """Test a destination import of the helper is replaced by the move."""
        root, source, helper = self._workspace(tmp_path, reexport=False)
        utilities = root / c.Infra.DIR_TESTS / c.Infra.UTILITIES_PY
        imported = f"from tests.unit._fixtures.behavior import {helper}\n"
        utilities.write_text(
            imported + "\n" + utilities.read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        sources = {
            path: path.read_text(encoding="utf-8") for path in root.rglob("*.py")
        }
        with infra.rope_workspace(root) as rope:
            edits = tm.ok(
                u.Infra.plan_semantic_cutover(
                    c.Infra.SemanticCutoverPhase.CLASS_NESTING,
                    rope_workspace=rope,
                    sources=sources,
                ),
            )
            proposed = dict(sources)
            proposed.update({edit.file_path: edit.updated_source for edit in edits})
            tm.that(
                proposed[utilities],
                has=f"class {helper}",
                lacks=imported.strip(),
            )
            tm.that(proposed[source], lacks=f"class {helper}")
            tm.that(
                tm.ok(
                    u.Infra.plan_semantic_cutover(
                        c.Infra.SemanticCutoverPhase.CLASS_NESTING,
                        rope_workspace=rope,
                        sources=proposed,
                    ),
                ),
                empty=True,
            )
        for path, original in sources.items():
            tm.that(path.read_text(encoding="utf-8"), eq=original)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_destination_homonym_still_rejects_the_move(
        self,
        tmp_path: Path,
    ) -> None:
        """Test a different object with the same name still rejects the move."""
        root, _, helper = self._workspace(tmp_path, reexport=False)
        utilities = root / c.Infra.DIR_TESTS / c.Infra.UTILITIES_PY
        utilities.write_text(
            f"class {helper}:\n"
            "    def value(self) -> str:\n"
            "        return 'other'\n\n" + utilities.read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        sources = {
            path: path.read_text(encoding="utf-8") for path in root.rglob("*.py")
        }
        with (
            infra.rope_workspace(root) as rope,
            FlextInfraTestRunner.nodes.raises(ValueError, match="already binds"),
        ):
            u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.CLASS_NESTING,
                rope_workspace=rope,
                sources=sources,
            )
        for path, original in sources.items():
            tm.that(path.read_text(encoding="utf-8"), eq=original)
