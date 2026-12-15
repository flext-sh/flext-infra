"""Rendered GitHub workflows load through the canonical YAML boundary.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import flext_infra
from flext_infra import FlextInfraCli, config
from flext_infra.codegen import FlextInfraCodegenConform
from tests import c, tm, u

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraWorkflowDocumentContract:
    """Generated workflows contain executable jobs in valid YAML documents."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_generated_workflows_publish_the_complete_declared_surface(
        tmp_path: Path,
    ) -> None:
        """Public generation stages every declared workflow, then converges."""
        root = tmp_path / "project"
        u.Tests.WorktreeFixture.initialize_governed_project(
            root,
            "fixture-project",
            beads=u.Tests.BeadsIdentity(
                workspace="fixture-workspace",
                database="project_database",
                issue_prefix="project-prefix",
            ),
        )

        surface = c.Infra.CodegenConformSurface.WORKFLOWS
        contract = FlextInfraCodegenConform.Generate.surface_contract(
            surface,
            codegen=config.Infra.codegen,
        )
        expected = {root / path for path in tm.not_none(contract.destinations)}
        workflow_root = root / c.Infra.GITHUB_WORKFLOWS_RELATIVE_PATH
        workflows = {path for path in expected if path.is_relative_to(workflow_root)}
        hook = root / c.Infra.PRE_COMMIT_CONFIG_FILENAME
        tm.that(workflows, empty=False)
        tm.that(expected, eq=workflows | {hook})
        arguments = [
            "codegen",
            "generate",
            "--root",
            str(root),
            "--what",
            surface.value,
            "--scope",
            c.Infra.CodegenConformScope.ALL.value,
        ]
        tm.that(FlextInfraCli.infra_main(arguments), eq=0)
        tm.that(
            {path for path in expected if path.is_file()},
            eq=expected,
        )
        published = {path: path.read_bytes() for path in expected}
        for path in workflows:
            document = u.Cli.yaml_load_mapping(path)
            jobs = u.Cli.JSON_MAPPING_ADAPTER.validate_python(document["jobs"])
            tm.ok(bool(jobs))
            for raw_job in jobs.values():
                job = u.Cli.JSON_MAPPING_ADAPTER.validate_python(raw_job)
                tm.ok("steps" in job or "uses" in job)
        tm.that(FlextInfraCli.infra_main(arguments), eq=0)
        tm.that({path: path.read_bytes() for path in expected}, eq=published)
