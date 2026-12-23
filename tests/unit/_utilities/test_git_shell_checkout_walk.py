"""Public u.Infra checkout walk: Bash that hooks run without Python.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from tests import m, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow

_CALLBACKS = (
    '_flext_visit_checkout() { echo "checkout $1"; }\n'
    '_flext_visit_primary() { echo "primary $1"; }\n'
)


class TestsFlextInfraGitShellCheckoutWalk:
    """The emitted Bash names the checkout and its primary."""

    @staticmethod
    def _walk(cwd: Path) -> list[str]:
        """Run the emitted script in ``cwd``.

        Returns:
            The visited paths, in order.

        """
        output = tm.ok(
            u.Cli.run(
                ("bash", "-ec", _CALLBACKS + u.Infra.git_shell_checkout_walk()),
                m.Cli.RunRequest(cwd=cwd),
            )
        )
        return output.stdout.splitlines()

    def test_a_primary_checkout_is_its_own_primary(self, tmp_path: Path) -> None:
        """From any folder inside, the root answers for both."""
        root = u.Tests.git_repository(tmp_path).resolve()
        inner = root / "inner"
        inner.mkdir()
        tm.that(self._walk(inner), eq=[f"checkout {root}", f"primary {root}"])

    def test_a_linked_worktree_names_its_primary(self, tmp_path: Path) -> None:
        """The checkout is the worktree; the primary is the main one."""
        root = u.Tests.git_repository(tmp_path).resolve()
        lane = u.Tests.git_linked_lane(tmp_path, root, "lane").resolve()
        tm.that(self._walk(lane), eq=[f"checkout {lane}", f"primary {root}"])

    def test_a_folder_outside_git_has_no_primary(self, tmp_path: Path) -> None:
        """Outside a work tree only the folder itself is visited."""
        tm.that(self._walk(tmp_path), eq=[f"checkout {tmp_path.resolve()}"])
