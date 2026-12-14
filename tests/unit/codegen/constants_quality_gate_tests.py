"""Tests for constants-quality-gate CLI wiring.

Validates CLI dispatch, argument parsing, and verdict classification
using real service instances with temporary workspaces.

Copyright (c) 2025 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import flext_infra
from flext_infra import FlextInfraCli, infra
from flext_infra.codegen import FlextInfraGatesCodegenQuality
from tests import tm, u

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraConstantsCodegenQualityGate:
    """CLI dispatch, argument parsing, and verdict classification."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_dispatch_returns_int(tmp_path: Path) -> None:
        """main() dispatches constants-quality-gate command to handler."""
        u.Tests.initialize_git_repo(tmp_path)
        result = FlextInfraCli.infra_main([
            "codegen",
            "constants-quality-gate",
            "--repository-root",
            str(tmp_path),
        ])
        tm.that(result, is_=int)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_json_format_exits_with_int(tmp_path: Path) -> None:
        """JSON mode returns an integer exit code."""
        u.Tests.initialize_git_repo(tmp_path)
        result = FlextInfraCli.infra_main([
            "codegen",
            "constants-quality-gate",
            "--repository-root",
            str(tmp_path),
            "--format",
            "json",
        ])
        tm.that(result, is_=int)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_text_format_exits_with_int(tmp_path: Path) -> None:
        """Text mode returns an integer exit code."""
        u.Tests.initialize_git_repo(tmp_path)
        result = FlextInfraCli.infra_main([
            "codegen",
            "constants-quality-gate",
            "--repository-root",
            str(tmp_path),
            "--format",
            "text",
        ])
        tm.that(result, is_=int)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_success_verdict_accepts_pass() -> None:
        """successful_verdict returns True for PASS."""
        tm.ok(FlextInfraGatesCodegenQuality.successful_verdict("PASS"))

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_success_verdict_rejects_conditional_pass() -> None:
        """successful_verdict returns False for removed conditional verdicts."""
        tm.that(
            not FlextInfraGatesCodegenQuality.successful_verdict("CONDITIONAL_PASS"),
            eq=True,
        )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_success_verdict_rejects_fail() -> None:
        """successful_verdict returns False for FAIL."""
        tm.ok(not FlextInfraGatesCodegenQuality.successful_verdict("FAIL"))

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_real_workspace_run_returns_report(tmp_path: Path) -> None:
        """Quality gate runs on real empty workspace without errors."""
        u.Tests.initialize_git_repo(tmp_path)
        gate = FlextInfraGatesCodegenQuality(
            workspace_factory=infra.rope_workspace,
            repository_root=tmp_path,
            source_preview=infra.source_preview(tmp_path),
        )
        report_result = gate.build_report()
        tm.ok(report_result)
        report = report_result.value
        tm.that(u.Cli.json_pick_str(report, "verdict"), eq="PASS")
        tm.that(u.Cli.json_deep_mapping_list(report, "projects"), length=0)
        tm.that(
            u.Cli.json_deep_mapping_list(report, "duplicate_constant_groups"),
            length=0,
        )
        after = u.Cli.json_deep_mapping(report, "after")
        for metric in (
            "projects_total",
            "projects_passed",
            "projects_failed",
            "total_violations",
            "duplicate_groups",
        ):
            tm.that(u.Cli.json_pick_int(after, metric), eq=0)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_build_report_uses_canonical_census_duplicates(
        tmp_path: Path,
    ) -> None:
        """Duplicate groups are sourced from the canonical refactor census."""
        constant_source = (
            '"""Shared constant fixture."""\n\n'
            "from typing import Final\n\n"
            "SHARED_TIMEOUT: Final[int] = 30\n"
        )
        project = u.Tests.create_codegen_project(
            tmp_path=tmp_path,
            name="flext-cli",
            pkg_name="flext_cli",
            files={
                "constants.py": constant_source,
                "other_constants.py": constant_source,
                "typings.py": '"""Empty typing fixture."""\n',
            },
        )
        u.Tests.provision_checkout(project)
        tm.that(u.Tests.run_lazy_init(project), eq=0)
        gate = FlextInfraGatesCodegenQuality(
            workspace_factory=infra.rope_workspace,
            repository_root=project,
            source_preview=infra.source_preview(project),
        )
        report_result = gate.build_report()
        tm.ok(report_result)
        report = report_result.value
        after = u.Cli.json_deep_mapping(report, "after")
        duplicate_groups = u.Cli.json_deep_mapping_list(
            report,
            "duplicate_constant_groups",
        )

        tm.that(u.Cli.json_pick_int(after, "duplicate_groups"), gte=1)
        matching_groups = [
            group
            for group in duplicate_groups
            if u.Cli.json_pick_str(group, "name") == "SHARED_TIMEOUT"
        ]
        tm.that(matching_groups, length=1)
        tm.that(u.Cli.json_pick_str(matching_groups[0], "canonical"), eq="flext-cli")
