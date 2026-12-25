"""CLI profile admission preserves destination and nesting contracts.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import pstats
from typing import TYPE_CHECKING

import flext_infra
from tests import (
    FlextInfraCProfileReport,
    FlextInfraFlextInfraCprofile,
    FlextInfraFlextInfraPytest,
    FlextInfraSettings,
    c,
    config,
    tm,
    u,
)

if TYPE_CHECKING:
    from pathlib import Path

    from tests import p

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraProfileDestinationAdmission:
    """Admit CLI profile paths before replacing or publishing capture files."""

    @staticmethod
    def test_refused_destination_preserves_existing_artifacts(
        profile_cli_project: Path,
    ) -> None:
        """A destination outside reports fails without changing prior evidence."""
        root = profile_cli_project
        output = root / "profile.pstats"
        artifacts = {
            output: b"existing shared profile\n",
            root / "profile.previous-preserved.pstats": b"existing previous profile\n",
            root / "profile-preserved.pstats": b"existing immutable profile\n",
            root / "profile-preserved.pstats.txt": b"existing text report\n",
        }
        for path, content in artifacts.items():
            path.write_bytes(content)
        entries = frozenset(root.iterdir())
        FlextInfraSettings.update_global(
            Infra={"profile": True, "profile_output": str(output)}
        )
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match="cProfile path must stay under"
        ):
            u.Tests.cli_in_process(FlextInfraFlextInfraCprofile.infra_main, ["--help"])
        for path, content in artifacts.items():
            tm.that(path.read_bytes(), eq=content)
        tm.that(frozenset(root.iterdir()), eq=entries)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_valid_capture_ignores_the_unused_shared_summary(
        profile_cli_project: Path,
    ) -> None:
        """The report belongs to the immutable capture, not a shared sidecar."""
        root = profile_cli_project
        output = root / c.Infra.REPORTS_DIR_NAME / "profile.pstats"
        output.parent.mkdir()
        foreign = root / "foreign-summary.txt"
        original = b"existing external report\n"
        foreign.write_bytes(original)
        shared_summary = output.with_suffix(".summary.txt")
        shared_summary.symlink_to(foreign)
        FlextInfraSettings.update_global(
            Infra={"profile": True, "profile_output": str(output)}
        )

        result = u.Tests.cli_in_process(
            FlextInfraFlextInfraCprofile.infra_main, ["--help"]
        )

        tm.ok(u.Cli.process_succeeded(result.outcome), msg=result.stderr)
        captures = tuple(output.parent.glob(f"{output.stem}-*.pstats"))
        tm.that(len(captures), eq=1)
        capture = captures[0]
        tm.that(output.read_bytes(), eq=capture.read_bytes())
        tm.that(
            pstats.Stats(str(capture)).get_stats_profile().func_profiles,
            truth=True,
        )
        tm.that(
            capture.with_suffix(".summary.txt").read_text(encoding=c.DEFAULT_ENCODING),
            has=f"Profile: {capture}",
        )
        tm.that(foreign.read_bytes(), eq=original)
        tm.ok(shared_summary.is_symlink())
        tm.that(shared_summary.readlink(), eq=foreign)

    @staticmethod
    def test_nested_cli_keeps_the_outer_raw_profile_destination(
        profile_cli_project: Path,
    ) -> None:
        """Nested CLI profiling ignores its unused output and preserves raw capture."""
        root = profile_cli_project
        ignored = root / "ignored" / "profile.pstats"
        output = root / "raw" / "outer.pstats"
        FlextInfraSettings.update_global(
            Infra={"profile": True, "profile_output": str(ignored)}
        )

        def is_failure(captured: p.Cli.CommandOutput) -> bool:
            return not u.Cli.process_succeeded(captured.outcome)

        result = FlextInfraFlextInfraPytest.profile_operation(
            lambda: u.Tests.cli_in_process(
                FlextInfraFlextInfraCprofile.infra_main, ["--help"]
            ),
            output,
            is_failure=is_failure,
        )

        tm.ok(u.Cli.process_succeeded(result.outcome), msg=result.stderr)
        tm.fail(ignored.parent.exists())
        tm.that(
            pstats.Stats(str(output)).get_stats_profile().func_profiles,
            truth=True,
        )

    @staticmethod
    def test_report_rechecks_the_relocated_capture_directory(
        profile_cli_project: Path,
    ) -> None:
        """Reject a changed report destination after the real operation completes."""
        root = profile_cli_project
        directory = root / c.Infra.REPORTS_DIR_NAME / "capture"
        directory.mkdir(parents=True)
        relocated = root / "relocated-capture"
        output = directory / "profile.pstats"

        def relocate_capture_directory() -> int:
            directory.rename(relocated)
            directory.symlink_to(relocated, target_is_directory=True)
            return 0

        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match="cProfile path must stay under"
        ):
            FlextInfraFlextInfraPytest.profile_command(
                relocate_capture_directory,
                output,
                prepare_profile=FlextInfraCProfileReport.prepare_capture,
            )

        tm.ok(directory.is_symlink())
        tm.that(tuple(relocated.glob("*.summary.txt")), eq=())
        tm.that(
            pstats.Stats(str(output)).get_stats_profile().func_profiles,
            truth=True,
        )

    @staticmethod
    def test_report_returns_failure_after_capture_directory_relocation(
        profile_cli_project: Path,
    ) -> None:
        """Return the native path refusal after an admitted directory moves."""
        root = profile_cli_project
        directory = root / c.Infra.REPORTS_DIR_NAME / "capture"
        directory.mkdir(parents=True)
        profile = directory / "profile.pstats"
        tm.that(
            FlextInfraFlextInfraPytest.profile_command(lambda: 0, profile),
            eq=0,
        )
        policy = config.Infra.tooling.tools.pytest
        report = FlextInfraCProfileReport(
            repository_root=root,
            profile=profile,
            output=profile.with_suffix(".summary.txt"),
            sort=policy.profile_sort,
            limit=policy.profile_limit,
        )
        relocated = root / "relocated-capture"
        directory.rename(relocated)
        directory.symlink_to(relocated, target_is_directory=True)

        result = report.execute()

        tm.fail(result)
        tm.that(result.error, has="cProfile path must stay under")
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match="cProfile path must stay under"
        ) as caught:
            result.unwrap()
        tm.ok(caught.value is result.exception)
        tm.that(tuple(relocated.glob("*.summary.txt")), eq=())
        tm.that(
            pstats.Stats(str(profile)).get_stats_profile().func_profiles,
            truth=True,
        )
