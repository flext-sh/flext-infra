"""Import-law engine: a consumer follows a name its initializer stops publishing.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import flext_infra
from flext_infra.codemod.loop import FlextInfraCodemodLoopPhaseImportNormalization
from tests import tm, u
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

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_the_lazy_loader_is_read_from_the_root(cls, tmp_path: Path) -> None:
        """An authored module takes ``lazy`` from the root, never by module path."""
        project, package = cls._project(tmp_path)
        u.Tests.provision_checkout(project)
        entry = package / "entry.py"
        entry.write_text(
            "from flext_core.lazy import lazy\n\n\n"
            "class DemoEntry:\n"
            "    @staticmethod\n"
            "    def load(name: str) -> object:\n"
            "        return lazy.load(name)\n\n\n"
            "__all__: list[str] = ['DemoEntry']\n",
            encoding="utf-8",
        )
        FlextInfraCodemodLoopPhaseImportNormalization.apply_files(project, (entry,))
        rewritten = entry.read_text(encoding="utf-8")
        tm.that(rewritten, has="from flext_core import lazy\n")
        tm.that(rewritten, lacks="flext_core.lazy")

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
    def test_test_tier_reads_a_project_subpackage_by_name(
        cls, foreign_reexport_checkout: tuple[Path, Path]
    ) -> None:
        """A test module binds the class, never the project's subpackage object."""
        project, consumer = foreign_reexport_checkout
        workers = consumer.parent / "workers"
        workers.mkdir()
        (workers / "worker.py").write_text(
            "class DemoWorker:\n"
            '    """Do the work."""\n\n'
            "    type Factory = type[DemoWorker]\n\n\n"
            "DemoFactory = DemoWorker.Factory\n\n"
            "__all__: list[str] = ['DemoFactory', 'DemoWorker']\n",
            encoding="utf-8",
        )
        cls._lazy_init(workers, {"DemoFactory": ".worker", "DemoWorker": ".worker"})
        tests = project / "tests"
        tests.mkdir(exist_ok=True)
        (tests / "__init__.py").write_text("", encoding="utf-8")
        reader = tests / "reader.py"
        reader.write_text(
            "from demo_pkg import workers\n\n\n"
            "class TestsReader:\n"
            "    WORKER = workers.DemoWorker\n"
            "    FACTORY = workers.DemoFactory\n\n\n"
            "__all__: list[str] = ['TestsReader']\n",
            encoding="utf-8",
        )
        FlextInfraCodemodLoopPhaseImportNormalization.apply_files(project, (reader,))

        tm.that(
            reader.read_text(encoding="utf-8"),
            has=[
                "from tests import DemoFactory, DemoWorker",
                "WORKER = DemoWorker",
                "FACTORY = DemoFactory",
            ],
            lacks="workers",
        )

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_direct_module_import_publishes_its_name_or_aborts(
        cls, foreign_reexport_checkout: tuple[Path, Path]
    ) -> None:
        """An undeclared name gains its publication; a private one is refused."""
        project, consumer = foreign_reexport_checkout
        workers = consumer.parent / "workers"
        workers.mkdir()
        provider = workers / "worker.py"
        provider.write_text(
            "class DemoWorker:\n"
            '    """Do the work."""\n\n\n'
            "class DemoShift:\n"
            '    """Name one shift."""\n\n\n'
            "class _Hidden:\n"
            '    """Stay private."""\n\n\n'
            "__all__: list[str] = ['DemoWorker']\n",
            encoding="utf-8",
        )
        cls._lazy_init(workers, {"DemoWorker": ".worker"})
        consumer.write_text(
            "from demo_pkg.workers.worker import DemoShift\n\n\n"
            "class DemoConsumer:\n"
            "    SHIFT = DemoShift\n\n\n"
            "__all__: list[str] = ['DemoConsumer']\n",
            encoding="utf-8",
        )
        phase = FlextInfraCodemodLoopPhaseImportNormalization
        for _ in range(2):
            phase.apply_files(project, (consumer,))

        tm.that(provider.read_text(encoding="utf-8"), has='"DemoShift"')
        tm.that(
            consumer.read_text(encoding="utf-8"),
            has="from demo_pkg.workers import DemoShift",
        )
        consumer.write_text(
            consumer
            .read_text(encoding="utf-8")
            .replace("demo_pkg.workers import", "demo_pkg.workers.worker import")
            .replace("DemoShift", "_Hidden"),
            encoding="utf-8",
        )
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            RuntimeError, match="_Hidden is private to demo_pkg.workers.worker"
        ):
            phase.apply_files(project, (consumer,))

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_generator_owned_tree_is_never_rewritten(
        cls, foreign_reexport_checkout: tuple[Path, Path]
    ) -> None:
        """Compiled ``protos`` keep their bytes as consumer and as provider."""
        project, consumer = foreign_reexport_checkout
        protos = consumer.parent / "protos"
        protos.mkdir()
        (protos / "__init__.py").write_text("", encoding="utf-8")
        compiled = protos / "demo_pb2.py"
        source = (
            "from demo_pkg import FlextConstants\n\n\n"
            "class DemoMessage:\n"
            "    BASE = FlextConstants\n"
        )
        compiled.write_text(source, encoding="utf-8")
        consumer.write_text(
            "from demo_pkg.protos.demo_pb2 import DemoMessage\n\n\n"
            "class DemoConsumer:\n"
            "    MESSAGE = DemoMessage\n\n\n"
            "__all__: list[str] = ['DemoConsumer']\n",
            encoding="utf-8",
        )
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            RuntimeError,
            match=r"demo_pb2 is generated and does not publish DemoMessage",
        ):
            FlextInfraCodemodLoopPhaseImportNormalization.apply_files(
                project, (compiled, consumer)
            )
        tm.that(compiled.read_text(encoding="utf-8"), eq=source)

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_undeclared_publication_is_reported_after_the_repairs(
        cls, foreign_reexport_checkout: tuple[Path, Path]
    ) -> None:
        """A published name without a source is a finding, never a crash."""
        project, consumer = foreign_reexport_checkout
        workers = consumer.parent / "workers"
        workers.mkdir()
        (workers / "base.py").write_text('"""Declare nothing."""\n', encoding="utf-8")
        (workers / "worker.py").write_text(
            "from demo_pkg.workers.base import DemoWorker\n\n"
            "__all__: list[str] = ['DemoWorker']\n",
            encoding="utf-8",
        )
        cls._lazy_init(workers, {"DemoWorker": ".worker"})
        reader = consumer.with_name("reader.py")
        reader.write_text(
            "from demo_pkg.workers import DemoWorker\n\n\n"
            "class DemoReader:\n"
            "    WORKER = DemoWorker\n\n\n"
            "__all__: list[str] = ['DemoReader']\n",
            encoding="utf-8",
        )
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            RuntimeError,
            match=r"reader\.py: .*workers\.base does not declare DemoWorker",
        ):
            FlextInfraCodemodLoopPhaseImportNormalization.apply_files(
                project, (consumer, reader)
            )
        tm.that(
            consumer.read_text(encoding="utf-8"),
            has="from flext_core import FlextConstants",
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_unroutable_import_aborts_after_its_siblings_are_repaired(
        foreign_reexport_checkout: tuple[Path, Path],
    ) -> None:
        """A repair in the same batch never hides an import without a route."""
        project, consumer = foreign_reexport_checkout
        private = consumer.with_name("private_reader.py")
        private.write_text(
            "from flext_core._utilities._logging.stream import (\n"
            "    FlextUtilitiesLoggingStream,\n"
            ")\n\n\n"
            "class PrivateReader:\n"
            "    BASE = FlextUtilitiesLoggingStream\n\n\n"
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
