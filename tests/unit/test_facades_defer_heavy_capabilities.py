"""The flext-infra facades compose no heavy capability (FLEXT ADR-018).

The syntax tree (libcst), Rope and pytest are heavy capabilities: the ``t.Infra``
aliases name their classes for the type checker only, and runtime operands read
the owner, as the lazy entry ``FlextInfraSyntaxTree``. Testmon is read only inside
the recorder operation that needs it. Each observation runs in a fresh
interpreter, so it is the real import closure of the public facades and never
this test process, which already holds every library.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from pathlib import Path

from tests import FlextInfraTestRunner, c, m, tm, u

pytestmark = FlextInfraTestRunner.nodes.mark.slow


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

    @FlextInfraTestRunner.nodes.mark.parametrize("name", ["c", "t", "p", "m", "config"])
    def test_a_light_facade_loads_no_heavy_library(self, name: str) -> None:
        """A fresh import of one light facade imports none of them."""
        script = (
            "import sys\n"
            f"from flext_infra import {name}\n"
            "heavy = {'libcst', 'rope', 'pytest', '_pytest'}\n"
            "print(sorted(heavy & sys.modules.keys()))\n"
        )
        tm.that(self._run(script), eq="[]\n")

    @FlextInfraTestRunner.nodes.mark.parametrize(
        "entry", ["t", "u", "s", "infra", "FlextInfraCli"]
    )
    def test_public_entry_loads_no_pytest(self, entry: str) -> None:
        """Letters, service base, API and CLI start without the test runner."""
        script = (
            "import sys\n"
            f"from flext_infra import {entry}\n"
            "print(sorted(name for name in sys.modules"
            " if name.partition('.')[0] in {'pytest', '_pytest'}))\n"
        )
        tm.that(self._run(script), eq="[]\n")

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
        name = c.Infra.PYTEST_COLLECTION_PLUGIN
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
        """First access loads libcst, and the operands are its own classes."""
        script = (
            "import sys\n"
            "from flext_infra import c\n"
            "before = 'libcst' in sys.modules\n"
            "from flext_infra import FlextInfraSyntaxTree\n"
            "import libcst\n"
            "print(before, FlextInfraSyntaxTree.nodes.Name is libcst.Name,\n"
            "      FlextInfraSyntaxTree.DEFINITION_TYPES"
            " == (libcst.ClassDef, libcst.FunctionDef),\n"
            "      hasattr(c.Infra, 'Cst') or hasattr(c.Infra, 'SyntaxTree'))\n"
        )
        tm.that(self._run(script), eq="False True True False\n")
