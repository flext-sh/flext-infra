"""Generated lock ownership: only the declared upgrade verb resolves locks.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from tests import c, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraCodegenLockOwnership:
    """Prove the generated surface exposes no lock-resolution alias."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_legacy_lock_target_cannot_dispatch(
        generated_make_template: tuple[c.Infra.MakeProfile, Path],
    ) -> None:
        """Only the project's declared upgrade verb can resolve locks."""
        _profile, project_root = generated_make_template
        lock = project_root / c.Infra.MISE_LOCK_FILENAME
        before = lock.read_bytes()
        result = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "lock"], cwd=project_root
            ),
        )
        tm.fail(u.Cli.process_succeeded(result.outcome))
        tm.that(result.stderr, has="No rule to make target 'lock'")
        tm.that(lock.read_bytes(), eq=before)
        tm.fail((project_root / c.Infra.ENVIRONMENT_DIRECTORY).exists())


__all__: list[str] = ["TestsFlextInfraCodegenLockOwnership"]
