"""Workspace conform progress feedback contract.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra import config, infra
from tests import c, m, t, tm, u
from tests.unit.codegen.conform_support import TestsFlextInfraConformSupport

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraCodegenConformProgress:
    """Prove conform emits stage and repository progress on stdout."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_apply_emits_stage_and_repository_progress(
        infra_git_repo: Path,
        capsys: t.Tests.CaptureFixture[str],
    ) -> None:
        """Publication reports its work and check finds nothing left to write."""
        root = infra_git_repo
        # The check pass re-detects the checkout, so the manifest must declare
        # the identity the fixture's Git origin carries.
        workspace = u.Tests.standalone_workspace(root, config.Infra.name)
        request = m.Infra.CodegenConformRequest(
            root=root,
            scope=c.Infra.CodegenConformScope.SELF,
            mode=c.Infra.CodegenConformMode.APPLY,
            what=c.Infra.CodegenConformSurface.MAKEFILE,
        )
        applied = tm.ok(
            TestsFlextInfraConformSupport.conform_in_workspace(request, workspace)
        )
        tm.that(
            applied.written_files,
            eq=(root / c.Infra.ENVRC_FILENAME, root / c.Infra.MAKEFILE_FILENAME),
        )
        captured = capsys.readouterr().out
        for stage in (
            "stage=planning state=start",
            "stage=plan repositories=",
            (
                f"stage=repository state=end repository={workspace.repository.name} "
                f"surface={request.what.value}"
            ),
            "stage=admission state=end",
            "stage=publication state=end",
        ):
            tm.that(captured, has=stage, msg=captured[-3000:])
        checked = tm.ok(
            infra.codegen_conform(
                request.model_copy(update={"mode": c.Infra.CodegenConformMode.CHECK}),
            ),
        )
        tm.that(checked.plan.request.what, eq=request.what)
        tm.that(checked.written_files, eq=())

        published = root / c.Infra.MAKEFILE_FILENAME
        desired = published.read_bytes()
        observed = desired + b"\n# recoverable drift\n"
        published.write_bytes(observed)
        refused = infra.codegen_conform(
            request.model_copy(update={"mode": c.Infra.CodegenConformMode.CHECK}),
        )
        tm.fail(refused, has="generated projections are stale")
        diagnostic = tm.not_none(refused.error)
        tm.that(
            diagnostic, has=f"observed_digest=sha256:{u.Cli.sha256_bytes(observed)}"
        )
        tm.that(diagnostic, has=f"desired_digest=sha256:{u.Cli.sha256_bytes(desired)}")
        tm.that(diagnostic, has="diff_truncated=false")
        tm.that(diagnostic, has=repr(b"# recoverable drift\n"))
        tm.that(published.read_bytes(), eq=observed)
