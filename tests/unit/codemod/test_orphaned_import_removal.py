"""An import that lost its last use leaves a module that still parses.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from tests import FlextInfraTestRunner, tm, u


class TestsFlextInfraOrphanedImportRemoval:
    """Each block keeps its layout after its orphaned imports are gone."""

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("block", "expected"),
        [
            FlextInfraTestRunner.nodes.param(
                "if TYPE_CHECKING:\n    from decimal import Decimal\n",
                "if TYPE_CHECKING:\n    pass\n",
                id="only-statement",
            ),
            FlextInfraTestRunner.nodes.param(
                "if TYPE_CHECKING:\n"
                "    # typing only\n"
                "    from decimal import (\n"
                "        Decimal,\n"
                "    )\n"
                "    import decimal\n",
                "if TYPE_CHECKING:\n    # typing only\n    pass\n",
                id="every-statement-under-a-comment",
            ),
            FlextInfraTestRunner.nodes.param(
                "if TYPE_CHECKING:\n    from decimal import Context, Decimal\n",
                "if TYPE_CHECKING:\n    from decimal import Context\n",
                id="one-of-two-names",
            ),
            FlextInfraTestRunner.nodes.param(
                "if TYPE_CHECKING:\n"
                "    from decimal import Decimal\n"
                "    from decimal import Context\n",
                "if TYPE_CHECKING:\n    from decimal import Context\n",
                id="one-of-two-statements",
            ),
        ],
    )
    def test_a_block_keeps_a_statement_and_its_indentation(
        tmp_path: Path, block: str, expected: str
    ) -> None:
        """Only the orphaned names leave, wherever their import stands."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        path = package / "consumer.py"
        head = "from typing import TYPE_CHECKING\n\n"
        kept = "\n\ndef kept(value: 'Context') -> None: ...\n"
        used = "\n\ndef used(value: 'Decimal') -> 'decimal.Decimal': ...\n"
        original = f"{head}{block}{kept}{used}"
        tm.ok(u.Cli.atomic_write_text_file(path, original))
        with u.Infra.open_project(root, project_roots=(root,)) as project:
            result = u.Infra.remove_orphaned_imports(
                project,
                u.Infra.file_resource_at(project, path),
                original,
                f"{head}{block}{kept}",
            )
        tm.that(result, eq=f"{head}{expected}{kept}")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("line", "expected"),
        [
            FlextInfraTestRunner.nodes.param(
                "from decimal import Decimal; X = 1\n", "X = 1\n", id="before-code"
            ),
            FlextInfraTestRunner.nodes.param(
                "X = 1; from decimal import Decimal\n", "X = 1\n", id="after-code"
            ),
            FlextInfraTestRunner.nodes.param(
                "from decimal import Context, Decimal; X = 1\n",
                "from decimal import Context; X = 1\n",
                id="one-of-two-names",
            ),
        ],
    )
    def test_the_other_statements_of_an_import_line_stay(
        tmp_path: Path, line: str, expected: str
    ) -> None:
        """An orphaned import leaves without the statements beside it."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        path = package / "consumer.py"
        kept = "\n\ndef kept(value: 'Context') -> None: ...\n"
        used = "\n\ndef used(value: 'Decimal') -> None: ...\n"
        original = f"{line}{kept}{used}"
        tm.ok(u.Cli.atomic_write_text_file(path, original))
        with u.Infra.open_project(root, project_roots=(root,)) as project:
            result = u.Infra.remove_orphaned_imports(
                project,
                u.Infra.file_resource_at(project, path),
                original,
                f"{line}{kept}",
            )
        tm.that(result, eq=f"{expected}{kept}")


__all__: list[str] = []
