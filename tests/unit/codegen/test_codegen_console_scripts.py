"""Declared console scripts render into the generated [project.scripts] table.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from tests import c, infra, m, tm, u
from tests.unit.codegen.conform_support import TestsFlextInfraConformSupport

pytestmark = [flext_infra.FlextInfraTestRunner.nodes.mark.slow]


class TestsFlextInfraCodegenConsoleScripts:
    """The pyproject surface publishes every declared console script."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_declared_console_scripts_render_beside_the_default_script(
        tmp_path: Path,
    ) -> None:
        """A scaffold declares two entry points and conform preserves both."""
        name = "flext-demo"
        root = tmp_path / name
        project = u.Tests.project_spec(name)
        package = tm.not_none(project.package_name)
        script = m.Infra.ConsoleScriptSpec(
            name=f"{name}-hook",
            target=f"{package}.__main__:{project.class_stem}Main.main",
        )
        TestsFlextInfraConformSupport.declare_new_project(
            root,
            name,
            project.model_copy(update={"console_scripts": (script,)}),
        )
        tm.ok(
            infra.codegen_conform(
                u.Tests.conform_request(
                    root,
                    scope=c.Infra.CodegenConformScope.SELF,
                    mode=c.Infra.CodegenConformMode.APPLY,
                ),
            ),
        )
        request = u.Tests.conform_request(
            root,
            what=c.Infra.CodegenConformSurface.PYPROJECT,
            scope=c.Infra.CodegenConformScope.SELF,
            mode=c.Infra.CodegenConformMode.APPLY,
        )
        pyproject = root / c.PYPROJECT_FILENAME
        scripts = u.Tests.toml_table_at(
            pyproject.read_text(encoding=c.DEFAULT_ENCODING), "project", "scripts"
        )
        tm.that(
            scripts.get(name),
            eq=f"{package}.cli:{project.class_stem}Cli.main",
        )
        tm.that(scripts.get(script.name), eq=script.target)
        tm.ok(infra.codegen_conform(request))
        tm.that(
            u.Tests.toml_table_at(
                pyproject.read_text(encoding=c.DEFAULT_ENCODING), "project", "scripts"
            ),
            eq=scripts,
        )
        conformed = pyproject.read_bytes()
        tm.ok(infra.codegen_conform(request))
        tm.that(pyproject.read_bytes(), eq=conformed)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_console_script_target_rejects_a_non_entry_point_reference() -> None:
        """A target without module:attribute shape fails model validation."""
        with flext_infra.FlextInfraTestRunner.nodes.raises(m.ValidationError):
            m.Infra.ConsoleScriptSpec.model_validate(
                {"name": "demo-hook", "target": "not an entry point"},
            )
