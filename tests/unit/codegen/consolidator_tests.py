"""Tests for the public constants consolidator command service.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from flext_cli import m as cli_m

import flext_infra
from flext_infra.codegen import FlextInfraCodegenConsolidator
from tests import c, m, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraCodegenConsolidator:
    """Test suite for the public constants consolidator command service."""

    class _ConsolidatorFilePayload(cli_m.ContractModel):
        """Typed JSON row emitted by the consolidator command."""

        file: str = m.Field(description="Relative file path")
        status: str = m.Field(description="File processing status")
        changes: Sequence[str] = m.Field(description="Changes applied to the file")

    class _ConsolidatorJsonPayload(cli_m.ContractModel):
        """Typed JSON payload emitted by the consolidator command."""

        total_found: int = m.Field(description="Total replacements found")
        total_applied: int = m.Field(description="Total replacements applied")
        total_failed: int = m.Field(description="Total files that failed")
        files: Sequence[TestsFlextInfraCodegenConsolidator._ConsolidatorFilePayload] = (
            m.Field(description="Per-file consolidator results")
        )

    @staticmethod
    def _consolidator_payload(
        value: str,
    ) -> TestsFlextInfraCodegenConsolidator._ConsolidatorJsonPayload:
        """Load and validate consolidator JSON output.

        Returns:
            The resulting
                ``TestsFlextInfraCodegenConsolidator._ConsolidatorJsonPayload``.

        """
        payload_model = TestsFlextInfraCodegenConsolidator._ConsolidatorJsonPayload
        payload: TestsFlextInfraCodegenConsolidator._ConsolidatorJsonPayload = (
            payload_model.model_validate_json(value)
        )
        return payload

    @staticmethod
    def _consolidator_layout(tmp_path: Path) -> tuple[Path, Path, Path]:
        """Create the consolidator workspace, project root, and package directory.

        Returns:
            The resulting ``tuple[Path, Path, Path]``.

        """
        repository_root = tmp_path / "workspace"
        repository_root.mkdir(parents=True)
        (repository_root / c.PYPROJECT_FILENAME).write_text(
            '[tool.uv.workspace]\nmembers = ["flext-demo"]\n',
            encoding="utf-8",
        )
        project_root = repository_root / "flext-demo"
        package_dir = project_root / "src" / "flext_demo"
        package_dir.mkdir(parents=True)
        (project_root / c.PYPROJECT_FILENAME).write_text(
            "[project]\nname='flext-demo'\nversion='0.1.0'\n"
            "\n"
            "[tool.vulture]\n"
            'paths = ["src"]\n',
            encoding="utf-8",
        )
        u.Tests.declare_workspace_projects(repository_root, (project_root.name,))
        return repository_root, project_root, package_dir

    def _execute_consolidator(
        self,
        repository_root: Path,
        *,
        dry_run: bool,
    ) -> TestsFlextInfraCodegenConsolidator._ConsolidatorJsonPayload:
        """Run the consolidator once in JSON mode and validate its payload.

        Returns:
            The resulting
                ``TestsFlextInfraCodegenConsolidator._ConsolidatorJsonPayload``.

        """
        service = FlextInfraCodegenConsolidator(
            repository_root=repository_root,
            dry_run=dry_run,
            output_format="json",
        )

        result = service.execute()

        tm.ok(result)
        return self._consolidator_payload(result.value)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_execute_scans_real_package_layout(self, tmp_path: Path) -> None:
        """Test execute scans real package layout."""
        repository_root, _, package_dir = self._consolidator_layout(tmp_path)
        (package_dir / "__init__.py").write_text("", encoding="utf-8")
        (package_dir / "constants.py").write_text(
            "class FlextDemoConstants:\n    pass\n\nc = FlextDemoConstants\n",
            encoding="utf-8",
        )
        (package_dir / "module.py").write_text("VALUE = 1\n", encoding="utf-8")
        u.Tests.provision_checkout(repository_root)
        result = FlextInfraCodegenConsolidator(
            repository_root=repository_root,
            dry_run=True,
            project_name=None,
        ).execute()

        tm.ok(result)
        tm.that(result.value, has="Found")

    def _build_consolidator_workspace(
        self,
        tmp_path: Path,
        constants_body: str = (
            "from types import SimpleNamespace\n"
            "from typing import Final\n"
            "\n"
            'DEMO_VALUE: Final[str] = "demo"\n'
            "c = SimpleNamespace(DEMO_VALUE=DEMO_VALUE)\n"
        ),
    ) -> Path:
        """Create a workspace with one project whose constants define a demo value.

        Returns:
            The resulting ``Path``.

        """
        repository_root, _, package_dir = self._consolidator_layout(tmp_path)
        (package_dir / "__init__.py").write_text(
            "from flext_demo.constants import c\n",
            encoding="utf-8",
        )
        (package_dir / "constants.py").write_text(
            f"from __future__ import annotations\n\n{constants_body}",
            encoding="utf-8",
        )
        (package_dir / "consumer.py").write_text(
            'from __future__ import annotations\n\nVALUE = "demo"\n',
            encoding="utf-8",
        )
        u.Tests.provision_checkout(repository_root)
        return repository_root

    @staticmethod
    def _write_wrapper_consumer(repository_root: Path, segment: str) -> Path:
        """Create one wrapper-surface consumer for constants consolidation.

        Returns:
            The resulting ``Path``.

        """
        project_root = repository_root / "flext-demo"
        consumer_path = project_root / segment / "consumer.py"
        consumer_path.parent.mkdir(parents=True, exist_ok=True)
        consumer_path.write_text(
            'from __future__ import annotations\n\nVALUE = "demo"\n',
            encoding="utf-8",
        )
        return consumer_path

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_execute_apply_mode_replaces_literal_with_canonical_reference(
        self,
        tmp_path: Path,
    ) -> None:
        """Test execute apply mode replaces literal with canonical reference."""
        repository_root = self._build_consolidator_workspace(tmp_path)
        consumer_path = (
            repository_root / "flext-demo" / "src" / "flext_demo" / "consumer.py"
        )

        result = FlextInfraCodegenConsolidator(
            repository_root=repository_root,
            dry_run=False,
            project_name=None,
        ).execute()

        tm.ok(result)
        tm.that(result.value, has="Applied 1 replacements")
        updated_source = consumer_path.read_text(encoding="utf-8")
        tm.that(updated_source, has="VALUE = c.DEMO_VALUE")
        tm.that(updated_source, has="from flext_demo import c")

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_execute_apply_mode_resolves_class_nested_final(
        self,
        tmp_path: Path,
    ) -> None:
        """A Final nested in the facade class maps to its path below ``c``."""
        repository_root = self._build_consolidator_workspace(
            tmp_path,
            "from typing import Final\n"
            "\n"
            "class FlextDemoConstants:\n"
            "    class Demo:\n"
            '        DEMO_VALUE: Final[str] = "demo"\n'
            "\n"
            "c = FlextDemoConstants\n",
        )
        consumer_path = (
            repository_root / "flext-demo" / "src" / "flext_demo" / "consumer.py"
        )

        payload = self._execute_consolidator(repository_root, dry_run=False)

        tm.that(payload.total_applied, eq=1)
        tm.that(
            consumer_path.read_text(encoding="utf-8"),
            has="VALUE = c.Demo.DEMO_VALUE",
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "wrapper_segment", ["infra", "scripts", "tests"]
    )
    def test_execute_apply_mode_scans_wrapper_surfaces(
        self,
        tmp_path: Path,
        wrapper_segment: str,
    ) -> None:
        """Every detected root namespace folder is scanned, whatever its name."""
        repository_root = self._build_consolidator_workspace(tmp_path)
        package_consumer_path = (
            repository_root / "flext-demo" / "src" / "flext_demo" / "consumer.py"
        )
        package_consumer_path.write_text(
            'from __future__ import annotations\n\nVALUE = "covered-elsewhere"\n',
            encoding="utf-8",
        )
        wrapper_consumer_path = self._write_wrapper_consumer(
            repository_root,
            wrapper_segment,
        )
        constants_family_path = (
            repository_root
            / "flext-demo"
            / "src"
            / "flext_demo"
            / u.Infra.facade_family_declared_by(c.Infra.CONSTANTS_PY).directory
            / "internal.py"
        )
        constants_family_path.parent.mkdir(parents=True, exist_ok=True)
        constants_family_path.write_text(
            'from __future__ import annotations\n\nVALUE = "demo"\n',
            encoding="utf-8",
        )
        payload = self._execute_consolidator(repository_root, dry_run=False)
        tm.that(payload.total_found, eq=1)
        tm.that(payload.total_applied, eq=1)
        tm.that(payload.total_failed, eq=0)
        tm.that(len(payload.files), eq=1)
        updated_source = wrapper_consumer_path.read_text(encoding="utf-8")
        tm.that(updated_source, has="VALUE = c.DEMO_VALUE")
        tm.that(updated_source, has="from flext_demo import c")
        tm.that(
            package_consumer_path.read_text(encoding="utf-8"),
            has='VALUE = "covered-elsewhere"',
        )
        constants_family_source = constants_family_path.read_text(encoding="utf-8")
        tm.that(constants_family_source, has='VALUE = "demo"')
        tm.that(constants_family_source, lacks="c.DEMO_VALUE")

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_execute_apply_mode_json_output(self, tmp_path: Path) -> None:
        """Test execute apply mode json output."""
        repository_root = self._build_consolidator_workspace(tmp_path)
        payload = self._execute_consolidator(repository_root, dry_run=False)
        tm.that(payload.total_found, eq=1)
        tm.that(payload.total_applied, eq=1)
        tm.that(payload.total_failed, eq=0)
        tm.that(len(payload.files), eq=1)
        tm.that(payload.files[0].status, eq="applied")

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_execute_dry_run_json_output(self, tmp_path: Path) -> None:
        """Test execute dry run json output."""
        repository_root = self._build_consolidator_workspace(tmp_path)
        payload = self._execute_consolidator(repository_root, dry_run=True)
        tm.that(payload.total_found, eq=1)
        tm.that(payload.total_applied, eq=0)
        tm.that(payload.total_failed, eq=0)
        tm.that(payload.files, eq=[])
