"""One native scanner selection preserves lexical ownership and collisions.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra.codemod import FlextInfraModGateEngine
from tests import c, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraModScanSelection:
    """Exercise actual native findings through the public scanner boundary."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_native_selection_respects_binding_and_collision(
        mod_workspace: Path,
    ) -> None:
        """Report each project's competing selection from one native capture."""
        cases = [
            (
                (
                    "from flext_infra.codemod.batch_gates import "
                    "FlextInfraModGateEngine as Engine\n"
                    "Engine.scan(root, fix=False, rule_ids=rules)\n"
                ),
                0,
            ),
            (
                (
                    "import flext_infra.codemod.batch_gates as native\n"
                    "native.FlextInfraModGateEngine.scan(root, fix=False, plan=plan)\n"
                ),
                0,
            ),
            (
                (
                    "from flext_infra.codemod.batch_gates import "
                    "FlextInfraModGateEngine as Engine\n"
                    "def use(Engine):\n"
                    "    Engine.scan(root, fix=False, rule_ids=rules)\n"
                ),
                0,
            ),
            (
                (
                    "from flext_infra.codemod.batch_gates import "
                    "FlextInfraModGateEngine as Engine\n"
                    "original = Engine\nEngine = independent\n"
                    "Engine.scan(root, fix=False, rule_ids=rules)\n"
                    "Engine = original\n"
                ),
                0,
            ),
            (
                (
                    "from flext_infra.codemod.batch_gates import "
                    "FlextInfraModGateEngine as Engine\n"
                    "Engine.scan(root, fix=False, selection=other(rule_ids=rules))\n"
                ),
                0,
            ),
            (
                (
                    "from flext_infra.codemod.batch_gates import "
                    "FlextInfraModGateEngine as Engine\n"
                    "Engine.scan(root, fix=False, rule_ids=rules, plan=plan)\n"
                ),
                1,
            ),
            (
                (
                    "from flext_infra.codemod.batch_gates import "
                    "FlextInfraModGateEngine as Engine\n"
                    "Engine.scan(root, fix=False, plan=plan, selection=plan)\n"
                ),
                1,
            ),
        ]
        projects = tuple(
            u.Tests.mk_project(
                mod_workspace,
                f"consumer-{index}",
                pyproject=(
                    f'[project]\nname = "consumer-{index}"\nversion = "0.1.0"\n'
                    "dependencies = []\n"
                ),
                with_src=True,
            )
            for index in range(len(cases))
        )
        for project, (source, _conflicts) in zip(projects, cases, strict=True):
            u.Tests.initialize_git_repo(project)
            (project / "consumer.py").write_text(source, encoding="utf-8")
        u.Tests.declare_workspace_projects(
            mod_workspace, tuple(project.name for project in projects)
        )
        rules = ("mod-scan-selection-conflict",)
        report = tm.ok(
            FlextInfraModGateEngine.scan(mod_workspace, fix=False, selection=rules)
        )
        for project, (_source, conflicts) in zip(projects, cases, strict=True):
            entries = tuple(
                entry for entry in report.entries if entry.repository == project.name
            )
            tm.that(sum(entry.actionable for entry in entries), eq=0)
            tm.that(sum(entry.rule_id == rules[0] for entry in entries), eq=conflicts)
            tm.that(len(entries), eq=conflicts)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("statement", "expected"),
        [
            ("del sys.path[0]", True),
            ("del sys.path[:]", True),
            ("del items[sys.path[0]]", False),
        ],
    )
    def test_native_sys_path_deletion_targets(
        mod_workspace: Path, statement: str, *, expected: bool
    ) -> None:
        """Report deletion targets while preserving a read used as an index."""
        rule_id = "ban-sys-path-mutation"
        source = f"{statement}\n"
        consumer = mod_workspace / "consumer.py"
        tm.ok(u.Cli.atomic_write_text_file(consumer, source))
        report = tm.ok(
            FlextInfraModGateEngine.scan(
                mod_workspace,
                fix=False,
                selection=(rule_id,),
                source_files=(consumer,),
            )
        )
        tm.that(
            tuple((entry.rule_id, entry.text) for entry in report.entries),
            eq=((rule_id, statement),) if expected else (),
        )
        tm.that(consumer.read_text(encoding=c.DEFAULT_ENCODING), eq=source)
