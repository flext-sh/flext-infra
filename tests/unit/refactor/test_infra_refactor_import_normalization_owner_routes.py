"""Import-law engine: a consumer follows a name its initializer stops publishing.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import flext_infra
from flext_infra import config
from flext_infra.codemod.loop import FlextInfraCodemodLoopPhaseImportNormalization
from tests import c, tm, u
from tests.unit.refactor.import_normalization_support import (
    TestsFlextInfraRefactorImportNormalizationSupport,
)

if TYPE_CHECKING:
    from pathlib import Path


@flext_infra.FlextInfraTestRunner.nodes.mark.usefixtures("import_normalization_runtime")
class TestsFlextInfraRefactorImportNormalizationOwnerRoutes(
    TestsFlextInfraRefactorImportNormalizationSupport,
):
    """Planned initializers and consumer routes land in one mod candidate."""

    @flext_infra.FlextInfraTestRunner.nodes.fixture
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
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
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
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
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
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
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
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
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

        with flext_infra.FlextInfraTestRunner.nodes.raises(
            RuntimeError, match=rf"{generated}:1: generated source"
        ):
            FlextInfraCodemodLoopPhaseImportNormalization.apply_files(
                project, (consumer, generated)
            )

        tm.that(consumer.read_text(encoding="utf-8"), ne=source)
        tm.that(generated.read_text(encoding="utf-8"), eq=source)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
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
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            RuntimeError, match="flext_core does not publish"
        ):
            FlextInfraCodemodLoopPhaseImportNormalization.apply_files(
                project, (consumer, private)
            )

        tm.that(
            consumer.read_text(encoding="utf-8"),
            has="from flext_core import FlextConstants",
        )
