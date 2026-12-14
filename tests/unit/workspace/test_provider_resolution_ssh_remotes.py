"""CI rewrites private submodule origins to SSH; resolution still finds the provider.

The generated workflow materializes a read-only deploy key per private member and
points that member's ``origin`` at an SSH URL, sometimes through a Host alias so
two keys can coexist on one forge. Provider resolution reads the live ``origin``,
so it has to accept every remote form Git accepts, not only HTTPS.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra.workspace import FlextInfraWorkspaceDetector
from tests import c, m, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraProviderResolutionAcceptsSshRemotes:
    """Every remote form for a governed repository resolves to its provider."""

    @staticmethod
    def _repoint_origin(root: Path, url: str) -> None:
        """Rewrite ``origin`` the way the generated CI deploy-key step does."""
        tm.ok(
            u.Cli.run(
                [c.Infra.GIT, "remote", "set-url", "origin", url],
                m.Cli.RunRequest(cwd=root),
            ).map(lambda _: True),
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_ssh_origin_resolves(self, tmp_path: Path) -> None:
        """A plain SSH origin is the same repository as its HTTPS form."""
        organization = u.Tests.provider().organization
        root = u.Tests.WorktreeFixture.self_named_project(
            tmp_path / "ssh-origin",
            "ssh-origin",
        )
        self._repoint_origin(root, f"git@github.com:{organization}/ssh-origin.git")

        spec = tm.ok(FlextInfraWorkspaceDetector.load_workspace_spec(root))

        tm.that(spec.repository.name, eq="ssh-origin")

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_ssh_host_alias_origin_resolves(self, tmp_path: Path) -> None:
        """A deploy-key Host alias is not a different owner.

        This is the exact shape the generated workflow writes for a private
        member: the alias exists only so SSH can select a second identity file.
        """
        organization = u.Tests.provider().organization
        root = u.Tests.WorktreeFixture.self_named_project(
            tmp_path / "alias-origin",
            "alias-origin",
        )
        self._repoint_origin(root, f"git@github-alias:{organization}/alias-origin.git")

        spec = tm.ok(FlextInfraWorkspaceDetector.load_workspace_spec(root))

        tm.that(spec.repository.name, eq="alias-origin")

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_organization_not_alias_names_the_provider(self, tmp_path: Path) -> None:
        """Accepting SSH must not make the organization stop discriminating.

        No provider catalog exists: the live origin's owner is the provider
        identity, so an SSH Host alias never stands in for the owner.
        """
        root = u.Tests.WorktreeFixture.self_named_project(
            tmp_path / "foreign-origin",
            "foreign-origin",
        )
        self._repoint_origin(
            root,
            "git@github-alias:organization-nobody-declares/foreign-origin.git",
        )

        spec = tm.ok(FlextInfraWorkspaceDetector.load_workspace_spec(root))

        tm.that(spec.repository.provider, eq="organization-nobody-declares")
