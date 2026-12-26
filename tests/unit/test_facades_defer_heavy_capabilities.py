"""The flext-infra facades compose no heavy capability (FLEXT ADR-018).

Rope and pytest are heavy capabilities. Only the private adapters name Rope, so
``p`` describes its objects by shape; the ``t.Infra`` aliases name the pytest
classes for the type checker only, and runtime operands read their owner.
Rope is the only syntax engine (FLEXT ADR-028 Decision 17, no LibCST
carve-out): the retired engine is neither declared, imported nor loaded.
Testmon is read only inside the recorder operation that needs it. Each
observation runs in a fresh interpreter, so it is the real import closure of
the public facades and never this test process, which already holds every
library.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from pathlib import Path

from tests import FlextInfraTestRunner, c, infra, m, tm, u

pytestmark = FlextInfraTestRunner.nodes.mark.slow

RETIRED_ENGINE = "libcst"
"The syntax engine ADR-028 Decision 17 retired; it must never return."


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
            f"heavy = {{{RETIRED_ENGINE!r}, 'rope', 'pytest', '_pytest'}}\n"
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
    @staticmethod
    def test_no_source_or_test_imports_the_retired_engine() -> None:
        """Rope's import inventory of src and tests names no LibCST module."""
        root = Path(__file__).resolve().parents[2]
        scopes = tuple(root / scope for scope in ("src", "tests"))
        importers: list[str] = []
        with infra.rope_workspace(root) as rope:
            project = rope.rope_project
            for resource in project.get_python_files():
                path = Path(resource.real_path)
                if not any(path.is_relative_to(scope) for scope in scopes):
                    continue
                source = resource.read()
                if RETIRED_ENGINE not in source:
                    # An import spells the module, so this file cannot name it.
                    continue
                for module, names in u.Infra.source_import_targets(
                    project, source, resource=resource
                ):
                    imported = (module,) if module is not None else tuple(names)
                    if any(
                        name.partition(".")[0] == RETIRED_ENGINE for name in imported
                    ):
                        importers.append(str(path.relative_to(root)))
        tm.that(importers, eq=[])

    def test_retired_engine_is_not_a_declared_dependency(self) -> None:
        """No requirement declared by the installed distribution names LibCST."""
        script = (
            "from importlib.metadata import requires\n"
            "from packaging.requirements import Requirement\n"
            "print(sorted(Requirement(item).name"
            " for item in requires('flext-infra') or ()"
            f" if Requirement(item).name == {RETIRED_ENGINE!r}))\n"
        )
        tm.that(self._run(script), eq="[]\n")

    def test_utilities_infra_loads_no_retired_engine(self) -> None:
        """Opening ``u.Infra`` loads no module of the retired engine."""
        script = (
            "import sys\n"
            "from flext_infra import u\n"
            "u.Infra\n"
            "print(sorted(name for name in sys.modules"
            f" if name.partition('.')[0] == {RETIRED_ENGINE!r}))\n"
        )
        tm.that(self._run(script), eq="[]\n")

    @FlextInfraTestRunner.nodes.mark.parametrize(
        "opened",
        [
            "from flext_infra import u",
            "from flext_infra import s",
            "from flext_infra import infra",
            "import flext_infra.cli",
        ],
    )
    def test_a_production_entry_loads_no_test_runner(self, opened: str) -> None:
        """Utilities, service base, API and command router leave pytest closed."""
        script = (
            "import sys\n"
            f"{opened}\n"
            "print(sorted({'pytest', '_pytest'} & sys.modules.keys()))\n"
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
            f"plugin, = entry_points(name={c.Infra.PYTEST_COLLECTION_PLUGIN!r},"
            f" group={c.Infra.PYTEST_PLUGIN_ENTRY_POINT_GROUP!r})\n"
            "plugin.load()\n"
            "print('flext_infra.utilities' in sys.modules)\n"
        )
        tm.that(self._run(script), eq="False\n")
