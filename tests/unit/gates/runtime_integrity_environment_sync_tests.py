"""Runtime integrity proves the installed environment matches uv.lock.

A merge can raise ``uv.lock`` while the lane's ``.venv`` keeps the old
libraries; the type checkers then report phantom errors. The gate must name
the stale environment and point to ``make setup`` before any tool runs.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import flext_infra
from flext_infra.gates import FlextInfraGatesRuntimeIntegrity
from tests import c, m, p, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraRuntimeIntegrityEnvironmentSync:
    """The environment-sync component follows the native ``uv sync --check``."""

    @staticmethod
    def _environment_sync(project: Path) -> p.Infra.GateExecution:
        """Run the gate over the real consumer and select its sync component.

        Returns:
            The environment-sync component execution.

        """
        context = m.Infra.GateContext(
            repository_root=project,
            reports_dir=project / ".reports",
        )
        gate = FlextInfraGatesRuntimeIntegrity(repository_root=project)
        execution = gate.check(project, context)
        tm.that(execution.requested_components, has=c.Infra.ENVIRONMENT_SYNC)
        return execution.components[c.Infra.ENVIRONMENT_SYNC]

    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "provisioned_infra_checkout", ["environment-sync-fresh"], indirect=True
    )
    def test_an_environment_installed_from_the_lock_passes(
        self, provisioned_infra_checkout: tuple[str, Path]
    ) -> None:
        """The provisioned checkout's environment was synced from its own lock."""
        _, project = provisioned_infra_checkout
        tm.ok(self._environment_sync(project).result.passed)

    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "provisioned_infra_checkout", ["environment-sync-stale"], indirect=True
    )
    def test_an_environment_older_than_the_lock_fails_naming_setup(
        self, provisioned_infra_checkout: tuple[str, Path]
    ) -> None:
        """A library installed at a version the lock does not pin leaves it red."""
        _, root = provisioned_infra_checkout
        uv = u.Infra.managed_mise_binary(c.Infra.UV, root).unwrap()
        python = u.Infra.runtime_python(root, runtime_root=root)
        tm.ok(
            u.Cli.run(
                (str(uv), "pip", "install", "--python", str(python), "tzdata==2025.2"),
                m.Cli.RunRequest(cwd=root, timeout=c.Infra.TIMEOUT_LONG),
            ).map(lambda _: True)
        )
        execution = self._environment_sync(root)
        tm.fail(execution.result.passed)
        message = execution.issues[0].message
        tm.that(message, has="make setup")
        tm.that(message, has="tzdata")
