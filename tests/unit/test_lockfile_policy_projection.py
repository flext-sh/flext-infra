"""Prove the generated ignore file tracks the committed dependency locks.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import flext_infra
from flext_infra import config
from tests import c, tm, u


class TestsFlextInfraLockfilePolicyProjection:
    """Every profile commits the locks `make upg` writes (operator 2026-09-24)."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "profile", tuple(c.Infra.MakeProfile)
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "lock_filename",
        [
            c.Infra.UV_LOCK_FILENAME,
            c.Infra.MISE_LOCK_FILENAME,
        ],
    )
    def test_rendered_ignore_tracks_dependency_locks(
        profile: c.Infra.MakeProfile,
        lock_filename: str,
    ) -> None:
        """Git itself decides that the rendered ignore file keeps the lock tracked."""
        rendered = tm.ok(
            u.Infra.render_project_gitignore(
                config.Infra.codegen,
                profile=profile,
                project_name="fixture-project",
            ),
        )

        tm.ok(u.Tests.is_tracked_under(rendered, lock_filename))

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "profile", tuple(c.Infra.MakeProfile)
    )
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "relative_path",
        [
            ".mise/cache/download.tar.gz",
            ".mise/installs/tool/bin/tool",
            "mise.local.lock",
            "mise.test.local.lock",
        ],
    )
    def test_rendered_ignore_keeps_local_mise_state_untracked(
        profile: c.Infra.MakeProfile,
        relative_path: str,
    ) -> None:
        """Track native dependency graphs without tracking local installation state."""
        rendered = tm.ok(
            u.Infra.render_project_gitignore(
                config.Infra.codegen,
                profile=profile,
                project_name="fixture-project",
            ),
        )

        tm.fail(u.Tests.is_tracked_under(rendered, relative_path))
