"""Conform publication preserves the committed dependency lock graph.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra import config
from tests import c, infra, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraCodegenMakeLockContract:
    """A conform publication never rewrites the committed lock inputs."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_conform_publication_preserves_committed_lock_graph(
        tmp_path: Path,
    ) -> None:
        """Test conform publication preserves committed lock graph."""
        root = tmp_path / "fixture-project"
        u.Tests.WorktreeFixture.initialize_governed_project(
            root,
            root.name,
            beads=u.Tests.BeadsIdentity(
                workspace=root.name,
                database=root.name,
                issue_prefix="fixture",
            ),
        )
        u.Tests.provision_checkout(root)
        lock = root / c.Infra.UV_LOCK_FILENAME
        lock.write_bytes((Path(__file__).resolve().parents[3] / lock.name).read_bytes())
        paths = (
            lock,
            # Unlocked fleet mode commits no mise.lock; the SSOT decides.
            *(
                (root / c.Infra.MISE_LOCK_FILENAME,)
                if config.Infra.codegen.toolchain.mise_lockfile
                else ()
            ),
        )
        before = {path: path.read_bytes() for path in paths}
        u.Tests.commit_git_changes(root, "fixture: record the native lock inputs")
        applied = tm.ok(
            infra.codegen_conform(
                u.Tests.conform_request(
                    root,
                    scope=c.Infra.CodegenConformScope.SELF,
                    mode=c.Infra.CodegenConformMode.APPLY,
                ),
            ),
        )
        tm.ok(bool(applied.written_files))
        tm.that(set(applied.written_files).intersection(paths), empty=True)

        tm.that({path: path.read_bytes() for path in paths}, eq=before)
        tm.that(
            (root / c.Infra.MISE_LOCK_FILENAME).exists(),
            eq=config.Infra.codegen.toolchain.mise_lockfile,
        )
