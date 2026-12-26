"""Module-move fixture test utilities for flext-infra.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from flext_infra import u
from tests import c, p, tm
from tests._utilities import TestsFlextInfraUtilitiesCodegen


class TestsFlextInfraUtilitiesModuleMoves:
    """Published owner, its consumer and the inputs a module move plans from."""

    @staticmethod
    def create_module_move_workspace(tmp_path: Path) -> tuple[Path, Path, Path, Path]:
        """Declare a real published owner and a consumer of its behavior.

        Returns:
            The repository, package, original source and declared destination.

        """
        root, package = TestsFlextInfraUtilitiesCodegen.create_lazy_init_workspace(
            tmp_path
        )
        implementation = package / "_pieces"
        implementation.mkdir()
        (implementation / c.Infra.INIT_PY).write_text(
            '"""Original implementation package."""\n'
            "from .owned import DeclaredOwner\n\n"
            "__all__ = ('DeclaredOwner',)\n",
            encoding=c.DEFAULT_ENCODING,
        )
        source = implementation / "owned.py"
        source.write_text(
            '"""Published text normalization owner."""\n'
            "from __future__ import annotations\n\n"
            "class DeclaredOwner:\n"
            "    @staticmethod\n"
            "    def normalize(value: str) -> str:\n"
            "        return value.strip().upper()\n\n"
            "__all__ = ('DeclaredOwner',)\n",
            encoding=c.DEFAULT_ENCODING,
        )
        (package / "consumer.py").write_text(
            f"from {package.name}._pieces import DeclaredOwner\n\n"
            "class Consumer:\n"
            "    Owner = DeclaredOwner\n\n"
            "    @staticmethod\n"
            "    def normalize(value: str) -> str:\n"
            "        return Consumer.Owner.normalize(value)\n\n"
            "__all__ = ('Consumer',)\n",
            encoding=c.DEFAULT_ENCODING,
        )
        tm.that(TestsFlextInfraUtilitiesCodegen.run_lazy_init(root), eq=0)
        return root, package, source, package / "relocated" / "owned.py"

    @staticmethod
    def module_move_inputs(
        project: p.Infra.RopeProject,
    ) -> tuple[Mapping[Path, str], tuple[p.Cli.AtomicFileState, ...]]:
        """Capture the actual public planner inputs once through atomic reads.

        Returns:
            Captured source text and the original physical file states.

        """
        states = tuple(
            tm.ok(
                u.Cli.atomic_read_binary_file_state(
                    resource.real_path,
                    required=True,
                ),
            )
            for resource in project.get_python_files()
        )
        return (
            {
                state.path: tm.not_none(state.content).decode(c.DEFAULT_ENCODING)
                for state in states
            },
            states,
        )


__all__: list[str] = ["TestsFlextInfraUtilitiesModuleMoves"]
