"""Profile destinations are admitted under their root before they are used.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import pstats
import sys
from pathlib import Path

import flext_infra
from tests import FlextInfraFlextInfraPytest, c, m, tm, u

# Real profile-preservation admission work dominates this module; measured up
# to 11.46 s against the 2 s ordinary budget (flext-0eqr6).
pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraProfilePreservationAdmission:
    """Admit launcher artifacts and preservation siblings at their owner."""

    @staticmethod
    def test_launcher_admits_a_normalized_destination_under_root(
        tmp_path: Path,
    ) -> None:
        """A contained destination is admitted even before its directory exists."""
        root = tmp_path / "root"
        root.mkdir()
        output = root / "run" / "suite.pstats"

        admitted = FlextInfraFlextInfraPytest.admit_profile_output(output, root)

        tm.that(admitted, eq=output)

    @staticmethod
    def test_launcher_refuses_a_relative_destination(tmp_path: Path) -> None:
        """A destination must be absolute before any directory comparison."""
        root = tmp_path / "root"
        root.mkdir()

        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match="must be absolute"
        ):
            FlextInfraFlextInfraPytest.admit_profile_output(Path("suite.pstats"), root)

    @staticmethod
    def test_launcher_refuses_an_unnormalized_destination(tmp_path: Path) -> None:
        """Traversal segments are refused instead of being collapsed silently."""
        root = tmp_path / "root"
        root.mkdir()

        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match="must be normalized"
        ):
            FlextInfraFlextInfraPytest.admit_profile_output(
                root / "run" / ".." / "suite.pstats", root
            )

    @staticmethod
    def test_launcher_refuses_a_destination_outside_root(tmp_path: Path) -> None:
        """An absolute destination outside the declared root is refused."""
        root = tmp_path / "root"
        root.mkdir()

        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match="must stay under"
        ):
            FlextInfraFlextInfraPytest.admit_profile_output(
                tmp_path / "suite.pstats", root
            )

    @staticmethod
    def test_launcher_refuses_a_symlinked_directory_escape(tmp_path: Path) -> None:
        """A symlinked directory cannot relocate an otherwise contained path."""
        root = tmp_path / "root"
        root.mkdir()
        escape = tmp_path / "escape"
        escape.mkdir()
        (root / "alias").symlink_to(escape, target_is_directory=True)

        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match="must stay under"
        ):
            FlextInfraFlextInfraPytest.admit_profile_output(
                root / "alias" / "suite.pstats", root
            )

    @staticmethod
    def test_launcher_fails_loudly_on_an_outside_destination(
        tmp_path: Path,
    ) -> None:
        """The real launcher payload exits with the native admission refusal."""
        root = tmp_path / "root"
        root.mkdir()
        script = c.Infra.PYTEST_PROFILE_BOOTSTRAP + c.Infra.PYTEST_PROFILE_LAUNCHER
        result = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-c",
                    script,
                    str(tmp_path / "suite.pstats"),
                ),
                m.Cli.RunRequest(
                    check=False,
                    cwd=tmp_path,
                    env={c.Infra.PYTEST_PROFILE_CHILD_ROOT_ENV: str(root)},
                ),
            )
        )

        tm.that(result.outcome.raw_return_code, eq=1)
        tm.that(result.stderr, has="profile artifact destination must stay under")

    @staticmethod
    def test_operation_preserves_the_previous_completed_artifact(
        tmp_path: Path,
    ) -> None:
        """A second measured operation keeps the first artifact at its sibling."""
        output = tmp_path / "operation.pstats"

        tm.that(
            FlextInfraFlextInfraPytest.profile_operation(
                lambda: 1, output, is_failure=bool
            ),
            eq=1,
        )
        first = output.read_bytes()
        tm.that(
            FlextInfraFlextInfraPytest.profile_operation(
                lambda: 2, output, is_failure=bool
            ),
            eq=2,
        )

        previous = tuple(tmp_path.glob("operation.previous-*.pstats"))
        tm.that(len(previous), eq=1)
        tm.that(previous[0].read_bytes(), eq=first)
        tm.that(output.read_bytes(), ne=first)
        tm.that(
            pstats.Stats(str(output)).get_stats_profile().func_profiles,
            truth=True,
        )

    @staticmethod
    def test_preservation_links_the_declared_sibling(tmp_path: Path) -> None:
        """An admitted sibling destination receives the replaced artifact."""
        capture = tmp_path / "capture"
        capture.mkdir()
        output = capture / "profile.pstats"
        original = b"previous profile\n"
        output.write_bytes(original)
        previous_output = capture / "profile.previous-owned.pstats"

        FlextInfraFlextInfraPytest.publish_profile(
            FlextInfraFlextInfraPytest.create_profiler(),
            output,
            previous_output=previous_output,
        )

        tm.that(previous_output.read_bytes(), eq=original)
        tm.that(output.read_bytes(), ne=original)
        tm.that(
            pstats.Stats(str(output)).get_stats_profile().func_profiles,
            truth=True,
        )

    @staticmethod
    def test_preservation_refuses_a_foreign_destination(tmp_path: Path) -> None:
        """A destination outside the artifact directory is refused before linking."""
        capture = tmp_path / "capture"
        capture.mkdir()
        output = capture / "profile.pstats"
        original = b"previous profile\n"
        output.write_bytes(original)
        foreign = tmp_path / "foreign.pstats"

        with flext_infra.FlextInfraTestRunner.nodes.raises(
            OSError, match="not the artifact sibling"
        ):
            FlextInfraFlextInfraPytest.publish_profile(
                FlextInfraFlextInfraPytest.create_profiler(),
                output,
                previous_output=foreign,
            )

        tm.fail(foreign.exists())
        tm.that(output.read_bytes(), eq=original)

    @staticmethod
    def test_preservation_refuses_a_symlinked_destination(tmp_path: Path) -> None:
        """A symlink at the destination can never redirect the preserved link."""
        capture = tmp_path / "capture"
        capture.mkdir()
        output = capture / "profile.pstats"
        output.write_bytes(b"previous profile\n")
        target = tmp_path / "foreign.pstats"
        target.write_bytes(b"foreign profile\n")
        destination = capture / "profile.previous-owned.pstats"
        destination.symlink_to(target)

        with flext_infra.FlextInfraTestRunner.nodes.raises(
            OSError, match="not the artifact sibling"
        ):
            FlextInfraFlextInfraPytest.publish_profile(
                FlextInfraFlextInfraPytest.create_profiler(),
                output,
                previous_output=destination,
            )

        tm.that(target.read_bytes(), eq=b"foreign profile\n")
        tm.ok(destination.is_symlink())
