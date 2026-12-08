"""Hostile coverage for governed gitlink materialization during lane setup.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import pytest

from flext_infra import FlextInfraWorktreeService
from tests import c, tm, u


class TestsFlextInfraWorktreeProvisioningGitlinks:
    """Prove governed gitlink materialization behaves under hostile lane state."""

    def test_absent_governed_gitlink_is_materialized_at_recorded_oid(
        self,
        provisioning_gitlink_lane: tuple[Path, Path, str],
    ) -> None:
        """Test absent governed gitlink is materialized at recorded oid."""
        lane, _source_root, recorded = provisioning_gitlink_lane
        u.Tests.git_run(lane, "submodule", "deinit", "-q", "-f", "member")

        tm.ok(FlextInfraWorktreeService.setup_lane(lane))

        tm.that(
            u.Tests.git_capture(lane / "member", "rev-parse", "HEAD").strip(),
            eq=recorded,
        )

    def test_governed_gitlink_head_mismatch_fails_untouched(
        self,
        advanced_provisioning_gitlink_lane: tuple[Path, str],
    ) -> None:
        """Test governed gitlink head mismatch fails untouched."""
        lane, advanced = advanced_provisioning_gitlink_lane

        result = FlextInfraWorktreeService.setup_lane(lane)

        tm.fail(result, has=["member", "recorded"])
        tm.that(
            u.Tests.git_capture(lane / "member", "rev-parse", "HEAD").strip(),
            eq=advanced,
        )

    def test_governed_gitlink_origin_identity_mismatch_fails(
        self,
        provisioning_gitlink_lane: tuple[Path, Path, str],
    ) -> None:
        """Test governed gitlink origin identity mismatch fails."""
        lane, _source_root, _recorded = provisioning_gitlink_lane
        u.Tests.git_run(
            lane,
            "config",
            "-f",
            c.Infra.GITMODULES,
            "submodule.member.url",
            "https://example.test/other.git",
        )

        tm.fail(FlextInfraWorktreeService.setup_lane(lane), has=["member", "identity"])

    def test_dirty_governed_gitlink_fails_untouched(
        self, provisioning_gitlink_lane: tuple[Path, Path, str]
    ) -> None:
        """Test dirty governed gitlink fails untouched."""
        lane, _source_root, _recorded = provisioning_gitlink_lane
        marker = lane / "member" / "content.txt"
        marker.write_text("dirty\n", encoding="utf-8")

        tm.fail(FlextInfraWorktreeService.setup_lane(lane), has=["member", "dirty"])

        tm.that(marker.read_text(encoding="utf-8"), eq="dirty\n")

    @pytest.mark.parametrize("provisioning_gitlink_lane", [False], indirect=True)
    def test_content_only_gitlink_is_never_materialized(
        self, provisioning_gitlink_lane: tuple[Path, Path, str]
    ) -> None:
        """Test content only gitlink is never materialized."""
        lane, _source_root, _recorded = provisioning_gitlink_lane
        u.Tests.git_run(lane, "submodule", "deinit", "-q", "-f", "member")

        tm.ok(FlextInfraWorktreeService.setup_lane(lane))

        tm.fail((lane / "member" / c.GIT_DIR_NAME).exists())

    def test_symlinked_git_marker_is_rejected(
        self, tmp_path: Path, provisioning_gitlink_lane: tuple[Path, Path, str]
    ) -> None:
        """Test symlinked git marker is rejected."""
        lane, _source_root, _recorded = provisioning_gitlink_lane
        marker = lane / "member" / c.GIT_DIR_NAME
        marker.unlink()
        marker.symlink_to(tmp_path / "foreign-git")

        tm.fail(
            FlextInfraWorktreeService.setup_lane(lane), has=["member", c.GIT_DIR_NAME]
        )
