"""Rendered contract for native setup activation and lock ownership.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from tests import c, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraSetupLifecycle:
    """Setup authorizes the generated checkout and leaves repair to its owners."""

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "role", tuple(c.Infra.MakeProfile)
    )
    def test_setup_authorizes_direnv_without_reconciling(
        tmp_path: Path, role: c.Infra.MakeProfile
    ) -> None:
        """Every profile authorizes its checkout without generation or lock repair."""
        root, _ = u.Tests.render_make_environment(tmp_path, role)
        rendered = (root / c.Infra.MAKEFILE_FILENAME).read_text(
            encoding=c.DEFAULT_ENCODING
        )
        lifecycle = rendered.split("_setup_lifecycle:", 1)[1].split(
            ".PHONY: _setup_activated",
            1,
        )[0]
        tm.that(
            lifecycle,
            has=[
                "workspace authorize-environments",
                '--repository-root "$(PROJECT_ROOT)"',
            ],
        )
        tm.that(
            lifecycle,
            lacks=[
                'bootstrap reconcile "$(PROJECT_ROOT)"',
                "SETUP_MISE_LOCK_DRIFT",
                "could not rebuild mise.lock; setup continues",
                "workspace sync-environment",
                "workspace verify-environment",
            ],
        )
