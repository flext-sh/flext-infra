"""Prove which commits reach the file-filtered rows of the generated Git hook.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import shlex
import shutil
from pathlib import Path

from tests import FlextInfraTestRunner, c, m, tm, u


class TestsFlextInfraGitHookMergeSelection:
    """Run the generated hook script and its real runner on real merges."""

    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("changed", "runs"),
        [("module.py", True), ("docs/guide.md", False)],
    )
    @staticmethod
    def test_clean_merge_selects_what_it_brings(
        tmp_path: Path, changed: str, *, runs: bool
    ) -> None:
        """A clean merge runs the row for code and skips it for documentation."""
        root = u.Tests.git_repository(tmp_path)
        marker = tmp_path / "row-ran"
        tm.ok(
            u.Cli.yaml_dump(
                root / c.Infra.PRE_COMMIT_CONFIG_FILENAME,
                {
                    "repos": [
                        {
                            "repo": "local",
                            "hooks": [
                                {
                                    "id": "filtered",
                                    "name": "filtered",
                                    "entry": f"touch {shlex.quote(str(marker))}",
                                    "language": "system",
                                    "pass_filenames": False,
                                    "exclude": {"glob": ["docs/**"]},
                                }
                            ],
                        }
                    ]
                },
            )
        )
        u.Tests.git_run(root, "add", "--all")
        u.Tests.git_run(root, "commit", "-m", "base")
        u.Tests.git_run(root, "switch", "-c", "side")
        target = root / changed
        target.parent.mkdir(exist_ok=True)
        target.write_text("side\n", encoding=c.DEFAULT_ENCODING)
        u.Tests.git_run(root, "add", "--all")
        u.Tests.git_run(root, "commit", "-m", "side")
        u.Tests.git_run(root, "switch", "-")
        u.Tests.git_run(root, "commit", "--allow-empty", "-m", "ours")
        u.Tests.git_run(root, "merge", "--no-ff", "--no-commit", "side")
        hook = Path(__file__).resolve().parents[3] / c.Infra.GIT_HOOK_VALIDATOR_RELPATH
        runner = shutil.which(c.Infra.SETUP_PREK_TOOL)
        assert runner is not None

        tm.ok(
            u.Cli.run(
                (str(hook), c.Infra.SETUP_PRE_COMMIT_STAGE),
                m.Cli.RunRequest(cwd=root, env={"PREK": runner}),
            )
        )

        tm.that(marker.exists(), eq=runs)
