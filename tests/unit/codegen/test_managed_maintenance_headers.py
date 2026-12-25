"""Contracts for continuously managed artifact maintenance headers.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import MutableMapping
from pathlib import Path

import flext_infra
from flext_infra import FlextInfraCli
from tests import c, infra, m, t, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraManagedMaintenanceHeaders:
    """Validate machine-readable maintenance metadata on rendered artifacts."""

    @staticmethod
    def _fields(text: str) -> MutableMapping[str, str]:
        fields: MutableMapping[str, str] = {}
        for line in text.splitlines():
            marker = line.lstrip("# ")
            if not marker.startswith("@flext-") or ":" not in marker:
                continue
            key, value = marker.split(":", 1)
            fields[key] = value.strip()
        return fields

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_live_managed_owners_publish_regeneration_contract(
        self,
        tmp_path: Path,
    ) -> None:
        """Publish the real owner and canonical regeneration command."""
        makefile_fields = self._fields(
            u.Tests.scaffold_text(
                tmp_path / "fixture-project",
                c.Infra.MAKEFILE_FILENAME,
                what=c.Infra.CodegenConformSurface.MAKEFILE,
            ),
        )
        tm.that(makefile_fields.get("@flext-generated"), eq="full")
        tm.that(makefile_fields.get("@flext-regenerate"), eq="make check")
        tm.that(makefile_fields.get("@flext-owner", ""), has="config/codegen.yaml")
        tm.that(makefile_fields.get("@flext-adjust", ""), has="never this projection")

        pyproject = u.Tests.scaffold_text(
            tmp_path / "fixture-project",
            c.PYPROJECT_FILENAME,
            what=c.Infra.CodegenConformSurface.PYPROJECT,
        )
        tm.that(pyproject, starts=u.Infra.pyproject_banner())
        pyproject_fields = self._fields(pyproject)
        tm.that(pyproject_fields.get("@flext-generated"), eq="merge")
        tm.that(pyproject_fields.get("@flext-regenerate"), eq="make check")
        tm.that(pyproject_fields.get("@flext-owner", ""), has="config/codegen.yaml")
        tm.that(pyproject_fields.get("@flext-adjust", ""), has="overwrite_project_keys")
        tm.that(pyproject_fields.get("@flext-adjust", ""), has="conflict_sections")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_pyproject_header_is_a_fixed_point(tmp_path: Path) -> None:
        """Recomposing a published pyproject keeps exactly one header."""
        root = tmp_path / "fixture-project"
        u.Tests.standalone_workspace(root)
        u.Tests.copy_tracked_mise_seeds(root)
        request = m.Infra.CodegenGenerateRequest(
            root=root,
            what=c.Infra.CodegenConformSurface.PYPROJECT,
            scope=c.Infra.CodegenConformScope.SELF,
        )
        published = root / c.PYPROJECT_FILENAME
        first = tm.ok(infra.codegen_generate(request))
        tm.that(first.written_files, eq=(published,))
        content = published.read_bytes()
        second = tm.ok(infra.codegen_generate(request))
        tm.that(second.written_files, empty=True)
        tm.that(published.read_bytes(), eq=content)
        tm.that(content.count(u.Infra.pyproject_banner().encode()), eq=1)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_scaffold_once_owner_has_no_continuous_contract(
        self,
        tmp_path: Path,
    ) -> None:
        """Keep user-owned scaffold output outside continuous maintenance."""
        custom = u.Tests.scaffold_text(
            tmp_path / "fixture-project",
            c.Infra.CUSTOM_MAKE_FILENAME,
        )
        tm.that(custom, lacks="[MANAGED]")
        tm.that(self._fields(custom), eq={})

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "surface",
        [
            c.Infra.CodegenConformSurface.MAKEFILE,
            c.Infra.CodegenConformSurface.PYPROJECT,
        ],
    )
    def test_nested_scaffold_does_not_inherit_outer_git_identity(
        tmp_path: Path,
        surface: c.Infra.CodegenConformSurface,
    ) -> None:
        """An unregistered nested destination does not borrow Git identity."""
        outer = u.Tests.git_repository(tmp_path)
        before = u.Tests.git_capture(outer, "rev-parse", "HEAD")
        root, _ = u.Tests.create_lazy_init_workspace(outer)
        nested_head = u.Tests.git_capture(root, "rev-parse", "HEAD")
        metadata = root / c.PYPROJECT_FILENAME
        authored = metadata.read_bytes()
        result = infra.codegen_generate(
            m.Infra.CodegenGenerateRequest(
                root=root,
                what=surface,
                scope=c.Infra.CodegenConformScope.SELF,
            ),
        )
        tm.fail(result, has="is not a registered submodule")
        tm.that(u.Tests.git_capture(outer, "rev-parse", "HEAD"), eq=before)
        tm.that(u.Tests.git_capture(root, "rev-parse", "HEAD"), eq=nested_head)
        tm.that(metadata.read_bytes(), eq=authored)
        tm.fail((root / c.Infra.MAKEFILE_FILENAME).exists())

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_scaffold_preserves_original_git_identity(tmp_path: Path) -> None:
        """An existing destination records its own original Git identity."""
        root = tmp_path / "fixture-project"
        workspace = u.Tests.standalone_workspace(root, root.name)
        u.Tests.copy_tracked_mise_seeds(root)
        request = u.Tests.conform_request(
            root,
            what=c.Infra.CodegenConformSurface.MAKEFILE,
        )
        identity = tm.ok(u.Infra.git_identity(m.Infra.GitRepoRequest(repo_root=root)))
        tm.ok(u.Tests.conform_plan_result(root, request, workspace=workspace))
        evidence = m.Infra.CodegenPlanningReport.model_validate_json(
            (
                tm.ok(u.Infra.refactor_report_evidence_root(root))
                / c.Infra.CODEGEN_PLAN_REPORT_RELATIVE_PATH
            ).read_bytes()
        )
        tm.that(evidence.outcomes, len=1)
        tm.that(evidence.outcomes[0].candidate_kind, eq="git")
        tm.that(evidence.outcomes[0].candidate_sha, eq=identity.head_oid)
        tm.that(evidence.outcomes[0].candidate_dirty, eq=identity.dirty)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_scaffold_reports_original_git_failure(
        tmp_path: Path,
        capsys: t.Tests.CaptureFixture[str],
    ) -> None:
        """Malformed destination Git metadata exits 1 with the typed Git error."""
        root = tmp_path / "fixture-project"
        (root / c.GIT_DIR_NAME).mkdir(parents=True)
        status = FlextInfraCli.infra_main([
            "codegen",
            "init",
            "--repository-root",
            str(root),
        ])
        error = capsys.readouterr().err
        tm.that(status, eq=1)
        tm.that(error, has="cannot open git repository")
        tm.that(error, lacks="Traceback")
