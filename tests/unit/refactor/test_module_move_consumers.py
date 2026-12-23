"""Consumers of a moved module follow it or refuse the move.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra.workspace import FlextInfraRopeWorkspace
from tests import c, tm, u


class TestsFlextInfraRefactorModuleMoveConsumers:
    """Every spelling that reaches a moved export is rewired or refused."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_module_move_rewires_package_imports_inside_blocks(tmp_path: Path) -> None:
        """A typing or local import of the package follows the moved class."""
        root, package, source, target = u.Tests.create_module_move_workspace(tmp_path)
        consumer = package / "blocks.py"
        consumer.write_text(
            "from __future__ import annotations\n"
            "from typing import TYPE_CHECKING\n"
            "if TYPE_CHECKING:\n"
            f"    from {package.name}._pieces import (\n"
            "        DeclaredOwner,\n"
            "        kept,\n"
            "    )\n"
            "def build() -> type[DeclaredOwner]:\n"
            f"    from {package.name}._pieces import DeclaredOwner as Owner\n"
            "    return Owner\n",
            encoding=c.DEFAULT_ENCODING,
        )
        source.with_name("kept.py").write_text("", encoding=c.DEFAULT_ENCODING)
        with FlextInfraRopeWorkspace.open_workspace(root) as workspace:
            planned = u.Infra.plan_module_move(
                workspace.rope_project,
                source,
                destination_file=target,
                inputs=u.Tests.module_move_inputs(workspace.rope_project),
            )
        effects = {plan.path: plan.desired_content for plan in tm.ok(planned)}
        tm.that(
            tm.not_none(effects[consumer]).decode(c.DEFAULT_ENCODING),
            eq=(
                "from __future__ import annotations\n"
                "from typing import TYPE_CHECKING\n"
                "if TYPE_CHECKING:\n"
                f"    from {package.name}._pieces import kept\n"
                f"    from {package.name}.relocated import DeclaredOwner\n"
                "def build() -> type[DeclaredOwner]:\n"
                f"    from {package.name}.relocated import DeclaredOwner as Owner\n"
                "    return Owner\n"
            ),
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_module_move_refuses_only_package_reads_of_the_moved_export(
        tmp_path: Path,
    ) -> None:
        """Importing the package blocks a move only when it reads the export."""
        root, package, source, target = u.Tests.create_module_move_workspace(tmp_path)
        consumer = package / "runtime.py"
        route = f"{package.name}._pieces"
        unrelated = f"import {route}\nNAME = {route}.__name__\n"
        consumer.write_text(unrelated, encoding=c.DEFAULT_ENCODING)
        with FlextInfraRopeWorkspace.open_workspace(root) as workspace:
            planned = u.Infra.plan_module_move(
                workspace.rope_project,
                source,
                destination_file=target,
                inputs=u.Tests.module_move_inputs(workspace.rope_project),
            )
        tm.that([plan.path for plan in tm.ok(planned)], lacks=consumer)
        for reading in (
            f"import {route}\nOwner = {route}.DeclaredOwner\n",
            f"import {route}\nOwner = getattr({route}, 'DeclaredOwner')\n",
        ):
            consumer.write_text(reading, encoding=c.DEFAULT_ENCODING)
            with FlextInfraRopeWorkspace.open_workspace(root) as workspace:
                refused = u.Infra.plan_module_move(
                    workspace.rope_project,
                    source,
                    destination_file=target,
                    inputs=u.Tests.module_move_inputs(workspace.rope_project),
                )
            tm.fail(refused, has="barrel attribute consumer")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("old_name_taken", "new_name_taken"),
        [(True, False), (False, True), (True, True)],
    )
    def test_module_move_steps_through_a_free_name(
        tmp_path: Path, *, old_name_taken: bool, new_name_taken: bool
    ) -> None:
        """A neighbour with either name changes the route, never the result."""
        root, package, source, _same = u.Tests.create_module_move_workspace(tmp_path)
        target = package / "declared.py"
        taken = {
            target.with_name(source.name): old_name_taken,
            source.with_name(target.name): new_name_taken,
        }
        neighbours = [path for path, present in taken.items() if present]
        for path in neighbours:
            path.write_text("NEIGHBOUR = 1\n", encoding=c.DEFAULT_ENCODING)
        with FlextInfraRopeWorkspace.open_workspace(root) as workspace:
            planned = u.Infra.plan_module_move(
                workspace.rope_project,
                source,
                destination_file=target,
                inputs=u.Tests.module_move_inputs(workspace.rope_project),
            )
        if len(neighbours) == len(taken):
            tm.fail(planned, has="no free intermediate")
            return
        effects = {plan.path: plan.desired_content for plan in tm.ok(planned)}
        tm.that(
            tm.not_none(effects[target]).decode(c.DEFAULT_ENCODING),
            has="class DeclaredOwner",
        )
        tm.that(effects[source], none=True)
        tm.that(list(effects), lacks=neighbours[0])


__all__: list[str] = ["TestsFlextInfraRefactorModuleMoveConsumers"]
