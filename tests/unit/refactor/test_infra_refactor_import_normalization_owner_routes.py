"""Import-law engine: a consumer follows a name its initializer stops publishing.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

from tests import (
    FlextInfraCodemodLoopPhaseImportNormalization,
    FlextInfraConfig,
    FlextInfraTestRunner,
    c,
    config,
    t,
    tm,
    u,
)
from tests.unit.refactor import TestsFlextInfraRefactorImportNormalizationSupport

if TYPE_CHECKING:
    from collections.abc import Generator
    from pathlib import Path


@FlextInfraTestRunner.nodes.mark.usefixtures("import_normalization_runtime")
class TestsFlextInfraRefactorImportNormalizationOwnerRoutes(
    TestsFlextInfraRefactorImportNormalizationSupport,
):
    """Planned initializers and consumer routes land in one mod candidate."""

    @FlextInfraTestRunner.nodes.fixture
    @classmethod
    def foreign_reexport_checkout(cls, tmp_path: Path) -> tuple[Path, Path]:
        """Prepare the consumer and its actual installed supplier.

        Returns:
            The project's root and the consumer module path.

        """
        project, package = cls._project(tmp_path)
        u.Tests.provision_checkout(project)
        families = u.Infra.facade_families()
        cls._lazy_init(
            package,
            {
                **{
                    letter: f".{families[letter].module}"
                    for letter in ("c", "t", "m", "u")
                },
                "FlextConstants": "flext_core",
            },
        )
        consumer = package / "consumer.py"
        consumer.write_text(
            "from demo_pkg import FlextConstants\n\n\n"
            "class DemoConsumer:\n"
            "    BASE = FlextConstants\n\n\n"
            "__all__: list[str] = ['DemoConsumer']\n",
            encoding="utf-8",
        )
        return project, consumer

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_foreign_reexport_moves_to_its_declaring_distribution(
        foreign_reexport_checkout: tuple[Path, Path],
    ) -> None:
        """A foreign class re-published by the root is imported from its owner."""
        project, consumer = foreign_reexport_checkout
        tm.that(
            FlextInfraCodemodLoopPhaseImportNormalization.apply_files(
                project, (consumer,)
            ),
            eq=True,
        )

        rewritten = consumer.read_text(encoding="utf-8")
        tm.that(rewritten, has="from flext_core import FlextConstants")
        tm.that(rewritten, lacks="from demo_pkg import FlextConstants")
        tm.that(u.Tests.generated_init(consumer.parent), lacks="FlextConstants")

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_test_tier_enters_only_the_root_facade(cls, tmp_path: Path) -> None:
        """A test is another package: the root facade is its one way in."""
        project, package = cls._project(tmp_path)
        cls._lazy_init(package, {"DemoFacade": ".api"})
        cls._lazy_init(package / "tools", {"Runner": ".runner"})
        # A generated initializer also declares its names for static readers.
        with (package / "tools" / "__init__.py").open("a", encoding="utf-8") as init:
            init.write(
                "from typing import TYPE_CHECKING\n\nif TYPE_CHECKING:\n"
                "    from demo_pkg.tools.runner import Runner\n"
            )
        (package / "tools" / "runner.py").write_text(
            "class Runner:\n    @staticmethod\n    def run() -> int:\n"
            "        return 0\n\n\n__all__: list[str] = ['Runner']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        (package / "api.py").write_text(
            "from demo_pkg.tools import Runner\n\n\n"
            "class DemoFacade(Runner):\n    pass\n\n\n"
            "__all__: list[str] = ['DemoFacade']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        cls._lazy_init(project / "tests", {})

        normalized = cls._normalize(
            project,
            project / "tests" / "test_demo.py",
            "from __future__ import annotations\n\n"
            "from demo_pkg.tools import Runner\n\n\n"
            "def test_demo() -> None:\n"
            "    Runner.run()\n",
        )

        tm.that(normalized, has="from demo_pkg import DemoFacade\n")
        tm.that(normalized, has="    DemoFacade.run()\n")

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("own_member", "read", "served"),
        [
            ("def __init__(self) -> None:\n        self.renderer = 0", "(3)", False),
            ("LIMIT = 1", "(3)", False),
            ("LIMIT = 1", ".create", True),
            (
                "def __init__(self) -> None:\n        self.renderer = 0",
                ".create",
                False,
            ),
            ("LIMIT = 1", ".__name__", False),
            ("def run(self) -> int:\n        return 1", ".run", False),
            ("def __init__(self) -> None:\n        self.renderer = 0", ".run", True),
            ("class Tools(Runner.Tools):\n        LIMIT = 1", ".Tools.STEP", True),
            ("class Tools(Runner.Tools):\n        STEP = 1", ".Tools.STEP", False),
            ("def run(self) -> int:\n        return 1", ".run and Runner", False),
        ],
        ids=[
            "own-constructor",
            "class-itself",
            "class-method",
            "class-method-of-own-constructor",
            "class-name",
            "own-member",
            "same-member",
            "extended-nested-class",
            "own-nested-member",
            "own-member-and-class",
        ],
    )
    def test_root_facade_serves_only_a_read_it_leaves_unchanged(
        cls, tmp_path: Path, own_member: str, read: str, *, served: bool
    ) -> None:
        """A facade that replaces what the test reads never stands for the class."""
        project, package = cls._project(tmp_path)
        cls._lazy_init(package, {"DemoFacade": ".api"})
        cls._lazy_init(package / "tools", {"Runner": ".runner"})
        # A generated initializer also declares its names for static readers.
        with (package / "tools" / "__init__.py").open("a", encoding="utf-8") as init:
            init.write(
                "from typing import TYPE_CHECKING\n\nif TYPE_CHECKING:\n"
                "    from demo_pkg.tools.runner import Runner\n"
            )
        (package / "tools" / "runner.py").write_text(
            "from __future__ import annotations\n\n\nclass Runner:\n"
            "    class Tools:\n        STEP = 2\n\n"
            "    def __init__(self, renderer: int) -> None:\n"
            "        self.renderer = renderer\n\n"
            "    @classmethod\n    def create(cls) -> Runner:\n"
            "        return cls(3)\n\n"
            "    def run(self) -> int:\n        return self.renderer\n\n\n"
            "__all__: list[str] = ['Runner']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        (package / "api.py").write_text(
            "from demo_pkg.tools import Runner\n\n\n"
            f"class DemoFacade(Runner):\n    {own_member}\n\n\n"
            "__all__: list[str] = ['DemoFacade']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        cls._lazy_init(project / "tests", {})

        normalized = cls._normalize(
            project,
            project / "tests" / "test_demo.py",
            "from __future__ import annotations\n\n"
            "from demo_pkg.tools.runner import Runner\n\n\n"
            f"def test_demo() -> None:\n    assert Runner{read}\n",
        )

        package_name, name = (
            ("demo_pkg", "DemoFacade") if served else ("demo_pkg.tools", "Runner")
        )
        tm.that(normalized, has=f"from {package_name} import {name}\n")
        tm.that(normalized, has=f"    assert {name}{read.replace('Runner', name)}\n")

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("statement", "read"),
        [
            ("from demo_pkg import tools", "tools.Runner"),
            ("from demo_pkg import tools as tool_box", "tool_box.Runner"),
            ("from demo_pkg import tools", "(\n        tools\n        .Runner\n    )"),
            ("from demo_pkg.tools.runner import Runner", "Runner"),
        ],
    )
    def test_test_tier_enters_the_public_package_its_root_does_not_serve(
        cls, tmp_path: Path, statement: str, read: str
    ) -> None:
        """Without a root facade, the package that publishes the name serves it."""
        project, package = cls._project(tmp_path)
        cls._lazy_init(package, {"DemoApi": ".api"})
        cls._lazy_init(package / "tools", {"Runner": ".runner"})
        for path, name in (("api.py", "DemoApi"), ("tools/runner.py", "Runner")):
            (package / path).write_text(
                f"class {name}:\n    pass\n\n\n__all__: list[str] = ['{name}']\n",
                encoding=c.DEFAULT_ENCODING,
            )
        cls._lazy_init(project / "tests", {})

        normalized = cls._normalize(
            project,
            project / "tests" / "test_demo.py",
            f"from __future__ import annotations\n\n{statement}\n\n\n"
            f"def test_demo() -> None:\n    {read}()\n",
        )

        tm.that(normalized, has="from demo_pkg.tools import Runner\n")
        call = read.replace(read.strip("(\n )"), "Runner")
        tm.that(normalized, has=f"    {call}()\n")
        tm.that(normalized, lacks="tools\n")
        tm.that(normalized, lacks="import tools")

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_reader_outside_the_owner_has_only_the_root_route(
        cls,
        tmp_path: Path,
        monkeypatch: FlextInfraTestRunner.nodes.MonkeyPatch,
        capsys: t.Tests.CaptureFixture[str],
    ) -> None:
        """A subpackage of another project warns what its root must publish."""
        project, package = cls._project(tmp_path)
        cls._lazy_init(package, {})
        supplier = tmp_path / "installed" / "supplier_pkg"
        monkeypatch.syspath_prepend(supplier.parent)
        cls._lazy_init(supplier, {"SupplierApi": ".api"})
        cls._lazy_init(supplier / "tools", {"Runner": ".runner"})
        for path, name in (("api.py", "SupplierApi"), ("tools/runner.py", "Runner")):
            (supplier / path).write_text(
                f"class {name}:\n    pass\n\n\n__all__: list[str] = ['{name}']\n",
                encoding=c.DEFAULT_ENCODING,
            )
        consumer = package / "consumer.py"

        source = (
            "from __future__ import annotations\n\n"
            "from supplier_pkg.tools import Runner\n\n\n"
            "class Consumer(Runner):\n    pass\n\n\n"
            "__all__: list[str] = ['Consumer']\n"
        )

        reported = u.Infra.normalize_import_source(
            project_root=project, file_path=consumer, source=source
        )

        tm.ok(reported, eq=source)
        warned = capsys.readouterr().out
        reason = "supplier_pkg does not publish supplier_pkg.tools.Runner"
        tm.that(warned, has=f"{consumer}:3: {reason}")
        for form in c.Infra.PUBLICATION_FORMS:
            tm.that(warned, has=form)

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_taken_name_fails_with_file_and_line(cls, tmp_path: Path) -> None:
        """A taken name fails at its location under the shipped ``warning`` row."""
        project, package = cls._project(tmp_path)
        cls._lazy_init(package / "tools", {"Runner": ".runner"})
        (package / "tools" / "runner.py").write_text(
            "class Runner:\n    pass\n\n\n__all__: list[str] = ['Runner']\n",
            encoding=c.DEFAULT_ENCODING,
        )

        consumer = package / "services" / "worker.py"
        source = (
            "from __future__ import annotations\n\n"
            "from demo_pkg import tools\n\n\n"
            "class Runner(tools.Runner):\n    pass\n\n\n"
            "__all__: list[str] = ['Runner']\n"
        )

        reported = u.Infra.normalize_import_source(
            project_root=project, file_path=consumer, source=source
        )

        tm.fail(
            reported,
            has=f"{consumer}:6: tools.Runner: name Runner of demo_pkg.tools "
            "is already taken",
        )

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_taken_letter_binds_the_declared_class_name(cls, tmp_path: Path) -> None:
        """A module that binds the letter reads the facade by its class name."""
        project, package = cls._project(tmp_path)
        cls._lazy_init(package / "tools", {"DemoRunner": ".runner", "s": ".runner"})
        (package / "tools" / "runner.py").write_text(
            "class DemoRunner:\n    pass\n\n\ns = DemoRunner\n\n"
            "__all__: list[str] = ['DemoRunner', 's']\n",
            encoding=c.DEFAULT_ENCODING,
        )

        normalized = cls._normalize(
            project,
            package / "services" / "worker.py",
            "from __future__ import annotations\n\n"
            "from demo_pkg import tools\n\n\n"
            "class Worker(tools.s):\n    pass\n\n\n"
            "s = Worker\n\n"
            "__all__: list[str] = ['Worker', 's']\n",
        )

        tm.that(normalized, has="from demo_pkg.tools import DemoRunner\n")
        tm.that(normalized, has="class Worker(DemoRunner):\n")

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_taken_letter_never_binds_a_namesake(cls, tmp_path: Path) -> None:
        """A declared name that publishes another class keeps the refusal."""
        project, package = cls._project(tmp_path)
        cls._lazy_init(package / "tools", {"DemoRunner": ".other", "s": ".runner"})
        for module, tail in (("other", ""), ("runner", "s = DemoRunner\n\n")):
            (package / "tools" / f"{module}.py").write_text(
                f"class DemoRunner:\n    pass\n\n\n{tail}"
                f"__all__: list[str] = ['{'s' if tail else 'DemoRunner'}']\n",
                encoding=c.DEFAULT_ENCODING,
            )

        reported = u.Infra.normalize_import_source(
            project_root=project,
            file_path=package / "services" / "worker.py",
            source=(
                "from __future__ import annotations\n\n"
                "from demo_pkg import tools\n\n\n"
                "class Worker(tools.s):\n    pass\n\n\n"
                "s = Worker\n\n"
                "__all__: list[str] = ['Worker', 's']\n"
            ),
        )

        tm.fail(reported, has="tools.s: name s of demo_pkg.tools is already taken")

    @FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def error_severity(
        monkeypatch: FlextInfraTestRunner.nodes.MonkeyPatch,
    ) -> Generator[None]:
        """Run with every rule row in ``error``, then restore the shipped values.

        Yields:
            Nothing; the test runs while the overlay is in force.

        """
        owners = [
            owner.model_dump(mode="json") | {"refusal_severity": "error"}
            for owner in config.Infra.refactor_csv_campaigns.owners
        ]
        overlay = f"{FlextInfraConfig.model_config.get('env_prefix')}Infra"
        monkeypatch.setenv(
            overlay, json.dumps({"refactor_csv_campaigns": {"owners": owners}})
        )
        # The environment source refuses a model with an unresolved annotation.
        type(config.Infra.refactor_csv_campaigns).model_rebuild()
        FlextInfraConfig.reset_for_testing()
        yield
        monkeypatch.undo()
        FlextInfraConfig.reset_for_testing()

    @staticmethod
    def _private_reader(consumer: Path) -> Path:
        """Write a module that reads a name its owner does not publish.

        Returns:
            The path of the module.

        """
        private = consumer.with_name("private_reader.py")
        private.write_text(
            "from flext_core._utilities._logging import stream\n\n\n"
            "class PrivateReader:\n"
            "    BASE = stream.FlextUtilitiesLoggingStream\n\n\n"
            "__all__: list[str] = ['PrivateReader']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        return private

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.usefixtures("error_severity")
    def test_error_severity_refuses_one_source(
        cls, foreign_reexport_checkout: tuple[Path, Path]
    ) -> None:
        """An ``error`` rule row fails the check of a single source."""
        project, consumer = foreign_reexport_checkout
        private = cls._private_reader(consumer)

        tm.fail(
            u.Infra.normalize_import_source(
                project_root=project,
                file_path=private,
                source=private.read_text(encoding=c.DEFAULT_ENCODING),
            ),
            has=f"{private}:5: flext_core does not publish ",
        )

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.usefixtures("error_severity")
    def test_error_severity_refuses_both_reasons(
        cls, foreign_reexport_checkout: tuple[Path, Path]
    ) -> None:
        """An ``error`` rule row aborts on the taken and the unpublished name."""
        cls._assert_both_reasons_refused(*foreign_reexport_checkout)

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_warning_severity_still_names_both_locations(
        cls, foreign_reexport_checkout: tuple[Path, Path]
    ) -> None:
        """A failing taken name reports the warned unpublished one beside it."""
        cls._assert_both_reasons_refused(*foreign_reexport_checkout)

    @classmethod
    def _assert_both_reasons_refused(cls, project: Path, consumer: Path) -> None:
        """Apply a taken and an unpublished name together and read the refusal."""
        private = cls._private_reader(consumer)
        cls._lazy_init(consumer.parent / "tools", {"Runner": ".runner"})
        (consumer.parent / "tools" / "runner.py").write_text(
            "class Runner:\n    pass\n\n\n__all__: list[str] = ['Runner']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        taken = consumer.with_name("taken_reader.py")
        taken.write_text(
            "from __future__ import annotations\n\n"
            "from demo_pkg import tools\n\n\n"
            "class Runner(tools.Runner):\n    pass\n\n\n"
            "__all__: list[str] = ['Runner']\n",
            encoding=c.DEFAULT_ENCODING,
        )

        with FlextInfraTestRunner.nodes.raises(RuntimeError) as refused:
            FlextInfraCodemodLoopPhaseImportNormalization.apply_files(
                project, (consumer, taken, private)
            )

        message = str(refused.value)
        tm.that(message, has="forbidden imports have no lazy package route")
        tm.that(message, has=f"{taken}:6: ")
        tm.that(message, has="name Runner of demo_pkg.tools is already taken")
        tm.that(message, has=f"{private}:5: flext_core does not publish ")

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("module", "name", "routed"),
        [
            ("demo_pkg.tools._impl.worker", "Worker", True),
            ("demo_pkg.tools.legacy", "Worker", False),
            ("demo_pkg.legacy", "DemoApi", False),
            ("demo_pkg.tools._impl", "Hidden", False),
        ],
        ids=["private-part", "namesake", "root-namesake", "private-only"],
    )
    def test_test_tier_route_serves_the_same_object_only(
        cls,
        tmp_path: Path,
        capsys: t.Tests.CaptureFixture[str],
        module: str,
        name: str,
        *,
        routed: bool,
    ) -> None:
        """A public package publishes the very object, or the import is reported."""
        project, package = cls._project(tmp_path)
        cls._lazy_init(package, {"DemoApi": ".api"})
        cls._lazy_init(package / "tools", {"Worker": "._impl.worker"})
        cls._lazy_init(package / "tools" / "_impl", {"Hidden": ".hidden"})
        for path, declared in (
            ("api.py", "DemoApi"),
            ("legacy.py", "DemoApi"),
            ("tools/legacy.py", "Worker"),
            ("tools/_impl/worker.py", "Worker"),
            ("tools/_impl/hidden.py", "Hidden"),
        ):
            (package / path).write_text(
                f"class {declared}:\n    pass\n\n\n"
                f"__all__: list[str] = ['{declared}']\n",
                encoding=c.DEFAULT_ENCODING,
            )
        cls._lazy_init(project / "tests", {})
        consumer = project / "tests" / "test_demo.py"
        source = (
            f"from __future__ import annotations\n\nfrom {module} import {name}\n\n\n"
            f"def test_demo() -> None:\n    {name}()\n"
        )

        planned = u.Infra.normalize_import_source(
            project_root=project, file_path=consumer, source=source
        )
        if not routed:
            tm.ok(planned, eq=source)
            reason = f"demo_pkg does not publish {module}.{name}"
            tm.that(
                capsys.readouterr().out,
                has=f"{consumer}:3: {reason}",
            )
            return
        normalized = tm.ok(planned)
        tm.that(normalized, has=f"from demo_pkg.tools import {name}\n")
        tm.that(
            tm.ok(
                u.Infra.normalize_import_source(
                    project_root=project, file_path=consumer, source=normalized
                )
            ),
            eq=normalized,
        )

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("source", "name", "served"),
        [
            ("demo_pkg.tools._impl.worker", "Worker", "demo_pkg.tools"),
            ("demo_pkg.tools._impl.worker", "Hidden", ""),
            ("flext_core.constants", "FlextConstants", "flext_core"),
            ("lxml.etree", "XML", ""),
        ],
        ids=["public", "private-only", "another-distribution", "compiled"],
    )
    def test_module_object_a_module_republishes_is_followed_to_its_source(
        cls,
        tmp_path: Path,
        capsys: t.Tests.CaptureFixture[str],
        source: str,
        name: str,
        served: str,
    ) -> None:
        """A published module object is read as its source module, or reported."""
        provider, _, module = source.rpartition(".")
        project, package = cls._project(tmp_path)
        cls._lazy_init(package, {"DemoApi": ".api"})
        (package / "api.py").write_text(
            "class DemoApi:\n    pass\n\n\n__all__: list[str] = ['DemoApi']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        cls._lazy_init(package / "tools", {"Worker": "._impl.worker"})
        cls._lazy_init(package / "tools" / "_impl", {})
        (package / "tools" / "_impl" / "worker.py").write_text(
            "class Worker:\n    pass\n\n\nclass Hidden:\n    pass\n\n\n"
            "__all__: list[str] = ['Hidden', 'Worker']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        (package / "board.py").write_text(
            f"from {provider} import {module}\n\n__all__: list[str] = ['{module}']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        cls._lazy_init(project / "tests", {})

        consumer = project / "tests" / "test_demo.py"
        original = (
            "from __future__ import annotations\n\n"
            f"from demo_pkg.board import {module}\n\n\n"
            f"def test_demo() -> None:\n    {module}.{name}()\n"
        )

        planned = u.Infra.normalize_import_source(
            project_root=project, file_path=consumer, source=original
        )

        if not served:
            reason = f"demo_pkg does not publish demo_pkg.board.{module}.{name}"
            tm.ok(planned, eq=original)
            tm.that(
                capsys.readouterr().out,
                has=f"{consumer}:7: {reason}",
            )
            return
        normalized = tm.ok(planned)
        tm.that(normalized, has=f"from {served} import {name}\n")
        tm.that(normalized, has=f"    {name}()\n")

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("annotation", "routed"),
        [("str", "str"), ('"list[tool_box.Runner]"', '"list[Runner]"')],
    )
    def test_module_alias_routes_where_its_own_name_is_taken(
        cls, tmp_path: Path, annotation: str, routed: str
    ) -> None:
        """The reads leave a module object whose name a parameter already binds."""
        project, package = cls._project(tmp_path)
        cls._lazy_init(package / "tools", {"Runner": ".runner"})
        (package / "tools" / "runner.py").write_text(
            "class Runner:\n    pass\n\n\n__all__: list[str] = ['Runner']\n",
            encoding=c.DEFAULT_ENCODING,
        )

        normalized = cls._normalize(
            project,
            package / "services" / "worker.py",
            "from __future__ import annotations\n\n"
            "from demo_pkg import tools as tool_box\n\n\n"
            f"def run(tools: str, seen: {annotation}) -> str:\n"
            "    return tools + 'ação' + tool_box.Runner.__name__\n\n\n"
            "def rename(tool_box: type[str]) -> str:\n"
            "    return tool_box.Runner\n",
        )

        tm.that(normalized, has="from demo_pkg.tools import Runner\n")
        tm.that(normalized, has=f"seen: {routed}")
        tm.that(normalized, has="'ação' + Runner.__name__")
        tm.that(normalized, has="    return tool_box.Runner\n")
        tm.that(normalized, lacks="import tools")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "tree", config.Infra.codegen.generated_sources
    )
    def test_generated_tree_is_never_rewritten(
        foreign_reexport_checkout: tuple[Path, Path],
        tree: str,
    ) -> None:
        """Its authored twin is repaired; a generated source is only refused."""
        project, consumer = foreign_reexport_checkout
        source = consumer.read_text(encoding="utf-8")
        generated = consumer.parent / tree / "wire.py"
        generated.parent.mkdir()
        generated.write_text(source, encoding="utf-8")

        with FlextInfraTestRunner.nodes.raises(
            RuntimeError, match=rf"{generated}:1: generated source"
        ):
            FlextInfraCodemodLoopPhaseImportNormalization.apply_files(
                project, (consumer, generated)
            )

        tm.that(consumer.read_text(encoding="utf-8"), ne=source)
        tm.that(generated.read_text(encoding="utf-8"), eq=source)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("statement", "read", "line"),
        [
            (
                (
                    "from flext_core._utilities._logging.stream import (\n"
                    "    FlextUtilitiesLoggingStream,\n"
                    ")\n"
                ),
                "FlextUtilitiesLoggingStream",
                1,
            ),
            (
                "from flext_core._utilities._logging import stream\n",
                "stream.FlextUtilitiesLoggingStream",
                5,
            ),
        ],
    )
    def test_unroutable_import_warns_after_its_siblings_are_repaired(
        foreign_reexport_checkout: tuple[Path, Path],
        capsys: t.Tests.CaptureFixture[str],
        statement: str,
        read: str,
        line: int,
    ) -> None:
        """A repair in the same batch never hides an import without a route."""
        project, consumer = foreign_reexport_checkout
        private = consumer.with_name("private_reader.py")
        private.write_text(
            f"{statement}\n\n"
            "class PrivateReader:\n"
            f"    BASE = {read}\n\n\n"
            "__all__: list[str] = ['PrivateReader']\n",
            encoding="utf-8",
        )
        tm.that(
            FlextInfraCodemodLoopPhaseImportNormalization.apply_files(
                project, (consumer, private)
            ),
            eq=True,
        )

        reason = (
            "flext_core does not publish "
            "flext_core._utilities._logging.stream.FlextUtilitiesLoggingStream"
        )
        tm.that(
            capsys.readouterr().out,
            has=f"{private}:{line}: {reason}",
        )
        tm.that(
            consumer.read_text(encoding="utf-8"),
            has="from flext_core import FlextConstants",
        )

    @classmethod
    def test_a_repeated_import_is_one_provider(cls, tmp_path: Path) -> None:
        """The same name of the same module never competes with itself.

        The object behind it lives in a dependency the project does not hold, so
        no native identity can be read; the import text alone settles it.
        """
        package = u.Tests.src_package(
            tmp_path,
            "repeated_pkg",
            pyproject="[project]\nname='repeated'\nversion='1.0.0'\n",
        )
        cls._lazy_init(package, {"r": "absent_dependency"})
        module = package / "consumer.py"
        source = "from repeated_pkg import r\nfrom repeated_pkg import r\n\nvalue = r\n"
        module.write_text(source, encoding="utf-8")

        normalized = cls._normalize(tmp_path, module, source)

        tm.that(normalized.count("import r"), eq=1)

    @classmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "source",
        [
            (
                "import sys\n\nif sys.argv:\n    from repeated_pkg import r\n\n"
                "from repeated_pkg import r\n\nvalue = r\n"
            ),
            (
                "import sys\n\nif sys.argv:\n    from repeated_pkg import r\n"
                "else:\n    from repeated_pkg import r\n\nvalue = r\n"
            ),
        ],
        ids=["branch-then-module", "both-branches"],
    )
    def test_an_import_in_one_branch_never_replaces_another(
        cls, tmp_path: Path, source: str
    ) -> None:
        """A name bound only on one path stays bound on the other one."""
        package = u.Tests.src_package(
            tmp_path,
            "repeated_pkg",
            pyproject="[project]\nname='repeated'\nversion='1.0.0'\n",
        )
        cls._lazy_init(package, {"r": "absent_dependency"})
        module = package / "consumer.py"
        module.write_text(source, encoding="utf-8")

        normalized = u.Infra.normalize_import_source(
            project_root=tmp_path, file_path=module, source=source
        )

        tm.that(tm.ok(normalized), eq=source)
