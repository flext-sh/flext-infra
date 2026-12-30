"""Consumers of a moved module follow it or refuse the move.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from tests import FlextInfraCli, FlextInfraRopeWorkspace, FlextInfraTestRunner, c, tm, u


class TestsFlextInfraRefactorModuleMoveConsumers:
    """Every spelling that reaches a moved export is rewired or refused."""

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_move_module_command_retargets_installed_entry_points(
        tmp_path: Path,
    ) -> None:
        """The project keeps each entry point's public name on the new module."""
        root, package, source, target = u.Tests.create_module_move_workspace(tmp_path)
        old, new = f"{package.name}._pieces.owned", f"{package.name}.relocated.owned"
        manifest = root / c.PYPROJECT_FILENAME
        entry_points = (
            "\n[project.entry-points.example]\n"
            '"{key}" = "{module}:DeclaredOwner"\n'
            "whole = '{module}'\n"
            'spaced = "{module} : DeclaredOwner"\n'
            '# was = "{key}:DeclaredOwner"\n'
            'neighbour = "{key}_other:run"\n'
        )
        declared = manifest.read_text(encoding=c.DEFAULT_ENCODING)
        manifest.write_text(
            declared + entry_points.format(key=old, module=old),
            encoding=c.DEFAULT_ENCODING,
        )
        tm.that(
            FlextInfraCli().main([
                "refactor",
                "move-module",
                "--repository-root",
                str(root),
                "--source-file",
                str(source.relative_to(root)),
                "--destination-file",
                str(target.relative_to(root)),
            ]),
            eq=0,
        )
        tm.that(
            manifest.read_text(encoding=c.DEFAULT_ENCODING),
            eq=declared + entry_points.format(key=old, module=new),
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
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
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "unrelated",
        [
            "import {route}\nNAME = {route}.__name__\n",
            "import {route}\n# DeclaredOwner lives elsewhere.\n",
            "import {root}\nfrom {route} import DeclaredOwner\nOwner = DeclaredOwner\n",
            "import {root}\nfrom {root} import other\nOwner = other.DeclaredOwner\n",
            "from {root} import other\nname = f'{{other.DeclaredOwner.__name__}}'\n",
        ],
    )
    def test_module_move_admits_a_package_import_that_never_reads_the_export(
        tmp_path: Path, unrelated: str
    ) -> None:
        """Holding the package, or reading another one, leaves the move free."""
        root, package, source, target = u.Tests.create_module_move_workspace(tmp_path)
        other = package / "other"
        other.mkdir()
        (other / c.Infra.INIT_PY).write_text(
            f"from {package.name}._pieces import DeclaredOwner\n",
            encoding=c.DEFAULT_ENCODING,
        )
        (package / "runtime.py").write_text(
            unrelated.format(root=package.name, route=f"{package.name}._pieces"),
            encoding=c.DEFAULT_ENCODING,
        )
        with FlextInfraRopeWorkspace.open_workspace(root) as workspace:
            planned = u.Infra.plan_module_move(
                workspace.rope_project,
                source,
                destination_file=target,
                inputs=u.Tests.module_move_inputs(workspace.rope_project),
            )
        tm.ok(planned)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "reading",
        [
            "import {route}\nOwner = {route}.DeclaredOwner\n",
            "import {route}\nOwner = getattr({route}, 'DeclaredOwner')\n",
            "import {root}\nOwner = {root}._pieces.DeclaredOwner\n",
            "import {route}\nholder = {route}\nOwner = holder.DeclaredOwner\n",
            "import {route}\nOwner = ({route}).DeclaredOwner\n",
            "import {route}\nname = f'{{{route}.DeclaredOwner.__name__}}:'\n",
            "import {route}\ndef f(held):\n    return held.DeclaredOwner\n",
            "import {route}\ndef f(x: 'list[{route}.DeclaredOwner]') -> None: ...\n",
            "def f() -> None:\n    import {route} as held\n    held.DeclaredOwner\n",
            "from {root} import _pieces\nOwner = _pieces.DeclaredOwner\n",
            "from . import _pieces\nOwner = _pieces.DeclaredOwner\n",
            "from ._pieces import DeclaredOwner\nOwner = DeclaredOwner\n",
            "from {route} import *\nOwner = DeclaredOwner\n",
        ],
    )
    def test_module_move_refuses_a_package_read_of_the_moved_export(
        tmp_path: Path, reading: str
    ) -> None:
        """A read that no edit can follow keeps the retired route: refuse it."""
        root, package, source, target = u.Tests.create_module_move_workspace(tmp_path)
        (package / "runtime.py").write_text(
            reading.format(root=package.name, route=f"{package.name}._pieces"),
            encoding=c.DEFAULT_ENCODING,
        )
        with FlextInfraRopeWorkspace.open_workspace(root) as workspace:
            refused = u.Infra.plan_module_move(
                workspace.rope_project,
                source,
                destination_file=target,
                inputs=u.Tests.module_move_inputs(workspace.rope_project),
            )
        tm.fail(refused, has="cannot prove how a consumer reads")

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_a_published_move_renews_the_module_inventory(tmp_path: Path) -> None:
        """After a refresh the session lists the new module and drops the old one."""
        root, _package, source, target = u.Tests.create_module_move_workspace(tmp_path)
        with FlextInfraRopeWorkspace.open_workspace(root) as workspace:
            project = workspace.rope_project
            planned = u.Infra.plan_module_move(
                project,
                source,
                destination_file=target,
                inputs=u.Tests.module_move_inputs(project),
            )
            tm.ok(u.Infra.publish_codegen_plans(root, tm.ok(planned)))
            workspace.refresh()
            listed = {Path(item.real_path) for item in project.get_python_files()}
        tm.that(listed, has=target, lacks=source)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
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
        tm.that(
            tm.not_none(effects[package / "consumer.py"]).decode(c.DEFAULT_ENCODING),
            has=f"from {package.name} import DeclaredOwner\n",
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_module_move_preserves_the_declared_member_owner(tmp_path: Path) -> None:
        """A workspace Rope move preserves the member's publication authority."""
        root, package, source, target = u.Tests.create_module_move_workspace(tmp_path)
        manifest = root / c.PYPROJECT_FILENAME
        old = f"{package.name}._pieces.owned"
        document = manifest.read_text(encoding=c.DEFAULT_ENCODING) + (
            f'\n[project.entry-points.example]\nmove = "{old}:DeclaredOwner"\n'
        )
        with FlextInfraRopeWorkspace.open_workspace(
            root,
            rope_repository_root=tmp_path,
        ) as workspace:
            project = workspace.rope_project
            declared = u.Infra.workspace_declared_sources(
                root,
                (),
                {source: project.source_text(source), manifest: document},
                source_project=project,
            )
            planned = tm.ok(
                u.Infra.plan_module_move(
                    project,
                    source,
                    destination_file=target,
                    inputs=(*u.Tests.module_move_inputs(project), declared),
                )
            )
        effects = u.Infra.codegen_compose_file_plans(
            (*declared, *planned), ordered=True
        )
        tm.that({plan.project for plan in effects}, eq={root})
        (plan,) = (effect for effect in effects if effect.path == manifest)
        tm.that(
            tm.not_none(plan.desired_content).decode(c.DEFAULT_ENCODING),
            has=f'move = "{package.name}.relocated.owned:DeclaredOwner"',
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_directory_module_move_keeps_the_member_publication_owner(
        tmp_path: Path,
    ) -> None:
        """A class move keeps both physical effects in its nested Git member."""
        root, _, source, target = u.Tests.create_module_move_workspace(tmp_path)
        target.parent.mkdir()
        with FlextInfraRopeWorkspace.open_workspace(
            root, rope_repository_root=tmp_path
        ) as workspace:
            project = workspace.rope_project
            plans = tm.ok(
                u.Infra.plan_module_move(
                    project,
                    source,
                    destination_directory=target.parent,
                    inputs=u.Tests.module_move_inputs(project),
                )
            )
        tm.that({plan.project for plan in plans}, eq={root})
        tm.ok(u.Infra.normalized_codegen_changes(plans))

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("class_only", "overlaid"), [(False, False), (True, False), (False, True)]
    )
    def test_module_move_refuses_two_project_owners(
        tmp_path: Path, *, class_only: bool, overlaid: bool
    ) -> None:
        """A one-project move cannot retire a source in a separate repository."""
        root, _, source, _ = u.Tests.create_module_move_workspace(tmp_path)
        other, package = u.Tests.create_lazy_init_workspace(
            tmp_path, project_name="flext-test-other", package_name="flext_test_other"
        )
        target = package / "relocated" / source.name
        target.parent.mkdir()
        mode = "class" if class_only else "resource"
        folders = tuple(
            str((member / c.Infra.DEFAULT_SRC_DIR).relative_to(tmp_path))
            for member in (root, other)
        )
        with FlextInfraRopeWorkspace.open_workspace(
            root, rope_repository_root=tmp_path
        ) as workspace:
            workspace.bind_candidate(
                declared_files=(), additional_source_folders=folders
            )
            project = workspace.rope_project
            inputs = u.Tests.module_move_inputs(project)
            if overlaid:
                declared = u.Infra.workspace_declared_sources(
                    tmp_path,
                    (),
                    {source: project.source_text(source), target: ""},
                    source_project=project,
                )
                inputs = (*inputs, declared)
            tm.fail(
                u.Infra.plan_module_move(
                    project,
                    source,
                    destination_file=None if class_only else target,
                    destination_directory=target.parent if class_only else None,
                    inputs=inputs,
                ),
                has=(
                    f"module {mode} move requires one owning project: "
                    f"{source} -> {target}"
                ),
            )
        tm.that(source.is_file(), eq=True)
        tm.that(target.exists(), eq=False)


__all__: list[str] = ["TestsFlextInfraRefactorModuleMoveConsumers"]
