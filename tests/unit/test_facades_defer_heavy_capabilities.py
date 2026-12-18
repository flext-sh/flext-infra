"""The flext-infra facades compose no heavy capability (FLEXT ADR-018).

The syntax tree (libcst) is a heavy capability: its runtime classes are the
separate lazy entry ``FlextInfraSyntaxTree`` and the ``t.Infra.SyntaxTree``
aliases read it only when a value is evaluated. Testmon is read only inside
the recorder operation that needs it. Each observation runs in a fresh
interpreter, so it is the real import closure of the public facades and never
this test process, which already holds every library.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from pathlib import Path

import flext_infra
from tests import c, m, tm, u

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraFacadesDeferHeavyCapabilities:
    """Composing a facade letter loads no heavy capability it does not use."""

    @staticmethod
    def _run(script: str) -> str:
        """Run ``script`` in a fresh interpreter and return its standard output.

        Returns:
            The script's standard output.

        """
        output = tm.ok(
            u.Cli.run(
                (sys.executable, "-c", script),
                m.Cli.RunRequest(check=False, cwd=Path.cwd()),
            )
        )
        tm.that(u.Cli.process_succeeded(output.outcome), eq=True, msg=output.stderr)
        return output.stdout

    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "letter", ["c", "t", "p", "m"]
    )
    def test_facade_letter_loads_no_heavy_distribution(self, letter: str) -> None:
        """A fresh import of one facade letter imports no heavy distribution."""
        script = (
            "import sys\n"
            f"from flext_infra import {letter}\n"
            "heavy = {'libcst', 'rope', 'git', 'pytest', '_pytest', 'jsonschema'}\n"
            "print(sorted(name for name in sys.modules"
            " if name.partition('.')[0] in heavy))\n"
        )
        tm.that(self._run(script), eq="[]\n")

    def test_refactor_engine_lazy_entry_resolves_the_library_objects(self) -> None:
        """First access loads the engine; aliases are the engine's own classes."""
        script = (
            "import sys\n"
            "from flext_infra import t\n"
            "before = 'rope' in sys.modules\n"
            "from flext_infra import FlextInfraRefactorEngine\n"
            "import rope.base.project\n"
            "print(before,\n"
            "      FlextInfraRefactorEngine.nodes is rope,\n"
            "      t.Infra.RopeNativeProject.__value__"
            " is rope.base.project.Project)\n"
        )
        tm.that(self._run(script), eq="False True True\n")

    def test_test_runner_lazy_entry_resolves_the_library_objects(self) -> None:
        """First access loads pytest; aliases are the runner's own classes."""
        script = (
            "import sys\n"
            "from flext_infra import c, t\n"
            "before = 'pytest' in sys.modules\n"
            "import pytest\n"
            "print(before, t.Infra.TestRunner.Item.__value__ is pytest.Item,\n"
            "      hasattr(c.Infra, 'Pytest'), hasattr(t.Infra, 'Pytest'))\n"
        )
        tm.that(self._run(script), eq="False True False False\n")

    def test_utilities_facade_loads_no_testmon(self) -> None:
        """Composing u leaves Testmon to the recorder operation that reads it."""
        script = (
            "import sys\n"
            "from flext_infra import u\n"
            "print(sorted(name for name in sys.modules"
            " if name.partition('.')[0] == 'testmon'))\n"
        )
        tm.that(self._run(script), eq="[]\n")

    def test_installed_pytest_plugin_keeps_utilities_facade_unloaded(self) -> None:
        """Loading the native plugin registration leaves the facade untouched."""
        name = u.Infra.pytest_plugin_name(u.Infra.pytest_addoption.__module__)
        script = (
            "import sys\n"
            "from importlib.metadata import entry_points\n"
            f"plugin, = entry_points(name={name!r},"
            f" group={c.Infra.PYTEST_PLUGIN_ENTRY_POINT_GROUP!r})\n"
            "plugin.load()\n"
            "print('flext_infra.utilities' in sys.modules)\n"
        )
        tm.that(self._run(script), eq="False\n")

    def test_libcst_lazy_entry_resolves_the_library_objects(self) -> None:
        """First access loads libcst; aliases and operands are its own classes."""
        script = (
            "import sys\n"
            "from flext_infra import c, t\n"
            "before = 'libcst' in sys.modules\n"
            "from flext_infra import FlextInfraSyntaxTree\n"
            "import libcst\n"
            "print(before, FlextInfraSyntaxTree.nodes.Name is libcst.Name,\n"
            "      t.Infra.SyntaxTree.Name.__value__ is libcst.Name,\n"
            "      FlextInfraSyntaxTree.DEFINITION_TYPES"
            " == (libcst.ClassDef, libcst.FunctionDef),\n"
            "      hasattr(c.Infra, 'Cst') or hasattr(c.Infra, 'SyntaxTree'))\n"
        )
        tm.that(self._run(script), eq="False True True True False\n")
