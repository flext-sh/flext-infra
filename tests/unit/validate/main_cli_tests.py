"""CLI contract tests for the centralized validate CLI group.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from flext_infra import FlextInfraCli
from tests import tm

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraValidateCli:
    """Exercise the public validate CLI entrypoints."""

    @staticmethod
    def test_stub_validate_accepts_all_flag(tmp_path: Path) -> None:
        """Test stub validate accepts all flag."""
        workspace = tmp_path / "workspace"
        workspace.mkdir(parents=True, exist_ok=True)

        tm.that(
            FlextInfraCli.infra_main([
                "validate",
                "stub-validate",
                "--repository-root",
                str(workspace),
                "--all",
            ]),
            eq=0,
        )

    @staticmethod
    def test_stub_validate_help_returns_zero() -> None:
        """Test stub validate help returns zero."""
        tm.that(FlextInfraCli.infra_main(["validate", "stub-validate", "--help"]), eq=0)
