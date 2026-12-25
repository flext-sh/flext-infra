"""Shared codegen fixtures for gate admission and standalone Make checkouts.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from flext_infra import FlextInfraTestRunner
from tests import c, u
from tests.unit.codegen import TestsFlextInfraConformSupport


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
