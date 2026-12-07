"""The repository's SonarCloud projection matches its native scope renderer.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from difflib import unified_diff
from pathlib import Path

from tests import (
    FlextInfraCodegenConform,
    FlextInfraCodemodSnapshotReconciler,
    c,
    m,
    tm,
    u,
)


class TestsFlextInfraCodegenSonarcloudProjection:
    """Keep the committed scope synchronized with owned rule-test declarations."""

    @staticmethod
    def test_sonarcloud_projection_matches_owned_catalogs() -> None:
        """Compare the committed bytes with the public renderer's real output."""
        root = Path(__file__).resolve().parents[3]
        inputs = tm.ok(u.Infra.load_codegen_inputs(root))
        codegen = inputs.spec
        spec = m.Infra.SonarcloudRenderSpec(
            sonarcloud=m.Infra.SonarcloudSpec.model_validate(codegen.sonarcloud),
            tests_dir=c.Infra.DIR_TESTS,
            rule_test_dirs=(
                FlextInfraCodemodSnapshotReconciler.project_test_directories(
                    root,
                    project=codegen.repository.project,
                )
            ),
        )
        entry = next(
            item
            for item in codegen.templates.entries
            if item.destination == c.Infra.SONARCLOUD_PROPERTIES_FILENAME
        )
        rendered = tm.ok(
            FlextInfraCodegenConform.Generate.render_artifact_source(
                codegen,
                entry,
                spec,
            ),
        )
        destination = root / c.Infra.SONARCLOUD_PROPERTIES_FILENAME
        published = destination.read_bytes()
        tm.that(
            published,
            eq=rendered.encode(c.DEFAULT_ENCODING),
            msg="".join(
                unified_diff(
                    published.decode(c.DEFAULT_ENCODING).splitlines(keepends=True),
                    rendered.splitlines(keepends=True),
                    fromfile=str(destination),
                    tofile=f"{destination} (native render)",
                ),
            ),
        )
