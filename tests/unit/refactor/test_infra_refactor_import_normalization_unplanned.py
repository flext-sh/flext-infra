"""Import-law engine: a module left out of the plan is read, never rewritten.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from tests import FlextInfraTestRunner, c, m, p, tm, u
from tests.unit.refactor import TestsFlextInfraRefactorImportNormalizationSupport

if TYPE_CHECKING:
    from pathlib import Path


@FlextInfraTestRunner.nodes.mark.usefixtures("import_normalization_runtime")
@FlextInfraTestRunner.nodes.mark.slow
class TestsFlextInfraRefactorImportNormalizationUnplanned(
    TestsFlextInfraRefactorImportNormalizationSupport,
):
    """A quarantined module stays a dependency of the modules that are planned."""

    @classmethod
    def _plan_without_provider(
        cls, tmp_path: Path, *, retired: bool
    ) -> tuple[Path, p.Result[tuple[p.Infra.CodegenFilePlan, ...]]]:
        """Plan a consumer whose class is declared in a module left out of scope.

        Returns:
            The consumer path and the planning outcome.

        """
        project, package = cls._project(tmp_path)
        services = package / "services"
        provider = services / "runner.py"
        provider.write_text(
            "class DemoRunner:\n    pass\n\n\n__all__: list[str] = ['DemoRunner']\n",
            encoding="utf-8",
        )
        (services / "surface.py").write_text(
            "from demo_pkg.services.runner import DemoRunner\n\n"
            "__all__: list[str] = ['DemoRunner']\n",
            encoding="utf-8",
        )
        cls._lazy_init(services, {"DemoRunner": ".surface"})
        consumer = package / "consumer.py"
        consumer.write_text(
            "from demo_pkg.services.surface import DemoRunner\n\n\n"
            "class DemoConsumer:\n    RUNNER = DemoRunner\n\n\n"
            "__all__: list[str] = ['DemoConsumer']\n",
            encoding="utf-8",
        )
        return consumer, cls._plan_without(project, provider, retired=retired)

    @staticmethod
    def _plan_without(
        project: Path,
        unplanned: Path,
        *,
        retired: bool = False,
        initializer: tuple[Path, str] | None = None,
    ) -> p.Result[tuple[p.Infra.CodegenFilePlan, ...]]:
        """Plan every module of a project except one, as a quarantine does.

        Returns:
            The planning outcome.

        """
        with u.Infra.workspace_snapshot(project, (project,)) as snapshot:
            captured = u.Infra.workspace_sources(snapshot)
            tombstone = m.Infra.CodegenFilePlan(
                project=project,
                path=unplanned,
                before=captured[unplanned].state,
                desired_content=None,
                desired_mode=None,
            )
            proposed = tuple(
                m.Infra.CodegenFilePlan(
                    project=project,
                    path=path,
                    before=captured[path].state,
                    desired_content=text.encode(c.DEFAULT_ENCODING),
                    desired_mode=captured[path].state.mode,
                )
                for path, text in (() if initializer is None else (initializer,))
            )
            return u.Infra.plan_import_normalization(
                project,
                tuple(captured),
                sources={
                    path: entry.text
                    for path, entry in captured.items()
                    if path != unplanned
                },
                declared_files=(tombstone, *proposed) if retired else proposed,
                snapshot=snapshot,
            )

    @classmethod
    def _bridged_provider(cls, tmp_path: Path, source: str) -> tuple[Path, Path, Path]:
        """Build a utilities facade that loads ``source`` through a bridge module.

        Returns:
            The project, the bridge between both, and the provider.

        """
        project, package = cls._project(tmp_path)
        bridge = package / "bridge.py"
        provider = package / "provider.py"
        provider.write_text(source, encoding="utf-8")
        bridge.write_text(
            "from demo_pkg.provider import DemoProvider\n\n\n"
            "class DemoBridge(DemoProvider):\n    pass\n\n\n"
            "__all__: list[str] = ['DemoBridge']\n",
            encoding="utf-8",
        )
        (package / "utilities.py").write_text(
            "from flext_cli import u\n\n"
            "from demo_pkg.bridge import DemoBridge\n\n\n"
            "class DemoUtilities(DemoBridge):\n    pass\n\n\n"
            "__all__: list[str] = ['DemoUtilities', 'u']\n",
            encoding="utf-8",
        )
        return project, bridge, provider

    def test_route_through_an_unplanned_module_closes_no_cycle(
        self, tmp_path: Path
    ) -> None:
        """A facade reached only through a quarantined module stays a dependency."""
        project, bridge, provider = self._bridged_provider(
            tmp_path,
            "from flext_cli import u\n\n\n"
            "class DemoProvider:\n    TOOLS = u\n\n\n"
            "__all__: list[str] = ['DemoProvider']\n",
        )

        plans = tm.ok(self._plan_without(project, bridge))

        rewritten = {
            plan.path: tm.not_none(plan.desired_content).decode(c.DEFAULT_ENCODING)
            for plan in plans
        }
        tm.that(rewritten.get(provider, "kept"), eq="kept")

    def test_existing_cycle_stops_only_the_modules_it_plans(
        self, tmp_path: Path
    ) -> None:
        """A quarantined module's own cycle never stops the other modules."""
        project, bridge, provider = self._bridged_provider(
            tmp_path,
            "import demo_pkg.bridge\n\n\n"
            "class DemoProvider:\n    BRIDGE = demo_pkg.bridge.__name__\n\n\n"
            "__all__: list[str] = ['DemoProvider']\n",
        )

        plans = tm.ok(self._plan_without(project, bridge))

        tm.that(bridge in {plan.path for plan in plans}, eq=False)
        # With both of its modules planned, the same cycle is refused.
        tm.fail(
            self._plan_without(project, provider.with_name("models.py")),
            has="runtime dependency cycles",
        )

    def test_initializer_closing_a_cycle_through_an_unplanned_module_is_refused(
        self, tmp_path: Path
    ) -> None:
        """A cycle the proposed initializer closes is not a pre-existing one."""
        project, package = self._project(tmp_path)
        services = package / "services"
        bridge = services / "bridge.py"
        bridge.write_text(
            "import demo_pkg.services\n\n\n"
            "class DemoBridge:\n    NAME = demo_pkg.services.__name__\n\n\n"
            "__all__: list[str] = ['DemoBridge']\n",
            encoding="utf-8",
        )

        planned = self._plan_without(
            project,
            bridge,
            initializer=(
                services / c.Infra.INIT_PY,
                f"{c.Infra.AUTOGEN_HEADER}\nimport demo_pkg.services.bridge\n",
            ),
        )

        tm.fail(planned, has="runtime dependency cycles")

    def test_unplanned_module_without_a_name_is_left_out(self, tmp_path: Path) -> None:
        """A quarantined file that no import can name never stops the others."""
        project, _package = self._project(tmp_path)
        # A root file belongs to no package, and here to no declared project.
        (project / c.PYPROJECT_FILENAME).unlink()
        script = project / "tool.py"
        script.write_text("VALUE = 1\n", encoding="utf-8")

        tm.ok(self._plan_without(project, script))

    def test_unplanned_provider_still_declares_its_names(self, tmp_path: Path) -> None:
        """A quarantined module is read by its consumers and never planned."""
        consumer, planned = self._plan_without_provider(tmp_path, retired=False)

        plans = tm.ok(planned)
        tm.that([plan.path for plan in plans], eq=[consumer])
        tm.that(
            tm.not_none(plans[0].desired_content).decode(c.DEFAULT_ENCODING),
            has="from demo_pkg.services import DemoRunner",
        )

    def test_retired_provider_declares_nothing(self, tmp_path: Path) -> None:
        """A module this run retires is absent, even while its file exists."""
        with FlextInfraTestRunner.nodes.raises(
            ValueError,
            match=r"Missing declared public import: demo_pkg\.services\.runner\.",
        ):
            _ = self._plan_without_provider(tmp_path, retired=True)
