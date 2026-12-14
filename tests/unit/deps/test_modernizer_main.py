"""Public behavior tests for the pyproject modernizer.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import flext_infra
from flext_infra import FlextInfraCli
from flext_infra.deps import FlextInfraPyprojectModernizer
from tests import c, m, tm, u

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraDepsModernizerMain:
    """Validate only public modernizer behavior."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_initialization_uses_explicit_workspace(
        modernizer_workspace: Path,
    ) -> None:
        """Verify initialization uses explicit workspace."""
        modernizer = FlextInfraPyprojectModernizer(repository_root=modernizer_workspace)
        tm.that(modernizer.root, eq=modernizer_workspace)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_document_state_default_payload_is_independent(tmp_path: Path) -> None:
        """Omitted payloads are empty mutable mappings owned by each state."""
        pyproject_path = tmp_path / c.PYPROJECT_FILENAME
        first = m.Infra.PyprojectDocumentState(pyproject_path=pyproject_path)
        second = m.Infra.PyprojectDocumentState(pyproject_path=pyproject_path)
        tm.that(first.payload, empty=True)
        tm.that(second.payload, empty=True)

        first.payload["entry"] = "value"
        tm.that(first.payload["entry"], eq="value")
        tm.that(second.payload, empty=True)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_conform_source_rejects_invalid_toml(
        modernizer_workspace: Path,
    ) -> None:
        """Invalid TOML fails closed with its path and original parser cause."""
        pyproject = modernizer_workspace / c.PYPROJECT_FILENAME
        before = pyproject.read_bytes()
        source = "invalid [[["
        expected = u.Infra.recover_live_pyproject_text(source)
        tm.fail(expected)
        original = tm.not_none(expected.exception)
        traceback = tm.not_none(original.__traceback__)
        result = FlextInfraPyprojectModernizer(
            repository_root=modernizer_workspace,
        ).conform_source(
            source,
            path=pyproject,
            topology=m.Infra.PyprojectDeclaredTopology(),
            codegen=tm.ok(u.Infra.load_codegen_inputs(modernizer_workspace)).spec,
        )
        tm.fail(result, has="invalid TOML")
        tm.that(result.error, has=str(pyproject))
        tm.that(result.error, has=tm.not_none(expected.error))
        tm.that(result.error_code, eq=c.ErrorCode.VALIDATION_ERROR)
        tm.that(result.error_data, eq=tm.not_none(expected.error_data))
        tm.ok(result.exception is original)
        tm.ok(original.__traceback__ is traceback)
        tm.that(pyproject.read_bytes(), eq=before)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_conform_source_preserves_unowned_conflict_failure(
        modernizer_workspace: Path,
    ) -> None:
        """An ownership refusal keeps its domain diagnosis and original bytes."""
        pyproject = modernizer_workspace / c.PYPROJECT_FILENAME
        before = pyproject.read_bytes()
        spec = tm.ok(u.Infra.pyproject_managed_file())
        section = u.Cli.toml_dot_path(*c.Infra.CONFORM_NAMESPACE_TABLE[:-1])
        tm.that(
            u.Infra.toml_section_is_owned(section, spec.conflict_sections),
            eq=False,
        )
        source = (
            f"[{section}]\n"
            "<<<<<<< HEAD\n"
            'authored = "current"\n'
            "=======\n"
            'authored = "incoming"\n'
            ">>>>>>> incoming\n"
        )
        expected = u.Infra.recover_live_pyproject_text(source)
        tm.fail(expected, has="outside owner-declared TOML sections")
        result = FlextInfraPyprojectModernizer(
            repository_root=modernizer_workspace,
        ).conform_source(
            source,
            path=pyproject,
            topology=m.Infra.PyprojectDeclaredTopology(),
            codegen=tm.ok(u.Infra.load_codegen_inputs(modernizer_workspace)).spec,
        )
        tm.fail(result, has="outside owner-declared TOML sections")
        tm.that(result.error, eq=tm.not_none(expected.error))
        tm.that(result.error, lacks="invalid TOML")
        tm.that(result.error_code, none=True)
        tm.that(result.error_data, none=True)
        tm.that(result.exception, none=True)
        tm.that(pyproject.read_bytes(), eq=before)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_run_apply_updates_root_pyproject(modernizer_workspace: Path) -> None:
        """Verify run apply updates root pyproject."""
        modernizer = FlextInfraPyprojectModernizer(
            repository_root=modernizer_workspace,
            apply_changes=True,
            skip_comments=True,
            skip_check=True,
        )
        exit_code = modernizer.run()
        tm.that(exit_code, eq=0)
        tm.that(
            (modernizer_workspace / c.PYPROJECT_FILENAME).read_text(encoding="utf-8"),
            has='build-backend = "hatchling.build"',
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_run_rejects_unknown_selected_project(
        modernizer_workspace: Path,
    ) -> None:
        """Verify run rejects unknown selected project."""
        modernizer = FlextInfraPyprojectModernizer(
            repository_root=modernizer_workspace,
            selected_projects=["missing-project"],
        )
        tm.that(modernizer.run(), eq=2)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_cli_reports_pending_changes_in_audit_mode(
        modernizer_workspace: Path,
    ) -> None:
        """Verify cli reports pending changes in audit mode."""
        tm.that(
            FlextInfraCli.infra_main([
                "deps",
                "modernize",
                "--repository-root",
                str(modernizer_workspace),
                "--audit",
                "--skip-comments",
            ]),
            eq=1,
        )
