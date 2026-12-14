"""Inline cure of the census phase over a real Rope workspace.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from flext_infra.codemod.loop import FlextInfraCodemodLoopPhaseCensusInline
from flext_infra.workspace import FlextInfraRopeWorkspace
from tests import m, tm


class TestsFlextInfraCensusInlineCure:
    """The inline cure acts on a real workspace, never on a shape."""

    @staticmethod
    def test_provable_helper_is_inlined_and_removed(tmp_path: Path) -> None:
        """The plan replaces the helper call by its body and retires it."""
        helper = tmp_path / "helpers.py"
        shared = tmp_path / "shared.py"
        consumer = tmp_path / "consumer.py"
        helper.write_text(
            "from shared import factory\n"
            "\n"
            "def clone(value):\n"
            "    return factory(value, 1)\n",
            encoding="utf-8",
        )
        shared.write_text(
            "def factory(value, extra):\n    return (value, extra)\n",
            encoding="utf-8",
        )
        consumer.write_text(
            "from helpers import clone\n"
            "from shared import factory\n"
            "\n"
            "seed = object()\n"
            "result = clone(seed)\n",
            encoding="utf-8",
        )
        sources = {
            path: path.read_text(encoding="utf-8")
            for path in (helper, shared, consumer)
        }
        with FlextInfraRopeWorkspace.open_workspace(tmp_path) as workspace:
            planned = tm.ok(
                FlextInfraCodemodLoopPhaseCensusInline.plan(
                    tmp_path,
                    m.Infra.ModScanReport(
                        entries=(),
                        files=frozenset(),
                        native_artifacts=(),
                    ),
                    workspace,
                    sources=sources,
                )
            )
        by_path = {
            plan.path: content.decode("utf-8")
            for plan in planned
            if (content := plan.desired_content) is not None
        }
        tm.that(set(by_path), eq={helper, consumer})
        tm.that(by_path[helper], lacks="def clone")
        tm.that(by_path[consumer], has="factory(seed, 1)")
