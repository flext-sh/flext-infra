"""A stopped native scan keeps every completed batch's cache fragments.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar, override

from flext_infra import r, u as infra_u
from flext_infra.codemod import FlextInfraModGateEngine
from tests import c, m, p, t, tm, u

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    import pytest


class TestsFlextInfraCodemodScanCacheBatchProgress:
    """A scan stopped mid-way leaves its finished batches for the next run."""

    class _StopAfterTwo(infra_u.Cli):
        """The real native scan for two batches, then stopped like a timeout."""

        remaining: ClassVar[int] = 2

        @classmethod
        @override
        def run_to_file(
            cls,
            cmd: Sequence[str],
            output_file: t.Cli.TextPath,
            cwd: t.Cli.TextPath | None = None,
            timeout: int | None = None,
            *,
            options: p.Cli.ProcessOptions | None = None,
        ) -> p.Result[p.Cli.ProcessOutcome]:
            if cls.remaining == 0:
                return r[p.Cli.ProcessOutcome].fail("scanner stopped by its budget")
            cls.remaining -= 1
            return infra_u.Cli.run(
                cmd,
                m.Cli.RunRequest.model_validate({
                    **(
                        m.Cli.ProcessOptions.model_validate(
                            options, from_attributes=True
                        ).model_dump()
                        if options is not None
                        else {}
                    ),
                    "cwd": cwd,
                    "timeout": timeout,
                    "check": False,
                    "output": c.Cli.ProcessOutputMode.FILE,
                    "output_file": output_file,
                }),
            ).map(lambda _out: _out.outcome)

    @staticmethod
    def _project(tmp_path: Path) -> Path:
        """Build a project with several scannable sources.

        Returns:
            The project root.

        """
        root = u.Tests.mk_project(
            tmp_path,
            "scan-batch",
            pyproject='[project]\nname = "scan-batch"\nversion = "0.1.0"\n',
            with_src=True,
        )
        package = root / c.Infra.DEFAULT_SRC_DIR / "scan_batch"
        sources = {
            package / c.Infra.INIT_PY: "__all__: list[str] = []\n",
            package / "alpha.py": "ALPHA = 1\n",
            package / "beta.py": "BETA = 2\n",
            package / "gamma.py": "GAMMA = 3\n",
        }
        for path, content in sources.items():
            tm.ok(u.Cli.ensure_dir(path.parent))
            tm.ok(u.Cli.atomic_write_text_file(path, content))
        return root

    @classmethod
    @c.Tests.MARK.slow
    def test_stopped_scan_keeps_completed_batches(
        cls,
        duplicate_project: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        """Only the batches after the stop are misses on the next run."""
        root = cls._project(duplicate_project)
        with u.Infra.codemod_workspace_snapshot(root) as snapshot:
            plan = tm.ok(u.Infra.codemod_rule_plan(snapshot))
        targets = u.Infra.ast_grep_scan_targets(root)
        stopped = tm.ok(
            FlextInfraModGateEngine.native_findings(
                root,
                plan,
                targets,
                runner=cls._StopAfterTwo,
                scan_batch_files=1,
            )
        )
        tm.that(len(stopped.native_failures), eq=1)
        first = capsys.readouterr().err
        tm.that(first, has=" hit=0 miss=4\n")
        tm.ok(FlextInfraModGateEngine.native_findings(root, plan, targets))
        tm.that(capsys.readouterr().err, has=" hit=2 miss=2\n")


__all__: list[str] = ["TestsFlextInfraCodemodScanCacheBatchProgress"]
