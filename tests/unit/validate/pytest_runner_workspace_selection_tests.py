"""A declared test selection runs in exactly the member that owns its path.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from flext_infra import FlextInfraTestRunner, infra
from tests import c, m, tm, u


class TestsFlextInfraPytestRunnerWorkspaceSelection:
    """Workspace-relative entries are attributed before any member runs."""

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_selection_outside_every_member_fails_loud(tmp_path: Path) -> None:
        """An entry no governed member owns is refused, never silently dropped."""
        workspace, _project, _package = u.Tests.namespace_workspace(
            tmp_path, declare=False
        )
        u.Tests.git_bootstrap(
            workspace,
            (
                "remote",
                "set-url",
                c.Infra.GIT_ORIGIN,
                u.Tests.WorktreeFixture.governed_repository_url("sample-ws"),
            ),
        )
        request = m.Infra.WorkspaceTestsRequest(
            repository_root=workspace,
            tests=("absent-member/tests/unit/test_absent.py",),
        )
        tm.fail(
            infra.workspace_tests(request),
            has="must name a governed member",
        )
