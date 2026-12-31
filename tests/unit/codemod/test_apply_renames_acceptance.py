"""A campaign driver is bound from its acceptance to the locked write.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from tests import FlextInfraTestRunner, m, tm, u

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraApplyRenamesAcceptance:
    """Nothing is published from a driver that changed after it was accepted."""

    @staticmethod
    def _seed(root: Path) -> Path:
        target = root / "guide.md"
        target.write_text(
            "A campaign_token keeps surrounding prose.\n",
            encoding="utf-8",
        )
        (root / "renames.csv").write_text(
            "old,new\ncampaign_token,campaign_renamed_token\n",
            encoding="utf-8",
        )
        return target

    @FlextInfraTestRunner.nodes.mark.slow
    def test_driver_drift_after_acceptance_writes_no_consumer(
        self,
        mod_workspace: Path,
    ) -> None:
        """A driver changed between acceptance and the locked write is refused."""
        target = self._seed(mod_workspace)
        original = target.read_bytes()
        script = (
            "import sys\nfrom pathlib import Path\n"
            "from flext_infra import m\n"
            "from flext_infra.codemod import FlextInfraApplyRenames\n"
            "root = Path(sys.argv[1])\nchanged = False\n"
            "def interfere(event, args):\n"
            "    global changed\n"
            "    if event == 'open' and Path(str(args[0])).name == 'flext-infra.lock'"
            " and not changed:\n"
            "        changed = True\n"
            "        (root / 'renames.csv')"
            ".write_text('old,new\\ncampaign_token,concurrent_name\\n')\n"
            "sys.addaudithook(interfere)\n"
            "result = FlextInfraApplyRenames.run(m.Infra.ApplyRenamesInput(\n"
            "    csv=str(root / 'renames.csv'), roots=(str(root),), apply=True,"
            " text_globs=('**/*.md',)))\n"
            "assert changed\nassert result.failure\n"
            "msg = result.error\n"
            "assert 'atomic source changed' in msg and 'renames.csv' in msg, msg\n"
        )
        tm.ok(
            u.Cli.run(
                (sys.executable, "-c", script, str(mod_workspace)), m.Cli.RunRequest()
            ).map(lambda _: True)
        )
        tm.that(target.read_bytes(), eq=original)
        tm.that((mod_workspace / "renames.csv").read_text(), has="concurrent_name")
