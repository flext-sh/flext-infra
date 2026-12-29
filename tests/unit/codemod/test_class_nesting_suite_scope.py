"""Class nesting leaves an immediate suite reference importable.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
import importlib.util
import sys
import time
from pathlib import Path
from types import ModuleType

from tests import (
    FlextInfraCodemodSemanticApply,
    FlextInfraTestRunner,
    c,
    config,
    infra,
    m,
    tm,
    u,
)

pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraClassNestingSuiteScope:
    """A nested class suite cannot see a sibling while the owner is building."""

    @staticmethod
    def _test_workspace(tmp_path: Path, source: str) -> tuple[Path, Path]:
        """Declare one natively collected test module with governed patterns.

        Returns:
            The workspace root and the declared test module path.

        """
        root, _package = u.Tests.create_lazy_init_workspace(tmp_path)
        native = u.Infra.native_tool_settings(
            config.Infra.tooling, "pytest.ini_options"
        )
        python_files = u.Tests.strings(native["python_files"])
        python_classes = u.Tests.strings(native["python_classes"])
        project = root / c.PYPROJECT_FILENAME
        project.write_text(
            project.read_text(encoding=c.Infra.ENCODING_DEFAULT)
            + "\n[tool.pytest.ini_options]\n"
            + f"python_files = {list(python_files)!r}\n"
            + f"python_classes = {list(python_classes)!r}\n"
            + "python_functions = ['test_*', 'check_*']\n"
            + "asyncio_default_fixture_loop_scope = "
            + f"{native['asyncio_default_fixture_loop_scope']!r}\n",
            encoding=c.Infra.ENCODING_DEFAULT,
        )
        directory = root / c.Infra.DIR_TESTS
        directory.mkdir(exist_ok=True)
        path = directory / python_files[0].replace("*", "native_suite")
        path.write_text(source, encoding=c.Infra.ENCODING_DEFAULT)
        return root, path

    @staticmethod
    def _plan_test(root: Path, path: Path, source: str) -> str:
        """Publish the public planner's proposed bytes and prove its fixed point.

        Returns:
            The published module source.

        """
        with infra.rope_workspace(root) as rope:
            edits = tm.ok(
                u.Infra.plan_semantic_cutover(
                    c.Infra.SemanticCutoverPhase.CLASS_NESTING,
                    rope_workspace=rope,
                    sources={path: source},
                ),
            )
            published = next(
                edit.updated_source for edit in edits if edit.file_path == path
            )
            tm.that(
                tm.ok(
                    u.Infra.plan_semantic_cutover(
                        c.Infra.SemanticCutoverPhase.CLASS_NESTING,
                        rope_workspace=rope,
                        sources={path: published},
                    )
                ),
                eq=(),
            )
        path.write_text(published, encoding=c.Infra.ENCODING_DEFAULT)
        return published

    @staticmethod
    def _cold_pytest(root: Path, path: Path, *arguments: str) -> str:
        """Exercise real native collection/execution in a fresh interpreter.

        Returns:
            The cold pytest run's standard output.

        """
        result = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-m",
                    "pytest",
                    "-c",
                    str(root / c.PYPROJECT_FILENAME),
                    # Testmon reorders by measured duration; a collection
                    # reads the module's own order.
                    *(
                        ()
                        if "--collect-only" in arguments
                        else ("-p", "testmon.pytest_testmon", "--testmon")
                    ),
                    "-p",
                    "pytest_asyncio.plugin",
                    *arguments,
                    str(path),
                ),
                m.Cli.RunRequest(
                    cwd=root,
                    env=u.Cli.process_env(
                        overrides={
                            "PYTEST_DISABLE_PLUGIN_AUTOLOAD": c.ParserBooleanToken.ONE,
                            "PYTEST_ADDOPTS": "",
                            "PYTEST_PLUGINS": "",
                        }
                    ),
                ),
            ),
        )
        tm.that(
            u.Cli.process_succeeded(result.outcome),
            eq=True,
            msg=result.stdout + result.stderr,
        )
        return result.stdout

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("existing", [False, True])
    def test_native_functions_collect_and_execute_after_nesting(
        tmp_path: Path,
        *,
        existing: bool,
    ) -> None:
        """Decorators, async tests, injection, metadata and helpers survive.

        Cold pytest session behavior is asserted.
        """
        source = (
            "import pytest\n\n"
            "pytestmark = pytest.mark.usefixtures('session_probe')\n\n"
            "pytest_plugins = []\n\n"
            "class _Payload:\n    value = 7\n\n"
            "def _value():\n    return _Payload.value\n\n"
            "@pytest.mark.parametrize(\n"
            "    'value', [7, 8], ids=['first', 'second'],\n"
            ")\n"
            "def test_values(value, injected):\n"
            "    assert value >= _value()\n    assert injected == _value()\n\n"
            "@pytest.mark.asyncio\n"
            "async def test_async(injected):\n    assert injected == _value()\n\n"
            "def check_native(injected):\n    assert injected == _value()\n"
            + (
                "\nclass TestsExisting:\n"
                "    def test_existing(self):\n        assert _value() == 7\n"
                if existing
                else ""
            )
        )
        root, path = TestsFlextInfraClassNestingSuiteScope._test_workspace(
            tmp_path, source
        )
        conftest = path.parent / "conftest.py"
        conftest.write_text(
            "from pathlib import Path\nimport pytest\n\n"
            "@pytest.fixture(scope='session')\n"
            "def session_probe():\n"
            "    path = Path(__file__).with_name('session.log')\n"
            "    with path.open('a') as stream:\n        stream.write('start\\n')\n"
            "    yield\n"
            "    with path.open('a') as stream:\n        stream.write('stop\\n')\n\n"
            "@pytest.fixture\n"
            "def injected():\n    return 7\n",
            encoding=c.Infra.ENCODING_DEFAULT,
        )
        before = TestsFlextInfraClassNestingSuiteScope._cold_pytest(
            root,
            path,
            "--collect-only",
            "-q",
        )
        TestsFlextInfraClassNestingSuiteScope._cold_pytest(root, path, "-q")
        published = TestsFlextInfraClassNestingSuiteScope._plan_test(root, path, source)
        after = TestsFlextInfraClassNestingSuiteScope._cold_pytest(
            root,
            path,
            "--collect-only",
            "-q",
        )
        old_nodes = [line for line in before.splitlines() if "::" in line]
        new_nodes = [line for line in after.splitlines() if "::" in line]
        # Testmon orders the second run by duration: identity is the node set.
        renamed = "::TestsFlextTestProjectExisting::"
        tm.that(
            sorted(new_nodes),
            eq=sorted(node.replace("::TestsExisting::", renamed) for node in old_nodes),
        )
        tm.that(sum(renamed in node for node in new_nodes), eq=int(existing))
        owner, exports = (
            node
            for node in ast.parse(published).body
            if not isinstance(node, c.Infra.AST_IMPORT_TYPES)
        )
        name = tm.instance(owner, ast.ClassDef).name
        tm.that(ast.unparse(exports), eq=f"__all__: list[str] = [{name!r}]")
        TestsFlextInfraClassNestingSuiteScope._cold_pytest(root, path, "-q")
        tm.that(
            (path.parent / "session.log").read_text().splitlines(),
            eq=["start", "stop"] * 2,
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("declaration", "passed"),
        [
            (
                (
                    "@pytest.fixture\ndef value():\n    return 1\n\n"
                    "def test_native(value):\n    assert value == 1\n"
                ),
                1,
            ),
            (
                (
                    "from pytest import fixture as fx\n"
                    "@fx\ndef value():\n    return 1\n\n"
                    "def test_native(value):\n    assert value == 1\n"
                ),
                1,
            ),
            (
                (
                    "def pytest_generate_tests(metafunc):\n"
                    "    metafunc.parametrize('value', [1, 2])\n\n"
                    "def test_native(value):\n    assert value\n"
                ),
                2,
            ),
            (
                (
                    "EVENTS = []\n\n"
                    "def setup_function(function):\n    EVENTS.append(1)\n\n"
                    "def test_native():\n    assert EVENTS == [1]\n"
                ),
                1,
            ),
        ],
    )
    def test_module_registration_still_drives_the_nested_tests(
        tmp_path: Path,
        declaration: str,
        passed: int,
    ) -> None:
        """Fixtures, generation hooks and xunit setup run after nesting."""
        source = "import pytest\n\n" + declaration
        root, path = TestsFlextInfraClassNestingSuiteScope._test_workspace(
            tmp_path, source
        )
        published = TestsFlextInfraClassNestingSuiteScope._plan_test(root, path, source)
        tm.that(published, has="    def test_native(")
        tm.that(
            TestsFlextInfraClassNestingSuiteScope._cold_pytest(root, path, "-q"),
            has=f"{passed} passed",
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_existing_suite_retains_native_class_fixture_lifecycle(
        tmp_path: Path,
    ) -> None:
        """The nested suite keeps its tests, request class and one finalizer."""
        source = (
            "from pathlib import Path\nimport pytest\n\n"
            "class _Payload:\n    value = 7\n\n"
            "class TestsLifecycle:\n"
            "    @pytest.fixture(scope='class')\n"
            "    def payload(self, request):\n"
            "        assert request.cls is TestsLifecycle\n"
            "        path = Path(__file__).with_name('class.log')\n"
            "        with path.open('a') as stream:\n"
            "            stream.write('start\\n')\n"
            "        yield _Payload()\n"
            "        with path.open('a') as stream:\n"
            "            stream.write('stop\\n')\n\n"
            "    @pytest.mark.parametrize('value', [7, 8])\n"
            "    def test_values(self, payload, value):\n"
            "        assert value >= payload.value\n\n"
            "    def test_again(self, payload):\n"
            "        assert payload.value == 7\n"
        )
        root, path = TestsFlextInfraClassNestingSuiteScope._test_workspace(
            tmp_path, source
        )
        before = TestsFlextInfraClassNestingSuiteScope._cold_pytest(
            root,
            path,
            "--collect-only",
            "-q",
        )
        TestsFlextInfraClassNestingSuiteScope._cold_pytest(root, path, "-q")
        published = TestsFlextInfraClassNestingSuiteScope._plan_test(root, path, source)
        after = TestsFlextInfraClassNestingSuiteScope._cold_pytest(
            root,
            path,
            "--collect-only",
            "-q",
        )
        nested = "::TestsFlextTestProjectNativeSuite::TestsFlextTestProjectLifecycle::"
        tm.that(
            sorted(line for line in after.splitlines() if "::" in line),
            eq=sorted(
                line.replace("::TestsLifecycle::", nested)
                for line in before.splitlines()
                if "::" in line
            ),
        )
        tm.that(published.count("class TestsFlextTestProjectLifecycle:"), eq=1)
        TestsFlextInfraClassNestingSuiteScope._cold_pytest(root, path, "-q")
        tm.that(
            (path.parent / "class.log").read_text().splitlines(),
            eq=["start", "stop"] * 2,
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("member", "outcome"),
        [
            ("    def setup_method(self):\n        LOG.append(1)\n", "2 passed"),
            ("    pytestmark = pytest.mark.usefixtures('logged')\n", "2 passed"),
            (
                (
                    "    @pytest.fixture(autouse=True)\n"
                    "    def own(self):\n        LOG.append(1)\n"
                ),
                "2 passed",
            ),
            ("    __test__ = False\n", "1 passed"),
        ],
    )
    def test_free_tests_do_not_acquire_existing_suite_registration(
        tmp_path: Path,
        member: str,
        outcome: str,
    ) -> None:
        """Suite setup, marks, fixtures and opt-out reach only that suite."""
        source = (
            "import pytest\n\nLOG = []\n\n"
            "@pytest.fixture(autouse=True)\ndef clean():\n    LOG.clear()\n\n"
            "@pytest.fixture\ndef logged():\n    LOG.append(1)\n\n"
            "def test_native():\n    assert LOG == []\n\n"
            "class TestsExisting:\n" + member + "    def test_own(self):\n"
            "        assert LOG == [1]\n"
        )
        root, path = TestsFlextInfraClassNestingSuiteScope._test_workspace(
            tmp_path, source
        )
        tm.that(
            TestsFlextInfraClassNestingSuiteScope._cold_pytest(root, path, "-q"),
            has=outcome,
        )
        published = TestsFlextInfraClassNestingSuiteScope._plan_test(root, path, source)
        tm.that(published, has="    class TestsFlextTestProjectExisting:")
        tm.that(
            TestsFlextInfraClassNestingSuiteScope._cold_pytest(root, path, "-q"),
            has=outcome,
        )

    @staticmethod
    def _models_owner() -> tuple[str, str, str]:
        """Return the models alias, module file name, and owner class.

        Returns:
            The alias, the module stem, and the owner class name.

        """
        alias = next(
            letter
            for letter, family in u.Infra.facade_families().items()
            if family.module == "models"
        )
        module_name = u.Tests.family_public_module(alias)
        owner_name = (
            f"{u.derive_class_stem('flext-test-project')}"
            f"{u.Infra.facade_families()[alias].suffix}"
        )
        return alias, module_name, owner_name

    @classmethod
    def _publish(cls, tmp_path: Path, source: str, *, stem: str | None = None) -> str:
        """Plan class nesting and return the source a later publish would write.

        ``stem`` names an ordinary module; the models module is the default.

        Returns:
            The updated source, or ``source`` when the plan moves nothing.

        """
        repository_root, package_root = u.Tests.create_lazy_init_workspace(tmp_path)
        module_path = package_root / f"{stem or cls._models_owner()[1]}.py"
        module_path.write_text(source, encoding=c.Infra.ENCODING_DEFAULT)
        with infra.rope_workspace(repository_root) as rope:
            planned = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.CLASS_NESTING,
                rope_workspace=rope,
                sources={module_path: source},
            )
        edits = tm.ok(planned)
        return edits[0].updated_source if edits else source

    @staticmethod
    def _load(published: str, tmp_path: Path) -> ModuleType:
        """Import published source as a module so a NameError fails the test.

        Returns:
            The loaded module.

        Raises:
            RuntimeError: If the published module has no loader.

        """
        module_path = tmp_path / "published_models.py"
        module_path.write_text(published, encoding=c.Infra.ENCODING_DEFAULT)
        spec = importlib.util.spec_from_file_location("published_models", module_path)
        if spec is None or spec.loader is None:
            msg = "published models module did not load"
            raise RuntimeError(msg)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("viewed", [False, True])
    def test_immediate_suite_reference_refuses_the_whole_module(
        self,
        tmp_path: Path,
        *,
        viewed: bool,
    ) -> None:
        """A suite that reads a sibling while it builds cannot follow it inside."""
        alias, module_name, owner_name = self._models_owner()
        payload = f"{owner_name}Payload"
        holder = f"{owner_name}Holder"
        siblings = f'class {payload}:\n    """Payload."""\n\n' + (
            f'class {holder}({payload}):\n    """Holder."""\n\n'
            if viewed
            else f'class {holder}:\n    """Holder."""\n\n    payload = {payload}\n\n'
        )
        owner = f'class {owner_name}:\n    """Owner."""\n\n' + (
            f'    class View:\n        """View."""\n\n        item = {holder}\n\n'
            if viewed
            else ""
        )
        source = (
            '"""Models."""\n\n'
            "from __future__ import annotations\n\n"
            f'__all__: list[str] = ["{owner_name}", "{alias}"]\n\n'
            f"{siblings}{owner}{alias} = {owner_name}\n"
        )
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        path = package / f"{module_name}.py"
        path.write_text(source, encoding=c.Infra.ENCODING_DEFAULT)
        with infra.rope_workspace(root) as rope:
            planned = u.Infra.plan_semantic_cutover(
                c.Infra.SemanticCutoverPhase.CLASS_NESTING,
                rope_workspace=rope,
                sources={path: source},
            )
        tm.fail(planned, has=f"definition-time dependencies pin {holder}, {payload}")
        tm.that(path.read_text(encoding=c.Infra.ENCODING_DEFAULT), eq=source)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_inherited_siblings_still_nest_and_import(
        self,
        tmp_path: Path,
    ) -> None:
        """A base in the class header still moves under the owner."""
        alias, _module_name, owner_name = self._models_owner()
        base = f"{owner_name}Base"
        child = f"{owner_name}Child"
        source = (
            '"""Models."""\n\n'
            "from __future__ import annotations\n\n"
            f'__all__: list[str] = ["{owner_name}", "{alias}"]\n\n'
            f"class {owner_name}:\n"
            '    """Owner."""\n\n'
            f"{alias} = {owner_name}\n\n"
            f"class {base}:\n"
            '    """Base."""\n\n'
            f"class {child}({base}):\n"
            '    """Child."""\n'
        )
        published = self._publish(tmp_path, source)
        loaded = self._load(published, tmp_path)
        owner = getattr(loaded, owner_name)
        tm.ok(isinstance(owner, type))
        nested_child = getattr(owner, child)
        nested_base = getattr(owner, base)
        tm.ok(issubclass(nested_child, nested_base))

    @FlextInfraTestRunner.nodes.mark.slow
    def test_nested_class_decorator_keeps_a_moved_helper_bare(
        self,
        tmp_path: Path,
    ) -> None:
        """A models function yields to relocation, so its bare name still resolves."""
        alias, _module_name, owner_name = self._models_owner()
        source = (
            '"""Models."""\n\n'
            "from __future__ import annotations\n\n"
            "from typing import dataclass_transform\n\n"
            f'__all__: list[str] = ["{owner_name}", "{alias}"]\n\n'
            "def _field(default: int = 0) -> int:\n"
            '    """Field."""\n'
            "    return default\n\n"
            f"class {owner_name}:\n"
            '    """Owner."""\n\n'
            "    @dataclass_transform(field_specifiers=(_field,))\n"
            "    class BaseModel:\n"
            '        """Model."""\n\n'
            f"{alias} = {owner_name}\n"
        )
        published = self._publish(tmp_path, source)
        tm.fail(f"{owner_name}._field" in published)
        tm.that(u.Infra.definition_time_name_errors(published), eq=())
        loaded = self._load(published, tmp_path)
        owner = getattr(loaded, owner_name)
        specifiers = owner.BaseModel.__dataclass_transform__["field_specifiers"]
        tm.that(len(specifiers), eq=1)
        tm.ok(specifiers[0] is vars(loaded)["_field"])

    @FlextInfraTestRunner.nodes.mark.slow
    def test_method_decorator_reference_nests_beside_its_module_helper(
        self,
        tmp_path: Path,
    ) -> None:
        """A sibling nests while the helper its decorator reads stays outside."""
        alias, _module_name, owner_name = self._models_owner()
        holder = f"{owner_name}Holder"
        source = (
            '"""Models."""\n\n'
            "from __future__ import annotations\n\n"
            "import functools\n\n"
            f'__all__: list[str] = ["{owner_name}", "{alias}"]\n\n'
            "def _size() -> int:\n"
            '    """Size."""\n'
            "    return 2\n\n"
            f"class {owner_name}:\n"
            '    """Owner."""\n\n'
            f"{alias} = {owner_name}\n\n"
            f"class {holder}:\n"
            '    """Holder."""\n\n'
            "    @staticmethod\n"
            "    @functools.lru_cache(maxsize=_size())\n"
            "    def value() -> int:\n"
            '        """Value."""\n'
            "        return 1\n"
        )
        published = self._publish(tmp_path, source)
        tm.that(u.Infra.definition_time_name_errors(published), eq=())
        loaded = self._load(published, tmp_path)
        tm.that(getattr(getattr(loaded, owner_name), holder).value(), eq=1)
        tm.ok(f"\n    class {holder}:" in published)
        tm.ok("\ndef _size() -> int:" in published)

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("header", "annotation"),
        [
            ('"""Doc."""\n\x0c\nimport os\n# kept\nHOME = os.sep\n', "ClassVar[int]"),
            ("# kept\nfrom typing import cast  # why cast\n", "ClassVar[int]"),
            ("from typing import (\n    # why\n    cast,\n)\n", "ClassVar[int]"),
            ("import os; import typing\n", "typing.ClassVar[int]"),
            ("from typing import ClassVar  # why\n", "ClassVar[int]"),
            ("", "ClassVar[int]"),
        ],
        ids=["form-feed", "comment", "parenthesised", "module", "imported", "bare"],
    )
    def test_the_classvar_import_leaves_every_other_line_as_is(
        self, tmp_path: Path, header: str, annotation: str
    ) -> None:
        """Moving an annotated member adds its import and keeps each comment."""
        source = f'{header}LIMIT: int = 3\n\n\nclass Processor:\n    """Owner."""\n'
        published = self._publish(tmp_path, source, stem="processor")
        tm.that(published, has=f"    LIMIT: {annotation} = 3")
        for line in header.splitlines():
            if not line.startswith("HOME"):
                tm.that(published.count(line) >= 1, eq=True)
        tm.that(published.count("import ClassVar"), eq=int("." not in annotation))
        tm.that(self._load(published, tmp_path).Processor.LIMIT, eq=3)

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "late", ["from typing import ClassVar", "import typing"]
    )
    def test_an_import_below_the_owner_does_not_serve_it(
        self, tmp_path: Path, late: str
    ) -> None:
        """The owner's body runs first, so the import is added above the class."""
        source = (
            '"""Doc."""\nclass Processor:\n    """Owner."""\n\n\n'
            f"LIMIT: int = 3\n{late}\n"
        )
        published = self._publish(tmp_path, source, stem="processor")
        tm.that(published, has="    LIMIT: ")
        tm.that(self._load(published, tmp_path).Processor.LIMIT, eq=3)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_a_suite_after_a_form_feed_is_renamed(self, tmp_path: Path) -> None:
        """A form feed does not end a line, so the class is found where it is."""
        source = "import os\n\x0c\nclass TestThing:\n    HOME = os.sep\n"
        root, path = self._test_workspace(tmp_path, source)
        with infra.rope_workspace(root) as rope:
            edits = tm.ok(
                u.Infra.plan_semantic_cutover(
                    c.Infra.SemanticCutoverPhase.CLASS_NESTING,
                    rope_workspace=rope,
                    sources={path: source},
                ),
            )
        tm.that(edits[0].updated_source, has="class TestsFlextTestProjectThing:")

    @FlextInfraTestRunner.nodes.mark.slow
    def test_moved_builtin_alias_leaves_other_uses_of_the_builtin(
        self,
        tmp_path: Path,
    ) -> None:
        """Moving ``LIMIT = len`` rewires its own readers, not every ``len`` call."""
        source = (
            '"""Processor."""\n\n'
            "from __future__ import annotations\n\n"
            "LIMIT = len\n\n"
            "Number = int\n\n"
            "class Processor:\n"
            '    """Owner."""\n\n'
            "    @staticmethod\n"
            '    def quoted(value: "Number") -> "Number":\n'
            '        """Quoted."""\n'
            "        return LIMIT(str(value))\n\n"
            "    @staticmethod\n"
            "    def size(value: str) -> int:\n"
            '        """Size."""\n'
            "        return len(value)\n"
        )
        published = self._publish(tmp_path, source, stem="processor")
        tm.that(published, has="return len(value)")
        owner = self._load(published, tmp_path).Processor
        tm.ok(vars(owner)["LIMIT"] is len)
        tm.that(owner.size("ab"), eq=2)
        tm.that(owner.quoted(123), eq=3)
        tm.that(published, lacks='"Number"')

    @FlextInfraTestRunner.nodes.mark.slow
    def test_semantic_apply_publishes_nothing_for_a_refused_module(
        self,
        tmp_path: Path,
    ) -> None:
        """A pinned suite fails the whole apply, names its members, writes nothing."""
        alias, module_name, owner_name = self._models_owner()
        payload = f"{owner_name}Payload"
        holder = f"{owner_name}Holder"
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        path = package / f"{module_name}.py"
        source = (
            '"""Models."""\n\n'
            "from __future__ import annotations\n\n"
            f'__all__: list[str] = ["{owner_name}", "{alias}"]\n\n'
            f"class {owner_name}:\n"
            '    """Owner."""\n\n'
            f"{alias} = {owner_name}\n\n"
            f"class {payload}:\n"
            '    """Payload."""\n\n'
            f"class {holder}:\n"
            '    """Holder."""\n\n'
            f"    payload = {payload}\n"
        )
        path.write_text(source, encoding=c.Infra.ENCODING_DEFAULT)
        u.Tests.initialize_git_repo(root)
        with infra.rope_workspace(root) as rope:
            applied = FlextInfraCodemodSemanticApply.apply(
                root,
                rope,
                workspace_factory=infra.rope_workspace,
            )
        tm.fail(applied, has=f"definition-time dependencies pin {holder}, {payload}")
        tm.that(path.read_text(encoding=c.Infra.ENCODING_DEFAULT), eq=source)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_detector_reports_the_owner_named_inside_its_own_suite() -> None:
        """The NameError shape class nesting once published is reported."""
        source = (
            "from typing import dataclass_transform\n\n"
            "class Owner:\n"
            "    @staticmethod\n"
            "    def _field() -> int:\n"
            "        return 0\n\n"
            "    @dataclass_transform(field_specifiers=(Owner._field,))\n"
            "    class BaseModel:\n"
            "        pass\n"
        )
        tm.that(u.Infra.definition_time_name_errors(source), eq=("Owner: Owner",))

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_detector_reports_an_enclosing_class_binding() -> None:
        """A nested suite cannot read a binding of the class around it."""
        source = (
            "class Owner:\n"
            "    _CASES = (1, 2)\n\n"
            "    class Inner:\n"
            "        size = len(_CASES)\n"
        )
        tm.that(
            u.Infra.definition_time_name_errors(source),
            eq=("Owner.Inner: _CASES",),
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_detector_accepts_deferred_and_module_bound_loads() -> None:
        """Function bodies, lambdas, type aliases and module globals resolve."""
        source = (
            "from typing import ClassVar\n\n"
            "LIMIT = 3\n\n"
            "class Owner[T]:\n"
            "    items: ClassVar[tuple[int, ...]] = tuple(range(LIMIT))\n"
            "    squares = {item: item * item for item in items}\n"
            "    type Alias = Owner[T]\n"
            "    factory = staticmethod(lambda: Owner)\n\n"
            "    def method(self) -> type[Owner[T]]:\n"
            "        return Owner\n\n"
            "    @staticmethod\n"
            "    def labels(names: tuple[str, ...] = tuple(n for n in 'ab')) -> int:\n"
            "        return len(names)\n\n"
            "    class Inner:\n"
            "        limit = LIMIT\n\n"
            "    class Box[V](list[V]):\n"
            "        pass\n"
        )
        tm.that(u.Infra.definition_time_name_errors(source), eq=())

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_long_equal_run_plans_within_its_budget(tmp_path: Path) -> None:
        """One rename in 3000 unique lines plans in bounded time.

        The prefix rename used to diff whole modules character by character,
        which is quadratic on long equal runs; this budget fails if that
        whole-text comparison returns.
        """
        source = (
            "class TestsOuter:\n"
            "    class ParserFindings:\n"
            "        pass\n\n"
            + "".join(f"VALUE_{index} = {index}\n" for index in range(3000))
        )
        root, path = TestsFlextInfraClassNestingSuiteScope._test_workspace(
            tmp_path, source
        )
        # CPU time: the plan's own work, whatever else the host is running.
        started = time.process_time()
        with infra.rope_workspace(root) as rope:
            edits = tm.ok(
                u.Infra.plan_semantic_cutover(
                    c.Infra.SemanticCutoverPhase.CLASS_NESTING,
                    rope_workspace=rope,
                    sources={path: source},
                ),
            )
        elapsed = time.process_time() - started
        tm.that(bool(edits), eq=True)
        tm.that(elapsed, lt=15.0)
