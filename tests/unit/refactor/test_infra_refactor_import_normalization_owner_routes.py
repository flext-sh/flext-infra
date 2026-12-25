"""Import-law engine: a consumer follows a name its initializer stops publishing.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from tests import (
    FlextInfraCodemodLoopPhaseImportNormalization,
    FlextInfraTestRunner,
    c,
    config,
    m,
    p,
    tm,
    u,
)
from tests.unit.refactor import TestsFlextInfraRefactorImportNormalizationSupport

if TYPE_CHECKING:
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
        cls, tmp_path: Path, monkeypatch: FlextInfraTestRunner.nodes.MonkeyPatch
    ) -> None:
        """A subpackage of another project names what its root must publish."""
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

        refused = u.Infra.normalize_import_source(
            project_root=project,
            file_path=consumer,
            source=(
                "from __future__ import annotations\n\n"
                "from supplier_pkg.tools import Runner\n\n\n"
                "class Consumer(Runner):\n    pass\n\n\n"
                "__all__: list[str] = ['Consumer']\n"
            ),
        )

        reason = "supplier_pkg does not publish supplier_pkg.tools.Runner"
        tm.fail(refused, has=f"{consumer}:3: {reason}")
        for form in c.Infra.PUBLICATION_FORMS:
            tm.fail(refused, has=form)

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
        cls, tmp_path: Path, module: str, name: str, *, routed: bool
    ) -> None:
        """A public package publishes the very object, or the import is refused."""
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
            tm.fail(planned, has="have no lazy package route")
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
        ("provider", "module", "name", "served"),
        [
            ("demo_pkg.tools._impl", "worker", "Worker", "demo_pkg.tools"),
            ("demo_pkg.tools._impl", "worker", "Hidden", ""),
            ("flext_core", "constants", "FlextConstants", "flext_core"),
            ("lxml", "etree", "XML", ""),
        ],
        ids=["public", "private-only", "another-distribution", "compiled"],
    )
    def test_module_object_a_module_republishes_is_followed_to_its_source(
        cls, tmp_path: Path, provider: str, module: str, name: str, served: str
    ) -> None:
        """A published module object is read as its source module, or refused."""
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

        planned = u.Infra.normalize_import_source(
            project_root=project,
            file_path=consumer,
            source=(
                "from __future__ import annotations\n\n"
                f"from demo_pkg.board import {module}\n\n\n"
                f"def test_demo() -> None:\n    {module}.{name}()\n"
            ),
        )

        if not served:
            reason = f"demo_pkg does not publish demo_pkg.board.{module}.{name}"
            tm.fail(planned, has=f"{consumer}:7: {reason}")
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
        foreign_reexport_checkout: tuple[Path, Path], tree: str
    ) -> None:
        """Its authored twin is repaired; a generated source is only reported."""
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
        ("statement", "read"),
        [
            (
                (
                    "from flext_core._utilities._logging.stream import (\n"
                    "    FlextUtilitiesLoggingStream,\n"
                    ")\n"
                ),
                "FlextUtilitiesLoggingStream",
            ),
            (
                "from flext_core._utilities._logging import stream\n",
                "stream.FlextUtilitiesLoggingStream",
            ),
        ],
    )
    def test_unroutable_import_aborts_after_its_siblings_are_repaired(
        foreign_reexport_checkout: tuple[Path, Path], statement: str, read: str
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
        with FlextInfraTestRunner.nodes.raises(
            RuntimeError, match="flext_core does not publish"
        ):
            FlextInfraCodemodLoopPhaseImportNormalization.apply_files(
                project, (consumer, private)
            )

        tm.that(
            consumer.read_text(encoding="utf-8"),
            has="from flext_core import FlextConstants",
        )

    @classmethod
    def _plan_without_provider(
        cls, tmp_path: Path, *, retired: bool
    ) -> tuple[Path, p.Result[tuple[p.Infra.CodegenFilePlan, ...]]]:
        """Plan a consumer whose class is declared in a module left out of scope.

        Returns:
            The consumer path and the planning outcome.

        """
        project, package = cls._project(tmp_path)
        services = package / "services"
        provider = services / "runner.py"
        provider.write_text(
            "class DemoRunner:\n    pass\n\n\n__all__: list[str] = ['DemoRunner']\n",
            encoding="utf-8",
        )
        (services / "surface.py").write_text(
            "from demo_pkg.services.runner import DemoRunner\n\n"
            "__all__: list[str] = ['DemoRunner']\n",
            encoding="utf-8",
        )
        cls._lazy_init(services, {"DemoRunner": ".surface"})
        consumer = package / "consumer.py"
        consumer.write_text(
            "from demo_pkg.services.surface import DemoRunner\n\n\n"
            "class DemoConsumer:\n    RUNNER = DemoRunner\n\n\n"
            "__all__: list[str] = ['DemoConsumer']\n",
            encoding="utf-8",
        )
        return consumer, cls._plan_without(project, provider, retired=retired)

    @staticmethod
    def _plan_without(
        project: Path, unplanned: Path, *, retired: bool = False
    ) -> p.Result[tuple[p.Infra.CodegenFilePlan, ...]]:
        """Plan every module of a project except one, as a quarantine does.

        Returns:
            The planning outcome.

        """
        with u.Infra.workspace_snapshot(project, (project,)) as snapshot:
            captured = u.Infra.workspace_sources(snapshot)
            tombstone = m.Infra.CodegenFilePlan(
                project=project,
                path=unplanned,
                before=captured[unplanned].state,
                desired_content=None,
                desired_mode=None,
            )
            return u.Infra.plan_import_normalization(
                project,
                tuple(captured),
                sources={
                    path: entry.text
                    for path, entry in captured.items()
                    if path != unplanned
                },
                declared_files=(tombstone,) if retired else (),
                snapshot=snapshot,
            )

    @classmethod
    def _bridged_provider(cls, tmp_path: Path, source: str) -> tuple[Path, Path, Path]:
        """Build a utilities facade that loads ``source`` through a bridge module.

        Returns:
            The project, the bridge between both, and the provider.

        """
        project, package = cls._project(tmp_path)
        bridge = package / "bridge.py"
        provider = package / "provider.py"
        provider.write_text(source, encoding="utf-8")
        bridge.write_text(
            "from demo_pkg.provider import DemoProvider\n\n\n"
            "class DemoBridge(DemoProvider):\n    pass\n\n\n"
            "__all__: list[str] = ['DemoBridge']\n",
            encoding="utf-8",
        )
        (package / "utilities.py").write_text(
            "from flext_cli import u\n\n"
            "from demo_pkg.bridge import DemoBridge\n\n\n"
            "class DemoUtilities(DemoBridge):\n    pass\n\n\n"
            "__all__: list[str] = ['DemoUtilities', 'u']\n",
            encoding="utf-8",
        )
        return project, bridge, provider

    def test_route_through_an_unplanned_module_closes_no_cycle(
        self, tmp_path: Path
    ) -> None:
        """A facade reached only through a quarantined module stays a dependency."""
        project, bridge, provider = self._bridged_provider(
            tmp_path,
            "from flext_cli import u\n\n\n"
            "class DemoProvider:\n    TOOLS = u\n\n\n"
            "__all__: list[str] = ['DemoProvider']\n",
        )

        plans = tm.ok(self._plan_without(project, bridge))

        rewritten = {
            plan.path: tm.not_none(plan.desired_content).decode(c.DEFAULT_ENCODING)
            for plan in plans
        }
        tm.that(rewritten.get(provider, "kept"), eq="kept")

    def test_existing_cycle_stops_only_the_modules_it_plans(
        self, tmp_path: Path
    ) -> None:
        """A quarantined module's own cycle never stops the other modules."""
        project, bridge, provider = self._bridged_provider(
            tmp_path,
            "import demo_pkg.bridge\n\n\n"
            "class DemoProvider:\n    BRIDGE = demo_pkg.bridge.__name__\n\n\n"
            "__all__: list[str] = ['DemoProvider']\n",
        )

        plans = tm.ok(self._plan_without(project, bridge))

        tm.that(bridge in {plan.path for plan in plans}, eq=False)
        # With both of its modules planned, the same cycle is refused.
        tm.fail(
            self._plan_without(project, provider.with_name("models.py")),
            has="runtime dependency cycles",
        )

    def test_unplanned_module_without_a_name_is_left_out(self, tmp_path: Path) -> None:
        """A quarantined file that no import can name never stops the others."""
        project, _package = self._project(tmp_path)
        # A root file belongs to no package, and here to no declared project.
        (project / c.PYPROJECT_FILENAME).unlink()
        script = project / "tool.py"
        script.write_text("VALUE = 1\n", encoding="utf-8")

        tm.ok(self._plan_without(project, script))

    def test_unplanned_provider_still_declares_its_names(self, tmp_path: Path) -> None:
        """A quarantined module is read by its consumers and never planned."""
        consumer, planned = self._plan_without_provider(tmp_path, retired=False)

        plans = tm.ok(planned)
        tm.that([plan.path for plan in plans], eq=[consumer])
        tm.that(
            tm.not_none(plans[0].desired_content).decode(c.DEFAULT_ENCODING),
            has="from demo_pkg.services import DemoRunner",
        )

    def test_retired_provider_declares_nothing(self, tmp_path: Path) -> None:
        """A module this run retires is absent, even while its file exists."""
        with FlextInfraTestRunner.nodes.raises(
            ValueError,
            match=r"Missing declared public import: demo_pkg\.services\.runner\.",
        ):
            _ = self._plan_without_provider(tmp_path, retired=True)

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
