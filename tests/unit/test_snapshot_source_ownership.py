"""Source ownership and authenticated reads across nested workspace members.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra.codemod import FlextInfraCodemodSemanticApply
from flext_infra.codemod.loop import FlextInfraCodemodLoopPhaseAccessorRename
from tests import c, tm, u


class TestsFlextInfraSnapshotSourceOwnership:
    """Member ordering never changes the nearest real source owner."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "reverse_members", [False, True]
    )
    def test_nested_and_equal_depth_members_keep_authenticated_sources(
        tmp_path: Path, *, reverse_members: bool
    ) -> None:
        """The same file remains owned and authenticated under either ordering."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        owners = (root, package / "alpha", package / "bravo", package / "alpha/nested")
        for owner in owners:
            owner.mkdir(parents=True, exist_ok=True)
            (owner / "owned.py").write_text(
                f"OWNER = {owner.name!r}\n", encoding=c.DEFAULT_ENCODING
            )
        members = tuple(reversed(owners)) if reverse_members else owners
        with u.Infra.workspace_snapshot(root, members) as snapshot:
            for owner in owners:
                path = owner / "owned.py"
                original = tm.ok(
                    u.Cli.atomic_read_binary_file_state(path, required=True)
                )
                captured = u.Infra.workspace_source(snapshot, path)
                tm.that(captured.member, eq=owner.resolve())
                tm.that(captured.state, eq=original)
                tm.that(captured.text.encode(c.DEFAULT_ENCODING), eq=original.content)
                tm.that(u.Infra.workspace_source(snapshot, path) is captured, eq=True)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_source_outside_declared_members_remains_refused(tmp_path: Path) -> None:
        """An existing file outside the elected members never acquires an owner."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        outside = root / "outside.py"
        outside.write_text("VALUE = 'outside'\n", encoding=c.DEFAULT_ENCODING)
        with u.Infra.workspace_snapshot(root, (package,)) as snapshot:
            with flext_infra.FlextInfraTestRunner.nodes.raises(
                ValueError, match="outside every member"
            ):
                u.Infra.workspace_source(snapshot, outside)
            tm.fail(outside in snapshot.sources)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_mod_planning_reads_candidate_with_original_witness(tmp_path: Path) -> None:
        """MOD queries share proposed bytes while retaining the physical witness."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        source = package / c.Infra.INIT_PY
        physical = "VALUE = 'physical'\n"
        proposed = "VALUE = 'candidate'\n"
        source.write_text(physical, encoding=c.DEFAULT_ENCODING)
        original = tm.ok(u.Cli.atomic_read_binary_file_state(source, required=True))
        seed = tm.ok(FlextInfraCodemodSemanticApply.build_source_plan(root))
        with FlextInfraCodemodSemanticApply.planning_workspace(
            root, seed, {source: proposed}
        ) as workspace:
            captured = u.Infra.workspace_source(workspace.snapshot, source)
            tm.that(workspace.source(source), eq=proposed)
            tm.that(captured.text, eq=proposed)
            tm.that(captured.state, eq=original)
            tm.that(captured.member, eq=root)
            tm.ok(u.Cli.atomic_verify_binary_file_states((original,)))
        tm.ok(u.Cli.atomic_verify_binary_file_states((original,)))

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_accessor_planning_retains_exports_and_restores_view(
        tmp_path: Path,
    ) -> None:
        """Accessor plans retain inherited exports and restore borrowed views."""
        rule = FlextInfraCodemodLoopPhaseAccessorRename.automated_rules()[0]
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name=rule.origin.replace("_", "-"),
            package_name=rule.origin,
        )
        initializer = package / c.Infra.INIT_PY
        provider = package / "legacy.py"
        consumer = package / "consumer.py"
        provider_source = f"def {rule.source_name}(flag):\n    return flag\n"
        physical_consumer = "VALUE = 'physical'\n"
        provider.write_text(provider_source, encoding=c.DEFAULT_ENCODING)
        consumer.write_text(physical_consumer, encoding=c.DEFAULT_ENCODING)
        planned_initializer = f"from .legacy import {rule.source_name}\n"
        originals = tuple(
            tm.ok(u.Cli.atomic_read_binary_file_state(path, required=True))
            for path in (initializer, provider, consumer)
        )
        sources = {
            provider: provider_source,
            consumer: (
                f"from {rule.origin} import {rule.source_name}\n"
                f"VALUE = {rule.source_name}(True)\n"
            ),
        }
        frozen = dict(sources)
        with FlextInfraCodemodSemanticApply.planning_workspace(
            root,
            tm.ok(FlextInfraCodemodSemanticApply.build_source_plan(root)),
            {initializer: planned_initializer},
        ) as workspace:
            phase = FlextInfraCodemodLoopPhaseAccessorRename(workspace.rope_project)
            edits = {
                edit.file_path: edit
                for edit in tm.ok(phase.plan_edits(root, workspace, sources))
            }
            tm.that(set(edits), eq={provider, consumer})
            for path, source in sources.items():
                tm.that(edits[path].original_source, eq=source)
                tm.that(
                    edits[path].updated_source,
                    eq=source.replace(rule.source_name, rule.replacement_name),
                )
            tm.that(sources, eq=frozen)
            tm.that(workspace.source(initializer), eq=planned_initializer)
            tm.that(workspace.source(consumer), eq=physical_consumer)
            tm.ok(u.Cli.atomic_verify_binary_file_states(originals))
            expression = next(
                entry
                for entry in phase.migration_rules()
                if entry.operation == "normalize-field"
            )
            with flext_infra.FlextInfraTestRunner.nodes.raises(
                ValueError, match="accessor receiver"
            ):
                phase.plan_edits(
                    root,
                    workspace,
                    {
                        consumer: (
                            "def unresolved(value):\n"
                            f"    return value.{expression.source_name}\n"
                        ),
                    },
                )
            tm.that(workspace.source(initializer), eq=planned_initializer)
            tm.that(workspace.source(provider), eq=provider_source)
            tm.that(workspace.source(consumer), eq=physical_consumer)
            tm.ok(u.Cli.atomic_verify_binary_file_states(originals))
        tm.ok(u.Cli.atomic_verify_binary_file_states(originals))
