"""Shared codegen fixtures for gate admission and standalone Make checkouts.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from flext_infra import FlextInfraTestRunner
from tests import c, u
from tests.unit.codegen.conform_support import TestsFlextInfraConformSupport


@FlextInfraTestRunner.nodes.fixture(scope="session")
def _plain_template(
    tmp_path_factory: FlextInfraTestRunner.nodes.TempPathFactory,
) -> Path:
    """Render the standard standalone activation artifacts once.

    Returns:
        The generated template with the standard verbs.

    """
    root, _ = u.Tests.render_make_environment(
        tmp_path_factory.mktemp("plain-template"), c.Infra.MakeProfile.STANDALONE
    )
    return root


@FlextInfraTestRunner.nodes.fixture
def plain_checkout(tmp_path: Path, _plain_template: Path) -> Path:
    """Return an independent checkout declaring only the standard verbs."""
    return TestsFlextInfraConformSupport.activation_checkout(tmp_path, _plain_template)


@FlextInfraTestRunner.nodes.fixture
def isolated_gate_admission(
    tmp_path: Path, monkeypatch: FlextInfraTestRunner.nodes.MonkeyPatch
) -> None:
    """Point the per-host admission queue at the test's own state root.

    Generation routes queue through ``$XDG_STATE_HOME/flext/gate-admission``.
    A test that runs a real generation route requests this fixture so it never
    waits on other sessions' holders of the host queue.
    """
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "gate-state"))
