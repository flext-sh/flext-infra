"""Content-addressed native artifacts reach the scan report once per path.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from tests import FlextInfraModGateEngine, c, t, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraScanArtifactStore:
    """Identical scanner bytes from two projects share one stored artifact."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_scan_publishes_and_cleans_artifacts_in_the_owning_filesystem(
        mod_workspace: Path,
        capsys: t.Tests.CaptureFixture[str],
    ) -> None:
        """Native output stays with its owner and survives staging cleanup."""
        source = mod_workspace / "consumer.py"
        source.write_text(
            "def edge(value: str) -> str:\n    return str(value)\n"
            f"def defaulted(value: str = {str(mod_workspace)!r}) -> str:\n"
            "    return str(value)\n",
            encoding=c.DEFAULT_ENCODING,
        )
        stub = mod_workspace / "consumer.pyi"
        stub.write_text(
            "def edge(value: str) -> str: ...\n", encoding=c.DEFAULT_ENCODING
        )
        store = mod_workspace / c.Infra.MOD_NATIVE_ARTIFACT_RELATIVE_PATH
        capsys.readouterr()
        report = tm.ok(
            FlextInfraModGateEngine.scan(
                mod_workspace,
                fix=False,
                selection=("ban-pass-through-wrapper", "ban-stub-file"),
                source_files=(source, stub),
            )
        )
        tm.that(
            {(entry.rule_id, entry.file) for entry in report.entries},
            eq={
                ("ban-pass-through-wrapper", source.relative_to(mod_workspace)),
                ("ban-stub-file", stub.relative_to(mod_workspace)),
            },
        )
        outputs = tuple(
            Path(line.partition("stdout_file=")[2])
            for line in capsys.readouterr().err.splitlines()
            if "stdout_file=" in line
        )
        tm.that(len(outputs), eq=1)
        for output in outputs:
            tm.that(output.is_relative_to(store), eq=True)
            tm.that(output.parent.exists(), eq=False)
        tm.that(report.native_artifacts, empty=False)
        for artifact in report.native_artifacts:
            tm.that(artifact.path.parent, eq=store)
            tm.that(artifact.device, eq=store.stat().st_dev)
            tm.that(u.Cli.sha256_bytes(artifact.path.read_bytes()), eq=artifact.sha256)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_identical_project_outputs_report_one_artifact(tmp_path: Path) -> None:
        """Test identical project outputs report one artifact."""
        root = u.Tests.git_repository(tmp_path)
        published = []
        for project in ("alpha", "beta"):
            staged = tmp_path / f"{project}.jsonl"
            staged.write_bytes(b"")
            published.append(u.Infra.publish_mod_native_artifact(root, staged))
        tm.that(published[0].path, eq=published[1].path)
        report = FlextInfraModGateEngine.recounted(
            (), native_artifacts=tuple(published)
        )
        tm.that(report.native_artifacts, eq=(published[0],))
