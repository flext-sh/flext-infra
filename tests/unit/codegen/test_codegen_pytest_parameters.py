"""Generated pytest policy validates real declarative consumer cases.

Copyright (c) 2026 Marlon Costa, Datacosmos. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from tests import c, config, m, tm, u


class TestsFlextInfraGeneratedPytestParameters:
    """Empty case declarations fail before the public consumer test can run."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("cases", "success", "message"),
        [("()", False, "Empty parameter set"), ("(42,)", True, "1 passed")],
        ids=("empty-rejected", "declared-executed"),
    )
    def test_generated_policy_controls_real_collection(
        cached_runner_project: Path,
        cases: str,
        message: str,
        *,
        success: bool,
    ) -> None:
        """Consume the generated policy through the public file runner."""
        root = cached_runner_project
        policy = u.Tests.scaffold_text(
            root.parent / "generated-policy",
            c.PYPROJECT_FILENAME,
            what=c.Infra.CodegenConformSurface.PYPROJECT,
        )
        manifest = root / c.PYPROJECT_FILENAME
        tm.ok(
            u.Cli.toml_write_mapping(
                manifest,
                {
                    "project": dict(
                        u.Tests.toml_table_at(manifest.read_text(), "project")
                    ),
                    "tool": {
                        "pytest": {
                            "ini_options": {
                                **u.Tests.toml_table_at(
                                    policy, "tool", "pytest", "ini_options"
                                ),
                                "pythonpath": [c.Infra.DEFAULT_SRC_DIR],
                            }
                        }
                    },
                },
            )
        )
        relative = (
            config.Infra.codegen.make.testmon_cache.target_directory
            / "test_parameter_cases.py"
        )
        template = (
            Path(__file__).resolve().parents[2]
            / "fixtures"
            / "pytest-parameter-cases"
            / "consumer.py.j2"
        )
        (root / relative).write_text(
            tm.ok(
                u.Cli.template_render(
                    template,
                    m.Dict(root={"values": {"cases": cases}}),
                )
            ),
            encoding=c.DEFAULT_ENCODING,
        )
        runner = u.Tests.PytestRunner.runner_for(
            root, target_selection=(str(relative),)
        )

        outcome = tm.ok(runner.execute_file())

        tm.that(
            outcome == flext_infra.FlextInfraTestRunner.nodes.ExitCode.OK.value,
            eq=success,
        )
        (log,) = (root / runner.reports).glob("*/pytest.log")
        tm.that(log.read_text(encoding=c.DEFAULT_ENCODING), has=message)
