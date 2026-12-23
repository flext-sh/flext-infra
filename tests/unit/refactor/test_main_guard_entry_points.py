"""A script entry point called by a main guard is never a removal candidate.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from flext_infra import FlextInfraTestRunner
from flext_infra.refactor import FlextInfraRefactorCensus
from flext_infra.workspace import FlextInfraRopeWorkspace
from tests import c, m, tm, u


class TestsFlextInfraMainGuardEntryPoints:
    """Validate the entry-point admission of the public census surface."""

    @staticmethod
    def _item(path: Path, name: str) -> m.Infra.Object:
        """Build one zero-reference object anchored at ``path``.

        Returns:
            The census object with collected, empty reference evidence.

        """
        return m.Infra.Object(
            name=name,
            kind="function",
            file_path=str(path),
            line=1,
            project="demo",
            module_name=path.stem,
            payload_fingerprint="same",
            reference_evidence_collected=True,
            references_count=0,
        )

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_main_guard_entry_point_is_not_unused(tmp_path: Path) -> None:
        """The guard executes the entry point, so it is never proven unused."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        path = package / "script.py"
        path.write_text(
            "def main() -> None:\n"
            "    pass\n"
            "\n"
            "def helper() -> None:\n"
            "    pass\n"
            "\n"
            "if __name__ == '__main__':\n"
            "    main()\n",
            encoding=c.DEFAULT_ENCODING,
        )
        with FlextInfraRopeWorkspace.open_workspace(root) as workspace:
            source_project = workspace.rope_project
            guarded = FlextInfraRefactorCensus.unused(
                TestsFlextInfraMainGuardEntryPoints._item(path, "main"),
                source_project=source_project,
            )
            plain = FlextInfraRefactorCensus.unused(
                TestsFlextInfraMainGuardEntryPoints._item(path, "helper"),
                source_project=source_project,
            )

        tm.that(guarded, eq=False)
        tm.that(plain, eq=True)


class TestsFlextInfraPytestPluginAdmission:
    """Validate that registered pytest11 plugin objects survive removal."""

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_registered_plugin_class_is_not_unused(tmp_path: Path) -> None:
        """A class in a pytest11 plugin module is an entry point, not dead code."""
        plugin_modules = u.Infra.pytest_plugin_modules()
        tm.that(len(plugin_modules) > 0, eq=True)
        plugin_module = min(plugin_modules)
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        with FlextInfraRopeWorkspace.open_workspace(root) as workspace:
            item = m.Infra.Object(
                name="PluginOwner",
                kind="class",
                file_path=str(package / "plugin_owner.py"),
                line=1,
                project="demo",
                module_name=plugin_module,
                payload_fingerprint="same",
                reference_evidence_collected=True,
                references_count=0,
            )
            admitted = FlextInfraRefactorCensus.unused(
                item, source_project=workspace.rope_project
            )
        tm.that(admitted, eq=False)
