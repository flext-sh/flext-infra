"""Removed model accessors migrate consumers of the real published models.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT.
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from tests import (
    FlextInfraAccessorMigrationOrchestrator,
    FlextInfraCodemodLoopPhaseAccessorRename,
    FlextInfraTestRunner,
    c,
    infra,
    m,
    tm,
    u,
)

pytestmark = FlextInfraTestRunner.nodes.mark.slow

if TYPE_CHECKING:
    from pathlib import Path


_FIELD_RULES = tuple(
    rule
    for rule in FlextInfraAccessorMigrationOrchestrator.migration_rules()
    if rule.operation == "normalize-field"
)
_ACCESSES = tuple(f"value.{rule.source_name}" for rule in _FIELD_RULES)
_MIGRATED = tuple(
    f"{rule.replacement_name}(value.{rule.field})" for rule in _FIELD_RULES
)


def _declaring_names() -> tuple[str, ...]:
    """Return the public name of the model that declares each removed accessor."""
    return tuple(
        tm.not_none(rule.declaring_class).rsplit(".", maxsplit=1)[1]
        for rule in _FIELD_RULES
    )


def _consumer_source(reads: tuple[str, ...], imports: str) -> str:
    """Return a consumer that reads every declared accessor through ``reads``."""
    source = f"from flext_infra import {imports}\n\n\n"
    for index, (rule, declaring, read) in enumerate(
        zip(_FIELD_RULES, _declaring_names(), reads, strict=True)
    ):
        source += (
            f"def migrated_{index}(value: m.Infra.{declaring}):\n"
            f"    return {read}\n\n\n"
            f"class PropertyOverride_{index}(m.Infra.{declaring}):\n"
            "    @property\n"
            f"    def {rule.source_name}(self):\n"
            '        return "property_override_marker"\n\n\n'
            f"def overridden_{index}(value: PropertyOverride_{index}):\n"
            f"    return value.{rule.source_name}\n\n\n"
        )
    return source + (
        "def optional(value: m.Infra.ProjectNamesOptionalMixin):\n"
        "    return value.project_names\n\n\n"
        "def concrete(value: m.Infra.ProjectNamesListMixin):\n"
        "    return value.project_names\n\n\n"
        "def payload():\n"
        f"    return ({', '.join(f'"{rule.source_name}"' for rule in _FIELD_RULES)})\n"
    )


def _consumer_project(tmp_path: Path, source: str) -> tuple[Path, Path, Path]:
    """Build one project that holds the consumer ``source``.

    Returns:
        The workspace, its project and the consumer module.

    """
    workspace, project, package = u.Tests.namespace_workspace(tmp_path)
    consumer = package / "consumer.py"
    consumer.write_text(source, encoding=c.DEFAULT_ENCODING)
    u.Tests.provision_checkout(workspace)
    return workspace, project, consumer


def _consumer_program(package: str) -> str:
    """Return the program that runs every migrated consumer function."""
    program = (
        "import sys\n"
        "sys.path.insert(0, sys.argv[1])\n"
        f"from {package} import consumer\n"
        "from flext_infra import m, u\n"
    )
    for index, (rule, declaring) in enumerate(
        zip(_FIELD_RULES, _declaring_names(), strict=True)
    ):
        program += (
            f"model = m.Infra.{declaring}\n"
            f"schema = model.model_json_schema()['properties'][{rule.field!r}]\n"
            "variants = schema.get('anyOf', (schema,))\n"
            "raw = (' first,second ', 'third') if any("
            "variant.get('type') == 'array' for variant in variants"
            ") else ' relative path '\n"
            f"value = model.model_validate({{{rule.field!r}: raw}})\n"
            "before = value.model_dump()\n"
            f"assert consumer.migrated_{index}(value) == {_MIGRATED[index]}\n"
            "assert value.model_dump() == before\n"
            f"empty = model(**{{{rule.field!r}: None}})\n"
            f"assert consumer.migrated_{index}(empty) is None\n"
            f"overridden = consumer.PropertyOverride_{index}("
            f"**{{{rule.field!r}: raw}})\n"
            f"assert consumer.overridden_{index}(overridden) == "
            "'property_override_marker'\n"
        )
    return program + (
        "names = ('literal_name',)\n"
        "assert consumer.optional("
        "m.Infra.ProjectNamesOptionalMixin(project_names=names)) == names\n"
        "assert consumer.concrete("
        "m.Infra.ProjectNamesListMixin(project_names=names)) == names\n"
        "assert consumer.payload() == "
        f"{tuple(rule.source_name for rule in _FIELD_RULES)!r}\n"
        "print('consumer_verified')\n"
    )


class TestsFlextInfraAccessorRealConsumers:
    """Behavior contract for consumers of the real published models."""

    @staticmethod
    def test_removed_model_accessors_migrate_real_public_consumers(
        tmp_path: Path,
    ) -> None:
        """Planning writes nothing, and the applied consumers keep behavior."""
        _workspace, project, consumer = _consumer_project(
            tmp_path, _consumer_source(_ACCESSES, "m")
        )
        with u.Tests.authenticated_rope_workspace(project) as rope:
            phase = FlextInfraCodemodLoopPhaseAccessorRename(rope.rope_project)
            states = tuple(
                u.Cli.atomic_read_binary_file_state(path, required=True).unwrap()
                for path in u.Infra.iter_python_files(
                    m.Infra.SourceScanRequest(project_roots=(project,)),
                ).unwrap()
            )
            sources = {
                state.path: tm.not_none(state.content).decode(c.DEFAULT_ENCODING)
                for state in states
            }
            frozen = dict(sources)
            planned = phase.plan(project, rope, sources=sources).unwrap()
            tm.that(planned, empty=False)
            tm.that(sources, eq=frozen)
            for plan in planned:
                tm.that(
                    plan.before,
                    eq=next(state for state in states if state.path == plan.path),
                )
            for state in states:
                tm.that(state.path.read_bytes(), eq=state.content)
            tm.ok(phase.apply(project, rope).unwrap())
        # The next test proves that these exact bytes are a fixed point.
        tm.that(
            consumer.read_text(encoding=c.DEFAULT_ENCODING),
            eq=_consumer_source(_MIGRATED, "m, u"),
        )
        package = consumer.parent
        tm.that(
            u.Cli
            .run(
                (
                    sys.executable,
                    "-c",
                    _consumer_program(package.name),
                    str(package.parent),
                ),
                m.Cli.RunRequest(check=False),
            )
            .unwrap()
            .stdout,
            eq="consumer_verified\n",
        )

    @staticmethod
    def test_migrated_consumers_are_a_fixed_point(tmp_path: Path) -> None:
        """A fresh native session finds nothing left in the bytes the phase wrote."""
        workspace, project, _consumer = _consumer_project(
            tmp_path, _consumer_source(_MIGRATED, "m, u")
        )
        planned = (
            FlextInfraAccessorMigrationOrchestrator(
                source_preview=infra.source_preview(workspace),
                repository_root=workspace,
                apply_changes=False,
            )
            .execute()
            .unwrap()
        )
        tm.that(planned.automated_change_count, eq=0)
        tm.that(planned.warning_count, eq=0)
        with u.Tests.authenticated_rope_workspace(project) as rope:
            phase = FlextInfraCodemodLoopPhaseAccessorRename(rope.rope_project)
            tm.fail(phase.apply(project, rope).unwrap())
