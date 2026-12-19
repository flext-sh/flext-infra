"""An explicit consumer root survives source planning.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from flext_infra import FlextInfraTestRunner, codemod, u
from tests import c, tm, u as tests_u

# Each test builds a workspace and plans its full source closure: the work is
# inherently slow, so it runs in the full suite, never in the fast selection.
pytestmark = FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraConsumerRootPlanning:
    """Prove the external consumer root reaches the planned scopes."""

    @staticmethod
    def test_explicit_consumer_root_without_pyproject_survives_planning(
        tmp_path: Path,
    ) -> None:
        """A sibling consumer declared without a manifest is still a scope."""
        root, _package = tests_u.Tests.create_lazy_init_workspace(tmp_path)
        receiver, _receiver_package = tests_u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name="explicit-receiver",
            package_name="explicit_receiver",
        )
        (receiver / c.PYPROJECT_FILENAME).unlink()

        seed = tm.ok(
            codemod.FlextInfraCodemodSemanticApply.build_source_plan(root, (receiver,))
        )

        tm.that(receiver.resolve() in seed.consumer_roots, truth=True)

    @staticmethod
    def test_planned_workspace_names_the_external_consumer_module(
        tmp_path: Path,
    ) -> None:
        """The planned Rope project resolves a module under the consumer root."""
        root, package = tests_u.Tests.create_lazy_init_workspace(tmp_path)
        receiver, receiver_package = tests_u.Tests.create_lazy_init_workspace(
            tmp_path,
            project_name="explicit-receiver",
            package_name="explicit_receiver",
        )
        (receiver / c.PYPROJECT_FILENAME).unlink()
        source = package / "service.py"
        consumer = receiver_package / "consumer.py"
        source.write_text("class Service:\n    pass\n", encoding=c.DEFAULT_ENCODING)
        consumer.write_text(
            f"from {package.name}.service import Service\n",
            encoding=c.DEFAULT_ENCODING,
        )
        seed = tm.ok(
            codemod.FlextInfraCodemodSemanticApply.build_source_plan(root, (receiver,))
        )
        sources = {
            path: path.read_text(encoding=c.DEFAULT_ENCODING)
            for path in (source, consumer)
        }

        with codemod.FlextInfraCodemodSemanticApply.planning_workspace(
            root, seed, sources
        ) as rope:
            resource = tm.not_none(rope.resource(consumer))
            python_path = [
                folder.real_path
                for folder in rope.rope_project.get_python_path_folders()
            ]
            tm.that(
                str(receiver_package.parent) in python_path,
                truth=True,
                msg=str(python_path),
            )
            named = u.Infra.resolve_pymodule(rope.rope_project, resource)
            tm.that(named.get_name(), truth=True)
