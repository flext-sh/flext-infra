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
